#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Pattern reader for merger agreements: locates the target's Material Adverse Effect
definition and the interim operating covenants, and answers a fixed set of MAUD's questions
from the wording found there: yes/no questions about the definition and the covenants, and
four questions answered with one of MAUD's own categories (termination-fee tail, specific
performance, knowledge definition, and whether the definition is measured "taken as a whole").

It is a reader made of regular expressions, not a model and not an annotator. Its only claim
to accuracy is the comparison `build_index_merger_edgar.py validate` runs against MAUD's 153
expert-labelled agreements, and a question is only reported where that comparison passes.

Standard library only.
"""
import re

_Q = "[\"“”‘’'`]"                       # straight and curly quote marks
_DEF_VERB = r"(?:shall mean|means|shall be deemed|has the meaning|shall have the meaning|is defined)"
_MAE_TERM = (r"(?:(?:Company|Target|Seller|Partnership|Corporation|[A-Z][A-Za-z.&]+(?: [A-Z][A-Za-z.&]+)?) )?"
             r"Material Adverse (?:Effect|Change)")
_MAE_ANCHOR = re.compile(_Q + r"(" + _MAE_TERM + r")" + _Q)
_NEXT_DEF = re.compile(r"(?:^|\n|\.\s{1,4})\s*(?:\([a-z]+\)\s*)?" + _Q + r"[A-Z][^\"“”\n]{1,70}" + _Q
                       + r"\s+(?:" + _DEF_VERB + r"|or " + _Q + r")")
_OTHER_PARTY = re.compile(r"^(Parent|Buyer|Purchaser|Acquiror|Acquirer|Merger Sub|Investor)\b", re.I)


def mae_definition(text):
    """The passage defining the target's Material Adverse Effect, or None.

    Every quoted '... Material Adverse Effect' is a candidate; the passage kept is the one
    that reads most like a definition with exclusions (it says 'provided' or 'shall not',
    lists exclusions, and is not the buyer's own definition)."""
    best, best_score = None, 0
    for m in _MAE_ANCHOR.finditer(text):
        term = m.group(1)
        if _OTHER_PARTY.match(term):
            continue
        after = text[m.end():m.end() + 9000]
        before = text[max(0, m.start() - 1800):m.start()]
        head = after[:160]
        defined_here = re.match(
            r"\)?,?\s*(?:(?:as|when) used )?(?:(?:with respect to|in connection with)[^.;]{0,90}?,?\s*)?" + _DEF_VERB, head)
        inline = (not defined_here and re.match(r"\s*\)", head)
                  and re.search(r"\(\s*(?:an?|each,? an?|collectively,? an?|any such[^)]{0,60},? an?)\s*$",
                                before[-80:])
                  and re.search(r"material(?:ly)? adverse", before, re.I))
        if not (defined_here or inline):
            continue
        # a definition that only points elsewhere ("means a Material Adverse Effect with
        # respect to the Company") is not the definition
        if defined_here and re.match(r"[^.;]{0,60}\ba Material Adverse Effect (?:with respect to|on|of)\b[^.;]{0,60}\.",
                                     after[:200]) and len(re.findall(r";", after[:400])) == 0:
            continue
        # for a definition, stop at the next defined term; for an inline one, at the section end
        nxt = _NEXT_DEF.search(after, 300)
        end = nxt.start() if nxt else len(after)
        body = after[:end]
        if inline:
            nsec = re.search(r"\n\s*(?:Section|SECTION)\s+\d+\.\d+|\n\s*\d+\.\d+\s+[A-Z]", after[200:])
            body = before + " " + after[:200 + nsec.start() if nsec else 7000]
        score = (3 * bool(re.search(r"provided|shall not|none of the following|exclud|other than", body, re.I))
                 + min(len(re.findall(r"\((?:[ivx]+|[a-z]|[A-Z]|\d+)\)", body)), 12) / 6
                 + 2 * bool(re.search(r"disproportionate", body, re.I))
                 + (4 if defined_here else 0)
                 + (1 if term.startswith(("Company", "Target", "Material")) else 0)
                 + min(len(body), 4000) / 4000)
        if score > best_score:
            best, best_score = body, score
    return best


_PAGE_BREAK = re.compile(r"[ \t]*(?:\n[ \t]*)*(?:-?\s?[A-Za-z]?-?\d{1,3}\s?-?)?[ \t]*(?:\n[ \t]*)+_{6,}[ \t]*(?:\n[ \t]*)*"
                         r"|\n[ \t]*(?:-\s?)?(?:[A-Z]-)?\d{1,3}(?:\s?-)?[ \t]*\n(?:[ \t]*Table of Contents[ \t]*\n)?")


def clean(text):
    """Remove page numbers and page rules that interrupt a sentence."""
    return _PAGE_BREAK.sub(" ", text)


_OC = re.compile(
    r"(?:conduct|carry on|operate|maintain|run)\w*[^.;:]{0,200}?(?:business(?:es)?|operations)[^.;:]{0,200}?"
    r"(?:ordinary|usual|regular|normal)(?: and usual)? course"
    r"|business(?:es)?[^.;:]{0,120}?(?:shall|will) be conducted[^.;:]{0,120}?(?:ordinary|usual|regular|normal)(?: and usual)? course"
    r"|(?:ordinary|usual|regular|normal)(?: and usual)? course[^.;:]{0,80}(?:conduct|operat)", re.I)
_SENT_START = re.compile(r"(?:\.|:|;)\s+(?=(?:\([a-z0-9]+\)\s+)?[A-Z])|\n\s*\n")


def interim_covenants(text):
    """(affirmative, negative lead-in): the sentence obliging the target to run its business
    in the ordinary course until closing, and the sentence that introduces the list of things
    it may not do. Either may be None."""
    best = None
    for m in _OC.finditer(text):
        start = 0
        for s in _SENT_START.finditer(text, max(0, m.start() - 2500), m.start()):
            start = s.end()
        sent_head = text[start:m.start()]
        # the covenant binds a party ("the Company shall ... conduct"), runs to closing, and is
        # not a representation about the past ("has conducted")
        if not re.search(r"\b(?:shall|will|agrees?|covenants?)\b", sent_head + m.group(0)):
            continue
        if not re.search(r"Effective Time|Closing|terminat|Pre-Closing|Interim Period|date (?:hereof|of this Agreement)",
                         text[max(0, start - 600):m.end() + 300]):
            continue
        end_m = re.search(r"\.\s+(?=(?:\([a-z0-9]+\)\s+)?[A-Z])|\n\s*\n", text[m.end():m.end() + 3000])
        end = m.end() + (end_m.start() if end_m else 1500)
        aff = text[start:end]
        # one sentence can hold both halves: stop the affirmative half where the 'shall not' list opens
        cut = re.search(r"(?:shall|will|agrees?) not\b(?! be (?:unreasonably|deemed))[^.]{0,400}?(?::|\(a\)|\(i\)|\(1\))",
                        text[m.end():end])
        if cut:
            aff = text[start:m.end() + cut.start()]
        rest = text[m.end() + (cut.start() if cut else end - m.end()):m.end() + 6000]
        neg_m = re.search(r"(?:shall|will|agrees?) not\b(?! be (?:unreasonably|deemed))|\bnot to\b|neither [^.]{0,80} shall", rest)
        neg = None
        if neg_m:
            ns = 0
            for s in _SENT_START.finditer(rest, 0, neg_m.start()):
                ns = s.end()
            ne = re.search(r":|\(a\)|\(i\)|\(1\)|\(A\)", rest[neg_m.end():])
            neg = rest[ns:neg_m.end() + (ne.start() if ne else 600)]
        best = (aff, neg)
        break
    return best or (None, None)


_PANDEMIC = r"pandemic|epidemic|covid|coronavirus|sars-cov|public health (?:event|emergenc|cris)|disease outbreak|outbreak of (?:\w+ ){0,3}(?:disease|illness)|quarantine|contagio"
_COVID = r"covid|coronavirus|sars-cov"

# question id -> (where it is asked, pattern whose presence in that passage answers yes)
MAE_QUESTIONS = {
    "pandemic-carveout": _PANDEMIC,
    "covid-reference": _COVID,
    "carveout-economic": r"(?:general(?:ly)?[^;]{0,80}\b(?:economic|business) conditions?|economic[^;]{0,40}conditions? (?:generally|in general)|the economy|(?:financial|credit|securities|capital|debt|banking|currency)[^;]{0,60}markets?|interest rates?|exchange rates?|conditions? (?:generally )?affecting[^;]{0,60}(?:econom|markets?))",
    "carveout-political": r"(?:political|geopolitical|social|regulatory(?:,| or) (?:legislative|political)|legislative)[^;]{0,60}conditions?|civil unrest|government(?:al)? shutdown|elections?",
    "carveout-industry": r"industr(?:y|ies)",
    "carveout-gaap": r"\bGAAP\b|generally accepted accounting|accounting (?:principles|standards|rules|requirements|regulations)|\bIFRS\b",
    "carveout-change-in-law": r"(?:changes?|adoption|implementation|repeal|modification|amendment|interpretation|enforcement|proposal)s?[^;]{0,120}\b(?:Laws?|Legal Requirements?|regulations?|rules?|statutes?|Orders?)\b|\b(?:Laws?|Legal Requirements?)\b[^;]{0,60}(?:changes?|interpretation)",
    "carveout-announcement": r"(?:announcement|pendency|consummation|execution|negotiation)[^;]{0,160}(?:this Agreement|the Merger|the Transactions?|transactions? contemplated|the Offer|hereof|thereof)|identity of[^;]{0,40}(?:Parent|Buyer|Purchaser)",
    "carveout-market-price": r"(?:market |trading |stock |share )(?:price|volume)|price or trading volume|credit ratings?|ratings? (?:downgrade|outlook)",
    "carveout-projections": r"(?:projection|forecast|estimate|prediction|budget|guidance|expectation)s?\b",
    "carveout-war-fm": r"\bwar\b|hostilit|terroris|sabotage|military|natural disasters?|acts? of God|force majeure|earthquake|hurricane|weather|calamit",
    "prospects": r"\bprospects\b",
    "forward-looking": r"(?:would|could|will|is|are)(?:,[^,]{0,80},)? (?:reasonably )?(?:be )?(?:expected|likely) to|reasonably (?:be )?(?:expected|likely) to|would (?:have|be|result|prevent)",
    "ability-to-consummate": r"(?:prevent|impair|imped|delay|hinder|interfer)\w*[^.;]{0,200}(?:consummat|perform)|ability[^.;]{0,120}(?:consummat|perform)",
}

COVENANT_QUESTIONS = {
    "ordinary-course-pandemic-carveout": _PANDEMIC,
    "ordinary-course-past-practice": r"consistent with[^.;]{0,80}?(?:past|prior) practices?|(?:past|prior) practices?",
}


# ------------------------------------------------- questions asked outside the MAE definition

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "eighteen": 18, "twenty-four": 24}


def _number(s):
    m = re.search(r"\d+", s)
    if m:
        return int(m.group())
    return next((v for k, v in _NUM.items() if re.search(r"\b" + k + r"\b", s.lower())), None)


_DEAL = (r"Acquisition (?:Proposal|Transaction|Event|Agreement)|Takeover Proposal|Competing (?:Proposal|Transaction)|"
         r"Alternative (?:Proposal|Transaction|Acquisition)|Termination Fee|Break-?Up Fee|Superior Proposal|"
         r"Business Combination")
_TAIL = re.compile(
    r"(?:within|prior to the expiration of|during the|at any time (?:on or )?(?:prior to|before|within)|"
    r"(?:on or )?(?:prior to|before) the (?:date that is|\w+ anniversary)|on or before the date that is|within the) ?"
    r"(?:the )?((?:[a-z]+(?:-[a-z]+)?) ?\(\d+\)|\d+|[a-z]+(?:-[a-z]+)?)[- ](month|year)s?(?:[’'] ?| period)?"
    r"[^.;]{0,70}?(?:after|following|of|from)[^.;]{0,60}?terminat", re.I)
_TAIL_ANNIV = re.compile(r"(?:prior to|before|on or before|within) the (first|second)(?: \(\d\w\w\))? anniversary of"
                         r"[^.;]{0,60}terminat", re.I)


def tail_period(text):
    """The termination-fee tail: how long after termination a competing deal still triggers
    the fee. MAUD's categories; None when no such period is found."""
    seen = {}
    text = re.sub(r"\s+", " ", text)
    for m in _TAIL.finditer(text):
        # a look-back in the no-shop ("within the three month period preceding the date hereof")
        # is not a tail
        if re.search(r"preceding|prior to the date (?:hereof|of this Agreement)", m.group(0), re.I) \
                or not re.search(_DEAL, text[max(0, m.start() - 1200):m.end() + 600]):
            continue
        n = _number(m.group(1))
        if n:
            n *= 12 if m.group(2).lower() == "year" else 1
            seen[n] = seen.get(n, 0) + 1
    for m in _TAIL_ANNIV.finditer(text):
        if re.search(_DEAL, text[max(0, m.start() - 1200):m.end() + 600]):
            n = 12 if m.group(1).lower() == "first" else 24
            seen[n] = seen.get(n, 0) + 1
    if not seen:
        return None
    n = max(seen, key=lambda k: seen[k])            # first-seen wins a tie (dict order)
    return "within 12 months" if n == 12 else f"within {n} months" if n < 12 else "12 months or longer"


_ENTITLED = re.compile(
    r"(?:shall|will|would) be entitled(?:[^.;]{0,160}?\))?,?(?: in addition[^.;]{0,120}?,)? to (seek )?"
    r"|entitled to (seek )?(?:an injunction|specific|equitable)"
    r"|(?:may|right to) (seek) (?:an injunction|specific|equitable)")


def specific_performance(text):
    """Whether the parties are 'entitled to' specific performance or only 'entitled to seek'
    it, read from the first remedy sentence after the irreparable-harm recital."""
    for x in re.finditer(r"irreparabl[ey]", text):
        m = _ENTITLED.search(text[x.start():x.start() + 1500])
        if m:
            return ('"entitled to seek" specific performance' if any(m.groups())
                    else '"entitled to" specific performance')
    return None


_KNOW = re.compile(_Q[:-1] + r"](?:(?:the )?Company[’']s |Company |to the |to )?[Kk]nowledge"
                   r"(?: of the Company| of Company)?[\"”,]")
_CONSTRUCTIVE = (r"inquiry|enquiry|investigation|should (?:reasonably )?have (?:known|been)|"
                 r"would (?:reasonably )?(?:be expected to )?(?:have )?(?:know|obtain|discover|become)|"
                 r"reasonably (?:be )?expected to (?:know|have)|ought|constructive")


def knowledge_definition(text):
    """Actual or constructive knowledge, from the agreement's definition of 'Knowledge'."""
    best = None
    for m in _KNOW.finditer(text):
        d = text[m.start():m.start() + 700]
        if not re.search(r"means|shall mean|refers?|shall be deemed|will be deemed|or (?:words|phrases|any similar)|"
                         r"similar (?:phrase|term|import)", d[:260]):
            continue
        nxt = _NEXT_DEF.search(d, 60)
        d = d[:nxt.start()] if nxt else d
        constructive = re.search(_CONSTRUCTIVE, d, re.I) and not re.search(
            r"without (?:any )?(?:duty|obligation|independent|further)?[^.]{0,30}(?:inquiry|investigation)", d, re.I)
        best = "Constructive knowledge" if constructive else "Actual knowledge"
        if "Company" in m.group(0):
            break
    return best


def taken_as_whole(mae):
    return ('Applies to Target and subsidiaries "taken as a whole"'
            if re.search(r"taken as a whole|taken together", mae, re.I) else "No")


def exclusions_part(mae):
    """The exclusions half of the definition: what follows the first proviso."""
    m = re.search(r"\bprovided\b|\bexcept\b|\bexclud\w+|\bother than\b|\b(?:shall|will) not\b|\bin no event\b|"
                  r"\bnone of\b|\bHowever\b|\bno (?:such )?(?:Effects?|changes?|events?|facts?|circumstances?)\b",
                  mae)
    return mae[m.start():] if m else ""


def _terms_defined_with(text, rx):
    """Defined terms whose own definition matches `rx` ('"Pandemic Measures" means ...',
    '"Emergency" means any ... epidemic, pandemic ...')."""
    terms = set()
    for m in re.finditer(_Q + r"([A-Z][A-Za-z0-9\- ]{2,40})" + _Q + r"\)?,?\s+(?:" + _DEF_VERB + r")", text):
        nxt = _NEXT_DEF.search(text, m.end(), m.end() + 600)
        body = text[m.end():nxt.start() if nxt else m.end() + 600]
        if re.search(rx, m.group(1) + body, re.I):
            terms.add(m.group(1))
    for m in re.finditer(r"\(" + r"(?:the |collectively,? (?:the )?|an? )?" + _Q + r"([A-Z][A-Za-z0-9\- ]{2,40})" + _Q + r"\)", text):
        if re.search(rx, text[max(0, m.start() - 300):m.start()], re.I):
            terms.add(m.group(1))
    return {t for t in terms if not re.search(r"Material Adverse|Agreement|Laws?$|^Effects?$|^Person$|^Order$", t)}


def _has(rx, passage, terms=()):
    return bool(re.search(rx, passage, re.I)) or any(
        re.search(r"\b" + re.escape(t) + r"\b", passage) for t in terms)


def read(text):
    """Answers for one agreement: {question: True | False | None}. None means the passage the
    question is asked of was not found, so the agreement is left out of that question."""
    text = clean(text)
    out = {}
    mae = mae_definition(text)
    excl = exclusions_part(mae) if mae else ""
    terms = {_COVID: _terms_defined_with(text, _COVID), _PANDEMIC: _terms_defined_with(text, _PANDEMIC)}
    for q, rx in MAE_QUESTIONS.items():
        if mae is None:
            out[q] = None
        elif q in ("prospects", "forward-looking", "ability-to-consummate"):
            lead = mae[:len(mae) - len(excl)] if excl else mae
            out[q] = bool(re.search(rx, lead, re.I))
        else:
            out[q] = _has(rx, excl, terms.get(rx, ())) if excl else False
    aff, neg = interim_covenants(text)
    # "ordinary course of business" is often a defined term; its definition is part of the covenant
    oc_def = " ".join(text[m.end():m.end() + 700] for m in re.finditer(
        _Q + r"ordinary course(?: of business)?" + _Q + r"[^.]{0,80}?(?:" + _DEF_VERB + r"|will be construed|shall be construed|refers?)",
        text, re.I))
    out["ordinary-course-pandemic-carveout"] = None if aff is None else _has(_PANDEMIC, aff + " " + oc_def, terms[_PANDEMIC])
    out["ordinary-course-past-practice"] = None if aff is None else bool(
        re.search(COVENANT_QUESTIONS["ordinary-course-past-practice"], aff + " " + oc_def, re.I))
    out["negative-covenant-pandemic-carveout"] = None if neg is None else _has(_PANDEMIC, neg, terms[_PANDEMIC])
    out["taken-as-whole"] = taken_as_whole(mae) if mae else None
    out["tail-period"] = tail_period(text)
    out["specific-performance"] = specific_performance(text)
    out["knowledge-definition"] = knowledge_definition(text)
    out["_mae_chars"] = len(mae) if mae else 0
    out["_covenant_chars"] = len(aff) if aff else 0
    return out
