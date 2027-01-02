#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""A pilot on Michigan's Contract List: thirty software and systems contracts, drawn and measured.

    python3 scripts/michigan_pilot.py draw --cache <dir> [--pause 1.0]    # needs the network
    python3 scripts/michigan_pilot.py measure --cache <dir>               # reads the cache only
    python3 scripts/michigan_pilot.py check --cache <dir>                 # reads the cache only

The question the pilot asks is narrow: on the State's own form, which terms differ from one
contract to the next, and can they be found mechanically? It gives no rate and moves no figure.

`draw` takes the contracts in data/michigan-contract-list.yaml that carry a document and whose
description matches TECH, puts them in a seeded order, and walks it, one contract a vendor, until
WANT documents qualify: a PDF whose text layer gives at least 100 words a page. Every contract
walked is written to data/michigan-pilot-sample.yaml with what its document is. TECH is a word
match on the State's one-line description, fixed before any document was fetched; it lets in
some contracts that are not software, and they are kept and marked by nobody.

`measure` prints, for each document read, what fixed patterns find: each party's cap on
liability, the recovery objectives, the availability requirement and the hours to report a
compromise of State data. It writes nothing.

`check` holds data/michigan-pilot-readings.yaml to the documents: every quotation there must
stand, word for word after white space is collapsed, in the text of the contract it is given for.
"""
import argparse
import datetime
import hashlib
import os
import random
import re
import subprocess
import sys
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
FRAME = os.path.join(DATA, "michigan-contract-list.yaml")
SAMPLE = os.path.join(DATA, "michigan-pilot-sample.yaml")
READINGS = os.path.join(DATA, "michigan-pilot-readings.yaml")
UA = "market-position-lookup/1 (public-records catalogue)"
SEED = 20270102
WANT = 30
WORDS_A_PAGE = 100
TECH = re.compile(r"software|saas|cloud|hosting|licens|subscription|\bIT\b|information technology|data\b|cyber"
                  r"|application|system|platform|maintenance and support|telecom|network", re.I)

CAP = re.compile(r"IN NO EVENT WILL (.{0,60}?)AGGREGATE LIABILITY(.{0,400}?)EXCEED,? (.{0,330}?)\.(?= |\d)")
OLD_CAP = re.compile(r"Contractor[’']s (?:total )?liability[^.]{0,120}?(?:is|shall be) limited to ([^.]{0,200})\.")
RPO = re.compile(r"Recovery Point Objective \(RPO\) of ([^.,;]{1,30}?(?:hours?|minutes?|days?))", re.I)
RTO = re.compile(r"Recovery Time Objective \(RTO\) of ([^.,;]{1,30}?(?:hours?|minutes?|days?))", re.I)
AVAILABLE = re.compile(r"(\d{2,3}(?:\.\d+)?) ?% of the time")
COMPROMISE = re.compile(r"no later than ([^,.;]{1,30}?(?:hours?|days?)) (?:of|after) becoming aware")


def frame():
    with open(FRAME, encoding="utf-8") as fh:
        rows = yaml.safe_load(fh)["rows"]
    rows = sorted((r for r in rows if r["document"] and TECH.search(r["description"])), key=lambda r: r["contract"])
    random.Random(SEED).shuffle(rows)
    return rows


def name(url):
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def flat(text):
    return re.sub(r"\s+", " ", text)


def text_of(cache, url):
    with open(os.path.join(cache, name(url) + ".txt"), encoding="utf-8", errors="replace") as fh:
        return flat(fh.read())


def draw(cache, pause):
    os.makedirs(cache, exist_ok=True)
    rows, out, vendors, read = frame(), [], set(), 0
    for r in rows:
        if read >= WANT:
            break
        if r["vendor"].lower() in vendors:
            continue
        vendors.add(r["vendor"].lower())
        url = r["document"].replace("http://", "https://", 1)
        pdf = os.path.join(cache, name(url) + ".pdf")
        e = {"order": len(out) + 1, "contract": r["contract"], "vendor": r["vendor"], "agency": r["agency"],
             "description": r["description"], "url": url}
        out.append(e)
        if not os.path.exists(pdf):
            c = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "-L", "--max-redirs", "2", "-m", "180",
                                "-A", UA, "-w", "%{http_code}", "-o", pdf, "--", url], capture_output=True, timeout=240)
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
        subprocess.run(["pdftotext", "-layout", pdf, txt], capture_output=True, timeout=600)
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, timeout=120).stdout
        pages = re.search(r"Pages:\s+(\d+)", info)
        e["pages"] = int(pages.group(1)) if pages else 0
        with open(txt, encoding="utf-8", errors="replace") as fh:
            e["words"] = len(fh.read().split())
        e["outcome"] = "read" if e["pages"] and e["words"] / e["pages"] >= WORDS_A_PAGE else "no-text-layer"
        read += e["outcome"] == "read"
    outcomes = {}
    for e in out:
        key = e["outcome"].split(" ")[0]
        outcomes[key] = outcomes.get(key, 0) + 1
    doc = {
        "what": f"the software and systems contracts of Michigan's Contract List walked in a seeded order, one a "
                f"vendor, until {WANT} documents had a text layer, with what each document is: fetched and measured "
                f"mechanically. No term is called here",
        "frame": "data/michigan-contract-list.yaml",
        "frame_rule": "a row with a document whose description matches the word list TECH in "
                      "scripts/michigan_pilot.py, fixed before any document was fetched",
        "fetched": datetime.date.today().isoformat(),
        "seed": SEED,
        "frame_contracts": len(rows),
        "frame_vendors": len({r["vendor"].lower() for r in rows}),
        "walked": len(out),
        "outcomes": dict(sorted(outcomes.items())),
        "qualifies_rule": f"a PDF in which pdftotext -layout yields at least {WORDS_A_PAGE} words a page",
        "words_total": sum(e.get("words", 0) for e in out if e["outcome"] == "read"),
        "contracts": out,
    }
    with open(SAMPLE, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print(f"{SAMPLE}: frame {len(rows)}, walked {len(out)}, {doc['outcomes']}")


def sample():
    with open(SAMPLE, encoding="utf-8") as fh:
        return [e for e in yaml.safe_load(fh)["contracts"] if e["outcome"] == "read"]


def found(text):
    """What the fixed patterns find in one contract's text, each in the order it stands."""
    def distinct(values):
        return list(dict.fromkeys(v.strip().lstrip("(") for v in values))
    return {"caps": [(m.group(1).strip() or "?", m.group(3)) for m in CAP.finditer(text)],
            "older_form_caps": distinct(OLD_CAP.findall(text)),
            "rpo": distinct(RPO.findall(text)), "rto": distinct(RTO.findall(text)),
            "available": distinct(AVAILABLE.findall(text)), "compromise": distinct(COMPROMISE.findall(text))}


def measure(cache):
    for e in sample():
        f = found(text_of(cache, e["url"]))
        print(f"\n#{e['order']} {e['vendor']} [{e['contract']}]")
        for who, cap in f["caps"]:
            print(f"   cap, {who}: {cap}")
        for key in ("older_form_caps", "rpo", "rto", "available", "compromise"):
            if f[key]:
                print(f"   {key}: {f[key]}")


def check(cache):
    with open(READINGS, encoding="utf-8") as fh:
        readings = yaml.safe_load(fh)["contracts"]
    urls, bad, quotes = {e["contract"]: e["url"] for e in sample()}, [], 0
    for r in readings:
        text = text_of(cache, urls[r["contract"]])
        for q in r.get("quotes", []):
            quotes += 1
            if flat(q) not in text:
                bad.append((r["contract"], q[:70]))
    for b in bad:
        print("NOT FOUND", *b)
    print(f"{quotes} quotations in {len(readings)} contracts; {len(bad)} not found")
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd in ("draw", "measure", "check"):
        c = sub.add_parser(cmd)
        c.add_argument("--cache", required=True)
        if cmd == "draw":
            c.add_argument("--pause", type=float, default=1.0)
    a = ap.parse_args()
    if a.cmd == "draw":
        draw(a.cache, a.pause)
    elif a.cmd == "measure":
        measure(a.cache)
    else:
        check(a.cache)


if __name__ == "__main__":
    main()
