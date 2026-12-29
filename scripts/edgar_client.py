#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Throttled, cached client for SEC EDGAR, written to the SEC's rules for automated access.

Rules followed (https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data,
read 2026-11-30):
  * every request declares who is asking: `User-Agent: <name> <contact email>`. The value is
    read from the EDGAR_USER_AGENT environment variable and is never stored in this repository;
    the client refuses to run without one that contains an email address.
  * the SEC's limit is 10 requests a second per user across all machines. This client sends at
    most one request every MIN_GAP seconds (default 0.6, under 2 a second) from one process.
  * "download only what you need": every response is cached on disk and never fetched twice.
  * a 403 or 429 from the SEC stops the run. It is not retried and not routed around.
  * only paths robots.txt allows: /Archives/edgar/data on www.sec.gov, and the full-text search
    endpoint on efts.sec.gov. /cgi-bin (browse-edgar) is disallowed there and is not used.
    One more path: /submissions/CIK<ten digits>.json on data.sec.gov, the API the SEC publishes
    for a filer's own record (https://www.sec.gov/search-filings/edgar-application-programming-interfaces;
    the host serves no robots.txt, checked 2026-12-23).

Standard library only.

  EDGAR_USER_AGENT="Example Project contact@example.com" \
      python scripts/edgar_client.py search '"Google Cloud Master Agreement"' --exhibit EX-10
  ... python scripts/edgar_client.py fetch 1872195 0001193125-22-034565:d180840dex1028.htm

Full-text search covers 2001 onward. Notes from the 2026-11-30 survey: hits are per DOCUMENT
(an exhibit is its own hit, with `file_type` such as EX-10.28); there is no exhibit-type filter,
so filter on `file_type` after paging; `forms` takes root form types only ("8-K", not "8-K/A" -
a list containing an amendment type silently returns almost nothing); results stop at 10,000;
the endpoint returns an occasional 500, which is retried with a pause.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

HOSTS = ("www.sec.gov", "efts.sec.gov", "data.sec.gov")
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{:010d}.json"
MIN_GAP = 0.6
MAX_BYTES = 200 * 1024 * 1024   # far above any exhibit; a ceiling, not a working limit
SEARCH = "https://efts.sec.gov/LATEST/search-index?"
_last = [0.0]


def user_agent():
    ua = os.environ.get("EDGAR_USER_AGENT", "").strip()
    if not re.search(r"\S+\s+\S+@\S+\.\S+", ua):
        sys.exit("Set EDGAR_USER_AGENT to '<name> <contact email>'; the SEC requires automated "
                 "clients to declare one.")
    return ua


def allowed(url):
    try:
        u = urllib.parse.urlparse(url)
        port = u.port
    except ValueError:
        return False
    if u.scheme != "https" or u.hostname not in HOSTS or port not in (None, 443) or u.username is not None:
        return False
    # a path is held to its prefix below, and `..` (plain or percent-encoded) would walk out of it
    if re.search(r"(?i)(^|/)(\.|%2e){1,2}(/|$)", u.path) or "\\" in u.path:
        return False
    if u.hostname == "efts.sec.gov":
        return u.path == "/LATEST/search-index"
    if u.hostname == "data.sec.gov":
        return re.fullmatch(r"/submissions/CIK\d{10}\.json", u.path) is not None
    return u.path.startswith("/Archives/edgar/data/")


class _SameRulesRedirect(urllib.request.HTTPRedirectHandler):
    """Follow a redirect only to a URL this client would have fetched directly, so the declared
    User-Agent (a name and a contact email) is never sent to another host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise urllib.error.URLError(f"redirect to a path this client does not fetch: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_SameRulesRedirect)


def _read_capped(resp):
    body = resp.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError(f"response over {MAX_BYTES} bytes: {resp.geturl()}")
    return body


def _inflate(body, wbits):
    """Decompress with the same ceiling as the download, so a small compressed body cannot
    expand without limit."""
    d = zlib.decompressobj(wbits)
    out = d.decompress(body, MAX_BYTES + 1)
    if len(out) > MAX_BYTES:
        raise ValueError(f"decompressed response over {MAX_BYTES} bytes")
    return out


def get(url, cache_dir=".edgar-cache"):
    """Return the body of `url` as bytes, from cache if present."""
    if not allowed(url):
        raise ValueError(f"not an EDGAR path this client fetches: {url}")
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        with open(path, "rb") as fh:
            return fh.read()
    req = urllib.request.Request(
        url, headers={"User-Agent": user_agent(), "Accept-Encoding": "gzip, deflate"})
    for attempt in range(3):
        wait = MIN_GAP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            with _opener.open(req, timeout=60) as resp:
                body, enc = _read_capped(resp), resp.headers.get("Content-Encoding", "")
            _last[0] = time.time()
            if enc == "gzip":
                body = _inflate(body, 31)
            elif enc == "deflate":
                body = _inflate(body, 15)
            with open(path, "wb") as fh:
                fh.write(body)
            return body
        except urllib.error.HTTPError as err:
            _last[0] = time.time()
            if err.code in (403, 429):
                sys.exit(f"SEC answered {err.code} for {url}: stopping. Do not retry or route "
                         "around it; check the declared User-Agent and the request rate.")
            if err.code == 404:
                raise
        except (urllib.error.URLError, TimeoutError):
            _last[0] = time.time()
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"no answer after 3 tries: {url}")


def search(query, forms=None, start=None, end=None, max_pages=10, cache_dir=".edgar-cache"):
    """Yield full-text search hits (dicts) for `query`, 100 a page, up to `max_pages`."""
    for page in range(max_pages):
        params = {"q": query}
        if forms:
            params["forms"] = forms
        if start:
            params.update({"dateRange": "custom", "startdt": start,
                           "enddt": end or time.strftime("%Y-%m-%d")})
        if page:
            params["from"] = page * 100
        url = SEARCH + urllib.parse.urlencode(params)
        for attempt in range(4):
            data = json.loads(get(url, cache_dir))
            if "hits" in data:
                break
            # the search service now and then answers 200 with an error body (its own back end
            # was busy): that is not a result, so it is dropped from the cache and asked again
            os.remove(os.path.join(cache_dir, hashlib.sha1(url.encode()).hexdigest()))
            time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError(f"search answered with an error body four times: {url}")
        hits = data["hits"]["hits"]
        for hit in hits:
            src = hit["_source"]
            yield {"id": hit["_id"], "file_type": (src.get("file_type") or "").upper(),
                   "description": src.get("file_description"), "form": src.get("form"),
                   "filed": src.get("file_date"), "ciks": src.get("ciks") or [],
                   "filer": (src.get("display_names") or [""])[0],
                   "total": data["hits"]["total"]["value"]}
        if len(hits) < 100:
            return


def exhibit_url(cik, hit_id):
    """`hit_id` is '<accession>:<filename>' as the search returns it."""
    accession, filename = hit_id.split(":", 1)
    if not re.fullmatch(r"[\d-]+", accession) or not re.fullmatch(r"[\w.-]+", filename) or filename.startswith("."):
        raise ValueError(f"not a filing's exhibit: {hit_id[:80]!r}")
    return (f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/"
            f"{accession.replace('-', '')}/{filename}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default=".edgar-cache")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="full-text search; prints one hit a line")
    s.add_argument("query")
    s.add_argument("--forms", help="root form types, comma-separated, e.g. 8-K,S-1")
    s.add_argument("--start", help="YYYY-MM-DD")
    s.add_argument("--end", help="YYYY-MM-DD")
    s.add_argument("--exhibit", help="keep only file types starting with this, e.g. EX-10")
    s.add_argument("--max-pages", type=int, default=3)
    f = sub.add_parser("fetch", help="download one exhibit to the cache and print its path")
    f.add_argument("cik")
    f.add_argument("hit_id", help="<accession>:<filename>")
    args = ap.parse_args()
    if args.cmd == "search":
        for hit in search(args.query, args.forms, args.start, args.end, args.max_pages,
                          args.cache):
            if args.exhibit and not hit["file_type"].startswith(args.exhibit.upper()):
                continue
            print("\t".join([hit["filed"] or "", hit["form"] or "", hit["file_type"],
                             hit["filer"], (hit["ciks"] or [""])[0], hit["id"]]))
    else:
        url = exhibit_url(args.cik, args.hit_id)
        get(url, args.cache)
        print(os.path.join(args.cache, hashlib.sha1(url.encode()).hexdigest()), url)


if __name__ == "__main__":
    main()
