#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""SLA re-check: did a vendor scored without an SLA publish one in a separate document?

66 records say `sla_commitment: absent` and 5 say `unclear`. An `absent` read from the main
terms is right about the main terms; it is wrong about the vendor when the SLA sits on a page
of its own that the terms do not link. On 2026-12-19 the vendors' legal indexes were searched
for such a page for the 18 enterprise `absent` records and the 5 `unclear` ones (23 vendors).
data/vendor-sla-recheck.yaml lists every one of them: what was looked at, what was found, and
the outcome. This script handles the few where a document was found and read.

  prepare   lay each SLA document found (STORE/<slug>/sla.txt, listed in STORE/documents.json)
            out for the readers under neutral names, a different order for each reader.
  collect   take one reader's JSON, check every quote against the text read, and store the
            reading in data/vendor-sla-recheck.yaml.
  apply     write the records the two readings agree on into data/vendor-corpus.yaml.
  show      print the outcome per vendor.

Rules fixed on 2026-12-19, before any of these documents was given to a reader:

  * RUBRIC. references/vendor-sla-supplement-rubric.md, unchanged, with the protocol's SLA
    conventions. Two readers, working apart, neither shown the record or the other's answer.
  * QUOTES. A `present` whose quote is not found in the text read counts as no answer.
  * A RECORD CHANGES ONLY ON AGREEMENT. `sla_commitment` becomes `present` when both readers
    say `present` and give the same percentage. Each detail (sole remedy, termination right,
    plan scope, largest credit) is written where the two agree; where they differ the status is
    `unclear` (a number or the plan scope: the more cautious reading, and the difference is
    listed). Quotes are the first reader's. Where the readers do not agree that there is a
    quantified commitment the record is not changed and the vendor is listed as `split`.
  * NOTHING ELSE MOVES. An `absent` with no document found stays `absent`; a vendor whose SLA
    is said to exist but could not be read is `unclear`, as the protocol has it. A page that
    describes an SLA without being the SLA (a help article) is not a reading of it.
  * NOT A SCORE. Two readings that agree are not an accuracy figure and none is claimed; the
    corpus's reader audit (data/vendor-reader-audit.json) is unchanged by this.

    python3 scripts/vendor_sla_recheck.py prepare --store DIR --run DIR
    python3 scripts/vendor_sla_recheck.py collect --run DIR --reader a|b
    python3 scripts/vendor_sla_recheck.py apply
"""
import argparse
import hashlib
import json
import os
import random
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_vendor as biv  # noqa: E402
import ota_sync  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECHECK = os.path.join(ROOT, "data", "vendor-sla-recheck.yaml")
CORPUS = os.path.join(ROOT, "data", "vendor-corpus.yaml")
SEED = 20261219
READ_ON = "2026-12-19"
STATUS = ("sla_commitment", "sla_credits_sole_remedy", "sla_termination_right")
DETAIL = ("sla_uptime_pct", "sla_max_credit_pct", "sla_plan_scope")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(obj, fh, sort_keys=False, allow_unicode=True, width=110)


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
            with open(os.path.join(store, vsr.slug(vendor), "sla.txt"), encoding="utf-8") as fh:
                text = fh.read()
            wrapped = f"===== DOCUMENT: sla — {d['document']} =====\n{vsr._wrap(text)}\n"
            name = f"vendor_{i:02d}"
            with open(os.path.join(run, reader, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(wrapped)
            keymap[f"{reader}/{name}"] = vendor
            by[vendor]["sla_read"] = {
                "document": d["document"], "url": d["url"], "source": d["source"],
                "words": len(text.split()),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    with open(os.path.join(run, "keymap.json"), "w", encoding="utf-8") as fh:
        json.dump(keymap, fh, indent=1)
    dump(rc, RECHECK)
    print(f"{len(docs)} documents laid out for two readers in {run}")


def collect(run, reader):
    with open(os.path.join(run, "keymap.json"), encoding="utf-8") as fh:
        keymap = json.load(fh)
    rc = load(RECHECK)
    by = {v["vendor"]: v for v in rc["vendors"]}
    for key, vendor in sorted(keymap.items()):
        r, name = key.split("/")
        if r != reader:
            continue
        with open(os.path.join(run, r, "out", name + ".json"), encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, r, "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = vsr._clean_reading(raw, ntext)
        fields = {k: v for k, v in fields.items() if k in STATUS + DETAIL}
        by[vendor].setdefault("readings", {})[reader] = {
            "fields": fields, **({"quotes_not_found": bad} if bad else {})}
        print(f"{vendor}: reader {reader}: "
              + ", ".join(f"{k}={(fields.get(k) or {}).get('status')}" for k in STATUS)
              + "".join(f", {k}={fields[k]}" for k in DETAIL if k in fields)
              + (f"  QUOTES NOT FOUND {bad}" if bad else ""))
    dump(rc, RECHECK)


def settle(entry):
    """(fields to write, differences) from an entry's two readings; (None, why) when they
    do not agree that there is a quantified commitment."""
    rd = entry.get("readings") or {}
    if set(rd) != {"a", "b"}:
        return None, ["two readings are needed"]
    a, b = rd["a"]["fields"], rd["b"]["fields"]

    def st(f, k):
        return (f.get(k) or {}).get("status")
    if not (st(a, "sla_commitment") == st(b, "sla_commitment") == "present"):
        return None, [f"sla_commitment: {st(a, 'sla_commitment')} / {st(b, 'sla_commitment')}"]
    if a.get("sla_uptime_pct") is None or a.get("sla_uptime_pct") != b.get("sla_uptime_pct"):
        return None, [f"sla_uptime_pct: {a.get('sla_uptime_pct')} / {b.get('sla_uptime_pct')}"]
    out = {"sla_commitment": {**a["sla_commitment"], "quote_source": "sla"},
           "sla_uptime_pct": a["sla_uptime_pct"]}
    diffs = []
    for k in ("sla_credits_sole_remedy", "sla_termination_right"):
        if st(a, k) == st(b, k) and st(a, k) in ("present", "absent"):
            out[k] = {**a[k], "quote_source": "sla"} if st(a, k) == "present" else {"status": "absent"}
        else:
            out[k] = {"status": "unclear"}
            diffs.append(f"{k}: {st(a, k)} / {st(b, k)}")
    sa, sb = a.get("sla_plan_scope"), b.get("sla_plan_scope")
    out["sla_plan_scope"] = sa if sa == sb and sa else "plan-gated"
    if sa != sb or not sa:
        diffs.append(f"sla_plan_scope: {sa} / {sb} (recorded plan-gated, the narrower reading)")
    ca, cb = a.get("sla_max_credit_pct"), b.get("sla_max_credit_pct")
    if ca is not None and ca == cb:
        out["sla_max_credit_pct"] = ca
    elif ca != cb:
        diffs.append(f"sla_max_credit_pct: {ca} / {cb} (not recorded)")
    return out, diffs


def apply():
    rc, corpus = load(RECHECK), load(CORPUS)
    recs = {r["vendor"]: r for r in corpus["vendors"]}
    for e in rc["vendors"]:
        rec, f = recs[e["vendor"]], recs[e["vendor"]]["fields"]
        if e.get("sla_read") and e.get("readings"):
            fields, diffs = settle(e)
            if fields is None:
                e["outcome"], e["differences"] = "split", diffs
            else:
                e["outcome"] = "present"
                e.pop("differences", None)
                if diffs:
                    e["differences"] = diffs
                for k in STATUS + DETAIL:
                    f.pop(k, None)
                f.update(fields)
                d = e["sla_read"]
                rec["sla_document"] = d["document"]
                rec["supplements"] = [s for s in rec.get("supplements") or [] if s["name"] != "sla"] + [
                    {"name": "sla", "document": d["document"], "url": d["url"],
                     "source": d["source"], "read": READ_ON}]
        if e["outcome"] == "unclear" and f["sla_commitment"]["status"] == "absent":
            f["sla_commitment"] = {"status": "unclear"}
            f["sla_credits_sole_remedy"] = {"status": "unclear"}
        note = e.get("record_note")
        if note and note not in (rec.get("notes") or ""):
            rec["notes"] = ((rec.get("notes") or "").rstrip() + " " + note).strip()
        e["now"] = f["sla_commitment"]["status"]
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
    rc = load(RECHECK)
    for e in rc["vendors"]:
        print(f"{e['vendor']:14s} {e['was']:8s} -> {e.get('now', '?'):8s} {e['outcome']}"
              + ("  " + "; ".join(e["differences"]) if e.get("differences") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["prepare", "collect", "apply", "show"])
    ap.add_argument("--store")
    ap.add_argument("--run")
    ap.add_argument("--reader", choices=["a", "b"])
    a = ap.parse_args()
    if a.cmd == "prepare":
        prepare(a.store, a.run)
    elif a.cmd == "collect":
        collect(a.run, a.reader)
    elif a.cmd == "apply":
        apply()
    else:
        show()


if __name__ == "__main__":
    main()
