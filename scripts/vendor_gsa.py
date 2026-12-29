#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Vendors' GSA-approved supplier agreements, read beside their public terms.

A reseller on the US General Services Administration's Multiple Award Schedule may sell a
manufacturer's software or cloud service only under a Commercial Supplier Agreement that GSA
has reviewed and approved. Carahsoft Technology Corp. (schedule contract 47QSWA18D008F)
publishes the agreements GSA approved for its schedule, one PDF per manufacturer: the
vendor's own paper, as rewritten for a federal buyer. Each is read under the fixed
second-reading rubric (references/vendor-second-reading-rubric.md) and set beside the
vendor's corpus record.

These are NAMED CASES, like the signed agreements and the G-Cloud terms: one vendor's paper
for one buyer, beside its general public terms. They enter no denominator and move no figure.

    python3 scripts/vendor_gsa.py fetch   --store <dir>     # PDFs by pinned URL; sha256 checked
    python3 scripts/vendor_gsa.py prepare --store <dir> --run <dir> [--new]   # needs pdftotext; tesseract for a scan
    python3 scripts/vendor_gsa.py collect --run <dir>
    python3 scripts/vendor_gsa.py show [VENDOR]
    python3 scripts/vendor_gsa.py survey  --store <dir>     # the listed manufacturers not yet read

`survey` (added 2026-12-24) reads nothing. It lists every manufacturer on Carahsoft's page
whose agreement is not in the manifest, downloads each PDF once, and writes
data/vendor-gsa-candidates.yaml: name, URL, SHA-256, size, pages, words and whether the file
has a text layer. It is the frame a later reading would draw from, fixed before any of those
documents is read; it carries no call on any term and moves no figure.

Rules fixed on 2026-12-20, before any of these documents was read:
  * a vendor is matched to a manufacturer on Carahsoft's list by name and by the manufacturer
    being the vendor's own company (a federal subsidiary counts; a separately run business
    with its own products does not). The match list and the ones left out are in the manifest;
  * one document per vendor, the PDF on the list. A PDF with no text layer is not read;
    (changed 2026-12-20, after the first forty were read, at the maintainer's request: a scan
    is read from OCR (`ocr: true` in the manifest; tesseract at 300 dpi), its quotes checked
    against the OCR text, and the reading says so. Amazon Web Services is the one such file);
  * FORM, set in the manifest from the document's first page before it is read. `whole`: the
    file states the agreement in full, alone or as a rider with the manufacturer's agreement
    attached (the rider controls, and the reader scores the controlling position). `overlay`:
    the file amends terms that are not in it;
  * a `present` whose quote is not found in the text is not counted either way;
  * a field is compared only where both readings are decided (present or absent, or a stated
    value); `answers` marks a field the corpus record leaves unclear or unread and this
    document decides;
  * in a `whole` document a term the record has and the document lacks is a move
    (`moved: present -> absent`): the federal version dropped it. In an `overlay` the same
    silence is "not in this document" and never a move;
  * FEDERAL RULE. GSA's clause for supplier agreements (GSAR 552.212-4(w)) overrides certain
    commercial terms for every supplier, whatever the paper says: automatic renewal, a
    supplier's right to change the terms alone, and binding arbitration among them. A move
    on one of those fields (FEDERAL_RULE below) is listed under `federal_rule`: it is what
    the regulation requires of everyone, not something this vendor gave up, and it is not
    evidence that a commercial customer could obtain it. The clause's text was not fetched
    in the build session; the list is the author's reading of it and is deliberately short;
  * `different_agreement` in the manifest marks a document for a different product line than
    the corpus record's (software where the record is the cloud service, for instance). The
    comparison is still printed, with that note;
  * a vendor outside the corpus (`corpus_record: null`, with the reason under
    `outside_corpus`) is read the same way and has nothing to stand beside. It is one vendor's
    federal paper: not a vendor record, in no denominator, and no substitute for the vendor's
    own published terms.

What these are not. A GSA-approved agreement is the vendor's offer to federal buyers through
one reseller, approved by GSA, not a contract a particular agency signed; an agency's order
and the schedule contract sit above it. Approval dates run from 2018 to 2026 where printed,
and the corpus record beside each is the vendor's CURRENT commercial paper, so a difference
may be age as much as audience.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import tempfile
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vendor_second_reading as vsr  # noqa: E402
import vendor_gcloud as vg  # noqa: E402
import ota_sync  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
MANIFEST = os.path.join(DATA, "vendor-gsa-manifest.yaml")
READINGS = os.path.join(DATA, "vendor-gsa-readings.yaml")
HOST = "https://www.carahsoft.com/buy/gsa-schedule-contracts/approved-csas/docFileDownload/"
MAX_BYTES = 8_000_000
BATCH_WORDS = 40000            # words per shared batch; a longer document reads alone
FORMS = ("whole", "overlay")
FEDERAL_RULE = ("auto_renewal", "unilateral_amendment", "arbitration")

load = vg.load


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
            sys.exit(f"{e['vendor']}: not a Carahsoft approved-agreement URL")
        path = _pdf(store, e)
        if not os.path.exists(path):
            subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "--max-filesize",
                            str(MAX_BYTES), "-m", "120", "-A", "Mozilla/5.0", "-o", path, "--", e["url"]], check=True,
                           timeout=vsr.CURL_SECONDS)
        with open(path, "rb") as fh:
            got = hashlib.sha256(fh.read()).hexdigest()
        if got != e["sha256"]:
            sys.exit(f"{e['vendor']}: the PDF has changed since it was read ({got[:12]} for {e['sha256'][:12]})")
        print(f"{e['vendor']}: ok")


LIST = "https://www.carahsoft.com/buy/gsa-schedule-contracts/approved-csas"
CANDIDATES = os.path.join(DATA, "vendor-gsa-candidates.yaml")
MIN_WORDS = 300                # under this a PDF is taken to have no usable text layer


def listed(page):
    """(manufacturer, url) for every approved-agreement link in Carahsoft's list page."""
    import html as _html
    import re
    out, seen = [], set()
    for url, name in re.findall(r'<a href="(%s[0-9]+/[0-9a-f-]{36})"[^>]*>([^<]+)' % re.escape(HOST), page):
        if url not in seen:
            seen.add(url)
            out.append((re.sub(r"\s+", " ", _html.unescape(name)).strip(), url))
    return out


def survey(store, pause=1.0):
    import time
    os.makedirs(store, exist_ok=True)
    page_path = os.path.join(store, "approved-csas.html")
    if not os.path.exists(page_path):
        subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "-m", "120", "-A", "Mozilla/5.0",
                        "-o", page_path, "--", LIST], check=True, timeout=vsr.CURL_SECONDS)
    with open(page_path, encoding="utf-8", errors="replace") as fh:
        rows = listed(fh.read())
    held = {e["url"] for e in load(MANIFEST)["vendors"]}
    out, failed = [], []
    for name, url in rows:
        if url in held:
            continue
        path = os.path.join(store, url.rsplit("/", 1)[1] + ".pdf")
        if not os.path.exists(path):
            r = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "--max-filesize",
                                str(MAX_BYTES), "-m", "120", "-A", "Mozilla/5.0", "-o", path, "--", url],
                               timeout=vsr.CURL_SECONDS)
            time.sleep(pause)
            if r.returncode:
                if os.path.exists(path):
                    os.remove(path)
                failed.append({"manufacturer": name, "url": url, "curl_exit": r.returncode})
                continue
        with open(path, "rb") as fh:
            raw = fh.read()
        row = {"manufacturer": name, "url": url, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        if raw[:5] != b"%PDF-":
            row["not_a_pdf"] = True
        else:
            info = vsr.tool_text(["pdfinfo", path])
            pages = [ln.split()[-1] for ln in info.splitlines() if ln.startswith("Pages:")]
            text = vsr.tool_text(["pdftotext", "-layout", path, "-"])
            row["pages"] = int(pages[0]) if pages else None
            row["words"] = len(text.split())
            row["text_layer"] = row["words"] >= MIN_WORDS
        out.append(row)
    readable = [r for r in out if r.get("text_layer")]
    words = sorted(r["words"] for r in readable)
    doc = {
        "what": "the manufacturers on Carahsoft's list of GSA-approved Commercial Supplier Agreements whose "
                "agreement has not been read: a frame for a later reading, listed and measured mechanically. "
                "No term is called here and no figure moves",
        "source": LIST,
        "surveyed": datetime.date.today().isoformat(),
        "listed": len(rows), "in_manifest": sum(1 for _, u in rows if u in held),
        "candidates": len(out), "with_text_layer": len(readable),
        "without_text_layer": sum(1 for r in out if r.get("text_layer") is False),
        "not_a_pdf": sum(1 for r in out if r.get("not_a_pdf")),
        "not_downloaded": failed,
        "words_median": words[len(words) // 2] if words else None,
        "words_total": sum(words),
        "text_layer_rule": f"pdftotext -layout yields at least {MIN_WORDS} words",
        "manufacturers": out,
    }
    with open(CANDIDATES, "w") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print(f"{CANDIDATES}: {len(out)} candidates, {len(readable)} with a text layer, {len(failed)} not downloaded")


OCR_PAGES = 400


def _ocr(pdf):
    """A scan: 300 dpi grey page images through tesseract, pages in order."""
    with tempfile.TemporaryDirectory() as d:
        # a page is a 300 dpi image on disk: no agreement runs past OCR_PAGES of them
        subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-l", str(OCR_PAGES), pdf, os.path.join(d, "p")],
                       check=True, timeout=4 * vsr.TOOL_SECONDS)
        out = []
        for png in sorted(os.listdir(d)):
            out.append(vsr.tool_text(["tesseract", os.path.join(d, png), "-"], check=True))
    return "\n".join(out)


def _text(store, e):
    pdf = vsr.pinned(_pdf(store, e), e["sha256"], e["vendor"])
    if e.get("ocr"):
        return _ocr(pdf)
    return vsr.tool_text(["pdftotext", "-layout", pdf, "-"], check=True)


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


def compare(rec, fields, form, skip=()):
    """Field by field: the corpus record's call and the GSA-approved agreement's call. As the
    G-Cloud comparison, except that a `whole` document's silence on a term the record has is a
    move."""
    out = vg.compare(rec, fields, skip)
    if form == "whole":
        for key, v in out.items():
            if v == "not in this document":
                a = vsr._status(rec["fields"], key)
                out[key] = "moved: present -> absent" if a == "present" else "answers: absent"
        for key in [k for k in out if vsr._status(rec["fields"], k) == "not-applicable"]:
            del out[key]                # the record says the question does not arise for this vendor
    return out


def federal_rule(against):
    # only a term the federal version DROPS: one that appears there is not the clause's doing
    return [k for k in FEDERAL_RULE if against.get(k, "").endswith("-> absent")]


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
                            "title": e["title"], "form": e["form"], "url": e["url"], "sha256": e["sha256"],
                            "words": meta["words"], "read": today,
                            **({"gsa_approved": e["gsa_approved"]} if e.get("gsa_approved") else {}),
                            **({"text": "ocr"} if e.get("ocr") else {}),
                            **({"segment": raw["segment"]} if raw.get("segment") in ("enterprise", "self-serve",
                                                                                     "prosumer") else {}),
                            **({"ai_product": raw["ai_product"]} if isinstance(raw.get("ai_product"), bool) else {}),
                            "fields": fields, "quotes_not_found": bad}
    out = []
    for e in man.values():              # manifest order; every comparison recomputed
        r = new.get(e["vendor"]) or kept.get(e["vendor"])
        if not r:
            continue
        for k in ("against_corpus_record", "federal_rule", "different_agreement", "outside_corpus"):
            r.pop(k, None)
        r["corpus_record"], r["form"] = e["corpus_record"], e["form"]
        if e["corpus_record"]:
            if e.get("different_agreement"):
                r["different_agreement"] = e["different_agreement"]
            r["against_corpus_record"] = compare(recs[e["corpus_record"]], r["fields"], e["form"],
                                                 e.get("not_comparable", ()))
            r["federal_rule"] = federal_rule(r["against_corpus_record"])
        else:
            r["outside_corpus"] = e["outside_corpus"]
        out.append(r)
    head = {"what": "GSA-approved Commercial Supplier Agreements of vendors in the vendor corpus, as published by "
                    "Carahsoft for its GSA schedule, read under the fixed second-reading rubric and set beside "
                    "each vendor's corpus record; and of vendors outside it (`corpus_record: null`), which have "
                    "no record to stand beside. Named cases: never counted, never a rate, and no vendor-corpus "
                    "figure rests on them",
            "rubric": "references/vendor-second-reading-rubric.md",
            "read": old.get("read") or today,
            "reader": "a general-purpose model; one reading per document, no second reader",
            "against_corpus_record": "same | moved: <corpus record> -> <GSA-approved agreement> | answers: <call> "
                                     "where the corpus record is unclear or unread | not in this document: an "
                                     "overlay is silent, which says nothing about the vendor's other terms",
            "federal_rule": "the fields dropped in the federal version that GSAR 552.212-4(w) settles for every supplier (" +
                            ", ".join(FEDERAL_RULE) + "): the regulation's doing, not a concession",
            "caution": "a `-> absent` on a data-processing addendum, breach notice, service level or indemnity "
                       "usually means the federal file is a thinner pass-through document whose schedules sit at "
                       "a URL or with the reseller, not that the vendor withdrew the term: read the quote-less "
                       "absences as 'not in this file'. The moves that carry a quote are the ones to cite",
            "vendors": len(out), "readings": out}
    with open(READINGS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} readings; missing: {missing}")


def show(vendor=None):
    d = load(READINGS)
    for r in d["readings"]:
        if vendor and vendor.lower() not in r["vendor"].lower():
            continue
        head = f"{r['vendor']}  ({r['title']}; {r['form']}; {r['words']} words" + \
               (f"; GSA approved {r['gsa_approved']}" if r.get("gsa_approved") else "") + ")"
        f = r["fields"]
        if not r["corpus_record"]:
            print(f"{head}  outside the corpus: {r['outside_corpus']}")
            for k, x in f.items():
                st = x.get("status") or x.get("value") if isinstance(x, dict) else x
                if st in (None, "absent", "unclear", "not-applicable", "not-addressed"):
                    continue
                q = x.get("quote") if isinstance(x, dict) else None
                print(f"  {k}: {st}" + (f'  "{q[:140]}"' if q else ""))
            print("  absent: " + ", ".join(k for k, x in f.items() if isinstance(x, dict) and x.get("status") == "absent"))
            continue
        c = r["against_corpus_record"]
        print(f"{head}  same on {sum(v == 'same' for v in c.values())}")
        if r.get("different_agreement"):
            print(f"  NOTE  {r['different_agreement']}")
        for k, v in c.items():
            if v in ("same", "not in this document"):
                continue
            q = f.get(k)
            print(f"  {k}: {v}" + ("  [federal rule, not a concession]" if k in r["federal_rule"] else "") +
                  (f'  "{q["quote"][:140]}"' if isinstance(q, dict) and q.get("quote") else ""))
    print("NAMED CASES  a vendor's federal paper beside its public terms; never a share of anything. A move marked "
          "[federal rule] is what GSA's clause requires of every supplier. A `-> absent` without a quote often means the "
          "federal file is a thinner pass-through document, not that the term was withdrawn.")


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
    sub.add_parser("survey").add_argument("--store", required=True)
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.store)
    elif a.cmd == "prepare":
        prepare(a.store, a.run, a.new)
    elif a.cmd == "collect":
        collect(a.run)
    elif a.cmd == "survey":
        survey(a.store)
    else:
        show(a.vendor)


if __name__ == "__main__":
    main()
