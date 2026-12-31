#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build the Market Workbench: one self-contained, offline HTML file for the whole index.

    python3 scripts/build_workbench.py                          # -> workbench/market-workbench.html
    python3 scripts/build_workbench.py --index /tmp/joined.yaml --out /tmp/workbench.html
    python3 scripts/build_workbench.py --check                  # exit 1 if the shipped file is stale
    python3 scripts/build_workbench.py --fragment --out X.html  # no doctype/html wrapper (for hosts
                                                                # that supply their own skeleton)

The workbench is a VIEW of the query engine, never a second engine. Every figure it can show
is produced here by `query_market.build_query_payload` — the same function behind
`query --json` — so the insufficiency gate, the census rules, and the measurement-kind labels
are applied before the data leaves Python. A gated stratum reaches the page as a gate and a
reason with no number attached; nothing in the page's script can un-gate it. The page makes no
network requests: the deal sheet a user builds in it stays in their browser.

Output is deterministic for a given index + alias/concept files (no clock, no randomness), so
`--check` can tell whether the committed workbench still matches the committed index. Staleness
is computed in the page from the embedded dates, at viewing time.

An index joined with an estate fragment (Step 2c) adds a "Your book" lens and book-vs-market
compares. That build contains the user's private contract labels: write it outside the repo.
"""
import argparse
import base64
import collections
import contextlib
import hashlib
import io
import json
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import query_market as qm  # noqa: E402
import workbench_documents  # noqa: E402

TEMPLATE = os.path.join(HERE, "workbench_template.html")
DEFAULT_OUT = os.path.join(HERE, "..", "workbench", "market-workbench.html")
DATA_SLOT = "/*__MPL_DATA__*/"
# The documents behind the figures travel in a block of their own, read by the page only when a
# list of documents is first opened, so the page opens as fast as it did without them.
DOCS_SLOT = "/*__MPL_DOCS__*/"
# The standalone page promises to make no network requests. The browser holds it to that: only
# the page's own script and inline styles run, and nothing may be fetched, framed or posted.
# The script is named by its SHA-256 (script_hash), so a script that is not the page's own does
# not run, whoever put it there: one written into a copy of the file is refused like any other.
# A fragment (--fragment) carries no policy: its host page sets its own.
CSP = ("default-src 'none'; script-src {scripts}; style-src 'unsafe-inline'; "
       "base-uri 'none'; form-action 'none'")
_PAGE_SCRIPT = re.compile(r"<script>(.*?)</script>", re.S)


def script_hash(text):
    """The source a policy names an inline script by: 'sha256-<base64 of the digest>'."""
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


def policy(page):
    """The standalone page's policy: it allows the one script the template carries, by hash.
    The two data blocks are JSON, which a browser never runs, so they need no entry."""
    scripts = _PAGE_SCRIPT.findall(page)
    if len(scripts) != 1:
        sys.exit(f"FATAL: the template must carry exactly one script to run; found {len(scripts)}")
    return CSP.format(scripts=script_hash(scripts[0]))


def checksum_path(out):
    return out + ".sha256"


def checksum_line(page, out):
    """What `sha256sum` writes for the page, so `sha256sum -c` reads it back."""
    return f"{hashlib.sha256(page.encode('utf-8')).hexdigest()}  {os.path.basename(out)}\n"


LAYOUT = os.path.join(HERE, "..", "data", "workbench.yaml")
SIGNED = os.path.join(HERE, "..", "data", "signed-agreements.yaml")
PUBLIC = {k: os.path.join(HERE, "..", "data", f"vendor-{k}.yaml")
          for k in ("gsa-readings", "uk-readings", "uk-orderforms")}
CORPORATE = re.compile(r"\b(inc|llc|corp|corporation|ltd|co|lp|plc|as|pty|d/b/a.*)\b\.?", re.I)

# Deal-context lens for each corpus contract_type; unknown types get their own lens.
LENS_RULES = (("nda", "NDAs"), ("merger", "M&A"), ("purchase agreements", "M&A"), ("saas", "SaaS vendor paper"),
              ("commercial", "Commercial contracts"),
              # signed services and technology agreements are commercial paper: they sit with
              # CUAD, as the deal NDAs sit with ContractNLI and the 2022 mergers with MAUD
              ("services and technology agreements", "Commercial contracts"),
              ("licence, distribution", "Commercial contracts"),
              # GSA-approved supplier agreements: its own lens, so federal paper is never read as commercial
              ("approved for federal buyers", "Federal supplier paper"),
              # G-Cloud suppliers' terms: its own lens too, framework paper for UK public bodies
              ("uk public-sector buyers", "UK framework paper"),
              # LEDGAR: every kind of material contract together, read by its own headings
              ("material-contract exhibits", "Mixed material contracts"))
# The order of the lens tabs: by deal context, not by the order corpora were added to the
# index. A lens not named here follows these; the user's own book comes last.
LENS_ORDER = ("Commercial contracts", "SaaS vendor paper", "NDAs", "M&A",
              "Mixed material contracts")


def lens_of(corpus):
    if corpus.get("census"):
        return "Your book"
    ct = str(corpus.get("contract_type", "")).lower()
    for needle, label in LENS_RULES:
        if needle in ct:
            return label
    return corpus.get("name", "Other")


def lens_order(corpora):
    seen = list(dict.fromkeys(c["lens"] for c in corpora.values()))
    rest = [x for x in seen if x not in LENS_ORDER and x != "Your book"]
    return ([x for x in LENS_ORDER if x in seen] + rest
            + (["Your book"] if "Your book" in seen else []))


def stratum_record(ix, pid, p, stratum):
    """The page's view of one position x stratum: the --json payload minus what is stored
    once at corpus/position level. Gated payloads carry no stats, so neither does this."""
    q, _rc = qm.build_query_payload(ix, pid, p, stratum)
    rec = {"gate": q["gate"]}
    if q.get("floor"):
        rec["floor"] = True
        if q["floor_kind"] != "declared":
            rec["floor_kind"] = q["floor_kind"]
    for k in ("note", "n", "n_parsed", "named_cases", "stats", "confidence", "divergence", "modal",
              "missingness_caution", "base_rate", "band_edge", "census_note", "lens_divergence"):
        if k in q:
            rec[k] = q[k]
    if "negotiation_band" in q:
        rec["band"] = q["negotiation_band"]
        rec["contra"] = q["contradiction_caution"]
        rec["postures"] = {k: {"leverage": v["leverage"], "framing_band": v["framing_band"]}
                           for k, v in q["postures"].items()}
    return rec


_EDGAR = {}


def edgar_source(e):
    """Where a quoted EDGAR exhibit is filed, and when: its address on sec.gov from the manifest
    that lists it, so language copied from the page can be cited. Empty for any other source."""
    if e.get("source_url") or ":" not in str(e.get("doc_id", "")):
        return {}
    if not _EDGAR:
        data = os.path.dirname(qm.DEFAULT_INDEX)
        for name in sorted(os.listdir(data)):
            if name.startswith("edgar-") and name.endswith("-manifest.yaml"):
                with open(os.path.join(data, name), encoding="utf-8") as f:
                    doc = yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
                for x in doc.get("exhibits") or []:
                    _EDGAR[str(x.get("id"))] = x
        _EDGAR.setdefault("", {})
    x = _EDGAR.get(str(e["doc_id"]))
    if not x or not str(x.get("cik", "")).isdigit():
        return {}
    accession, _, name = str(e["doc_id"]).partition(":")
    if not re.fullmatch(r"[0-9-]+", accession) or not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        return {}
    return {"source_url": f"https://www.sec.gov/Archives/edgar/data/{int(x['cik'])}/{accession.replace('-', '')}/{name}",
            "filed": str(x.get("filed") or "")}


def load_yaml(path):
    try:
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except OSError:
        return {}


def vintage_of(cid, c, layout):
    """When the corpus's documents date from. Harvested corpora carry their own dates; the
    others take the label their calibration notes support (data/workbench.yaml)."""
    if c.get("oldest_record") and c.get("newest_record"):
        old, new = str(c["oldest_record"]), str(c["newest_record"])
        return {"label": f"terms harvested {old[:7]} to {new[:7]}", "end": int(new[:4])}
    v = (layout.get("vintage") or {}).get(cid)
    return {"label": str(v["label"]), "end": int(v["end"])} if v else None


def build_topics(ix, layout):
    """Reading lists for one issue across lenses. Navigation only: no figure is derived."""
    out = []
    for t in layout.get("topics") or []:
        ids = [p for p in t.get("positions", []) if p in ix["positions"]]
        for pre in t.get("prefixes", []):
            ids += [p for p in ix["positions"] if p.startswith(pre) and p not in ids]
        if ids:
            out.append({"id": t["id"], "title": t["title"], "also": t.get("also", []),
                        "positions": ids})
    return out


def party_key(name):
    return re.sub(r"[^a-z0-9]+", " ", CORPORATE.sub("", str(name or "").lower())).strip()


def _moved(r, labels, ix, favours, fp):
    """The fields of one reading that differ from the vendor's corpus record, with the quote.
    Direction is given only for a present/absent swap on a field with a side, as the engine
    does for the cited agreements; a term the federal rule removes is marked, not directed,
    and so is a customer protection that is merely missing from the file."""
    out, rule = [], set(r.get("federal_rule") or [])
    theirs = r.get("paper") in ("framework", "buyer")     # a UK framework's or the buyer's own terms
    for f, how in (r.get("against_corpus_record") or {}).items():
        if not str(how).startswith("moved: "):
            continue
        cell = (r.get("fields") or {}).get(f)
        o, _, g = str(how)[7:].partition(" -> ")
        row = {"f": labels.get(f, f.replace("_", " ")), "how": str(how)[7:], "o": o, "g": g}
        pid = fp.get(f) or qm._field_pid(ix, f)
        if pid in ix["positions"]:
            row["p"] = pid
            side = favours.get(pid)
            if f not in rule and side and {o, g} == {"present", "absent"}:
                gained = "customer" if (g == "present") == (side == "customer") else "vendor"
                # a customer protection missing from a public-buyer file has no quote behind it
                # and usually sits in a schedule or supplier terms not attached: no direction
                if gained == "vendor" and g == "absent":
                    row["thin"] = True
                elif not theirs:
                    row["d"] = "toward-" + gained
        # on a framework's or the buyer's paper a difference is their terms at work: marked, not
        # directed, as the command line does (query_market.public_moves_of)
        if theirs and f not in rule and not row.get("thin"):
            row["bp"] = True
        if f in rule:
            row["rule"] = True
        if isinstance(cell, dict) and cell.get("quote"):
            row["q"] = str(cell["quote"])
        out.append(row)
    return out


def _slug(name, seen):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:56].strip("-")
    while slug in seen:
        slug += "-2"
    seen.add(slug)
    return slug


def award_date(raw, ix):
    """An award date as the notice publishes it. One later than the index was built cannot be
    right (the register's own error): it is kept, marked as published, and gives no year."""
    d = str(raw or "")
    m = re.match(r"(19|20)\d\d", d)
    if m and int(m.group(0)) > int(str(ix.get("built"))[:4]):
        return d + " (as published; cannot be right)", None
    return d, int(m.group(0)) if m else None


UK_KIND = {"framework": "framework-paper", "vendor": "vendor-negotiated", "buyer": "buyer-paper"}


def build_public_agreements(ix, layout, seen):
    """The GSA-approved agreements and the UK contracts as agreement records, for the same
    pages and grid as the cited agreements. They are cases too, and are kept apart by source:
    a GSA agreement is standing terms for every federal buyer, not one buyer's deal."""
    field_pid, out = dict(layout.get("field_positions") or {}), []
    for src in ("gsa", "uk"):
        doc = load_yaml(PUBLIC[src + "-readings"])
        for r in doc.get("readings") or []:
            gsa = src == "gsa"
            buyer = "US federal buyers (GSA Schedule)" if gsa else str(r["buyer"])
            name = f"{r['vendor']} × " + ("GSA Schedule" if gsa else buyer)
            rec = {"id": _slug(("gsa " if gsa else "uk ") + name, seen), "name": name,
                   "kind": "gsa-approved" if gsa else UK_KIND.get(r.get("paper"), "framework-paper"),
                   "buyer": buyer, "vendor": str(r.get("supplier") or r["vendor"]),
                   "vendor_key": party_key(r.get("corpus_record") or r["vendor"]),
                   "date": "" if gsa else award_date(r.get("awarded"), ix)[0], "source": src,
                   "page": r["url"], "form": r.get("form"), "ai": bool(r.get("ai_product")),
                   "title": str(r.get("title") or ""), "caveat": str(doc.get("caution") or ""),
                   "notes": " ".join(str(x) for x in (r.get("note"), r.get("outside_corpus") and
                                     "No opening paper to set it beside: " + str(r["outside_corpus"]) + ".") if x) or None}
            if not gsa and award_date(r.get("awarded"), ix)[1]:
                rec["year"] = award_date(r.get("awarded"), ix)[1]
            if r.get("notice"):
                rec["notice"] = r["notice"]
            if r.get("text") == "ocr":
                rec["ocr"] = True
            against, rule, fields = r.get("against_corpus_record") or {}, set(r.get("federal_rule") or []), {}
            for f, v in (r.get("fields") or {}).items():
                pid = field_pid.get(f, "vendor-" + f.replace("_", "-"))
                cell = ({"s": str(v.get("status", v.get("value", "unclear")))} if isinstance(v, dict)
                        else {"s": str(v)})
                if isinstance(v, dict) and v.get("quote"):
                    cell["q"] = str(v["quote"])
                if pid in ix["positions"]:
                    cell["pid"] = pid
                how = str(against.get(f) or "")
                if how.startswith("moved: "):
                    cell["opening"] = how[7:].partition(" -> ")[0]
                if f in rule:
                    cell["rule"] = True
                fields[f] = cell
            rec["fields"] = fields
            out.append({k: v for k, v in rec.items() if v not in (None, "")})
    return out


def _figs(limb):
    return " / ".join([f"{x}%" for x in limb["pct"]] + [f"£{x:,}" for x in limb["gbp"]]
                      + [f"${x:,}" for x in limb.get("usd", [])])


def build_public(labels, ix, aid, fp):
    """What each vendor signed with public buyers, by corpus vendor name: its GSA-approved
    agreement, one UK contract read in full, and the liability row of its G-Cloud order forms.
    Named cases, shown one by one: the page counts none of them and derives no rate."""
    out, favours = {}, qm.load_favours()
    for r in load_yaml(PUBLIC["gsa-readings"]).get("readings") or []:
        if r.get("corpus_record"):
            out.setdefault(r["corpus_record"], {})["gsa"] = {
                "title": str(r.get("title") or ""), "form": r.get("form"), "url": r.get("url"),
                "ocr": r.get("text") == "ocr", "rule": [labels.get(f, f.replace("_", " ")) for f in r.get("federal_rule") or []],
                "aid": aid.get(("gsa", r["vendor"])), "moved": _moved(r, labels, ix, favours, fp)}
    for r in load_yaml(PUBLIC["uk-readings"]).get("readings") or []:
        if r.get("corpus_record"):
            out.setdefault(r["corpus_record"], {})["uk"] = {
                "buyer": r.get("buyer"), "date": award_date(r.get("awarded"), ix)[0], "paper": r.get("paper"),
                "form": r.get("form"), "url": r.get("url"), "notice": r.get("notice"),
                "note": r.get("note"), "aid": aid.get(("uk", r["vendor"])),
                "moved": _moved(r, labels, ix, favours, fp)}
    of = load_yaml(PUBLIC["uk-orderforms"])
    for e in of.get("entries") or []:
        lb = e["limbs"]
        out.setdefault(e["vendor"], {}).setdefault("of", []).append({k: x for k, x in {
            "buyer": e["buyer"], "date": award_date(e["awarded"], ix)[0], "fw": e["framework"], "url": e["url"],
            "o": _figs(lb["other"]), "d": _figs(lb["buyer_data"]), "p": _figs(lb["property"]),
            "def": e["default_other"], "red": e["redacted"], "row": e["row"]}.items() if x not in ("", False)})
    notes = {"default": of.get("framework_default"), "of": of.get("caution"),
             "gsa": load_yaml(PUBLIC["gsa-readings"]).get("caution"),
             "uk": load_yaml(PUBLIC["uk-readings"]).get("caution")}
    return out, {k: str(v) for k, v in notes.items() if v}


def build_vendors(ix, agreements, public=None):
    """One compact record per vendor in the public-terms corpus, for the vendor pages: the
    engine's counterparty view (qm.build_vendor_payload), so the gate is applied before the
    data reaches the page. Presence rows carry no figure of their own — the page reads it
    from the position's already-gated stratum; quotes are read from the position too."""
    agr_id = {a["name"]: a["id"] for a in agreements}
    out, seen = [], set()
    for name in qm.vendor_names(ix):
        v = qm.build_vendor_payload(ix, name)
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        while slug in seen:
            slug += "-2"
        seen.add(slug)

        def pres(r):
            return {k: x for k, x in (("p", r["position"]), ("t", r["theirs"]), ("s", r.get("stratum")),
                                      ("st", r.get("stance")), ("lev", r.get("leverage"))) if x}
        signed = []
        for g in v["signed"]:
            signed.append({k: x for k, x in {
                "name": g["agreement"], "id": agr_id.get(g["agreement"]), "year": g.get("year"),
                "moved": [{k2: x2 for k2, x2 in (("p", r["position"]), ("o", r["opening"]), ("g", r["signed"]),
                                                  ("d", r.get("direction")), ("q", r.get("signed_quote")),
                                                  ("law", (r.get("state_law") or {}).get("cited"))) if x2}
                          for r in g["moved"]],
                "same": [r["position"] for r in g["same"]]}.items() if x not in (None, [])})
        rec = {"id": slug, "name": name, "strata": v["strata"], "doc": v["document"],
               "push": [pres(r) for r in v["push"]], "holds": [pres(r) for r in v["holds"]],
               "terms": [pres(r) | ({"u": r["unit"]} if r.get("unit") else {})
                         | {"f": qm._vendor_fig(r).replace("market: ", "", 1)} for r in v["terms"]],
               "unread": [{"p": r["position"], "t": r["theirs"]} for r in v["unread"]],
               "signed": signed,
               "buyer": [{"name": g["agreement"], "id": agr_id.get(g["agreement"])} for g in v["as_buyer"]],
               "public": (public or {}).get(name) or {}}
        out.append({k: x for k, x in rec.items() if x not in ([], {})})
    return out


def master_suppliers(ix, a):
    """The suppliers on a buyer-drafted master, as `supplier NAME` reads them: whose copy was
    read, which quoted wording was not found in it, its own wording and its proposal. Named
    cases; the page shows no tally of them."""
    out = []
    for name, basis, contract in qm._roster(a):
        g = qm._supplier_master(ix, a, name, basis, contract)
        s = {"n": name, "b": "copy" if basis == "signed copy read" else "listed"}
        if contract:
            s["c"] = str(contract)
        miss = [r.get("label") or r.get("topic") for r in g["terms"] + (g.get("notable_terms") or [])
                if r.get("wording") == "not found in this copy"]
        if miss:
            s["miss"] = miss
        if g.get("copy_header"):
            s["hdr"] = g["copy_header"]
        reads = [{"l": r["label"], "q": r["this_copy_reads"]} for r in g["terms"] if r.get("this_copy_reads")]
        if reads:
            s["reads"] = reads
        if g.get("variations"):
            s["vars"] = [{k: str(r[k]) for k in ("topic", "what", "quote") if r.get(k)}
                         | ({"sec": ", ".join(map(str, r["sections"]))} if r.get("sections") else {})
                         for r in g["variations"]]
        cov = qm._coverage_lines(g.get("section_coverage"))
        if cov:
            s["cov"] = cov[1:]
        pr = g.get("proposals")
        if pr:
            s["prop"] = {"exceptions": pr.get("requested_exceptions"), "awarded": pr.get("awarded"),
                         "items": [{k: str(r[k]) for k in ("topic", "what", "quote") if r.get(k)}
                                   for r in pr.get("commitments") or []]}
        cv = (a.get("supplier_corpus_vendors") or {}).get(name)
        if cv:
            s["v"] = cv
        out.append(s)
    return out


def build_agreements(ix, layout):
    """One record per executed agreement the index cites, for the agreement pages and the
    comparison grid. These are individual cases: nothing here is counted, and the page shows
    no tally of them. Only agreements the loaded index names are included."""
    cited, opening = set(), {}
    field_pid = dict(layout.get("field_positions") or {})
    for pid, p in ix["positions"].items():
        for r in p.get("signed_agreements") or []:
            cited.add(r["agreement"])
            if r.get("opening"):
                opening[(r["agreement"], pid)] = r["opening"]
    labels = layout.get("field_labels") or {}
    out, seen = [], set()
    for a in load_yaml(SIGNED).get("agreements") or []:
        if a["agreement"] not in cited:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", a["agreement"].lower()).strip("-")[:56].strip("-")
        while slug in seen:
            slug += "-2"
        seen.add(slug)
        filing = a.get("filing") or {}
        rec = {"id": slug, "name": a["agreement"], "kind": a["kind"],
               "buyer": a.get("buyer"), "vendor": a.get("vendor"),
               "vendor_key": party_key(a.get("corpus_vendor") or a.get("vendor")),
               "date": str(a.get("document_date") or ""), "law": a.get("governing_law"),
               "source": "sec" if filing else "procurement", "notes": a.get("notes"),
               "ai": bool(a.get("ai_product"))}
        m = re.search(r"(19|20)\d\d", str(filing.get("filed") or a.get("document_date") or ""))
        if m:
            rec["year"] = int(m.group(0))
        if filing:
            rec["filing"] = {k: str(filing[k]) for k in ("filer", "form", "filed", "exhibit", "url")
                             if filing.get(k)}
        else:
            rec["page"] = a.get("contract_page") or a.get("portfolio_page")
        if a.get("redaction"):
            rec["marks"] = a["redaction"].get("marks")
        fields = {}
        for f, v in (a.get("fields") or {}).items():
            pid = field_pid.get(f, "vendor-" + f.replace("_", "-"))
            cell = ({"s": str(v.get("status", v.get("value", "unclear")))} if isinstance(v, dict)
                    else {"s": str(v)})
            if isinstance(v, dict) and v.get("quote"):
                cell["q"] = v["quote"]
            if pid in ix["positions"]:
                cell["pid"] = pid
                if (a["agreement"], pid) in opening:
                    cell["opening"] = opening[(a["agreement"], pid)]
            fields[f] = cell
        rec["fields"] = fields
        for src, dst in (("notable_terms", "terms"), ("departures", "departures"),
                         ("exceptions_in_vendor_favour", "exceptions")):
            rows = [{k: str(r[k]) for k in ("topic", "appendix_section", "what", "quote") if r.get(k)}
                    for r in a.get(src) or []]
            if rows:
                rec[dst] = rows
        if a["kind"] == "buyer-master":
            rec["suppliers"] = master_suppliers(ix, a) or None
        out.append({k: v for k, v in rec.items() if v is not None})
    out += build_public_agreements(ix, layout, seen)
    groups = [{"title": g["title"], "fields": [f for f in g["fields"]
                                                if any(f in a["fields"] for a in out)]}
              for g in layout.get("field_groups") or []]
    return out, [g for g in groups if g["fields"]], {f: labels.get(f, f.replace("_", " "))
                                                      for a in out for f in a["fields"]}


def shared_texts():
    """Every sentence of negotiation guidance the page can show, taken from the engine's own
    functions and tables so the two surfaces cannot drift apart."""
    probe = {"standard-ask": 0.9, "common-not-universal": 0.4, "genuine-ask": 0.1}
    reads = {"ask": {b: qm.negotiation_read(v) for b, v in probe.items()},
             "resist": {b: qm.resist_read(v) for b, v in probe.items()}}
    for (posture, band), text in qm.FLOOR_READS.items():   # declared (floor) corpora
        reads[posture][band] = text
    for posture, text in qm.DEFERRED_READS.items():        # a broad label that defers to a closer lens
        reads[posture][qm.DEFERRED_BAND] = text
    contra = {"ask": qm.negotiation_read(0.9, 0.5)[len(reads["ask"]["standard-ask"]):].strip(),
              "resist": qm.resist_read(0.9, 0.5)[len(reads["resist"]["standard-ask"]):].strip()}
    cond = qm.posture_block(0.9, [0.8, 0.95], 0, "ask", True)["framing"]["say"][
        len(qm.FRAMING[("ask", "standard-ask")]["say"]):].strip()
    return {
        "formulation_aliases": qm.FORMULATION_ALIASES, "business_note": qm.BUSINESS_NOTE,
        "disclaimer": qm.DISCLAIMER,
        "vendor_call_order": list(qm.VENDOR_CALL_ORDER),
        "vendor_no_quote": list(qm.VENDOR_NO_QUOTE),
        "reads": reads, "contra": contra,
        "edge_reads": {posture: {band: text for (po, band), text in qm.EDGE_READS.items() if po == posture}
                       for posture in ("ask", "resist")},
        "screen_reads": {posture: {band: text for (po, band), text in qm.SCREEN_FLOOR_READS.items() if po == posture}
                         for posture in ("ask", "resist")}, "conditional_say": cond,
        "framing": {f"{po}|{band}": v for (po, band), v in qm.FRAMING.items()},
        "band_labels": qm.BAND_LABELS, "place_reads": qm.PLACE_READS,
        "gap_reads": qm.PRESENCE_GAP_READS,
        "distribution_read": ("Anchor asks near the median; treat p25 to p75 as the ordinary "
                              "bargaining range. A number outside it is off-market and needs a "
                              "deal-specific justification; concessions inside it are cheap to "
                              "justify and cheap to grant."),
        "categorical_read": ("Use the modal formulation as the default drafting anchor; "
                             "minority formulations need a deal-specific reason."),
    }


def _plain(key):
    """A reader's field key as words: 'change_of_control' -> 'Change of control'."""
    t = re.sub(r"[_-]+", " ", str(key)).strip()
    return t[:1].upper() + t[1:]


def tried_and_withheld(ix, c):
    """What a source tried to measure and does not publish, in words: a field whose reader
    failed its check against expert labels or a second reader. A reader of the page should be
    able to see that a missing figure was looked for and withheld, not overlooked."""
    out = []
    for k in ("fields_failed", "reader_questions_failed", "values_withheld"):
        out += [_plain(x) for x in c.get(k) or []]
    for hyp in c.get("hypotheses_failed") or []:
        named = ix["positions"].get(hyp) or {}
        out.append(named.get("short_description") or _plain(hyp))
    for pid, why in (c.get("positions_withheld") or {}).items():
        if pid not in ix["positions"]:
            out.append(_plain(re.sub(r"^edgar-(ex10|tech|rega|ld|ma|pd|nda)-", "", pid))
                       + (" (" + ", ".join(_plain(w).lower() for w in why) + ")" if why else ""))
    return sorted(dict.fromkeys(out), key=str.lower)


def source_facts(c):
    """How many documents a source listed and read, and the filing window, where it records them."""
    out = {}
    for short, keys in (("listed", ("exhibits_listed", "population_listed", "n_documents_raw")),
                        ("read", ("exhibits_read",)), ("from", ("filed_from",)), ("to", ("filed_to",)),
                        ("passed", ("fields_passed", "hypotheses_passed", "reader_questions_passed"))):
        v = next((c[k] for k in keys if c.get(k) not in (None, "")), None)
        if v is not None:
            out[short] = v if isinstance(v, int) else str(v)
    return out


CHECK_KEYS = ("kind", "agreement", "compared", "false_yes", "false_no", "sensitivity", "specificity",
              "positive_agreement", "held_out_agreement", "second_reader_agreement", "leans", "status")


def reader_check(p):
    """How the reader behind a position was checked, as numbers: what its caveat says in prose."""
    rc = p.get("reader_check")
    if not isinstance(rc, dict) or rc.get("agreement") is None or not rc.get("compared"):
        return None
    out = {k: rc[k] for k in CHECK_KEYS if rc.get(k) is not None}
    adj = rc.get("adjudicated")
    if isinstance(adj, dict):
        out["adjudicated"] = {k: adj[k] for k in ("for_reader", "for_expert", "unclear") if adj.get(k) is not None}
    two = p.get("second_reader") or rc.get("second_reader")
    if isinstance(two, dict):
        agree = two.get("agreement", two.get("pair_agreement"))
        n = two.get("compared", two.get("exhibits"))
        if agree is not None and n:
            out["second"] = {"agreement": agree, "compared": n}
    return out


def attach_documents(data, docs):
    """Counts the page shows without opening the documents block: per position how many
    documents its list holds each way, per source how many of its documents can be opened."""
    held = collections.Counter(d["c"] for d in docs["docs"])
    for cid, c in data["corpora"].items():
        if held.get(cid):
            c["docs"] = held[cid]
    for p in data["positions"]:
        lst = docs["lists"].get(p["id"])
        if lst:
            p["docs"] = {k: len(v) for k, v in lst.items()}
    data["docs_n"] = len(docs["docs"])
    return data


def build_data(ix, index_bytes):
    aliases = qm.load_aliases()
    favours, higher = qm.load_party_direction()
    layout = load_yaml(LAYOUT)
    corpora = {}
    for cid, c in ix["corpora"].items():
        corpora[cid] = {
            "name": c.get("name", cid), "n": c.get("n_documents"),
            "type": c.get("contract_type", ""), "measurement": c.get("measurement") or "unstated",
            "citation": c.get("citation", ""), "license": c.get("license", ""),
            "census": bool(c.get("census")), "lens": lens_of(c),
            "strata": c.get("strata_definitions", {}),
            "notes": c.get("calibration_notes", []),
        }
        for k in ("oldest_record", "newest_record"):
            if c.get(k):
                corpora[cid][k] = str(c[k])
        if not c.get("census"):
            withheld, facts = tried_and_withheld(ix, c), source_facts(c)
            if withheld:
                corpora[cid]["withheld"] = withheld
            if facts:
                corpora[cid]["facts"] = facts
        short = (layout.get("corpus_short") or {}).get(cid)
        if short:
            corpora[cid]["short"] = str(short)
        vintage = vintage_of(cid, c, layout)
        if vintage and not c.get("census"):
            corpora[cid]["vintage"] = vintage
    positions = []
    for pid, p in ix["positions"].items():
        strata = {name: stratum_record(ix, pid, p, name) for name in p["strata"]}
        rec = {"id": pid, "corpus": p["corpus"], "kind": p["kind"],
               "desc": p.get("short_description", pid), "hyp": p.get("hypothesis", ""),
               "strata": strata}
        prec = qm.drafting_precedents(pid)
        if prec and not qm.is_census(ix, p):
            rec["drafting_precedents"] = prec
        for k in ("caveat", "see_also", "market_twin", "source_presence_position",
                  "reference_forms", "signed_agreements"):
            if p.get(k):
                rec[k] = p[k]
        check = reader_check(p)
        if check:
            rec["check"] = check
        for k in ("ceiling_protects", "supercap_covers"):   # how a counted provision breaks down
            if isinstance(p.get(k), dict) and p[k]:
                rec.setdefault("breakdown", {})[k] = p[k]
        al = aliases.get(pid)
        if isinstance(al, list):
            rec["aliases"] = [str(a) for a in al]
        # whose side the term is on in a supplier-to-customer deal (curated, never a figure):
        # the intake's "Your seat" starts a row as proposing or resisting from it
        if pid in favours:
            rec["side"] = favours[pid]
        if pid in higher and p["kind"] == "distribution":
            rec["higher"] = higher[pid]
        related = [o for o, op in ix["positions"].items()
                   if op["kind"] == "distribution" and op.get("source_presence_position") == pid]
        related += [o for o, par in (layout.get("magnitude_parents") or {}).items()
                    if par == pid and o in ix["positions"] and o not in related
                    and ix["positions"][o]["kind"] == "distribution"]
        if related:
            rec["related"] = related
        own_m = qm.measurement_of(ix, p)
        sibs = [qm.sibling_summary(ix, o)
                | {"same_measurement": qm.measurement_of(ix, ix["positions"][o]) == own_m}
                for o in qm.concept_siblings(ix, pid)]
        if sibs:
            rec["cross"] = [{k: s[k] for k in ("position", "corpus", "measurement", "summary",
                                               "gate", "same_measurement")} for s in sibs]
        # exemplars are quotable language, shown only where the position has a citable stratum
        if p.get("exemplars") and any(s["gate"] == "OK" for s in strata.values()):
            rec["exemplars"] = [{k: e[k] for k in ("text", "doc_id", "stratum", "document_type",
                                                   "source_url", "filer") if e.get(k) is not None}
                                | edgar_source(e) for e in p["exemplars"]]
        # vendor quotes are shown beside a reporting stratum's named vendors only
        if p.get("vendor_quotes") and any(s["gate"] == "OK" for s in strata.values()):
            ok_names = {n for name, s in strata.items() if s["gate"] == "OK"
                        for q in qm.vendor_quotes_of(p, p["strata"][name]) for n in [q["vendor"]]}
            rec["vendor_quotes"] = {n: q for n, q in p["vendor_quotes"].items() if n in ok_names}
        if qm.is_census(ix, p) and p.get("market_twin") in ix["positions"]:
            cmp_payload, _ = qm.build_compare_payload(ix, pid, "all", "all")
            rec["compare"] = {k: v for k, v in cmp_payload.items()
                              if k not in ("command", "term", "calibration_note")}
        positions.append(rec)
    gaps = [{"title": g.get("title") or "", "why": g.get("why") or "",
             "phrases": sorted({qm._norm(x) for x in (g.get("phrases") or []) if qm._norm(x)}),
             "related": [r for r in (g.get("related") or []) if r in ix["positions"]],
             "note": g.get("related_note") or ""}
            for g in qm.load_gaps() if isinstance(g, dict)]
    agreements, field_groups, field_labels = build_agreements(ix, layout)
    aid = {(a["source"], a["name"].split(" × ")[0]): a["id"] for a in agreements if a["source"] in ("gsa", "uk")}
    public, public_notes = build_public(layout.get("field_labels") or {}, ix, aid,
                                         dict(layout.get("field_positions") or {}))
    return {
        "vendors": build_vendors(ix, agreements, public), "public_notes": public_notes,
        "vendor_note": qm.OPENING_CAVEAT,
        "gaps": gaps,
        "topics": build_topics(ix, layout), "agreements": agreements,
        "field_groups": field_groups, "field_labels": field_labels,
        "built": str(ix.get("built")), "schema": str(ix.get("schema_version")),
        "index_sha256": hashlib.sha256(index_bytes).hexdigest()[:16],
        "thresholds": {"min_n": qm.MIN_N, "min_dist_n": qm.MIN_DIST_N,
                       "low_coverage": qm.LOW_COVERAGE, "stale_days": qm.STALE_DAYS,
                       "band_lines": list(qm.BAND_LINES)},
        "texts": shared_texts(), "corpora": corpora, "positions": positions,
        "lens_order": lens_order(corpora),
    }


# Direction marks and zero-width characters that web pages carry into quoted wording. They show
# nothing, and they break a search for the words or a paste of them. Where a page separates words
# with a pair of marks and no space, the pair becomes the space it stood for.
_JOINED = re.compile("\u202c[\u202a-\u202e]")
_UNSEEN = re.compile("[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")


def _blob(data):
    return (_UNSEEN.sub("", _JOINED.sub(" ", json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def render(data, fragment=False, docs=None):
    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    for slot in (DATA_SLOT, DOCS_SLOT):
        if tpl.count(slot) != 1:
            sys.exit(f"FATAL: template must contain exactly one {slot} slot")
    # Index content is untrusted text (a user may supply their own index, and an estate join
    # carries free-text contract labels). It is embedded as JSON inside a non-executing
    # <script type="application/json"> block with every '<', '>' and '&' escaped, and the page
    # only ever inserts it with textContent — it cannot close the block or become markup.
    # one pass over the template: a string in the data that spells a slot's name is not a slot
    blobs = {DATA_SLOT: _blob(data), DOCS_SLOT: _blob(docs or {"docs": [], "lists": {}})}
    page = re.sub("|".join(map(re.escape, blobs)), lambda m: blobs[m.group(0)], tpl)
    if fragment:
        return page
    csp = policy(tpl)          # the script is the template's: the data sits in blocks of its own
    return ('<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
            '<meta http-equiv="Content-Security-Policy" content="' + csp + '">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, '
            'viewport-fit=cover">\n' + page + "</html>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--index", default=qm.DEFAULT_INDEX)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--fragment", action="store_true",
                    help="emit page content without the doctype/html wrapper")
    ap.add_argument("--check", action="store_true",
                    help="do not write; exit 1 if --out differs from a fresh build")
    args = ap.parse_args()
    ix = qm.load_index(args.index)
    # An index may be a user's own file. One that does not validate is refused here, with the
    # validator's reasons, before the page is built from it.
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        invalid = qm.cmd_validate(ix)
    if invalid:
        sys.exit("FATAL: the index does not validate; no page built.\n" + said.getvalue().rstrip())
    with open(args.index, "rb") as f:
        raw = f.read()
    data = build_data(ix, raw)
    # the documents behind the figures: only for positions whose 'all' figure the page shows
    shown = {p["id"] for p in data["positions"] if p["strata"].get("all", {}).get("gate") == "OK"}
    docs = workbench_documents.build(ix, shown)
    attach_documents(data, docs)
    page = render(data, args.fragment, docs)
    out = os.path.normpath(args.out)
    if args.check:
        try:
            with open(out, encoding="utf-8") as f:
                current = f.read()
        except OSError:
            current = None
        if current != page:
            print(f"STALE: {out} does not match a fresh build — run build_workbench.py")
            return 1
        if not args.fragment:
            try:
                with open(checksum_path(out), encoding="utf-8") as f:
                    said = f.read()
            except OSError:
                said = None
            if said != checksum_line(page, out):
                print(f"STALE: {checksum_path(out)} is not the SHA-256 of {out} — run build_workbench.py")
                return 1
        print(f"UP TO DATE: {out}")
        return 0
    has_estate = any(c["census"] for c in data["corpora"].values())
    shipped = os.path.normpath(DEFAULT_OUT)
    repo = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if has_estate and (os.path.realpath(out) + os.sep).startswith(repo + os.sep):
        sys.exit("FATAL: this index carries an estate (census) corpus — the user's private "
                 "book. Refusing to write it anywhere inside this repository, where it could be "
                 "committed; pass --out to a session-scoped path outside the repo.")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    # The published checksum: a copy of the shipped page that reached someone by another road
    # is checked against it. A page built from a user's own index has no published checksum.
    if not args.fragment and os.path.abspath(out) == os.path.abspath(shipped):
        with open(checksum_path(out), "w", encoding="utf-8", newline="\n") as f:
            f.write(checksum_line(page, out))
    gated = sum(1 for p in data["positions"] for s in p["strata"].values() if s["gate"] != "OK")
    total = sum(len(p["strata"]) for p in data["positions"])
    print(f"Wrote {out}: {len(data['positions'])} positions, {total} position-strata "
          f"({gated} gated, shipped without figures), {len(docs['lists'])} with the documents behind "
          f"them ({len(docs['docs'])} documents), {len(page) // 1024} KB"
          + (" — includes YOUR BOOK (private; do not commit or share)" if has_estate else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
