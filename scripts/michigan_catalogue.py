#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Michigan's MiDEAL contracts, listed: every contract the State's MiDEAL pages link, with its vendor.

The State of Michigan's Contract List (DTMB, Contract Connect) is a Power BI report in a frame:
nothing in the page's HTML lists a contract, so a plain client cannot walk it. The MiDEAL
contract search beside it is ordinary HTML: one page a category, each naming the vendors, the
contract numbers and the contract documents. This lists those pages mechanically, so that a
reading can be drawn from them. No document is fetched, no term is called and no figure moves.

    python3 scripts/michigan_catalogue.py list --cache <dir> [--pause 1.0]    # needs the network

MiDEAL is the part of the State's contracts that local governments may also buy from. It is
not the whole Contract List, and how much of it is not known from here.

Pages are found two ways and joined: the department's sitemap, and the links each MiDEAL page
carries to another. What is kept for a contract: the category page, the vendor as the page
prints it, the contract number, the date the page says it expires and the document's address.
Contact names, telephone numbers and e-mail addresses on the pages are not kept. The site's
robots.txt disallowed none of these paths on 2027-01-02; pages are fetched one at a time with
a pause, and a page already in the cache is not fetched again.

The pages are written by hand, so the vendor is taken as the last bold text before the
document's link. Where there is none the vendor is left empty and the page is listed under
`contracts_without_vendor` for a person to look at.
"""
import argparse
import datetime
import hashlib
import html
import os
import re
import subprocess
import sys
import time

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
CATALOGUE = os.path.join(DATA, "michigan-mideal-catalogue.yaml")
SITE = "https://www.michigan.gov"
SITEMAP = SITE + "/dtmb/sitemap.xml"
ROOT = "/dtmb/procurement/mideal-extended-purchasing-program/mideal-contract-search"
UA = "market-position-lookup/1 (public-records catalogue)"
MAX_PAGES = 1000
CURL_SECONDS = 180

BODY = re.compile(r'<section[^>]*id="pagebody".*?(?=<section[^>]*section__pagefooter)', re.S)
DOC = re.compile(r'<a\s[^>]*href="(/dtmb/-/media/[^"]*?/Procurement/Contracts/[^"]*?\.pdf)(?:\?[^"]*)?"[^>]*>(.*?)</a>',
                 re.S | re.I)
BOLD = re.compile(r"<(strong|b)\b[^>]*>(.*?)</\1>", re.S | re.I)
EXPIRES = re.compile(r"Contract\s+Expires?\s*:?\s*(\d{1,2}/\d{1,2}/\d{2,4})", re.I)
TITLE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
LINK = re.compile(r'href="(?:https://www\.michigan\.gov)?(' + re.escape(ROOT) + r'[^"#?]*)"', re.I)
NUMBER = re.compile(r"^(?=(?:\D*\d){5})[0-9A-Za-z][0-9A-Za-z-]{5,17}$")      # 071B4300149, 230000000198
LEADING = re.compile(r"^(\d{3}[A-Za-z]\d{7}|\d{7,15})(?![0-9A-Za-z])")       # 071B4300137_CGI_contract
SHORT = re.compile(r"^\d{4,5}$")                       # design and construction contracts: 01044, 1107
BESIDE = re.compile(r"pric|schedule|attachment|exhibit|w-?9|sign-?up|\bform\b|guide|instructions", re.I)
NOT_A_VENDOR = re.compile(r"^(overview|contract|contact|phone|email|primary|secondary|view|note|please)\b", re.I)


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_in(bold):
    """The vendor a bold run names: its last line that is not a label. A heading or a logo may sit
    in the same run above the name."""
    for part in reversed(re.split(r"<br\s*/?>|</p>|</div>", bold, flags=re.I)):
        t = re.sub(r"\s*Contract\s*#?\s*:?\s*$", "", clean(part).rstrip(":").strip(), flags=re.I).strip()
        if t and not NOT_A_VENDOR.match(t):
            return t
    return ""


def parse(page):
    """(title, [{vendor, contract, expires, document}], [other documents], [linked MiDEAL paths]) of
    one page. A contract is a document whose link text, or failing that its file name, is a contract
    number, or starts with one, and that is not named as a schedule or attachment; any other document (a price schedule, a guide) is counted apart and never listed."""
    title = TITLE.search(page)
    body = BODY.search(page)
    body = body.group(0) if body else ""
    out, other, listed = [], [], set()
    for m in DOC.finditer(body):
        document, text = html.unescape(m.group(1)), clean(m.group(2))
        stem = document.rsplit("/", 1)[-1][:-4]
        lead = LEADING.match(stem)
        number = (text if NUMBER.match(text) or SHORT.match(text) else stem if NUMBER.match(stem)
                  else lead.group(1) if lead else stem if SHORT.match(stem) else "")
        if not number or BESIDE.search(text) or BESIDE.search(stem):
            other.append({"text": text[:80], "document": document})
            continue
        if document.lower() in listed:      # one document under two links of the same page (a split link)
            continue
        listed.add(document.lower())
        vendor = ""
        for b in BOLD.finditer(body, 0, m.start()):
            vendor = name_in(b.group(2)) or vendor
        # a bold block may open before the link and hold the vendor's name up to it
        opened = max(body.rfind("<strong", 0, m.start()), body.rfind("<b>", 0, m.start()))
        closed = max(body.rfind("</strong>", 0, m.start()), body.rfind("</b>", 0, m.start()))
        if opened > closed:
            vendor = name_in(body[opened:m.start()]) or vendor
        exp = EXPIRES.search(clean(body[m.end():m.end() + 1500]))
        out.append({"vendor": vendor, "contract": number, "expires": exp.group(1) if exp else "",
                    "document": document})
    links = sorted({p.rstrip("/").lower() for p in LINK.findall(page)})
    return (clean(title.group(1)) if title else "", out, other, links)


def get(url, path):
    r = subprocess.run(["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "-m", "120", "-A", UA,
                        "-w", "%{http_code}", "-o", path, "--", url], capture_output=True, timeout=CURL_SECONDS)
    code = r.stdout.decode().strip()
    if r.returncode or code != "200":
        if os.path.exists(path):
            os.remove(path)
        return code or f"curl {r.returncode}"
    return None


def cached(cache, url, pause):
    """The page at url, from the cache or fetched into it; (text, None) or (None, the answer)."""
    path = os.path.join(cache, hashlib.sha256(url.encode()).hexdigest()[:24] + ".html")
    if not os.path.exists(path):
        err = get(url, path)
        time.sleep(pause)
        if err in ("429", "403"):
            sys.exit(f"{url}: the site answered {err}; stopped. Run again later: the cache is kept")
        if err:
            return None, err
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read(), None


def walk(cache, pause=1.0):
    os.makedirs(cache, exist_ok=True)
    sitemap, err = cached(cache, SITEMAP, pause)
    if err:
        sys.exit(f"the sitemap was not obtained: {err}")
    from_sitemap = sorted({p.rstrip("/").lower() for p in
                           re.findall(r"<loc>\s*https://www\.michigan\.gov(" + re.escape(ROOT) + r"[^<\s]*)", sitemap)})
    queue, seen, pages, failed = [ROOT] + from_sitemap, set(), [], []
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        if len(seen) >= MAX_PAGES:
            sys.exit(f"more than {MAX_PAGES} pages under {ROOT}; stopped")
        seen.add(path)
        page, err = cached(cache, SITE + path, pause)
        if err:
            failed.append({"page": path, "answer": err})
            continue
        title, contracts, other, links = parse(page)
        pages.append({"page": path, "title": title, "contracts": contracts, "other": other,
                      "in_sitemap": path in from_sitemap})
        queue += [p for p in links if p not in seen]
    return from_sitemap, pages, failed


def catalogue(cache, pause):
    from_sitemap, pages, failed = walk(cache, pause)
    rows, by_doc = [], {}
    for p in sorted(pages, key=lambda x: x["page"]):
        for c in p["contracts"]:
            r = {"category": p["title"], "page": p["page"][len(ROOT):] or "/", **c}
            rows.append(r)
            by_doc.setdefault(c["document"].lower(), []).append(r)
    vendors = sorted({r["vendor"] for r in rows if r["vendor"]}, key=str.lower)
    with_doc = [p for p in pages if p["contracts"]]
    doc = {
        "what": "every contract document the State of Michigan's MiDEAL contract search pages link, with the "
                "vendor, contract number and expiry date each page prints: a frame for a reading, listed "
                "mechanically. No document is fetched, no term is called and no figure moves",
        "source": SITE + ROOT,
        "listed": datetime.date.today().isoformat(),
        "pages_in_sitemap": len(from_sitemap),
        "pages_walked": len(pages),
        "pages_found_by_link_only": sorted(p["page"][len(ROOT):] for p in pages
                                           if not p["in_sitemap"] and p["page"] != ROOT),
        "pages_not_obtained": failed,
        "pages_with_a_document": len(with_doc),
        "pages_without_a_document": sorted(p["page"][len(ROOT):] or "/" for p in pages if not p["contracts"]),
        "other_documents_not_listed": sum(len(p["other"]) for p in pages),
        "rows": len(rows),
        "documents": len(by_doc),
        "vendors": len(vendors),
        "contracts_without_vendor": sorted({r["page"] for r in rows if not r["vendor"]}),
        "note": "MiDEAL is the part of the State's contracts open to local governments, not the whole Contract "
                "List, which is published only as a Power BI report. The pages are written by hand: a vendor is "
                "the last bold text before the document's link, and two spellings are two vendors. A document "
                "linked from two pages is two rows and one document. A linked document whose link text and file "
                "name are neither a contract number (a price schedule, a guide) is counted in other_documents_not_listed only. Contact names, telephone numbers and "
                "e-mail addresses on the pages are not kept",
        "licence": "public procurement record (State of Michigan); the contract documents remain the parties' own",
        "contracts": rows,
    }
    with open(CATALOGUE, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print(f"{CATALOGUE}: {len(rows)} rows, {len(by_doc)} documents, {len(vendors)} vendors, "
          f"{len(pages)} pages walked, {len(failed)} not obtained, "
          f"{len(doc['contracts_without_vendor'])} pages with a contract and no vendor")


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
