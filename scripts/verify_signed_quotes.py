#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Check every quote in the SEC-filed records of data/signed-agreements.yaml against the exhibit
it was read from.

For each record with a `filing` block this downloads `filing.url` and every `also_read[].url`
through scripts/edgar_client.py (declared contact, throttled, cached; one request per exhibit,
none on a re-run with the same cache) and looks for each quote in the text: field quotes,
`notable_terms`, `departures` and `exceptions_in_vendor_favour`. Comparison ignores whitespace,
letter case, markup and the difference between straight and typographic quotation marks; nothing
else. A quote that is paraphrased, elided or stitched from two places fails. It also reports the
count of bracketed omission marks ([*], [***] ...) beside `redaction.marks`, for information:
filers who mark omissions another way will differ.

  EDGAR_USER_AGENT="Example Project contact@example.com" python scripts/verify_signed_quotes.py
  ... python scripts/verify_signed_quotes.py --only Veeva

Exit status 1 if any quote is not found. Needs network access to www.sec.gov, so it is not part
of the offline test suite.
"""
import argparse
import html
import os
import re
import sys
import unicodedata

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edgar_client  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUOTED_LISTS = ("notable_terms", "departures", "exceptions_in_vendor_favour")


def norm(text):
    text = unicodedata.normalize("NFKC", html.unescape(text))
    for a, b in (("“", '"'), ("”", '"'), ("’", "'"), ("‘", "'"), ("–", "-"), ("—", "-")):
        text = text.replace(a, b)
    return re.sub(r"\s+", "", text).lower()


def exhibit_text(url, cache):
    raw = edgar_client.get(url, cache).decode("utf-8", "replace")
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    spaced = re.sub(r"(?s)<[^>]+>", " ", raw)
    # tags can split a word ("PAID</b> OR") or sit inside one ("Cus<i>tomer"): accept either reading
    return norm(spaced) + "\n" + norm(re.sub(r"(?s)<[^>]+>", "", raw)), \
        len(re.findall(r"\[\s*\*+\s*\]", html.unescape(spaced)))


def quotes_of(record):
    for field, value in record.get("fields", {}).items():
        if isinstance(value, dict) and value.get("quote"):
            yield field, str(value["quote"])
    for key in QUOTED_LISTS:
        for item in record.get(key) or []:
            if isinstance(item, dict) and item.get("quote"):
                yield f"{key}: {item.get('topic', '')}", str(item["quote"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "signed-agreements.yaml"))
    ap.add_argument("--cache", default=".edgar-cache")
    ap.add_argument("--only", help="check records whose name contains this text")
    args = ap.parse_args()
    with open(args.data) as fh:
        records = [a for a in yaml.safe_load(fh)["agreements"] if "filing" in a]
    missing = checked = 0
    for rec in records:
        if args.only and args.only.lower() not in rec["agreement"].lower():
            continue
        urls = [rec["filing"]["url"]] + [o["url"] for o in rec.get("also_read") or []]
        text, marks = "", 0
        for url in urls:
            body, n = exhibit_text(url, args.cache)
            text, marks = text + "\n" + body, marks + n
        quotes = list(quotes_of(rec))
        lost = [(where, q) for where, q in quotes if norm(q) not in text]
        checked += len(quotes)
        missing += len(lost)
        print(f"{'ok  ' if not lost else 'FAIL'} {rec['agreement']}: {len(quotes) - len(lost)}/"
              f"{len(quotes)} quotes in {len(urls)} exhibit(s); bracketed marks {marks}, "
              f"recorded {rec.get('redaction', {}).get('marks')}")
        for where, q in lost:
            print(f"       not found - {where}: {q[:120]}")
    print(f"{checked - missing} of {checked} quotes found")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
