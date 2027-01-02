#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2027 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Indiana's public contract search, listed for one buying office: the Office of Technology.

    python3 scripts/indiana_catalogue.py list --cache <dir> [--pause 2.0]    # needs the network

The State of Indiana Public Contract Search (secure.in.gov/apps/idoa/contractsearch) is a page
that runs in the browser and asks its own service for rows. `list` asks that service the same
way, for one business unit, a page of 500 at a time. This is the interface the page itself uses,
not a documented one; the command stops if a row has not the fields it expects.

A row of the search is an action: a new contract, an amendment or a renewal, each with its own
PDF. The search gives no description of what is bought, so the frame cannot be drawn by a word
list as Michigan's was. It is drawn by buyer: the Office of Technology buys the State's software,
systems and telecommunications. Actions are grouped into contracts by their contract ID. A
contract is active where the latest end date among its actions is on or after the day of listing.

Active contracts are written to data/indiana-iot-contracts.yaml with every action's address.
Expired ones are counted. The vendor's zip code, which the search shows, is not kept, and a
contract whose vendor reads as a person under their own name is counted and not listed.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time

import yaml

import michigan_catalogue as michigan
import michigan_pilot as pilot

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "indiana-iot-contracts.yaml")
SEARCH = "https://secure.in.gov/apps/idoa/contractsearch/"
API = SEARCH + "api/contracts/search"
UNIT, UNIT_NAME = "00067", "Ofc of Technology"
PAGE = 500
FIELDS = {"actionType", "agencyName", "amendment", "businessUnit", "id", "endDate", "pdfUrl", "startDate", "vendorName"}
DOCUMENTS = "https://contracts.idoa.in.gov/idoacontractsweb/PUBLIC/"
GIVEN = frozenset({"gerry"})      # given names Michigan's list lacks, found by reading this listing's names by eye


def is_person(vendor):
    """Michigan's check, and the same shape of name under a given name that list lacks."""
    words = vendor.replace(".", " ").replace(",", " ").split()
    return michigan.is_person(vendor) or (
        2 <= len(words) <= 4 and words[0].lower() in GIVEN and not michigan.ORGANISATION.search(vendor)
        and all(w.replace("'", "").replace("-", "").isalpha() for w in words))


def page(cache, number, pause, tries=4):
    path = os.path.join(cache, f"indiana-{UNIT}-{number}.json")
    if not os.path.exists(path):
        body = json.dumps({"businessUnit": UNIT, "pageNumber": number, "pageSize": PAGE})
        for attempt in range(tries):
            time.sleep(pause * (attempt + 1))
            c = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "-m", "120",
                                "-A", pilot.UA, "-H", "Content-Type: application/json",
                                "-H", "X-Requested-With: XMLHttpRequest", "-X", "POST", "-d", body,
                                "-w", "%{http_code}", "-o", path, "--", API], capture_output=True, timeout=150)
            if not c.returncode and c.stdout.decode().strip() == "200":
                break
            if os.path.exists(path):
                os.remove(path)
        else:
            sys.exit(f"page {number} of the search was not obtained")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def actions(cache, pause):
    first = page(cache, 1, pause)
    rows = list(first["results"])
    for n in range(2, first["pagination"]["totalPages"] + 1):
        rows += page(cache, n, pause)["results"]
    if len(rows) != first["pagination"]["totalResults"]:
        sys.exit("the search returned fewer rows than it counts")
    return rows


def contracts(rows, today):
    """Group the search's actions into contracts: (the active ones, the number expired, the number
    of active contracts left out because the vendor reads as a person)."""
    by = {}
    for r in rows:
        if not FIELDS <= set(r) or r["businessUnit"] != UNIT or not str(r["pdfUrl"]).startswith(DOCUMENTS):
            sys.exit(f"a row is not in the shape the search gave on listing: {sorted(r)}")
        by.setdefault(r["id"], {})[int(r["amendment"])] = r      # the search repeats a few actions; one is kept
    active, expired, people = [], 0, 0
    for cid in sorted(by):
        acts = [by[cid][n] for n in sorted(by[cid])]
        ends = max(a["endDate"][:10] for a in acts)
        if ends < today:
            expired += 1
            continue
        vendor = " ".join(acts[-1]["vendorName"].split())
        if is_person(vendor):
            people += 1
            continue
        active.append({"contract": cid.lstrip("0") or "0", "vendor": vendor,
                       "starts": min(a["startDate"][:10] for a in acts),
                       "ends": "none stated" if ends.startswith("9999") else ends,
                       "original_listed": acts[0]["amendment"] == 0,
                       "actions": [{"amendment": int(a["amendment"]), "type": a["actionType"], "url": a["pdfUrl"]}
                                   for a in acts]})
    return active, expired, people


def listing(cache, pause):
    os.makedirs(cache, exist_ok=True)
    today = datetime.date.today().isoformat()
    rows = actions(cache, pause)
    active, expired, people = contracts(rows, today)
    doc = {
        "what": "the contracts of Indiana's Office of Technology that the State's Public Contract Search shows as "
                "active, each with the address of every action's document (the original, amendments, renewals): a "
                "frame for a reading, listed mechanically. No document is fetched, no term is called and no figure moves",
        "source": SEARCH,
        "business_unit": f"{UNIT} ({UNIT_NAME})",
        "listed": today,
        "active_rule": "the latest end date among a contract's actions is on or after the day of listing",
        "actions_the_search_shows": len(rows),
        "contracts_the_search_shows": len(active) + expired + people,
        "contracts_expired_not_listed": expired,
        "contracts_of_individuals_not_listed": people,
        "contracts": len(active),
        "vendors": len({c["vendor"].lower() for c in active}),
        "with_the_original_document": sum(c["original_listed"] for c in active),
        "documents": sum(len(c["actions"]) for c in active),
        "note": "the search gives no description of what a contract buys, so the frame is the buying office and not "
                "a word list. It is read through the interface the search page itself uses, which is not a "
                "documented one. The vendor's zip code is not kept",
        "rows": active,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print({k: v for k, v in doc.items() if isinstance(v, int)})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("list")
    c.add_argument("--cache", required=True)
    c.add_argument("--pause", type=float, default=2.0)
    a = ap.parse_args()
    listing(a.cache, a.pause)


if __name__ == "__main__":
    main()
