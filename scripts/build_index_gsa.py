#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""GSA-approved supplier agreements, counted: a seeded sample first, then the rest of the frame.

`vendor_gsa.py` read forty-one of the Commercial Supplier Agreements Carahsoft publishes for
its GSA schedule as named cases beside the vendor corpus, and surveyed the other 333
(data/vendor-gsa-candidates.yaml: 306 with a text layer). This reads a random sample of those
306 under the same fixed rubric (references/vendor-second-reading-rubric.md) and counts it:
how often a term appears in the paper a software manufacturer offers federal buyers.

    python3 scripts/build_index_gsa.py sample
    python3 scripts/build_index_gsa.py prepare --store <dir> --run <dir> --keys <file> [--second]
    python3 scripts/build_index_gsa.py collect --run <dir> --keys <file> [--second]
    python3 scripts/build_index_gsa.py audit
    python3 scripts/build_index_gsa.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-24, before any of these documents was opened by a reader:

  * FRAME. The manufacturers in data/vendor-gsa-candidates.yaml whose PDF has a text layer and
    at most MAX_WORDS words, in the order listed. None is a vendor of the vendor corpus: those
    were matched and read on 2026-12-20 and stay named cases.
  * SAMPLE. SAMPLE of them, drawn with seed SEED. The first SECOND_SAMPLE of the drawn order
    are read a second time. A file that cannot be turned to text is replaced by the next of
    the seeded order, and the replacement is recorded.
  * READERS. Two readers of different models, each blind to the other and to the corpus. The
    first reads the whole sample and its answer is the one counted. The reader is not told
    what the file is beyond what the rubric says.
  * COUNT. A term's rate is present / (present + absent) in the first reading. `unclear`,
    `not-applicable` and a `present` whose quote is not found in the text are left out and
    their number is printed. A field with fewer than MIN_DECIDED decided calls has no position.
  * CHECK. There are no expert labels for these terms. A field is indexed only where the two
    readers gave the same call on at least PAIR_AGREEMENT of the calls both decided, on at
    least MIN_COMPARED such calls, and, where either found the term in MIN_FOUND or more of
    them, both found it in at least POSITIVE_AGREEMENT (twice the documents where both found
    it over the sum of each reader's finds). Disagreements are not adjudicated. Two readers
    who agree in error are not detected: the check is an upper bound, and the caveat says so.
  * A corpus (gsa-csa-2026) is written only if at least one field passes. Otherwise the
    readings are a record with no position, and the audit says so.

The rest of the frame. Rules fixed on 2026-12-25, after the sample was read and indexed and
before any of the other files was opened by a reader:

  * every file of the frame not in the sample is read (`--rest`), by the same first reader
    model under the same rubric and brief. The corpus is then the whole frame, not a sample;
  * the first SECOND_REST of them in the seeded order are read a second time by the second
    reader model, so SECOND_SAMPLE + SECOND_REST files are read twice;
  * count and check are unchanged and are recomputed over everything read: a field indexed
    from the sample is withdrawn if it no longer passes, and one withheld is indexed if it
    now does. Either is reported;
  * the intervals stay as they are computed for a sample. For a frame read whole they overstate
    sampling error, and reader error, which they do not measure, is what remains.

What the figures are. One reseller's schedule; the manufacturer's paper as GSA approved it,
not a contract an agency signed. GSAR 552.212-4(w) overrides automatic renewal, unilateral
change and binding arbitration for every supplier whatever the paper says, so a low rate on
those is the regulation's doing. Many files are riders or pass-through documents whose
schedules sit elsewhere: where a file sends a matter to a document not in it the rubric says
`unclear`, and the rate is over the files that decide the matter.
"""
import argparse
import datetime
import json
import os
import random
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_index_ex10_edgar as ex10  # noqa: E402
import build_index_vendor as biv  # noqa: E402
import gsa_detail  # noqa: E402
import ota_sync  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
INDEX = os.path.join(DATA, "market-index.yaml")
CANDIDATES = os.path.join(DATA, "vendor-gsa-candidates.yaml")
READINGS = os.path.join(DATA, "gsa-csa-readings.yaml")
SECOND = os.path.join(DATA, "gsa-csa-second-readings.yaml")
AUDIT = os.path.join(DATA, "gsa-csa-reader-audit.json")
RUBRIC = "references/vendor-second-reading-rubric.md"
CORPUS_ID = "gsa-csa-2026"
SEED = 20261224
SAMPLE = 120
SECOND_SAMPLE = 40
SECOND_REST = 40
MAX_WORDS = ex10.MAX_WORDS
BATCH_WORDS = 40000
PAIR_AGREEMENT = 0.90
POSITIVE_AGREEMENT = 0.80
MIN_COMPARED = 15
MIN_FOUND = 5
MIN_DECIDED = ex10.MIN_STRATUM
# the presence fields the rubric's output names, in its order
FIELDS = ("liability_cap", "auto_renewal", "customer_tfc", "unilateral_amendment", "arbitration",
          "class_action_waiver", "vendor_ip_indemnity", "warranty_disclaimer", "dpa_available",
          "publicity_rights", "output_ownership", "output_ip_indemnity", "model_deprecation_notice",
          "liability_supercap", "sla_commitment", "sla_credits_sole_remedy", "breach_notification",
          "suspension_right", "renewal_price_increase_cap", "beta_carveout", "sla_termination_right")
FEDERAL_RULE = ("auto_renewal", "unilateral_amendment", "arbitration")
DECIDED = ("present", "absent")


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def label(key):
    v = {**biv.PRESENCE_FIELDS, **biv.V2_PRESENCE_FIELDS, biv.SLA_TERMINATION[0]: biv.SLA_TERMINATION[1]}[key]
    return v if isinstance(v, str) else v[0]


def frame():
    return [m for m in _load(CANDIDATES)["manufacturers"]
            if m.get("text_layer") and m["words"] <= MAX_WORDS]


def drawn():
    """The whole frame in the seeded order: the sample is its head."""
    rows = frame()
    random.Random(SEED).shuffle(rows)
    return rows


def sample():
    return drawn()[:SAMPLE]


def rest():
    return drawn()[SAMPLE:]


def twice():
    return sample()[:SECOND_SAMPLE] + rest()[:SECOND_REST]


def _text(store, m):
    pdf = os.path.join(store, m["url"].rsplit("/", 1)[1] + ".pdf")
    return subprocess.run(["pdftotext", "-layout", pdf, "-"], check=True,
                          capture_output=True).stdout.decode("utf-8", "replace")


def prepare(store, run, keys, second=False, the_rest=False):
    if the_rest:
        rows, first = (rest()[:SECOND_REST] if second else rest()), SAMPLE
    else:
        rows, first = (sample()[:SECOND_SAMPLE] if second else sample()), 0
    docs = []
    for i, m in enumerate(rows, first):
        text = _text(store, m)
        docs.append((len(text.split()), i, m, text))
    keymap, batches = {}, []
    for words, i, m, text in sorted(docs, key=lambda d: (d[0], d[1])):
        fit = next((b for b in batches if b[0] + words <= BATCH_WORDS), None)
        if not fit:
            fit = [0, f"b{len(batches) + 1:03d}"]
            batches.append(fit)
        fit[0] += words
        name = f"vendor_{i + 1:03d}"
        for d in ("docs", "out"):
            os.makedirs(os.path.join(run, fit[1], d), exist_ok=True)
        with open(os.path.join(run, fit[1], "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: main — terms =====\n{vsr._wrap(text)}\n")
        keymap[name] = {"manufacturer": m["manufacturer"], "sha256": m["sha256"], "batch": fit[1], "words": words}
    with open(keys, "w") as fh:         # kept outside the run directory: the readers never see names
        json.dump(keymap, fh, indent=1)
    print(len(keymap), "documents in", len(batches), "batches,", sum(b[0] for b in batches), "words")


def collect(run, keys, second=False):
    with open(keys) as fh:
        km = json.load(fh)
    models = {}
    if os.path.exists(os.path.join(run, "models.json")):
        with open(os.path.join(run, "models.json")) as fh:
            models = json.load(fh)
    by = {m["manufacturer"]: m for m in frame()}
    out, missing = [], []
    for name, meta in sorted(km.items()):
        p = os.path.join(run, meta["batch"], "out", name + ".json")
        try:
            with open(p, encoding="utf-8") as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = vsr._clean_reading(raw, ntext)
        m = by[meta["manufacturer"]]
        out.append({"manufacturer": m["manufacturer"], "url": m["url"], "sha256": m["sha256"],
                    "words": meta["words"],
                    **({"segment": raw["segment"]} if raw.get("segment") in ("enterprise", "self-serve",
                                                                             "prosumer") else {}),
                    **({"ai_product": raw["ai_product"]} if isinstance(raw.get("ai_product"), bool) else {}),
                    "fields": {k: v for k, v in fields.items() if k in FIELDS or not isinstance(v, dict)
                               or k == "customer_data_training"},
                    "quotes_not_found": bad})
    path = SECOND if second else READINGS
    old = _load(path) if os.path.exists(path) else {}
    new = {r["sha256"] for r in out}
    out += [r for r in old.get("readings") or [] if r["sha256"] not in new]
    out.sort(key=lambda r: r["manufacturer"].lower())
    head = {"what": ("the second, blind reading of the first %d of the sample and the first %d of the rest, in "
                     "the seeded order: a check, never the counted answer" % (SECOND_SAMPLE, SECOND_REST))
                    if second else
                    ("the GSA-approved Commercial Supplier Agreements surveyed in vendor-gsa-candidates.yaml, "
                     "read under the fixed rubric: a seeded sample of %d first, then the rest of the frame; "
                     "the counted reading" % SAMPLE),
            "source": _load(CANDIDATES)["source"], "rubric": RUBRIC, "seed": SEED,
            "read": sorted(set((old.get("read") if isinstance(old.get("read"), list) else
                                [old["read"]] if old.get("read") else [])
                               + [datetime.date.today().isoformat()])),
            "reader_models": sorted(set(models.values()) | set(old.get("reader_models") or [])),
            "documents": len(out), "readings": out}
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} readings collected; missing: {missing}")


def _status(r, key):
    return (r["fields"].get(key) or {}).get("status")


def counted():
    """The first reading as counted: with the calls a linked page resolved (gsa_links.py) put in."""
    import gsa_links
    import gsa_frame
    doc = _load(READINGS)
    out = gsa_frame.exclusions(doc["readings"])          # screened on the file alone, before any linked page
    doc["readings"] = gsa_links.apply([r for r in doc["readings"] if r["sha256"] not in out])
    doc["excluded"] = out
    return doc


def second_counted(first):
    doc = _load(SECOND)
    doc["readings"] = [r for r in doc["readings"] if r["sha256"] not in first["excluded"]]
    return doc


def audit():
    first = counted()
    second = second_counted(first)
    one = {r["manufacturer"]: r for r in first["readings"]}
    fields = {}
    for key in FIELDS:
        calls = [_status(r, key) for r in first["readings"]]
        yes, no = calls.count("present"), calls.count("absent")
        pairs = [(_status(one[r["manufacturer"]], key), _status(r, key)) for r in second["readings"]
                 if r["manufacturer"] in one]
        both = [(a, b) for a, b in pairs if a in DECIDED and b in DECIDED]
        same = sum(a == b for a, b in both)
        y1, y2 = sum(a == "present" for a, _ in both), sum(b == "present" for _, b in both)
        yy = sum(a == b == "present" for a, b in both)
        pair = round(same / len(both), 4) if both else None
        posit = round(2 * yy / (y1 + y2), 4) if y1 + y2 else None
        ok = (len(both) >= MIN_COMPARED and pair >= PAIR_AGREEMENT
              and (max(y1, y2) < MIN_FOUND or posit >= POSITIVE_AGREEMENT))
        fields[key] = {"label": label(key), "present": yes, "absent": no,
                       "unclear": calls.count("unclear"), "not_applicable": calls.count("not-applicable"),
                       "not_given_or_quote_not_found": calls.count(None),
                       "read_twice": len(pairs), "compared": len(both), "same": same, "pair_agreement": pair,
                       "first_yes": y1, "second_yes": y2, "both_yes": yy, "positive_agreement": posit,
                       "resolved_from_linked_page": sum(
                           (r["fields"].get(key) or {}).get("resolved_from") is not None for r in first["readings"]),
                       "passed": ok, "indexable": ok and yes + no >= MIN_DECIDED}
    out = {"what": "the two blind readings of the GSA agreements compared; no expert labels exist for these terms",
           "rule": {"pair_agreement": PAIR_AGREEMENT, "min_compared": MIN_COMPARED,
                    "positive_agreement": POSITIVE_AGREEMENT, "min_found": MIN_FOUND,
                    "min_decided": MIN_DECIDED},
           "frame": len(frame()), "excluded": len(first["excluded"]),
           "fragments": sum(e["why"] == "fragment" for e in first["excluded"].values()), "sample": len(first["readings"]), "read_twice": len(second["readings"]),
           "reader_models": {"first": first["reader_models"], "second": second["reader_models"]},
           "quotes_not_found": {"first": sum(len(r["quotes_not_found"]) for r in first["readings"]),
                                "second": sum(len(r["quotes_not_found"]) for r in second["readings"])},
           "indexable": [k for k, f in fields.items() if f["indexable"]],
           "fields": fields,
           "values": gsa_detail.audit_values(first["readings"], second["readings"])}
    with open(AUDIT, "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{AUDIT}: {len(out['indexable'])} of {len(FIELDS)} fields indexable: {out['indexable']}")


def build(into):
    with open(AUDIT) as fh:
        a = json.load(fh)
    if not a["indexable"]:
        sys.exit("no field passed the check: no corpus")
    import gsa_frame
    readings = counted()["readings"]
    paired = gsa_frame.pairs()
    with open(into or INDEX) as fh:
        known = yaml.safe_load(fh)["positions"]
    n, positions = len(readings), {}
    for key in a["indexable"]:
        f = a["fields"][key]
        yes, no = f["present"], f["absent"]
        lo, hi = ex10.wilson_ci(yes, yes + no)
        pos = {"corpus": CORPUS_ID, "kind": "presence",
               "short_description": f"{label(key)} (GSA-approved supplier agreements, Carahsoft schedule)",
               "hypothesis": f"The manufacturer's GSA-approved supplier agreement contains: {label(key)}.",
               "strata": {"all": {"n": yes + no, "present": yes, "absent": no,
                                  "unclear_excluded": n - yes - no,
                                  "prevalence": round(yes / (yes + no), 4),
                                  "wilson95": [round(lo, 4), round(hi, 4)]},
                          **gsa_detail.paper_strata(readings, key)},
               "caveat": (f"MODEL-READ, with no expert check: none exists for these terms. A second reader of a "
                          f"different model read {f['read_twice']} of the {n} agreements again, blind; on the "
                          f"{f['compared']} where both decided this term they agreed on {f['pair_agreement']:.0%} "
                          f"(first reader found it in {f['first_yes']}, second in {f['second_yes']}, both in "
                          f"{f['both_yes']}). Two readers who agree in error are not detected, the figure is the "
                          f"first reader's and disagreements were not adjudicated. {n - yes - no} of {n} files "
                          "do not decide the term (it sits in a document not in the file, or does not arise) "
                          "and are left out. Every readable supplier agreement one reseller publishes "
                          "for its GSA schedule: federal paper, as GSA approved it, not a commercial contract "
                          "and not what an agency signed."
                          + (f" {f['resolved_from_linked_page']} of the calls were undecided on the file and rest "
                             "on the page the file links to, as the manufacturer publishes it today: not the "
                             "version GSA approved." if f.get("resolved_from_linked_page") else "")
                          + gsa_frame.pair_note(key, paired)
                          + (" GSA's clause for supplier agreements (GSAR 552.212-4(w)) overrides this term for "
                             "every supplier: the low rate is the regulation's doing, not a concession."
                             if key in FEDERAL_RULE else "")),
               "reader_check": {"kind": "second-reader", "compared": f["compared"],
                                "agreement": f["pair_agreement"], "positive_agreement": f["positive_agreement"],
                                "read_twice": f["read_twice"]}}
        near = f"vendor-{key.replace('_', '-')}"
        if near in known:
            pos["see_also"] = near
        exs = []
        for r in readings:
            q = (r["fields"].get(key) or {}).get("quote")
            if q and len(exs) < 3 and not ex10.names_a_person(q):
                exs.append({"doc_id": r["sha256"][:16], "stratum": "all", "filer": r["manufacturer"], "text": q})
        if exs:
            pos["exemplars"] = exs
        positions[f"gsa-csa-{key.replace('_', '-')}"] = pos
    positions.update(gsa_detail.value_positions(readings, a["values"], CORPUS_ID, known, a["read_twice"]))
    corpus = {
        "name": "GSA-approved Commercial Supplier Agreements (Carahsoft schedule), 2026",
        "measurement": "model-extracted",
        "citation": (f"The {n} readable supplier agreements (text layer, at most {MAX_WORDS} words) Carahsoft "
                     "Technology Corp. publishes as approved by GSA for its Multiple Award Schedule contract "
                     f"(data/vendor-gsa-candidates.yaml), read under {RUBRIC}; two readers compared in "
                     "data/gsa-csa-reader-audit.json"),
        "license": "facts extracted from publicly posted agreements; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "software and cloud manufacturers' supplier agreements as approved for federal buyers",
        "fields_passed": len(positions),
        "fields_failed": [k for k in FIELDS if k not in a["indexable"]],
        "strata_definitions": {"all": f"All {n} agreements; each rate is over the files that decide the term",
                               **gsa_detail.strata_definitions(readings)},
        "values_withheld": [k for k, f in a["values"].items() if not f["indexable"]],
        "calibration_notes": [
            "MODEL-READ with no expert labels. The check is a second, blind reader of a different model on "
            f"{a['read_twice']} of the {n}: a field is indexed at {PAIR_AGREEMENT:.0%} agreement on at least "
            f"{MIN_COMPARED} calls both readers decided. It is an upper bound on accuracy.",
            f"WHOLE FRAME: {a['frame']} files have a text layer and at most {MAX_WORDS} words and all were read. "
            f"{a['excluded']} are in no figure (data/gsa-csa-frame-exclusions.yaml): {a['fragments']} fragments, "
            f"in which the reading leaves {gsa_frame.FRAGMENT_AT} or more of {len(gsa_frame.SCREEN_FIELDS)} terms "
            f"undecided because they sit in a document the file does not hold, and "
            f"{a['excluded'] - a['fragments']} that is not customer terms. A seeded sample of "
            f"{SAMPLE} was read and indexed first; the rest were read under rules fixed before they were opened. "
            "The intervals are computed as for a sample and so overstate sampling error for this list; reader "
            "error, which they do not measure, is what remains.",
            "RIDERS: many files put a reseller's government rider over the manufacturer's terms. The rubric has "
            "no rule for this; readers scored the position after the rider applies, so a clause the rider "
            "deletes (automatic renewal, termination, suspension) is absent or unclear though the "
            "manufacturer's own text has it.",
            "Population: manufacturers on one reseller's GSA schedule that are not in the vendor corpus. The "
            "forty-one that are were read as named cases (vendor_gsa.py) and are not counted here. "
            f"{len(paired['vendors'])} of them are a whole agreement beside a corpus record; each position says "
            "how many of those have the term on both sides, on one, or on neither "
            "(data/gsa-paired-vendors.yaml). Counts of named cases, never a rate.",
            "Federal paper. GSAR 552.212-4(w) overrides automatic renewal, unilateral change and binding "
            "arbitration for every supplier. Do not read these rates as what a commercial customer obtains.",
            "Compare with the vendor-* twin only loosely: those are the vendors' public commercial terms."],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        kept = {k: (positions[k] if v["corpus"] == CORPUS_ID else v) for k, v in index["positions"].items()
                if v["corpus"] != CORPUS_ID or k in positions}
        kept.update({k: v for k, v in positions.items() if k not in kept})
        index["corpora"][CORPUS_ID] = corpus
        index["positions"] = kept
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w", encoding="utf-8") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{n} agreements; {len(positions)} positions: {sorted(positions)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample")
    for name in ("prepare", "collect"):
        p = sub.add_parser(name)
        if name == "prepare":
            p.add_argument("--store", required=True)
        p.add_argument("--run", required=True)
        p.add_argument("--keys", required=True)
        p.add_argument("--second", action="store_true")
        if name == "prepare":
            p.add_argument("--rest", action="store_true")
    sub.add_parser("audit")
    sub.add_parser("build").add_argument("--into")
    a = ap.parse_args()
    if a.cmd == "sample":
        rows = sample()
        print(len(frame()), "in the frame;", len(rows), "sampled,", sum(m["words"] for m in rows), "words")
        for i, m in enumerate(rows):
            print("2" if i < SECOND_SAMPLE else " ", m["manufacturer"])
    elif a.cmd == "prepare":
        prepare(a.store, a.run, a.keys, a.second, a.rest)
    elif a.cmd == "collect":
        collect(a.run, a.keys, a.second)
    elif a.cmd == "audit":
        audit()
    else:
        build(a.into)


if __name__ == "__main__":
    main()
