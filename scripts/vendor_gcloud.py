#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Corpus vendors' G-Cloud 15 supplier terms, read beside their public terms.

The UK Digital Marketplace publishes, for every G-Cloud 15 service, the supplier's terms as
a PDF. Ten vendors of the vendor corpus are themselves G-Cloud 15 suppliers (most are sold
there only through resellers, whose terms are not the vendor's). Their supplier terms were
read under the fixed second-reading rubric (references/vendor-second-reading-rubric.md) and
each field is set beside the vendor's corpus record.

These are NAMED CASES, like the signed agreements: one vendor's paper for the UK public
sector, beside its general public terms. They enter no denominator and move no figure. A
supplier's terms sit under the G-Cloud call-off contract, which overrides them where the two
conflict, so a term here is the vendor's offer, not what a buyer ends up with.

    python3 scripts/vendor_gcloud.py fetch   --store <dir>     # PDFs by pinned URL; sha256 checked
    python3 scripts/vendor_gcloud.py prepare --store <dir> --run <dir> [--new]   # needs pdftotext
    python3 scripts/vendor_gcloud.py collect --run <dir>
    python3 scripts/vendor_gcloud.py show [VENDOR]

Rules fixed before reading:
  * a vendor is matched to a supplier by name and by the supplier being the vendor's own
    company, not a reseller or a namesake; the match list is in the manifest;
  * one document per vendor: the terms PDF attached to the most services, or for a vendor
    with one PDF per product, its core product's; the manifest names the service;
  * a `present` whose quote is not found in the text is not counted either way;
  * a field is compared only where both readings are decided (present or absent, or a
    stated value); `answers` marks a field the corpus record leaves unclear or unread and
    the G-Cloud terms decide.
  * supplier terms are often an overlay that sends the rest to the vendor's general terms by
    link. So a term the reader did not find here is recorded as "not in this document" and
    never as a move away from the corpus record: only a term that IS here, with its quote,
    or a stated value, can differ from or add to the record.

Added on 2026-12-20, before any of these documents was read. The rules above are unchanged:
  * OUTSIDE THE CORPUS. A vendor whose public terms the corpus could not obtain, or holds only
    as signed agreements, and which is itself a G-Cloud 15 supplier, is read the same way
    under the same rubric. Its manifest entry has `corpus_record: null` and says why under
    `outside_corpus`. There is no record to set it beside, so its reading carries no
    `against_corpus_record`; `show` prints what the document decides. It is one vendor's UK
    public-sector paper and stands for nothing else: it is not a vendor record, enters no
    denominator, and is never a substitute for the vendor's own published terms.
  * LATER READINGS ARE ADDED. `prepare --new` lays out only the manifest entries that have no
    reading yet, and `collect` keeps every reading already in the file as it stands (the
    comparison with the corpus record is recomputed for all, as the test does).
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vendor_second_reading as vsr  # noqa: E402
import ota_sync  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
MANIFEST = os.path.join(DATA, "vendor-gcloud-manifest.yaml")
READINGS = os.path.join(DATA, "vendor-gcloud-readings.yaml")
HOST = "https://assets.applytosupply.digitalmarketplace.service.gov.uk/"
MAX_BYTES = 8_000_000
BATCHES = {"b01": 40000, "b02": 40000}      # words per shared batch; a longer document reads alone


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _hex(s, n=64):
    """True where `s` is `n` lower-case hex digits: it names a file, so nothing else will do."""
    return isinstance(s, str) and len(s) == n and not set(s) - set("0123456789abcdef")


def _pdf(store, e):
    if not _hex(e["sha256"]):
        sys.exit(f"FATAL: not a SHA-256 in the manifest: {e['sha256']!r}")
    return os.path.join(store, e["sha256"][:16] + ".pdf")


def fetch(store):
    os.makedirs(store, exist_ok=True)
    for e in load(MANIFEST)["vendors"]:
        if not e["url"].startswith(HOST):
            sys.exit(f"{e['vendor']}: not a Digital Marketplace asset URL")
        path = _pdf(store, e)
        if not os.path.exists(path):
            subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "--max-filesize",
                            str(MAX_BYTES), "-m", "120", "-o", path, "--", e["url"]], check=True,
                           timeout=vsr.CURL_SECONDS)
        with open(path, "rb") as fh:
            got = hashlib.sha256(fh.read()).hexdigest()
        if got != e["sha256"]:
            sys.exit(f"{e['vendor']}: the PDF has changed since it was read ({got[:12]} for {e['sha256'][:12]})")
        print(f"{e['vendor']}: ok")


def _text(store, e):
    return vsr.tool_text(["pdftotext", "-layout", vsr.pinned(_pdf(store, e), e["sha256"], e["vendor"]), "-"], check=True)


def prepare(store, run, new=False):
    keymap, shared, nxt = {}, {b: 0 for b in BATCHES}, len(BATCHES) + 1
    have = {r["vendor"] for r in load(READINGS)["readings"]} if new and os.path.exists(READINGS) else set()
    for i, e in enumerate(load(MANIFEST)["vendors"]):
        if e["vendor"] in have:
            continue
        text = _text(store, e)
        words = len(text.split())
        batch = next((b for b in BATCHES if shared[b] + words <= BATCHES[b]), None)
        if batch:
            shared[batch] += words
        else:
            batch, nxt = f"b{nxt:02d}", nxt + 1
        name = f"vendor_{i + 1:02d}"
        for d in ("docs", "out"):
            os.makedirs(os.path.join(run, batch, d), exist_ok=True)
        with open(os.path.join(run, batch, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: main — {e['title']} =====\n{vsr._wrap(text)}\n")
        keymap[name] = {"vendor": e["vendor"], "batch": batch, "words": words}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    print({k: (v["vendor"], v["batch"], v["words"]) for k, v in keymap.items()})


def compare(rec, fields, skip=()):
    """Field by field: the corpus record's call and the G-Cloud terms' call."""
    out = {}
    for key in vsr.PRESENCE:
        a, b = vsr._status(rec["fields"], key), vsr._status(fields, key)
        if b not in vsr.DECIDED or key in skip:
            continue
        if b == "absent" and a != "absent":
            out[key] = "not in this document"
            continue
        out[key] = ("same" if a == b else f"moved: {a} -> {b}") if a in vsr.DECIDED else f"answers: {b}"
    like = {"fields": fields}
    for key in [k for k in vsr.ENUMS if k not in ("segment", "ai_product")] + vsr.NUMBERS:
        a, b = vsr._value(rec, key), vsr._value(like, key)
        if b is None or key in skip:
            continue
        out[key] = ("same" if a == b else f"moved: {a} -> {b}") if a is not None else f"answers: {b}"
    return out


def collect(run):
    with open(os.path.join(run, "keymap.json")) as fh:
        km = json.load(fh)
    man = {e["vendor"]: e for e in load(MANIFEST)["vendors"]}
    recs = {r["vendor"]: r for r in load(vsr.CORPUS)["vendors"]}
    old = load(READINGS) if os.path.exists(READINGS) else {}
    kept = {r["vendor"]: r for r in old.get("readings") or [] if r["vendor"] not in {m["vendor"] for m in km.values()}}
    today, new, missing = datetime.date.today().isoformat(), {}, []
    for name, meta in sorted(km.items()):
        p = os.path.join(run, meta["batch"], "out", name + ".json")
        if not os.path.exists(p):
            missing.append(meta["vendor"])
            continue
        with open(p, encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = vsr._clean_reading(raw, ntext)
        e = man[meta["vendor"]]
        new[e["vendor"]] = {"vendor": e["vendor"], "corpus_record": e["corpus_record"], "supplier": e["supplier"],
                            "service": e["service"], "title": e["title"], "url": e["url"], "sha256": e["sha256"],
                            "words": meta["words"], **({"read": today} if old else {}),
                            **({"segment": raw["segment"]} if raw.get("segment") in ("enterprise", "self-serve",
                                                                                     "prosumer") else {}),
                            **({"ai_product": raw["ai_product"]} if isinstance(raw.get("ai_product"), bool) else {}),
                            "fields": fields, "quotes_not_found": bad}
    out = []
    for e in man.values():              # manifest order; every comparison recomputed
        r = new.get(e["vendor"]) or kept.get(e["vendor"])
        if not r:
            continue
        r.pop("against_corpus_record", None)
        r["corpus_record"] = e["corpus_record"]
        if e["corpus_record"]:
            r["against_corpus_record"] = compare(recs[e["corpus_record"]], r["fields"], e.get("not_comparable", ()))
        else:
            r["outside_corpus"] = e["outside_corpus"]
        out.append(r)
    head = {"what": "G-Cloud 15 supplier terms of vendors in the vendor corpus, read under the fixed "
                    "second-reading rubric and set beside each vendor's corpus record, and of vendors "
                    "outside it (`corpus_record: null`), which have no record to stand beside. Named cases: "
                    "never counted, never a rate, and no vendor-corpus figure rests on them",
            "rubric": "references/vendor-second-reading-rubric.md",
            "read": old.get("read") or today,
            "reader": "a general-purpose model; one reading per document, no second reader",
            "against_corpus_record": "same | moved: <corpus record> -> <G-Cloud terms> | answers: <call> where the "
                                     "corpus record is unclear or unread | not in this document: the reader did "
                                     "not find the term here, which says nothing about the vendor's other terms",
            "vendors": len(out), "readings": out}
    with open(READINGS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} readings; missing: {missing}")


def show(vendor=None):
    d = load(READINGS)
    for r in d["readings"]:
        if vendor and vendor.lower() not in r["vendor"].lower():
            continue
        if not r["corpus_record"]:
            f = r["fields"]
            print(f"{r['vendor']}  ({r['title']}; {r['words']} words)  outside the corpus: {r['outside_corpus']}")
            for k, x in f.items():
                st = x.get("status") or x.get("value") if isinstance(x, dict) else x
                if st in (None, "absent", "unclear", "not-applicable", "not-addressed"):
                    continue
                q = x.get("quote") if isinstance(x, dict) else None
                print(f"  {k}: {st}" + (f'  "{q[:140]}"' if q else ""))
            print("  absent: " + ", ".join(k for k, x in f.items() if isinstance(x, dict) and x.get("status") == "absent"))
            continue
        c = r["against_corpus_record"]
        print(f"{r['vendor']}  ({r['title']}; {r['words']} words)  same on {sum(v == 'same' for v in c.values())}")
        for k, v in c.items():
            if v not in ("same", "not in this document"):
                q = r["fields"].get(k)
                print(f"  {k}: {v}" + (f'  "{q["quote"][:140]}"' if isinstance(q, dict) and q.get("quote") else ""))
    print("NAMED CASES  a vendor's UK public-sector paper beside its public terms; never a share of anything.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch").add_argument("--store", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--store", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--new", action="store_true", help="only the manifest entries with no reading yet")
    sub.add_parser("collect").add_argument("--run", required=True)
    sub.add_parser("show").add_argument("vendor", nargs="?")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.store)
    elif a.cmd == "prepare":
        prepare(a.store, a.run, a.new)
    elif a.cmd == "collect":
        collect(a.run)
    else:
        show(a.vendor)


if __name__ == "__main__":
    main()
