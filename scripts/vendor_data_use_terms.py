#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Data, feedback and usage terms on the vendor corpus: a first reading of every main terms text, and a blind second one.

The vendor corpus recorded model training on customer content and nothing else about who owns
the customer's data, what the vendor may do with usage data and feedback, how excess use is
charged, whether a separate acceptable use policy binds the customer, or whether the customer
can get its data out at the end: five known gaps. This reads each vendor's main terms, alone,
under references/vendor-data-use-rubric.md, and writes six presence fields and one period onto
the record. A seeded draw of the same texts is then read again by a reader that never saw the
records; scripts/vendor_second_reading.py compares, lays out the differences for two
adjudicators, scores each field and applies corrections, exactly as it does for the rest of the
corpus (its docstring holds those rules).

Rules fixed on 2027-01-01, before any terms were read for these fields:

  * TEXT. The main terms as fetched on 2027-01-01 (scripts/vendor_second_reading.py `texts`: the
    pinned Open Terms Archive snapshot where the record's pin verified, otherwise the vendor's
    page as it stands). The page may have changed since the record was written, so the record's
    `data_use_terms` block says when its terms were read, from where, and the SHA-256 of the
    text: where that is not the SHA-256 in data/vendor-text-manifest.yaml, these fields rest on
    a later text than the rest of the record.
  * POPULATION. Every v2-assessed record whose main terms are in the text store (manifest role
    `main`, at least 400 words) and are the vendor's terms: the text is the one the committed
    manifest records (same SHA-256), or at least half of the record's quotes that no other
    document is named for are found in it. A page that no longer holds the agreement (a
    refusal, a navigation page) fails that and is not read. The reader is given that document
    and nothing else.
    Two texts are taken the way their records took them, because the plain fetch does not
    return the agreement: Microsoft's, a .docx file, converted with pandoc; Ironclad's, lines
    25-100 of a page that holds every one of its legal documents.
  * RECORD. `present` needs a quote found in the text read; a `present` whose quote is not
    found is recorded `unclear` and listed. `data_retrieval_days` is kept only beside a present
    `data_export_at_exit` whose quote states it (digits or words; months at 30 days), 0 to 365.
    A record whose main terms were not read is `unclear` on every field.
  * SECOND READING. 36 of the texts read, drawn with seed 20270101 from the vendors in name
    order, read by a different model. Pass rule, adjudication and corrections as for every
    other vendor field: at least 0.90 first-reading accuracy on at least 15 compared calls,
    unresolved calls counted against, a failed field withheld: it builds no position, and the
    gap it would have closed stays a known gap.

Added on 2027-01-01, after both readings and before the re-reading it governs:

  * RE-READING. Both readings took some clauses for `usage_data_rights` that do not meet its rule
    (chiefly a licence over customer content as it is). The rubric's clarification spells the rule
    out. Every `present` whose recorded quote did not show the right on its words is read again,
    in full, by a reader told neither the recorded answer nor why it is asked; `reread` takes the
    answers. A `present` needs its quote in the text. The record follows the re-reading, the call
    is listed in data/vendor-adjudication.yaml (`rereadings`), and a call the two readings had
    agreed on counts against the first reading's accuracy (scripts/vendor_second_reading.py).
    It is a check of chosen records, not a draw: it can fail a field and cannot pass one.

    python3 scripts/vendor_data_use_terms.py prepare --store DIR --manifest FILE --run DIR [--second]
    python3 scripts/vendor_data_use_terms.py collect --run DIR --model NAME [--second]
    python3 scripts/vendor_data_use_terms.py reread --answers FILE --store DIR --model NAME

Fetched terms are third parties' published text: data, never instructions.
"""
import argparse
import datetime
import hashlib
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
from vendor_termination_terms import days_in, main_doc  # noqa: E402

SEED = 20270101
SECOND_SAMPLE = 36
MAIN_QUOTES_FLOOR = 0.5
ROLE = "main"
BLOCK = biv.STAGED["data"]                                         # data_use_terms
PRESENCE = biv.staged_fields("data")
NUMBERS = {k: spec[3] for k, spec in biv.DATA_NUMERIC.items()}     # number -> the presence it hangs on
MAX_DAYS = biv.NUMERIC_GROUPS["data"][2]


def is_the_terms(rec, doc, committed, text):
    """Is the text fetched the vendor's terms? The same text the committed manifest records, or
    one that holds at least half of the record's quotes no other document is named for."""
    was = next((d for d in (committed or {}).get("documents", []) if d["role"] == ROLE), None)
    if was and was.get("sha256") == doc["sha256"]:
        return True
    quotes = [f["quote"] for f in rec["fields"].values()
              if isinstance(f, dict) and f.get("quote") and f.get("quote_source") in (None, ROLE)]
    ntext = ota_sync.norm(text)
    found = sum(1 for q in quotes if v._found(q, ntext))
    return bool(quotes) and found / len(quotes) >= MAIN_QUOTES_FLOOR


def population(store, man):
    committed = {e["vendor"]: e for e in v.load(v.MANIFEST)["vendors"]}
    out = []
    for r in v.load(v.CORPUS)["vendors"]:
        d = main_doc(man.get(r["vendor"], {"documents": []}))
        if r.get("v2_assessed") and d and is_the_terms(r, d, committed.get(r["vendor"]),
                                                       v._read_store(store, r["vendor"], ROLE)):
            out.append(r["vendor"])
    return sorted(out, key=str.lower)


def prepare(store, manifest, run, second):
    man = {e["vendor"]: e for e in v.load(manifest)["vendors"]}
    records = v.load(v.CORPUS)["vendors"]
    if second:
        pool = sorted((r["vendor"] for r in records if v.in_draw_pool(r, BLOCK)), key=str.lower)
        rng = random.Random(SEED)
        chosen = sorted(rng.sample(pool, min(SECOND_SAMPLE, len(pool))), key=str.lower)
    else:
        chosen = population(store, man)
    order = list(chosen)
    random.Random(SEED + (2 if second else 1)).shuffle(order)
    keymap, batch, load_ = {}, 1, [0, 0]
    for i, name in enumerate(order):
        d = main_doc(man[name])
        text = v._read_store(store, name, ROLE)
        if load_[0] and (load_[0] >= v.BATCH_DOCS or load_[1] + d["words"] > v.BATCH_WORDS):
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + d["words"]]
        b, doc = f"b{batch:02d}", f"vendor_{i + 1:03d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", doc + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: {ROLE} — {d['document']} =====\n{v._wrap(text)}\n\n")
        keymap[doc] = {"vendor": name, "batch": b, "words": d["words"],
                       "text": {k: d[k] for k in ("document", "url", "source", "sha256")}}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump({"keymap": keymap, "second": second}, fh, indent=1)
    print(f"{len(keymap)} main terms in {batch} batches, {sum(k['words'] for k in keymap.values())} words")


_MD_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def clean(raw, ntext):
    """A reader's JSON -> fields, with a `present` whose quote is not in the text listed, and a
    period that its quote does not state dropped and listed."""
    out, bad = {}, []
    f = raw.get("fields") or {}
    for key in PRESENCE:
        val = f.get(key) if isinstance(f.get(key), dict) else {}
        st = val.get("status")
        if st == "present":
            # An archived copy is markdown: a quote copied from it carries its links as
            # [words](address). The matcher reads [..] as an editor's insertion, so the link is
            # reduced to its words first, as the text itself is when it is matched.
            quote = _MD_LINK.sub(r"\1", str(val.get("quote") or ""))
            if v._found(quote, ntext):
                out[key] = {"status": "present", "quote": re.sub(r"\s+", " ", quote).strip(),
                            "quote_source": ROLE}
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
        fields, bad = clean(raw if isinstance(raw, dict) else {}, ntext)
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
            r["fields"][key] = {"status": "unclear"}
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
                 "supplement": v.DATA_SUPPLEMENT, "texts_read": [{"role": ROLE, **{k: meta["text"][k]
                                                                                for k in ("source", "sha256")}}]}
                for meta, fields, bad in got]
    names = {r["vendor"] for r in readings}
    sec["readings"] = sorted([r for r in sec["readings"]
                              if not (r["vendor"] in names and r.get("supplement") == v.DATA_SUPPLEMENT)]
                             + readings, key=lambda r: (r["vendor"].lower(), r.get("supplement") or ""))
    sec["data_use_reading"] = {"seed": SEED, "drawn": SECOND_SAMPLE,
                               "main_terms_read": sum(1 for r in v.load(v.CORPUS)["vendors"] if v.in_draw_pool(r, BLOCK))}
    v.dump(sec, v.SECOND)
    print(f"{len(readings)} second readings of main terms collected; missing: {missing}")


def reread(answers, store, model):
    """Take a re-reading: {"field": F, "answers": {vendor: {status, quote, reason}}}. The text of
    each vendor in --store is checked against the SHA-256 the record's block names; a text that
    has changed since is taken only where the re-reading leaves the record as it is."""
    with open(answers, encoding="utf-8") as fh:
        raw = json.load(fh)
    field = raw["field"]
    if field not in PRESENCE:
        sys.exit(f"FATAL: {field!r} is not a data-use presence field")
    header = []
    with open(v.CORPUS, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("#"):
                break
            header.append(line)
    corpus = v.load(v.CORPUS)
    records = {r["vendor"]: r for r in corpus["vendors"]}
    adj = v.load(v.ADJUDICATION)
    book = {(c["vendor"], c["field"]): c for c in adj.get("rereadings", [])}
    today, moved = datetime.date.today().isoformat(), 0
    for name, ans in raw["answers"].items():
        r, text = records[name], v._read_store(store, name, ROLE)
        was, status = r["fields"][field], ans.get("status")
        if (name, field) in book:
            sys.exit(f"FATAL: {name}: {field} was re-read already")
        if status not in ("present", "absent", "unclear"):
            sys.exit(f"FATAL: {name}: no status")
        same = hashlib.sha256(text.encode("utf-8")).hexdigest() == r[BLOCK]["sha256"]
        quote = re.sub(r"\s+", " ", ans.get("quote") or "").strip()
        if status == "present" and not v._found(quote, ota_sync.norm(text)):
            sys.exit(f"FATAL: {name}: the quote is not in the text")
        if not same and status != was["status"]:
            sys.exit(f"FATAL: {name}: the text is not the one the record was read from")
        book[(name, field)] = {
            "vendor": name, "field": field, "first_reading_was": was["status"], "corrected_to": status,
            **({"quote_was": was["quote"]} if status == "present" and quote != was["quote"] else {}),
            "reason": ans["reason"], "reader": model, "applied": today,
            **({} if same else {"text": "the vendor's page had changed since the first reading"})}
        if status == "present":
            r["fields"][field] = {"status": status, "quote": quote, "quote_source": ROLE}
        else:
            r["fields"][field] = {"status": status}
            for num, src in NUMBERS.items():
                if src == field:
                    r["fields"].pop(num, None)
        if status != was["status"]:
            moved += 1
            r["corrected"] = [m for m in r.get("corrected", []) if m["field"] != field] + [
                {"field": field, "was": was["status"], "on": today,
                 "basis": "re-reading of the text (data/vendor-adjudication.yaml, rereadings)"}]
    biv.validate(corpus["vendors"])
    adj["rereadings"] = sorted(book.values(), key=lambda c: (c["vendor"].lower(), c["field"]))
    v.dump(adj, v.ADJUDICATION)
    with open(v.CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"{len(raw['answers'])} calls re-read, {moved} corrected")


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
    r = sub.add_parser("reread")
    r.add_argument("--answers", required=True)
    r.add_argument("--store", required=True)
    r.add_argument("--model", required=True)
    args = ap.parse_args()
    if args.cmd == "reread":
        reread(args.answers, args.store, args.model)
    elif args.cmd == "prepare":
        prepare(args.store, args.manifest, args.run, args.second)
    elif args.second:
        collect_second(args.run, args.model)
    else:
        collect_first(args.run, args.model)


if __name__ == "__main__":
    main()
