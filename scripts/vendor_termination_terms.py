#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Termination for cause on the vendor corpus: a first reading of every main terms text, and a blind second one.

The vendor corpus recorded the customer's right to terminate for convenience and nothing about
termination for cause, so cause rights and cure periods were a known gap. This reads each
vendor's main terms, alone, under references/vendor-termination-rubric.md, and writes four
presence fields and one period onto the record. A seeded draw of the same texts is then read
again by a reader that never saw the records; scripts/vendor_second_reading.py compares, lays
out the differences for two adjudicators, scores each field and applies corrections, exactly as
it does for the rest of the corpus (its docstring holds those rules).

Rules fixed on 2026-12-06, before any terms were read for these fields:

  * POPULATION. Every v2-assessed record whose main terms are in the text store (manifest role
    `main`, at least 400 words). The reader is given that document and nothing else.
  * RECORD. `present` needs a quote found in the text read; a `present` whose quote is not
    found is recorded `unclear` and listed. `cure_period_days` is kept only beside a present
    `cure_period` whose quote states it (digits or words; months at 30 days), 0 to 365.
    `refund_on_termination_for_cause` is `not-applicable` whenever
    `customer_termination_for_cause` is not `present`, whatever the reader said. A record whose
    main terms were not read is `unclear` on every field but the refund, which is
    `not-applicable` by that rule. The record's `termination_terms` block says when its terms
    were read, from where, and the SHA-256 of the text.
  * SECOND READING. 36 of the texts read, drawn with seed 20261206 from the vendors in name
    order, read by a different model. Pass rule, adjudication and corrections as for every
    other vendor field: at least 0.90 first-reading accuracy on at least 15 compared calls,
    unresolved calls counted against, a failed field withheld.

    python3 scripts/vendor_termination_terms.py prepare --store DIR --manifest FILE --run DIR [--second]
    python3 scripts/vendor_termination_terms.py collect --run DIR --model NAME [--second]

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

SEED = 20261206
SECOND_SAMPLE = 36
MIN_WORDS = 400
ROLE = "main"
BLOCK = biv.STAGED["term"]                                         # termination_terms
PRESENCE = biv.staged_fields("term")
NUMBERS = {k: spec[3] for k, spec in biv.TERM_NUMERIC.items()}     # number -> the presence it hangs on
MAX_DAYS = biv.NUMERIC_GROUPS["term"][2]
MAY_BE_NA = {"cure_period", "refund_on_termination_for_cause"}
CAUSE, REFUND = "customer_termination_for_cause", "refund_on_termination_for_cause"


def main_doc(entry):
    for d in entry["documents"]:
        if d["role"] == ROLE and d["words"] >= MIN_WORDS:
            return d
    return None


def prepare(store, manifest, run, second):
    man = {e["vendor"]: e for e in v.load(manifest)["vendors"]}
    records = v.load(v.CORPUS)["vendors"]
    if second:
        pool = sorted((r["vendor"] for r in records if v.in_draw_pool(r, BLOCK)), key=str.lower)
        rng = random.Random(SEED)
        chosen = sorted(rng.sample(pool, min(SECOND_SAMPLE, len(pool))), key=str.lower)
    else:
        chosen = sorted((r["vendor"] for r in records
                         if r.get("v2_assessed") and main_doc(man.get(r["vendor"], {"documents": []}))),
                        key=str.lower)
    order = list(chosen)
    random.Random(SEED + (2 if second else 1)).shuffle(order)
    keymap, batch, load_ = {}, 1, [0, 0]
    for i, name in enumerate(order):
        d = main_doc(man[name])
        text = v._read_store(store, name, ROLE)
        if load_[0] and (load_[0] >= v.BATCH_DOCS or load_[1] + d["words"] > v.BATCH_WORDS):
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + d["words"]]
        b, doc = f"b{batch:02d}", f"vendor_{i + 1:02d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", doc + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: {ROLE} — {d['document']} =====\n{v._wrap(text)}\n\n")
        keymap[doc] = {"vendor": name, "batch": b, "words": d["words"],
                       "text": {k: d[k] for k in ("document", "url", "source", "sha256")}}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump({"keymap": keymap, "second": second}, fh, indent=1)
    print(f"{len(keymap)} main terms in {batch} batches, {sum(k['words'] for k in keymap.values())} words")


_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
for _t, _tw in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2):
    _WORDS[_tw] = _t * 10
    for _o, _ow in enumerate("one two three four five six seven eight nine".split(), 1):
        _WORDS[f"{_tw}-{_ow}"] = _WORDS[f"{_tw} {_ow}"] = _t * 10 + _o
_RE_WORDS = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _WORDS), key=len, reverse=True)) + r")\b")


def days_in(n, quote):
    """Does the quote state this many days (as digits or words; a month is 30 days, a week 7)?"""
    q = re.sub(r"\s+", " ", str(quote or "").lower())
    nums = {int(m) for m in re.findall(r"\b\d{1,3}\b", q)} | {_WORDS[m] for m in _RE_WORDS.findall(q)}
    if "a month" in q or "one month" in q:
        nums.add(1)
    return (n in nums and "day" in q) or (n % 30 == 0 and n // 30 in nums and "month" in q) \
        or (n % 7 == 0 and n // 7 in nums and "week" in q)


def clean(raw, ntext):
    """A reader's JSON -> fields, with a `present` whose quote is not in the text listed, and a
    period that its quote does not state dropped and listed."""
    out, bad = {}, []
    f = raw.get("fields") or {}
    for key in PRESENCE:
        val = f.get(key) if isinstance(f.get(key), dict) else {}
        st = val.get("status")
        if st == "present":
            if v._found(val.get("quote"), ntext):
                out[key] = {"status": "present", "quote": re.sub(r"\s+", " ", val["quote"]).strip(),
                            "quote_source": ROLE}
            else:
                out[key] = {"status": None}
                bad.append(key)
        elif st in ("absent", "unclear") or (st == "not-applicable" and key in MAY_BE_NA):
            out[key] = {"status": st}
        else:
            out[key] = {"status": None}
            bad.append(key)
    if out[CAUSE]["status"] != "present":
        out[REFUND] = {"status": "not-applicable"}          # the rule, whatever the reader said
    elif out[REFUND]["status"] == "not-applicable":
        out[REFUND] = {"status": None}
        bad.append(REFUND)
    if out[CAUSE]["status"] == "present" and out["cure_period"]["status"] == "not-applicable":
        out["cure_period"] = {"status": None}               # a for-cause clause exists
        bad.append("cure_period")
    for key, src in NUMBERS.items():
        n = f.get(key)
        if isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= MAX_DAYS \
                and out[src]["status"] == "present":
            if days_in(n, out[src]["quote"]):
                out[key] = n
            else:
                bad.append(key)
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
        if r["fields"][CAUSE]["status"] != "present":
            r["fields"][REFUND] = {"status": "not-applicable"}
        for key in NUMBERS:
            r["fields"].pop(key, None)
            if key in fields:
                r["fields"][key] = fields[key]
        unclear = [b for b in bad if b not in NUMBERS]
        unstated = [b for b in bad if b in NUMBERS]
        r[BLOCK] = {"read": today, "reader": model, **meta["text"],
                    **({"answer_not_kept_recorded_unclear": unclear} if unclear else {}),
                    **({"period_not_in_its_quote_dropped": unstated} if unstated else {})}
        dropped += len(bad)
    for r in corpus["vendors"]:
        if r.get(BLOCK) or not r.get("v2_assessed"):
            continue
        for key in PRESENCE:
            r["fields"][key] = {"status": "not-applicable" if key == REFUND else "unclear"}
        for key in NUMBERS:
            r["fields"].pop(key, None)
    biv.validate(corpus["vendors"])
    with open(v.CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"{len(got)} main terms recorded; {dropped} answers recorded unclear or dropped for a quote "
          "that is not in the text, a period its quote does not state, or a status the rules exclude")


def collect_second(run, model):
    km, got, missing = read_outputs(run)
    sec = v.load(v.SECOND)
    today = datetime.date.today().isoformat()
    readings = [{"vendor": meta["vendor"], "read": today, "reader_model": model, "documents_read": [ROLE],
                 "segment": None, "ai_product": None, "fields": fields, "quotes_not_found": bad,
                 "supplement": v.TERM_SUPPLEMENT, "texts_read": [{"role": ROLE, **{k: meta["text"][k]
                                                                                for k in ("source", "sha256")}}]}
                for meta, fields, bad in got]
    names = {r["vendor"] for r in readings}
    sec["readings"] = sorted([r for r in sec["readings"]
                              if not (r["vendor"] in names and r.get("supplement") == v.TERM_SUPPLEMENT)]
                             + readings, key=lambda r: (r["vendor"].lower(), r.get("supplement") or ""))
    sec["termination_reading"] = {"seed": SEED, "drawn": SECOND_SAMPLE,
                                  "main_terms_read": sum(1 for r in v.load(v.CORPUS)["vendors"] if v.in_draw_pool(r, BLOCK))}
    v.dump(sec, v.SECOND)
    print(f"{len(readings)} second readings of main terms collected; missing: {missing}")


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
