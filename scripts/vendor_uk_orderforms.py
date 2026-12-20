#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The liability line vendors signed in UK G-Cloud order forms, contract by contract.

A G-Cloud call-off contract is the framework's paper: every supplier signs the same terms.
What the parties set themselves is the Order Form, and its row "Limit on Parties' liability"
states three caps: for damage to property, for Buyer Data, and for all other Defaults. The
framework's own clause 24.1 gives the greater of GBP 500,000 or 125% of the yearly charges
unless the Order Form says otherwise. That row is therefore the one place where a vendor's
negotiated cap with a named public buyer can be read off mechanically, many times over.

This script takes every attachment of the award notices listed in
data/vendor-uk-candidates.yaml (awards made to a vendor in its own name), keeps the ones that
are G-Cloud call-off contracts, and copies the row out verbatim with the figures in it.

NAMED CASES, like the other vendor-uk files: one row per signed contract. Never a rate of
the market: the register holds what buyers chose to attach, and only this framework.

    python3 scripts/vendor_uk_orderforms.py build --cache <dir>   # texts already extracted
    python3 scripts/vendor_uk_orderforms.py show [VENDOR]

Rules fixed on 2026-12-20, before the attachments beyond the nineteen already read were
downloaded:
  * every attachment of every candidate notice is taken; nothing is chosen for what it says.
    One entry per distinct file (sha256); the same file under two notices is listed once;
  * a file counts when it is a PDF with a text layer or a Word document of at least
    MIN_WORDS words whose text holds "G-Cloud" and "Call-Off Contract". One that counts but
    has no row beginning "Limit on Parties" (any apostrophe) is listed apart, unread;
  * the row is copied from that label to the next Order Form label (LABELS below), at most
    ROW_CHARS characters, whitespace collapsed; nothing is corrected;
  * it is split into sentences at "The [annual|aggregate] [total] liability". A sentence naming "other
    Defaults", "all Defaults" or "excluding liability for" is the all-other limb; otherwise
    one naming "Buyer Data Defaults" is the Buyer Data limb; the rest is property. In each the
    figures are read by pattern: percentages, and sums in pounds or dollars. No limb is
    interpreted beyond that; where a limb is missing or blacked out its figures are empty
    and `redacted` says so when the row holds "REDACTED" or a run of block characters;
  * `default_other` is true when the all-other-Defaults limb holds exactly 125% and, if it
    states a sum, GBP 500,000: the framework's own figure, so nothing was negotiated there;
  * vendor, buyer and award date come from the notice, not the file.

Found after the build (2026-12-20), rules unchanged: 13 rows carry no figure and no redaction
mark, because the figure was blanked silently or is given in words; the file counts them.

What this is not. A reading of the contract: the Supplier Terms beneath the framework, and
any special term elsewhere in the Order Form that reaches liability (Microsoft's do), are
not captured. The row's wording is often a half-edited template ("the greater of 125% ...
(whichever is the greater)"); it is copied as it stands.
"""
import argparse
import html
import json
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "vendor-uk-orderforms.yaml")
NOTICE = "https://www.contractsfinder.service.gov.uk/Notice/"
HOST = NOTICE + "Attachment/"
ROW_CHARS = 2500
MIN_WORDS = 1500
LABELS = ("Insurance", "Buyer’s responsibilities", "Buyer's responsibilities", "Buyer’s equipment",
          "Buyer's equipment", "Force majeure", "Audit", "Supplier’s information", "Supplier's information")
START = re.compile(r"Limit on Parties[’'`]?(?:\s*liability)?", re.I)
STRAY = re.compile(r"(?m)^\s*liability\s{2,}")  # the label's second word, where a PDF keeps the columns
END = re.compile(r"(?m)^\s*(?:" + "|".join(re.escape(x) for x in LABELS) + r")\b")
PCT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|per\s*cent)", re.I)
SENTENCE = re.compile(r"(?i)(?=the (?:annual |aggregate )?(?:total )?liability)")
OTHER = re.compile(r"other defaults|all defaults|excluding liability for")
GBP = re.compile(r"([£$])\s?(\d[\d,]*(?:\.\d+)?)\s*(million|m\b|k\b)?", re.I)


def row(text):
    m = START.search(text)
    if not m:
        return None
    rest = text[m.end():m.end() + 4 * ROW_CHARS]
    e = END.search(rest)
    return " ".join(STRAY.sub(" ", rest[:e.start() if e else len(rest)]).split())[:ROW_CHARS]


def figures(limb):
    sums = {"£": [], "$": []}
    for cur, n, unit in GBP.findall(limb):
        v = float(n.replace(",", ""))
        v *= 1_000_000 if unit.lower() in ("million", "m") else 1_000 if unit.lower() == "k" else 1
        sums[cur].append(int(v) if v == int(v) else v)
    out = {"pct": [float(p) if "." in p else int(p) for p in PCT.findall(limb)], "gbp": sums["£"]}
    if sums["$"]:
        out["usd"] = sums["$"]
    return out


def limbs(r):
    out = {"property": "", "buyer_data": "", "other": ""}
    for part in SENTENCE.split(r):
        low = part.lower()
        if OTHER.search(low):
            out["other"] += part
        elif "buyer data defaults" in low:
            out["buyer_data"] += part
        else:
            out["property"] += part
    return {k: figures(v) for k, v in out.items()}


def is_default(other):
    return other["pct"] == [125] and other["gbp"] in ([], [500000]) and "usd" not in other


def is_call_off(text):
    return "G-Cloud" in text and "Call-Off Contract" in text and len(text.split()) >= MIN_WORDS


def entry(r):
    return {"limbs": limbs(r), "default_other": is_default(limbs(r)["other"]),
            "redacted": bool(re.search(r"REDACTED|█{3,}|X{6,}", r)), "row": r}


def build(cache):
    with open(os.path.join(cache, "att.json")) as fh:
        att = json.load(fh)
    with open(os.path.join(cache, "notices.json")) as fh:
        notices = {n["id"]: n for n in json.load(fh)}
    seen, out, bare, files = set(), [], [], 0
    for key, a in sorted(att.items(), key=lambda kv: (kv[1]["vendor"], notices[kv[1]["notice"]]["awarded"], kv[0])):
        if a["kind"] not in ("pdf", "docx") or a["sha256"] in seen:
            continue
        files += 1
        with open(os.path.join(cache, "txt", key + ".txt"), encoding="utf-8") as fh:
            text = fh.read()
        if not is_call_off(text):
            continue
        seen.add(a["sha256"])
        n = notices[a["notice"]]
        fw = re.search(r"G-Cloud\s+(\d+)", text)
        e = {"vendor": a["vendor"], "supplier": html.unescape(n["supplier"]), "buyer": html.unescape(n["buyer"]),
             "awarded": n["awarded"], "framework": f"G-Cloud {fw.group(1)}" if fw else "G-Cloud",
             "notice": NOTICE + n["id"], "url": HOST + key, "sha256": a["sha256"]}
        r = row(text)
        if r:
            out.append({**e, **entry(r)})
        else:
            bare.append(e)
    head = {"what": "the Order Form row 'Limit on Parties' liability' of G-Cloud call-off contracts signed by "
                    "vendors in their own name, copied verbatim from attachments on Contracts Finder, with the "
                    "figures in each limb. Named cases: one row a contract, never a rate of the market",
            "rules": "scripts/vendor_uk_orderforms.py", "harvested": "2026-12-20",
            "framework_default": "clause 24.1: the greater of GBP 500,000 or 125% of the Charges in the Year, "
                                 "unless the Order Form states otherwise",
            "files_with_text": files, "contracts": len(out),
            "rows_marked_redacted": sum(e["redacted"] for e in out),
            "rows_with_no_figure_and_no_mark": sum(not e["redacted"] and not any(any(v.values()) for v in e["limbs"].values()) for e in out),
            "caution": "a row with no figure is usually blacked out without a mark, or states its cap in words "
                       "('3x', 'the contract value') or by pointing at the supplier's own agreement: read `row`. "
                       "Where a limb lists several figures the template's alternatives were left in: read `row`", "call_offs_without_the_row": bare, "entries": out}
    with open(OUT, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{files} files with text; {len(out)} G-Cloud order forms with the row, {len(bare)} without")


def _fmt(f):
    bits = [f"{p}%" for p in f["pct"]] + [f"£{g:,}" for g in f["gbp"]] + [f"${g:,}" for g in f.get("usd", [])]
    return " / ".join(bits) or "-"


def show(vendor=None):
    with open(OUT, encoding="utf-8") as fh:
        d = yaml.safe_load(fh)
    for e in d["entries"]:
        if vendor and vendor.lower() not in e["vendor"].lower():
            continue
        lb = e["limbs"]
        print(f"{e['vendor']} x {e['buyer'][:40]}  {e['awarded']}  {e['framework']}  other: {_fmt(lb['other'])}"
              f"  data: {_fmt(lb['buyer_data'])}  property: {_fmt(lb['property'])}"
              + ("  [framework default]" if e["default_other"] else "") + ("  [redacted]" if e["redacted"] else ""))
    print(f"NAMED CASES  the cap each order form states; framework default: {d['framework_default']}. "
          "Special terms elsewhere in an order form are not captured.")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build").add_argument("--cache", required=True)
    sub.add_parser("show").add_argument("vendor", nargs="?")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.cache)
    else:
        show(a.vendor)


if __name__ == "__main__":
    sys.exit(main())
