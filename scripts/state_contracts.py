#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""One way in for a government buyer's contracts: the documents of each procurement record in
data/signed-agreements.yaml fetched, held to their hashes, and every quote found in them.

A state's contracts enter the product one way (references/state-contracts-protocol.md): the
buyer's catalogue is listed, contracts are chosen by a rule written down before any is read,
each chosen contract is read whole under the signed-agreement fields, and the record goes into
data/signed-agreements.yaml, from where the engine and the workbench print it as a named case.
This script is the mechanical half of that: it reads nothing for meaning.

  state_contracts.py list                      the procurement records and their documents
  state_contracts.py fetch --cache DIR         download each document, write its text beside it
  state_contracts.py check --cache DIR         every quote found in the record's documents
  ... --only Michigan                          records whose name or buyer contains this text
  ... check --require-pins                     a document without a sha256 fails, not only warns

A record is a procurement record when it has no `filing` block (SEC exhibits are checked by
scripts/verify_signed_quotes.py). A quote is compared as that script compares one: white space,
letter case and the difference between straight and typographic marks are ignored, nothing
else. Where a quote names its document (`quote_source` equal to a document's `name`) it must be
found in that document; otherwise in any document of the record. A quote found only once
punctuation is set aside too (a scanned page's text layer misreads marks) counts, and is
counted apart. A document that records a
`sha256` must be the file that was read: a buyer that replaces a PDF is noticed, not followed.

`fetch` asks the network (the buyers' own sites, each address and each redirect held to
gsa_links.public); `check` does not. Exit status 1 if a quote is not found or a pinned file
has changed.
"""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import unicodedata

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "signed-agreements.yaml")
UA = "market-position-lookup/1 (public-records catalogue)"
QUOTED_LISTS = ("notable_terms", "departures", "exceptions_in_vendor_favour")
MAX_BYTES = 200 * 1024 * 1024
TOOL_SECONDS = 900


def norm(text):
    text = unicodedata.normalize("NFKC", text)
    for a, b in (("“", '"'), ("”", '"'), ("’", "'"), ("‘", "'"), ("–", "-"), ("—", "-")):
        text = text.replace(a, b)
    return re.sub(r"\s+", "", text).lower()


def loose(text):
    """Letters and digits only: what is left of a scanned page's text layer once the marks an
    optical reading gets wrong (a comma read as a full stop, a ligature, a hyphen) are set aside,
    and the letter o read as a nought ("0r", "t0") is one character with it. No two digits are
    made alike: a number that differs still differs."""
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", text).lower()).replace("0", "o")


def original_of(body, url):
    """A buyer's document viewer (a page that draws the PDF in the browser) names the file it
    draws; that address on the same host, or None."""
    import html
    import urllib.parse
    m = re.search(rb"""["'](/content/[^"'<>\s]+/original/[^"'<>\s]+\.pdf[^"'<>\s]*)""", body[:2_000_000])
    if body[:5] == b"%PDF-" or not m:
        return None
    return urllib.parse.urljoin(url, html.unescape(m.group(1).decode("ascii", "replace")))


def records(path=DATA, only=None):
    with open(path, encoding="utf-8") as fh:
        ags = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))["agreements"]
    out = [a for a in ags if "filing" not in a and a.get("documents")]
    if only:
        out = [a for a in out if only.lower() in (a["agreement"] + " " + str(a.get("buyer", ""))).lower()]
    return out


def file_of(cache, rec, doc):
    """Where a document is kept: a name made from the record and the document, never from the address."""
    slug = re.sub(r"[^a-z0-9]+", "-", f"{rec.get('contract_id') or rec['agreement']}-{doc['name']}".lower()).strip("-")
    return os.path.join(cache, slug[:120] + "-" + hashlib.sha256(doc["url"].encode()).hexdigest()[:8])


def quotes_of(rec):
    """(where, quote, the document it names or None) for every quotation a record rests on."""
    names = {d["name"] for d in rec.get("documents") or []}

    def src(v, key):
        return v.get(key) if v.get(key) in names else None
    for field, v in (rec.get("fields") or {}).items():
        if isinstance(v, dict):
            if v.get("quote"):
                yield field, str(v["quote"]), src(v, "quote_source")
            if v.get("contra_quote"):
                yield field + " (contra)", str(v["contra_quote"]), src(v, "contra_source")
    op = rec.get("order_of_precedence")
    if isinstance(op, dict) and op.get("quote"):
        yield "order_of_precedence", str(op["quote"]), src(op, "quote_source")
    for key in QUOTED_LISTS:
        for item in rec.get(key) or []:
            if isinstance(item, dict) and item.get("quote"):
                yield f"{key}: {item.get('topic', '')}", str(item["quote"]), src(item, "quote_source")


def text_of(path, flow=False):
    """The text of one stored document: a PDF through pdftotext, a .docx through the reviewer's
    reader, anything else as the page it is. `flow` takes a PDF in reading order instead of as
    laid out: on a page set in two columns the laid-out text runs one column into the other."""
    with open(path, "rb") as fh:
        head = fh.read(8)
    if head[:5] == b"%PDF-":
        r = subprocess.run(["pdftotext", *([] if flow else ["-layout"]), "--", path, "-"], capture_output=True, timeout=TOOL_SECONDS)
        return r.stdout.decode("utf-8", "replace")
    if head[:2] == b"PK":
        import review_contract
        return review_contract._docx_text(path)[0]
    import vendor_second_reading as vsr
    with open(path, "rb") as fh:
        return vsr.html_text(fh.read())


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(recs, cache):
    import gsa_links
    import vendor_second_reading as vsr
    os.makedirs(cache, exist_ok=True)
    failed = 0
    for rec in recs:
        for doc in rec["documents"]:
            path = file_of(cache, rec, doc)
            if not os.path.exists(path):
                why = gsa_links.public(doc["url"])
                old, vsr.FETCH_MAX = vsr.FETCH_MAX, MAX_BYTES
                try:
                    body, why = (b"", why) if why else vsr.curl_follow(
                        ("-sS", "--proto", "=https", "--max-redirs", "0", "-m", "600", "-A", UA), doc["url"])
                finally:
                    vsr.FETCH_MAX = old
                inner = None if why else original_of(body, doc["url"])
                if inner:
                    old, vsr.FETCH_MAX = vsr.FETCH_MAX, MAX_BYTES
                    try:
                        body, why = vsr.curl_follow(
                            ("-sS", "--proto", "=https", "--max-redirs", "0", "-m", "600", "-A", UA), inner)
                    finally:
                        vsr.FETCH_MAX = old
                if why or not body:
                    failed += 1
                    print(f"not fetched ({why or 'nothing came back'}): {rec['agreement']} / {doc['name']}")
                    continue
                with open(path, "wb") as fh:
                    fh.write(body)
            with open(path + ".txt", "w", encoding="utf-8") as fh:
                fh.write(text_of(path))
            got = sha256_of(path)
            mark = "" if not doc.get("sha256") else (" pinned" if doc["sha256"] == got else " CHANGED since it was read")
            print(f"{got}  {os.path.getsize(path):>10}  {rec['agreement']} / {doc['name']}{mark}")
    return 1 if failed else 0


def check(recs, cache, require_pins=False, out=print):
    bad = checked = unread = 0
    for rec in recs:
        texts, notes = {}, []
        for doc in rec["documents"]:
            path = file_of(cache, rec, doc)
            if not os.path.exists(path):
                notes.append(f"{doc['name']}: not in the cache (run fetch)")
                continue
            if doc.get("sha256") and doc["sha256"] != sha256_of(path):
                notes.append(f"{doc['name']}: the stored file is not the one that was read")
                bad += 1
            elif require_pins and not doc.get("sha256"):
                notes.append(f"{doc['name']}: no sha256 recorded")
                bad += 1
            if not os.path.exists(path + ".txt"):
                with open(path + ".txt", "w", encoding="utf-8") as fh:
                    fh.write(text_of(path))
            with open(path + ".txt", encoding="utf-8") as fh:
                raw = fh.read()
            texts[doc["name"]] = [(norm(raw), loose(raw))]
            with open(path, "rb") as fh:
                if fh.read(5) == b"%PDF-":
                    raw = text_of(path, flow=True)
                    texts[doc["name"]].append((norm(raw), loose(raw)))
        if not texts:
            unread += 1
            out(f"skip {rec['agreement']}: no document in the cache")
            continue
        quotes = list(quotes_of(rec))
        lost, by_letters = [], 0
        for where, q, named in quotes:
            inside = texts[named] if named in texts else [t for both in texts.values() for t in both]
            # an elided quote is its literal segments, each found in the one document
            parts = [p for p in re.split(r"\s*(?:\.\.\.|…)\s*", q) if norm(p)]
            if any(all(norm(p) in t for p in parts) for t, _ in inside):
                continue
            # a scanned page: the words are there and a mark between them was read differently
            if len(loose(q)) >= 20 and any(all(loose(p) in t for p in parts) for _, t in inside):
                by_letters += 1
            else:
                lost.append((where, q, named))
        checked += len(quotes)
        bad += len(lost)
        out(f"{'ok  ' if not lost and not notes else 'FAIL'} {rec['agreement']}: {len(quotes) - len(lost)}/"
            f"{len(quotes)} quotes in {len(texts)} of {len(rec['documents'])} document(s)"
            + (f"; {by_letters} by letters and digits only" if by_letters else ""))
        for n in notes:
            out(f"       {n}")
        for where, q, named in lost:
            out(f"       not found{' in ' + named if named else ''} - {where}: {q[:120]}")
    out(f"{checked} quotes checked, {bad} problem(s), {unread} record(s) with nothing in the cache")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("list", "fetch", "check"))
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--cache", default=".state-cache")
    ap.add_argument("--only")
    ap.add_argument("--require-pins", action="store_true")
    a = ap.parse_args()
    recs = records(a.data, a.only)
    if a.command == "list":
        for rec in recs:
            print(f"{rec['agreement']}  [{rec['kind']}; retrieved {rec.get('retrieved')}]")
            for doc in rec["documents"]:
                print(f"    {doc['name']:22s} {'pinned' if doc.get('sha256') else 'no hash':8s} {doc['url']}")
        return 0
    return fetch(recs, a.cache) if a.command == "fetch" else check(recs, a.cache, a.require_pins)


if __name__ == "__main__":
    sys.exit(main())
