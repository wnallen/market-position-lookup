#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The contractor's cap on liability in Michigan's software and systems contracts.

    python3 scripts/michigan_cap.py fetch --cache <dir> [--pause 1.0]    # needs the network
    python3 scripts/michigan_cap.py digest --cache <dir> [--all]         # reads the cache only
    python3 scripts/michigan_cap.py check --cache <dir>                  # reads the cache only
    python3 scripts/michigan_cap.py tally                                # reads the readings only

The rubric is references/michigan-cap-rubric.md and the frame data/michigan-cap-frame.yaml, both
fixed before the reading. `fetch` brings each contract's file into the cache and takes its text.
`digest` prints, for each file in file order, every passage that puts a limit on a liability,
and says which contracts it can class mechanically: only those where the current form's sentence
caps the State, and nothing in the file puts a limit on the contractor. Every other contract is
classed by a reader; data/michigan-cap-readings.yaml holds the result. `check` holds each
quotation there to its file and each mechanical class to the digest. `tally` counts.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

import yaml

import michigan_pilot as pilot

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
FRAME = os.path.join(DATA, "michigan-cap-frame.yaml")
READINGS = os.path.join(DATA, "michigan-cap-readings.yaml")
CLASSES = ("capped", "uncapped", "capped-in-part", "no-clause", "not-read")
BASES = ("fees-period", "fees-whole", "fixed-sum", "greater-of", "lesser-of", "other")

CURRENT = re.compile(r"IN NO EVENT (?:WILL|SHALL) (.{0,70}?)AGGREGATE LIABILITY(.{0,420}?)"
                     r"(?:EXCEED,?|shall be limited to) (.{0,360}?)\.(?= |\d|$)")
OLDER = re.compile(r"liability for damages to the (State|Contractor) is limited to ([^.]{0,240})\.")
STATE_ONLY = re.compile(r"(?:THE )?STATE[’']S")
SENTENCE = re.compile(r"[^.]{0,500}\bliab[^.]{0,500}\.", re.I)
LIMIT = re.compile(r"(?<!not )(?<!not be )limited to|not exceed|in excess of|\bexceed\b|maximum (?:aggregate )?liability|\bcap\b|capped", re.I)
NAMELESS = re.compile(r"liabilit\w+[^.]{0,120}(?:limited to|not exceed|in excess of)|(?:limited to|not exceed)[^.]{0,80}liabilit",
                      re.I)          # a limit on a liability that names its party some other way
INSURED = re.compile(r"insurance|coverage|policy", re.I)
SUPPLIER = r"contractor|vendor|licensor|supplier|provider|either party|each party|a party|neither party|parties"


def frame():
    with open(FRAME, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["rows"]


def passages(text, vendor=""):
    """Every passage of a text that puts a limit on a liability, in the order it stands: a list
    of (place in the text as a percentage, kind, whose liability, the words)."""
    out, taken = [], []
    for m in CURRENT.finditer(text):
        who = m.group(1).strip() or "?"
        out.append((m.start(), "current", "state" if STATE_ONLY.fullmatch(who) else who, m.group(0)))
        taken.append((m.start(), m.end()))
    for m in OLDER.finditer(text):
        out.append((m.start(), "older", "state" if m.group(1) == "Contractor" else "contractor", m.group(0)))
        taken.append((m.start(), m.end()))
    first = re.split(r"[ ,.]", vendor.strip())[0].lower()
    who = re.compile(SUPPLIER + (f"|{re.escape(first)}" if len(first) >= 3 else ""), re.I)
    for m in SENTENCE.finditer(text):
        s = m.group(0)
        if any(a < m.end() and m.start() < b for a, b in taken) or not LIMIT.search(s):
            continue
        if who.search(s) or (NAMELESS.search(s) and not INSURED.search(s)):
            out.append((m.start(), "other", "?", s.strip()))
    out.sort()
    return [(100 * at // max(len(text), 1), kind, whose, words) for at, kind, whose, words in out]


def mechanical(found):
    """`uncapped` where the current form's cap on the State stands first and no passage in the
    file puts a limit on anyone else; otherwise None, and a reader classes it."""
    if found and found[0][1] == "current" and all(whose == "state" for _, _, whose, _ in found):
        return "uncapped"
    return None


def fetch(cache, pause):
    os.makedirs(cache, exist_ok=True)
    state = {}
    for r in frame():
        pdf = os.path.join(cache, pilot.name(r["url"]) + ".pdf")
        e = state[r["contract"]] = {}
        if not os.path.exists(pdf):
            c = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "-L", "--max-redirs", "2", "-m", "300",
                                "-A", pilot.UA, "-w", "%{http_code}", "-o", pdf, "--", r["url"]],
                               capture_output=True, timeout=360)
            time.sleep(pause)
            code = c.stdout.decode().strip()
            if c.returncode or code != "200":
                if os.path.exists(pdf):
                    os.remove(pdf)
                e["outcome"] = f"not-obtained ({code or 'curl ' + str(c.returncode)})"
                continue
        with open(pdf, "rb") as fh:
            body = fh.read()
        e.update(sha256=hashlib.sha256(body).hexdigest(), bytes=len(body))
        if body[:5] != b"%PDF-":
            e["outcome"] = "not-a-pdf"
            continue
        txt = pdf[:-4] + ".txt"
        if not os.path.exists(txt):
            subprocess.run(["pdftotext", "-layout", pdf, txt], capture_output=True, timeout=900)
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, timeout=120).stdout
        pages = re.search(r"Pages:\s+(\d+)", info)
        e["pages"] = int(pages.group(1)) if pages else 0
        with open(txt, encoding="utf-8", errors="replace") as fh:
            e["words"] = len(fh.read().split())
        e["outcome"] = ("read" if e["pages"] and e["words"] / e["pages"] >= pilot.WORDS_A_PAGE else "no-text-layer")
    with open(os.path.join(cache, "fetch.json"), "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1)
    counts = {}
    for e in state.values():
        counts[e["outcome"].split(" ")[0]] = counts.get(e["outcome"].split(" ")[0], 0) + 1
    print(counts)


def fetched(cache):
    with open(os.path.join(cache, "fetch.json"), encoding="utf-8") as fh:
        return json.load(fh)


def digest(cache, everything):
    state, by_machine = fetched(cache), 0
    for r in frame():
        if state[r["contract"]]["outcome"] != "read":
            continue
        found = passages(pilot.text_of(cache, r["url"]), r["vendor"])
        if mechanical(found):
            by_machine += 1
            if not everything:
                continue
        print(f"\n## {r['contract']} {r['vendor']} [{r['scope']}] {mechanical(found) or 'TO READ'}")
        for at, kind, whose, words in found[:14]:
            print(f"  {at:>3}% {kind} {whose}: {words[:420]}")
    print(f"\n{by_machine} classed mechanically", file=sys.stderr)


def readings():
    with open(READINGS, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def check(cache):
    state, rows, bad, quotes = fetched(cache), {r["contract"]: r for r in frame()}, [], 0
    for x in readings()["contracts"]:
        r = rows[x["contract"]]
        read = state[x["contract"]]["outcome"] == "read"
        if read != (x["class"] != "not-read"):
            bad.append((x["contract"], "the class and the file's outcome disagree"))
        if not read:
            continue
        text = pilot.text_of(cache, r["url"])
        if x.get("quote"):
            quotes += 1
            if pilot.flat(x["quote"]) not in text:
                bad.append((x["contract"], "quotation not found: " + x["quote"][:60]))
        machine = mechanical(passages(text, r["vendor"]))
        if (x["read_by"] == "pattern") != bool(machine) or (machine and x["class"] != machine):
            bad.append((x["contract"], "read_by and the mechanical class disagree"))
    for b in bad:
        print("BAD", *b)
    print(f"{quotes} quotations held to their files; {len(bad)} faults")
    sys.exit(1 if bad else 0)


def counts(rows):
    """The counts the readings file states, from its rows."""
    def table(sel):
        out = {c: sum(x["class"] == c for x in sel) for c in CLASSES}
        return {k: v for k, v in out.items() if v}
    inside = [x for x in rows if x["scope"] == "in"]
    capped = [x for x in inside if x["class"] == "capped"]
    classed = [x for x in inside if x["class"] in ("capped", "uncapped", "capped-in-part")]
    return {"contracts": len(rows), "in_scope": table(inside), "out_of_scope": table([x for x in rows if x["scope"] == "out"]),
            "in_scope_with_a_liability_clause": len(classed),
            "capped_by_basis": {b: n for b in BASES if (n := sum(x["basis"] == b for x in capped))},
            "capped_mutual": sum(bool(x.get("mutual")) for x in capped),
            "capped_by_form": {f: n for f in ("current", "older", "other") if (n := sum(x["form"] == f for x in capped))},
            "read_by_pattern": sum(x["read_by"] == "pattern" for x in rows),
            "read_by_reader": sum(x["read_by"] == "reader" for x in rows)}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("fetch", "digest", "check"):
        c = sub.add_parser(cmd)
        c.add_argument("--cache", required=True)
        if cmd == "fetch":
            c.add_argument("--pause", type=float, default=1.0)
        if cmd == "digest":
            c.add_argument("--all", action="store_true")
    sub.add_parser("tally")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.cache, a.pause)
    elif a.cmd == "digest":
        digest(a.cache, a.all)
    elif a.cmd == "check":
        check(a.cache)
    else:
        print(yaml.safe_dump(counts(readings()["contracts"]), sort_keys=False))


if __name__ == "__main__":
    main()
