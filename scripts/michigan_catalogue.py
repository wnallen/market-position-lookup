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
    python3 scripts/michigan_catalogue.py contract-list --cache <dir>         # needs the network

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

`contract-list` lists the whole Contract List from the report itself. The State publishes the
report to the web with no sign-in; the page names the report's key, the report's own page names
the service that answers for it, and that service gives the report's definition and answers the
query its table makes. The query sent is the table's, cut down: the contract number, vendor,
contracting agency, description, expiry date and document address, under the filters the
report's page itself applies (read from the definition, never written here). The buyer's name
and e-mail address, which the table also shows, are not asked for. Nothing the report does not
show is asked for. This is the interface the report's own page uses, not a documented one: if
the report's table or its model changes, the command stops and says what it found.
"""
import argparse
import datetime
import hashlib
import base64
import html
import json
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


# ---- the whole Contract List, from the report the State publishes to the web ----

CONTRACT_LIST = os.path.join(DATA, "michigan-contract-list.yaml")
LIST_PAGE = SITE + "/dtmb/procurement/contractconnect/contract-list"
FRAME = re.compile(r'<iframe[^>]*src="(https://app\.powerbigov\.us/view\?r=([A-Za-z0-9_=-]+))"')
CLUSTER = re.compile(r"resolvedClusterUri\s*=\s*'(https://[a-z0-9-]+)-redirect(\.analysis\.usgovcloudapi\.net)/'")
TABLE, CONTRACT = "tblSIGMAContract", "tblContract"
# what is asked for, as (entity, column, our key); the table shows these and the buyer, who is left out
COLUMNS = [(TABLE, "FullContractNum", "contract"), (TABLE, "VendorName", "vendor"),
           (TABLE, "OwnAgencyAcro", "agency"), (TABLE, "ContractDescription", "description"),
           (TABLE, "ExpDate", "expires"), (CONTRACT, "PathToContract", "document")]
ALIAS = {TABLE: "s", CONTRACT: "c"}
WINDOW = 10000
# A contractor may be a person under their own name. Company names identify the documents and
# stay; a person's name adds nothing to a market read, so such a row is counted and not listed.
# A pattern check, not name recognition: two to four words, a common given name first, and no
# word or mark of an organisation. A person with an uncommon given name passes, so a new
# listing still needs its unmarked names read by eye.
ORGANISATION = re.compile(
    r"\b(inc|incorporated|llc|l\.l\.c|corp|corporation|co|company|ltd|limited|lp|llp|pllc|plc|pc|group|services?"
    r"|associates|university|college|county|city|foundation|institute|systems?|solutions|technolog\w*|center"
    r"|association|department|partners\w*|consult\w*|enterprises?|trust|bank|authority|council|district|society"
    r"|network|dba|and|of|the|for|by|supply|sales|products|industries|laborator\w*|contract\w*|architect\w*"
    r"|rentals?|brands|holdings|schools?|hospital|clinic|church|program|alliance|ministries|development|protection)\b|&|\d|\.com|/", re.I)
GIVEN = frozenset("""aaron adam alan albert alex alexander alice allen amanda amy andrea andrew angela ann anna anne
anthony arthur ashley barbara becki becky benjamin betty beverly bill bob bonnie bradley brandon brenda brian bruce carl
carol carolyn catherine charles cheryl chris christina christine christopher cindy craig cynthia dale daniel darrell
david dawn dean deborah debra denise dennis derek diana diane donald donna dorothy douglas earl edward elizabeth
ellen emily eric ernest eugene evelyn frank fred gary george gerald gloria greg gregory harold heather helen henry
ivan jack jacob james jane janet janice jason jean jeff jeffery jeffrey jennifer jenna jeremy jerry jessica jesus jill
jim joan joe john jonathan jordan jose joseph joshua joyce juan judith judy julia julie justin karen katherine
kathleen kathy keith kelly kenneth kevin kim kimberly kirk kyle larry laura lauren lawrence lena leonard linda lisa
lori louis margaret maria marie marilyn mark martha martin mary matthew melissa michael michelle mike nancy
nathan nicholas nicole pamela patricia patrick paul paula pedro peter philip phillip rachel ralph randy raymond
rebecca richard rita robert robin rodney roger ronald rose roy russell ruth ryan sally samuel sandra sara sarah
scott sean sharon shawn sheila shirley stephanie stephen steve steven susan tammy teresa terry theodora theresa
thomas timothy tina todd tom tony tyler victoria virginia walter wayne wendy william""".split())


def is_person(vendor):
    words = re.sub(r"[.,]", " ", vendor or "").split()
    return (2 <= len(words) <= 4 and not ORGANISATION.search(vendor) and words[0].lower() in GIVEN
            and all(re.fullmatch(r"[A-Za-z'’-]+", w) for w in words))

MAX_WINDOWS = 20


def api(url, path, key, body=None):
    """The JSON the report's service answers with, from the cache or fetched into it."""
    if not os.path.exists(path):
        args = ["curl", "--globoff", "-sS", "--proto", "=https", "--max-redirs", "0", "-m", "120", "-A", UA,
                "-H", f"X-PowerBI-ResourceKey: {key}", "-H", "Accept: application/json", "-w", "%{http_code}", "-o", path]
        if body is not None:
            args += ["-H", "Content-Type: application/json", "--data-binary", json.dumps(body)]
        r = subprocess.run(args + ["--", url], capture_output=True, timeout=CURL_SECONDS)
        code = r.stdout.decode().strip()
        if r.returncode or code != "200":
            if os.path.exists(path):
                os.remove(path)
            sys.exit(f"{url}: the service answered {code or 'curl ' + str(r.returncode)}; stopped")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _files(node, out):
    if isinstance(node, dict):
        if "filePath" in node and "content" in node:
            out.append(node)
        for v in node.values():
            _files(v, out)
    elif isinstance(node, list):
        for v in node:
            _files(v, out)
    return out


def _realias(node, names):
    """A filter's condition with its own table names replaced by the query's."""
    if isinstance(node, dict):
        return {k: (names[v] if k == "Source" and v in names else _realias(v, names)) for k, v in node.items()}
    if isinstance(node, list):
        return [_realias(v, names) for v in node]
    return node


def report_query(definition):
    """(model id, the report's name, the query's Where, the filters in words) from a report's
    definition. Stops if the report has no single page with one table showing every column asked
    for, or if a page filter is on a table the query does not use."""
    model = definition["models"][0]["id"]
    ex = definition["exploration"]
    files = _files(json.loads(ex["explorationContent"]["explorationDocument"]), [])
    tables = [f["content"] for f in files if isinstance(f["content"], dict)
              and (f["content"].get("visual") or {}).get("visualType") == "tableEx"]
    pages = [f["content"] for f in files if f["filePath"].endswith("page.json")]
    if len(tables) != 1 or len(pages) != 1:
        sys.exit(f"the report has {len(pages)} pages and {len(tables)} tables, not one of each; stopped")
    shown = {p.get("queryRef") for role in tables[0]["visual"]["query"]["queryState"].values()
             for p in role.get("projections", [])}
    missing = [f"{e}.{c}" for e, c, _ in COLUMNS if f"{e}.{c}" not in shown]
    if missing:
        sys.exit(f"the report's table no longer shows {missing}; stopped")
    where, words = [], []
    for f in (pages[0].get("filterConfig") or {}).get("filters", []):
        flt = f.get("filter")
        if not flt:
            continue
        names = {}
        for src in flt["From"]:
            if src["Entity"] not in ALIAS:
                sys.exit(f"a page filter is on {src['Entity']}, which the query does not use; stopped")
            names[src["Name"]] = ALIAS[src["Entity"]]
        where += _realias(flt["Where"], names)
        words.append(f"{f['field']['Column']['Property']}: {json.dumps(flt['Where'], sort_keys=True)}")
    return model, (ex.get("report") or {}).get("displayName"), where, words


def query_body(model, where, restart=None):
    def col(entity, prop):
        return {"Column": {"Expression": {"SourceRef": {"Source": ALIAS[entity]}}, "Property": prop}}
    window = {"Count": WINDOW}
    if restart:
        window["RestartTokens"] = restart
    query = {"Version": 2,
             "From": [{"Name": a, "Entity": e, "Type": 0} for e, a in ALIAS.items()],
             "Select": [dict(col(e, c), Name=f"{e}.{c}") for e, c, _ in COLUMNS],
             "Where": where,
             "OrderBy": [{"Direction": 1, "Expression": col(TABLE, "FullContractNum")}]}
    binding = {"Primary": {"Groupings": [{"Projections": list(range(len(COLUMNS)))}]},
               "DataReduction": {"DataVolume": 3, "Primary": {"Window": window}}, "Version": 1}
    return {"version": "1.0.0", "cancelQueries": [], "modelId": model,
            "queries": [{"QueryId": "", "Query": {"Commands": [
                {"SemanticQueryDataShapeCommand": {"Query": query, "Binding": binding}}]}}]}


def decode(dsr):
    """(rows, restart tokens or None) of one answer. A row gives only the values that differ from
    the row before: bit i of R says column i repeats it, bit i of Ø says it is empty, and a column
    with a dictionary gives an index into it."""
    ds = dsr["DS"][0]
    dicts, schema, prev, rows = ds.get("ValueDicts", {}), None, None, []
    for r in ds["PH"][0]["DM0"]:
        schema = r.get("S", schema)
        repeat, empty, given, row = r.get("R", 0), r.get("Ø", 0), iter(r.get("C", [])), []
        for i, s in enumerate(schema):
            if repeat >> i & 1:
                row.append(prev[i])
            elif empty >> i & 1:
                row.append(None)
            else:
                v = next(given)
                row.append(dicts[s["DN"]][v] if "DN" in s and isinstance(v, int) else v)
        rows.append(row)
        prev = row
    return rows, ds.get("RT")


def _date(ms):
    if not isinstance(ms, (int, float)):
        return ""
    return (datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms)).date().isoformat()


def contract_list(cache):
    os.makedirs(cache, exist_ok=True)
    page, err = cached(cache, LIST_PAGE, 0)
    frame = FRAME.search(page or "")
    if err or not frame:
        sys.exit(f"the Contract List page gave no report frame ({err or 'no frame'}); stopped")
    key = json.loads(base64.b64decode(frame.group(2) + "=" * (-len(frame.group(2)) % 4)))["k"]
    view, err = cached(cache, frame.group(1), 0)
    cluster = CLUSTER.search(view or "")
    if err or not cluster:
        sys.exit(f"the report's page named no service ({err or 'no cluster address'}); stopped")
    service = f"{cluster.group(1)}-api{cluster.group(2)}"
    definition = api(f"{service}/public/reports/{key}/modelsAndExploration?preferReadOnlySession=true",
                     os.path.join(cache, "report-definition.json"), key)
    model, name, where, words = report_query(definition)
    rows, restart, windows = [], None, 0
    while True:
        windows += 1
        ans = api(f"{service}/public/reports/querydata?synchronous=true",
                  os.path.join(cache, f"report-rows-{windows:02d}.json"), key, query_body(model, where, restart))
        got, restart = decode(ans["results"][0]["result"]["data"]["dsr"])
        rows += got
        if not restart:
            break
        if windows >= MAX_WINDOWS:
            sys.exit(f"more than {MAX_WINDOWS} windows of {WINDOW} rows; stopped")
    out, seen, people = [], set(), 0
    for r in rows:
        d = dict(zip([k for _, _, k in COLUMNS], r))
        d = {k: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v for k, v in d.items()}
        d["expires"] = _date(d["expires"])
        d["document"] = (d["document"] or "").split("?")[0]
        d = {k: (v or "") for k, v in d.items()}
        if is_person(d["vendor"]):
            people += 1
            continue
        if d["contract"] in seen:
            sys.exit(f"contract {d['contract']} is listed twice; stopped")
        seen.add(d["contract"])
        out.append(d)
    out.sort(key=lambda d: d["contract"])
    linked = [d for d in out if d["document"]]
    agencies = {}
    for d in out:
        agencies[d["agency"]] = agencies.get(d["agency"], 0) + 1
    doc = {
        "what": "every contract the State of Michigan's Contract List report shows, with the vendor, contracting "
                "agency, description, expiry date and document address the report gives: a frame for a reading, "
                "listed mechanically. No document is fetched, no term is called and no figure moves",
        "source": LIST_PAGE,
        "report": name,
        "listed": datetime.date.today().isoformat(),
        "filters_the_report_applies": words,
        "contracts_the_report_shows": len(out) + people,
        "contracts_of_individuals_not_listed": people,
        "contracts": len(out),
        "vendors": len({d["vendor"] for d in out if d["vendor"]}),
        "with_a_document": len(linked),
        "documents": len({d["document"].lower() for d in linked}),
        "by_agency": dict(sorted(agencies.items(), key=lambda kv: (-kv[1], kv[0]))),
        "note": "the report is published to the web by the State with no sign-in, and is read through the "
                "interface its own page uses, which is not a documented one. The rows are the report's table "
                "under the report's own page filters; the buyer's name and e-mail address, which the table "
                "also shows, are not asked for. A vendor is the name the State's system holds; two spellings "
                "are two vendors. A contract whose contractor reads as a person under their own name (a pattern "
                "check on the name) is counted and not listed. A contract the report gives no document for is listed with none",
        "licence": "public procurement record (State of Michigan); the contract documents remain the parties' own",
        "rows": out,
    }
    with open(CONTRACT_LIST, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=118, allow_unicode=True)
    print(f"{CONTRACT_LIST}: {len(out)} contracts listed, {people} of individuals not listed, {doc['vendors']} vendors, "
          f"{len(linked)} with a document ({doc['documents']} distinct)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--cache", required=True)
    p.add_argument("--pause", type=float, default=1.0)
    c = sub.add_parser("contract-list")
    c.add_argument("--cache", required=True)
    a = ap.parse_args()
    if a.cmd == "contract-list":
        contract_list(a.cache)
    else:
        catalogue(a.cache, a.pause)


if __name__ == "__main__":
    main()
