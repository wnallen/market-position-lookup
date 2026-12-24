#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Harvest EDGAR exhibit populations into manifests, through scripts/edgar_client.py.

Profiles (all set by the 2026-11-30 survey of EDGAR full-text search):
  dpa     EX-10 exhibits whose text contains "data processing addendum" or "data processing
          agreement", filed 2022-01-01 on.
  merger  EX-2 exhibits of 8-K filings whose text contains "Agreement and Plan of Merger",
          "Company Material Adverse Effect" and "Superior Proposal", filed 2022-01-01 on.
  tech    EX-10 exhibits found by the name of a technology agreement instead of by a data
          processing addendum: master subscription, software-as-a-service, cloud, hosting,
          platform, managed and technology services agreements, and master services agreements
          that speak of software as a service, service levels or uptime; filed 2022-01-01 on.
          The same title screen as `dpa`. An exhibit already in the dpa manifest (the same file,
          or the same agreement filed again) is marked `in_manifest` and is not counted twice.
  tech2   the same, by wider wording (licence and services, hosting and software licence
          agreements with service levels, master services agreements that speak of software,
          services agreements with service credits); exhibits in dpa or tech are not recounted.
  nda     exhibits (d) and (e) of tender-offer schedules (Schedule TO-T, Schedule 14D-9) whose
          text names a confidentiality or non-disclosure agreement, filed 2022-01-01 on: the
          confidentiality agreement the bidder and the target signed before the deal.
  private EX-2 exhibits of 8-K filings found by the name of a purchase agreement (stock, share,
          equity, membership interest, unit or asset purchase agreement) together with "Closing
          Date", filed 2022-01-01 on: acquisitions of private targets, divisions and assets, the
          deals where earn-outs, escrows, indemnity caps and R&W insurance arise. The frame names
          the kind of agreement only, never one of those terms. Left out, and said so: private
          targets bought by merger, agreements filed as EX-10, "securities purchase agreement"
          (mostly financings) and "purchase and sale agreement" (mostly real estate and oil and
          gas).

  licdist EX-10 exhibits found by the name of a licence or a distribution agreement, filed
          2022-01-01 on: the two CUAD contract families (licensing; distribution, reseller and
          franchise) that had no dated lens. Too many hits to download, so the listed EX-10
          hits of the licence queries are SAMPLED at random and only the sample is downloaded
          and screened by title; the distribution queries' hits are fewer and all are taken. An
          exhibit one of the technology manifests already lists is not taken.

  rega    material contracts of Regulation A offerings: exhibits of type EX1A-6 to Form 1-A
          filings, found by the name of a services, licence, distribution or supply agreement,
          filed 2022-01-01 on. Small issuers that are not reporting companies; the other profiles
          ask for EX-10 and never see these exhibits.
  fpi     material contracts of foreign private issuers: exhibits of type EX-4 to Form 20-F
          annual reports (where exhibit 4 is the material-contract slot), found by the same
          names, filed 2022-01-01 on. EX-4 on other forms is an instrument defining the rights
          of security holders, so only 20-F is searched.
          NOT HARVESTED: on 2026-12-24 the SEC answered 429 part-way through the downloads
          and the run stopped, as the client requires. There is no fpi manifest.
  baa     EX-10 exhibits whose text contains "business associate agreement", filed 2022-01-01
          on: agreements that carry or refer to HIPAA business associate terms. An exhibit one
          of the technology manifests already lists is marked `in_manifest`.
  aup     EX-10 exhibits whose text contains "acceptable use policy", filed 2022-01-01 on. The
          same marking of exhibits the technology manifests hold.

A full-text hit only says the phrase occurs somewhere in the exhibit, so nothing is counted
from the hit. Every exhibit is downloaded once (cached), reduced to text, titled from its own
first page, classified by that title, and fingerprinted so the same agreement filed twice
(by both parties, or again with a later report) is kept once.

    EDGAR_USER_AGENT="<name> <contact email>" python3 scripts/harvest_edgar.py dpa
    ... python3 scripts/harvest_edgar.py merger --end 2026-11-30

Writes data/edgar-<profile>-manifest.yaml. Access rules are the client's: declared
User-Agent, under 2 requests a second, each response cached, a 403 or 429 stops the run.
"""
import argparse
import collections
import datetime
import hashlib
import html
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edgar_client  # noqa: E402
from personal_data import strip_signature  # noqa: E402

START = "2022-01-01"
PROFILES = {
    # same_form_once: a form many filers sign (a custodian's order form) is one drafting
    "dpa": {"queries": ['"data processing addendum"', '"data processing agreement"'],
            "forms": None, "exhibit": "EX-10", "by_year": False, "same_form_once": True},
    # set 2026-12-02, before any hit was looked at; `also_in` names the manifest whose
    # exhibits must not be counted a second time
    "tech": {"queries": ['"master subscription agreement"', '"subscription services agreement"',
                         '"software subscription agreement"', '"software as a service agreement"',
                         '"SaaS agreement"', '"cloud services agreement"', '"cloud service agreement"',
                         '"hosting services agreement"', '"hosted services agreement"',
                         '"platform services agreement"', '"managed services agreement"',
                         '"technology services agreement"', '"software license and services agreement"',
                         '"master services agreement" "software as a service"',
                         '"master services agreement" "service level"',
                         '"master services agreement" "uptime"'],
             "forms": None, "exhibit": "EX-10", "by_year": False, "same_form_once": True,
             "also_in": ["dpa"]},
    # set 2026-12-02 after the first frame listed only 334 exhibits: wider wording, same rules
    "tech2": {"queries": ['"license and services agreement"', '"software services agreement"',
                          '"hosting agreement" "service level"',
                          '"software license agreement" "service level"',
                          '"subscription agreement" "software as a service"',
                          '"order form" "subscription term" "customer data"',
                          '"master services agreement" "software"',
                          '"master service agreement" "software"',
                          '"outsourcing agreement" "service levels"',
                          '"services agreement" "service credits"',
                          '"license agreement" "software as a service"',
                          '"master agreement" "cloud services"'],
              "forms": None, "exhibit": "EX-10", "by_year": False, "same_form_once": True,
              "also_in": ["dpa", "tech"]},
    "merger": {"queries": ['"Agreement and Plan of Merger" "Company Material Adverse Effect" '
                           '"Superior Proposal"'], "forms": "8-K", "exhibit": "EX-2",
               "by_year": True, "same_form_once": False},
    # set 2026-12-06 from hit counts alone, before any exhibit was opened
    "private": {"queries": ['"Stock Purchase Agreement" "Closing Date"',
                            '"Share Purchase Agreement" "Closing Date"',
                            '"Equity Purchase Agreement" "Closing Date"',
                            '"Membership Interest Purchase Agreement" "Closing Date"',
                            '"Unit Purchase Agreement" "Closing Date"',
                            '"Asset Purchase Agreement" "Closing Date"'],
                "forms": "8-K", "exhibit": "EX-2", "by_year": True, "same_form_once": False},
    # set 2026-12-20 from hit counts alone, before any exhibit was opened. `groups` gives each
    # query's side; `sample` exhibits are drawn from each side's listed EX-10 hits (seed fixed)
    "licdist": {"queries": ['"exclusive license agreement"', '"patent license agreement"',
                            '"software license agreement"', '"trademark license agreement"',
                            '"technology license agreement"', '"license and distribution agreement"',
                            '"exclusive distribution agreement"', '"distributor agreement"',
                            '"reseller agreement"', '"supply and distribution agreement"',
                            '"franchise agreement"'],
                "groups": ["licence"] * 6 + ["distribution"] * 5,
                # widened the same day, on the title screen's counts alone (no exhibit read): 400
                # distribution hits held only 46 distinct distribution-titled exhibits, so the
                # rest of that side's listing was downloaded too
                "sample": 400, "take_all": ["distribution"], "seed": 20261220, "not_in": ["dpa", "tech", "tech2"],
                "forms": None, "exhibit": "EX-10", "by_year": True, "same_form_once": True},
    # the four below were set 2026-12-24 from hit counts alone, before any exhibit was opened.
    # `exhibit` is matched as a prefix of the hit's file type ("EX1A-6 MAT CTRCT", "EX-4.12")
    "rega": {"queries": ['"master services agreement"', '"services agreement"', '"license agreement"',
                         '"distribution agreement"', '"supply agreement"'],
             "forms": "1-A", "exhibit": "EX1A-6", "by_year": False, "same_form_once": True},
    "fpi": {"queries": ['"master services agreement"', '"services agreement"', '"license agreement"',
                        '"distribution agreement"', '"supply agreement"'],
            "forms": "20-F", "exhibit": "EX-4", "by_year": False, "same_form_once": True},
    "baa": {"queries": ['"business associate agreement"'],
            "forms": None, "exhibit": "EX-10", "by_year": False, "same_form_once": True,
            "also_in": ["dpa", "tech", "tech2"]},
    "aup": {"queries": ['"acceptable use policy"'],
            "forms": None, "exhibit": "EX-10", "by_year": False, "same_form_once": True,
            "also_in": ["dpa", "tech", "tech2"]},
    # root form types are searched one at a time (the endpoint takes one list, but a hit's
    # schedule matters here); (d) is the bidder's exhibit letter, (e) the target's
    "nda": {"queries": ['"confidentiality agreement"', '"non-disclosure agreement"',
                        '"nondisclosure agreement"', '"confidential information" "standstill"'],
            "forms": ["SC TO-T", "SC 14D9"], "exhibit": r"EX-(?:99\.?)?\(?[DE][\).\d(]",
            "by_year": False, "same_form_once": False},
}

# ---------------------------------------------------------------- text from a filed exhibit

_BLOCK = re.compile(r"</?(?:p|div|tr|br|h[1-6]|li|table|center|title|hr)\b[^>]*>", re.I)
_CELL = re.compile(r"</t[dh]\s*>", re.I)
_TAG = re.compile(r"<[^>]+>")


def sub_tags(pattern, repl, s):
    """`pattern.sub(repl, s)` for a pattern that can only match text ending in `>`. Nothing after
    the last `>` can match, and leaving that tail out keeps a page of unclosed tags from being
    scanned to its end once per `<`."""
    cut = s.rfind(">") + 1
    return pattern.sub(repl, s[:cut]) + s[cut:]


def drop_elements(s, names):
    """`s` with each `<name ...> ... </name>` element replaced by a space, for the element names
    given. It does what the pattern `<(name|...)\\b.*?</\\1\\s*>` does and gives the same text, in one
    pass: the pattern scans to the end of the page from every opening tag that is never closed,
    so a page of unclosed `<script` tags took time quadratic in its length."""
    opener = re.compile(r"<(%s)\b" % "|".join(names), re.I)
    closers = {n: re.compile(r"</%s\s*>" % n, re.I) for n in names}
    out, kept, at, unclosed = [], 0, 0, set()
    while True:
        m = opener.search(s, at)
        if not m:
            break
        name = m.group(1).lower()
        end = None if name in unclosed else closers[name].search(s, m.end())
        if end is None:                       # no closing tag from here on: nor for any later opener
            unclosed.add(name)
            at = m.end()
            continue
        out += [s[kept:m.start()], " "]
        kept = at = end.end()
    out.append(s[kept:])
    return "".join(out)



def to_text(raw):
    """Plain text of an exhibit, one block element a line. Returns '' for PDFs and images."""
    if raw[:5] == b"%PDF-":
        return ""
    s = raw.decode("utf-8", "replace")
    if "<" in s[:4000] and re.search(r"<(html|body|div|p|font|table|document)\b", s[:20000], re.I):
        s = drop_elements(s, ("script", "style", "head"))
        s = s.replace("\r", " ").replace("\n", " ")
        s = _CELL.sub(" ", s)
        s = sub_tags(_TAG, "", sub_tags(_BLOCK, "\n", s))
        s = html.unescape(s)
    s = s.replace("\xa0", " ").replace("​", "")
    lines = [re.sub(r"[ \t\f\v]+", " ", ln).strip() for ln in s.split("\n")]
    return "\n".join(ln for ln in lines if ln)


# ------------------------------------------------------------------------------- the title

_SKIP = re.compile(
    r"^(exhibit\b|ex-\d|execution (version|copy)|confidential|strictly confidential|"
    r"certain (identified |confidential )?information|\[\*|\*\*\*|portions of this|"
    r"information (in|marked)|pursuant to|page \d|\d+$|table of contents|"
    r"\(?composite conformed|conformed copy|final( form| version)?$|privileged|"
    r"this exhibit|the registrant|omitted|redacted|cusip|dated?\b|by and (among|between)$|"
    r"among$|between$|and$|-+$|_+$|specific terms|\[?certain|schedules? (and|have)|"
    r"triple asterisks|in accordance with|note:|\(?the )", re.I)
_TITLE_WORD = re.compile(
    r"\b(agreement|addendum|amendment|terms|contract|order|statement of work|lease|plan of|"
    r"license|licence|indenture|deed|letter|schedule|sow|note|guarant|policy|charter|"
    r"memorandum|purchase|merger|supplement|exhibit [a-z]\b|annex|appendix|form)\b", re.I)


def title_of(text):
    """The agreement's own title: the first heading-like line(s) on the first page."""
    lines = text.split("\n")[:80]
    for i, ln in enumerate(lines):
        if len(ln) > 220 or _SKIP.match(ln) or not _TITLE_WORD.search(ln):
            continue
        letters = [c for c in ln if c.isalpha()]
        if not letters:
            continue
        upper = sum(c.isupper() for c in letters) / len(letters)
        words = ln.split()
        cap = sum(w[0].isupper() for w in words if w[0].isalpha()) / max(1, len(words))
        if upper > 0.7 or (cap > 0.6 and len(words) <= 22 and not ln.endswith((".", ";", ","))):
            title = ln
            # a title broken over lines ("MASTER SERVICES" / "AGREEMENT", "FORM OF" / "...")
            if i and len(lines[i - 1]) < 60 and not _SKIP.match(lines[i - 1]) \
                    and (len(ln.split()) <= 3 and lines[i - 1].isupper() or re.match(r"and\b", ln, re.I)):
                title = lines[i - 1] + " " + ln
            if re.search(r"\b(of|to|and|for)$", title, re.I) and i + 1 < len(lines) and len(lines[i + 1]) < 120:
                title = title + " " + lines[i + 1]
            return strip_signature(re.sub(r"\s+", " ", title).strip(" .:*")[:200]) or None
    for ln in lines[:60]:      # no heading-like line: the first short line that names an agreement
        if len(ln.split()) <= 14 and re.search(r"\bagreement\b|\border form\b|\bterms of service\b", ln, re.I) \
                and not _SKIP.match(ln) and not ln.endswith((".", ";", ",")):
            return re.sub(r"\s+", " ", ln).strip(" .:*")[:200]
    return None


# ------------------------------------------------------------------- classification by title

DPA_FAMILIES = [  # first match wins; order matters. A first screen by title, not a reading.
    ("amendment-only", r"^(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\w+-\w+|"
                       r"\d+(st|nd|rd|th)|amendment|addendum|omnibus amendment)\b.*\b(amendment|addendum)\b"
                       r"|^amendment\b|^addendum\b|\bamendment (no\.?|number|#) ?\d+"),
    ("services-and-software", r"\b(software|saas|software-as-a-service|cloud|hosting|hosted|platform|"
                            r"data processing|gpu|api)\b"),
    ("out-of-scope", r"\b(credit|loan|note purchase|indenture|securit(y|ies) (purchase|agreement)|"
                     r"merger|asset purchase|assets purchase|stock purchase|share purchase|equity purchase|"
                     r"purchase and sale|purchase plan|membership interest|contribution agreement|"
                     r"employment|employee matters|separation|severance|retention|consult(ing|ancy)|"
                     r"independent contractor|advisor|vesting|restricted stock|"
                     r"offer letter|lease|sublease|settlement|stockholder|shareholder|"
                     r"investor rights|registration rights|warrant|subscription agreement|"
                     r"underwriting|receivables|servicing agreement|trust agreement|"
                     r"business combination|incentive|award|indemnification agreement|"
                     r"tax (matters|receivable)|joint venture|limited liability company|"
                     r"partnership agreement|guarant|pledge|placement|account control|"
                     r"property management|asset management|intellectual property agreement)"),
    ("transition-services", r"\btransition(al)? services?\b|\breverse transition\b"),
    ("custody-payments", r"\b(program agreement|bank(ing)? services|card|merchant|payment|processing agreement|"
                         r"custod\w*|sponsor|origination|issuing|acquiring|brokerage|clearing|"
                         r"fund administration|transfer agen\w*|prime broker\w*|execution order form|"
                         r"validator)"),
    ("licence-collaboration-supply", r"\b(licen[sc]e|collaboration|supply|manufactur\w*|commercial(ization)?|"
                                     r"co-promotion|research|distribution|option|clinical (trial|study))\b"),
    ("services-and-software", r"\b(master services?|services? agreement|subscription|"
                            r"order|statement of work|sow|"
                            r"terms (of|and) (services?|use|conditions)|outsourcing|technology|data|"
                            r"managed services|professional services|support|maintenance|"
                            r"development|reseller|marketing|fulfillment|"
                            r"master \w+( \w+)? agreement|framework agreement|customer agreement|"
                            r"relationship agreement|service provider|cooperation agreement|"
                            r"umbrella agreement)\b"),
]


def dpa_family(title, text=""):
    if not title:
        return "untitled"
    for fam, rx in DPA_FAMILIES:
        if re.search(rx, title, re.I):
            return fam
    return "other"


_AMENDMENT = DPA_FAMILIES[0][1]


def baa_family(title, text=""):
    """The technology title screen, with one family before it: an exhibit that is itself a
    business associate agreement, as against an agreement that attaches or mentions one."""
    if title and re.search(r"\bbusiness associate\b", title, re.I) \
            and not (re.search(_AMENDMENT, title, re.I) and "amended and restated" not in title.lower()):
        return "business-associate-agreement"
    return dpa_family(title, text)


def licdist_family(title, text=""):
    """A first screen by title, on CUAD's own rule for its two families: a title that names a
    licence is licensing, one that names distribution, a reseller or a franchise is
    distribution. A title may name both."""
    if not title:
        return "untitled"
    t = title.lower()
    if re.search(_AMENDMENT, t) and "amended and restated" not in t:
        return "amendment-only"
    lic = bool(re.search(r"licen[sc]", t))
    dist = bool(re.search(r"distribut|reseller|franchise", t))
    if lic and dist:
        return "licence-and-distribution"
    if lic:
        return "licence"
    if dist:
        return "distribution"
    return "other"


def merger_family(title, text=""):
    fam = _merger_family(title) if title else "untitled"
    if fam in ("untitled", "other"):
        # a cover page the title rule cannot parse (a party's name set as a heading, a table
        # of contents first) still names the agreement near the top
        m = re.search(r"(amended and restated )?agreement and plan of merger", text[:6000], re.I)
        if m:
            return "merger-agreement"
    return fam


def _merger_family(title):
    t = title.lower()
    if re.search(r"\bamendment\b|\bwaiver\b|\bjoinder\b", t) \
            and not re.search(r"amended and restated agreement and plan of merger", t):
        return "amendment-only"
    if re.search(r"agreement and plan of merger|merger agreement|plan of merger|"
                 r"agreement and plan of (reorganization|share exchange)|"
                 r"merger and reorganization", t):
        return "merger-agreement"
    if re.search(r"arrangement agreement|scheme|implementation (agreement|deed)|"
                 r"transaction agreement|business combination agreement", t):
        return "other-acquisition-form"
    if re.search(r"purchase|contribution|separation|distribution|exchange", t):
        return "purchase-or-other"
    return "other"


def private_family(title, text=""):
    """A first screen by title: which kind of acquisition agreement is this exhibit?"""
    t = (title or "").lower()
    if not t or not re.search(r"purchase|merger|contribution|exchange|sale", t):
        # a cover page the title rule cannot parse still names the agreement near the top
        m = re.search(r"\b(stock|share|equity|securities|membership interests?|units?|asset)s? "
                      r"purchase agreement|agreement and plan of merger", text[:6000], re.I)
        if not m:
            return "untitled" if not t else "other"
        t = m.group(0).lower()
    if re.search(r"\bamendment\b|\bwaiver\b|\bjoinder\b|\bsupplement\b|\bside letter\b", t) \
            and not re.search(r"amended and restated", t):
        return "amendment-only"
    if re.search(r"merger", t):
        return "merger-agreement"
    if re.search(r"securities purchase", t):
        return "securities-purchase"        # an acquisition or a financing: the title cannot say
    if re.search(r"asset", t) and re.search(r"purchase|sale", t):
        return "asset-purchase"
    if re.search(r"(stock|share|equity|membership interests?|units?|interests?|quota)s?( and \w+)? "
                 r"(purchase|sale)|purchase (and sale )?of (the )?(stock|shares|equity|interests)|"
                 r"sale and purchase|transaction agreement", t):
        return "equity-purchase"
    if re.search(r"purchase", t):
        return "other-purchase"
    return "other"


_NDA_TITLE = re.compile(r"confidential|non-?\s?disclosure|\bnda\b|\bcda\b", re.I)
_NDA_BODY = re.compile(r"Evaluation Material|Confidential Information|Proprietary Information|"
                       r"Confidential Material|Review Material", re.I)


def nda_family(title, text=""):
    """A first screen, by title and opening page: is this exhibit the deal's confidentiality
    agreement itself? Many are letters with no title ('Dear ...: In connection with your
    consideration of a possible transaction ...'), so the opening text is read as well."""
    t = (title or "").lower()
    head = text[:5000]
    words = len(text.split())
    if re.search(r"clean[- ]team|common interest|joint defen[sc]e", t) \
            or re.search(r"clean team (confidentiality )?agreement", head[:1500], re.I):
        return "clean-team-or-common-interest"
    if re.search(r"\b(amendment|joinder|waiver|extension|supplement)\b", t) \
            and not re.search(r"amended and restated", t):
        return "amendment-only"
    if re.search(r"exclusivity|tender and support|support agreement|voting|merger|purchase|"
                 r"employment|offer letter|retention|severance|non-?competition|consulting|"
                 r"commitment|guarant|rollover|contribution|contingent value|license|licence|"
                 r"collaboration|supply|services|indemnif|stockholders?['’]? agreement", t) \
            and not _NDA_TITLE.search(t):
        return "other-deal-document"
    if _NDA_TITLE.search(t) and not re.search(r"invention|employee|proprietary information and", t):
        return "confidentiality-agreement"
    if not title or t.startswith(("re:", "dear", "ladies", "gentlemen")) or len(t) < 80:
        # a letter: it must set up confidentiality for a possible transaction near the top
        if words <= 15000 and _NDA_BODY.search(head) and re.search(
                r"possible|potential|proposed|contemplated", head, re.I) and re.search(
                r"transaction|business combination|acquisition|strategic", head, re.I) and re.search(
                r"confidential", head, re.I):
            return "confidentiality-agreement"
    # a title the rule could not parse (a clause heading, a signature-page footer): the body
    # decides, and the reader's own type call is the final word either way
    if words <= 12000 and len(_NDA_BODY.findall(text)) >= 8 and not re.search(
            r"exclusiv|commitment|guarant|employment|severance|contingent value|support agreement", t):
        return "confidentiality-agreement"
    return "other-deal-document"


# -------------------------------------------------------------------------------- harvest

SKETCH = 400


def sketch(text):
    """Bottom-k sketch of the document's 8-word shingles, for estimating overlap."""
    words = re.findall(r"[a-z]{2,}", text.lower())
    hashes = {hash_(" ".join(words[i:i + 8])) for i in range(0, max(1, len(words) - 7))}
    return sorted(hashes)[:SKETCH]


def hash_(s):
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")


def overlap(a, b):
    """Estimated Jaccard similarity of two documents from their sketches."""
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    union = sorted(sa | sb)[:SKETCH]
    return sum(1 for h in union if h in sa and h in sb) / len(union)


DUPLICATE, SAME_FORM = 0.85, 0.40
# the opening of a merger agreement that replaces an earlier one between the same parties
RESTATED = re.compile(r"amended and restated\s+(agreement and plan of merger|"
                      r"(stock|share|equity|securities|membership interests?|units?|asset)s? "
                      r"purchase agreement)", re.I)
REPAPERED = ("merger", "private")


def collect_hits(profile, end, cache):
    prof = PROFILES[profile]
    if prof["by_year"]:
        spans = []
        for y in range(int(START[:4]), int(end[:4]) + 1):
            spans.append((f"{y}-01-01", min(f"{y}-12-31", end)))
    else:
        spans = [(START, end)]
    seen, hits, totals = set(), [], {}
    groups = dict(zip(prof["queries"], prof.get("groups") or []))
    form_sets = prof["forms"] if isinstance(prof["forms"], list) else [prof["forms"]]
    wanted = re.compile(prof["exhibit"] if isinstance(prof["forms"], list)
                        else re.escape(prof["exhibit"]), re.I)
    for query in prof["queries"]:
        for forms in form_sets:
            for s, e in spans:
                for hit in edgar_client.search(query, forms, s, e, max_pages=100,
                                               cache_dir=cache):
                    key = s[:4] if prof["by_year"] else query.strip('"')
                    if prof["by_year"] and len(prof["queries"]) > 1:
                        key = f"{query} {s[:4]}"
                    if len(form_sets) > 1:
                        key = f"{key} [{forms}]"
                    totals[key] = hit["total"]
                    if hit["id"] in seen or not wanted.match(hit["file_type"]):
                        continue
                    seen.add(hit["id"])
                    if groups:
                        hit["group"] = groups[query]
                    hits.append(hit)
    return hits, totals


def harvest(profile, end, cache):
    hits, totals = collect_hits(profile, end, cache)
    hits.sort(key=lambda h: (h["filed"] or "", h["id"]))
    sampled = None
    if PROFILES[profile].get("sample"):
        import random
        here = os.path.dirname(os.path.abspath(__file__))
        taken = set()
        for other in PROFILES[profile]["not_in"]:
            with open(os.path.join(here, "..", "data", f"edgar-{other}-manifest.yaml")) as fh:
                taken |= {r["id"] for r in yaml.safe_load(fh)["exhibits"]}
        sampled = {"seed": PROFILES[profile]["seed"], "per_side": PROFILES[profile]["sample"],
                   "listed": {}, "already_in_a_technology_manifest": sum(h["id"] in taken for h in hits)}
        rng, pick = random.Random(PROFILES[profile]["seed"]), []
        for g in sorted(set(PROFILES[profile]["groups"])):
            pool = [h for h in hits if h["group"] == g and h["id"] not in taken]
            sampled["listed"][g] = len(pool)
            drawn = rng.sample(pool, min(PROFILES[profile]["sample"], len(pool)))
            if g in PROFILES[profile].get("take_all", []):
                drawn = pool
            sampled.setdefault("downloaded", {})[g] = len(drawn)
            pick += drawn
        listed_all, hits = len(hits), sorted(pick, key=lambda h: (h["filed"] or "", h["id"]))
    family = {"licdist": licdist_family, "dpa": dpa_family, "tech": dpa_family, "tech2": dpa_family, "merger": merger_family,
              "nda": nda_family, "private": private_family, "rega": dpa_family, "fpi": dpa_family,
              "baa": baa_family, "aup": dpa_family}[profile]
    rows, kept, by_id, unreadable = [], [], {}, 0
    # exhibits another manifest already holds: the same file is recognised by its id, the same
    # agreement filed again by its text
    earlier, earlier_ids = [], {}
    for other in PROFILES[profile].get("also_in", []):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                               f"edgar-{other}-manifest.yaml")) as fh:
            for r in yaml.safe_load(fh)["exhibits"]:
                if "in_manifest" in r:
                    continue
                earlier_ids[r["id"]] = r.get("duplicate_of", r["id"])
                if "duplicate_of" not in r:
                    t = to_text(edgar_client.get(r["url"], cache))
                    if t:
                        earlier.append((r["id"], sketch(t)))
    for n, hit in enumerate(hits, 1):
        cik = (hit["ciks"] or [None])[0]
        url = edgar_client.exhibit_url(cik, hit["id"])
        try:
            raw = edgar_client.get(url, cache)
        except Exception as err:  # a 404 on one exhibit must not lose the run
            print(f"  skip {hit['id']}: {err}", file=sys.stderr)
            unreadable += 1
            continue
        text = to_text(raw)
        title = title_of(text) if text else None
        row = {"id": hit["id"], **({"side": hit["group"]} if "group" in hit else {}), "cik": int(cik), "filer": re.sub(r"\s+\(CIK.*", "", hit["filer"]),
               "form": hit["form"], "exhibit": hit["file_type"], "filed": hit["filed"],
               "url": url, "sha1": hashlib.sha1(raw).hexdigest(), "words": len(text.split()),
               "title": title, "family": family(title, text) if text else "not-text"}
        # the same agreement filed again (by the other party, or with a later report) is kept
        # once; the same form signed by a different party is kept but tied to the first copy,
        # so a form many filers sign is one drafting, not many
        sk = sketch(text) if text else []
        if hit["id"] in earlier_ids:
            row["in_manifest"] = earlier_ids[hit["id"]]
        else:
            for other_id, other_sk in earlier:
                if overlap(sk, other_sk) >= DUPLICATE:
                    row["in_manifest"] = other_id
                    break
        if "in_manifest" in row:
            by_id[row["id"]] = row
            rows.append(row)
            continue
        best, best_id = 0.0, None
        for other_id, other_sk in kept:
            o = overlap(sk, other_sk)
            if o > best:
                best, best_id = o, other_id
        if best >= DUPLICATE:
            row["duplicate_of"] = best_id
        else:
            if best >= SAME_FORM:
                row["same_form_as"] = by_id[best_id].get("same_form_as", best_id)
                # a deal re-papered: the same filer's agreement, amended and restated. The
                # restated agreement is the deal's terms; the one it replaces stops counting
                if profile in REPAPERED and RESTATED.search(text[:3000]) \
                        and by_id[best_id]["cik"] == row["cik"]:
                    row["restates"] = best_id
                    by_id[best_id]["restated_by"] = row["id"]
            kept.append((row["id"], sk))
        by_id[row["id"]] = row
        rows.append(row)
        if n % 50 == 0:
            print(f"  {n}/{len(hits)}", file=sys.stderr)
    unique = [r for r in rows if "duplicate_of" not in r and "in_manifest" not in r]
    once = PROFILES[profile]["same_form_once"]
    distinct = [r for r in unique if not (once and "same_form_as" in r) and "restated_by" not in r]
    out = {
        "profile": profile,
        "queries": PROFILES[profile]["queries"],
        "forms": PROFILES[profile]["forms"],
        "exhibit_type": PROFILES[profile]["exhibit"],
        "filed_from": START, "filed_to": end,
        "harvested": datetime.date.today().isoformat(),
        "search_documents_total": totals,
        "exhibits_listed": len(hits) if sampled is None else listed_all,
        **({"sampled": sampled, "exhibits_sampled": len(hits)} if sampled else {}),
        "exhibits_unreadable": unreadable,
        "exhibits_unique": len(unique),
        **({"exhibits_already_in_manifest": {"+".join(PROFILES[profile]["also_in"]):
                                             sum(1 for r in rows if "in_manifest" in r)}}
           if PROFILES[profile].get("also_in") else {}),
        "same_form_as_an_earlier_exhibit": sum(1 for r in unique if "same_form_as" in r),
        **({"restated_by_a_later_exhibit": sum(1 for r in unique if "restated_by" in r)}
           if profile in REPAPERED else {}),
        "counted": ("distinct draftings: an exhibit sharing an earlier exhibit's form is not counted again"
                    if once else "unique agreements: each deal counts, whoever's form it follows; an "
                                 "agreement the same filer later amended and restated counts once, "
                                 "as restated"),
        "exhibits_counted": len(distinct),
        "thresholds": {"duplicate_of": DUPLICATE, "same_form_as": SAME_FORM,
                       "measure": f"estimated Jaccard overlap of 8-word shingles, bottom-{SKETCH} sketch"},
        "families": dict(collections.Counter(r["family"] for r in distinct).most_common()),
        "by_year": {y: dict(c.most_common()) for y, c in sorted(_by_year(distinct).items())},
        "exhibits": rows,
    }
    return out


def _by_year(rows):
    out = collections.defaultdict(collections.Counter)
    for r in rows:
        out[r["filed"][:4]][r["family"]] += 1
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("profile", choices=sorted(PROFILES))
    ap.add_argument("--end", default=datetime.date.today().isoformat(), help="YYYY-MM-DD")
    ap.add_argument("--cache", default=".edgar-cache")
    ap.add_argument("--out")
    args = ap.parse_args()
    out = harvest(args.profile, args.end, args.cache)
    path = args.out or f"data/edgar-{args.profile}-manifest.yaml"
    with open(path, "w") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{path}: {out['exhibits_listed']} listed, {out['exhibits_unique']} unique, "
          f"{out['exhibits_counted']} counted; {out['families']}")


if __name__ == "__main__":
    main()
