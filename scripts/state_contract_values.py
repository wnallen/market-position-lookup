#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2027 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""What each in-scope Michigan and Indiana contract is worth, as its own papers state it.

    python3 scripts/state_contract_values.py list --michigan-cache <dir> --indiana-cache <dir>
    python3 scripts/state_contract_values.py select [--at-least 10000000]

Neither State's catalogue gives a value, and the rule that chooses contracts to read whole
(references/state-contracts-protocol.md) needs one fixed before a term is read. `list` takes
it mechanically from the files `michigan_cap.py fetch` and `indiana_cap.py fetch` bring in, and
writes data/state-contract-values.yaml. It looks for a value and nothing else:

  Michigan   the newest cover sheet in the file: the last figure on the line under "ESTIMATED
             AGGREGATE CONTRACT VALUE", or, with no change notice, the figure beside "ESTIMATED
             CONTRACT VALUE AT TIME OF EXECUTION"
  Indiana    the "total remuneration ... not to exceed" figure of the latest action that has one

A contract whose file prints none, or a figure of one dollar or less (the State's way of
writing "no estimate"), has no value and is listed so; it is never chosen or dropped by guess.
"""
import argparse
import os
import re
import sys

import yaml

import michigan_pilot as pilot

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
OUT = os.path.join(DATA, "state-contract-values.yaml")
MONEY = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+(?:\.\d{2})?)(?![\d,])")
COVER = re.compile(r"ESTIMATED\s+(?:REVISED\s+)?AGGREGATE\s+CONTRACT\s+VALUE", re.I)
SIGNED = re.compile(r"ESTIMATED\s+CONTRACT\s+VALUE\s+AT\s+TIME\s+OF\s+EXECUTION", re.I)
CEILING = re.compile(r"remuneration[^.$]{0,160}?not\s+(?:to\s+)?exceed[^.$]{0,40}(\$\s?[\d,]+(?:\.\d{2})?)", re.I | re.S)


def amount(text):
    return float(text.replace("$", "").replace(",", "").strip())


def michigan_value(text):
    """(dollars, where) from the newest cover sheet, which stands first in the file."""
    for pat, where in ((COVER, "newest change notice"), (SIGNED, "notice of contract")):
        for m in pat.finditer(text):
            rest = text[m.end():].split("\n")
            same = MONEY.findall(rest[0])
            if same:
                return amount(same[-1]), where
            for line in rest[1:5]:
                if line.strip():
                    found = MONEY.findall(line)
                    if found:
                        return amount(found[-1]), where
                    break
    return None, None


def indiana_value(texts):
    """(dollars, where) from the latest action that states the ceiling. `texts` is oldest first."""
    for label, text in reversed(texts):
        found = CEILING.findall(text)
        if found and MONEY.fullmatch(found[-1].rstrip(".,")):
            return amount(found[-1].rstrip(".,")), label
    return None, None


def frame(state):
    with open(os.path.join(DATA, f"{state}-cap-frame.yaml"), encoding="utf-8") as fh:
        return [r for r in yaml.safe_load(fh)["rows"] if r["scope"] == "in"]


def stored(cache, url):
    path = os.path.join(cache, pilot.name(url) + ".txt")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def build(mi, ind):
    rows = []
    for r in frame("michigan"):
        text = stored(mi, r["url"])
        v, where = michigan_value(text or "")
        rows.append(row("Michigan", r, v, where, text is None or len(text.split()) < 50))
    for r in frame("indiana"):
        texts = [(f"amendment {f['amendment']}" if f["amendment"] else "original", stored(ind, f["url"]) or "")
                 for f in sorted(r["files"], key=lambda f: f["amendment"])]
        v, where = indiana_value(texts)
        rows.append(row("Indiana", r, v, where, not any(len(t.split()) >= 50 for _, t in texts)))
    return rows


def row(state, r, value, where, unread):
    out = {"state": state, "contract": r["contract"], "vendor": r["vendor"]}
    if value is not None and value > 1:
        return out | {"value": round(value), "stated_in": where}
    return out | {"value": None, "why": "no text in the file" if unread else
                  "the file states one dollar or less" if value is not None else "no value found in the file"}


def select(rows, at_least):
    return sorted((r for r in rows if r["value"] and r["value"] >= at_least), key=lambda r: (r["state"], -r["value"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("list")
    c.add_argument("--michigan-cache", required=True)
    c.add_argument("--indiana-cache", required=True)
    c = sub.add_parser("select")
    c.add_argument("--at-least", type=float, default=10_000_000)
    a = ap.parse_args()
    if a.cmd == "list":
        rows = build(a.michigan_cache, a.indiana_cache)
        head = {"what": "the value each in-scope Michigan and Indiana contract states for itself, taken mechanically so "
                        "that the contracts to read whole can be chosen by a rule fixed before reading. No term is called "
                        "and no figure moves",
                "frames": ["data/michigan-cap-frame.yaml", "data/indiana-cap-frame.yaml"], "listed": "2027-01-02",
                "contracts": len(rows), "with_a_value": sum(1 for r in rows if r["value"])}
        with open(OUT, "w", encoding="utf-8") as fh:
            yaml.safe_dump(head | {"rows": rows}, fh, sort_keys=False, allow_unicode=True, width=118)
        print(f"{head['with_a_value']} of {len(rows)} contracts state a value")
        return 0
    with open(OUT, encoding="utf-8") as fh:
        rows = yaml.safe_load(fh)["rows"]
    chosen = select(rows, a.at_least)
    for r in chosen:
        print(f"{r['state']:9} {r['contract']:16} ${r['value']:>14,}  {r['vendor'][:60]}")
    print(f"{len(chosen)} contracts at ${a.at_least:,.0f} or more; {sum(1 for r in rows if not r['value'])} state no value")
    return 0


if __name__ == "__main__":
    sys.exit(main())
