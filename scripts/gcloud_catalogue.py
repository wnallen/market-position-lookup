#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The G-Cloud 15 software catalogue, listed: every service of the SaaS lot and its supplier.

The UK Digital Marketplace lists every G-Cloud 15 service with its supplier, and each service
page carries the supplier's terms as a PDF. `vendor_gcloud.py` read sixteen suppliers' terms as
named cases. This lists the whole of Lot 2b (Software as a Service) mechanically, so that a
reading can be drawn from it (`build_index_gcloud.py`). No term is called here and no figure
moves.

    python3 scripts/gcloud_catalogue.py list --cache <dir> [--pause 1.0]    # needs the network

What is kept: the service id, its name and the supplier's name as the search results print
them, grouped by supplier. No document is fetched. The site publishes no robots.txt (404 on
2026-12-27); pages are fetched one at a time with a pause, and a page already in the cache is
not fetched again.

The list moves while it is walked (services are added and withdrawn), so a service can be
seen twice or missed. Each id is kept once; the count the site stated on the first page and
the number of distinct ids found are both recorded.
"""
import argparse
import datetime
import html
import os
import re
import subprocess
import sys
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vendor_second_reading as vsr  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
CATALOGUE = os.path.join(DATA, "gcloud15-catalogue.yaml")
SITE = "https://www.applytosupply.digitalmarketplace.service.gov.uk"
LOT = "saas"
LOT_NAME = "Lot 2b: Software as a Service (SaaS)"
PER_PAGE = 30
RESULT = re.compile(
    r'<li class="app-search-result">.*?href="/g-cloud/services/(\d+)">(.*?)</a>.*?'
    r'govuk-!-font-weight-bold">\s*(.*?)\s*</p>', re.S)
COUNT = re.compile(r'app-search-summary__count">(\d+)</span>')
IN_LOT = re.compile(r"results found in <strong>([^<]*)</strong>")


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def parse(page):
    """(stated count, lot name, [(service id, service name, supplier)]) of one results page."""
    n, lot = COUNT.search(page), IN_LOT.search(page)
    return (int(n.group(1)) if n else None, lot.group(1) if lot else None,
            [(sid, clean(name), clean(sup)) for sid, name, sup in RESULT.findall(page)])


def get(url, path):
    r = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "-m", "120", "-A", vsr.UA,
                        "-w", "%{http_code}", "-o", path, "--", url], capture_output=True, timeout=vsr.CURL_SECONDS)
    code = r.stdout.decode().strip()
    if r.returncode or code != "200":
        if os.path.exists(path):
            os.remove(path)
        return code or f"curl {r.returncode}"
    return None


def walk(cache, pause=1.0):
    os.makedirs(cache, exist_ok=True)
    stated, pages, rows, failed, page = None, None, [], [], 1
    while pages is None or page <= pages:
        path = os.path.join(cache, f"{LOT}-{page:04d}.html")
        if not os.path.exists(path):
            err = get(f"{SITE}/g-cloud/search?page={page}&lot={LOT}", path)
            time.sleep(pause)
            if err in ("429", "403"):
                sys.exit(f"page {page}: the site answered {err}; stopped. Run again later: the cache is kept")
            if err:
                failed.append({"page": page, "answer": err})
                page += 1
                continue
        with open(path, encoding="utf-8", errors="replace") as fh:
            n, lot, found = parse(fh.read())
        if page == 1:
            if lot != LOT_NAME or not n:
                sys.exit(f"page 1 is not the {LOT_NAME} listing: {lot!r}, {n!r}")
            stated, pages = n, -(-n // PER_PAGE)
        rows += found
        page += 1
    return stated, pages, rows, failed


def catalogue(cache, pause):
    stated, pages, rows, failed = walk(cache, pause)
    by, seen = {}, set()
    for sid, name, sup in rows:
        if sid in seen:
            continue
        seen.add(sid)
        by.setdefault(sup, []).append({"id": sid, "name": name})
    sups = [{"supplier": s, "services": sorted(v, key=lambda x: x["id"])}
            for s, v in sorted(by.items(), key=lambda kv: (kv[0].lower(), kv[0]))]
    per = sorted(len(s["services"]) for s in sups)
    doc = {
        "what": "every service of the G-Cloud 15 SaaS lot as the UK Digital Marketplace lists it, grouped by "
                "supplier: a frame for a reading, listed mechanically. No document is fetched, no term is "
                "called and no figure moves",
        "source": f"{SITE}/g-cloud/search?lot={LOT}",
        "lot": LOT_NAME,
        "listed": datetime.date.today().isoformat(),
        "services_stated_by_site": stated,
        "pages": pages,
        "pages_not_obtained": failed,
        "rows_seen": len(rows),
        "services": len(seen),
        "suppliers": len(sups),
        "services_per_supplier": {"median": per[len(per) // 2], "max": per[-1],
                                  "suppliers_with_one": sum(p == 1 for p in per)},
        "note": "the list moves while it is walked, so rows_seen can exceed services (a service seen on two "
                "pages) and services can fall short of the stated count (one that moved to a page already "
                "read). A supplier is the name the results print; two spellings are two suppliers",
        "licence": "Digital Marketplace content is under the Open Government Licence v3.0 except where otherwise "
                   "stated; suppliers' documents remain their own",
        "by_supplier": sups,
    }
    with open(CATALOGUE, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print(f"{CATALOGUE}: {len(seen)} services of {stated} stated, {len(sups)} suppliers, "
          f"{len(failed)} pages not obtained")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--cache", required=True)
    p.add_argument("--pause", type=float, default=1.0)
    a = ap.parse_args()
    catalogue(a.cache, a.pause)


if __name__ == "__main__":
    main()
