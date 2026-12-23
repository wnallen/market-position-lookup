#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Two covariates of a filed exhibit that no rubric reads: whose filing it is, and whether the
filer withheld terms from it.

FILER SIDE. An exhibit is on EDGAR because one party filed it. Which party says from which seat
the sample was drawn: a contract is filed by the company for which it is material, and that is
the customer for some agreements and the supplier for others. The side is worked out at build
time from names the readings already hold (`filer`, `supplier`, `customer`): the filer is the
supplier or the customer when its name matches one party and not the other, by three fixed
rules tried in order (SIDE_BASES). A filer that is a parent or an affiliate of a party under an
unrelated name does not match and is left unplaced: nothing is placed from recall of who owns
whom. A relationship whose exhibits disagree, or that sits inside one group, is in neither
stratum.

REDACTION. A filer may omit terms under Regulation S-K Item 601(b)(10)(iv) (or, in older
filings, under a confidential treatment request) and marks the places, usually `[***]`. The
readings keep only quotes, so the marks are counted in the filed text itself: `collect` fetches
each exhibit of the two lenses once (cached, under the SEC's rules: see edgar_client.py) and
records the count of omission marks and whether the exhibit carries an omission legend, in
`data/edgar-exhibit-redaction.yaml`. Builds read that file and never the network.

    EDGAR_USER_AGENT="<name> <contact email>" python3 scripts/edgar_covariates.py collect
    python3 scripts/edgar_covariates.py show          # the counts behind the strata

FILER PROFILE. `collect-filers` fetches one filing header per filer (the most recent filing an
exhibit of the two lenses came from) and records what EDGAR holds about the registrant: its
industry code (SIC), its former names, and any co-registrant of the filing, in
`data/edgar-filer-profile.yaml`. The industry splits every figure three ways (INDUSTRY_STRATA);
a former name or a co-registrant places a filer that its current name could not (the fourth
rule of SIDE_BASES).

    EDGAR_USER_AGENT="<name> <contact email>" python3 scripts/edgar_covariates.py collect-filers

A covariate is not a reading: nothing here says what a term is, only where the sample came from.
"""
import argparse
import collections
import functools
import os
import re
import sys
import urllib.error

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
REDACTION = "edgar-exhibit-redaction.yaml"
PROFILE = "edgar-filer-profile.yaml"
LENSES = {"ex10": "edgar-ex10-readings.yaml", "licdist": "edgar-licdist-readings.yaml"}
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

SIDE_STRATA = ("filer-is-customer", "filer-is-supplier")
REDACTION_STRATA = ("terms-omitted", "filed-in-full")
SIZE_STRATA = ("filer-size-large", "filer-size-smaller")
INDUSTRY_STRATA = ("filer-industry-technology", "filer-industry-life-sciences", "filer-industry-other")


def _load(name):
    with open(os.path.join(DATA, name)) as fh:
        return yaml.load(fh, Loader=_LOADER)


# ------------------------------------------------------------------------------ filer side

# words that say what kind of company it is, not which one
_GENERIC = frozenset("""
inc incorporated llc ltd limited corp corporation co company plc lp llp gmbh sa ab ag nv bv sas srl
pte pty the and of holdings holding group international global technologies technology systems
solutions services enterprises partners trust fund new
""".split())
# a first word too common to tie a filer to a party by itself
_COMMON_FIRST = frozenset("""
american national first united general digital advanced applied pacific atlantic china bitcoin
health medical capital energy north south east west western eastern northern southern royal
universal premier strategic integrated innovative smart green blue alpha omega prime
""".split())
# a body that licenses or supplies but does not file commercial contracts with the SEC: where
# it is one party and the filer is not it, the filer stands on the other side
_INSTITUTION = re.compile(
    r"\b(university|universit[aä]t|regents|board of trustees|college|institutes? of health|"
    r"department of|research foundation|cancer center|mayo foundation|school of medicine)\b", re.I)
SIDE_BASES = {
    "name": "the filer's name, reduced to its distinctive words, opens one party's name (or the reverse)",
    "first-word": "the filer's first distinctive word (five letters or more, not a common one) is the "
                  "first distinctive word of one party and not of the other: a parent, holding company or "
                  "renamed company of that party. Not applied to an acquisition company, which "
                  "files its target's contracts under an unrelated name",
    "former-name": "no rule above matches either party, and a former name of the filer, or a "
                   "co-registrant of the filing or its former name (EDGAR's own record: "
                   "data/edgar-filer-profile.yaml), matches one party by the first rule: a company "
                   "renamed since it signed, or an acquisition company filing with its target",
    "institution": "one party is a university, a research foundation or a government body, which does not "
                   "file such contracts, and the filer's name matches neither: the filer stands with the "
                   "other party",
}


def name_words(name):
    """The distinctive words of a company name, in order. EDGAR prints a filer's tickers in
    brackets after its name and its state after a slash; neither is part of the name."""
    s = re.sub(r"\([^)]*\)", " ", name or "")
    s = re.sub(r"\s?/[A-Za-z]{2,6}/?\s*$", " ", s)            # "/DE/", "/Cayman"
    s = s.lower().replace("&", " and ").replace(".", "").replace("'", "").replace("\u2019", "")
    return [w for w in re.sub(r"[^a-z0-9 ]", " ", s).split() if w not in _GENERIC]


def _same(a, b):
    """Two names are the same company's when one's distinctive words open the other's, spaces
    aside ("Syra Health" and "SyraHealth")."""
    a, b = "".join(a), "".join(b)
    if min(len(a), len(b)) < 4:
        return False
    return a.startswith(b) or b.startswith(a)


def _first(a, b):
    return bool(a and b and a[0] == b[0] and len(a[0]) >= 5 and a[0] not in _COMMON_FIRST)


def _blank_cheque(filer):
    """An acquisition company files its target's contracts under its own, unrelated name; a
    word it shares with a party (its sponsor's, say) places nothing."""
    return bool(re.search(r"\bacquisition\b", filer or "", re.I))


def side_of(filer, supplier, customer, other_names=()):
    """(side, basis): 'supplier' or 'customer' and the rule that placed it, or (None, None)
    when no party is named, nothing matches, or the filer matches both parties (an agreement
    inside one group). `other_names` are the filer's former names and co-registrants."""
    f, s, c = name_words(filer), name_words(supplier), name_words(customer)
    for basis, rule in (("name", _same), ("first-word", _first)):
        if basis == "first-word" and _blank_cheque(filer):
            break
        is_s, is_c = rule(f, s), rule(f, c)
        if is_s and is_c:
            return None, None
        if is_s or is_c:
            return ("supplier" if is_s else "customer"), basis
    sides = set()
    for name in other_names:
        o = name_words(name)
        is_s, is_c = _same(o, s), _same(o, c)
        if is_s and is_c:
            return None, None
        if is_s or is_c:
            sides.add("supplier" if is_s else "customer")
    if len(sides) == 2:
        return None, None
    if sides:
        return sides.pop(), "former-name"
    inst_s, inst_c = (bool(_INSTITUTION.search(x or "")) for x in (supplier, customer))
    if inst_s != inst_c and supplier and customer:
        return ("customer" if inst_s else "supplier"), "institution"
    return None, None


@functools.lru_cache(maxsize=None)
def _profiles():
    """cik -> the filer's record in data/edgar-filer-profile.yaml."""
    return {f["cik"]: f for f in _load(PROFILE)["filers"]}


def other_names(cik):
    f = _profiles().get(cik) or {}
    out = list(f.get("former_names") or [])
    for co in f.get("co_registrants") or []:
        out += [co["name"], *(co.get("former_names") or [])]
    return tuple(out)


@functools.lru_cache(maxsize=None)
def _side_table():
    """exhibit id -> (side, basis), for every exhibit of the two lenses."""
    return {r["id"]: side_of(r["filer"], r["supplier"], r["customer"], other_names(r["cik"]))
            for name in LENSES.values() for r in _load(name)["readings"]}


def side(rec):
    """The side that filed a relationship: one side, on every exhibit that could be placed."""
    table = _side_table()
    sides = {table.get(e, (None, None))[0] for e in rec["exhibits"]} - {None}
    return sides.pop() if len(sides) == 1 else None


def side_strata(recs):
    return {f"filer-is-{s}": [r for r in recs if side(r) == s] for s in ("customer", "supplier")}


def side_definitions(recs, roles=("customer", "supplier")):
    st = side_strata(recs)
    rest = len(recs) - sum(len(v) for v in st.values())
    tail = f"; {rest} not placed (in neither stratum)"
    return {"filer-is-customer": f"Filed by the {roles[0]} (its name matches that party's), "
                                 f"n={len(st['filer-is-customer'])}{tail}",
            "filer-is-supplier": f"Filed by the {roles[1]} (its name matches that party's), "
                                 f"n={len(st['filer-is-supplier'])}{tail}"}


def side_note(recs, unit="relationships", roles=("customer", "supplier")):
    st = side_strata(recs)
    c, s = len(st["filer-is-customer"]), len(st["filer-is-supplier"])
    return (f"WHOSE FILING: a contract is on EDGAR because one party found it material enough to file. Of "
            f"{len(recs)} {unit}, {c} were filed by the {roles[0]} and {s} by the {roles[1]}; "
            f"{len(recs) - c - s} could not be placed (the filer is a parent or affiliate under another "
            "name, a party is not named, or the agreement is inside one group). The strata filer-is-customer and "
            "filer-is-supplier split every figure by that. It is the seat the sample was drawn from, worked "
            "out from names, not a reading of whose paper it is or whom a term favours: a difference between "
            "the two says the lens mixes two populations, and which one fits the deal is for the user.")


# -------------------------------------------------------------------------------- industry

# The filer's industry, from the SIC code EDGAR holds for the registrant. Three groups, fixed
# before any figure was split by them: the two industries that file most of these agreements,
# and the rest. A code is the registrant's own, assigned when it first registered: a company
# that has changed its business may still carry the old one.
def industry_of(sic):
    """'technology', 'life-sciences' or 'other' for a four-digit SIC code; None without one."""
    if not sic:
        return None
    n = int(sic)
    if 3570 <= n <= 3579 or 3660 <= n <= 3679 or 7370 <= n <= 7379 or 4800 <= n <= 4899:
        return "technology"           # computers, communications equipment, semiconductors, software and data services, telecoms
    if 2830 <= n <= 2836 or n == 3826 or 3840 <= n <= 3851 or n in (8071, 8731, 8734):
        return "life-sciences"        # drugs and biologics, laboratory and medical instruments, labs, research
    return "other"


INDUSTRY_WORDS = {
    "technology": "a technology company (SIC 357x computers, 366x-367x communications equipment and "
                  "semiconductors, 737x software and data services, 48xx communications)",
    "life-sciences": "a life sciences company (SIC 283x drugs and biologics, 3826 and 384x-385x laboratory "
                     "and medical instruments, 8071 laboratories, 8731 and 8734 research and testing)",
    "other": "a company in any other industry (the largest groups: finance, health services, vehicles, "
             "machinery)",
}


@functools.lru_cache(maxsize=None)
def _industry_table():
    """exhibit id -> the industry group of its filer, None where EDGAR holds no code."""
    prof = _profiles()
    return {r["id"]: industry_of((prof.get(r["cik"]) or {}).get("sic"))
            for name in LENSES.values() for r in _load(name)["readings"]}


def industry(rec):
    """The industry of a relationship's filer: one group on every exhibit, or None (no code, or
    two parties in different industries each filed a copy)."""
    table = _industry_table()
    groups = {table.get(e) for e in rec["exhibits"]}
    return groups.pop() if len(groups) == 1 else None


def industry_strata(recs):
    return {f"filer-industry-{g}": [r for r in recs if industry(r) == g] for g in INDUSTRY_WORDS}


def industry_definitions(recs):
    st = industry_strata(recs)
    rest = len(recs) - sum(len(v) for v in st.values())
    tail = f"; {rest} in no group (no industry code on EDGAR, or filed from two industries)" if rest else ""
    return {k: f"Filed by {INDUSTRY_WORDS[k.removeprefix('filer-industry-')]}, n={len(v)}{tail}"
            for k, v in st.items()}


def industry_note(recs, unit="relationships"):
    st = {k.removeprefix("filer-industry-"): len(v) for k, v in industry_strata(recs).items()}
    return (f"WHOSE INDUSTRY: the sample is the companies that file, not the companies that contract. Of "
            f"{len(recs)} {unit}, {st['technology']} were filed by a technology company, "
            f"{st['life-sciences']} by a life sciences company and {st['other']} by a company in another "
            f"industry ({len(recs) - sum(st.values())} in no group), by the industry code EDGAR holds for the "
            f"filer (data/{PROFILE}). The strata filer-industry-technology, filer-industry-life-sciences and "
            "filer-industry-other split every figure by that. It is the FILER's industry, not the "
            "agreement's subject and not the other party's: a drug company's cloud contract is in "
            "life sciences.")


# ------------------------------------------------------------------------------- filer size

def size_of(category):
    """'large', 'smaller' or None for the filer categories EDGAR lists. 'large' is a large
    accelerated filer (public float of $700 million or more). 'smaller' is a smaller reporting
    company, a non-accelerated filer or an emerging growth company. An accelerated filer with
    none of those labels (float between the two), and a filer with no category, is in neither."""
    cats = {c.lower() for c in category or ()}
    if "large accelerated filer" in cats:
        return "large"
    if cats & {"smaller reporting company", "non-accelerated filer", "emerging growth company"}:
        return "smaller"
    return None


SIZE_WORDS = {
    "large": "a large accelerated filer (public float of $700 million or more)",
    "smaller": "a smaller reporting company, a non-accelerated filer or an emerging growth company",
}


@functools.lru_cache(maxsize=None)
def _size_table():
    prof = _profiles()
    return {r["id"]: size_of((prof.get(r["cik"]) or {}).get("category"))
            for name in LENSES.values() for r in _load(name)["readings"]}


def size(rec):
    """The size group of a relationship's filer: one group on every exhibit, else None."""
    table = _size_table()
    groups = {table.get(e) for e in rec["exhibits"]}
    return groups.pop() if len(groups) == 1 else None


def size_strata(recs):
    return {f"filer-size-{g}": [r for r in recs if size(r) == g] for g in SIZE_WORDS}


def size_definitions(recs):
    st = size_strata(recs)
    rest = len(recs) - sum(len(v) for v in st.values())
    return {k: f"Filed by a company EDGAR now lists as {SIZE_WORDS[k.removeprefix('filer-size-')]}, "
               f"n={len(v)}; {rest} in neither group" for k, v in st.items()}


def size_note(recs, unit="relationships"):
    st = {k.removeprefix("filer-size-"): len(v) for k, v in size_strata(recs).items()}
    return (f"HOW LARGE A FILER: a contract is material more easily to a small company, so small filers "
            f"are over-represented. Of {len(recs)} {unit}, {st['large']} were filed by a company EDGAR now "
            f"lists as a large accelerated filer (public float of $700 million or more) and {st['smaller']} "
            f"by a smaller reporting company, a non-accelerated filer or an emerging growth company "
            f"({len(recs) - sum(st.values())} in neither: an accelerated filer between the two, or no "
            f"category on record, as for a company that has stopped reporting). The strata "
            "filer-size-large and filer-size-smaller split every figure by that. It is the category EDGAR "
            "holds TODAY, not the filer's size when the agreement was signed or filed, and it is the "
            "filer's size only: the other party may be far larger or smaller.")


# ------------------------------------------------------------------------------- redaction

# Three ways filers mark an omission, counted apart because they are not equally sure:
#   marks  asterisks (two or more) or an ellipsis character in square brackets, with or without
#          a word beside them ([***], [* * *], [**Redacted**]), or the bare word in brackets
#   lone   a single bracketed asterisk, [*]: some filers' omission mark, others' footnote mark
#   bare   a run of three or more asterisks outside brackets: an omission, or a divider
MARK = re.compile(r"\[[^\]\n]{0,15}(?:\*{2,}|\*(?:\s+\*)+|…)[^\]\n]{0,15}\]"
                  r"|\[\s*(?:redacted|omitted|confidential)\s*\]", re.I)
LONE = re.compile(r"\[\s*\*\s*\]")
BARE = re.compile(r"(?<![\[*])\*{3,}(?![\]*])")
# the notice a filer puts on an exhibit it has omitted terms from. The rule's number and a
# sentence that information was omitted are looked for anywhere; a request for confidential
# treatment only at the head of the exhibit, because agreements use those words in their clauses.
LEGEND = re.compile(
    r"601\s*\(b\)\s*\(10\)\s*\(iv\)"
    r"|(?:certain|specific)\s+(?:identified\s+|confidential\s+)?(?:information|terms|portions)[^.\n]{0,160}?"
    r"(?:been\s+|were\s+|are\s+)?(?:excluded|omitted|redacted)"
    r"|\b(?:information|material|text)\b[^.\n]{0,120}?\b(?:has|have) been (?:omitted|excluded|redacted)"
    r"|portions? of this (?:exhibit|agreement|document)[^.\n]{0,120}?(?:omitted|redacted|excluded)", re.I)
HEAD_LEGEND = re.compile(r"confidential treatment (?:has been |was |is being |is )?requested"
                         r"|request(?:ed)? (?:for )?confidential treatment|confidential treatment request", re.I)
HEAD_WORDS = 300
# a mark that hides a contact detail or an account number (Item 601(a)(6): personal information)
# withholds no term of the agreement, and is not counted
CONTACT = re.compile(r"(?:e-?mail|telephone|phone|tel|fax|facsimile|attention|attn|account|aba|routing|swift|iban|"
                     r"number|name|address)\b[^\n]{0,24}$", re.I)
THRESHOLDS = {"marks": 2, "lone": 3, "bare": 5}    # without a legend, the fewest that count


def _count(pattern, text):
    return sum(1 for m in pattern.finditer(text) if not CONTACT.search(text[max(0, m.start() - 40):m.start()]))


def scan(text):
    head = " ".join(text.split()[:HEAD_WORDS])
    return {"marks": _count(MARK, text), "lone": _count(LONE, text), "bare": _count(BARE, text),
            "legend": bool(LEGEND.search(text) or HEAD_LEGEND.search(head))}


def is_redacted(row):
    """None when the filed text could not be read (a PDF or an image)."""
    if row.get("unreadable"):
        return None
    return bool(row["legend"] or any(row[k] >= n for k, n in THRESHOLDS.items()))


@functools.lru_cache(maxsize=None)
def _redaction_table():
    return {r["id"]: is_redacted(r) for r in _load(REDACTION)["exhibits"]}


@functools.lru_cache(maxsize=None)
def _words():
    return {r["id"]: r["words"] for r in _load(REDACTION)["exhibits"] if "words" in r}


def _median_words(recs):
    """Median length of a relationship's longest scanned exhibit, to the nearest hundred words."""
    w = sorted(max(_words().get(e, 0) for e in r["exhibits"]) for r in recs)
    return round(w[len(w) // 2], -2) if w else 0


def redacted(rec):
    """True when any exhibit of the relationship has terms omitted, False when every one was
    scanned and none has, None when an exhibit was not scanned and none scanned has."""
    table = _redaction_table()
    vals = [table.get(e) for e in rec["exhibits"]]
    return True if True in vals else (None if None in vals else False)


def redaction_strata(recs):
    return {"terms-omitted": [r for r in recs if redacted(r) is True],
            "filed-in-full": [r for r in recs if redacted(r) is False]}


def redaction_definitions(recs):
    st = redaction_strata(recs)
    rest = len(recs) - sum(len(v) for v in st.values())
    tail = f"; {rest} with no scannable text (in neither stratum)" if rest else ""
    return {"terms-omitted": "The filer omitted terms from an exhibit of the relationship (an omission legend, "
                             f"or repeated marks such as [***], in the filed text), n={len(st['terms-omitted'])}{tail}",
            "filed-in-full": "No omission legend and no repeated omission marks in any exhibit, "
                             f"n={len(st['filed-in-full'])}{tail}"}


def redaction_note(recs, unit="relationships"):
    st = redaction_strata(recs)
    om, full = len(st["terms-omitted"]), len(st["filed-in-full"])
    return (f"OMITTED TERMS: a filer may leave out terms it treats as confidential (Item 601(b)(10)(iv)) and "
            f"marks the places. Of {len(recs)} {unit}, {om} have an exhibit with terms omitted "
            f"({om / max(1, om + full):.0%}) and {full} were filed in full, counted in the filed text "
            f"(data/{REDACTION}). The strata terms-omitted and filed-in-full split every figure by that. A "
            "clause with an omitted figure still counts as present, so an omission hides no clause from the "
            "count. The two groups are still different agreements: those with omissions are longer (median "
            f"{_median_words(st['terms-omitted']):,} words against {_median_words(st['filed-in-full']):,}), and "
            "several clauses are 15 points or more commoner in them (DIVERGENCE names them). Read that as two "
            "populations, not as an effect of omission. A NUMBER is another matter: an "
            "omitted amount, rate or period cannot be read, so every magnitude describes the terms filers were "
            "willing to show, and the missing values are not missing at random.")


# ---------------------------------------------------------------- what the builders call

def strata(recs):
    return {**side_strata(recs), **redaction_strata(recs), **industry_strata(recs),
            **size_strata(recs)}


def definitions(recs, roles=("customer", "supplier")):
    return {**side_definitions(recs, roles), **redaction_definitions(recs), **industry_definitions(recs),
            **size_definitions(recs)}


def notes(recs, unit="relationships", roles=("customer", "supplier")):
    return [side_note(recs, unit, roles), redaction_note(recs, unit), industry_note(recs, unit),
            size_note(recs, unit)]


# ----------------------------------------------------------------------------- the commands

def collect(cache):
    sys.path.insert(0, HERE)
    import edgar_client
    import harvest_edgar
    rows, seen = [], set()
    for lens, name in LENSES.items():
        for r in _load(name)["readings"]:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            text = harvest_edgar.to_text(edgar_client.get(r["url"], cache))
            row = {"id": r["id"], "lens": lens}
            if len(text.split()) < 50:
                row["unreadable"] = True
            else:
                row.update(scan(text), words=len(text.split()))
            rows.append(row)
            if len(rows) % 50 == 0:
                print(f"{len(rows)} exhibits scanned", flush=True)
    head = {
        "what": "omission marks and omission legends counted in the filed text of every exhibit read for the "
                "2022-onward services and technology lens (ex10) and the licence and distribution lens "
                "(licdist); see scripts/edgar_covariates.py",
        "scanned": str(__import__("datetime").date.today()),
        "marks": "square brackets holding two or more asterisks or an ellipsis character, or the bare word "
                 "redacted, omitted or confidential",
        "lone": "a single asterisk in square brackets",
        "bare": "three or more asterisks in a row outside brackets",
        "legend": "Item 601(b)(10)(iv) or a sentence saying that certain information or portions of the exhibit "
                  f"were omitted, excluded or redacted, anywhere; a request for confidential treatment in the first {HEAD_WORDS} words",
        "not_counted": "a mark that follows a contact or account word (email, telephone, attention, account, number, "
                       "name, address) within 40 characters: a personal detail withheld, not a term",
        "redacted_rule": "a legend, or at least " + ", ".join(f"{n} {k}" for k, n in THRESHOLDS.items()),
        "limits": ["A filer that blanks a term without a mark or a legend, or marks it another way, is not caught.",
                   "A blank in an unsigned form ([•], [ ], [DATE]) is not an omission and is not counted.",
                   "A legend about omitted schedules (Item 601(a)(5)) worded as omitted 'information' is counted.",
                   "The count says that terms were omitted, not which."],
        "exhibits": rows}
    with open(os.path.join(DATA, REDACTION), "w") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(rows)} exhibits written to data/{REDACTION}")


_BLOCK = re.compile(r"\n(?=(?:FILER|SUBJECT COMPANY|FILED BY|ISSUER|REPORTING-OWNER):)")


def parse_header(raw):
    """The registrants named in a filing's header: [{cik, name, sic, sic_name, former_names}]."""
    out = []
    for block in _BLOCK.split(raw)[1:]:
        cik = re.search(r"CENTRAL INDEX KEY:\s*(\d+)", block)
        name = re.search(r"COMPANY CONFORMED NAME:\s*([^\n]+)", block)
        if not (cik and name):
            continue
        sic = re.search(r"STANDARD INDUSTRIAL CLASSIFICATION:\s*([^\n\[]*)\[(\d{4})\]", block)
        former = []
        for f in re.findall(r"FORMER CONFORMED NAME:\s*([^\n]+)", block):
            if f.strip() not in former:
                former.append(f.strip())
        row = {"cik": int(cik.group(1)), "name": name.group(1).strip()}
        if sic:
            row.update(sic=sic.group(2), sic_name=sic.group(1).strip())
        if former:
            row["former_names"] = former
        out.append(row)
    return out


def collect_filers(cache):
    sys.path.insert(0, HERE)
    import html

    import edgar_client
    latest = {}
    for name in LENSES.values():
        for r in _load(name)["readings"]:
            acc = r["id"].split(":")[0]
            if r["cik"] not in latest or (r["filed"], acc) > latest[r["cik"]]:
                latest[r["cik"]] = (r["filed"], acc)
    rows = []
    for cik, (_filed, acc) in sorted(latest.items()):
        url = (f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
               f"{acc}-index-headers.html")
        regs = parse_header(html.unescape(edgar_client.get(url, cache).decode("utf-8", "replace")))
        own = next((r for r in regs if r["cik"] == cik), None)
        row = {"cik": cik, "filing": acc}
        if own:
            row.update({k: v for k, v in own.items() if k != "cik"})
        co = [{k: v for k, v in r.items() if k in ("name", "former_names")} for r in regs if r["cik"] != cik]
        if co:
            row["co_registrants"] = co
        rows.append(row)
        if len(rows) % 50 == 0:
            print(f"{len(rows)} filers read", flush=True)
    head = {
        "what": "what EDGAR's filing header holds about each filer of an exhibit read for the 2022-onward "
                "services and technology lens and the licence and distribution lens: industry code, former "
                "names and co-registrants; see scripts/edgar_covariates.py",
        "collected": str(__import__("datetime").date.today()),
        "source": "the header of the most recent filing an exhibit of the two lenses came from "
                  "(<accession>-index-headers.html under /Archives/edgar/data), one request a filer",
        "limits": ["The industry code is the registrant's own and is not revised when its business changes.",
                   "A filer with no code (a new shell, a trust) is in no industry stratum.",
                   "Former names are those EDGAR records for the registrant; a subsidiary that signed under "
                   "its own, unrelated name is not among them.",
                   "Nothing here is the filer's size."],
        "filers": rows}
    with open(os.path.join(DATA, PROFILE), "w") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(rows)} filers written to data/{PROFILE}")


def collect_size(cache):
    """Add each filer's CURRENT filer category, from EDGAR's submissions record, to the profile."""
    sys.path.insert(0, HERE)
    import json

    import edgar_client
    with open(os.path.join(DATA, PROFILE)) as fh:
        head = yaml.load(fh, Loader=_LOADER)
    for n, row in enumerate(head["filers"], 1):
        try:
            rec = json.loads(edgar_client.get(edgar_client.SUBMISSIONS.format(row["cik"]), cache))
        except urllib.error.HTTPError:          # a 404: EDGAR holds no record under that number
            row.pop("category", None)
            continue
        cat = [c.strip() for c in re.split(r"<br\s*/?>", rec.get("category") or "") if c.strip()]
        row.pop("category", None)
        if cat:
            row["category"] = cat
        if n % 50 == 0:
            print(f"{n} filers read", flush=True)
    head["size_collected"] = str(__import__("datetime").date.today())
    head["size_source"] = ("the `category` field of the filer's record at data.sec.gov/submissions, one "
                           "request a filer; nothing else of that record is kept")
    head["limits"] = [x for x in head["limits"] if x != "Nothing here is the filer's size."]
    with open(os.path.join(DATA, PROFILE), "w") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(collections.Counter("; ".join(r.get("category", ["(none)"])) for r in head["filers"]))


def show():
    red = _load(REDACTION)["exhibits"]
    print("REDACTION, per exhibit:", dict(collections.Counter(
        (r["lens"], {True: "terms-omitted", False: "filed-in-full", None: "unreadable"}[is_redacted(r)])
        for r in red)))
    for lens, name in LENSES.items():
        rs = _load(name)["readings"]
        print(f"FILER SIDE, per exhibit ({lens}):",
              dict(collections.Counter(f"{a} by {b}" if a else "unplaced"
                                       for a, b in (_side_table()[r["id"]] for r in rs))))
        print(f"SIZE, per exhibit ({lens}):",
              dict(collections.Counter(str(_size_table()[r["id"]]) for r in rs)))
        print(f"INDUSTRY, per exhibit ({lens}):",
              dict(collections.Counter(str(_industry_table()[r["id"]]) for r in rs)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="fetch each exhibit once and count its omission marks")
    c.add_argument("--cache", default=".edgar-cache")
    z = sub.add_parser("collect-size", help="fetch each filer's record once: its current filer category")
    z.add_argument("--cache", default=".edgar-cache")
    f = sub.add_parser("collect-filers", help="fetch one filing header a filer: industry code and former names")
    f.add_argument("--cache", default=".edgar-cache")
    sub.add_parser("show", help="the counts behind the strata")
    args = ap.parse_args()
    if args.cmd == "collect":
        collect(args.cache)
    elif args.cmd == "collect-filers":
        collect_filers(args.cache)
    elif args.cmd == "collect-size":
        collect_size(args.cache)
    else:
        show()


if __name__ == "__main__":
    main()
