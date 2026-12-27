#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The documents behind a figure, for the workbench.

    python3 scripts/workbench_documents.py            # which positions get a list, and which do not

The index holds counts. The readings files under data/ hold what a reader found in each
document: the call, and for a 'present' the wording it rests on. This module joins the two so
the workbench can show, under a figure, the agreements counted as having the provision (each
with its wording and its address) and the agreements counted as lacking it.

It is a VIEW of the readings, never a second count. A position gets a list only where the
list, built here from the readings by one plain rule, comes to exactly the published 'all'
figure: the same number present, the same number absent (for an NLI position the same number
entailed, contradicted and silent). Where a builder counts by a rule this module does not
reproduce, the numbers differ and the position ships without a list; nothing is approximated.

The plain rule: the unit is the one the corpus counts (a commercial relationship, whose
exhibits count once, or a single document). A unit has the provision when any of its exhibits
was read as having it; it is not counted when any call could not be kept; otherwise it lacks
it. A sub-question (which party an exclusivity binds) is asked only of units that have the
parent provision.

Wording that names an individual is not shipped (personal_data.names_a_person), and neither is
a party's name that is not also the filer's: a counterparty may be a private person. The filer
is a registrant named on EDGAR.
"""
import collections
import functools
import hashlib
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from personal_data import names_a_person  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
QUOTE_MAX = 420          # a quote is a brief excerpt for audit: longer wording is cut at a word
ABSENT = "a"
PRESENT = "p"
OPPOSITE = "c"           # NLI: the document takes the opposite position
UNCLEAR = "u"

# corpus -> (the readings files its positions are counted from, how its units are formed).
# Every pairing here is checked by the reconciliation, not trusted.
#   ex10 / licdist   the relationships the first builder forms from that readings file: exhibits
#                    between the same two parties count once
#   own              the same grouping, over the corpus's own readings
#   rega-licence     the Regulation A licence set: its commercial types, grouped the same way
#   doc              one document, one unit; a (key, values) pair keeps only readings so typed
#   gsa              the agreements as the GSA builder counts them: fragments out, linked pages in
_EX10 = "edgar-ex10-readings"
SOURCES = {
    "edgar-ex10-2022": ([_EX10], "ex10"),
    "edgar-ex10-tech-terms-2022": (["edgar-ex10-terms-readings", "edgar-ex10-data-terms-readings"], "ex10"),
    "edgar-ex10-clauses-2022": (["edgar-ex10-clauses-readings"], "ex10"),
    "edgar-ex10-payment-2022": (["edgar-ex10-payment-readings"], "ex10"),
    "edgar-ex10-indemnity-acceptance-2022": (["edgar-ex10-indemnity-readings"], "ex10"),
    "edgar-ex10-nondisparagement-2022": (["edgar-ex10-nondisparagement-readings"], "ex10"),
    "edgar-ex10-coc-tfc-mfn-2022": (["edgar-ex10-coc-tfc-mfn-readings"], "ex10"),
    "edgar-ex10-excl-uncap-transition-2022": (["edgar-ex10-excl-uncap-transition-readings"], "ex10"),
    "edgar-ex10-rare-clauses-2022": (["edgar-ex10-rare-clauses-readings"], "ex10"),
    "edgar-ex10-licences-2022": (["edgar-ex10-licences-readings"], "ex10"),
    "edgar-ex10-renewal-notice-2022": (["edgar-ex10-renewal-notice-readings"], "ex10"),
    "edgar-ex10-tech-gaps-2022": (["edgar-ex10-tech-gaps-readings"], "ex10"),
    "edgar-ex10-tech-gaps-2-2022": (["edgar-ex10-tech-gaps-2-readings"], "ex10"),
    "edgar-ex10-whole-read-2022": (["edgar-ex10-whole-readings"], "ex10"),
    "edgar-licdist-2022": (["edgar-licdist-readings"], "licdist"),
    "edgar-rega-2022": (["edgar-rega-readings"], "own"),
    "edgar-rega-licence-2022": (["edgar-rega-licence-readings"], "rega-licence"),
    "edgar-mergers-2022": (["edgar-merger-readings"], "doc"),
    "edgar-nda-tender-2022": (["edgar-nda-readings", "edgar-nda-residuals-readings"],
                              ("document_type", ("deal-nda",))),
    "edgar-private-deals-2022": (["edgar-private-readings"],
                                 ("document_type", ("equity-purchase", "asset-purchase"))),
    "gsa-csa-2026": (["gsa-csa-readings"], "gsa"),
    "gcloud15-saas-2026": (["gcloud15-readings"], "doc"),
}
META = ("filer", "filed", "url", "title", "exhibit", "governing_law", "agreement_year", "manufacturer", "supplier")
_NLI = {"Entailment": PRESENT, "Contradiction": OPPOSITE, "NotMentioned": ABSENT}
_STATUS = {"present": PRESENT, "absent": ABSENT, "unclear": UNCLEAR}


@functools.lru_cache(maxsize=None)
def _load(name):
    with open(os.path.join(DATA, name + ".yaml"), encoding="utf-8") as f:
        return yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}


def _call(v):
    """True, False, or anything else a reader could leave (no quote found, 'elsewhere'): not counted."""
    return PRESENT if v is True else ABSENT if v is False else UNCLEAR


def _cell(d, into, key):
    """One {present|status|label, quote, sub-answers} cell of a reading."""
    if "status" in d:
        call = _STATUS.get(d["status"])
    elif "label" in d:
        call = {"silent": ABSENT}.get(d["label"], PRESENT if d.get("label") else None)
    elif "present" in d:
        call = _call(d["present"])
    else:
        return False
    into[key] = (call, d.get("quote"))
    if call == PRESENT:          # sub-questions, asked only where the provision is there
        for k, v in d.items():
            if isinstance(v, bool) and k != "present":
                into[key + "." + k] = (PRESENT if v else ABSENT, d.get(k + "_quote") or d.get("quote"))
    return True


def fields_of(r):
    """Every call one reading makes: field -> (call, quote or None)."""
    out = {}
    quotes = r.get("quotes") or r.get("evidence") or {}
    for k, v in (r.get("answers") or {}).items():
        if not isinstance(v, str):                    # a string is a form, not a call
            out[k] = (_call(v), quotes.get(k))
    for k, v in (r.get("labels") or {}).items():
        out[k] = (_NLI.get(v, UNCLEAR), quotes.get(k))
    for group in ("fields", "terms"):
        for k, v in (r.get(group) or {}).items():
            if isinstance(v, dict):
                _cell(v, out, k)
    for k, v in r.items():
        if not isinstance(v, dict) or k in ("answers", "quotes", "evidence", "labels", "fields", "terms"):
            continue
        if not _cell(v, out, k):                      # a group of cells (the whole-agreement reading)
            for k2, v2 in v.items():
                if isinstance(v2, dict):
                    _cell(v2, out, k2)
    return out


def doc_key(r):
    return str(r.get("id") or r.get("sha256") or "")


def _records(name):
    if name == "gsa-csa-readings":
        import build_index_gsa
        return build_index_gsa.counted()["readings"]
    d = _load(name)
    rows = d.get("readings") if isinstance(d, dict) else None
    return [r for r in rows or [] if isinstance(r, dict) and doc_key(r)]


@functools.lru_cache(maxsize=None)
def _relationships(kind, name):
    """The relationships a corpus counts, each a list of exhibit ids with the unit's own answers,
    from the builder that forms them."""
    import build_index_ex10_edgar as ex10
    import build_index_licdist_edgar as licdist
    rows = _load(name)["readings"]
    if kind == "licdist":
        units = licdist.relationships(rows)
    elif kind == "rega-licence":
        units = ex10.relationships([dict(r, agreement_type="other-services") for r in rows
                                    if r["agreement_type"] in licdist.COMMERCIAL])
    else:
        units = ex10.relationships(rows)
    return [(u["exhibits"], u["answers"]) for u in units]


def _combine(cells):
    """One unit's call from its exhibits' calls: there if any exhibit has it."""
    hit = next((c for c in cells if c[1][0] == PRESENT), None)
    if hit:
        return hit[0], PRESENT, hit[1][1]
    for want in (UNCLEAR, OPPOSITE):
        hit = next((c for c in cells if c[1][0] == want), None)
        if hit:
            return hit[0], want, hit[1][1]
    return cells[0][0], ABSENT, None


@functools.lru_cache(maxsize=None)
def evidence(corpus_id):
    """(field -> [(document id, call, quote)], one row per counted unit; unit -> what it has).

    The second value lets a conditional position be asked only of the units that have its parent
    provision: for each row's document, the set of provisions its unit was read as having."""
    files, kind = SOURCES[corpus_id]
    out, has = collections.defaultdict(list), collections.defaultdict(set)
    typed = set()
    for name in files:
        rows = _records(name)
        per = {doc_key(r): fields_of(r) for r in rows}
        screen = _load(name).get("edgar_screen") if name != "gsa-csa-readings" else None
        if isinstance(kind, tuple):
            typed |= {doc_key(r) for r in rows if r.get(kind[0]) in kind[1]}
            groups = [([k], {}) for k in per if k in typed]
        elif kind in ("doc", "gsa"):
            groups = [([k], {}) for k in per]
        else:
            groups = _relationships(kind, _EX10 if kind == "ex10" else files[0])
        every = sorted({f for d in per.values() for f in d if "." not in f})
        for exhibits, answers in groups:
            if screen is not None:
                # a keyword screen ran first: an exhibit it passed over was not read and is
                # counted as lacking the provision; a unit with an unscreened exhibit is left out
                if not all(e in screen for e in exhibits):
                    continue
                read = [e for e in exhibits if e in per]
                gap = [e for e in exhibits if e not in per]
            else:
                read, gap = [e for e in exhibits if e in per], []
            if not read and not gap:
                continue
            lead = (read or gap)[0]
            mine = {k for k, v in answers.items() if v is True}
            names = sorted({f for e in read for f in per[e]} | (set(every) if gap else set()),
                           key=lambda f: ("." in f, f))
            rows_here = []
            for f in names:
                cells = [(e, per[e][f]) for e in read if f in per[e]] + [(e, (ABSENT, None)) for e in gap]
                if "." in f and f.rpartition(".")[0] not in mine:
                    continue
                doc, call, quote = _combine(cells)
                if call == PRESENT:
                    mine.add(f)
                rows_here.append((f, doc, call, quote))
            for f, doc, call, quote in rows_here:
                out[f].append((doc, call, quote, lead))
            has[lead] |= mine
    return dict(out), dict(has)


def _tally(rows):
    n = collections.Counter(r[1] for r in rows)
    return n[PRESENT], n[ABSENT], n[OPPOSITE]


def _published(p):
    s = (p.get("strata") or {}).get("all") or {}
    if p.get("kind") == "presence-nli":
        return s.get("entailed"), s.get("silent"), s.get("contradicted")
    if p.get("kind") == "presence":
        return s.get("present"), s.get("absent"), 0
    return None


def _tokens(s):
    return set(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


def _named(field, pid):
    """How much of a field's name the position's id carries: 1 when all of it."""
    f = _tokens(field)
    if f <= {"nda"} | {t for t in f if t.isdigit()}:       # ContractNLI hypothesis numbers
        return 1.0 if pid.endswith("-" + field.rpartition("-")[2]) and field.startswith("nda-") else 0.0
    return len(f & _tokens(pid)) / len(f)


def match(ix):
    """position id -> (field, parent or None, rows) for every presence position whose list
    reconciles with its published 'all' figure."""
    out, by_corpus = {}, collections.defaultdict(list)
    for pid, p in ix["positions"].items():
        if p["corpus"] in SOURCES and _published(p) and None not in _published(p):
            by_corpus[p["corpus"]].append(pid)
    for cid, pids in by_corpus.items():
        ev, has = evidence(cid)
        parents = sorted({f for fs in has.values() for f in fs})
        taken = set()
        for pid in pids:
            p = ix["positions"][pid]
            want = tuple(_published(p))
            conditional = bool(p["strata"]["all"].get("not_applicable"))
            found = []
            for f, rows in ev.items():
                score = _named(f, pid)
                if not score or (f, None) in taken:
                    continue
                if not conditional:
                    if _tally(rows) == want:
                        found.append((score, f, None, rows))
                    continue
                # asked only of units that have a parent provision: the parent is the one
                # provision whose units make the published count
                for g in parents:
                    if g == f:
                        continue
                    kept = [r for r in rows if g in has.get(r[3], ())]
                    if _tally(kept) == want:
                        found.append((score, f, g, kept))
            if not found:
                continue
            best = max(sc for sc, _f, _g, _r in found)
            top = [x for x in found if x[0] == best]
            # equal counts alone can be a coincidence between two rare provisions: the field must
            # be the one the position is named for, and the only one
            if len({(f, g) for _sc, f, g, _r in top}) > 1:
                continue
            _sc, f, g, rows = top[0]
            out[pid] = (f, g, rows)
            if g is None:
                taken.add((f, None))
    return out


def _clip(q):
    q = " ".join(str(q or "").split())
    if len(q) <= QUOTE_MAX:
        return q
    return q[:QUOTE_MAX].rsplit(" ", 1)[0].rstrip(" ,;:(") + " …"


def _meta(r):
    filer = re.sub(r"\s+", " ", str(r.get("filer") or r.get("manufacturer") or r.get("supplier") or "")).strip()
    m = {"f": filer}
    for short, key in (("d", "filed"), ("u", "url"), ("t", "title"), ("x", "exhibit"),
                       ("g", "governing_law"), ("y", "agreement_year")):
        v = r.get(key)
        if v not in (None, ""):
            m[short] = v if isinstance(v, int) else " ".join(str(v).split())
    if m.get("t") and names_a_person(m["t"]):
        del m["t"]
    return m


def build(ix, shown=None):
    """The page's documents block: every document that stands behind a shipped list, once, and
    per position the documents counted each way. `shown` is the set of positions whose 'all'
    figure the page may show: a gated position ships no list, as it ships no figure."""
    matched = {pid: m for pid, m in match(ix).items() if shown is None or pid in shown}
    meta = {}
    for cid, (files, _g) in SOURCES.items():
        for name in files:
            for r in _records(name):
                m = meta.setdefault(doc_key(r), {"c": cid, "k": hashlib.sha1(doc_key(r).encode()).hexdigest()[:10]})
                for k, v in _meta(r).items():
                    m.setdefault(k, v)
    order, docs, lists = {}, [], {}

    def ref(doc):
        if doc not in order:
            order[doc] = len(docs)
            docs.append(meta[doc])
        return order[doc]

    for pid in ix["positions"]:
        if pid not in matched:
            continue
        _field, _parent, rows = matched[pid]
        rows = sorted(rows, key=lambda r: (meta[r[0]].get("d") or "", r[0]), reverse=True)
        entry = {"p": [], "a": [], "c": [], "u": []}
        for doc, call, quote, _lead in rows:
            i = ref(doc)
            if call in (PRESENT, OPPOSITE):
                q = _clip(quote)
                entry[call].append([i, "" if names_a_person(q) else q])
            else:
                entry[call].append(i)
        lists[pid] = {k: v for k, v in entry.items() if v}
    return {"docs": docs, "lists": lists}


def main():
    ix = yaml.load(open(os.path.join(DATA, "market-index.yaml"), encoding="utf-8"),
                   Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    matched = match(ix)
    per = collections.Counter()
    for pid, p in ix["positions"].items():
        if p["corpus"] in SOURCES and _published(p):
            per[(p["corpus"], pid in matched)] += 1
            if pid not in matched:
                print(f"  no list: {pid}  published {_published(p)}")
    for cid in SOURCES:
        print(f"{cid}: {per[(cid, True)]} with a list, {per[(cid, False)]} without")
    print(f"{len(matched)} positions carry the documents behind their figure")
    return 0


if __name__ == "__main__":
    sys.exit(main())
