#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""GSA-approved supplier agreements: what the files are, where termination comes from, and the values.

Three additions to corpus gsa-csa-2026 (scripts/build_index_gsa.py), none of which reads anything
again. Everything here is computed from the committed readings and from the text of the files.

Rules fixed on 2026-12-25, before any rate was computed by kind of paper, before the termination
split was counted and before any value was tabulated. What had been seen: how many of the 300
files contain each marker phrase below, and the readers' notes that riders exist.

1. KIND OF PAPER (`tag`, data/gsa-csa-file-tags.yaml). Each file is one of
     rider            its text carries a reseller's or manufacturer's government rider: RIDER matches;
     federalized      no rider, but the terms are written for a federal buyer: FEDERAL matches;
     commercial-form  neither: the manufacturer's commercial paper as it stands.
   The tag is a pattern match on the file's text with white space collapsed and case folded. It
   is not a reading and has no second reader; the matched words are kept beside each tag. Every
   presence position gains one stratum per kind. A stratum under the floor prints no rate.

2. WHERE TERMINATION FOR CONVENIENCE COMES FROM (`gsa-csa-customer-tfc-source`). The reader's
   call on customer_tfc is split by rule:
     own-text       the reader found it and the quoted words cite no regulation (REGULATION);
     by-regulation  the reader found it and the quote cites one, or the reader could not decide
                    and the file cites FAR 52.212-4, GSAR 552.212-4 or FAR 52.249 within NEAR
                    characters of a word in 'terminat'. Paragraph (l) of 52.212-4 gives the
                    Government termination for its convenience; the file sends the reader there;
     not-granted    the reader found no such right;
   and a file that fits none is left out. The same split is made from the second reading, and
   the position is indexed only if the two agree as rule 3 requires.

3. VALUES. The rubric's value fields, as the first reader gave them: months of fee lookback in
   the cap, uptime percentage, largest service credit, hours to notify a breach, days of renewal
   notice (distributions), and cap basis, SLA plan scope and training on customer data
   (categories). A value field is indexed when the first reader gave at least MIN_VALUES values,
   both readers gave a value for at least MIN_COMPARED of the files read twice, and those values
   are identical in at least PAIR_AGREEMENT of them. Otherwise it is named as withheld.

No expert labels exist for any of this. Each position says so.

    python3 scripts/gsa_detail.py tag --store DIR      # needs the PDFs and pdftotext
    python3 scripts/build_index_gsa.py audit && python3 scripts/build_index_gsa.py build --into ...
"""
import argparse
import collections
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_ex10_edgar as ex10  # noqa: E402
import build_index_vendor as biv  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TAGS = os.path.join(ROOT, "data", "gsa-csa-file-tags.yaml")

RIDER = re.compile(r"\bcarahsoft rider\b|\brider to [^.]{0,90}?\(for u\.s\. (?:government|public sector)")
FEDERAL = re.compile(r"\b5?52\.212-4|\bordering activity\b|\bcontract disputes act\b|\banti-deficiency\b")
REGULATION = re.compile(r"\b5?52\.2\d\d-\d|\bfar\b|\bgsar\b|federal acquisition regulation", re.I)
TFC_CLAUSE = re.compile(r"\b5?52\.212-4|\b52\.249-\d")
NEAR = 400
KINDS = ("rider", "federalized", "commercial-form")
KIND_TEXT = {
    "rider": "files that carry a government rider over the manufacturer's terms",
    "federalized": "files with no rider whose terms are written for a federal buyer",
    "commercial-form": "files that are the manufacturer's commercial paper as it stands"}
MIN_VALUES = ex10.MIN_STRATUM
MIN_COMPARED = 15
PAIR_AGREEMENT = 0.90
TFC_SOURCE = "customer_tfc_source"
# value field -> (position slug, label, unit) ; unit None for a category
VALUES = {
    "cap_lookback_months": ("cap-lookback-magnitude", "Liability cap fee lookback — magnitude (months)", "months"),
    "sla_uptime_pct": ("sla-uptime-magnitude", "SLA uptime commitment — magnitude (percent)", "percent"),
    "sla_max_credit_pct": ("sla-max-credit-magnitude", "SLA maximum service credit — magnitude (percent)", "percent"),
    "breach_notification_hours": ("breach-notification-magnitude",
                                  "Breach notification deadline — magnitude (hours)", "hours"),
    "renewal_notice_days": ("renewal-notice-magnitude", "Non-renewal notice — magnitude (days)", "days"),
    "cap_basis": ("cap-basis", "Liability cap basis", None),
    "sla_plan_scope": ("sla-plan-scope", "SLA coverage: all paid plans or named plans only", None),
    "customer_data_training": ("customer-data-training", "Training on customer data", None),
    TFC_SOURCE: ("customer-tfc-source", "Customer termination for convenience: where the right comes from", None)}
SUFFIX = " (GSA-approved supplier agreements, Carahsoft schedule)"


def norm(text):
    return re.sub(r"\s+", " ", text).lower()


def tag_text(text):
    """(kind, the words that decided it, whether a termination clause of the FAR is cited, those words)."""
    t = norm(text)
    m = RIDER.search(t)
    kind = "rider" if m else None
    if not m:
        m = FEDERAL.search(t)
        kind = "federalized" if m else "commercial-form"
    cite = None
    for c in TFC_CLAUSE.finditer(t):
        around = t[max(0, c.start() - NEAR):c.end() + NEAR]
        if "terminat" in around:
            at = around.find("terminat")
            lo = max(0, min(at, around.find(c.group(0))) - 20)
            cite = around[lo:lo + 200].strip()
            break
    return kind, (m.group(0) if m else None), cite is not None, cite


def tag(store):
    import build_index_gsa as g
    rows = []
    for m in g.drawn():
        kind, why, cited, where = tag_text(g._text(store, m))
        row = {"manufacturer": m["manufacturer"], "sha256": m["sha256"], "paper": kind}
        if why:
            row["matched"] = why
        row["cites_termination_clause"] = cited
        if where:
            row["citation"] = where
        rows.append(row)
    rows.sort(key=lambda r: r["manufacturer"].lower())
    out = {"what": ("each GSA-approved supplier agreement of corpus gsa-csa-2026 tagged by pattern: the kind of "
                    "paper it is, and whether it cites a termination clause of the FAR beside the word "
                    "'terminat'. A match on the text, not a reading; no second reader"),
           "rules": {"rider": RIDER.pattern, "federalized": FEDERAL.pattern,
                     "termination_clause": TFC_CLAUSE.pattern, "near_characters": NEAR},
           "counts": dict(collections.Counter(r["paper"] for r in rows)),
           "cites_termination_clause": sum(r["cites_termination_clause"] for r in rows),
           "files": rows}
    with open(TAGS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    print(TAGS, out["counts"], "cite a termination clause:", out["cites_termination_clause"])


def tags():
    with open(TAGS, encoding="utf-8") as fh:
        return {r["sha256"]: r for r in yaml.safe_load(fh)["files"]}


def tfc_source(reading, tg):
    f = reading["fields"].get("customer_tfc") or {}
    if f.get("status") == "present":
        return "by-regulation" if REGULATION.search(f.get("quote") or "") else "own-text"
    if f.get("status") == "absent":
        return "not-granted"
    if f.get("status") == "unclear" and tg[reading["sha256"]]["cites_termination_clause"]:
        return "by-regulation"
    return None


def value(reading, key, tg):
    if key == TFC_SOURCE:
        return tfc_source(reading, tg)
    v = reading["fields"].get(key)
    if isinstance(v, dict):
        v = v.get("value")
    return None if v in (None, "", "unclear") else v


def audit_values(first, second):
    """Each value field: how many the first reader gave, and how the two readers compare."""
    tg = tags()
    one = {r["sha256"]: r for r in first}
    out = {}
    for key, (slug, lab, unit) in VALUES.items():
        vals = [value(r, key, tg) for r in first]
        given = [v for v in vals if v is not None]
        both = [(value(one[r["sha256"]], key, tg), value(r, key, tg)) for r in second if r["sha256"] in one]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        same = sum(a == b for a, b in both)
        pair = round(same / len(both), 4) if both else None
        ok = len(given) >= MIN_VALUES and len(both) >= MIN_COMPARED and pair >= PAIR_AGREEMENT
        out[key] = {"label": lab, "unit": unit, "given": len(given), "compared": len(both), "same": same,
                    "pair_agreement": pair, "indexable": ok}
    return out


def _presence(rows, key):
    calls = [(r["fields"].get(key) or {}).get("status") for r in rows]
    yes, no = calls.count("present"), calls.count("absent")
    if not yes + no:
        return {"n": 0, "present": 0, "absent": 0, "unclear_excluded": len(rows)}
    lo, hi = ex10.wilson_ci(yes, yes + no)
    return {"n": yes + no, "present": yes, "absent": no, "unclear_excluded": len(rows) - yes - no,
            "prevalence": round(yes / (yes + no), 4), "wilson95": [round(lo, 4), round(hi, 4)]}


def by_kind(readings):
    tg = tags()
    return {k: [r for r in readings if tg[r["sha256"]]["paper"] == k] for k in KINDS}


def paper_strata(readings, key):
    return {f"paper-{k}": _presence(rows, key) for k, rows in by_kind(readings).items()}


def strata_definitions(readings):
    return {f"paper-{k}": f"The {len(rows)} {KIND_TEXT[k]} (a pattern match on the text: "
                          "data/gsa-csa-file-tags.yaml)" for k, rows in by_kind(readings).items()}


def _stats(rows, key, unit, tg):
    vals = [value(r, key, tg) for r in rows]
    given = [v for v in vals if v is not None]
    if unit:
        nums = sorted(float(v) for v in given)
        if not nums:
            return {"n_present": 0, "n_parsed": 0}
        return biv.distribution_stats(nums, unit, n_present=len(nums), ndigits=3 if unit == "percent" else 1)
    return {"n": len(given), "counts": dict(collections.Counter(given).most_common()),
            "unclear_excluded": len(rows) - len(given)}


def value_positions(readings, values, corpus_id, known, read_twice):
    tg = tags()
    kinds = by_kind(readings)
    out = {}
    for key, (slug, lab, unit) in VALUES.items():
        f = values[key]
        if not f["indexable"]:
            continue
        strata = {"all": _stats(readings, key, unit, tg)}
        strata.update({f"paper-{k}": _stats(rows, key, unit, tg) for k, rows in kinds.items()})
        pos = {"corpus": corpus_id, "kind": "distribution" if unit else "categorical",
               "short_description": lab + SUFFIX,
               "hypothesis": f"What the manufacturer's GSA-approved supplier agreement states: {lab}.",
               "strata": strata,
               "caveat": (f"MODEL-READ, with no expert check. The first reader gave a value in {f['given']} of "
                          f"{len(readings)} agreements; the second reader, of a different model and blind, gave "
                          f"one for {f['compared']} of the same files and the two are identical in "
                          f"{f['pair_agreement']:.0%}. The figure is the first reader's and disagreements were "
                          "not adjudicated. Federal paper as GSA approved it, not a commercial contract and "
                          "not what an agency signed."
                          + (" The split is a rule, not a reading: 'by-regulation' means the right is found "
                             "only by a citation to FAR 52.212-4 or its GSA counterpart, whose paragraph (l) "
                             "gives the Government termination for its convenience. Every schedule order "
                             "carries that clause whatever the file says, so 'not-granted' describes the "
                             "supplier's paper and not the buyer's position."
                             if key == TFC_SOURCE else "")),
               "reader_check": {"kind": "second-reader", "compared": f["compared"],
                                "agreement": f["pair_agreement"], "read_twice": read_twice}}
        near = f"vendor-{slug}"
        if near in known:
            pos["see_also"] = near
        elif key == TFC_SOURCE:
            pos["see_also"] = "gsa-csa-customer-tfc"
        out[f"gsa-csa-{slug}"] = pos
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tag").add_argument("--store", required=True)
    a = ap.parse_args()
    tag(a.store)


if __name__ == "__main__":
    main()
