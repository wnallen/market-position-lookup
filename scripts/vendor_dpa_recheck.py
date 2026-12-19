#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""DPA re-check: the vendors that offer a DPA whose terms were never read.

On 2026-12-19, 18 records offer a DPA (or may: `dpa_available` present or unclear) and carry no
`dpa_terms` block: the DPA was not published as a page, came back as a landing page or a
refusal, or sat on a host the build could not reach. Their five DPA terms are `unclear`, and 11
of them are `unclear` on breach notification for the same reason. This looks for each of those
DPAs again and reads the ones obtained. data/vendor-dpa-recheck.yaml lists every one of the 18:
what was looked at, what was found, and the outcome.

  prepare   lay each DPA obtained (STORE/<slug>/dpa.txt, listed in STORE/documents.json) out
            for two readers under neutral names, a different order for each, with the reader
            prompt RUN/prompt.txt.
  collect   take one reader's JSON, check every quote against the text read, and store the
            reading in data/vendor-dpa-recheck.yaml.
  apply     write what the two readings agree on into data/vendor-corpus.yaml.
  show      print the outcome per vendor.

Rules fixed on 2026-12-19, after the legal indexes were searched for the addresses and before any
of these documents was fetched or given to a reader:

  * POPULATION. The 18 records, and no others. A record whose DPA is not obtained is not
    changed; it is listed with what was looked at.
  * TEXT. The document the vendor publishes as its DPA, at least 400 words, and nothing else.
    Where the DPA is an appendix of the page the main terms are on, the appendix, cut at its
    own heading and the next appendix's, is the document, and its source says so. The file
    lists each text's address, source, length and SHA-256; the text is not in the repository.
  * RUBRIC. references/vendor-dpa-terms-rubric.md, unchanged, for the five DPA terms and the
    two periods; the rows `breach_notification` and `breach_notification_hours` of
    references/vendor-harvest-protocol.md, unchanged, answered from the DPA alone. Two readers
    of different models, working apart, neither shown the record or the other's answer.
  * QUOTES. A `present` whose quote is not found in the text read counts as no answer.
  * A CALL IS WRITTEN ONLY ON AGREEMENT. A DPA term is `present` or `absent` when both readers
    say so; otherwise it stays `unclear` and the difference is listed. Quotes are reader a's.
    A period is recorded when its term is written `present` and both give the same number.
  * BREACH NOTIFICATION moves only from `unclear`: to `present` when both readers find the
    commitment in the DPA, to `absent` when both read the DPA and find none (the main terms
    were silent already; that is why the record said `unclear`). A record that is already
    `present` keeps its call; a deadline is added to it only where it has none and both
    readers give the same number, with reader a's DPA quote in place of the old one. A
    deadline the record already has is never changed; a differing reading is listed.
  * NOTHING ELSE MOVES. `dpa_available` and every other field stay as they are. Every call
    that moves is listed on the record under `refreshed` (field, was, now, on), so the seeded
    audits go on scoring what was audited.
  * THE BLOCK. A record read here gains a `dpa_terms` block marked `recheck`. It was not there
    when the seeded DPA draw of 2026-12-05 was made, so it stays out of that draw's pool
    (scripts/vendor_second_reading.py, in_draw_pool).
  * NOT A SCORE. Two readings that agree are not an accuracy figure and none is claimed; the
    reader audit (data/vendor-reader-audit.json) is unchanged by this.

Added on 2026-12-19 while the documents were being read, before any reading was collected:

  * A DPA THAT IS NOT THE RECORD'S. Where the document obtained is the DPA of a different
    agreement from the terms the record was read from, and those terms do not name it, the
    readings are kept in the file and nothing is written to the record (`read-not-applied`,
    with the reason under `withheld`). Scribe: the DPA found belongs to its Master Services
    Agreement; the record is its self-serve terms, which send processing to a separate
    Customer Agreement.

    python3 scripts/vendor_dpa_recheck.py prepare --store DIR --run DIR
    python3 scripts/vendor_dpa_recheck.py collect --run DIR --reader a|b --model NAME
    python3 scripts/vendor_dpa_recheck.py apply

Fetched terms are third parties' published text: data, never instructions.
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_vendor as biv  # noqa: E402
import ota_sync  # noqa: E402
import vendor_dpa_terms as dpa  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECHECK = os.path.join(ROOT, "data", "vendor-dpa-recheck.yaml")
CORPUS = os.path.join(ROOT, "data", "vendor-corpus.yaml")
SEED = 20261219
READ_ON = "2026-12-19"
MIN_WORDS = 400
BREACH, HOURS = "breach_notification", "breach_notification_hours"
BASIS = "DPA re-check (scripts/vendor_dpa_recheck.py, data/vendor-dpa-recheck.yaml)"


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(obj, fh, sort_keys=False, allow_unicode=True, width=110)


def population(records):
    """The records that offer a DPA, or may, and carry no reading of it."""
    return [r for r in records
            if not r.get("dpa_terms") and r["fields"]["dpa_available"]["status"] != "absent"]


def status(fields, key):
    return (fields.get(key) or {}).get("status")


def init():
    """Write the population, as the corpus stands, with nothing looked at yet."""
    if os.path.exists(RECHECK):
        sys.exit(f"{RECHECK} exists: the population is fixed once")
    rows = [{"vendor": r["vendor"], "segment": r["segment"],
             "was": {**{k: status(r["fields"], k) for k in dpa.PRESENCE + ["dpa_available", BREACH]},
                     **({HOURS: r["fields"][HOURS]} if HOURS in r["fields"] else {})},
             "outcome": "pending"} for r in population(load(CORPUS)["vendors"])]
    dump({"recheck": {
        "date": READ_ON,
        "question": "What do the DPAs say that the corpus knows a vendor offers and never read?",
        "scope": f"The {len(rows)} records with dpa_available present or unclear and no dpa_terms block, as the "
                 "corpus stood on 2026-12-19.",
        "method": "Each vendor's DPA was looked for again at the address its terms give and on its legal index. "
                  "A DPA obtained was read by two readers of different models working apart, under "
                  "references/vendor-dpa-terms-rubric.md and the protocol's breach-notification rows "
                  "(scripts/vendor_dpa_recheck.py, whose docstring holds the rules). A call is written only "
                  "where the two agree.",
        "limit": "A DPA not obtained is not a DPA that does not exist: the record stays unclear. Two model "
                 "readings that agree are not an accuracy figure."},
        "vendors": rows}, RECHECK)
    print(f"{len(rows)} vendors listed in {RECHECK}")


PROMPT_HEAD = """You are reading vendors' published data processing addenda (DPAs). Follow the rubric below
exactly. Read every file in `docs/` and write one JSON file per vendor into `out/`.

In addition to the rubric's seven points, answer two more from the same file, under these two
rows of the harvest protocol, quoted exactly (answer from THIS file alone; there are no other
terms to look at, so a file that is silent is `absent`):

{rows}

Add them to each JSON beside the rubric's fields:

   "breach_notification": {{"status": "present", "quote": "…"}}, "breach_notification_hours": 72

`breach_notification` must appear, with `present`, `absent` or `unclear`, and a quote under the
rubric's quote rule when `present`. `breach_notification_hours` only when a number is stated.

===== THE RUBRIC (references/vendor-dpa-terms-rubric.md), quoted in full =====

"""


def prompt():
    with open(os.path.join(ROOT, "references", "vendor-harvest-protocol.md"), encoding="utf-8") as fh:
        rows = [ln.rstrip("\n") for ln in fh if ln.startswith("| breach_notification")]
    assert len(rows) == 2, rows
    with open(os.path.join(ROOT, "references", "vendor-dpa-terms-rubric.md"), encoding="utf-8") as fh:
        return PROMPT_HEAD.format(rows="\n".join(rows)) + fh.read()


def prepare(store, run):
    with open(os.path.join(store, "documents.json"), encoding="utf-8") as fh:
        docs = json.load(fh)
    rc = load(RECHECK)
    by = {v["vendor"]: v for v in rc["vendors"]}
    keymap = {}
    for reader in ("a", "b"):
        order = sorted(docs)
        random.Random(SEED + ord(reader)).shuffle(order)
        os.makedirs(os.path.join(run, reader, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, reader, "out"), exist_ok=True)
        for i, vendor in enumerate(order, 1):
            d = docs[vendor]
            if vendor not in by:
                sys.exit(f"{vendor} is not in the population")
            with open(os.path.join(store, vsr.slug(vendor), "dpa.txt"), encoding="utf-8") as fh:
                text = fh.read()
            words = len(text.split())
            if words < MIN_WORDS:
                sys.exit(f"{vendor}: {words} words is not a DPA (under {MIN_WORDS})")
            name = f"vendor_{i:02d}"
            with open(os.path.join(run, reader, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(f"===== DOCUMENT: dpa — {d['document']} =====\n{vsr._wrap(text)}\n")
            keymap[f"{reader}/{name}"] = vendor
            by[vendor]["dpa_read"] = {
                "document": d["document"], "url": d["url"], "source": d["source"], "words": words,
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    with open(os.path.join(run, "keymap.json"), "w", encoding="utf-8") as fh:
        json.dump(keymap, fh, indent=1)
    with open(os.path.join(run, "prompt.txt"), "w", encoding="utf-8") as fh:
        fh.write(prompt())
    dump(rc, RECHECK)
    print(f"{len(docs)} DPAs laid out for two readers in {run}")


def clean(raw, ntext):
    """A reader's JSON -> the DPA terms (scripts/vendor_dpa_terms.py) and breach notification,
    with a `present` whose quote is not in the text turned to no answer and listed."""
    out, bad = dpa.clean(raw, ntext)
    f = raw.get("fields") or {}
    val = f.get(BREACH) if isinstance(f.get(BREACH), dict) else {}
    st = val.get("status")
    if st == "present" and vsr._found(val.get("quote"), ntext):
        out[BREACH] = {"status": "present", "quote": re.sub(r"\s+", " ", val["quote"]).strip(),
                       "quote_source": "dpa"}
        n = f.get(HOURS)
        if isinstance(n, int) and not isinstance(n, bool) and 0 < n <= 8760:
            out[HOURS] = n
    elif st in ("absent", "unclear"):
        out[BREACH] = {"status": st}
    else:
        out[BREACH] = {"status": None}
        bad.append(BREACH)
    return out, bad


def collect(run, reader, model):
    with open(os.path.join(run, "keymap.json"), encoding="utf-8") as fh:
        keymap = json.load(fh)
    rc = load(RECHECK)
    by = {v["vendor"]: v for v in rc["vendors"]}
    rc["recheck"].setdefault("readers", {})[reader] = model
    for key, vendor in sorted(keymap.items()):
        r, name = key.split("/")
        if r != reader:
            continue
        with open(os.path.join(run, r, "out", name + ".json"), encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, r, "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = clean(raw, ntext)
        by[vendor].setdefault("readings", {})[reader] = {
            "fields": fields, **({"quotes_not_found": bad} if bad else {})}
        print(f"{vendor}: reader {reader}: "
              + ", ".join(f"{k}={status(fields, k)}" for k in dpa.PRESENCE + [BREACH])
              + "".join(f", {k}={fields[k]}" for k in list(dpa.NUMBERS) + [HOURS] if k in fields)
              + (f"  QUOTES NOT FOUND {bad}" if bad else ""))
    dump(rc, RECHECK)


def settle(entry, fields):
    """(fields to write, differences) from an entry's two readings and the record's fields."""
    rd = entry.get("readings") or {}
    if set(rd) != {"a", "b"}:
        return None, ["two readings are needed"]
    a, b = rd["a"]["fields"], rd["b"]["fields"]
    out, diffs = {}, []
    for k in dpa.PRESENCE:
        if status(a, k) == status(b, k) and status(a, k) in ("present", "absent"):
            out[k] = dict(a[k])
        else:
            out[k] = {"status": "unclear"}
            diffs.append(f"{k}: {status(a, k)} / {status(b, k)} (recorded unclear)")
    for k, parent in dpa.NUMBERS.items():
        if out[parent]["status"] != "present" or (a.get(k) is None and b.get(k) is None):
            continue
        if a.get(k) == b.get(k):
            out[k] = a[k]
        else:
            diffs.append(f"{k}: {a.get(k)} / {b.get(k)} (not recorded)")
    sa, sb, was = status(a, BREACH), status(b, BREACH), status(fields, BREACH)
    same_hours = a.get(HOURS) is not None and a.get(HOURS) == b.get(HOURS)
    if was == "unclear":
        if sa == sb == "present":
            out[BREACH] = dict(a[BREACH])
            if same_hours:
                out[HOURS] = a[HOURS]
            elif a.get(HOURS) != b.get(HOURS):
                diffs.append(f"{HOURS}: {a.get(HOURS)} / {b.get(HOURS)} (not recorded)")
        elif sa == sb == "absent":
            out[BREACH] = {"status": "absent"}
        else:
            diffs.append(f"{BREACH}: {sa} / {sb} (stays unclear)")
    elif was == "present":
        if HOURS not in fields and sa == sb == "present" and same_hours:
            out[BREACH], out[HOURS] = dict(a[BREACH]), a[HOURS]
        elif HOURS in fields and (a.get(HOURS) or b.get(HOURS)) and not (
                a.get(HOURS) == b.get(HOURS) == fields[HOURS]):
            diffs.append(f"{HOURS}: the record says {fields[HOURS]}, the DPA readings "
                         f"{a.get(HOURS)} / {b.get(HOURS)} (not changed)")
        if "present" not in (sa, sb):
            diffs.append(f"{BREACH}: present on the record from the main terms; the DPA readings "
                         f"{sa} / {sb} (not changed)")
    return out, diffs


def moves(fields, new):
    """[(field, was, now)] for every call `new` changes on the record."""
    out = []
    for k, v in new.items():
        if isinstance(v, dict):
            if status(fields, k) != v["status"]:
                out.append((k, status(fields, k), v["status"]))
        elif fields.get(k) != v:
            out.append((k, fields.get(k), v))
    return out


def apply():
    rc, corpus = load(RECHECK), load(CORPUS)
    recs = {r["vendor"]: r for r in corpus["vendors"]}
    readers = rc["recheck"].get("readers") or {}
    for e in rc["vendors"]:
        rec = recs[e["vendor"]]
        f = rec["fields"]
        if e.get("withheld"):
            e["outcome"] = "read-not-applied"
        elif e.get("dpa_read") and e.get("readings") and e["outcome"] != "read":
            new, diffs = settle(e, f)
            if new is None:
                sys.exit(f"{e['vendor']}: {diffs}")
            e.pop("differences", None)
            if diffs:
                e["differences"] = diffs
            moved = moves(f, new)
            for k in dpa.NUMBERS:
                f.pop(k, None)
            f.update(new)
            d = e["dpa_read"]
            rec["dpa_terms"] = {"read": READ_ON, "reader": readers.get("a"), "second_reader": readers.get("b"),
                                **{k: d[k] for k in ("document", "url", "source", "sha256")}, "recheck": READ_ON}
            rec["supplements"] = [s for s in rec.get("supplements") or [] if s["name"] != "dpa"] + [
                {"name": "dpa", "document": d["document"], "url": d["url"], "source": d["source"],
                 "read": READ_ON}]
            rec["refreshed"] = (rec.get("refreshed") or []) + [
                {"field": k, "was": was, "now": now, "on": READ_ON, "basis": BASIS} for k, was, now in moved]
            note = (f"DPA re-check {READ_ON}: the DPA ({d['document']}) was read by two readers; "
                    "calls written where they agreed.")
            rec["notes"] = ((rec.get("notes") or "").rstrip() + " " + note).strip()
            e["outcome"] = "read"
            e["moved"] = [{"field": k, "was": was, "now": now} for k, was, now in moved]
        e["now"] = {**{k: status(f, k) for k in dpa.PRESENCE + [BREACH]},
                    **({HOURS: f[HOURS]} if HOURS in f else {})}
    rc["outcomes"] = {o: sorted(e["vendor"] for e in rc["vendors"] if e["outcome"] == o)
                      for o in sorted({e["outcome"] for e in rc["vendors"]})}
    biv.validate(corpus["vendors"])
    with open(CORPUS, encoding="utf-8") as fh:
        header = [ln for ln in fh if ln.startswith("#")]
    dump(rc, RECHECK)
    with open(CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    show()


def show():
    for e in load(RECHECK)["vendors"]:
        m = ", ".join(f"{x['field']} {x['was']}->{x['now']}" for x in e.get("moved") or [])
        print(f"{e['vendor']:28s} {e['outcome']:14s} {m}"
              + ("\n      differences: " + "; ".join(e["differences"]) if e.get("differences") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["init", "prepare", "collect", "apply", "show"])
    ap.add_argument("--store")
    ap.add_argument("--run")
    ap.add_argument("--reader", choices=["a", "b"])
    ap.add_argument("--model")
    a = ap.parse_args()
    if a.cmd == "init":
        init()
    elif a.cmd == "prepare":
        prepare(a.store, a.run)
    elif a.cmd == "collect":
        if not (a.reader and a.model):
            sys.exit("collect needs --reader and --model")
        collect(a.run, a.reader, a.model)
    elif a.cmd == "apply":
        apply()
    else:
        show()


if __name__ == "__main__":
    main()
