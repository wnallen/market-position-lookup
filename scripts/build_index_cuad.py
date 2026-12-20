#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build a schema-1.2 market-index fragment from CUAD v1 (Hendrycks et al., NeurIPS 2021).

510 commercial contracts from EDGAR, 41 expert-labeled categories. Presence prevalence is taken
directly from gold labels; numeric magnitudes are parsed from the gold answer spans, with parse
coverage reported per stratum (coverage = parsed / present; missingness is non-random — spans
expressing dates rather than durations, or bespoke formulations, do not parse).

Usage:
    python3 build_index_cuad.py --cuad-json CUADv1.json --out cuad-index.yaml [--audit-sample 25]
"""
import argparse
import datetime
import json
import random
import re
import sys

import yaml

from personal_data import names_a_person  # noqa: E402

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "cuad-v1"

# Presence-tracked CUAD categories (redlining-relevant subset of the 41)
PRESENCE_CATEGORIES = [
    "Cap On Liability", "Uncapped Liability", "Audit Rights", "Anti-Assignment",
    "Change Of Control", "Termination For Convenience", "Non-Compete", "Exclusivity",
    "No-Solicit Of Employees", "No-Solicit Of Customers", "Post-Termination Services",
    "Ip Ownership Assignment", "Liquidated Damages", "Insurance", "Most Favored Nation",
    "Source Code Escrow", "Renewal Term", "Notice Period To Terminate Renewal",
    "Warranty Duration", "Minimum Commitment",
    # P5a additions — the remaining negotiation-relevant categories of the 41
    # (Document Name / Parties / dates stay out as metadata; Agreement Date drives the
    # vintage strata and Expiration Date the initial-term distribution)
    "Competitive Restriction Exception", "Non-Disparagement", "Rofr/Rofo/Rofn",
    "Revenue/Profit Sharing", "Price Restrictions", "Volume Restriction",
    "Joint Ip Ownership", "License Grant", "Non-Transferable License",
    "Affiliate License-Licensor", "Affiliate License-Licensee",
    "Unlimited/All-You-Can-Eat-License", "Irrevocable Or Perpetual License",
    "Covenant Not To Sue", "Third Party Beneficiary",
]

# Numeric distributions parsed from gold spans of these categories
# category -> (slug stem, unit, context keyword regex or None, plausible (lo, hi) in unit,
#              day->month conversion keyword regex or None)
RE_NOTICE_KW = re.compile(r"notice|notif|prior to|before the end|advance", re.I)
RE_RENEW_KW = re.compile(r"renew|extend|extension|additional|successive|thereafter|continue on", re.I)
# Warranty durations are routinely stated in days ("ninety (90) days from delivery"); refusing to
# convert them to months silently drops SHORT warranties from the distribution — non-random
# missingness. Conversion is gated on a warranty keyword near the candidate so acceptance-window
# and objection-period day counts in CUAD's noisy gold spans are not swept in.
RE_WARRANT_KW = re.compile(r"warrant", re.I)
DISTRIBUTIONS = {
    "Renewal Term": ("renewal-term-magnitude", "months", RE_RENEW_KW, (1, 240), None),
    "Notice Period To Terminate Renewal": ("renewal-notice-magnitude", "days", RE_NOTICE_KW, (1, 730), None),
    "Expiration Date": ("initial-term-magnitude", "months", None, (1, 600), None),
    "Warranty Duration": ("warranty-duration-magnitude", "months", None, (1, 120), RE_WARRANT_KW),
}

# Vintage strata from the Agreement Date gold category: earliest year found in the date
# span (an amendment span naming both dates classifies by the ORIGINAL agreement, whose
# drafting the text largely reflects). Docs with no parseable year appear only in 'all'
# and the contract-type strata — that missingness is non-random (undated or redacted
# cover pages) and is recorded in the strata definitions.
RE_YEAR = re.compile(r"\b(19[89]\d|20[0-2]\d)\b")
VINTAGES = {
    "vintage-pre-2010": lambda y: y is not None and y < 2010,
    "vintage-2010-2015": lambda y: y is not None and 2010 <= y <= 2015,
    "vintage-2016-plus": lambda y: y is not None and y >= 2016,
}


def doc_vintage_year(answers):
    years = [int(m) for sp in (answers.get("Agreement Date") or []) for m in RE_YEAR.findall(sp)]
    return min(years) if years else None


TYPE_FAMILIES = {
    "licensing": ["LICENSE", "LICENCE"],
    "services-outsourcing": ["SERVICE", "OUTSOURCING", "CONSULTING", "MAINTENANCE", "SUPPORT", "HOSTING"],
    "distribution-reseller": ["DISTRIBUT", "RESELLER", "FRANCHISE"],
    "marketing-alliance": ["ALLIANCE", "COOPERATION", "COLLABORATION", "SPONSOR", "ENDORSEMENT",
                            "MARKETING", "PROMOTION", "AGENCY", "BRANDING", "ADVERTIS"],
    "supply-manufacturing": ["SUPPLY", "MANUFACTUR"],
}

# Governing Law categorical (P5a): dictionary classification of gold spans. Longest
# variant matched first with consumption (matched text blanked), so 'West Virginia' never
# yields 'Virginia', 'Washington, D.C.' never 'Washington', "People's Republic of China"
# never 'Republic of China' (Taiwan). A generic parent (United States, United Kingdom,
# Canada, Australia) is dropped when one of its children matched — 'TEXAS, U.S.A.' is
# Texas. Exactly one distinct jurisdiction classifies the document; several distinct ones
# (genuine split/dual governing law, or an over-broad span) exclude it as 'multiple';
# no dictionary hit excludes it as unparsed. Both exclusions are counted per stratum.
US_STATES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa",
    "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
    "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina",
    "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia",
    "Washington", "West Virginia", "Wisconsin", "Wyoming",
]
JURISDICTIONS = {s: [s] for s in US_STATES} | {
    "District of Columbia": ["District of Columbia", "Washington, D.C.", "Washington D.C.",
                             "Washington, DC"],
    "Puerto Rico": ["Puerto Rico"],
    "United States (unspecified)": ["United States of America", "United States"],
    "England & Wales": ["England and Wales", "English law", "England"],
    "Scotland": ["Scotland", "Scots law"],
    "Northern Ireland": ["Northern Ireland"],
    "United Kingdom (unspecified)": ["United Kingdom", "Great Britain"],
    "Ireland": ["Ireland", "Irish law"],
    "Hong Kong": ["Hong Kong"],
    "China (PRC)": ["People's Republic of China", "PRC", "China"],
    "Taiwan": ["Republic of China", "Taiwan"],
    "Singapore": ["Singapore"],
    "Japan": ["Japan"],
    "South Korea": ["Republic of Korea", "South Korea", "Korea"],
    "India": ["India"],
    "Israel": ["Israel"],
    "United Arab Emirates": ["United Arab Emirates", "Dubai"],
    "Germany": ["Federal Republic of Germany", "Germany", "German law"],
    "France": ["France", "French law"],
    "Netherlands": ["Netherlands"],
    "Belgium": ["Belgium"],
    "Luxembourg": ["Luxembourg"],
    "Switzerland": ["Switzerland", "Swiss law"],
    "Austria": ["Austria"],
    "Italy": ["Italy"],
    "Spain": ["Spain"],
    "Portugal": ["Portugal"],
    "Sweden": ["Sweden"],
    "Norway": ["Norway"],
    "Denmark": ["Denmark"],
    "Finland": ["Finland"],
    "Poland": ["Poland"],
    "Russia": ["Russian Federation", "Russia"],
    "Turkey": ["Turkey"],
    "South Africa": ["South Africa"],
    "Ontario": ["Ontario"],
    "British Columbia": ["British Columbia"],
    "Alberta": ["Alberta"],
    "Quebec": ["Quebec", "Qu\u00e9bec"],
    "Canada (unspecified)": ["Canada"],
    "New South Wales": ["New South Wales"],
    "Australia (unspecified)": ["Australia"],
    "Brazil": ["Brazil"],
    "Mexico": ["Mexico"],
    "Colombia": ["Republic of Colombia", "Colombia"],
    "Kazakhstan": ["Republic of Kazakhstan", "Kazakhstan"],
    "Papua New Guinea": ["Papua New Guinea"],
    "Bermuda": ["Bermuda"],
    "Cayman Islands": ["Cayman Islands"],
    "British Virgin Islands": ["British Virgin Islands"],
}
GENERIC_PARENTS = {
    "United States (unspecified)": set(US_STATES) | {"District of Columbia", "Puerto Rico"},
    "United Kingdom (unspecified)": {"England & Wales", "Scotland", "Northern Ireland"},
    "Canada (unspecified)": {"Ontario", "British Columbia", "Alberta", "Quebec"},
    "Australia (unspecified)": {"New South Wales"},
}
JURIS_MATCHERS = sorted(
    ((canon, re.compile(rf"\b{re.escape(v)}\b", re.I))
     for canon, variants in JURISDICTIONS.items() for v in variants),
    key=lambda cv: -len(cv[1].pattern))


def classify_governing_law(spans):
    """One canonical jurisdiction, 'MULTI', or None (unparseable) for a doc's gold spans."""
    t = " ".join(" ".join(sp.split()) for sp in spans)
    found = []

    def _consume(m, canon=None):
        found.append(canon)
        return " " * len(m.group(0))

    for canon, rx in JURIS_MATCHERS:
        t = rx.sub(lambda m, c=canon: _consume(m, c), t)
    distinct = set(found)
    for parent, children in GENERIC_PARENTS.items():
        if parent in distinct and distinct & children:
            distinct.discard(parent)
    if not distinct:
        return None
    if len(distinct) > 1:
        return "MULTI"
    return distinct.pop()


WORD_NUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "eighteen": 18,
    "twenty": 20, "thirty": 30, "forty": 40, "forty-five": 45, "sixty": 60, "ninety": 90,
    "one hundred eighty": 180, "one hundred twenty": 120,
}
UNIT_TO_MONTHS = {"year": 12, "month": 1}
UNIT_TO_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}

# "two (2) years", "thirty (30) days"
RE_PAREN = re.compile(r"\b[a-z\-]+(?:\s+[a-z\-]+)?\s*\(\s*(\d+)\s*\)[\s-]*(?:calendar\s+|business\s+)?"
                      r"(year|month|day|week)s?\b", re.I)
# bare "5 years", "30 days", "90-day"
RE_BARE = re.compile(r"\b(\d{1,3})\s*[- ]\s*(?:calendar\s+|business\s+)?(year|month|day|week)s?\b"
                     r"|\b(\d{1,3})\s+(?:calendar\s+|business\s+)?(year|month|day|week)s?\b", re.I)
# word numbers: "thirty days", including hyphenated forms ("one-year term", "three-year term")
RE_WORD = re.compile(r"\b(" + "|".join(sorted(WORD_NUM, key=len, reverse=True)) +
                     r")[\s-]+(?:\(\d+\)\s*)?(?:calendar\s+|business\s+)?(year|month|day|week)s?\b", re.I)
RE_NOTICE_SHAPE_AFTER = re.compile(
    r"['’]?\s*(?:(?:prior|advance|previous)\b|before\b|(?:prior\s+)?written\s+notice|notice\b|"
    r"following\s+the\s+renewal\s+notice|in\s+advance)", re.I)
RE_NOTICE_SHAPE_BEFORE = re.compile(
    r"\b(?:at\s+least|not\s+less\s+than|no\s+(?:less|later)\s+than|not\s+later\s+than|"
    r"within(?:\s+a\s+period\s+of)?)\s+(?:\w+\s+)?$", re.I)
RE_TERM_SHAPE_AFTER = re.compile(r"[\s-]*(?:renewal\s+)?(?:periods?|terms?|extensions?|renewals?|basis)\b", re.I)
RE_NOT_WARRANTY_BEFORE = re.compile(
    r"shelf\s+life|(?:notif|report|reject|inspect|return)\w*\b[^.;]{0,60}\bwithin\s+(?:\w+\s+){0,3}$|"
    r"\b(?:within|after)\s+(?:this|such|said|that)\s+(?:\w+\s+)?$|\(within\s+$", re.I)
RE_NOT_WARRANTY_AFTER = re.compile(
    r"['’]?\s*(?:prior\s+or|past\s+expiration|(?:following|after|of)\s+(?:the\s+)?(?:date\s+of\s+)?"
    r"(?:receipt|discovery|performance\s+of\s+the\s+services))", re.I)
RE_MONTH_TO_MONTH = re.compile(r"\bmonth[- ]to[- ]month\b|\byear[- ]to[- ]year\b", re.I)
# periodic adjectives that encode a duration with no numeral: "annual renewals", "yearly basis"
RE_PERIODIC = re.compile(r"\b(annual(?:ly)?|yearly|quarterly|monthly)\b", re.I)
PERIODIC_MONTHS = {"annual": 12, "annually": 12, "yearly": 12, "quarterly": 3, "monthly": 1}


# Exemplars for presence positions, drawn from the gold answer spans (CC BY 4.0, quotable).
# Scored by stemmed-token overlap with the category name so the clause that names the concept
# beats an oblique span; family-diverse so up to three contract-type families are represented,
# each tagged with its family for the query layer's stratum-first ordering.
EXEMPLAR_MIN = 100
EXEMPLAR_MAX = 420
EXEMPLARS_PER_POSITION = 3
RE_CLAUSE = re.compile(r"\b(shall|agrees?|will|must|may)\b", re.I)
# The operative clause beats its consequence sentence ("...shall be null and void") and its
# recitals: prohibition shape — a negated modal or a consent condition — marks the operative
# language for restrictive categories, and for caps it is the cap itself ("shall not exceed").
RE_OPERATIVE = re.compile(r"\b(?:shall|will|may|must)\s+not\b|\bwithout (?:the )?prior written consent\b", re.I)


def stem_set(text):
    return {t[:6] for t in re.split(r"[^a-z0-9]+", text.lower()) if len(t) >= 4}


def select_exemplars(docs, cat):
    cat_stems = stem_set(cat)
    cands = []
    for doc in docs:
        for sp in (doc["answers"].get(cat) or []):
            text = " ".join(sp.split())
            if not (EXEMPLAR_MIN <= len(text) <= EXEMPLAR_MAX
                    and RE_CLAUSE.search(text) and text[0].isupper()
                    and not names_a_person(text)):
                continue
            rel = len(stem_set(text) & cat_stems) / max(1, len(cat_stems))
            bonus = 0.5 if RE_CLAUSE.search(text[:100]) else 0.0
            bonus += 0.75 if RE_OPERATIVE.search(text) else 0.0
            cands.append({"text": text, "doc_id": doc["title"][:48],
                          "document_type": "edgar", "stratum": doc["family"],
                          "_score": 3.0 * rel + bonus - len(text) / 1000.0})
    best_per_doc = {}
    for c in sorted(cands, key=lambda x: (-x["_score"], len(x["text"]))):
        best_per_doc.setdefault(c["doc_id"], c)
    pool = sorted(best_per_doc.values(), key=lambda x: (-x["_score"], len(x["text"])))
    exemplars, used_fams, used_docs = [], set(), set()
    for c in pool:
        if len(exemplars) >= EXEMPLARS_PER_POSITION:
            break
        if c["stratum"] not in used_fams:
            exemplars.append(c)
            used_fams.add(c["stratum"])
            used_docs.add(c["doc_id"])
    for c in pool:
        if len(exemplars) >= EXEMPLARS_PER_POSITION:
            break
        if c["doc_id"] not in used_docs:
            exemplars.append(c)
            used_docs.add(c["doc_id"])
    for c in exemplars:
        del c["_score"]
    return exemplars


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    import math
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def contract_family(title: str) -> str:
    t = title.upper()
    for fam, keys in TYPE_FAMILIES.items():
        if any(k in t for k in keys):
            return fam
    return "other"


def parse_duration(text: str, target_unit: str, context_kw=None,
                   bounds: tuple = None, day_conv_kw=None):
    """Extract a duration from a gold span; canonicalize to target_unit (months|days).

    context_kw: regex of context keywords; the duration nearest a keyword hit wins (a
    renewal-notice span usually also contains the term length, and a renewal-term span
    usually also contains the initial term — position alone picks the wrong one).
    bounds: (lo, hi) plausibility range in target_unit; out-of-range parses are rejected
    (counted as unparsed) rather than shipped as data.
    day_conv_kw: when target_unit is months, a day/week-denominated candidate is normally
    rejected; if this regex hits within 120 chars of the candidate, it is converted at
    30 days/month instead (bounds still apply, filtering sub-month acceptance windows).
    """
    t = " ".join(text.split())
    m = RE_MONTH_TO_MONTH.search(t)
    candidates = []
    for rx in (RE_PAREN, RE_BARE, RE_WORD):
        for hit in rx.finditer(t):
            groups = [g for g in hit.groups() if g]
            raw, unit = groups[0], groups[1].lower()
            val = WORD_NUM.get(raw.lower()) if not raw.isdigit() else int(raw)
            if val is None or val == 0:
                continue
            # A duration that denominates a term length is never a notice period, but it can
            # sit near a notice keyword when the actual notice figure is redacted or date-form
            # ("renew for successive periods of one (1) year ... unless notice [***] prior").
            # Two surface forms mark a term length: a following "term(s)" ("successive
            # one-year terms") or a preceding "renew/extend for | period(s) of".
            if target_unit == "days":
                if re.match(r"\s*terms?\b", t[hit.end():], re.I):
                    continue
                # The renew/extend stem is required: a bare "period of" also introduces genuine
                # notice windows ("within a period of three (3) months following the Renewal
                # Notice"). NB: RE_PAREN may absorb one word before the number ("of one (1)
                # year"), so the trailing "periods of" connective is matched piecewise-optional.
                if re.search(r"(?:renew|extend)\w*\s+for\s+"
                             r"(?:successive\s+|additional\s+|another\s+)*"
                             r"(?:periods?\s+(?:of\s+)?)?$",
                             t[max(0, hit.start() - 60):hit.start()], re.I):
                    continue
            before, after = t[max(0, hit.start() - 80):hit.start()], t[hit.end():hit.end() + 45]
            # Renewal term: the nearest-keyword rule alone picks the NOTICE window when a span
            # reads "at least six (6) months prior to ... renew for one (1) twelve-month period"
            # (the notice figure sits nearer a renew- stem than the term does). A duration that
            # is itself a notice window is never the renewal term.
            if context_kw is RE_RENEW_KW and RE_NOTICE_SHAPE_AFTER.match(after):
                continue
            if context_kw is RE_RENEW_KW and RE_NOTICE_SHAPE_BEFORE.search(before) \
                    and not RE_TERM_SHAPE_AFTER.match(after):
                continue
            # Warranty duration: CUAD's gold spans for this category also carry shelf-life
            # promises and inspection / rejection / claim-reporting windows, which are not
            # the length of the warranty.
            if day_conv_kw is RE_WARRANT_KW and (RE_NOT_WARRANTY_BEFORE.search(before)
                                                 or RE_NOT_WARRANTY_AFTER.match(after)):
                continue
            candidates.append((hit.start(), val, unit))
    if context_kw is not RE_NOTICE_KW:
        for hit in RE_PERIODIC.finditer(t):
            months = PERIODIC_MONTHS[hit.group(1).lower()]
            candidates.append((hit.start(), months, "month"))
        if m:
            unit = "month" if "month" in m.group(0).lower() else "year"
            candidates.append((m.start(), 1, unit))
    if not candidates:
        return None

    def canon(val, unit):
        if target_unit == "months":
            return val * UNIT_TO_MONTHS[unit] if unit in UNIT_TO_MONTHS else None
        return val * UNIT_TO_DAYS[unit]

    kw_positions = [k.start() for k in context_kw.finditer(t)] if context_kw else []
    if context_kw and not kw_positions:
        return None
    if kw_positions:
        ordered = sorted(candidates, key=lambda c: min(abs(c[0] - kp) for kp in kw_positions))
    else:
        ordered = sorted(candidates)

    for pos, val, unit in ordered:
        if kw_positions and min(abs(pos - kp) for kp in kw_positions) > 120:
            continue
        v = canon(val, unit)
        if v is None and target_unit == "months" and unit in UNIT_TO_DAYS and day_conv_kw:
            if any(abs(pos - k.start()) <= 120 for k in day_conv_kw.finditer(t)):
                v = round(val * UNIT_TO_DAYS[unit] / 30, 1)
        if v is None:
            continue
        if bounds and not (bounds[0] <= v <= bounds[1]):
            continue
        return v
    return None


def percentile(sorted_vals, q):
    if not sorted_vals:
        return None
    idx = (len(sorted_vals) - 1) * q
    lo, hi = int(idx), min(int(idx) + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return round(sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac, 1)


def top_values(vals, limit=6):
    """Focal-value table: [[value, count], ...], most common first (ties: smaller value).
    Negotiators anchor on focal numbers (30/60/90 days, 12/24/36 months) that percentiles
    hide. Singletons stay out — at corpus scale they are noise, and the query layer shows
    the aggregated remainder so shares still reconcile to n_parsed."""
    counts = {}
    for v in vals:
        counts[v] = counts.get(v, 0) + 1
    top = [[v, k] for v, k in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])) if k >= 2]
    return top[:limit] or None


# CUAD category -> the closer-fit lenses on the same concept (2022-onward signed services and
# technology agreements; vendor paper). See query_market.DEFERRED_READS.
READ_DEFERS_TO = {
    "cuad-audit-rights": ["edgar-ex10-audit-rights"],
    "cuad-ip-ownership-assignment": ["edgar-ex10-ip-ownership-assignment"],
    "cuad-liquidated-damages": ["edgar-ex10-liquidated-damages"],
    "cuad-no-solicit-of-employees": ["edgar-ex10-no-solicit-of-employees"],
    "cuad-renewal-term": ["edgar-ex10-renewal-term", "vendor-auto-renewal"],
    "cuad-uncapped-liability": ["edgar-tech-cap-carveouts"],
}


def build(cuad_json, out_path, audit_sample):
    data = json.load(open(cuad_json))["data"]
    n_docs = len(data)
    if n_docs != 510:
        sys.exit(f"FATAL: expected 510 contracts, found {n_docs} — not the published CUAD v1 release")

    docs = []
    for d in data:
        answers = {}
        for q in d["paragraphs"][0]["qas"]:
            cat = q["id"].split("__")[-1]
            answers[cat] = [a["text"] for a in q["answers"]]
        docs.append({"title": d["title"], "family": contract_family(d["title"]),
                     "vintage": doc_vintage_year(answers), "answers": answers})

    fam_counts = {}
    for doc in docs:
        fam_counts[doc["family"]] = fam_counts.get(doc["family"], 0) + 1
    vin_counts = {v: sum(1 for d in docs if pred(d["vintage"])) for v, pred in VINTAGES.items()}
    n_dated = sum(vin_counts.values())
    strata = ({"all": None}
              | {f: f for f, c in sorted(fam_counts.items(), key=lambda x: -x[1])
                 if c >= 30 and f != "other"}
              | {v: v for v, c in vin_counts.items() if c >= 30})

    def stratum_docs(s):
        if strata[s] is None:
            return docs
        if s in VINTAGES:
            return [d for d in docs if VINTAGES[s](d["vintage"])]
        return [d for d in docs if d["family"] == strata[s]]

    positions = {}
    for cat in PRESENCE_CATEGORIES:
        slug = "cuad-" + re.sub(r"[^a-z0-9]+", "-", cat.lower()).strip("-")
        per_stratum = {}
        for s in strata:
            sd = stratum_docs(s)
            n = len(sd)
            k = sum(1 for d in sd if d["answers"].get(cat))
            lo, hi = wilson_ci(k, n)
            per_stratum[s] = {
                "n": n, "present": k, "absent": n - k,
                "prevalence": round(k / n, 4) if n else None,
                "wilson95": [round(lo, 4), round(hi, 4)],
            }
        positions[slug] = {
            "corpus": CORPUS_ID, "kind": "presence",
            "short_description": cat,
            "hypothesis": f"The contract contains a '{cat}' provision (CUAD category, gold-labeled).",
            "strata": per_stratum,
        }
        exemplars = select_exemplars(docs, cat)
        if exemplars:
            positions[slug]["exemplars"] = exemplars

    audit_log = {}
    rng = random.Random(20260726)
    for cat, (slug_stem, unit, ctx_kw, bounds, day_kw) in DISTRIBUTIONS.items():
        slug = "cuad-" + slug_stem
        per_stratum = {}
        parses = []  # (family, span, value|None)
        for doc in docs:
            spans = doc["answers"].get(cat) or []
            if not spans:
                continue
            val, val_span = None, spans[0]
            for sp in spans:
                val = parse_duration(sp, unit, context_kw=ctx_kw, bounds=bounds, day_conv_kw=day_kw)
                if val is not None:
                    val_span = sp
                    break
            parses.append((doc, val_span, val))
        for s in strata:
            if strata[s] is None:
                rel = parses
            elif s in VINTAGES:
                rel = [p for p in parses if VINTAGES[s](p[0]["vintage"])]
            else:
                rel = [p for p in parses if p[0]["family"] == strata[s]]
            vals = sorted(v for _, _, v in rel if v is not None)
            n_present, n_parsed = len(rel), len(vals)
            per_stratum[s] = {
                "n_present": n_present, "n_parsed": n_parsed,
                "coverage": round(n_parsed / n_present, 4) if n_present else None,
                "unit": unit,
                "p25": percentile(vals, 0.25), "p50": percentile(vals, 0.50),
                "p75": percentile(vals, 0.75),
                "min": vals[0] if vals else None, "max": vals[-1] if vals else None,
            }
            tv = top_values(vals)
            if tv:
                per_stratum[s]["top_values"] = tv
        positions[slug] = {
            "corpus": CORPUS_ID, "kind": "distribution",
            "short_description": f"{cat} — magnitude ({unit})",
            "hypothesis": f"Distribution of {cat.lower()} magnitudes parsed from gold spans, in {unit}.",
            "strata": per_stratum,
        }
        # Link the base-rate presence twin only when it is actually indexed. "Expiration Date"
        # drives the initial-term distribution but is not a tracked presence category, so it has
        # no twin — emitting a dangling reference would be a pointer to nothing.
        spp = "cuad-" + re.sub(r"[^a-z0-9]+", "-", cat.lower()).strip("-")
        if spp in positions:
            positions[slug]["source_presence_position"] = spp
        sample = rng.sample(parses, min(audit_sample, len(parses)))
        audit_log[slug] = [{"span": sp[:200], "parsed": v, "unit": unit} for _, sp, v in sample]

    # Governing Law categorical (P5a): jurisdiction breakdown among contracts whose
    # gold span names exactly one recognizable jurisdiction.
    gl_docs = []  # (doc, spans, canon|MULTI|None)
    for doc in docs:
        spans = doc["answers"].get("Governing Law") or []
        if spans:
            gl_docs.append((doc, spans, classify_governing_law(spans)))
    gl_per_stratum = {}
    for s in strata:
        if strata[s] is None:
            rel = gl_docs
            n_stratum = len(docs)
        elif s in VINTAGES:
            rel = [g for g in gl_docs if VINTAGES[s](g[0]["vintage"])]
            n_stratum = len(stratum_docs(s))
        else:
            rel = [g for g in gl_docs if g[0]["family"] == strata[s]]
            n_stratum = len(stratum_docs(s))
        counts = {}
        multiple = unparsed = 0
        for _, _, canon in rel:
            if canon is None:
                unparsed += 1
            elif canon == "MULTI":
                multiple += 1
            else:
                counts[canon] = counts.get(canon, 0) + 1
        gl_per_stratum[s] = {
            "n": sum(counts.values()), "counts": counts,
            "no_provision": n_stratum - len(rel),
            "multiple_excluded": multiple, "unparsed_excluded": unparsed,
        }
    positions["cuad-governing-law"] = {
        "corpus": CORPUS_ID, "kind": "categorical",
        "short_description": "Governing law — jurisdiction breakdown",
        "hypothesis": ("Jurisdiction named in the governing-law clause (gold spans, "
                       "dictionary-classified). Denominator = contracts whose clause names "
                       "exactly one recognizable jurisdiction; split/dual governing law "
                       "(multiple_excluded), unclassifiable spans (unparsed_excluded), and "
                       "contracts with no governing-law span (no_provision) are excluded "
                       "and counted."),
        "strata": gl_per_stratum,
    }
    gl_rng = random.Random(20260827)
    gl_sample = gl_rng.sample(gl_docs, min(30, len(gl_docs)))
    audit_log["cuad-governing-law"] = [
        {"span": " ".join(" ".join(sp for sp in spans).split())[:200], "classified": canon}
        for _, spans, canon in gl_sample]

    # P1.1 cross-reference: the presence label conflates ceilings with damages exclusions
    if "cuad-cap-on-liability" in positions:
        positions["cuad-cap-on-liability"]["see_also"] = "cuad-cap-structure"
        # the CUAD category name reads as "has a cap"; the label says what is counted
        positions["cuad-cap-on-liability"]["short_description"] = (
            "Addresses liability limits — cap or damages exclusion (CUAD 'Cap On Liability')")
        # broad label, mixed contract types: while a closer-fit lens lands in another band
        # the engine makes no call from this figure and sends the user to that lens
        positions["cuad-cap-on-liability"]["read_defers_to"] = [
            "edgar-ex10-cap-on-liability", "vendor-liability-cap"]
        positions["cuad-cap-on-liability"]["caveat"] = (
            "Presence means the contract ADDRESSES liability limits — including pure "
            "consequential-damages exclusions with no monetary ceiling. Roughly four in ten of "
            "these documents state a ceiling with a visible basis. Query cuad-cap-structure before citing "
            "this figure as 'has a cap'. The corpus mixes contract types (a third are marketing and "
            "alliance agreements): for a services or technology deal, read whether a cap is market "
            "from edgar-ex10-cap-on-liability or vendor-liability-cap, not from this figure.")

    # The same deferral for the other categories where the closer 2022-onward lens lands in
    # another band (CUAD is every contract type, mostly pre-2016 filings). The engine applies
    # it only while the bands differ; the figure is reported either way.
    for pid, closer in READ_DEFERS_TO.items():
        if pid in positions:
            positions[pid]["read_defers_to"] = list(closer)
            positions[pid]["caveat"] = (
                "CUAD mixes contract types (a third are marketing and alliance agreements) and "
                "skews to older filings. For a services or technology deal, read whether this is "
                f"market from {' or '.join(closer)}, not from this figure.")

    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "CUAD v1",
            "measurement": "expert-annotated",
            "citation": ("Hendrycks, D. et al., 'CUAD: An Expert-Annotated NLP Dataset for Legal "
                          "Contract Review', NeurIPS 2021 Datasets and Benchmarks"),
            "license": "CC BY 4.0",
            "n_documents": n_docs,
            "contract_type": "commercial (mixed, EDGAR-filed)",
            "strata_definitions": ({"all": f"All {n_docs} contracts"}
                | {s: f"Contract-type family '{s}' (title-keyword classification), n={fam_counts.get(s)}"
                   for s in strata if s != "all" and s not in VINTAGES}
                | {s: (f"Agreement vintage '{s.removeprefix('vintage-')}' from Agreement Date "
                       f"gold spans (earliest year in span), n={vin_counts.get(s)}; "
                       f"{n_docs - n_dated} undated docs appear only in non-vintage strata")
                   for s in strata if s in VINTAGES}),
            "calibration_notes": [
                "All contracts are EDGAR-filed material agreements of public companies; prevalence skews toward negotiated, material deals and away from ordinary-course paper.",
                "Presence figures come from expert gold labels; magnitude figures are regex-parsed from gold spans, and parse coverage is reported per stratum — missingness is NON-random (date-form terms and bespoke formulations do not parse), so percentiles describe the parseable subset only.",
                "Contracts were collected c. 2020-2021 and skew toward older filings; recent drafting trends are underrepresented.",
                "Contract-type strata are keyword-classified from filing titles, not hand-labeled.",
                "Vintage strata classify by the earliest year in the Agreement Date gold span (~85% of docs have one); undated documents are excluded from vintage strata only, and that missingness is non-random (undated or redacted cover pages). Vintage divergence mixes drafting-era drift with contract-type mix shifts across eras — check the contract-type strata before attributing a gap to era alone.",
                "Governing-law breakdown is dictionary-classified from gold spans; contracts naming several distinct jurisdictions (split/dual governing law) or none the dictionary recognizes are excluded and counted per stratum (multiple_excluded / unparsed_excluded). 'Georgia' is read as the US state — EDGAR filings make the country reading negligible.",
                "Magnitude parser audits. 2026-07-26 (seed 20260726): 100 sampled span/value rows reviewed. 2026-12-01: an independent re-sample found the first audit's 'no inconsistent values' too generous — about 2 in 22 renewal terms were the NOTICE window, not the term (the nearest-keyword rule picked 'six (6) months prior' over 'one (1) twelve-month period'), '(5)-year terms' did not parse at all, and about 4 in 22 warranty durations were shelf-life promises or inspection, rejection and claim-reporting windows. The parser now refuses a notice-shaped duration as a renewal term, reads '(N)-year', and drops those non-warranty windows; every parse that changed was read (renewal term: 9 changed, 149 -> 146 parsed; warranty: 5 dropped, 35 -> 30 parsed), and a fresh sample of 40 renewal-term rows had no inconsistent value among 39 verifiable. Residual: with 30 parsed values the warranty percentiles are thin, and a few of them are support or bug-fix commitments that CUAD's gold spans file under warranty. Treat percentiles as approximately +/- one parse-error band, not exact.",
            ],
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    with open(out_path.replace(".yaml", ".audit.json"), "w") as f:
        json.dump(audit_log, f, indent=1)
    print(f"Wrote {out_path}: {len(positions)} positions "
          f"({len(PRESENCE_CATEGORIES)} presence, {len(DISTRIBUTIONS)} distribution, "
          f"1 categorical), strata: {list(strata)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cuad-json", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audit-sample", type=int, default=25)
    args = ap.parse_args()
    build(args.cuad_json, args.out, args.audit_sample)
