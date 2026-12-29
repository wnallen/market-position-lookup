#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""GSA-approved supplier agreements: the service level and data processing documents they link to.

Sixty-five of the 300 files of corpus gsa-csa-2026 leave the service level or the breach notice
undecided because the document that states it is not in the file. This lists the ones that print
an address for that document, fetches it, and has it read.

Rules fixed on 2026-12-25, before any address was fetched:

  * WHICH FILES. Those where the counted reading of sla_commitment or breach_notification is
    'unclear'. No other call is reopened.
  * WHICH ADDRESSES. Only an address printed in the file's own text whose path names the document:
    SLA matches for an undecided service level, DPA for an undecided breach notice. No search, no
    guessed address, no repair of an address the PDF broke across lines.
  * FETCH. Once each, from the manufacturer's site. A page that does not answer, or does not hold
    the document, leaves the call undecided.
  * READING. The fetched text is put beside the file as a second document and the rubric's
    service level and breach notice fields are read again by the first reader's model; a reader
    of a different model reads every one of them again, blind. A call changes only from
    'unclear', only to what the first reader found, and is marked as resolved from a linked page.
  * WHAT IT IS. The page as the manufacturer publishes it on the day of the fetch: its
    commercial terms today, not the version GSA approved. Every position it touches says how
    many of its calls rest on such a page.

  * A page 'holds the document' when the fetch answers, the text has at least MIN_WORDS words and
    the address is not an index page reached by an anchor. (Added before any reading, after the
    fetch showed pages that are an index or a script-rendered shell.)

    python3 scripts/gsa_links.py list --store DIR     # needs the PDFs and pdftotext
    python3 scripts/gsa_links.py fetch --out DIR      # network: the listed addresses, once each
    python3 scripts/gsa_links.py prepare --store DIR --fetched DIR --run DIR --keys FILE
    python3 scripts/gsa_links.py collect --run DIR --second-run DIR --keys FILE --model M --second-model M
"""
import argparse
import datetime
import hashlib
import html
import ipaddress
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_index_gsa as g  # noqa: E402
import harvest_edgar  # noqa: E402

LINKS = os.path.join(g.DATA, "gsa-csa-linked-documents.yaml")
ADDRESS = re.compile(r"https?://[^\s<>\"')\]]+|www\.[a-z0-9.-]+\.[a-z]{2,}/[^\s<>\"')\]]+", re.I)
SLA = re.compile(r"sla\b|service-?level|uptime|availability", re.I)
DPA = re.compile(r"dpa\b|data-?process|data-?protect|gdpr", re.I)
NEEDS = {"sla_commitment": SLA, "breach_notification": DPA}


def listing(store):
    readings = {r["sha256"]: r for r in g._load(g.READINGS)["readings"]}
    rows = []
    for m in g.drawn():
        r = readings[m["sha256"]]
        need = [k for k in NEEDS if (r["fields"].get(k) or {}).get("status") == "unclear"]
        if not need:
            continue
        found = sorted({u.rstrip(".,;:") for u in ADDRESS.findall(g._text(store, m))})
        row = {"manufacturer": m["manufacturer"], "sha256": m["sha256"], "undecided": need}
        links = [{"for": k, "address": u} for k in need for u in found if NEEDS[k].search(u)]
        if links:
            row["links"] = links
        rows.append(row)
    rows.sort(key=lambda r: r["manufacturer"].lower())
    out = {"what": ("the GSA-approved supplier agreements whose service level or breach notice the counted "
                    "reading left undecided, and the addresses each prints for the document that states it"),
           "rules": {"sla_commitment": SLA.pattern, "breach_notification": DPA.pattern},
           "files": len(rows), "with_an_address": sum("links" in r for r in rows),
           "hosts": sorted({re.sub(r"^https?://", "", x["address"]).split("/")[0].lower()
                            for r in rows for x in r.get("links", [])}),
           "rows": rows}
    with open(LINKS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    print(LINKS, out["files"], "files;", out["with_an_address"], "print an address;", out["hosts"])


MIN_WORDS = 300          # a fetched page with fewer words does not hold the document
AGENT = "Mozilla/5.0 (compatible; research-fetch)"
REREAD = ("sla_commitment", "sla_credits_sole_remedy", "sla_termination_right", "breach_notification")
REREAD_VALUES = ("sla_uptime_pct", "sla_max_credit_pct", "sla_plan_scope", "breach_notification_hours")
READ = os.path.join(g.DATA, "gsa-csa-linked-readings.yaml")


MAX_BYTES = 20 * 1024 * 1024    # no terms page comes near it
MAX_SECONDS = 120               # for one address, however slowly it is served
_DROP = ("script", "style", "noscript", "svg", "nav", "header", "footer")
_BREAK = re.compile(r"(?i)<(br|/p|/div|/li|/h\d|/tr)\s*/?>")
_TAG = re.compile(r"<[^>]+>")


def page_text(raw):
    # the page is whatever stands at an address a vendor's PDF printed: read in one pass, as the
    # other readers are (harvest_edgar.drop_elements), not once per tag that is never closed
    t = harvest_edgar.drop_elements(raw.decode("utf-8", "replace"), _DROP)
    t = harvest_edgar.sub_tags(_TAG, " ", harvest_edgar.sub_tags(_BREAK, "\n", t))
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\r\f]+", " ", html.unescape(t))).strip()


def public(url):
    """Why this address is not fetched, or None. The addresses are printed in suppliers' PDFs, so
    each is a stranger's choice: only https, only the standard port, and only a named host that
    resolves to public addresses and nothing else, which leaves out this machine, the network it
    sits on and a cloud's metadata service."""
    try:
        u = urllib.parse.urlsplit(url)
        host, port = u.hostname, u.port
    except ValueError:
        return "not an address"
    if u.scheme != "https" or not host or u.username is not None or port not in (None, 443):
        return "not a plain https address"
    try:
        ipaddress.ip_address(host)
        return "an address by number, not by name"
    except ValueError:
        pass
    if "." not in host.strip(".") or host.rstrip(".").lower().endswith((".local", ".localhost", ".internal")):
        return "host is not on the public internet"
    if urllib.request.getproxies().get("https") and not urllib.request.proxy_bypass(host):
        return None            # the proxy looks the name up and makes the connection, not this machine
    try:
        found = {a[4][0] for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return "host not found"
    if not found or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        return "host is not on the public internet"
    return None


class _PublicRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is followed only to an address this script would have fetched itself."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        why = public(newurl)
        if why:
            raise urllib.error.URLError(f"redirect refused ({why})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_PublicRedirect)


def get(url):
    """(body, final address) of one https address, within MAX_BYTES and MAX_SECONDS."""
    why = public(url)
    if why:
        raise urllib.error.URLError(why)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    until, parts, size = time.monotonic() + MAX_SECONDS, [], 0
    with _opener.open(req, timeout=40) as resp:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_BYTES or time.monotonic() > until:
                raise urllib.error.URLError("too large or too slow")
            parts.append(chunk)
        return b"".join(parts), resp.geturl()


def fetch(out):
    """Each listed address once. What came back is written beside the address in the list."""
    doc = g._load(LINKS)
    os.makedirs(out, exist_ok=True)
    for row in doc["rows"]:
        for x in row.get("links", []):
            # an address printed without a scheme, or as http, is asked for over https
            url = "https://" + re.sub(r"(?i)^https?://", "", x["address"])
            name = hashlib.sha256(x["address"].encode()).hexdigest()[:16]
            x["fetched"] = datetime.date.today().isoformat()
            try:
                raw, x["final_address"] = get(url.split("#")[0])
            except Exception as e:                                     # refused, missing or unreachable
                x["result"] = f"not fetched: {type(e).__name__} {getattr(e, 'code', '') or getattr(e, 'reason', '')}".strip()
                continue
            text = page_text(raw)
            x["sha256"], x["words"] = hashlib.sha256(raw).hexdigest(), len(text.split())
            x["result"] = "document" if x["words"] >= MIN_WORDS and NEEDS[x["for"]].search(
                x["final_address"] + " " + text[:4000]) else "page does not hold the document"
            if "#" in url and not NEEDS[x["for"]].search(url.split("#")[0]):
                x["result"] = "page does not hold the document"       # an index page, reached by its anchor
            if x["result"] == "document":
                x["file"] = name + ".txt"
                with open(os.path.join(out, x["file"]), "w", encoding="utf-8") as fh:
                    fh.write(text)
            time.sleep(2)
    doc["fetched_documents"] = sum(x.get("result") == "document" for r in doc["rows"] for x in r.get("links", []))
    with open(LINKS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=110, allow_unicode=True)
    for r in doc["rows"]:
        for x in r.get("links", []):
            print(r["manufacturer"], "|", x["for"], "|", x["address"], "|", x["result"], x.get("words", ""))


def prepare(store, fetched, run, keys):
    by = {m["sha256"]: m for m in g.drawn()}
    keymap = {}
    rows = [r for r in g._load(LINKS)["rows"] if any(x.get("result") == "document" for x in r.get("links", []))]
    for i, r in enumerate(rows):
        name = f"vendor_{i + 1:03d}"
        for d in ("docs", "out"):
            os.makedirs(os.path.join(run, "b001", d), exist_ok=True)
        parts = [f"===== DOCUMENT: main — terms =====\n{g.vsr._wrap(g._text(store, by[r['sha256']]))}\n"]
        for x in r["links"]:
            if x.get("result") == "document":
                with open(os.path.join(fetched, x["file"]), encoding="utf-8") as fh:
                    kind = "service level agreement" if x["for"] == "sla_commitment" else "data processing addendum"
                    parts.append(f"===== DOCUMENT: linked — {kind} =====\n{g.vsr._wrap(fh.read())}\n")
        with open(os.path.join(run, "b001", "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(parts))
        keymap[name] = {"manufacturer": r["manufacturer"], "sha256": r["sha256"]}
    with open(keys, "w") as fh:
        json.dump(keymap, fh, indent=1)
    print(len(keymap), "files with a linked document")


def collect(run1, run2, keys, model1, model2):
    with open(keys) as fh:
        km = json.load(fh)
    links = {r["sha256"]: r for r in g._load(LINKS)["rows"]}
    rows = []
    for name, meta in sorted(km.items()):
        got = {}
        for which, run in (("first", run1), ("second", run2)):
            with open(os.path.join(run, "b001", "out", name + ".json"), encoding="utf-8") as fh:
                raw = json.load(fh)
            with open(os.path.join(run, "b001", "docs", name + ".txt"), encoding="utf-8") as fh:
                fields, bad = g.vsr._clean_reading(raw, g.ota_sync.norm(fh.read()))
            got[which] = {"fields": {k: fields[k] for k in REREAD + REREAD_VALUES if k in fields},
                          "quotes_not_found": [b for b in bad if b in REREAD]}
        rows.append({"manufacturer": meta["manufacturer"], "sha256": meta["sha256"],
                     "undecided_before": links[meta["sha256"]]["undecided"],
                     "linked": [x["for"] for x in links[meta["sha256"]]["links"] if x.get("result") == "document"],
                     **got})
    out = {"what": ("the service level and breach notice fields of the GSA-approved supplier agreements that "
                    "link to the document stating them, read again with that document beside the file; two "
                    "blind readers of different models"),
           "rubric": g.RUBRIC, "read": datetime.date.today().isoformat(),
           "reader_models": {"first": model1, "second": model2}, "readings": rows}
    with open(READ, "w", encoding="utf-8") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    print(READ, len(rows), "files")


def resolutions():
    """sha256 -> {field: the first reader's call with the linked document}, for calls that were
    undecided and whose document was fetched. Nothing else changes."""
    if not os.path.exists(READ):
        return {}
    out = {}
    for r in g._load(READ)["readings"]:
        f = r["first"]["fields"]
        take = {}
        for need in r["linked"]:
            if need not in r["undecided_before"] or (f.get(need) or {}).get("status") not in ("present", "absent"):
                continue
            keys = [need] + ([k for k in REREAD + REREAD_VALUES if k.startswith("sla_") and k != need]
                             if need == "sla_commitment" else ["breach_notification_hours"])
            take.update({k: f[k] for k in keys if k in f})
        if take:
            out[r["sha256"]] = take
    return out


def apply(readings):
    """The counted readings with the resolved calls put in, each marked with where it came from."""
    res = resolutions()
    for r in readings:
        for k, v in res.get(r["sha256"], {}).items():
            r["fields"][k] = {**v, "resolved_from": "linked page"} if isinstance(v, dict) else v
    return readings


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").add_argument("--store", required=True)
    sub.add_parser("fetch").add_argument("--out", required=True)
    p = sub.add_parser("prepare")
    for x in ("--store", "--fetched", "--run", "--keys"):
        p.add_argument(x, required=True)
    p = sub.add_parser("collect")
    for x in ("--run", "--second-run", "--keys", "--model", "--second-model"):
        p.add_argument(x, required=True)
    a = ap.parse_args()
    if a.cmd == "list":
        listing(a.store)
    elif a.cmd == "fetch":
        fetch(a.out)
    elif a.cmd == "prepare":
        prepare(a.store, a.fetched, a.run, a.keys)
    else:
        collect(a.run, a.second_run, a.keys, a.model, a.second_model)


if __name__ == "__main__":
    main()
