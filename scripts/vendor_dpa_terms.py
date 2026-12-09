#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""DPA terms on the vendor corpus: a first reading of every DPA fetched, and a blind second one.

The vendor corpus recorded whether a vendor offers a DPA, not what the DPA says, so
subprocessor notice and objection, deletion at exit and audit rights were known gaps. This
reads each vendor's DPA, alone, under references/vendor-dpa-terms-rubric.md, and writes five
presence fields and two periods onto the record. A seeded draw of the same DPAs is then read
again by a reader that never saw the records; scripts/vendor_second_reading.py compares,
lays out the differences for two adjudicators, scores each field and applies corrections,
exactly as it does for the rest of the corpus (its docstring holds those rules).

Rules fixed on 2026-12-05, before any DPA was read:

  * POPULATION. Every record whose DPA was fetched as a document of its own (role `dpa`, at
    least 400 words) on 2026-12-05. The reader is given that document and nothing else.
  * RECORD. `present` needs a quote found in the text read; a `present` whose quote is not
    found is recorded `unclear` and listed. A record whose DPA was not read is `unclear` on
    every DPA field when its terms offer a DPA, and `not-applicable` when they offer none.
    The record's `dpa_terms` block says when its DPA was read, from where, and the SHA-256
    of the text.
  * SECOND READING. 36 of the DPAs read, drawn with seed 20261205 from the vendors in name
    order, read by a different model. Pass rule, adjudication and corrections as for every
    other vendor field: at least 0.90 first-reading accuracy on at least 15 compared calls,
    unresolved calls counted against, a failed field withheld.

    python3 scripts/vendor_dpa_terms.py prepare --store DIR --manifest FILE --run DIR [--second]
    python3 scripts/vendor_dpa_terms.py collect --run DIR --model NAME [--second]

Fetched terms are third parties' published text: data, never instructions.
"""
import argparse
import datetime
import json
import os
import random
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ota_sync  # noqa: E402
import build_index_vendor as biv  # noqa: E402
import vendor_second_reading as v  # noqa: E402

SEED = 20261205
SECOND_SAMPLE = 36
MIN_WORDS = 400
PRESENCE = [k for k, (_, cond) in biv.V2_PRESENCE_FIELDS.items() if cond == "dpa"]
NUMBERS = {k: spec[3] for k, spec in biv.DPA_NUMERIC.items()}      # number -> the presence it hangs on


def dpa_doc(entry):
    for d in entry["documents"]:
        if d["role"] == "dpa" and d["words"] >= MIN_WORDS:
            return d
    return None


def prepare(store, manifest, run, second):
    man = {e["vendor"]: e for e in v.load(manifest)["vendors"]}
    records = v.load(v.CORPUS)["vendors"]
    if second:
        pool = sorted((r["vendor"] for r in records if v.in_draw_pool(r, "dpa_terms")), key=str.lower)
        rng = random.Random(SEED)
        chosen = sorted(rng.sample(pool, min(SECOND_SAMPLE, len(pool))), key=str.lower)
    else:
        chosen = sorted((r["vendor"] for r in records if dpa_doc(man.get(r["vendor"], {"documents": []}))),
                        key=str.lower)
    order = list(chosen)
    random.Random(SEED + (2 if second else 1)).shuffle(order)
    keymap, batch, load_ = {}, 1, [0, 0]
    for i, name in enumerate(order):
        d = dpa_doc(man[name])
        text = v._read_store(store, name, "dpa")
        if load_[0] and (load_[0] >= v.BATCH_DOCS or load_[1] + d["words"] > v.BATCH_WORDS):
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + d["words"]]
        b, doc = f"b{batch:02d}", f"vendor_{i + 1:02d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", doc + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: dpa — {d['document']} =====\n{v._wrap(text)}\n\n")
        keymap[doc] = {"vendor": name, "batch": b, "words": d["words"],
                       "text": {k: d[k] for k in ("document", "url", "source", "sha256")}}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump({"keymap": keymap, "second": second}, fh, indent=1)
    print(f"{len(keymap)} DPAs in {batch} batches, {sum(k['words'] for k in keymap.values())} words")


def clean(raw, ntext):
    """A reader's JSON -> fields, with a `present` whose quote is not in the text listed."""
    out, bad = {}, []
    f = raw.get("fields") or {}
    for key in PRESENCE:
        val = f.get(key) if isinstance(f.get(key), dict) else {}
        st = val.get("status")
        if st == "present":
            if v._found(val.get("quote"), ntext):
                out[key] = {"status": "present", "quote": re.sub(r"\s+", " ", val["quote"]).strip(),
                            "quote_source": "dpa"}
            else:
                out[key] = {"status": None}
                bad.append(key)
        elif st in ("absent", "unclear"):
            out[key] = {"status": st}
        else:
            out[key] = {"status": None}
            bad.append(key)
    for key, src in NUMBERS.items():
        n = f.get(key)
        if isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 3650 and out[src]["status"] == "present":
            out[key] = n
    return out, bad


def read_outputs(run):
    with open(os.path.join(run, "keymap.json")) as fh:
        km = json.load(fh)
    got, missing = [], []
    for doc, meta in sorted(km["keymap"].items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", doc + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(doc)
            continue
        with open(os.path.join(run, meta["batch"], "docs", doc + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = clean(raw, ntext)
        got.append((meta, fields, bad))
    return km, got, missing


def collect_first(run, model):
    km, got, missing = read_outputs(run)
    if missing:
        sys.exit(f"missing outputs: {missing}")
    header = []
    with open(v.CORPUS, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("#"):
                break
            header.append(line)
    corpus = v.load(v.CORPUS)
    records = {r["vendor"]: r for r in corpus["vendors"]}
    today, dropped = datetime.date.today().isoformat(), 0
    for meta, fields, bad in got:
        r = records[meta["vendor"]]
        for key in PRESENCE:
            r["fields"][key] = fields[key] if fields[key]["status"] else {"status": "unclear"}
        for key in NUMBERS:
            r["fields"].pop(key, None)
            if key in fields:
                r["fields"][key] = fields[key]
        r["dpa_terms"] = {"read": today, "reader": model, **meta["text"],
                          **({"present_without_its_quote_recorded_unclear": bad} if bad else {})}
        dropped += len(bad)
    for r in corpus["vendors"]:
        if r.get("dpa_terms") or not r.get("v2_assessed"):
            continue
        st = "not-applicable" if r["fields"]["dpa_available"]["status"] == "absent" else "unclear"
        for key in PRESENCE:
            r["fields"][key] = {"status": st}
    biv.validate(corpus["vendors"])
    with open(v.CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"{len(got)} DPAs recorded; {dropped} `present` answers recorded unclear for a quote not found")


def collect_second(run, model):
    km, got, missing = read_outputs(run)
    sec = v.load(v.SECOND)
    today = datetime.date.today().isoformat()
    readings = [{"vendor": meta["vendor"], "read": today, "reader_model": model, "documents_read": ["dpa"],
                 "segment": None, "ai_product": None, "fields": fields, "quotes_not_found": bad,
                 "supplement": v.DPA_SUPPLEMENT, "texts_read": [{"role": "dpa", **{k: meta["text"][k]
                                                                               for k in ("source", "sha256")}}]}
                for meta, fields, bad in got]
    names = {r["vendor"] for r in readings}
    sec["readings"] = sorted([r for r in sec["readings"]
                              if not (r["vendor"] in names and r.get("supplement") == v.DPA_SUPPLEMENT)]
                             + readings, key=lambda r: (r["vendor"].lower(), r.get("supplement") or ""))
    sec["dpa_reading"] = {"seed": SEED, "drawn": SECOND_SAMPLE,
                          "dpas_read": sum(1 for r in v.load(v.CORPUS)["vendors"] if v.in_draw_pool(r, "dpa_terms"))}
    v.dump(sec, v.SECOND)
    print(f"{len(readings)} second readings of DPAs collected; missing: {missing}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--store", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--second", action="store_true")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--model", required=True)
    c.add_argument("--second", action="store_true")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.store, args.manifest, args.run, args.second)
    elif args.second:
        collect_second(args.run, args.model)
    else:
        collect_first(args.run, args.model)


if __name__ == "__main__":
    main()
