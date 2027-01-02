#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2027 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The contractor's cap on liability, and what stands outside it, in Indiana's Office of Technology contracts.

    python3 scripts/indiana_cap.py fetch --cache <dir> [--pause 1.5]     # needs the network
    python3 scripts/indiana_cap.py frame --cache <dir>                   # reads the cache only
    python3 scripts/indiana_cap.py digest --cache <dir> [--all]          # reads the cache only
    python3 scripts/indiana_cap.py clause --cache <dir>                  # reads the cache only
    python3 scripts/indiana_cap.py check --cache <dir>                   # reads the cache only
    python3 scripts/indiana_cap.py tally                                 # reads the readings only

The rubric is references/indiana-cap-rubric.md, fixed before the reading. `fetch` brings every
action's file of every listed contract into the cache and takes its text. `frame` judges scope
from the vendor's name and the head of the earliest file, and writes data/indiana-cap-frame.yaml.
`digest` prints every passage that puts a limit on a liability and says which contracts it can
class mechanically: only those with no such passage in any file. `clause` prints the clause
around each quoted cap. A reader decides the rest; data/indiana-cap-readings.yaml holds the
result. `check` holds each quotation to its file. `tally` counts.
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
LIST = os.path.join(DATA, "indiana-iot-contracts.yaml")
FRAME = os.path.join(DATA, "indiana-cap-frame.yaml")
READINGS = os.path.join(DATA, "indiana-cap-readings.yaml")
CLASSES = ("capped", "capped-in-part", "uncapped-stated", "uncapped-silent", "not-read")
BASES = ("fees-period", "fees-whole", "fixed-sum", "greater-of", "lesser-of", "remedy-only", "other")
HEADS = ("ip", "indemnity", "injury-property", "data", "misconduct", "other")
QUOTED = ("capped", "capped-in-part", "uncapped-stated")
HEAD_OF_FILE, BEFORE, AFTER = 700, 400, 2400
THIN = 40        # a page with fewer words than this has no text to speak of: a scan bound into the file

GOVERNMENT = re.compile(r"\b(county|city of|town of|state of|univ|university|college|board|commission|auditor"
                        r"|treasurer|township|school)\b", re.I)
NOT_A_SUPPLY = re.compile(r"\bsub-?grant|\bgrant\b|memorandum of (?:agreement|understanding)"
                          r"|state educational institution|interlocal", re.I)
SENTENCE = re.compile(r"[^.]{0,500}\bliab[^.]{0,500}\.", re.I)
LIMIT = re.compile(r"(?<!not )(?<!not be )limited to|not exceed|in excess of|\bexceeds?\b|maximum (?:aggregate )?liability"
                   r"|\bcap\b|capped|upper limit|shall not have any|sole (?:and exclusive )?remed|unlimited", re.I)
INSURED = re.compile(r"insurance|coverage|policy|limits (?:of )?(?:not|no) less|minimum (?:liability )?limits"
                     r"|limited liability (?:company|partnership)", re.I)
HEADING = re.compile(r"limitations? of liabilit(?:y|ies)", re.I)


def listed():
    with open(LIST, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["rows"]


def scope(vendor, head):
    """In or out of scope, from the vendor's name and the head of the earliest file, and nothing else."""
    return "out" if GOVERNMENT.search(vendor) or NOT_A_SUPPLY.search(head[:HEAD_OF_FILE]) else "in"


def passages(text):
    """Every passage of a text that puts a limit on a liability or stands under a heading that says
    so, in the order it stands: a list of (place as a percentage, kind, the words)."""
    out, taken = [], []
    for m in SENTENCE.finditer(text):
        s = m.group(0)
        if LIMIT.search(s) and not INSURED.search(s):
            out.append((m.start(), "sentence", s.strip()))
            taken.append((m.start(), m.end()))
    for m in HEADING.finditer(text):
        if not any(a <= m.start() < b for a, b in taken) and not INSURED.search(text[m.start():m.start() + 120]):
            out.append((m.start(), "heading", text[m.start():m.start() + 420]))
    out.sort()
    return [(100 * at // max(len(text), 1), kind, words) for at, kind, words in out]


def fetch(cache, pause):
    os.makedirs(cache, exist_ok=True)
    state = {}
    for r in listed():
        for a in r["actions"]:
            pdf = os.path.join(cache, pilot.name(a["url"]) + ".pdf")
            e = state[a["url"]] = {}
            if not os.path.exists(pdf):
                c = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "-L", "--max-redirs", "2", "-m", "300",
                                    "-A", pilot.UA, "-w", "%{http_code}", "-o", pdf, "--", a["url"]],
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
            e["outcome"] = "read" if e["pages"] and e["words"] / e["pages"] >= pilot.WORDS_A_PAGE else "no-text-layer"
    with open(os.path.join(cache, "indiana-fetch.json"), "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1)
    counts = {}
    for e in state.values():
        counts[e["outcome"].split(" ")[0]] = counts.get(e["outcome"].split(" ")[0], 0) + 1
    print(counts)


def fetched(cache):
    with open(os.path.join(cache, "indiana-fetch.json"), encoding="utf-8") as fh:
        return json.load(fh)


def write_frame(cache):
    state, rows = fetched(cache), []
    for r in listed():
        first = r["actions"][0]
        head = pilot.text_of(cache, first["url"])[:HEAD_OF_FILE] if state[first["url"]]["outcome"] == "read" else ""
        files = [{"amendment": a["amendment"], "url": a["url"], "outcome": state[a["url"]]["outcome"].split(" ")[0],
                  "sha256": state[a["url"]].get("sha256")} for a in r["actions"]]
        rows.append({"contract": r["contract"], "vendor": r["vendor"], "scope": scope(r["vendor"], head),
                     "original": files[0]["outcome"] if r["original_listed"] else "not-listed", "files": files})
    doc = {"what": "the frame for the reading of the contractor's cap on liability in the contracts of Indiana's Office "
                   "of Technology: every listed contract, each marked in or out of scope from its vendor's name and the "
                   "head of its earliest file, with what each file is. Marked mechanically; no term is called here",
           "rubric": "references/indiana-cap-rubric.md", "frame": "data/indiana-iot-contracts.yaml",
           "fetched": time.strftime("%Y-%m-%d"), "contracts": len(rows),
           "in_scope": sum(r["scope"] == "in" for r in rows), "out_of_scope": sum(r["scope"] == "out" for r in rows),
           "files": sum(len(r["files"]) for r in rows),
           "files_read": sum(f["outcome"] == "read" for r in rows for f in r["files"]), "rows": rows}
    with open(FRAME, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print({k: v for k, v in doc.items() if isinstance(v, int)})


def frame():
    with open(FRAME, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["rows"]


def found(cache, row):
    """The passages of each file of a contract that was read: {amendment: passages}."""
    return {f["amendment"]: passages(pilot.text_of(cache, f["url"])) for f in row["files"] if f["outcome"] == "read"}


def pages(cache, row):
    """(pages, pages without text) over the files of a contract that were read. A file passes as
    read on its average, so a scanned form contract bound behind a typed addendum passes with it."""
    total = thin = 0
    for f in row["files"]:
        if f["outcome"] == "read":
            with open(os.path.join(cache, pilot.name(f["url"]) + ".txt"), encoding="utf-8", errors="replace") as fh:
                each = [len(page.split()) for page in fh.read().split("\f")][:-1] or [0]
            total += len(each)
            thin += sum(n < THIN for n in each)
    return total, thin


def mechanical(row, by_file):
    """`uncapped-silent` where the original was read and no file prints a passage; `not-read` where
    the original was not read and no file prints one; otherwise None, and a reader classes it."""
    if any(by_file.values()):
        return None
    return "uncapped-silent" if row["original"] == "read" else "not-read"


def digest(cache, everything):
    by_machine = 0
    for r in frame():
        by_file = found(cache, r)
        m = mechanical(r, by_file)
        by_machine += bool(m)
        if m and not everything:
            continue
        print(f"\n## {r['contract']} {r['vendor']} [{r['scope']}] original {r['original']}: {m or 'TO READ'}")
        for n, ps in by_file.items():
            for at, kind, words in ps[:12]:
                print(f"  -{n:03d} {at:>3}% {kind}: {words[:520]}")
    print(f"\n{by_machine} classed mechanically", file=sys.stderr)


def readings():
    with open(READINGS, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def text_of_action(cache, row, amendment):
    return pilot.text_of(cache, next(f["url"] for f in row["files"] if f["amendment"] == amendment))


def clause_of(text, quote):
    at = text.find(pilot.flat(quote))
    return "" if at < 0 else text[max(0, at - BEFORE):at + len(pilot.flat(quote)) + AFTER]


def clause(cache):
    rows = {r["contract"]: r for r in frame()}
    for x in readings()["contracts"]:
        if x["class"] == "capped":
            print(f"\n## {x['contract']} {x['vendor']} [{x['scope']}]")
            print("  ", clause_of(text_of_action(cache, rows[x["contract"]], x["action"]), x["quote"]))


def check(cache):
    rows, bad, quotes = {r["contract"]: r for r in frame()}, [], 0
    for x in readings()["contracts"]:
        r = rows[x["contract"]]
        machine = mechanical(r, found(cache, r))
        if (x["read_by"] == "pattern") != bool(machine) or (machine and x["class"] != machine):
            bad.append((x["contract"], "read_by and the mechanical class disagree"))
        if (x["class"] in QUOTED) != bool(x.get("quote")):
            bad.append((x["contract"], "a quotation is wanting, or stands where none belongs"))
        if [x.get("pages"), x.get("pages_without_text")] != list(pages(cache, r)):
            bad.append((x["contract"], "the pages and the files disagree"))
        if x.get("quote"):
            quotes += 1
            text = text_of_action(cache, r, x["action"])
            if pilot.flat(x["quote"]) not in text:
                bad.append((x["contract"], "quotation not found: " + x["quote"][:60]))
            elif x.get("exceptions") == "yes":
                quotes += 1
                q = pilot.flat(x["exception_quote"])
                addendum = pilot.text_of(cache, r["files"][0]["url"]) if r["files"][0]["outcome"] == "read" else ""
                if q not in clause_of(text, x["quote"]) and not (x.get("exception_in") == "addendum" and q in addendum):
                    bad.append((x["contract"], "exception not in the cap's clause: " + x["exception_quote"][:60]))
    for b in bad:
        print("BAD", *b)
    print(f"{quotes} quotations held to their files; {len(bad)} faults")
    sys.exit(1 if bad else 0)


def counts(rows):
    """The counts the readings file states, from its rows."""
    def table(sel):
        return {c: n for c in CLASSES if (n := sum(x["class"] == c for x in sel))}
    inside = [x for x in rows if x["scope"] == "in"]
    capped = [x for x in inside if x["class"] == "capped"]
    out = {"contracts": len(rows), "in_scope": table(inside), "out_of_scope": table([x for x in rows if x["scope"] == "out"]),
           "capped_by_basis": {b: n for b in BASES if (n := sum(x["basis"] == b for x in capped))},
           "capped_by_paper": {p: n for p in ("vendor", "state", "cooperative") if (n := sum(x["paper"] == p for x in capped))},
           "capped_mutual": sum(bool(x.get("mutual")) for x in capped),
           "silent_in_scope_with_a_third_of_pages_without_text": sum(
               x["class"] == "uncapped-silent" and 3 * x["pages_without_text"] >= x["pages"] for x in inside),
           "exceptions": {a: n for a in ("yes", "no", "not-found") if (n := sum(x["exceptions"] == a for x in capped))},
           "read_by_pattern": sum(x["read_by"] == "pattern" for x in rows),
           "read_by_reader": sum(x["read_by"] == "reader" for x in rows)}
    for state in ("out", "own-cap"):
        out["heads_" + state.replace("-", "_")] = {h: sum(x.get("heads", {}).get(h) == state for x in capped) for h in HEADS}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("fetch", "frame", "digest", "clause", "check"):
        c = sub.add_parser(cmd)
        c.add_argument("--cache", required=True)
        if cmd == "fetch":
            c.add_argument("--pause", type=float, default=1.5)
        if cmd == "digest":
            c.add_argument("--all", action="store_true")
    sub.add_parser("tally")
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch(a.cache, a.pause)
    elif a.cmd == "frame":
        write_frame(a.cache)
    elif a.cmd == "digest":
        digest(a.cache, a.all)
    elif a.cmd == "clause":
        clause(a.cache)
    elif a.cmd == "check":
        check(a.cache)
    else:
        print(yaml.safe_dump(counts(readings()["contracts"]), sort_keys=False))


if __name__ == "__main__":
    main()
