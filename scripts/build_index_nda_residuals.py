#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Residuals clauses in the tender-offer confidentiality agreements: a second reading of the 143
deal NDAs for one term ContractNLI does not label (references/nda-residuals-rubric.md).

  prepare   one-off: lays out every deal NDA and a second copy of a random thirty (for an
            independent second reader of a different model), in batches, neutral names.
  collect   one-off: checks every quote against the text read and writes
            data/edgar-nda-residuals-readings.yaml.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_nda_residuals.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_nda_residuals.py collect --run <dir> --default-model M --second-model M2

There is no build step here: build_index_nda_edgar.py build reads the committed file and adds
`edgar-nda-residuals` to its corpus, so the index still follows from committed inputs alone.

Rules fixed on 2026-12-07, before any agreement was read under this rubric:

  * A `permits` or `excludes` whose quote is not found verbatim in the text read is not counted
    either way (label: null).
  * NO EXPERT LABEL EXISTS. Thirty agreements, drawn at random (seed 20261207), are read a
    second time by a reader of a different model that has not seen the first reading. The term
    is indexed only if the two readings give the same one of the three labels on at least 90%
    of the agreements where both count; the agreement, and that it measures consistency and
    not accuracy, print in the caveat.
  * The first reading is the one counted; the second is only a check.
"""
import argparse
import collections
import datetime
import json
import os
import random
import textwrap

import yaml

import build_index_ex10_terms as terms

DATA = terms.DATA
RUBRIC = "references/nda-residuals-rubric.md"
SEED = 20261207
SECOND_READS = 30
BATCH_DOCS, BATCH_WORDS = 6, 30000
PASS_AGREEMENT = 0.90
LABELS = ("permits", "excludes", "silent")
READINGS = os.path.join(DATA, "edgar-nda-residuals-readings.yaml")


def deal_ndas():
    with open(os.path.join(DATA, "edgar-nda-readings.yaml")) as fh:
        return [r for r in yaml.safe_load(fh)["readings"] if r["document_type"] == "deal-nda"]


def prepare(run, cache):
    import edgar_client
    import harvest_edgar
    rng = random.Random(SEED)
    items = []
    for r in deal_ndas():
        text = harvest_edgar.to_text(edgar_client.get(r["url"], cache))
        items.append({"src": "edgar", "key": r["id"], "words": len(text.split()), "text": text})
    seconds = [dict(it, src="edgar-second") for it in rng.sample(items, SECOND_READS)]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds):
        load = None
        for it in group:
            if load is None or load[0] >= BATCH_DOCS or load[1] + it["words"] > BATCH_WORDS:
                batch, load = batch + 1, [0, 0]
            load = [load[0] + 1, load[1] + it["words"]]
            n += 1
            b, name = f"b{batch:03d}", f"doc_{n:03d}"
            os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
            os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
            with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                                   for ln in it["text"].split("\n")))
            keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    c = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(c)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")


def reading_of(raw, text):
    b = raw.get("residuals") if isinstance(raw.get("residuals"), dict) else {}
    label, q = b.get("label"), b.get("quote")
    if label == "silent":
        return {"label": "silent"}
    if label in ("permits", "excludes"):
        if isinstance(q, str) and len(q) >= 20 and terms._norm(q) in terms._norm(text):
            return {"label": label, "quote": " ".join(q.split())}
        return {"label": None, "quote_not_found": True}
    return {"label": None}


def collect(run, default_model, second_model):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    by_id = {r["id"]: r for r in deal_ndas()}
    firsts, seconds, missing = [], [], []
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            rd = reading_of(raw, fh.read())
        is_first = meta["src"] == "edgar"
        row = {"id": meta["key"], "read": today, "reader_model": default_model if is_first else second_model,
               "residuals": rd}
        if is_first:
            m = by_id[meta["key"]]
            row = {"id": m["id"], "read": today, "reader_model": default_model, "filer": m["filer"],
                   "filed": m["filed"], "residuals": rd}
        (firsts if is_first else seconds).append(row)
    if missing:
        raise SystemExit(f"missing outputs: {missing}")
    with open(READINGS, "w") as fh:
        yaml.safe_dump({
            "rubric": RUBRIC, "read": today, "seed": SEED,
            "reader": f"{default_model}, one batch of up to {BATCH_DOCS} agreements per reader, neutral file names",
            "second_reader": f"{second_model}, had not seen the first reading",
            "checks": "every quote was found verbatim in the text read; a label whose quote was not found is null",
            "agreements": len(firsts), "readings": sorted(firsts, key=lambda r: r["id"]),
            "second_readings_note": "the same agreement read again; a check, never counted",
            "second_readings": sorted(seconds, key=lambda r: r["id"])},
            fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} first and {len(seconds)} second readings")


# ---- used by build_index_nda_edgar.py build --------------------------------------------------

def load():
    if not os.path.exists(READINGS):
        return None
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def second_reader_check(rd):
    firsts = {r["id"]: r["residuals"]["label"] for r in rd["readings"]}
    both = [(firsts[s["id"]], s["residuals"]["label"]) for s in rd["second_readings"] if s["id"] in firsts]
    both = [(a, b) for a, b in both if a is not None and b is not None]
    row = terms._rate(sum(1 for a, b in both if a == b), len(both))
    row["passed"] = bool(both) and row["agreement"] >= PASS_AGREEMENT
    row["both_not_silent"] = sum(1 for a, b in both if a != "silent" and b != "silent")
    row["pairs"] = dict(collections.Counter(f"{a}/{b}" for a, b in both).most_common())
    return row


def position(rd, strata, corpus_id, population, wilson_ci, names_a_person):
    """The edgar-nda-residuals position over the NDA builder's strata, or None if withheld."""
    check = second_reader_check(rd)
    if not check["passed"]:
        return None, check
    label = {r["id"]: r["residuals"] for r in rd["readings"]}

    def stratum(rs):
        c = collections.Counter(label[r["id"]]["label"] for r in rs if r["id"] in label)
        e, x, s = c["permits"], c["excludes"], c["silent"]
        n = e + x + s
        le, he = wilson_ci(e, n)
        la, ha = wilson_ci(e + x, n)
        return {"n": n, "entailed": e, "contradicted": x, "silent": s, "unclear_excluded": len(rs) - n,
                "prevalence_entailed": round(e / n, 4) if n else None,
                "wilson95_entailed": [round(le, 4), round(he, 4)],
                "prevalence_addressed": round((e + x) / n, 4) if n else None,
                "wilson95_addressed": [round(la, 4), round(ha, 4)]}

    rare = (f" They both found the term addressed in {'none' if not check['both_not_silent'] else 'only ' + str(check['both_not_silent'])} of them, so agreement "
            "mostly reflects agreed silence." if check["both_not_silent"] < 5 else "")
    pos = {"corpus": corpus_id, "kind": "presence-nli",
           "short_description": "Residuals: use of what the recipient's people remember (deal NDAs, 2022 onward)",
           "hypothesis": ("The Receiving Party may use information retained in the unaided memory of its "
                          "representatives (a residuals clause). 'Contradicted' counts agreements that expressly "
                          "say information retained in memory stays subject to the agreement."),
           "strata": {s: stratum(rs) for s, rs in strata.items()},
           "caveat": (f"MODEL-READ, AND NOT LABELLED BY CONTRACTNLI. The only check is consistency: two readers of "
                      f"different models gave the same one of three labels on {check['agreement']:.0%} of the "
                      f"{check['compared']} agreements read twice.{rare} That is not a measure of accuracy. Every "
                      "'permits' and 'excludes' rests on a quote found verbatim in the filed agreement. " + population),
           "reader_check": {"kind": "second-reader", "agreement": check["agreement"], "compared": check["compared"]},
           "see_also": "edgar-ex10-residuals"}
    exs = []
    for r in sorted(rd["readings"], key=lambda r: (r["filed"], r["id"]), reverse=True):
        q = r["residuals"].get("quote")
        if r["residuals"]["label"] == "permits" and q and not names_a_person(q) and len(exs) < 3:
            exs.append({"doc_id": r["id"], "stratum": f"filed-{r['filed'][:4]}", "filer": r["filer"], "text": q})
    if exs:
        pos["exemplars"] = exs
    return pos, check


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--default-model", required=True)
    c.add_argument("--second-model", required=True)
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cache)
    else:
        collect(args.run, args.default_model, args.second_model)
