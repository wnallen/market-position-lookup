#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""What stands outside the contractor's cap in Michigan's capped contracts.

    python3 scripts/michigan_carveout.py digest --cache <dir> [--from N] [--to N]   # reads the cache only
    python3 scripts/michigan_carveout.py check --cache <dir>                        # reads the cache only
    python3 scripts/michigan_carveout.py tally                                      # reads the readings only

The rubric is references/michigan-carveout-rubric.md, fixed before the reading. The frame is
every contract data/michigan-cap-readings.yaml classes `capped`. `digest` prints the clause
around each quoted cap and the heads its patterns find there; a reader decides every one, and
data/michigan-carveout-readings.yaml holds the result. `check` holds each quotation to its
file and to the passage the rubric allows. `tally` counts.
"""
import argparse
import os
import re
import sys

import yaml

import michigan_cap as cap
import michigan_pilot as pilot

READINGS = os.path.join(cap.DATA, "michigan-carveout-readings.yaml")
BEFORE, AFTER = 400, 2400
ANSWERS = ("yes", "no", "not-found")
STATES = ("out", "own-cap")
HEADS = {
    "ip": re.compile(r"infring|intellectual property", re.I),
    "indemnity": re.compile(r"indemni", re.I),
    "injury-property": re.compile(r"personal injury|bodily injury|death|tangible|property damage|damage to property", re.I),
    "data": re.compile(r"state data|confidential|privacy|security|data breach|personal(?:ly identifiable)? information",
                       re.I),
    "misconduct": re.compile(r"gross(?:ly)? negligen|wil+ful|intentional|fraud|bad faith|reckless", re.I),
    "other": re.compile(r"(?!)"),
}
EXCEPTS = re.compile(r"not apply|exclud|except|in addition to|exclusive of|other than|notwithstanding", re.I)


def frame():
    """The capped contracts, in the cap frame's order, each with its address and its cap's quotation."""
    urls = {r["contract"]: r["url"] for r in cap.frame()}
    return [dict(contract=x["contract"], vendor=x["vendor"], scope=x["scope"], cap=x["quote"], url=urls[x["contract"]])
            for x in cap.readings()["contracts"] if x["class"] == "capped"]


def passage(text, quote):
    """The stretch of a file's text the rubric lets the exceptions be read in, or '' if the cap is not there."""
    at = text.find(pilot.flat(quote))
    if at < 0:
        return ""
    return text[max(0, at - BEFORE):at + len(pilot.flat(quote)) + AFTER]


def proposed(words):
    """The heads named in the sentences of a passage that read as an exception. A proposal, not a class."""
    found = set()
    for s in re.split(r"(?<=[.;])\s+", words):
        if EXCEPTS.search(s):
            found |= {h for h, p in HEADS.items() if p.search(s)}
    return sorted(found)


def digest(cache, lo, hi):
    for n, r in enumerate(frame(), 1):
        if not lo <= n <= hi:
            continue
        words = passage(pilot.text_of(cache, r["url"]), r["cap"])
        at = words.find(pilot.flat(r["cap"]))
        print(f"\n#{n} {r['contract']} {r['vendor'][:34]} [{r['scope']}] proposes: {', '.join(proposed(words)) or '-'}")
        print("  <<", words[:at][-BEFORE:])
        print("  ==", pilot.flat(r["cap"])[:70], "…")
        print("  >>", words[at + len(pilot.flat(r["cap"])):])


def readings():
    with open(READINGS, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def check(cache):
    rows, bad, quotes = {r["contract"]: r for r in frame()}, [], 0
    for x in readings()["contracts"]:
        if x["exceptions"] != "yes":
            continue
        quotes += 1
        r = rows[x["contract"]]
        if pilot.flat(x["quote"]) not in passage(pilot.text_of(cache, r["url"]), r["cap"]):
            bad.append((x["contract"], "quotation not in the cap's clause: " + x["quote"][:60]))
    for b in bad:
        print("BAD", *b)
    print(f"{quotes} quotations held to their clauses; {len(bad)} faults")
    sys.exit(1 if bad else 0)


def counts(rows):
    out = {"contracts": len(rows)}
    for scope, key in (("in", "in_scope"), ("out", "out_of_scope")):
        mine = [x for x in rows if x["scope"] == scope]
        part = {"contracts": len(mine)}
        part.update({a: sum(x["exceptions"] == a for x in mine) for a in ANSWERS})
        for state in STATES:
            part[state.replace("-", "_")] = {h: sum(x.get("heads", {}).get(h) == state for x in mine) for h in HEADS}
        out[key] = part
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("digest")
    d.add_argument("--cache", required=True)
    d.add_argument("--from", dest="lo", type=int, default=1)
    d.add_argument("--to", dest="hi", type=int, default=10 ** 6)
    sub.add_parser("check").add_argument("--cache", required=True)
    sub.add_parser("tally")
    a = ap.parse_args()
    if a.cmd == "digest":
        digest(a.cache, a.lo, a.hi)
    elif a.cmd == "check":
        check(a.cache)
    else:
        yaml.safe_dump(counts(readings()["contracts"]), sys.stdout, sort_keys=False)


if __name__ == "__main__":
    main()
