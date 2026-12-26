#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""A blind sheet for a person to check the model adjudicators on the withheld fields.

Adjudication admits nothing: a field that failed the agreement rule stays withheld even where
two model adjudicators sided with the reader. This lays out, for the fields that would pass on
the adjudicated reference, a sample of the cells the adjudicators gave to the reader, so that a
person can read them. The two answers are shown as X and Y in seeded random order, without
saying which is the reader's; the key is written apart.

    python3 scripts/human_review_sheet.py make  [--per-field 5] [--out review]
    python3 scripts/human_review_sheet.py score [--out review]

`make` writes spot-check-sheet.csv (fill `your_answer` with X, Y or ?) and spot-check-key.csv.
`score` prints, per field, how often the person gave the reader's answer, and whether that meets
the bar. It changes nothing in the index: admitting a field that meets the bar is still a change
to the builders' pass rules.

The bar was set by the reviewer on 2026-12-26, after the sheet was filled and before the key was
opened: a field meets it when at least PASS_BAR of its rows side with the reader. An unsure or
blank row counts against the field.
"""
import argparse
import collections
import csv
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adjudicate_readers as ar  # noqa: E402

SEED = 20261204
PASS_BAR = 4  # rows for the reader, of the five sampled per field
AUDITS = {"ex10": ("ex10-reader-audit.json", "CUAD v1 contract (title)"),
          "nda": ("nda-reader-audit.json", "ContractNLI document id")}


def make(per_field, out):
    rng = random.Random(SEED)
    rows, key = [], []
    for lens, (audit, where) in AUDITS.items():
        with open(os.path.join(ar.DATA, audit)) as fh:
            fields = json.load(fh)["adjudication"]["would_pass_but_not_admitted"]
        defs = ar.definitions(lens)
        cells = ar.load(ar.OUT)["lenses"][lens]["cells"]
        for field in sorted(fields):
            pool = sorted((c for c in cells if c["field"] == field and c["verdict"] == "reader"),
                          key=lambda c: str(c["doc"]))
            rng.shuffle(pool)
            for c in pool[:per_field]:
                n = len(rows) + 1
                pair = [("reader", c["reader"]), ("expert", c["expert"])]
                rng.shuffle(pair)
                quotes = " || ".join(dict.fromkeys(q for q in (c["a"].get("quote"), c["b"].get("quote")) if q))
                rows.append({"row": n, "lens": lens, "document": c["doc"], "find_it_in": where,
                             "field": field, "definition": defs.get(field, defs.get(field.replace("nda-", "nda_"), "")),
                             "answer_X": pair[0][1], "answer_Y": pair[1][1],
                             "passage_cited_for_one_answer": quotes, "your_answer": "", "note": ""})
                key.append({"row": n, "lens": lens, "field": field, "reader_is": "XY"[[p[0] for p in pair].index("reader")]})
    os.makedirs(out, exist_ok=True)
    for name, data in (("spot-check-sheet.csv", rows), ("spot-check-key.csv", key)):
        with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(f"{len(rows)} cells over {len({(r['lens'], r['field']) for r in rows})} fields -> {out}/spot-check-sheet.csv")


def score(out):
    with open(os.path.join(out, "spot-check-key.csv"), encoding="utf-8") as fh:
        key = {r["row"]: r for r in csv.DictReader(fh)}
    t = collections.defaultdict(collections.Counter)
    with open(os.path.join(out, "spot-check-sheet.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            a = r["your_answer"].strip().upper()
            k = key[r["row"]]
            t[(k["lens"], k["field"])]["blank" if not a else "unsure" if a not in "XY" else
                                       "reader" if a == k["reader_is"] else "expert"] += 1
    for (lens, field), c in sorted(t.items()):
        print(f"{lens:5s} {field:28s} for the reader {c['reader']}, for the experts {c['expert']}, "
              f"unsure {c['unsure']}, blank {c['blank']}: "
              f"{'meets' if c['reader'] >= PASS_BAR else 'below'} the bar of {PASS_BAR}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("make", "score"))
    ap.add_argument("--per-field", type=int, default=5)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "review"))
    a = ap.parse_args()
    make(a.per_field, a.out) if a.cmd == "make" else score(a.out)


if __name__ == "__main__":
    main()
