#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Contracts UK public bodies signed with vendors, read beside the vendors' public terms.

Contracts Finder (contractsfinder.service.gov.uk) is the UK government's register of public
contracts. An award notice names the supplier and may carry the contract itself as an
attachment, often with prices and names blacked out. Where the supplier is a vendor of the
corpus, contracting in its own name, the attached contract is what that vendor SIGNED with
one buyer. Each is read under the fixed second-reading rubric
(references/vendor-second-reading-rubric.md) and set beside the vendor's corpus record.

These are NAMED CASES, like the signed agreements, the G-Cloud terms and the GSA-approved
agreements: one vendor's contract with one buyer. They enter no denominator and move no figure.

    python3 scripts/vendor_uk.py fetch   --store <dir>     # attachments by pinned URL; sha256 checked
    python3 scripts/vendor_uk.py prepare --store <dir> --run <dir> [--new]   # needs pdftotext and pandoc
    python3 scripts/vendor_uk.py collect --run <dir>
    python3 scripts/vendor_uk.py show [VENDOR]

Rules fixed on 2026-12-20, before any of these documents was read:
  * CANDIDATES. The register's search (status Awarded) was run on each vendor's name; a notice
    counts where the one awarded supplier is the vendor or a company of its group, by name.
    Notices awarded to several suppliers (framework lots) and name collisions (another
    company with the same word in its name) are dropped; the collisions are listed in the
    manifest. Resellers' awards for a vendor's product are not the vendor's contract and are
    not candidates;
  * SCREEN, mechanical. An attachment qualifies when it is a PDF with a text layer or a Word
    document, its text runs from MIN_WORDS to MAX_WORDS words, and it holds contract terms
    (the strings "liab" and "terminat" both occur). Scans, spreadsheets, archives, tender
    packs without terms and files over MAX_WORDS are not read;
  * ONE CONTRACT A VENDOR: the most recently awarded notice with a qualifying attachment, and
    of its qualifying attachments the longest. Nothing is chosen for what it says;
  * PAPER, set in the manifest from the document's opening pages before it is read:
    `vendor` (the vendor's own agreement or order form), `framework` (a call-off under a
    public framework such as G-Cloud, whose terms sit above the supplier's) or `buyer` (the
    public body's own conditions). On `framework` and `buyer` paper a difference from the
    vendor's public terms is the buyer's paper at work: the vendor signed it, which is worth
    knowing, but it did not rewrite its own terms;
  * FORM, as for the GSA agreements: `whole` where the file states the terms in full,
    `overlay` where it is an order form or schedule resting on terms that are not in it. In an
    `overlay`, silence is "not in this document" and never a move;
  * a `present` whose quote is not found in the text is not counted either way; a field is
    compared only where both readings are decided; `answers` marks a field the corpus record
    leaves unclear or unread and this document decides;
  * a vendor outside the corpus (`corpus_record: null`) is read the same way and has nothing
    to stand beside;
  * redaction: the reader scores what is legible. A blacked-out figure leaves the term
    `present` and its number unstated.

CLIENT. The register serves its APIs to a plain client and refuses it on attachment links;
`fetch` sends the browser-style client name the other harvest scripts use, with the
maintainer's leave given on 2026-12-20. Keep requests slow: the register rate-limits.

What these are not. One buyer's contract, at one date, for one product, often redacted, and
from a public-sector buyer with its own mandatory terms: not the vendor's standard position
and not a rate of anything. The register holds what buyers chose to attach; most notices
attach nothing.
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
import vendor_gsa as vg  # noqa: E402
import ota_sync  # noqa: E402

MANIFEST = os.path.join(HERE, "..", "data", "vendor-uk-manifest.yaml")
READINGS = os.path.join(HERE, "..", "data", "vendor-uk-readings.yaml")
HOST = "https://www.contractsfinder.service.gov.uk/Notice/Attachment/"
NOTICE = "https://www.contractsfinder.service.gov.uk/Notice/"
MAX_BYTES = 60_000_000
MIN_WORDS, MAX_WORDS = 1500, 50000
BATCH_WORDS = 40000
PAPERS = ("vendor", "framework", "buyer")
FORMS = vg.FORMS

load = vg.load


def _hex(s, n=64):
    """True where `s` is `n` lower-case hex digits: it names a file, so nothing else will do."""
    return isinstance(s, str) and len(s) == n and not set(s) - set("0123456789abcdef")


def _file(store, e):
    if not _hex(e["sha256"]) or not str(e["format"]).isalnum() or len(str(e["format"])) > 5:
        sys.exit(f"FATAL: not a SHA-256 and a file format in the manifest: {e['sha256']!r}, {e['format']!r}")
    return os.path.join(store, e["sha256"][:16] + "." + e["format"])


def fetch(store):
    os.makedirs(store, exist_ok=True)
    for e in load(MANIFEST)["vendors"]:
        if not e["url"].startswith(HOST) or e["format"] not in ("pdf", "docx"):
            sys.exit(f"{e['vendor']}: not a Contracts Finder attachment")
        path = _file(store, e)
        if not os.path.exists(path):
            subprocess.run(["curl", "--globoff", "-sS", "-L", "-A", vsr.UA, "--proto", "=https", "--proto-redir", "=https",
                            "--max-filesize", str(MAX_BYTES), "-m", "180", "-o", path, "--", e["url"]], check=True,
                           timeout=vsr.CURL_SECONDS)
        with open(path, "rb") as fh:
            got = hashlib.sha256(fh.read()).hexdigest()
        if got != e["sha256"]:
            sys.exit(f"{e['vendor']}: the file has changed since it was read ({got[:12]} for {e['sha256'][:12]})")
        print(f"{e['vendor']}: ok")


def _text(store, e):
    path = vsr.pinned(_file(store, e), e["sha256"], e["vendor"])
    cmd = (["pdftotext", "-layout", path, "-"] if e["format"] == "pdf" else
           ["pandoc", "-f", "docx", "-t", "plain", "--wrap=none", path])
    return vsr.tool_text(cmd, check=True)


def prepare(store, run, new=False):
    """Lay the documents out in batches for the readers: shortest first into shared batches of
    at most BATCH_WORDS words, a longer document alone."""
    have = {r["vendor"] for r in load(READINGS)["readings"]} if new and os.path.exists(READINGS) else set()
    docs = []
    for i, e in enumerate(load(MANIFEST)["vendors"]):
        if e["vendor"] not in have:
            text = _text(store, e)
            docs.append((len(text.split()), i, e, text))
    keymap, batches = {}, []            # batches: [words, name]
    for words, i, e, text in sorted(docs, key=lambda d: (d[0], d[1])):
        fit = next((b for b in batches if b[0] + words <= BATCH_WORDS), None)
        if not fit:
            fit = [0, f"b{len(batches) + 1:02d}"]
            batches.append(fit)
        fit[0] += words
        name = f"vendor_{i + 1:02d}"
        for d in ("docs", "out"):
            os.makedirs(os.path.join(run, fit[1], d), exist_ok=True)
        with open(os.path.join(run, fit[1], "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write(f"===== DOCUMENT: main — {e['title']} =====\n{vsr._wrap(text)}\n")
        keymap[name] = {"vendor": e["vendor"], "batch": fit[1], "words": words}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    for words, name in batches:
        print(name, words, [k for k, v in keymap.items() if v["batch"] == name])


KEEP = ("vendor", "corpus_record", "supplier", "buyer", "title", "notice", "awarded", "paper", "form", "url", "sha256")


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
        new[e["vendor"]] = {**{k: e[k] for k in KEEP}, "words": meta["words"], "read": today,
                            **({"segment": raw["segment"]} if raw.get("segment") in ("enterprise", "self-serve",
                                                                                     "prosumer") else {}),
                            **({"ai_product": raw["ai_product"]} if isinstance(raw.get("ai_product"), bool) else {}),
                            "fields": fields, "quotes_not_found": bad}
    out = []
    for e in man.values():              # manifest order; every comparison recomputed
        r = new.get(e["vendor"]) or kept.get(e["vendor"])
        if not r:
            continue
        for k in ("against_corpus_record", "outside_corpus"):
            r.pop(k, None)
        r.update({k: e[k] for k in KEEP})
        r.pop("note", None)
        if e.get("note"):
            r["note"] = e["note"]
        if e["corpus_record"]:
            r["against_corpus_record"] = vg.compare(recs[e["corpus_record"]], r["fields"], e["form"],
                                                    e.get("not_comparable", ()))
        else:
            r["outside_corpus"] = e["outside_corpus"]
        out.append(r)
    head = {"what": "contracts UK public bodies signed with vendors of the vendor corpus, as attached to award "
                    "notices on Contracts Finder, read under the fixed second-reading rubric and set beside each "
                    "vendor's corpus record. Named cases: never counted, never a rate, and no vendor-corpus "
                    "figure rests on them",
            "rubric": "references/vendor-second-reading-rubric.md",
            "read": old.get("read") or today,
            "reader": "a general-purpose model; one reading per document, no second reader",
            "against_corpus_record": "same | moved: <corpus record> -> <signed contract> | answers: <call> where "
                                     "the corpus record is unclear or unread | not in this document: an overlay "
                                     "is silent, which says nothing about the terms it rests on",
            "paper": "vendor: the vendor's own agreement | framework: a call-off under a public framework, whose "
                     "terms sit above the supplier's | buyer: the public body's conditions. On framework and buyer "
                     "paper a difference is the buyer's paper at work, not the vendor rewriting its own",
            "caution": "a G-Cloud call-off keeps the supplier's own terms beneath the framework's, and they are "
                       "rarely in the file: a `-> absent` on a disclaimer, beta carve-out, class waiver or data "
                       "training means 'not in this file'. What the file does show is the framework's own terms "
                       "(the buyer's 30-day exit, no suspension, change only by agreed variation) and whatever "
                       "the Order Form varied, liability above all",
            "licence": "Contracts Finder content is published under the Open Government Licence v3.0; the "
                       "attached contracts are the parties' documents, quoted briefly so each call can be checked",
            "vendors": len(out), "readings": out}
    with open(READINGS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} readings; missing: {missing}")


def show(vendor=None):
    d = load(READINGS)
    for r in d["readings"]:
        if vendor and vendor.lower() not in r["vendor"].lower():
            continue
        head = (f"{r['vendor']} x {r['buyer']}  ({r['title'][:70]}; awarded {r['awarded']}; {r['paper']} paper; "
                f"{r['form']}; {r['words']} words)")
        f = r["fields"]
        if not r["corpus_record"]:
            print(f"{head}  outside the corpus: {r['outside_corpus']}")
            for k, x in f.items():
                st = x.get("status") or x.get("value") if isinstance(x, dict) else x
                if st in (None, "absent", "unclear", "not-applicable", "not-addressed"):
                    continue
                q = x.get("quote") if isinstance(x, dict) else None
                print(f"  {k}: {st}" + (f'  "{q[:140]}"' if q else ""))
            continue
        c = r["against_corpus_record"]
        print(f"{head}  same on {sum(v == 'same' for v in c.values())}")
        if r.get("note"):
            print(f"  NOTE  {r['note']}")
        for k, v in c.items():
            if v in ("same", "not in this document"):
                continue
            q = f.get(k)
            print(f"  {k}: {v}" + (f'  "{q["quote"][:140]}"' if isinstance(q, dict) and q.get("quote") else ""))
    print("NAMED CASES  what one UK public body signed with the vendor; never a share of anything. On framework or "
          "buyer paper a difference is the buyer's terms at work, not the vendor rewriting its own. In a G-Cloud call-off the "
          "supplier's terms sit beneath and are rarely in the file: a `-> absent` there often means 'not in this file'.")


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
