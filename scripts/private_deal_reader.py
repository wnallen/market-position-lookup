#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Pattern reader for private-target acquisition agreements (stock, equity and asset purchase
agreements): answers a fixed set of yes/no questions about deal structure from the agreement's
own wording, and reads the general survival period of the representations where one is stated.

It is a reader made of regular expressions, not a model and not an annotator. No open corpus
labels these terms in private deals (MAUD is public-target only), so the reader cannot be
checked against experts. Its check is `build_index_private_edgar.py check`: a blind model
reading of a random sample of the same agreements, and a question is reported only where the
two agree often enough.

Standard library only.
"""
import re

_Q = "[\"“”‘’'`]"

# Each question: a pattern whose presence anywhere in the agreement answers yes. The patterns
# are defined terms and terms of art, which a deal either uses or does not; a bare mention in
# a negative sentence ("there is no earn-out") is rare and is handled by NEGATED below. An
# earn-out counts only as the deal's own defined term: the bare word also appears in every
# definition of the target's indebtedness ("deferred purchase price, earn-outs or ...").
QUESTIONS = {
    # part of the price is paid later and only if the business performs
    "earn-out": (_Q + r"(?-i:Earn-?\s?[Oo]ut|EARN-?\s?OUT)[^\"“”\n]{0,40}" + _Q + r"|"
                 r"(?-i:\bEarn-?\s?[Oo]ut (?:Payment|Amount|Period|Consideration|Shares|Statement|Year|"
                 r"Milestone|Target|Notice|Cash|Units)s?\b)|"
                 + _Q + r"(?-i:(?:Contingent|Milestone|Deferred Contingent) (?:Consideration|Payment|"
                 r"Purchase Price)s?)" + _Q),
    # part of the price is held back, in escrow or by the buyer, against claims or adjustments
    "escrow-or-holdback": r"\bescrow (?:agent|agreement|amount|account|fund|funds|shares)\b|"
                          r"\b(?:indemni\w+|adjustment|general) (?:escrow|holdback)\b|"
                          r"\bhold-?back (?:amount|shares|fund|period)\b",
    # an escrow or holdback that stands behind indemnity claims in particular
    "indemnity-escrow": r"\bindemni\w+ (?:escrow|hold-?back)\b|\b(?:escrow|hold-?back) (?:amount|fund|funds|shares)"
                        r"[^.]{0,200}?\b(?:indemnif\w+|losses)\b|\bgeneral (?:escrow|holdback)\b",
    # the buyer insures the seller's representations
    "rw-insurance": r"\bR\s?&\s?W (?:insurance )?(?:policy|insurer|binder)\b|\bRWI\b|"
                    r"\brepresentations? (?:and|&) warrant(?:y|ies) (?:insurance|policy)\b|"
                    r"\brep(?:resentation)?s? (?:and|&) warranty insurance\b|\bbuyer-?side (?:insurance )?policy\b|"
                    r"\bR&W policy\b|\bwarranty and indemnity insurance\b|\bW&I (?:insurance|policy)\b",
    # the price is adjusted after closing for working capital
    "working-capital-adjustment": r"\b(?:net |closing |target |estimated |final )+working capital\b",
    # the seller promises not to compete after closing
    "seller-non-compete": r"\bnon-?\s?compet\w+|\bnot to compete\b|\brestricted business\b|"
                          r"\bcompeting business\b|\bcompetitive business\b",
    # claims under the indemnity must pass a minimum before they count
    "indemnity-basket": _Q + r"(?:deductible|basket|threshold|basket amount|deductible amount|"
                        r"threshold amount|indemni\w+ (?:basket|deductible|threshold))" + _Q,
    # the indemnity has a stated ceiling
    "indemnity-cap": (_Q + r"(?:general |indemni\w+ |liability )?cap(?: amount)?" + _Q + r"|"
                      r"\b(?:indemnif\w+|Losses|Damages)\b[^.]{0,250}?\b(?:shall|will) (?:not|in no event) exceed\b"
                      r"(?![^.]{0,80}settlement)[^.]{0,120}?(?:\$|purchase price|escrow|percent|%)"),
}

# wording that says the term is NOT part of the deal; if every hit sits in such a sentence the
# answer is no
NEGATED = re.compile(r"\b(?:no|not|without|nor|neither)\b[^.;]{0,60}$", re.I)


def answer(text, question):
    """True if the question's wording occurs in an affirmative sentence, else False."""
    rx = re.compile(QUESTIONS[question], re.I)
    for m in rx.finditer(text):
        before = text[max(0, m.start() - 80):m.start()]
        if not NEGATED.search(before):
            return True
    return False


def evidence(text, question, width=220):
    """The first affirmative occurrence, with its surrounding wording, or None."""
    rx = re.compile(QUESTIONS[question], re.I)
    for m in rx.finditer(text):
        before = text[max(0, m.start() - 80):m.start()]
        if NEGATED.search(before):
            continue
        lo = max(text.rfind(".", 0, m.start()) + 1, m.start() - width)
        hi = text.find(".", m.end())
        hi = min(hi + 1 if hi != -1 else m.end() + width, m.end() + width)
        return re.sub(r"\s+", " ", text[lo:hi]).strip()
    return None


# ------------------------------------------------------------------------- survival period

_NUM = {"three": 3, "six": 6, "nine": 9, "twelve": 12, "fifteen": 15, "eighteen": 18,
        "twenty-one": 21, "twenty one": 21, "twenty-four": 24, "twenty four": 24, "thirty": 30,
        "thirty-six": 36, "thirty six": 36, "one": 1, "two": 2}
_PERIOD = (r"(?:(?P<word>[a-z]+(?:[- ][a-z]+)?)\s*\(\s*(?P<num>\d{1,3})\s*\)|(?P<bare>\d{1,3})|"
           r"(?P<wordonly>three|six|nine|twelve|fifteen|eighteen|twenty[- ]one|twenty[- ]four|thirty|"
           r"thirty[- ]six|one|two))\s*[- ]?(?P<unit>months?|years?|days?)")
_SURVIVE = re.compile(
    r"(?:representations and warranties|representations, warranties)[^.]{0,400}?\bsurviv\w+[^.]{0,300}?"
    r"(?:until|for (?:a period of )?|expire[^.]{0,40}?)(?:the date (?:that is |which is )?)?" + _PERIOD, re.I)
_NO_SURVIVAL = re.compile(
    r"(?:representations(?: and|,) warranties)[^.]{0,300}?(?:shall|will|do(?:es)?) not survive\b"
    r"|none of the representations(?: and|,) warranties[^.]{0,200}?shall survive"
    r"|(?:representations(?: and|,) warranties)[^.]{0,300}?(?:terminate|expire)[^.]{0,60}?"
    r"(?:at|upon|as of) (?:the )?(?:Closing|Effective Time)\b(?! Date[^.]{0,40}(?:months|years))", re.I)


def survival(text):
    """(category, months): 'none' when the representations do not survive closing, 'period'
    with the general survival period in months when one is stated, else (None, None)."""
    m = _SURVIVE.search(text)
    if m:
        n = m.group("num") or m.group("bare")
        n = int(n) if n else _NUM.get(m.group("wordonly").lower().replace("  ", " "))
        unit = m.group("unit").lower()
        if n:
            months = n * 12 if unit.startswith("year") else n if unit.startswith("month") else round(n / 30.4)
            if 3 <= months <= 84:
                return "period", months
    if _NO_SURVIVAL.search(text):
        return "none", None
    return None, None


def read(text):
    """Every answer for one agreement."""
    out = {q: answer(text, q) for q in QUESTIONS}
    out["survival"], out["survival-months"] = survival(text)
    return out
