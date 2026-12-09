#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Private-target purchase agreements on EDGAR, 2022 onward: a random sample read by model
readers, and the index positions built from those readings.

    collect  check every quote of a reading run against the filed text and write
             data/edgar-private-readings.yaml (needs the exhibit cache or the network)
    build    positions from the committed readings file; --into splices them into the index
             (no network)

The population is data/edgar-private-manifest.yaml (`harvest_edgar.py private`): equity and
asset purchase agreements filed as EX-2 exhibits to Form 8-K. It is NOT read in full. A
sample is drawn at random and each sampled agreement is read whole by a model under
references/private-deal-reading-rubric.md, so a figure here is a sample estimate of the
listed population and its interval is the sampling error of that draw.

No open corpus labels these terms in private deals, so the readers cannot be checked against
experts. What stands behind a figure: every "yes" rests on a quote found verbatim in the
filed text, and a second reader read part of the sample apart; the two readers' agreement is
printed on every position. A pattern reader (scripts/private_deal_reader.py) was tried first
and failed its check against these readings; it feeds nothing.
"""
import argparse
import collections
import datetime
import json
import math
import os
import re
import statistics
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from personal_data import names_a_person  # noqa: E402

CORPUS_ID = "edgar-private-deals-2022"
DATA = os.path.join(HERE, "..", "data")
MIN_STRATUM = 30
RUBRIC = "references/private-deal-reading-rubric.md"

# field -> (position slug, short description, hypothesis)
FIELDS = {
    "earn_out": ("edgar-pd-earn-out", "Earn-out or other contingent consideration",
                 "Part of the consideration is payable after closing only if the acquired business meets a "
                 "performance target or a stated event occurs."),
    "escrow_or_holdback": ("edgar-pd-escrow-or-holdback", "Escrow or holdback of part of the price",
                           "Part of the consideration is placed in escrow or held back by the buyer at closing, "
                           "for any purpose."),
    "indemnity_escrow": ("edgar-pd-indemnity-escrow", "Escrow or holdback standing behind indemnity claims",
                         "An escrow or holdback is available to satisfy the buyer's indemnification claims."),
    "rw_insurance": ("edgar-pd-rw-insurance", "Representations and warranties insurance",
                     "The agreement provides for, or refers to, a representations and warranties insurance "
                     "policy obtained by the buyer for the deal."),
    "working_capital_adjustment": ("edgar-pd-working-capital-adjustment", "Working-capital price adjustment",
                                   "The purchase price is adjusted by reference to the working capital of the "
                                   "acquired business."),
    "seller_non_compete": ("edgar-pd-seller-non-compete", "Seller non-compete in the purchase agreement",
                           "The seller, or its owners, covenant in the agreement not to compete with the "
                           "acquired business after closing."),
    "indemnity_basket": ("edgar-pd-basket-on-seller-claims", "Basket (deductible or threshold) on the seller's indemnity",
                         "The seller's indemnity for breaches of representations is subject to an aggregate "
                         "minimum before the buyer can recover."),
    "indemnity_cap": ("edgar-pd-cap-on-seller-indemnity", "Cap on the seller's indemnity for general representations",
                      "The seller's indemnity for breaches of its general representations is subject to a "
                      "monetary ceiling."),
}
SURVIVAL = ("edgar-pd-reps-survive", "General representations survive closing",
            "The seller's general representations survive closing, for a stated period or without one.")
SURVIVAL_MAG = "edgar-pd-survival-magnitude"
TYPES = ("equity-purchase", "asset-purchase")


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n))


def _norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _doc_type(t):
    t = (t or "").lower()
    return "equity-purchase" if t.startswith("equity") else "asset-purchase" if t.startswith("asset") else "other"


# ------------------------------------------------------------------------------------ collect

def _load_run(run_dir, pattern):
    with open(os.path.join(run_dir, "sample.json")) as fh:
        ids = json.load(fh)
    out = []
    for n, exhibit_id in enumerate(ids, 1):
        path = os.path.join(run_dir, pattern.format(n) + ".json")
        if os.path.exists(path):
            with open(path) as fh:
                out.append((exhibit_id, json.load(fh), pattern.format(n)))
        else:
            print(f"  no reading for {exhibit_id} ({path})", file=sys.stderr)
    return out


def _record(g, text):
    """One reading, with every quote checked against the filed text."""
    norm = _norm(text)
    quotes, missing = {}, []
    for field, quote in (g.get("quotes") or {}).items():
        if _norm(quote) and _norm(quote) in norm:
            quotes[field] = re.sub(r"\s+", " ", quote).strip()
        else:
            missing.append(field)
    answers = {}
    for f in FIELDS:
        # a "yes" with no verbatim quote behind it is not counted either way
        answers[f] = None if g[f] and f not in quotes else bool(g[f])
    surv = g.get("survival") if g.get("survival") in ("none", "period", "other") else None
    if surv and g.get("quotes", {}).get("survival") and "survival" not in quotes:
        surv = None  # the same rule: an answer whose quote is not in the filed text is not counted
    months = g.get("survival_months") if surv == "period" else None
    return {"answers": answers, "survival": surv,
            "survival_months": months if isinstance(months, (int, float)) and 1 <= months <= 120 else None,
            "document_type": _doc_type(g.get("doc_type")), "quotes": quotes,
            **({"quotes_not_found": missing} if missing else {}),
            **({"notes": g["notes"]} if g.get("notes") else {})}


def _model_of(models, run_dir, name, default):
    """Which model wrote a reading: `models` maps a model id to {folder name: [reading names]}."""
    folder = os.path.basename(os.path.normpath(run_dir))
    for model, by_folder in models.items():
        if name in by_folder.get(folder, []):
            return model
    return default


def collect(runs, second_dir, cache, out_path, models=None, default_model=None):
    models = models or {}
    import edgar_client
    import harvest_edgar
    with open(os.path.join(DATA, "edgar-private-manifest.yaml")) as fh:
        manifest = yaml.safe_load(fh)
    rows = {r["id"]: r for r in manifest["exhibits"]}
    texts = {}

    def text_of(exhibit_id):
        if exhibit_id not in texts:
            texts[exhibit_id] = harvest_edgar.to_text(edgar_client.get(rows[exhibit_id]["url"], cache))
        return texts[exhibit_id]

    readings, order = {}, []
    for run_dir, pattern in runs:
        for exhibit_id, g, name in _load_run(run_dir, pattern):
            m = rows[exhibit_id]
            readings[exhibit_id] = {"id": exhibit_id, "filer": m["filer"], "filed": m["filed"], "url": m["url"],
                                    "sha1": m["sha1"], "title_family": m["family"],
                                    "reader_model": _model_of(models, run_dir, name, default_model),
                                    **_record(g, text_of(exhibit_id))}
            order.append(exhibit_id)
    if second_dir:
        with open(os.path.join(second_dir, "sample.json")) as fh:
            picks = json.load(fh)          # 1-based positions in the last run
        with open(os.path.join(runs[-1][0], "sample.json")) as fh:
            last_ids = json.load(fh)
        for k, pos in enumerate(picks, 1):
            path = os.path.join(second_dir, f"s{k:02d}.json")
            if not os.path.exists(path):
                continue
            with open(path) as fh:
                g = json.load(fh)
            exhibit_id = last_ids[pos - 1]
            if exhibit_id not in readings:
                continue
            rec = _record(g, text_of(exhibit_id))
            readings[exhibit_id]["second_reading"] = {
                "reader_model": _model_of(models, second_dir, f"s{k:02d}", default_model),
                **{k2: rec[k2] for k2 in ("answers", "survival", "survival_months", "quotes")}}
    out = {"corpus": CORPUS_ID, "manifest": "edgar-private-manifest.yaml", "rubric": RUBRIC,
           "read": datetime.date.today().isoformat(),
           "population": sum(1 for r in manifest["exhibits"] if r["family"] in TYPES
                             and "duplicate_of" not in r and "restated_by" not in r),
           "sample": ("drawn at random from the equity and asset purchase agreements of the manifest: 36 "
                      "(seed 20261206) from the half kept out of the pattern reader's tuning, then 114 "
                      "(seed 20261207) from all the rest; each agreement read whole by one model reader"),
           "answer_values": "true / false; null = the reader said yes but its quote is not in the filed text",
           "agreements_read": len(order),
           "reader_models": dict(collections.Counter(r["reader_model"] for r in readings.values())),
           "second_readings": sum(1 for r in readings.values() if "second_reading" in r),
           "readings": [readings[i] for i in order]}
    with open(out_path, "w") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    q = sum(len(r["quotes"]) for r in readings.values())
    miss = sum(len(r.get("quotes_not_found", [])) for r in readings.values())
    print(f"{out_path}: {len(order)} readings, {out['second_readings']} second readings, "
          f"{q} quotes verbatim, {miss} not found")


# -------------------------------------------------------------------------------------- build

def second_reader_agreement(readings):
    pairs = [r for r in readings if "second_reading" in r]
    out = {"agreements_read_twice": len(pairs), "fields": {}}
    for f in list(FIELDS) + ["reps_survive"]:
        n = agree = 0
        for r in pairs:
            a, b = ((r["answers"][f], r["second_reading"]["answers"][f]) if f in FIELDS else
                    (_survives(r), _survives(r["second_reading"])))
            if a is None or b is None:
                continue
            n += 1
            agree += a == b
        out["fields"][f] = {"compared": n, "agree": agree, "agreement": round(agree / n, 4) if n else None}
    both = [(r["survival_months"], r["second_reading"]["survival_months"]) for r in pairs
            if r["survival_months"] and r["second_reading"]["survival_months"]]
    out["survival_months"] = {"compared": len(both), "same": sum(1 for a, b in both if a == b)}
    return out


def _survives(r):
    return None if r["survival"] is None else r["survival"] != "none"


def _presence(rs, get):
    yes = sum(1 for r in rs if get(r) is True)
    no = sum(1 for r in rs if get(r) is False)
    n = yes + no
    lo, hi = wilson_ci(yes, n)
    return {"n": n, "present": yes, "absent": no, "unclear_excluded": len(rs) - n,
            "prevalence": round(yes / n, 4) if n else None, "wilson95": [round(lo, 4), round(hi, 4)]}


def _distribution(rs):
    # n_present is the source position's present count (the representations survive); an
    # agreement whose survival is not a stated period counts there and lowers the coverage
    have = [r for r in rs if _survives(r) is True]
    vals = sorted(r["survival_months"] for r in have if r["survival"] == "period" and r["survival_months"])
    out = {"n_present": len(have), "n_parsed": len(vals),
           "coverage": round(len(vals) / len(have), 4) if have else 0.0, "unit": "months"}
    if vals:
        q = statistics.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0]] * 3
        top = [[v, k] for v, k in collections.Counter(vals).most_common(4) if k >= 2]
        out |= {"p25": q[0], "p50": q[1], "p75": q[2], "min": vals[0], "max": vals[-1], "top_values": top}
    return out


def _exemplars(deals, field):
    exs, years = [], set()
    for r in sorted(deals, key=lambda r: (r["filed"], r["id"]), reverse=True):
        y = r["filed"][:4]
        q = r["quotes"].get(field)
        if q and y not in years and len(exs) < 3 and not names_a_person(q) \
                and (field == "survival" or r["answers"].get(field) is True):
            years.add(y)
            exs.append({"doc_id": r["id"], "stratum": r["document_type"], "filer": r["filer"], "text": q})
    return exs


def build_positions(readings, pop):
    """(positions, strata, second-reader agreement) from the readings; no file is touched."""
    deals = [r for r in readings if r["document_type"] in TYPES]
    n = len(deals)
    strata = {"all": deals} | {t: [r for r in deals if r["document_type"] == t] for t in TYPES}
    strata = {k: v for k, v in strata.items() if k == "all" or len(v) >= MIN_STRATUM}
    second = second_reader_agreement(deals)
    base = (f"MODEL-EXTRACTED from a random sample of {n} of the {pop} purchase agreements listed, and "
            "quote-audited; NOT checked against expert labels, because no open corpus labels private-deal "
            "terms. Every 'present' rests on a quote found verbatim in the filed agreement. ")
    population = ("Agreements a public company filed as a material acquisition or disposal: larger and more "
                  "heavily negotiated than private deals at large, and no private target bought by merger.")
    positions = {}
    for field, (slug, short, hyp) in FIELDS.items():
        s2 = second["fields"][field]
        pos = {"corpus": CORPUS_ID, "kind": "presence",
               "short_description": f"{short} (private-target purchase agreements, 2022 onward)",
               "hypothesis": hyp,
               "strata": {s: _presence(rs, lambda r, f=field: r["answers"][f]) for s, rs in strata.items()},
               "caveat": base + (f"A second model reader, reading {s2['compared']} of them apart, gave the same "
                                 f"answer on {s2['agree']}. " if s2["compared"] else "")
                         + "The interval is the sampling error of the draw only. " + population,
               "second_reader": s2}
        exs = _exemplars(deals, field)
        if exs:
            pos["exemplars"] = exs
        positions[slug] = pos
    slug, short, hyp = SURVIVAL
    s2 = second["fields"]["reps_survive"]
    positions[slug] = {
        "corpus": CORPUS_ID, "kind": "presence",
        "short_description": f"{short} (private-target purchase agreements, 2022 onward)", "hypothesis": hyp,
        "strata": {s: _presence(rs, _survives) for s, rs in strata.items()},
        "caveat": base + (f"A second model reader, reading {s2['compared']} of them apart, gave the same answer "
                          f"on {s2['agree']}. " if s2["compared"] else "")
                  + "Where the representations do not survive, the buyer's recourse is usually an insurance "
                    "policy or nothing: read with edgar-pd-rw-insurance. " + population,
        "second_reader": s2}
    exs = _exemplars([r for r in deals if r["survival"] == "period"], "survival")
    if exs:
        positions[slug]["exemplars"] = exs
    sm = second["survival_months"]
    positions[SURVIVAL_MAG] = {
        "corpus": CORPUS_ID, "kind": "distribution",
        "short_description": "General survival period of the representations (months), private-target "
                             "purchase agreements, 2022 onward",
        "hypothesis": "Distribution of the general survival period across purchase agreements that state one.",
        "strata": {s: _distribution(rs) for s, rs in strata.items()},
        "caveat": base + "The period is the reader's reading of the quote, for the general (non-fundamental) "
                         "representations; fundamental and tax representations run longer and are not measured. "
                  + (f"Two readers both gave a period for {sm['compared']} agreements and the same one for "
                     f"{sm['same']}. " if sm["compared"] else "") + population,
        "source_presence_position": slug}
    return positions, strata, second


def build(readings_path, into):
    with open(readings_path) as fh:
        doc = yaml.safe_load(fh)
    readings, pop = doc["readings"], doc["population"]
    positions, strata, second = build_positions(readings, pop)
    n = len(strata["all"])
    with open(os.path.join(DATA, "edgar-private-manifest.yaml")) as fh:
        manifest = yaml.safe_load(fh)
    labels = {"equity-purchase": "Purchases of stock, shares, units or membership interests",
              "asset-purchase": "Purchases of assets"}
    corpus = {
        "name": "EDGAR private-target purchase agreements, 2022 onward",
        "measurement": "model-extracted",
        "citation": ("Equity and asset purchase agreements filed as EX-2 exhibits to Form 8-K on SEC EDGAR, "
                     f"{manifest['filed_from']} to {manifest['filed_to']}; a random sample read under {RUBRIC}"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "stock, equity and asset purchase agreements for private targets, divisions and assets",
        "filed_from": manifest["filed_from"], "filed_to": manifest["filed_to"],
        "exhibits_listed": manifest["exhibits_listed"],
        "population_listed": pop, "exhibits_read": len(readings),
        "second_reader": second,
        "reader_models": doc.get("reader_models", {}),
        "strata_definitions": {s: (f"All {n} sampled purchase agreements" if s == "all"
                                   else f"{labels[s]}, by the reader's call, n={len(rs)}")
                               for s, rs in strata.items()},
        "calibration_notes": [
            f"A SAMPLE, not the population: {len(readings)} of the {pop} equity and asset purchase agreements "
            "listed were drawn at random and each was read whole by a model under a rubric fixed beforehand. "
            "The interval on a figure is the sampling error of that draw.",
            "MODEL-EXTRACTED and quote-audited, with no expert labels to check against: MAUD covers public "
            "targets only and no open corpus labels private-deal terms. Every 'present' rests on a quote found "
            "verbatim in the filed text; an 'absent' has no quote behind it and is the weaker call.",
            f"A second model reader read {second['agreements_read_twice']} of the sampled agreements apart; its "
            "agreement with the first is printed on every position. Both readers are models of one family, so "
            "their agreement shows the rubric can be applied consistently, not that either is right.",
            "Readers by model (first readings): " + ", ".join(
                f"{m} {k}" for m, k in sorted(doc.get("reader_models", {}).items()))
            + ". The run moved from one model to the other when a usage limit stopped it; the rubric, the "
              "instructions and the quote check did not change, and each reading records its model.",
            "A pattern reader was tried first and checked against 36 of these readings: it reached 95% "
            "agreement on one question of nine and is not used (data/private-deal-calibration-readings.yaml).",
            "Population: EX-2 exhibits of 8-K filings found by the name of a purchase agreement (stock, share, "
            "equity, membership interest, unit, asset) with 'Closing Date', kept when the exhibit's own title is "
            "one. A public company files these when the deal is material to it, as buyer or as seller. Private "
            "targets bought by merger, agreements filed as EX-10, and 'securities purchase' and 'purchase and "
            "sale' agreements are outside the frame.",
            "The same agreement filed twice is counted once; an agreement later amended and restated counts as "
            f"restated. {len(readings) - n} sampled exhibit(s) the reader did not call a purchase agreement are "
            "left out.",
        ],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        merged = {k: positions.get(k, v) for k, v in index["positions"].items()
                  if v["corpus"] != CORPUS_ID or k in positions}
        merged.update({k: v for k, v in positions.items() if k not in merged})
        index["positions"] = merged
        index["corpora"][CORPUS_ID] = corpus
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(readings)} read; {n} purchase agreements; strata "
          f"{{{', '.join(f'{k}: {len(v)}' for k, v in strata.items())}}}; {len(positions)} positions")
    for slug, p in positions.items():
        a = p["strata"]["all"]
        if "prevalence" in a:
            print(f"  {slug:38s} {a['present']}/{a['n']} {a['prevalence']:.0%} "
                  f"[{a['wilson95'][0]:.0%}-{a['wilson95'][1]:.0%}]")
        else:
            print(f"  {slug:38s} median {a.get('p50')} months, n={a['n_parsed']}, top {a.get('top_values')}")
    return {"corpora": {CORPUS_ID: corpus}, "positions": positions}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--run", action="append", required=True,
                   help="DIR=PATTERN, a folder with sample.json and one reading per agreement, "
                        "e.g. runs/first={:02d}")
    c.add_argument("--second", help="folder of second readings of the last run (sample.json, sNN.json)")
    c.add_argument("--cache", default=".edgar-cache")
    c.add_argument("--out", default=os.path.join(DATA, "edgar-private-readings.yaml"))
    c.add_argument("--reader-models", help="JSON: {model id: {folder name: [reading names]}}")
    c.add_argument("--default-reader-model", help="the model that wrote any reading not listed there")
    b = sub.add_parser("build")
    b.add_argument("--readings", default=os.path.join(DATA, "edgar-private-readings.yaml"))
    b.add_argument("--into", help="market index to splice the corpus into")
    args = ap.parse_args()
    if args.cmd == "collect":
        models = {}
        if args.reader_models:
            with open(args.reader_models) as fh:
                models = json.load(fh)
        collect([tuple(r.rsplit("=", 1)) for r in args.run], args.second, args.cache, args.out,
                models, args.default_reader_model)
    else:
        build(args.readings, args.into)


if __name__ == "__main__":
    main()
