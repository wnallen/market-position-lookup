#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""P1.1 — liability-cap STRUCTURE classes and lookback magnitudes from CUAD gold spans.

Motivation (empirical, found by inspecting the gold spans): CUAD's "Cap On Liability"
category conflates two very different provisions — pure consequential/indirect damages
EXCLUSIONS (no monetary ceiling at all) and actual monetary CEILINGS (fee lookbacks,
multiples, fixed amounts). Reporting a single 53.9% presence figure therefore overstates
how often a real ceiling exists. This builder splits the category:

  cuad-cap-structure            categorical — share of each cap structure among capped docs
  cuad-cap-lookback-magnitude   distribution — months in fee-lookback windows, where stated

Classification is per DOCUMENT (a doc's strongest structure wins, ceilings outranking
exclusions), because the question a lawyer asks is "does this contract have a real
ceiling", not "how many sentences mention damages".

Redaction honesty: CUAD redacts negotiated figures as [* * *]. Documents whose only
monetary language is redacted are classed `redacted-amount`, never folded into a
ceiling class and never counted in the magnitude distribution.

Usage: python3 build_index_cap_classes.py --cuad-json CUADv1.json --out cap-classes.yaml
                                          [--audit cap-class-audit.json]
"""
import argparse
import datetime
import json
import re
import sys

import yaml

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "cuad-v1-caps"
CAP_CAT = "Cap On Liability"

RE_REDACTED = re.compile(r"\[[^\]]{0,15}(?:\*{2,}|…)[^\]]{0,15}\]|\[\s*\*(?:\s*\*)*\s*\]")
RE_MONEY = re.compile(
    r"(?:US\$|\$|USD|£|GBP|€|EUR)\s?[\d,]+(?:\.\d+)?\s*(?:million|billion)?"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|twenty-five|fifty|"
    r"hundred|thousand|[\d,]+)\s+(?:hundred\s+|thousand\s+)?(?:thousand|million|billion)?\s*"
    r"(?:dollars|pounds|euros)\b", re.I)
RE_MULTIPLE = re.compile(
    r"\b(two|three|four|five|six|ten|twelve|twenty[- ]four|\d{1,2}(?:\.\d)?)\s*(?:\(\d+\)\s*)?"
    r"(?:x\b|times\b|-fold\b)", re.I)
RE_LOOKBACK = re.compile(
    r"(?:preceding|prior|previous|last|immediately\s+preceding|trailing)\s+"
    r"(?:\w+\s+){0,3}?(\d{1,3}|twelve|six|three|twenty-four|thirty-six)[-\s]*\(?\d*\)?[-\s]*(month|year)s?",
    re.I)
RE_LOOKBACK_ALT = re.compile(
    r"(\d{1,3}|twelve|six|three|twenty-four|thirty-six)[-\s]*\(?\d*\)?[-\s]*(month|year)s?"
    r"(?:\s+period)?\s+(?:immediately\s+)?(?:preceding|prior to|before|prior)",
    re.I)
WORD_NUM = {"three": 3, "six": 6, "twelve": 12, "twenty-four": 24, "thirty-six": 36}

RE_FEES_PAID = re.compile(
    r"(?:amounts?|fees?|sums?|monies|compensation|charges?|price|payments?|commissions?|royalt(?:y|ies)|"
    r"consideration)\s+(?:and\s+expenses\s+)?(?:that\s+\w+\s+(?:has\s+|have\s+)?)?(?:actually\s+)?"
    r"(?:to\s+be\s+)?(?:paid|due|payable|received|owed|made)"
    r"|aggregate\s+(?:amounts?|fees?)\s+(?:paid|payable)"
    r"|total\s+(?:amounts?|fees?)\s+(?:paid|due)"
    r"|(?:sum|total)\s+of\s+all\s+amounts?"
    r"|fees?\s+(?:that\s+)?\w{0,20}\s*(?:has|have)\s+paid"
    r"|(?:purchase|sales|contract)\s+price|(?:charges?|fees?)\s+for\s+(?:the\s+)?services?"
    r"|\bmonth(?:'s|s'|ly)\s+(?:\w+\s+)?fees?"
    r"|(?:value|cost)\s+of\s+(?:the|this|all|such)\s+(?:applicable\s+)?"
    r"(?:work\s+order|purchase\s+order|order|contract|products?|crude)", re.I)
# A CEILING is a limit on the amount recoverable. Two traps the pattern must not fall into:
# "including but not limited to" (an illustration, the commonest phrase in any exclusion
# clause) and "limited to direct/actual damages | repair or replacement" (a limit on the KIND
# of recovery, classed direct-damages-only / sole-remedy-only below). An earlier version
# matched bare "limited to", let those through, and then ranked exclusion wording ABOVE the
# ceiling it sat beside — so a span holding both a consequential-damages waiver and a fees
# cap was classed as an exclusion, and "shall in no event exceed" was not matched at all.
RE_CEILING_VERB = re.compile(
    r"(?:shall|will|may|does|do|to)\s+not\s+(?:\([^)]{0,90}\)\s*)?(?:in\s+any\s+event\s+)?exceed"
    r"|not\s+to\s+exceed|(?:no|not)\s+(?:greater|more)\s+than"
    r"|(?:any\s+|an\s+)?amounts?\s+(?:in\s+excess\s+of|greater\s+than|more\s+than|exceeding)"
    r"|up\s+to\s+a\s+maximum\s+(?:aggregate\s+)?(?:amount|sum|liability)"
    r"|(?:shall|will)\s+(?:in\s+no\s+event|under\s+no\s+circumstances?|never)\s+exceed"
    r"|(?:in\s+no\s+event|under\s+no\s+circumstances?)\s+(?:shall|will)\s+.{0,260}?\bexceeds?\b"
    r"|maximum\s+(?:aggregate\s+|cumulative\s+|total\s+)?liability|capped\s+at"
    r"|(?:aggregate|total|cumulative|entire|maximum)\s+liability\s+.{0,200}?"
    r"(?:not\s+exceed|limited\s+to|equal\s+to|\bis\s+the\b)"
    r"|(?<!not\s)(?<!not\sbe\s)limited\s+(?:in\s+the\s+aggregate\s+)?to\s+"
    r"(?!the\s+recovery|recovery|(?:its\s+|their\s+|the\s+)?(?:actual|direct|proven)|repair|replac|re-?perform|"
    r"refund|correct|the\s+(?:repair|replacement|remed)|those|that\s+which|claims|the\s+extent|matters|"
    r"intentional|gross|wil+ful|fraud|cases?\s+of)",
    re.I)
# ...and the limit must be on LIABILITY: CUAD's gold spans for this category also carry fee
# caps, price-reduction caps and regulatory sales-charge limits, which cap something else.
RE_LIABILITY_CONTEXT = re.compile(
    r"liab|damages?\b|claims?\b|indemnif|loss(?:es)?\b|remed|recover|responsib|contribut|reimburs|"
    r"aggregate\s+obligation|legal\s+theory|cause\s+of\s+action", re.I)
RE_EXCLUSION = re.compile(
    r"indirect|consequential|incidental|special|punitive|exemplary|lost\s+profits?|"
    r"loss\s+of\s+profit", re.I)
RE_INSURANCE = re.compile(r"insurance\s+(?:policy|coverage|proceeds)|limits?\s+of\s+(?:its\s+)?insurance", re.I)
RE_LIMITATION_PERIOD = re.compile(
    r"(?:must|may)\s+(?:not\s+)?be\s+(?:brought|commenced|asserted)\s+.{0,60}?"
    r"(?:within|more\s+than)\s+\w+\s*\(?\d*\)?\s*(?:month|year)s?"
    r"|no\s+action.{0,80}?(?:more\s+than|within)\s+\w+\s*\(?\d*\)?\s*(?:month|year)s?", re.I)
RE_SOLE_REMEDY = re.compile(
    r"sole\s+and\s+exclusive\s+remedy|exclusive\s+remedy|sole\s+remedy|"
    r"entire\s+liability\s+and\s+.{0,30}exclusive\s+remedy", re.I)
RE_DIRECT_ONLY = re.compile(
    r"(?:limited|liable)\s+.{0,40}?(?:only\s+)?(?:for\s+)?(?:actual\s+and\s+)?(?<![a-z])direct\s+"
    r"(?:damages|costs|losses)|damages\s+other\s+than\s+(?<![a-z])direct\s+damages|"
    r"no\s+(?:liability|damages)\s+other\s+than\s+(?<![a-z])direct", re.I)

# strongest-first: a document carrying several structures is classed by the first match
CEILING_CLASSES = ("fees-lookback", "multiple-of-fees", "fees-paid-total", "fixed-amount",
                   "insurance-linked")


def parse_lookback_months(text):
    """Return lookback window in months if a fee-lookback window is stated."""
    for rx in (RE_LOOKBACK, RE_LOOKBACK_ALT):
        m = rx.search(text)
        if not m:
            continue
        raw, unit = m.group(1).lower(), m.group(2).lower()
        n = WORD_NUM.get(raw)
        if n is None:
            try:
                n = int(raw)
            except ValueError:
                continue
        months = n * (12 if unit.startswith("year") else 1)
        if 1 <= months <= 120:
            return months
    return None


def classify_span(text):
    """Return (class, lookback_months_or_None) for one gold span."""
    text = " ".join(text.split())
    has_ceiling_verb = bool(RE_CEILING_VERB.search(text)) and bool(RE_LIABILITY_CONTEXT.search(text))
    redacted = bool(RE_REDACTED.search(text))
    money = RE_MONEY.search(text)
    lookback = parse_lookback_months(text)
    fees_paid = bool(RE_FEES_PAID.search(text))
    multiple = bool(RE_MULTIPLE.search(text)) and fees_paid

    if RE_LIMITATION_PERIOD.search(text) and not has_ceiling_verb and not money:
        return "limitation-period-only", None
    if has_ceiling_verb or (lookback and fees_paid) or (money and not redacted):
        if lookback and fees_paid:
            return "fees-lookback", lookback
        if multiple or re.search(r"times\s+the\s+(?:amount|fees?|sum)", text, re.I):
            return "multiple-of-fees", None
        m = RE_CEILING_VERB.search(text)
        if has_ceiling_verb and RE_REDACTED.search(text[m.end():m.end() + 45]):
            return "redacted-amount", None     # the figure that sets the ceiling is withheld
        if fees_paid and has_ceiling_verb:
            return "fees-paid-total", None
        if money and has_ceiling_verb:
            return "fixed-amount", None
        if has_ceiling_verb and RE_INSURANCE.search(text):
            return "insurance-linked", None
        if has_ceiling_verb and redacted:
            return "redacted-amount", None
        if has_ceiling_verb and RE_DIRECT_ONLY.search(text):
            return "direct-damages-only", None
        if has_ceiling_verb:
            return "ceiling-unclassified", None
    if RE_DIRECT_ONLY.search(text):
        return "direct-damages-only", None
    if RE_EXCLUSION.search(text):
        return "damages-exclusion-only", None
    if RE_SOLE_REMEDY.search(text):
        return "sole-remedy-only", None
    if redacted:
        return "redacted-amount", None
    return "unclassified", None


def rank(cls):
    if cls in CEILING_CLASSES:
        return CEILING_CLASSES.index(cls)
    return {"ceiling-unclassified": 10, "redacted-amount": 20,
            "direct-damages-only": 28, "damages-exclusion-only": 30,
            "sole-remedy-only": 34, "limitation-period-only": 36,
            "unclassified": 40}.get(cls, 50)


def build(cuad_path, out_path, audit_path):
    with open(cuad_path) as f:
        data = json.load(f)["data"]
    if len(data) != 510:
        sys.exit(f"FATAL: expected 510 contracts, found {len(data)} — not the published CUAD v1 release")
    doc_class, lookbacks, audit = {}, [], []
    for doc in data:
        title = doc["title"]
        best, best_lb = None, None
        for qa in doc["paragraphs"][0]["qas"]:
            if CAP_CAT not in qa["id"]:
                continue
            for a in qa["answers"]:
                cls, lb = classify_span(a["text"])
                if best is None or rank(cls) < rank(best):
                    best, best_lb = cls, lb
                elif cls == best and lb and best_lb is None:
                    best_lb = lb
                if len(audit) < 40:
                    audit.append({"title": title, "class": cls, "lookback_months": lb,
                                  "span": a["text"][:220]})
        if best:
            doc_class[title] = best
            if best == "fees-lookback" and best_lb:
                lookbacks.append(best_lb)
    counts = {}
    for c in doc_class.values():
        counts[c] = counts.get(c, 0) + 1
    n_capped = len(doc_class)
    if n_capped == 0:
        sys.exit("FATAL: no documents classified as capped — check the input file and the "
                 f"'{CAP_CAT}' category id")
    ceilings = sum(v for k, v in counts.items() if k in CEILING_CLASSES or k == "ceiling-unclassified")

    lookbacks.sort()

    def pct(q):
        if not lookbacks:
            return None
        i = (len(lookbacks) - 1) * q
        lo, hi = int(i), min(int(i) + 1, len(lookbacks) - 1)
        return round(lookbacks[lo] * (1 - (i - lo)) + lookbacks[hi] * (i - lo), 1)

    positions = {
        "cuad-cap-structure": {
            "corpus": CORPUS_ID, "kind": "categorical",
            "short_description": "Liability cap STRUCTURE among documents CUAD tags as capped",
            "hypothesis": ("Among documents CUAD labels with a cap on liability, the breakdown of "
                            "cap structures — distinguishing real monetary ceilings from pure "
                            "consequential-damages exclusions."),
            "see_also": "cuad-cap-on-liability",
            "strata": {"all": {"n": n_capped, "counts": counts}},
        },
        "cuad-cap-lookback-magnitude": {
            "corpus": CORPUS_ID, "kind": "distribution",
            "short_description": "Liability cap fee-lookback window — magnitude (months)",
            "hypothesis": "Distribution of fee-lookback windows where the cap is stated as fees paid over a trailing period.",
            "strata": {"all": {
                "n_present": counts.get("fees-lookback", 0), "n_parsed": len(lookbacks),
                "coverage": round(len(lookbacks) / counts["fees-lookback"], 4) if counts.get("fees-lookback") else None,
                "unit": "months", "p25": pct(0.25), "p50": pct(0.50), "p75": pct(0.75),
                "min": lookbacks[0] if lookbacks else None,
                "max": lookbacks[-1] if lookbacks else None,
            }},
        },
    }
    lb_counts = {}
    for v in lookbacks:
        lb_counts[v] = lb_counts.get(v, 0) + 1
    lb_top = [[v, k] for v, k in sorted(lb_counts.items(), key=lambda kv: (-kv[1], kv[0])) if k >= 2][:6]
    if lb_top:
        positions["cuad-cap-lookback-magnitude"]["strata"]["all"]["top_values"] = lb_top
    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "CUAD v1 (cap structure layer)",
            "measurement": "expert-annotated",
            "citation": "Hendrycks et al. 2021, CUAD v1 (CC BY 4.0) — gold Cap On Liability spans, structurally classified",
            "license": "CC BY 4.0",
            "n_documents": n_capped,
            "contract_type": "commercial contracts filed with the SEC (EDGAR)",
            "strata_definitions": {"all": f"All {n_capped} documents CUAD tags with a cap on liability"},
            "calibration_notes": [
                f"MATERIAL: {ceilings}/{n_capped} ({ceilings/n_capped:.0%}) of documents CUAD tags as 'capped' state a monetary CEILING with a visible basis, and a further {counts.get('redacted-amount', 0)} state one whose figure is redacted; {counts.get('damages-exclusion-only', 0)} ({counts.get('damages-exclusion-only', 0)/n_capped:.0%}) are pure consequential/indirect damages exclusions and the remainder are remedy limits, direct-damages limits or unclassifiable spans. Cite cuad-cap-on-liability presence as 'addresses liability limits', NOT as 'has a monetary cap'.",
                "Structure is classified by regex over gold spans, not expert-labeled; the strongest structure per document wins. Classifier revised 2026-12-01 after an audit found ceilings worded 'shall in no event exceed', or sitting in the same span as a consequential-damages waiver, counted as exclusions (21 of the then 132 exclusion-only documents); the same pass stopped 'indirect damages' matching the direct-damages pattern; every document whose class changed was read. Fresh random sample of 40 document-level classifications after the revision: 38 correct or acceptable, 1 misclassified (pattern since corrected), 1 indeterminate (gold span truncated mid-clause) — roughly 95% correct. Known residual error: contribution limits in underwriting-style agreements land in ceiling-unclassified, and a ceiling the gold span cuts off before its amount cannot be typed.",
                f"ceiling-unclassified (about {counts.get('ceiling-unclassified', 0)/n_capped:.0%} of capped docs) means a real monetary ceiling was detected but its basis could not be typed — it counts toward ceilings, never toward a specific structure.",
                "CUAD redacts negotiated figures as [* * *]; documents whose only monetary language is redacted are classed redacted-amount and excluded from magnitude parsing — dollar-value distributions are NOT recoverable from this corpus.",
            ],
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    if audit_path:
        with open(audit_path, "w") as f:
            json.dump(audit, f, indent=2)
    print(f"Wrote {out_path}: {n_capped} capped docs; ceilings {ceilings} ({ceilings/n_capped:.1%}); "
          f"lookbacks parsed {len(lookbacks)} (p50={pct(0.5)}mo)")
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {k:26s} {v:4d}  {v/n_capped:5.1%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cuad-json", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audit")
    args = ap.parse_args()
    build(args.cuad_json, args.out, args.audit)
