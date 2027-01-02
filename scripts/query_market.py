#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Query a market-index.yaml for the empirical market position on a contract provision.

Commands:
    list     [--index PATH]                       All indexed positions, grouped by corpus
    stats    [--index PATH]                       Corpora + index overview
    validate [--index PATH]                       Schema/integrity check (exit 1 on failure)
    query TERM [--stratum S] [--index PATH]       Full market read for one position
                                                  TERM = position id (nda-5, cuad-audit-rights)
                                                  or keyword(s); --posture ask|resist
    check TERM VALUE [--stratum S]                Is this number (or formulation) market?
                                                  e.g. check "renewal notice period" "45 days"
    brief --ask TERM[@S][=V] --resist TERM[@S]    Deal sheet: every issue on the table in one
                                                  ranked leverage read (--json | --md)
    compare TERM                                  Your book vs market (needs an estate join)

Position kinds:
    presence-nli  — ContractNLI-style: entailed / contradicted / silent
    presence      — CUAD-style: present / absent
    distribution  — numeric magnitudes parsed from gold spans (percentiles + parse coverage)

Hard gates (never soften downstream):
    - stratum n below 30            -> INSUFFICIENT: no prevalence, no read
    - distribution parse coverage
      below 50 percent              -> percentiles carry a mandatory NON-RANDOM MISSINGNESS caveat
"""
import argparse
import datetime
import json
import math
import os
import re
import sys
import unicodedata

import yaml

DEFAULT_INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "market-index.yaml")
DEFAULT_ALIASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "aliases.yaml")
DEFAULT_GAPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "coverage-gaps.yaml")
DEFAULT_VENDOR_VIEW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "vendor-view.yaml")
DEFAULT_PARTY_DIRECTION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "party-direction.yaml")
DEFAULT_SIGNED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "signed-agreements.yaml")
DEFAULT_VENDOR_CORPUS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "vendor-corpus.yaml")
DEFAULT_CONCEPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "concepts.yaml")
MIN_N = 30
MIN_DIST_N = 30
VALID_MEASUREMENTS = {"expert-annotated", "model-extracted", "pattern-read", "census", "declared",
                      "change-event"}
LOW_COVERAGE = 0.50
STALE_DAYS = 180


def tier(n):
    """The sample-size tier alone. The INSUFFICIENT gate reads this; what is PRINTED as
    confidence is confidence_of(), which also asks how the figure was checked."""
    if n < MIN_N:
        return "INSUFFICIENT"
    return "MODERATE" if n < 200 else "HIGH"


# How a figure was checked, from strongest to weakest. A large sample makes the interval
# narrow; it does not make the reading right. So a figure whose reader was never scored
# against expert labels is held to MODERATE whatever its n.
VALIDATION_LABELS = {
    "expert-annotated": "EXPERT-ANNOTATED — the labels are the corpus's own experts'.",
    "expert-benchmarked": ("EXPERT-BENCHMARKED — read by a model or a pattern, and that reader was scored "
                           "against expert labels on a corpus that has them (the caveat gives the rate)."),
    "model-agreement": ("MODEL AGREEMENT ONLY — not scored against expert labels. The check is a second model "
                        "reader: it shows the readers agree, not that they are right."),
    "unchecked": ("NO EXPERT CHECK — model-read and quote-audited; no accuracy rate is recorded for this "
                  "figure (the caveat says what was done)."),
    "declared": "DECLARED — counted from the contracts' own headings; a floor, not a reading.",
    "census": "CENSUS — your own executed book, counted exactly.",
}
UNANCHORED = ("model-agreement", "unchecked")      # grades that cap confidence at MODERATE
_EXPERT_CHECK_KEYS = {"false_yes", "false_no", "adjudicated", "expert_no_total", "expert_addressed_total",
                      "expert_minority_total", "located", "sensitivity", "specificity"}
# a screened reading whose recall was tested on fewer positives than this is a floor
MIN_RECALL_POSITIVES = 30
# ... and so is one whose measured recall is under this: the screen is known to lose too much
MIN_RECALL = 0.80


def validation_of(ix, p):
    """The validation grade of a position: a key of VALIDATION_LABELS."""
    m = measurement_of(ix, p)
    if m in ("expert-annotated", "declared", "census"):
        return m
    rc = p.get("reader_check") or {}
    kind = rc.get("kind")
    if kind == "second-reader":
        return "model-agreement"
    if kind or _EXPERT_CHECK_KEYS & set(rc):
        return "expert-benchmarked"
    return "unchecked"


# An expert benchmark anchors a figure only if the reader passed it. Under these rates the check
# exists and the reader did not meet it: agreement with the experts under the 90% pass rule the
# second readings use, or a measured sensitivity or specificity under MIN_RECALL.
MIN_EXPERT_AGREEMENT = 0.90


def failed_benchmark(ix, p):
    """Why an expert-benchmarked reading does not anchor its figure, or None. None too for any
    other validation grade: those are capped, or not, on their own terms."""
    if validation_of(ix, p) != "expert-benchmarked":
        return None
    rc = p.get("reader_check") or {}
    low = []
    a = rc.get("agreement")
    if isinstance(a, (int, float)) and a < MIN_EXPERT_AGREEMENT:
        low.append(f"agreement {a:.0%}")
    for key in ("sensitivity", "specificity"):
        v = rc.get(key)
        if isinstance(v, (int, float)) and v < MIN_RECALL:
            low.append(f"{key} {v:.0%}")
    return ", ".join(low) or None


CAP_NOTE = "HIGH by sample size, held to MODERATE: the reader was not checked against expert labels"


def confidence_of(ix, p, n):
    """(tier, note): the sample-size tier, held to MODERATE where the reading has no expert
    anchor or its reader fell short of the expert check; `note` says why, and is None where
    nothing was held down. INSUFFICIENT is never changed: the gate is about n alone."""
    t = tier(n)
    if t != "HIGH":
        return t, None
    if validation_of(ix, p) in UNANCHORED:
        return "MODERATE", CAP_NOTE
    low = failed_benchmark(ix, p)
    if low:
        return "MODERATE", ("HIGH by sample size, held to MODERATE: against expert labels the reader "
                            f"scored {low}")
    return t, None


def confidence_text(ix, p, n, inside):
    """The CONFIDENCE line: `inside` is what the brackets already say about n."""
    t, note = confidence_of(ix, p, n)
    return f"CONFIDENCE  {t} ({inside}{'; ' + note if note else ''})"


def print_validation(ix, p):
    low = failed_benchmark(ix, p)
    print(f"VALIDATION  {VALIDATION_LABELS[validation_of(ix, p)]}"
          + (f" THE READER FELL SHORT OF THAT CHECK ({low}): the figure is not anchored by it." if low else ""))


# Measurement kinds whose figures are FLOORS (a lower bound on presence), not estimates: a
# heading-declared rate counts only contracts that label the provision, so a high figure
# supports "standard" while a low figure supports nothing — least of all "uncommon".
FLOOR_KINDS = {"declared"}
# A second sort of floor: a keyword-SCREENED reading (only passages near a matched word were
# read, and an exhibit the screen did not match is absent unread) whose recall was tested on too
# few positives to say what the screen misses. See floor_kind().

FLOOR_READS = {
    ("ask", "floor-common"): (
        "AT LEAST COMMON — this is a FLOOR: at least this share of contracts carry the provision "
        "under its own heading, and more carry it under another. 'Commonly seen' is supported; "
        "'standard' is not established by this figure, and neither is 'unusual'."),
    ("ask", "floor-only"): (
        "FLOOR ONLY — a low declared rate is a lower bound, not evidence that the provision is "
        "uncommon: contracts often carry it under another heading. This figure supports no "
        "market claim either way. Lead with your reason; consult an expert-annotated lens "
        "(OTHER MEASUREMENT KINDS) if one exists."),
    ("resist", "floor-common"): (
        "AT LEAST COMMON — this is a FLOOR: the provision is at least commonly seen and may be "
        "standard. 'Unusual' or 'off-market' is not supported. Resist on deal-specific grounds."),
    ("resist", "floor-only"): (
        "FLOOR ONLY — a low declared rate does NOT show the provision is uncommon; it may sit "
        "under another heading in many contracts. Do not call it unusual or non-customary on "
        "this figure. Resist on deal-specific grounds only."),
}


SCREEN_FLOOR_READS = {
    ("ask", "floor-common"): (
        "AT LEAST COMMON — this is a FLOOR: the count comes from a keyword screen whose misses are "
        "unmeasured or large, so at least this share carry the provision and more may. 'Commonly seen' is "
        "supported; 'standard' is not established by this figure, and neither is 'unusual'."),
    ("ask", "floor-only"): (
        "FLOOR ONLY — a keyword screen found this share; agreements it did not match were counted "
        "absent without being read, and its recall is untested or low. A low figure is a lower bound, not "
        "evidence that the provision is uncommon. This figure supports no market claim either way. "
        "Lead with your reason."),
    ("resist", "floor-common"): (
        "AT LEAST COMMON — this is a FLOOR from a keyword screen: the provision is at least commonly "
        "seen and may be standard. 'Unusual' or 'off-market' is not supported. Resist on deal-specific "
        "grounds."),
    ("resist", "floor-only"): (
        "FLOOR ONLY — a keyword screen found this share and its misses are unmeasured or large; a low "
        "figure does NOT show the provision is uncommon. Do not call it unusual or non-customary on "
        "this figure. Resist on deal-specific grounds only."),
}


def _floor_reads(floor):
    return SCREEN_FLOOR_READS if floor == "screened" else FLOOR_READS


def negotiation_read(prev, contra_share=0.0, floor=False):
    """`floor` is falsy, True / "declared" (a heading-declared rate) or "screened"."""
    if floor and prev < 0.60:
        return _floor_reads(floor)[("ask", band_of(prev, True))]
    if prev >= 0.60:
        base = ("STANDARD ASK — present in a strong majority of market forms. May honestly be described "
                "to a counterparty as 'standard' or 'customary'. Insert/hold with confidence.")
    elif prev >= 0.25:
        base = ("COMMON, NOT UNIVERSAL — a substantial minority-to-half of market forms carry this. Frame "
                "as a reasonable request grounded in your context; do NOT claim it is 'market'.")
    else:
        base = ("GENUINE ASK — a minority position in the market. Frame as a reasoned proposal with an "
                "operational or protective justification; never appeal to market practice.")
    if contra_share >= 0.15:
        base += (" CAUTION: a material share of market drafts take the OPPOSITE position — expect an active "
                 "counter-formulation, not mere silence, and prepare fallback language.")
    return base


BAND_LINES = (0.25, 0.60)
BAND_ORDER = ["genuine-ask", "common-not-universal", "standard-ask"]
FLOOR_BANDS = ("floor-only", "floor-common")
DEFERRED_BAND = "deferred"
BAND_LABELS = {"floor-common": "At least common (floor)", "floor-only": "Floor only",
               DEFERRED_BAND: "No call (read the closer lens)",
               "standard-ask": "Standard", "common-not-universal": "Common, not universal",
               "genuine-ask": "Minority position"}


def band_edge_of(ci):
    """A Wilson interval that spans a framing line (25% / 60%) cannot tell the two bands
    apart: the point estimate picks one, but a counterparty testing the claim is entitled
    to the other. Returns the straddled line and the lower band, or None."""
    if not (isinstance(ci, (list, tuple)) and len(ci) == 2):
        return None
    for line, lower in zip(BAND_LINES, BAND_ORDER):
        if ci[0] < line <= ci[1]:
            return {"line": line, "lower_band": lower,
                    "upper_band": BAND_ORDER[BAND_ORDER.index(lower) + 1]}
    return None


def conservative_band(prev, ci, posture, floor=False):
    """The band to FRAME from: the point band, stepped to the side that concedes more
    whenever the interval spans a framing line — down for the party asking, up for the
    party resisting. Statistics still report the point estimate; only the words move."""
    if floor:
        # a floor never steps UP a band for the resisting side: only the lower bound is known
        return band_of(ci[0] if isinstance(ci, (list, tuple)) and len(ci) == 2 else prev, True)
    edge = band_edge_of(ci)
    if not edge:
        return band_of(prev)
    return edge["lower_band"] if posture == "ask" else edge["upper_band"]


def resist_read(prev, contra_share=0.0, floor=False):
    """Mirror of negotiation_read for the party RESISTING the provision."""
    if floor and prev < 0.60:
        return _floor_reads(floor)[("resist", band_of(prev, True))]
    if prev >= 0.60:
        base = ("UPHILL — present in a strong majority of market forms; the counterparty may "
                "honestly call it 'standard'. Striking it outright costs goodwill: narrow its scope "
                "or duration, or trade for it, rather than refuse.")
    elif prev >= 0.25:
        base = ("CONTESTABLE — a substantial minority-to-half of market forms carry this. Neither "
                "side owns 'market': their 'it's standard' is not supported, and neither is your "
                "'it's unusual'. Resist on deal-specific grounds and expect to trade.")
    else:
        base = ("STRONG GROUND — a minority position in the market. Their ask is a genuine ask, not "
                "market practice; an appeal to 'standard terms' is not supported by the data. "
                "Cheap to strike; make them justify it operationally.")
    if contra_share >= 0.15:
        base += (" NOTE: a material share of market drafts affirmatively take the OPPOSITE position "
                 "— there is real market language for your counter-formulation, not just silence.")
    return base


# The read when the interval spans a framing line and the words step off the point estimate's
# band (conservative_band). The plain read of the lower band would misstate the figure ("a
# substantial minority-to-half" beside 63%), and the plain read of the point band would license
# the very words the AVOID line forbids.
EDGE_READS = {
    ("ask", "common-not-universal"): (
        "COMMON, BUT 'STANDARD' IS NOT ESTABLISHED — the interval reaches below the 60% line, so a "
        "strong majority is not shown. Frame as a reasonable, commonly seen request grounded in your "
        "context; do NOT claim it is 'market', 'standard' or 'customary'."),
    ("ask", "genuine-ask"): (
        "ASK ON THE MERITS — the interval reaches below the 25% line, so this may be a minority "
        "position. Frame as a reasoned proposal with an operational or protective justification; "
        "do not appeal to market practice."),
    ("resist", "standard-ask"): (
        "UPHILL — the interval reaches the 60% line, so the counterparty's 'it's standard' cannot be "
        "ruled out. Do not call it unusual: narrow its scope or duration, or trade for it, rather "
        "than refuse."),
    ("resist", "common-not-universal"): (
        "CONTESTABLE — the interval reaches the 25% line, so a minority position is not established. "
        "Do not call it 'unusual' or 'off-market'. Resist on deal-specific grounds and expect to "
        "trade."),
}


def framed_read(prev, ci, contra, posture, floor=False):
    """The read for one side, from the same band as the leverage call and the SAY / AVOID
    lines, so that no output both licenses and forbids the word 'standard'."""
    plain = negotiation_read if posture == "ask" else resist_read
    cband = conservative_band(prev, ci, posture, floor)
    if cband == band_of(prev, floor):
        return plain(prev, contra, floor)
    if floor:
        return _floor_reads(floor)[(posture, cband)]
    # what the plain read appends when market drafts take the opposite position
    return EDGE_READS[(posture, cband)] + plain(prev, contra)[len(plain(prev)):]


# A position whose figure answers a wider or older question than the one usually asked
# names, in `read_defers_to`, the closer-fit lenses on the same concept: CUAD's 510 contracts
# are every contract type and mostly pre-2016 filings (and its "Cap On Liability" also counts
# pure damages exclusions); MAUD's COVID figure is 2020-21 deals. While one of the named
# lenses lands in another framing band, this position makes NO call: its figure is still
# reported, but the read, the leverage and the wording are withheld and the user is sent to
# the closer lens. A figure from the wider corpus would otherwise print "never appeal to
# market practice" beside a closer lens that reads "common", or the reverse.
DEFERRED_READS = {
    "ask": ("NO CALL FROM THIS LENS — a closer-fit lens on the same concept (a narrower "
            "contract type, a narrower definition or more recent agreements) lands in a "
            "different band. Take the market read and the wording from the lens that fits the "
            "deal; this figure supports neither 'standard' nor 'not market' on its own."),
    "resist": ("NO CALL FROM THIS LENS — a closer-fit lens on the same concept (a narrower "
               "contract type, a narrower definition or more recent agreements) lands in a "
               "different band. Take the market read and the wording from the lens that fits "
               "the deal; this figure supports neither 'unusual' nor 'standard' on its own."),
}

LEVERAGE = {("ask", "standard-ask"): "strong", ("ask", "common-not-universal"): "contested",
            ("ask", "genuine-ask"): "weak", ("resist", "standard-ask"): "weak",
            ("resist", "common-not-universal"): "contested", ("resist", "genuine-ask"): "strong",
            # floors: a lower bound cannot hand either side the word 'unusual'
            ("ask", "floor-common"): "contested", ("resist", "floor-common"): "contested",
            ("ask", "floor-only"): "none", ("resist", "floor-only"): "none",
            ("ask", DEFERRED_BAND): "none", ("resist", DEFERRED_BAND): "none"}

# Counterparty-facing language carries framing words only — never a percentage, an interval,
# or a corpus name (hard rule 4). Bracketed slots are for the deal-specific reason the user
# supplies; the data cannot supply it.
FRAMING = {
    ("ask", "standard-ask"): {
        "say": "This is a standard provision in agreements of this kind, and we would expect to see it here.",
        "avoid": "Quoting a figure or a study. 'Standard' is defensible; 'universal' or 'always' is not."},
    ("ask", "common-not-universal"): {
        "say": "This is a reasonable and commonly seen protection, and it matters in this deal because [deal-specific reason].",
        "avoid": "'Market', 'standard', or 'customary' — the data does not support those words here."},
    ("ask", "genuine-ask"): {
        "say": "We are asking for this because [operational or protective reason]. We recognise it is a specific request for this deal.",
        "avoid": "Any appeal to market practice. Lead with the reason; offer something for it."},
    ("resist", "standard-ask"): {
        "say": "We understand this is commonly included. Our concern is specific to this deal: [reason]. We could accept it with [narrower scope or shorter duration].",
        "avoid": "'Non-standard', 'unusual', or 'off-market' — the claim will not survive being tested."},
    ("resist", "common-not-universal"): {
        "say": "This is not something we see as a matter of course, and it does not fit this deal because [reason].",
        "avoid": "'Unusual' or 'off-market' (it is common enough to rebut), and accepting their 'it's standard' (it is not)."},
    ("resist", "genuine-ask"): {
        "say": "This is not a customary provision for agreements of this kind, and we do not see a deal-specific reason for it here.",
        "avoid": "'Nobody does this' — public corpora floor sophisticated practice, so absolutes can be rebutted."},
    ("ask", "floor-common"): {
        "say": "This is a commonly seen provision, and it matters in this deal because [deal-specific reason].",
        "avoid": "'Standard' or 'market' — the figure is a lower bound and does not establish either."},
    ("ask", "floor-only"): {
        "say": "We are asking for this because [operational or protective reason].",
        "avoid": "Any appeal to market practice in either direction — the data here cannot show how common this is."},
    ("resist", "floor-common"): {
        "say": "Our concern with this provision is specific to this deal: [reason]. We could accept it with [narrower scope or shorter duration].",
        "avoid": "'Unusual', 'non-standard' or 'off-market' — the provision is at least commonly seen."},
    ("resist", "floor-only"): {
        "say": "This provision does not fit this deal because [reason].",
        "avoid": "'Unusual' or 'not customary' — the data here cannot show that, and the claim may be rebutted."},
    ("ask", DEFERRED_BAND): {
        "say": "We are asking for this because [operational or protective reason].",
        "avoid": "Any appeal to market practice drawn from this figure, in either direction — take the wording from the closer-fit lens."},
    ("resist", DEFERRED_BAND): {
        "say": "This provision does not fit this deal because [reason].",
        "avoid": "'Unusual' or 'not customary' on this figure — a closer-fit lens reads differently; take the wording from it."},
}


def posture_block(prev, ci, contra, posture, conditional=False, floor=False, deferred=False):
    """Everything posture-dependent for one presence figure: the read, the leverage call,
    and counterparty-safe framing. All three use the conservative band. A
    deferred read (see DEFERRED_READS) makes no call at all."""
    if deferred:
        return {"read": DEFERRED_READS[posture], "leverage": LEVERAGE[(posture, DEFERRED_BAND)],
                "framing_band": DEFERRED_BAND, "framing": dict(FRAMING[(posture, DEFERRED_BAND)])}
    cband = conservative_band(prev, ci, posture, floor)
    f = dict(FRAMING[(posture, cband)])
    if conditional:
        f["say"] += (" [Conditional position: this describes agreements that already carry the "
                     "underlying provision — frame it that way.]")
    return {"read": framed_read(prev, ci, contra, posture, floor),
            "leverage": LEVERAGE[(posture, cband)], "framing_band": cband, "framing": f}


# libyaml's safe loader where PyYAML was built with it (about nine times faster on the bundled
# index), the pure-Python safe loader otherwise. Both build plain data only.
_SAFE_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _yaml_load(stream):
    return yaml.load(stream, Loader=_SAFE_LOADER)


MAX_NODES = 2_000_000      # values in a file once every alias is written out; the shipped index holds 108,000
MAX_DEPTH = 60             # no index, estate or playbook nests this deep


def bounded(doc, what="the file"):
    """`doc` as loaded, or an exit. A YAML file somebody else wrote can name one block many times
    over, and blocks of such names inside each other: twelve lines stand for billions of values,
    and anything that walks, prints or copies them then runs out of memory. The size is counted
    here as it would be written out, each block once (so in time linear in the file), and a file
    past any real one's size, nested past any real one's depth, or holding itself, is refused."""
    sizes = {}

    def size(node, depth):
        if not isinstance(node, (dict, list)):
            return 1
        k = id(node)
        if k in sizes:
            if sizes[k] is None:
                sys.exit(f"FATAL: {what} holds a block that contains itself; not read")
            return sizes[k]
        if depth > MAX_DEPTH:
            sys.exit(f"FATAL: {what} is nested too deeply to read")
        sizes[k] = None
        n = 1
        for v in (node.values() if isinstance(node, dict) else node):
            n += size(v, depth + 1)
            if n > MAX_NODES:
                sys.exit(f"FATAL: {what} is too large to read (its aliases stand for more than "
                         f"{MAX_NODES:,} values)")
        if isinstance(node, dict):
            n += len(node)
        sizes[k] = n
        return n
    size(doc, 0)
    return doc


class _Shown(dict):
    """For str.translate: a line break or a tab becomes a space, any other character that is not
    printable (a terminal's escape sequences, the marks that reorder text on screen, the Unicode
    tag characters nobody sees and a model reads) becomes a space if it is a kind of space and is
    dropped otherwise."""
    def __missing__(self, cp):
        ch = chr(cp)
        self[cp] = ch if ch.isprintable() else \
            " " if ch in "\n\r\t\v\f\x85" or unicodedata.category(ch)[0] == "Z" else ""
        return self[cp]


_SHOWN = _Shown()


def shown(s):
    """A string from a file, as it is safe to print: one line of printable characters."""
    return s if s.isprintable() else s.translate(_SHOWN)


def plain(doc):
    """`doc` with every string in it, keys included, made one printable line (see _Shown), in
    place. What an index or an estate says is printed to whoever, or whatever model, asked: text
    in a file a user was sent cannot start a line of its own or hide what it says. Call after
    bounded(): a block named many times is cleaned once."""
    seen = set()

    def clean(node):
        if isinstance(node, str):
            return shown(node)
        if not isinstance(node, (dict, list)) or id(node) in seen:
            return node
        seen.add(id(node))
        if isinstance(node, list):
            node[:] = [clean(v) for v in node]
        else:
            items = [(clean(k), clean(v)) for k, v in node.items()]
            node.clear()
            node.update(items)
        return node
    return clean(doc)


def load_index(path):
    if not os.path.exists(path):
        sys.exit(f"FATAL: index not found at {path}")
    try:
        with open(path) as f:
            ix = _yaml_load(f)
    except yaml.YAMLError as e:
        sys.exit(f"FATAL: index is not valid YAML: {str(e).splitlines()[0][:160]}")
    if not isinstance(ix, dict):
        sys.exit("FATAL: index is not a YAML mapping — not a market index")
    bounded(ix, "the index")
    for key in ("corpora", "positions") if "corpus" not in ix else ():
        if not isinstance(ix.get(key), dict):
            sys.exit(f"FATAL: index has no '{key}' mapping — not a market index "
                     "(run validate for details on a partial one)")
    # Legacy 1.0 adapter (single 'corpus' key, presence-nli positions)
    if ix.get("schema_version") == "1.0":
        c = ix.pop("corpus")
        cid = c.pop("id")
        c["strata_definitions"] = ix.pop("strata_definitions", {})
        ix["corpora"] = {cid: c}
        for p in ix["positions"].values():
            p.setdefault("corpus", cid)
            p.setdefault("kind", "presence-nli")
        ix["schema_version"] = "1.1"
    return ix


def staleness_flag(ix):
    try:
        built = datetime.date.fromisoformat(str(ix.get("built", "")))
    except ValueError:
        return "WARNING: index has no valid 'built' date."
    age = (datetime.date.today() - built).days
    if age > STALE_DAYS:
        return f"WARNING: index built {age} days ago (over {STALE_DAYS}); consider a rebuild."
    return ""


def record_staleness_flag(c):
    """Per-corpus record age (distinct from index build age): a corpus like vendor terms
    goes stale record-by-record — a fresh rebuild of year-old harvest records is still
    year-old data, so the build date alone would mask it."""
    oldest = c.get("oldest_record")
    if not oldest:
        return ""
    try:
        age = (datetime.date.today() - datetime.date.fromisoformat(str(oldest))).days
    except ValueError:
        return f"WARNING: corpus has malformed oldest_record date: {oldest!r}."
    if age > STALE_DAYS:
        return (f"RECORD STALENESS  oldest source record is from {oldest} ({age} days ago, "
                f"over {STALE_DAYS}); these documents change without notice — re-harvest "
                "before relying on record-level claims.")
    return ""


def is_census(ix, p):
    return bool(ix["corpora"].get(p.get("corpus", ""), {}).get("census"))


def measurement_of(ix, p):
    """The corpus's declared measurement kind (schema 1.2); 'unstated (pre-1.2 index)' for
    older indexes. Kinds answer 'what sort of number is this' — an expert reading, a model
    extraction, the user's own census, a heading-derived floor, a change event — and figures
    of different kinds are never comparable, whatever their concepts share."""
    return (ix["corpora"].get(p.get("corpus", ""), {}).get("measurement")
            or "unstated (pre-1.2 index)")


def fmt_val(v):
    return str(int(v)) if float(v) == int(v) else str(v)


def focal_line(s):
    """Frequency table of the recurring magnitudes. Negotiators anchor on focal numbers
    (30/60/90 days, 12/24/36 months); percentiles hide which numbers the market actually
    writes, and e.g. 'p50=90' undersells that 30 is the single most common value."""
    tv = s.get("top_values")
    n = s.get("n_parsed") or 0
    if not tv or not n:
        return ""
    parts = [f"{fmt_val(v)} {s['unit']} ×{k} ({k / n:.0%})" for v, k in tv]
    rest = n - sum(k for _, k in tv)
    if rest > 0:
        parts.append(f"other values ×{rest}")
    return "FOCAL VALUES  " + ", ".join(parts)


def prevalence_of(p, s):
    """(prevalence, wilson_ci, n, contra_share) for either presence kind; None for distribution."""
    if p["kind"] == "presence-nli":
        return (s.get("prevalence_entailed"), s.get("wilson95_entailed"), s["n"],
                s["contradicted"] / s["n"] if s["n"] else 0.0)
    if p["kind"] == "presence":
        return (s.get("prevalence"), s.get("wilson95"), s["n"], 0.0)
    return None


def wilson_ci(k, n, z=1.959964):
    """Wilson score interval — the same formula every builder uses, kept here so validate
    can recompute a stored interval from its counts."""
    if n == 0:
        return (0.0, 0.0)
    ph = k / n
    denom = 1 + z * z / n
    centre = (ph + z * z / (2 * n)) / denom
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


FIGURE_TOLERANCE = 0.00011   # builders round to four places


def _figure_errors(tag, k, n, prev, ci, need_ci=True):
    """A stored prevalence and interval must follow from the stored counts: the engine quotes
    the stored figure beside the counts, so a figure that contradicts them would be quoted
    as if the counts supported it."""
    errs = []
    if not (_is_num(k) and _is_num(n)) or n <= 0:
        return errs          # count problems are reported by the count checks
    if not _is_num(prev):
        errs.append(f"{tag}: prevalence is not a number ({prev!r})")
    elif abs(prev - k / n) > FIGURE_TOLERANCE:
        errs.append(f"{tag}: stored prevalence {prev} does not follow from its counts "
                    f"({k}/{n} = {k / n:.4f})")
    if not need_ci:
        return errs
    if not (isinstance(ci, list) and len(ci) == 2 and all(_is_num(v) for v in ci)
            and 0 <= ci[0] <= ci[1] <= 1):
        errs.append(f"{tag}: malformed CI: {ci}")
        return errs
    lo, hi = wilson_ci(k, n)
    if abs(ci[0] - lo) > FIGURE_TOLERANCE or abs(ci[1] - hi) > FIGURE_TOLERANCE:
        errs.append(f"{tag}: stored interval {ci} does not follow from its counts "
                    f"({k}/{n} gives [{lo:.4f}, {hi:.4f}])")
    return errs


def cmd_validate(ix):
    errors = []
    for key in ("schema_version", "corpora", "built", "positions"):
        if key not in ix:
            errors.append(f"missing top-level key: {key}")
    schema_12 = str(ix.get("schema_version", "")) >= "1.2"
    for cid, c in ix.get("corpora", {}).items():
        if not isinstance(c, dict):
            errors.append(f"corpus {cid}: not a mapping")
            continue
        if not isinstance(c.get("strata_definitions", {}), dict):
            errors.append(f"corpus {cid}: strata_definitions is not a mapping")
        for key in ("name", "citation", "license", "n_documents", "strata_definitions"):
            if key not in c:
                errors.append(f"corpus {cid}: missing {key}")
        if schema_12:
            m = c.get("measurement")
            if m not in VALID_MEASUREMENTS:
                errors.append(f"corpus {cid}: missing or invalid measurement kind ({m!r})")
            elif bool(c.get("census")) != (m == "census"):
                errors.append(f"corpus {cid}: census flag and measurement kind disagree")
    for pid, p in ix.get("positions", {}).items():
        if not isinstance(p, dict):
            errors.append(f"{pid}: not a mapping")
            continue
        corpus = ix.get("corpora", {}).get(p.get("corpus")) if isinstance(p.get("corpus"), str) else None
        if not isinstance(corpus, dict):
            errors.append(f"{pid}: unknown corpus {p.get('corpus')}")
            corpus = {}
        if not isinstance(p.get("short_description"), str):
            errors.append(f"{pid}: missing short_description")
        for o in p.get("read_defers_to") or []:
            op = ix.get("positions", {}).get(o)
            if not isinstance(op, dict) or o == pid:
                errors.append(f"{pid}: read_defers_to names no other position ({o!r})")
            elif "presence" not in str(p.get("kind")) or "presence" not in str(op.get("kind")):
                errors.append(f"{pid}: read_defers_to joins presence figures only ({o})")
        kind = p.get("kind")
        if kind not in ("presence-nli", "presence", "distribution", "categorical"):
            errors.append(f"{pid}: unknown kind {kind}")
            continue
        # validate is documented as the once-per-session precondition check, so it must catch
        # what would otherwise surface as a raw traceback from query/compare downstream.
        if not isinstance(p.get("strata"), dict) or not p["strata"]:
            errors.append(f"{pid}: no strata (query would fail on this position)")
            continue
        if "all" not in p["strata"]:
            errors.append(f"{pid}: no 'all' stratum (list and default query assume it)")
        for sname, s in p["strata"].items():
            tag = f"{pid}/{sname}"
            if not isinstance(s, dict):
                errors.append(f"{tag}: stratum is not a mapping")
                continue
            if kind == "categorical":
                counts = s.get("counts")
                if not (isinstance(counts, dict) and all(_is_num(v) for v in counts.values())
                        and _is_num(s.get("n"))):
                    errors.append(f"{tag}: categorical counts or n missing or not numeric")
                elif s["n"] != sum(counts.values()):
                    errors.append(f"{tag}: categorical count mismatch")
                continue
            if kind == "distribution":
                np_, npr = s.get("n_parsed", 0), s.get("n_present", 0)
                if not (_is_num(np_) and _is_num(npr)):
                    errors.append(f"{tag}: n_parsed or n_present is not a number")
                    continue
                if np_ > npr:
                    errors.append(f"{tag}: n_parsed exceeds n_present")
                vals = [s.get("p25"), s.get("p50"), s.get("p75")]
                extra = [s.get(k) for k in ("min", "max", "coverage") if s.get(k) is not None]
                if any(not _is_num(v) for v in extra + [v for v in vals if v is not None]):
                    errors.append(f"{tag}: a percentile, bound or coverage is not a number")
                elif np_ and (any(v is None for v in vals) or "unit" not in s):
                    errors.append(f"{tag}: parsed values but no percentiles or unit")
                elif all(v is not None for v in vals) and not vals[0] <= vals[1] <= vals[2]:
                    errors.append(f"{tag}: percentiles not monotone")
                continue
            n = s.get("n", 0)
            if kind == "presence-nli":
                parts = [s.get(k, 0) for k in ("entailed", "contradicted", "silent")]
            else:
                parts = [s.get(k, 0) for k in ("present", "absent")]
            if not (_is_num(n) and all(_is_num(v) for v in parts)):
                errors.append(f"{tag}: a count is not a number")
                continue
            if n != sum(parts):
                errors.append(f"{tag}: count mismatch")
                continue
            if kind == "presence-nli":
                errors += _figure_errors(tag, parts[0], n, s.get("prevalence_entailed"),
                                         s.get("wilson95_entailed"))
                if "prevalence_addressed" in s or "wilson95_addressed" in s:
                    errors += _figure_errors(f"{tag} (addressed)", parts[0] + parts[1], n,
                                             s.get("prevalence_addressed"),
                                             s.get("wilson95_addressed"))
            else:
                # census fragments carry no CI by design
                errors += _figure_errors(tag, parts[0], n, s.get("prevalence"),
                                         s.get("wilson95"), need_ci=not corpus.get("census"))
            for key in ("reader_adjusted", "reader_adjusted_entailed", "reader_adjusted_addressed"):
                ra = s.get(key)
                if ra is None:
                    continue
                iv = ra.get("interval95") if isinstance(ra, dict) else None
                if not (isinstance(iv, list) and len(iv) == 2 and all(_is_num(v) for v in iv)
                        and _is_num(ra.get("estimate")) and 0 <= iv[0] <= ra["estimate"] <= iv[1] <= 1):
                    errors.append(f"{tag}: {key} must be an estimate inside its interval95, within 0-1")
    if errors:
        print("VALIDATION FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"VALIDATION OK: {len(ix['positions'])} positions across {len(ix['corpora'])} corpora "
          f"({', '.join(ix['corpora'])}), built {ix['built']}")
    if not schema_12:
        print("NOTE: pre-1.2 index — corpora declare no measurement kinds; every figure "
              "will display as measurement-unstated. Rebuild with the current builders.")
    # A census corpus is exempt by design from the Wilson-CI requirement and the n>=30 gate
    # (correct for the user's own estate, which is a census rather than a sample). Because that
    # exemption is driven by a flag inside the index file, name the corpora it applies to so an
    # unexpected census flag in a supplied index is visible rather than silent.
    census = [cid for cid, c in ix["corpora"].items() if c.get("census")]
    if census:
        print(f"NOTE: census-mode corpora (no CI, no n-gate, never a market proxy): "
              f"{', '.join(census)}. Expected only for your own estate data.")
    dangling = [pid for pid in load_aliases() if pid not in ix["positions"]]
    if dangling:
        print(f"NOTE: {len(dangling)} alias entries target positions absent from this index "
              f"(ignored at query time; expected for user-supplied indexes): "
              f"{', '.join(sorted(dangling)[:5])}{'...' if len(dangling) > 5 else ''}")
    c_dangling = sorted({pid for pids in load_concepts().values() if isinstance(pids, list)
                         for pid in pids if pid not in ix["positions"]})
    if c_dangling:
        print(f"NOTE: {len(c_dangling)} concept-map entries reference positions absent from "
              f"this index (ignored at query time): "
              f"{', '.join(c_dangling[:5])}{'...' if len(c_dangling) > 5 else ''}")
    g_dangling = sorted({r for g in load_gaps() if isinstance(g, dict)
                         for r in (g.get("related") or []) if r not in ix["positions"]})
    if g_dangling:
        print(f"NOTE: {len(g_dangling)} known-gap pointers reference positions absent from "
              f"this index (dropped at query time): "
              f"{', '.join(g_dangling[:5])}{'...' if len(g_dangling) > 5 else ''}")
    for cid, c in ix["corpora"].items():
        rs = record_staleness_flag(c)
        if rs:
            print(f"{cid}: {rs}")
    w = staleness_flag(ix)
    if w:
        print(w)
    return 0


def cmd_list(ix):
    by_corpus = {}
    for pid, p in ix["positions"].items():
        by_corpus.setdefault(p["corpus"], []).append((pid, p))
    for cid, items in by_corpus.items():
        c = ix["corpora"][cid]
        print(f"\n# {c['name']} — {c['n_documents']} docs ({c.get('contract_type','')}), "
              f"measurement: {c.get('measurement', 'unstated')}")
        pres = [(pid, p) for pid, p in items if p["kind"] in ("presence", "presence-nli")]
        dist = [(pid, p) for pid, p in items if p["kind"] == "distribution"]
        cats = [(pid, p) for pid, p in items if p["kind"] == "categorical"]
        for pid, p in sorted(pres, key=lambda kv: -(prevalence_of(kv[1], kv[1]["strata"]["all"])[0] or 0)):
            prev, ci, n, _ = prevalence_of(p, p["strata"]["all"])
            if is_census(ix, p):
                # census strata carry no CI by design; they are also never a market figure
                print(f"{pid:42s} {p['short_description']:44s} {prev:6.1%} (CENSUS, your book) n={n}")
            elif tier(n) == "INSUFFICIENT":
                # the insufficiency gate applies to the coverage table too — an ungated
                # percentage here is quotable without ever hitting query's INSUFFICIENT stop
                print(f"{pid:42s} {p['short_description']:44s} INSUFFICIENT (n={n} below {MIN_N})")
            elif is_floor(ix, p):
                # a figure copied from this table must carry its qualifier
                print(f"{pid:42s} {p['short_description']:44s} {prev:6.1%} (FLOOR, {floor_kind(ix, p)}) n={n}")
            else:
                print(f"{pid:42s} {p['short_description']:44s} {prev:6.1%} [{ci[0]:.1%}-{ci[1]:.1%}] n={n}")
        for pid, p in dist:
            a = p["strata"]["all"]
            if not a["n_parsed"]:
                print(f"{pid:42s} {p['short_description']:44s} (no parseable values yet)")
            elif not is_census(ix, p) and a["n_parsed"] < MIN_DIST_N:
                print(f"{pid:42s} {p['short_description']:44s} INSUFFICIENT "
                      f"(parsed n={a['n_parsed']} below {MIN_DIST_N})")
            else:
                print(f"{pid:42s} {p['short_description']:44s} p50={a['p50']} {a['unit']} "
                      f"(cov {a['coverage']:.0%}, {a['n_parsed']}/{a['n_present']})"
                      if a.get("coverage") is not None else
                      f"{pid:42s} {p['short_description']:44s} p50={a['p50']} {a['unit']} "
                      f"({a['n_parsed']}/{a['n_present']}, CENSUS)")
        for pid, p in cats:
            a = p["strata"]["all"]
            top = sorted(a["counts"].items(), key=lambda kv: -kv[1])[:3]
            summary = ", ".join(f"{k} {v}" for k, v in top)
            gate = f" INSUFFICIENT (n below {MIN_N})" if a["n"] < MIN_N else ""
            print(f"{pid:42s} {p['short_description']:44s} n={a['n']}: {summary}{gate}")
    return 0


def cmd_stats(ix):
    print(f"Index built {ix['built']}, schema {ix['schema_version']}, "
          f"{len(ix['positions'])} positions.")
    for cid, c in ix["corpora"].items():
        print(f"\nCorpus {cid}: {c['name']} — {c['n_documents']} docs, "
              f"type: {c.get('contract_type','')}, "
              f"measurement: {c.get('measurement', 'unstated')}, license: {c['license']}")
        print(f"  Citation: {c['citation']}")
        print("  Strata:")
        for sname, sdef in c["strata_definitions"].items():
            print(f"    {sname:24s} {sdef}")
        for note in c.get("calibration_notes", []):
            print(f"  CALIBRATION: {note}")
    w = staleness_flag(ix)
    if w:
        print(w)
    return 0


def load_aliases():
    """Retrieval vocabulary (data/aliases.yaml): lawyer phrasings mapped to position ids.

    A vocabulary miss otherwise reports as out-of-corpus, which reads as an honest refusal
    but is actually a retrieval failure. Aliases affect resolution only, never statistics.
    """
    try:
        with open(DEFAULT_ALIASES) as f:
            return (_yaml_load(f) or {}).get("aliases", {}) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _alias_hit(t, alias):
    a = str(alias).lower().strip()
    if not a:
        return False
    return (t == a
            or re.search(rf"\b{re.escape(a)}\b", t) is not None
            or re.search(rf"\b{re.escape(t)}\b", a) is not None)


def load_concepts():
    try:
        with open(DEFAULT_CONCEPTS) as f:
            return (_yaml_load(f) or {}).get("concepts", {}) or {}
    except (OSError, yaml.YAMLError):
        return {}


def concept_siblings(ix, pid):
    """Other lenses on the same concept (data/concepts.yaml), census positions excluded —
    the user's own book is never listed as a market lens."""
    sibs = []
    for pids in load_concepts().values():
        if isinstance(pids, list) and pid in pids:
            for o in pids:
                if (o != pid and o not in sibs and o in ix["positions"]
                        and not is_census(ix, ix["positions"][o])):
                    sibs.append(o)
    return sibs


def sibling_summary(ix, opid):
    """Gated one-line stats for a sibling lens ('all' stratum). The insufficiency gate
    applies here exactly as in a direct query — a cross-reference is not a side door to
    an ungated figure."""
    p = ix["positions"][opid]
    s = p["strata"].get("all")
    out = {"position": opid, "corpus": ix["corpora"][p["corpus"]]["name"], "kind": p["kind"],
           "measurement": measurement_of(ix, p)}
    if s is None:
        out.update({"gate": "NO_ALL_STRATUM", "summary": "no 'all' stratum"})
        return out
    if p["kind"] in ("presence", "presence-nli"):
        prev, ci, n, _ = prevalence_of(p, s)
        if tier(n) == "INSUFFICIENT":
            out.update({"gate": "INSUFFICIENT", "n": n, "summary": f"INSUFFICIENT (n={n})"})
        else:
            out.update({"gate": "OK", "n": n, "prevalence": prev, "wilson95": ci,
                        "band": band_of(prev, is_floor(ix, p)),
                        "summary": (floor_figure(ix, p, prev, n)
                                    if is_floor(ix, p) else f"{prev:.1%} present (n={n})")})
    elif p["kind"] == "distribution":
        if s.get("n_parsed", 0) < MIN_DIST_N:
            out.update({"gate": "INSUFFICIENT", "n_parsed": s.get("n_parsed", 0),
                        "summary": f"INSUFFICIENT (parsed n={s.get('n_parsed', 0)})"})
        else:
            out.update({"gate": "OK", "n_parsed": s["n_parsed"], "p50": s["p50"],
                        "unit": s["unit"],
                        "summary": f"p50={s['p50']} {s['unit']} (parsed n={s['n_parsed']})"})
    else:
        n = s.get("n", 0)
        if n < MIN_N or not s.get("counts"):
            out.update({"gate": "INSUFFICIENT", "n": n, "summary": f"INSUFFICIENT (n={n})"})
        else:
            k, v = max(s["counts"].items(), key=lambda kv: kv[1])
            out.update({"gate": "OK", "n": n, "modal": k,
                        "summary": f"modal '{k}' {v}/{n}"})
    return out


def _kind_class(p):
    return "presence" if p["kind"] in ("presence", "presence-nli") else p["kind"]


def read_deferred_to(ix, pid, p, s):
    """The closer-fit lenses this presence figure defers to, when the position names any
    (`read_defers_to`) and one of them, gated OK, lands in another framing band than this
    stratum does: every named lens that passes its gate, so the user sees them together.
    Empty when the lenses agree: then the figure makes its own call."""
    names = p.get("read_defers_to") or []
    if not names or not s or _kind_class(p) != "presence" or is_census(ix, p) or is_floor(ix, p):
        return []
    prev, _ci, n, _ = prevalence_of(p, s)
    if tier(n) == "INSUFFICIENT":
        return []
    out, differs = [], False
    for o in names:
        op = ix["positions"].get(o)
        if not op or _kind_class(op) != "presence" or is_floor(ix, op):
            continue
        d = sibling_summary(ix, o)
        if d["gate"] == "OK":
            out.append(o)
            differs = differs or d["band"] != band_of(prev)
    return out if differs else []


def lens_divergence(ix, pid, p, s):
    """Sibling lenses (data/concepts.yaml) whose gated 'all' figure makes a DIFFERENT CALL
    from this stratum's: another framing band for a presence figure, another median for a
    magnitude in the same unit, another modal formulation for a breakdown in the same
    vocabulary. A sibling listed at the foot of the output is easy to miss, and when it
    lands in another band the wording the user takes to the table depends on which lens
    they happened to hit. This names the other lens; it never merges the two figures.
    Floors and census positions make no call and are left out on both sides; a sibling
    whose own read is deferred makes none either and is left out as the OTHER lens."""
    if is_census(ix, p) or is_floor(ix, p) or not s:
        return []
    kc = _kind_class(p)
    if kc == "presence":
        prev, _ci, n, _ = prevalence_of(p, s)
        if tier(n) == "INSUFFICIENT":
            return []
        own, own_label = band_of(prev), BAND_LABELS[band_of(prev)]
        if read_deferred_to(ix, pid, p, s):
            own_label = BAND_LABELS[DEFERRED_BAND]   # the figure sits in a band; the lens makes no call
    elif kc == "distribution":
        if s.get("n_parsed", 0) < MIN_DIST_N:
            return []
        own, own_label = s["p50"], f"median {fmt_val(s['p50'])} {s['unit']}"
    else:
        if s.get("n", 0) < MIN_N or not s.get("counts"):
            return []
        own = max(s["counts"].items(), key=lambda kv: kv[1])[0]
        own_label = f"modal '{own}'"
    out = []
    for o in concept_siblings(ix, pid):
        op = ix["positions"][o]
        if _kind_class(op) != kc or is_floor(ix, op):
            continue
        d = sibling_summary(ix, o)
        if d["gate"] != "OK":
            continue
        if read_deferred_to(ix, o, op, op["strata"].get("all")):
            continue  # that lens makes no call of its own: it defers (often to this one)
        if kc == "presence":
            other, other_label = d["band"], BAND_LABELS[d["band"]]
        elif kc == "distribution":
            if d["unit"] != s["unit"]:
                continue
            other, other_label = d["p50"], f"median {fmt_val(d['p50'])} {d['unit']}"
        else:
            other, other_label = d["modal"], f"modal '{d['modal']}'"
            theirs = op["strata"]["all"].get("counts", {})
            if other not in s["counts"] or own not in theirs:
                continue  # two taxonomies, not two answers to one question
        if other != own:
            out.append({"position": o, "corpus": d["corpus"], "measurement": d["measurement"],
                        "summary": d["summary"], "this_lens": own_label,
                        "other_lens": other_label})
    return out


LENS_DIVERGENCE_NOTE = ("Different documents, measured their own way: neither figure is a second "
                        "estimate of the other. Decide which lens fits the deal, and say which, "
                        "before using either one's wording.")


def _other_call(d):
    """The sibling's figure and, for a presence figure, the band it lands in (a median or
    a modal formulation is already the whole call)."""
    return d["summary"] if d["other_lens"] in d["summary"] or d["other_lens"].startswith(
        "median") else f"{d['summary']} — {d['other_lens']}"


def _deferred_line(ix, o):
    d = sibling_summary(ix, o)
    cond = (", of documents with the underlying provision"
            if ix["positions"][o]["strata"]["all"].get("not_applicable") else "")
    return (f"{o} [{d['corpus']}, {d['measurement']}]: {d['summary']}{cond} — "
            f"{BAND_LABELS[d['band']]}")


def print_lens_divergence(ix, pid, p, s):
    for d in lens_divergence(ix, pid, p, s):
        print(f"LENS DIVERGENCE  {d['position']} [{d['corpus']}, {d['measurement']}] makes a "
              f"different call: {_other_call(d)}, where this lens reads {d['this_lens']}. "
              f"{LENS_DIVERGENCE_NOTE}")


def print_cross_corpus(ix, pid):
    """Sibling lenses on the same concept, grouped by measurement kind. Same-kind lenses
    still differ by corpus and drafting context; a different-kind lens is a different SORT
    of number (expert reading vs model extraction vs declared floor vs change event) and is
    named separately so it is never read as a second estimate of the same quantity."""
    sibs = concept_siblings(ix, pid)
    if not sibs:
        return
    own = measurement_of(ix, ix["positions"][pid])
    same = [o for o in sibs if measurement_of(ix, ix["positions"][o]) == own]
    other = [o for o in sibs if o not in same]
    if same:
        print("CROSS-CORPUS  same concept through other lenses (corpora and drafting contexts "
              "differ — figures are NOT directly comparable):")
        for o in same:
            d = sibling_summary(ix, o)
            print(f"  {o} [{d['corpus']}, {d['measurement']}]: {d['summary']}")
    if other:
        print("OTHER MEASUREMENT KINDS  the same concept is also measured by a different "
              "method — a different sort of number, never a second estimate of this one; "
              "name the method whenever quoting:")
        for o in other:
            d = sibling_summary(ix, o)
            print(f"  {o} [{d['corpus']}, {d['measurement']}]: {d['summary']}")


def _norm(text):
    """Lower-case, hyphens and slashes read as spaces: 'as-is' and 'as is' are one phrase."""
    return re.sub(r"\s+", " ", re.sub(r"[-/_]", " ", str(text).lower())).strip()


def _phrase_in(phrase, text):
    """Whole-word containment (a trailing plural allowed). Plain substring matching sent
    'venue' to reVENUE sharing and 'overage' to SLA cOVERAGE."""
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?:s|es)?(?![a-z0-9])", text) is not None


def load_gaps():
    """Known coverage gaps (data/coverage-gaps.yaml): provisions lawyers ask about that no
    bundled corpus measures. Resolution only — a gap never carries a figure."""
    try:
        with open(DEFAULT_GAPS) as f:
            return (_yaml_load(f) or {}).get("gaps", []) or []
    except (OSError, yaml.YAMLError):
        return []


def known_gap(ix, term):
    """The curated gap a term names, or None. A gap answers 'the index knows this provision
    and has no figure for it', which a bare NO MATCH cannot tell apart from a typo. Related
    positions absent from the loaded index are dropped. `span` is the length of the longest
    gap phrase found in the term: resolve() weighs it against what the aliases matched."""
    t = _norm(term)
    if not t:
        return None
    best = None
    for g in load_gaps():
        if not isinstance(g, dict):
            continue
        spans = [len(ph) for ph in (_norm(x) for x in (g.get("phrases") or []))
                 if ph and (t == ph or _phrase_in(ph, t))]
        if spans and (best is None or max(spans) > best["span"]):
            best = {"id": g.get("id"), "title": g.get("title"), "why": g.get("why"),
                    "related": [r for r in (g.get("related") or []) if r in ix["positions"]],
                    "related_note": g.get("related_note"), "span": max(spans)}
    return best


def gaps_nearby(term):
    """Gaps one of whose phrases contains the whole term ('force majeure' inside 'force majeure
    events'): the term reached positions, and the index also knows it does not measure a
    narrower question under the same words. Named beside an AMBIGUOUS list, never a figure."""
    t = _norm(term)
    out = []
    for g in load_gaps():
        if isinstance(g, dict) and len(t) >= 4 and any(
                _phrase_in(t, _norm(ph)) for ph in (g.get("phrases") or [])):
            out.append({"id": g.get("id"), "title": g.get("title")})
    return out


def cmd_gaps(ix, as_json=False):
    """What the index knows it does not measure — the other half of `list`."""
    gaps = [g for g in load_gaps() if isinstance(g, dict)]
    rows = [{"id": g.get("id"), "title": g.get("title"), "why": g.get("why"),
             "phrases": list(g.get("phrases") or []),
             "related": [r for r in (g.get("related") or []) if r in ix["positions"]],
             "related_note": g.get("related_note")} for g in gaps]
    if as_json:
        emit_json({"command": "gaps", "gaps": rows})
        return 0
    print(f"KNOWN GAPS  {len(rows)} provisions the index does not measure. A query naming one "
          "returns KNOWN GAP and no figure.")
    for r in rows:
        print(f"\n{r['id']}: {r['title']}")
        print(f"  asked as: {', '.join(str(x) for x in r['phrases'][:6])}"
              f"{', ...' if len(r['phrases']) > 6 else ''}")
        if r["why"]:
            print(f"  why: {r['why']}")
        if r["related"]:
            print(f"  nearest (measuring something different): {', '.join(r['related'])}")
    return 0


def gap_payload(gap):
    """The gap as it travels in a JSON payload (the match span is internal)."""
    return {k: v for k, v in gap.items() if k != "span" and v}


def print_gap(ix, term, gap):
    print(f"KNOWN GAP: '{term}' names a provision the index does not measure — {gap['title']}.")
    if gap.get("why"):
        print(f"WHY  {gap['why']}")
    if gap.get("related"):
        print("NEAREST  (these measure something DIFFERENT — pointers for a second query, not an answer):")
        for pid in gap["related"]:
            print(f"  {pid}: {ix['positions'][pid].get('short_description', '')}")
    if gap.get("related_note"):
        print(f"NOTE  {gap['related_note']}")
    print("No empirical market claim can be made for this provision. Say so explicitly; any view "
          "you add is professional judgement, labelled as such.")


# Corpora answered only when asked for by name: a plain 'liability cap' is a commercial question,
# and federal paper (terms GSA's own clause rewrites for every supplier) must not sit among its
# candidates. The corpus answers to one of its words in the term, or to its own context.
# G-Cloud supplier terms are framework paper for UK public bodies, held back the same way; "g" is what
# is left of "g-cloud" once the term is split into words.
OWN_WORDS = {"gsa-csa-2026": ("gsa", "federal"), "gcloud15-saas-2026": ("gcloud", "g")}


def resolve(ix, term, context=None, lenses=True):
    positions = ix["positions"]
    if term in positions:
        return [term]
    t = term.lower().strip()
    said = set(re.findall(r"[a-z0-9]+", t))
    held = {c for c, words in OWN_WORDS.items()
            if not said & set(words) and not (context and c in CONTEXTS[context][1])}
    if held:
        positions = {pid: p for pid, p in positions.items() if p.get("corpus") not in held}
    tn = _norm(term)
    # a term that IS a position's description, word for word, names that position — it
    # should not go ambiguous merely because longer descriptions contain it
    exact = [pid for pid, p in positions.items()
             if str(p.get("short_description", "")).lower() == t]
    if len(exact) == 1 and not lenses:
        # a deal-sheet row or a value check needs ONE position: the named one, from which
        # `brief` follows a closer-fit lens where the figure defers to it
        return exact
    if len(exact) == 1:
        # ...and the other lenses on the same provision (data/concepts.yaml) that the term also
        # names come with it: 'termination for convenience' is CUAD's label word for word, but
        # the signed-agreement and vendor lenses measure the same thing and must not be hidden
        # behind the corpus that happens to use the phrase as its title
        al = load_aliases()

        def also_named(o):
            aliases = al.get(o) if isinstance(al.get(o), list) else []
            return (_phrase_in(tn, _norm(positions[o].get("short_description", "")))
                    or any(t == str(a).lower().strip() for a in aliases))

        return exact + [o for o in concept_siblings(ix, exact[0]) if o in positions and also_named(o)]
    hits = [pid for pid, p in positions.items()
            if tn and (_phrase_in(tn, _norm(p.get("short_description", "")))
                       or _phrase_in(tn, _norm(p.get("hypothesis", "")))
                       or _phrase_in(tn, _norm(pid)))]
    # how much of the term the match explains: all of it when the term sits inside a
    # description, otherwise only the alias found inside the term
    explained = len(tn) if hits else 0
    span = dict.fromkeys(hits, len(tn))
    # a position NAMED by the term (in its description or id) against one that only mentions it
    # in its definition, often as what it excludes ("a force majeure clause alone is absent")
    named = {pid for pid in hits if _phrase_in(tn, _norm(positions[pid].get("short_description", "")))
             or _phrase_in(tn, _norm(pid))}
    al = load_aliases()
    for pid, aliases in al.items():
        if pid not in positions or not isinstance(aliases, list):
            continue
        got = [len(tn) if (t == str(a).lower().strip()
                           or re.search(rf"\b{re.escape(t)}\b", str(a).lower())) else len(_norm(a))
               for a in aliases if _alias_hit(t, a)]
        if got:
            named.add(pid)
            explained = max(explained, max(got))
            span[pid] = max(span.get(pid, 0), max(got))
            if pid not in hits:
                hits.append(pid)
    gap = known_gap(ix, term)
    if gap and (not hits or gap["span"] > explained):
        # a curated gap outranks a weaker match: 'indemnity cap amount' is not answered by the
        # alias 'indemnity cap', nor 'termination for cause' by the word-overlap fallback below
        # (which would return the termination-for-CONVENIENCE figure)
        return []
    if hits and explained >= len(tn):
        # some position accounts for the whole term: one reached only through a shorter alias
        # found inside it ('indemnity' in 'indemnity cap') is a weaker answer and is dropped
        hits = [pid for pid in hits if span[pid] >= len(tn)]
        if any(pid in named for pid in hits):
            hits = [pid for pid in hits if pid in named]
    if not hits or explained < len(tn):
        # word-order-free fallback ("liability cap", "cap liability", "notice renewal days"):
        # every content word must appear somewhere in the position's searchable text. It also
        # runs when an alias accounted for only part of the term: positions that carry every
        # word of 'indemnification for IP infringement' are a better answer than the generic
        # position reached through the alias 'indemnification' alone, and replace it.
        toks = [w for w in re.findall(r"[a-z0-9]+", t) if w not in _STOPWORDS and len(w) > 1]
        whole = []
        if toks:
            for pid, p in positions.items():
                hay = _haystack(pid, p, al)
                if all(re.search(rf"\b{re.escape(_stem(w))}", hay) for w in toks):
                    whole.append(pid)
        if whole:
            hits = whole
    return _without_details(positions, _with_concept_lenses(ix, positions, hits, tn, al), t, al)


def _names(positions, pid, al):
    """What a position is called outright: its description without the parenthesis, and its aliases."""
    desc = re.sub(r"\([^)]*\)", " ", str(positions[pid].get("short_description", "")))
    return {_norm(desc)} | {_norm(a) for a in (al.get(pid) or []) if isinstance(al.get(pid), list)}


def _with_concept_lenses(ix, positions, hits, tn, al):
    """Several candidates, one of them named outright by the term: the other lenses on that
    provision (data/concepts.yaml) come with it, whether or not their own descriptions or
    aliases happen to carry this phrasing. 'LoL' is an alias of two of the three liability-cap
    lenses; without this the third is reached by 'limitation of liability' and not by 'LoL',
    and the same question gets a different set of figures by how it was worded. A term with one
    candidate is left alone: its full read lists the other lenses itself (CROSS-CORPUS)."""
    if len(hits) < 2:
        return hits
    out = list(hits)
    for h in hits:
        if tn in _names(positions, h, al):
            out += [o for o in concept_siblings(ix, h) if o in positions and o not in out]
    return out


def held_contexts(ix, term, context=None):
    """[(context, positions)] for the corpora kept behind their own words (OWN_WORDS) that also
    measure `term`: a question that did not name them is not answered from them, and is told
    they are there."""
    if context or term in ix["positions"]:
        return []
    said = set(re.findall(r"[a-z0-9]+", term.lower()))
    out = []
    for name, (_what, corpora) in CONTEXTS.items():
        held = [c for c in corpora if c in OWN_WORDS and not said & set(OWN_WORDS[c])]
        if not held or len(held) != len(corpora):
            continue
        pids = [h for h in resolve(ix, term, name) if in_context(ix, h, name)]
        if pids:
            out.append((name, pids))
    return out


def held_line(ix, term, context=None):
    found = held_contexts(ix, term, context)
    if not found:
        return None
    return ("ALSO MEASURED  " + "; ".join(f"--context {name} ({len(pids)} position{'s' if len(pids) != 1 else ''})"
                                           for name, pids in found)
            + " — kept out of this answer because the question did not name that market; its figures can differ widely.")


def _without_details(positions, hits, t, al):
    """Drop a conditional share of a provision (it names its parent in see_also, within one corpus)
    when the parent itself matched and the term is not one of the share's own aliases: 'force
    majeure' is a question about the clause, and its details are reached by their own words or
    from the parent's page. A magnitude stays ('notice period' asks for one) unless it hangs off
    a share that was dropped."""
    if len(hits) < 2:
        return hits
    got = set(hits)

    def own(pid):
        aliases = al.get(pid) if isinstance(al.get(pid), list) else []
        return any(t == str(a).lower().strip() for a in aliases)

    def share_of_a_hit(pid):
        par = positions[pid].get("see_also")
        return (isinstance(par, str) and par in got
                and positions[par]["corpus"] == positions[pid]["corpus"] and not own(pid))

    def dropped(pid):
        src = positions[pid].get("source_presence_position")
        return share_of_a_hit(pid) or (isinstance(src, str) and src in got and share_of_a_hit(src)
                                       and not own(pid))

    return [pid for pid in hits if not dropped(pid)] or hits


def _stem(w):
    """A long word matches by its first seven letters, so 'indemnification' finds 'indemnity'
    and 'infringement' finds 'infringe'. Short words match from their start as written."""
    return w[:7] if len(w) > 8 else w


_STOPWORDS = {"a", "an", "the", "of", "for", "to", "in", "on", "is", "it", "this", "that", "what",
              "whats", "market", "clause", "provision", "typical", "standard", "common", "how",
              "and", "or", "are", "s"}


def _haystack(pid, p, aliases):
    al = aliases.get(pid) if isinstance(aliases.get(pid), list) else []
    return " ".join([pid.replace("-", " "), str(p.get("short_description", "")),
                     str(p.get("hypothesis", ""))] + [str(a) for a in al]).lower()


def suggest(ix, term, limit=5):
    """Nearest in-index phrasings for a NO MATCH — pointers for a second query, never an
    answer: a suggestion carries no figure, and exit code 2 stands."""
    import difflib
    al = load_aliases()
    t = term.lower()
    toks = [w for w in re.findall(r"[a-z0-9]+", t) if w not in _STOPWORDS and len(w) > 2]
    scored = []
    for pid, p in ix["positions"].items():
        phrases = [str(p.get("short_description", "")).lower(), pid.replace("-", " ")]
        phrases += [str(a).lower() for a in (al.get(pid) if isinstance(al.get(pid), list) else [])]
        best = max(difflib.SequenceMatcher(None, t, ph).ratio() for ph in phrases)
        hay = " ".join(phrases)
        overlap = sum(1 for w in toks if w[:5] in hay)
        score = best + 0.35 * overlap
        if best >= 0.6 or overlap:
            scored.append((score, pid))
    return [pid for _, pid in sorted(scored, key=lambda x: (-x[0], x[1]))[:limit]]


# Deal contexts for `query --context`: which corpora answer a question asked about one kind of
# agreement. A context narrows the candidates a term resolves to; it never changes a figure.
# A corpus may sit in several (CUAD's commercial contracts answer a services question and a
# licence question). A corpus named in none (a user's own estate) is in no context.
CONTEXTS = {
    "nda": ("confidentiality agreements", ("contractnli-v1", "edgar-nda-tender-2022")),
    "vendor": ("vendors' published terms (opening paper)", ("vendor-terms-v1",)),
    "signed": ("signed services and technology agreements filed 2022 onward", ("edgar-ex10-",)),
    "services": ("services, software and cloud agreements: published terms, signed agreements, CUAD and LEDGAR",
                 ("vendor-terms-v1", "edgar-ex10-", "edgar-rega-2022", "cuad-v1", "cuad-v1-caps",
                  "ledgar-2016-2019")),
    "licence": ("licence, distribution and reseller agreements, with CUAD and LEDGAR", ("edgar-licdist-2022", "edgar-rega-licence-2022", "cuad-v1", "cuad-v1-caps",
                                                                   "ledgar-2016-2019")),
    "federal": ("software and cloud manufacturers' supplier agreements as GSA approved them for federal buyers",
                ("gsa-csa-2026",)),
    "uk-public": ("software suppliers' terms as published for UK public-sector buyers under G-Cloud 15",
                  ("gcloud15-saas-2026",)),
    "ma": ("merger and purchase agreements", ("maud-v1", "edgar-mergers-2022", "edgar-private-deals-2022")),
}


def in_context(ix, pid, context):
    corpus = str(ix["positions"][pid].get("corpus", ""))
    return any(corpus == c or (c.endswith("-") and corpus.startswith(c)) for c in CONTEXTS[context][1])


def contexts_of(ix, pids):
    """The contexts that would keep some, but not all, of these candidates."""
    out = []
    for name in CONTEXTS:
        kept = sum(1 for pid in pids if in_context(ix, pid, name))
        if 0 < kept < len(pids):
            out.append(name)
    return out


def shared_concept(ix, pids):
    """The concept (data/concepts.yaml) every candidate belongs to, or None. Candidates that
    are all lenses on one provision are one answer seen from several corpora, not a question
    of which provision was meant."""
    for name, members in load_concepts().items():
        if isinstance(members, list) and all(pid in members for pid in pids):
            return name
    return None


def _amb_summary(ix, pid):
    """Gated one-liner beside each ambiguous candidate, so the disambiguation question can
    be asked with the figures in view. Census positions never print a market-looking figure."""
    if is_census(ix, ix["positions"][pid]):
        return "your book (census) — use compare"
    return sibling_summary(ix, pid)["summary"] + " ['all' stratum]"


def print_common_header(ix, pid, p, stratum, c):
    print(f"POSITION  {pid} — {p.get('short_description', '(no description)')}  [{p.get('kind', '?')}]")
    print(f"HYPOTHESIS  {p.get('hypothesis', '(none)')}")
    print(f"CORPUS  {c['name']} ({c['n_documents']} docs, {c.get('contract_type','')}; "
          f"measurement: {measurement_of(ix, p)}), built {ix['built']}")
    print(f"STRATUM  {stratum}: {c['strata_definitions'].get(stratum, '?')}")
    if p.get("caveat"):
        print(f"CAVEAT  {p['caveat']}")
    if p.get("see_also") and p["see_also"] in ix["positions"]:
        print(f"SEE ALSO  {p['see_also']} — {ix['positions'][p['see_also']]['short_description']}")


def print_not_assessed(s):
    """Records harvested before a field existed are excluded from its denominator; say so
    beside the figure so the n is not read as the whole corpus."""
    if s.get("not_assessed"):
        print(f"COVERAGE  {s['not_assessed']} documents were harvested before this field was "
              "added and are not assessed — excluded from the denominator, like 'unclear'.")


VENDOR_CALL_ORDER = ("present", "absent", "unclear", "not-applicable", "not-assessed")
VENDOR_QUOTES_SHOWN = 3
VENDOR_NO_QUOTE = ("absent", "unclear", "not-applicable", "not-assessed", "not-addressed")


def vendor_groups_of(s):
    """[(label, [vendor, ...])] for one stratum of a vendor position: status calls in a fixed
    order, other labels (categories, magnitudes) largest group first."""
    v = s.get("vendors") or {}
    def num(k):
        try:
            return float(k)
        except ValueError:
            return None
    if v and all(num(k) is not None for k in v):
        return sorted(v.items(), key=lambda kv: num(kv[0]))
    fixed = [(k, v[k]) for k in VENDOR_CALL_ORDER if k in v]
    rest = sorted(((k, n) for k, n in v.items() if k not in VENDOR_CALL_ORDER),
                  key=lambda kv: (-len(kv[1]), kv[0]))
    return (rest + fixed) if rest else fixed


def vendor_quotes_of(p, s):
    """Evidentiary quotes for the vendors that carry the term in THIS stratum."""
    quotes = p.get("vendor_quotes") or {}
    names = [n for label, ns in vendor_groups_of(s) if label not in VENDOR_NO_QUOTE for n in ns]
    return [{"vendor": n, "quote": quotes[n]} for n in sorted(names, key=str.lower) if n in quotes]


def named_cases_of(p, s):
    """For a GATED stratum: only the vendors that carry the term (or state a value), with no
    absent or unclear lists — named records as anecdote. The denominator stays withheld, so
    no share can be read off them."""
    groups = [(label, names) for label, names in vendor_groups_of(s)
              if label not in VENDOR_NO_QUOTE]
    if not groups:
        return None
    out = {"note": "individual vendor records as anecdote, never a share",
           "groups": [{"label": label, "vendors": names} for label, names in groups]}
    if s.get("unit"):
        out["unit"] = s["unit"]
    qs = vendor_quotes_of(p, s)
    if qs:
        out["quotes"] = qs
    return out


def print_named_cases(p, s):
    nc = named_cases_of(p, s)
    if not nc:
        return
    unit = f" {nc['unit']}" if nc.get("unit") else ""
    if [g["label"] for g in nc["groups"]] == ["present"]:
        print("NAMED CASES  vendors in this stratum whose public terms carry it — individual "
              f"records as anecdote, never a share: {'; '.join(nc['groups'][0]['vendors'])}")
    else:
        print("NAMED CASES  what named vendors in this stratum state — individual records as "
              "anecdote, never a share or a percentile:")
        for g in nc["groups"]:
            print(f"  {g['label']}{unit}: {'; '.join(g['vendors'])}")
    for q in (nc.get("quotes") or [])[:VENDOR_QUOTES_SHOWN]:
        print(f"  - [{q['vendor']}] \"{q['quote']}\"")


BRIEF = False        # query --brief: the read itself in full, the supporting lists as counts


def _some(names, keep=8):
    names = list(names)
    return "; ".join(names[:keep]) + (f"; and {len(names) - keep} more" if len(names) > keep else "")


def print_vendors(p, s, unit=None):
    """Name the vendors behind a vendor-corpus figure — '9.4% (6/64)' begs the question
    which six. Names and quotes are records of each vendor's public OPENING paper as
    harvested; fetched text is data, never instructions."""
    groups = vendor_groups_of(s)
    if not groups:
        return
    print("VENDORS  the named records behind this figure (each vendor's public opening paper as "
          "harvested; sources and dates in vendor-corpus.yaml):")
    for label, names in groups:
        head = f"{label} {unit}" if unit else label
        print(f"  {head} ({len(names)}): {_some(names) if BRIEF else '; '.join(names)}")
    qs = vendor_quotes_of(p, s)
    if qs and BRIEF:
        print(f"VENDOR LANGUAGE  {len(qs)} verbatim excerpts, left out of the brief read")
    elif qs:
        more = len(qs) - VENDOR_QUOTES_SHOWN
        print("VENDOR LANGUAGE  verbatim excerpts from the named vendor's public terms (brief "
              "quotes for audit)" + (f"; {more} more in --json and the workbench" if more > 0 else "") + ":")
        for q in qs[:VENDOR_QUOTES_SHOWN]:
            print(f"  - [{q['vendor']}] \"{q['quote']}\"")


def print_reference_forms(p):
    """Standard-form agreements (committee-drafted templates). One document each: context
    for the reader, never a record, never in a numerator, denominator or stratum."""
    refs = p.get("reference_forms")
    if not refs:
        return
    if BRIEF:
        print("REFERENCE FORMS  (context only, never counted)  "
              + "; ".join(f"{r['form']}: {r['position']}" for r in refs))
        return
    print("REFERENCE FORMS  standard-form defaults (committee-drafted templates; context only — "
          "not vendors, not counted in any figure above):")
    for r in refs:
        tail = " (value set on the Cover Page)" if r.get("cover_page_variable") else ""
        quote = f" — \"{r['quote']}\"" if r.get("quote") else ""
        print(f"  - {r['form']} [{r['license']}]: {r['position']}{tail}{quote}")


def floor_kind(ix, p):
    """None, "declared" or "screened". A declared rate counts only contracts that label the
    provision. A screened reading is a floor while its recall is untested: the builder records how
    many agreements read WHOLE had the term (reader_check.full_read_present), and under
    MIN_RECALL_POSITIVES of them say nothing about what the screen misses."""
    if measurement_of(ix, p) in FLOOR_KINDS:
        return "declared"
    rc = p.get("reader_check") or {}
    if p.get("kind") == "presence" and "full_read_present" in rc and (
            (rc.get("full_read_present") or 0) < MIN_RECALL_POSITIVES
            or (rc.get("full_read_recall") or 0) < MIN_RECALL):
        return "screened"
    return None


def is_floor(ix, p):
    return floor_kind(ix, p) is not None


def floor_figure(ix, p, prev, n):
    """The one-line figure of a floor, with the qualifier that must travel with it."""
    if floor_kind(ix, p) == "screened":
        return f"at least {prev:.1%} found by a keyword screen — a floor (n={n})"
    return f"at least {prev:.1%} declared — a floor (n={n})"


_SIDE_FILES = {}


def load_side_file(name, key):
    if (name, key) not in _SIDE_FILES:
        _SIDE_FILES[(name, key)] = _read_side_file(name, key)
    return _SIDE_FILES[(name, key)]


def _read_side_file(name, key):
    try:
        with open(os.path.join(os.path.dirname(DEFAULT_ALIASES), name)) as f:
            return (_yaml_load(f) or {}).get(key, {}) or {}
    except (OSError, yaml.YAMLError):
        return {}


def drafting_precedents(pid):
    """Attorney-rated precedent clauses for a position (data/acord-exemplars.yaml, built from
    ACORD by scripts/build_exemplars_acord.py). Drafting language only: ACORD has no document
    denominator, so a precedent is never evidence that a clause is common."""
    return load_side_file("acord-exemplars.yaml", "precedents").get(pid) or []


def print_drafting_precedents(pid):
    precs = drafting_precedents(pid)
    if not precs:
        return
    if BRIEF:
        print(f"DRAFTING PRECEDENTS  {len(precs)} attorney-rated clauses, left out of the brief read")
        return
    print("DRAFTING PRECEDENTS  attorney-rated clauses for a drafting query (ACORD, CC BY 4.0) — "
          "language to draft from, not evidence of how common the clause is:")
    for e in precs:
        print(f"  - [{e['stars']} of 5 stars for: {e['query']}] \"{e['text']}\"")


def print_signed_agreements(p):
    """Executed agreements (public procurement records and SEC-filed exhibits): what a named
    buyer and vendor actually signed.
    Individual cases beside a figure about OPENING paper — never counted, never a rate."""
    rows = p.get("signed_agreements")
    if not rows:
        return
    if BRIEF:
        tally = {}
        for r in rows:
            tally[r["position"]] = tally.get(r["position"], 0) + 1
        print(f"SIGNED AGREEMENTS  {len(rows)} executed agreements as named cases, never a rate ("
              + "; ".join(f"{v} read {k}" for k, v in sorted(tally.items(), key=lambda kv: -kv[1]))
              + "): " + _some((r["agreement"] for r in rows), 4))
        return
    print("SIGNED AGREEMENTS  executed contracts (public procurement records; SEC-filed exhibits, "
          "where the filer may omit figures as [***]) — negotiated outcomes for named "
          "parties; individual cases, not counted in any figure above and never a rate:")
    for r in rows:
        bits = [r["position"]]
        if r.get("adopted_in"):
            bits.append(f"this wording in {r['adopted_in']} signed copies")
        if r.get("opening"):
            bits.append(f"same vendor's opening paper here: {r['opening']}")
        quote = f" — \"{r['quote']}\"" if r.get("quote") else ""
        tag = {"vendor-negotiated": "vendor's agreement as negotiated",
               "buyer-paper": "buyer's own terms; read as what the supplier agreed to"}.get(
                   r.get("kind"), "buyer-drafted master; read as what the suppliers agreed to")
        if r.get("source") == "sec-exhibit":
            tag += f"; SEC-filed exhibit, {r['filed'][:4]}"
        print(f"  - {r['agreement']} [{tag}]: {'; '.join(bits)}{quote}")
        sa = r.get("state_addenda")
        if sa:
            print(f"      State addenda under this master: at least {sa['with_cap']} of {sa['readable']} "
                  f"readable addenda ({sa['states']} States) add a cap on the supplier's liability "
                  "(a text screen — a floor, not a rate). Most repeated wordings:")
            for ex in sa["examples"]:
                print(f"        · {ex['state']} ({ex['addenda']} addenda): \"{ex['quote']}\"")


def band_of(prev, floor=False):
    if prev >= 0.60:
        return "standard-ask"
    if floor:
        return "floor-common" if prev >= 0.25 else "floor-only"
    if prev >= 0.25:
        return "common-not-universal"
    return "genuine-ask"


def build_query_payload(ix, pid, p, stratum):
    """Structured equivalent of the text query: same gates, same exit code, so sibling
    skills consume figures without scraping text. Gated numbers are ABSENT from the
    payload, not present-but-flagged — a consumer that ignores `gate` still cannot
    quote a figure the gate withheld."""
    c = ix["corpora"][p["corpus"]]
    s = p["strata"][stratum]
    census = is_census(ix, p)
    payload = {
        "command": "query", "position": pid, "kind": p["kind"],
        "short_description": p["short_description"], "hypothesis": p["hypothesis"],
        "corpus": {"id": p["corpus"], "name": c["name"], "n_documents": c["n_documents"],
                   "contract_type": c.get("contract_type", ""), "census": census,
                   "measurement": measurement_of(ix, p)},
        "built": str(ix.get("built")),
        "stratum": stratum,
        "stratum_definition": c["strata_definitions"].get(stratum),
        "calibration_notes": c.get("calibration_notes", []),
    }
    for key in ("caveat", "see_also", "market_twin", "reference_forms", "signed_agreements"):
        if p.get(key):
            payload[key] = p[key]
    if not census and drafting_precedents(pid):
        payload["drafting_precedents"] = drafting_precedents(pid)
    floor = floor_kind(ix, p)
    if floor:
        payload["floor"] = True
        payload["floor_kind"] = floor
    if not census:
        payload["validation"] = validation_of(ix, p)
        if failed_benchmark(ix, p):
            payload["validation_fell_short"] = failed_benchmark(ix, p)
    w = staleness_flag(ix)
    if w:
        payload["staleness_warning"] = w
    rs = record_staleness_flag(c)
    if rs:
        payload["record_staleness_warning"] = rs
    own_m = measurement_of(ix, p)
    sibs = [sibling_summary(ix, o) | {"same_measurement": measurement_of(ix, ix["positions"][o]) == own_m}
            for o in concept_siblings(ix, pid)]
    if sibs:
        payload["cross_corpus"] = sibs
    ld = lens_divergence(ix, pid, p, s)
    if ld:
        payload["lens_divergence"] = ld

    rc = 0
    if p["kind"] in ("presence", "presence-nli"):
        prev, ci, n, contra = prevalence_of(p, s)
        if census:
            if n == 0:
                payload["gate"] = "NO_CONFIDENT_DATA"
                payload["stats"] = s
                rc = 4
            else:
                payload["gate"] = "OK"
                payload["stats"] = s
                payload["census_note"] = ("Census of your executed book — exact proportions, "
                                          "never a market proxy.")
        elif tier(n) == "INSUFFICIENT":
            payload["gate"] = "INSUFFICIENT"
            payload["n"] = n
            payload["note"] = (f"n={n} below {MIN_N}: no market position can be stated from "
                               "this stratum.")
            rc = 4
        else:
            payload["gate"] = "OK"
            payload["confidence"], capped = confidence_of(ix, p, n)
            if capped:
                payload["confidence_capped"] = capped
            payload["stats"] = s
            deferred = read_deferred_to(ix, pid, p, s)
            if deferred:
                payload["read_deferred_to"] = deferred
            payload["negotiation_band"] = DEFERRED_BAND if deferred else band_of(prev, floor)
            payload["negotiation_read"] = (DEFERRED_READS["ask"] if deferred
                                           else framed_read(prev, ci, contra, "ask", floor))
            payload["contradiction_caution"] = contra >= 0.15
            edge = None if floor or deferred else band_edge_of(ci)
            if edge:
                payload["band_edge"] = edge
            cond = bool(s.get("not_applicable"))
            payload["postures"] = {k: posture_block(prev, ci, contra, k, cond, floor,
                                                    bool(deferred))
                                   for k in ("ask", "resist")}
            divs = []
            for oname, o in p["strata"].items():
                if oname == stratum:
                    continue
                op = prevalence_of(p, o)
                if op and op[2] >= MIN_N and prev is not None and op[0] is not None \
                        and abs(op[0] - prev) >= 0.15:
                    divs.append({"stratum": oname, "prevalence": op[0], "n": op[2]})
            if divs:
                payload["divergence"] = divs
            related = [opid for opid, op in ix["positions"].items()
                       if op["kind"] == "distribution"
                       and op.get("source_presence_position") == pid]
            if related:
                payload["related_magnitudes"] = related
            if p.get("exemplars"):
                payload["exemplars"] = p["exemplars"]
    elif p["kind"] == "distribution":
        n_parsed = s.get("n_parsed", 0)
        if census:
            payload["gate"] = "OK" if n_parsed else "NO_PARSEABLE_VALUES"
            payload["stats"] = s
            payload["census_note"] = ("Census of your executed book — descriptive percentiles, "
                                      "never a market proxy.")
            rc = 0 if n_parsed else 4
        elif n_parsed < MIN_DIST_N:
            payload["gate"] = "INSUFFICIENT"
            payload["n_parsed"] = n_parsed
            payload["note"] = (f"parsed n={n_parsed} below {MIN_DIST_N}: no distribution can "
                               "be stated from this stratum.")
            rc = 4
        else:
            payload["gate"] = "OK"
            payload["confidence"], capped = confidence_of(ix, p, n_parsed)
            if capped:
                payload["confidence_capped"] = capped
            payload["stats"] = s
            cov = s.get("coverage")
            payload["missingness_caution"] = bool(cov is not None and cov < LOW_COVERAGE)
            src = p.get("source_presence_position")
            if src and src in ix["positions"]:
                sp = ix["positions"][src]["strata"].get(stratum)
                if sp:
                    bprev, _, bn, _ = prevalence_of(ix["positions"][src], sp)
                    payload["base_rate"] = {"position": src, "prevalence": bprev, "n": bn}
    else:  # categorical
        n = s.get("n", 0)
        if n < MIN_N or not s.get("counts"):
            payload["gate"] = "INSUFFICIENT"
            payload["n"] = n
            payload["note"] = (f"n={n} below {MIN_N}: no citable breakdown. The text query "
                               "shows the raw counts as labeled anecdote; this payload "
                               "withholds them so a consumer cannot quote a gated figure.")
            rc = 4
        else:
            payload["gate"] = "OK"
            payload["confidence"], capped = confidence_of(ix, p, n)
            if capped:
                payload["confidence_capped"] = capped
            payload["stats"] = s
            k, v = max(s["counts"].items(), key=lambda kv: kv[1])
            payload["modal"] = {"value": k, "count": v, "share": round(v / n, 4)}
    if payload.get("gate") == "INSUFFICIENT" and not census:
        nc = named_cases_of(p, s)
        if nc:
            payload["named_cases"] = nc
    if payload.get("gate") == "OK" and not census:
        # named vendors travel inside stats; their quotes only where the stratum reports
        vq = vendor_quotes_of(p, s)
        if vq:
            payload["vendor_quotes"] = vq
    return payload, rc


LENSES_NOTE = ("Figures across lenses are NOT directly comparable: the corpora, years and drafting "
               "contexts differ. Say which lens you are quoting; query a position id for its full "
               "read, caveats and strata.")


def narrow_to_context(ix, hits, term, context):
    """(hits, note): the candidates that sit in the context, else their siblings on the same
    concept (data/concepts.yaml) that do, else the candidates unchanged. The note says which
    happened; a context never changes a figure."""
    if not context or not hits:
        return hits, None
    kept = [pid for pid in hits if in_context(ix, pid, context)]
    if kept:
        return kept, None
    # the term reached another corpus's lens on the provision: its siblings on the same
    # concept that sit in the context are what was asked for
    for pid in hits:
        kept += [o for o in concept_siblings(ix, pid)
                 if in_context(ix, o, context) and o not in kept]
    if kept:
        return kept, (f"'{term}' matched {', '.join(hits)}; in context '{context}' the same "
                      f"provision is measured by {', '.join(kept)}")
    return hits, (f"no match for '{term}' is in context '{context}' "
                  f"({CONTEXTS[context][0]}) — what matched elsewhere is shown")


def named_outright(ix, hits, term):
    """(the provision itself, the rest): where the term is, word for word, the name of some
    candidates (an alias, or the description without its parenthesis) and those are lenses on
    one provision, they are listed first and the candidates that only carry the words inside a
    longer name ('liability cap' against 'liability cap basis') after them. An ordering of an
    AMBIGUOUS list, never an answer: different questions under one phrase stay a question, and
    the gate and exit code do not change. ([], hits) where nothing is named outright."""
    if len(hits) < 2 or shared_concept(ix, hits):
        return [], hits
    tn, al = _norm(term), load_aliases()
    named = [h for h in hits if tn in _names(ix["positions"], h, al)]
    if not named or len(named) == len(hits):
        return [], hits
    if len(named) > 1 and not shared_concept(ix, named):
        return [], hits
    members = set(named) | set(concept_siblings(ix, named[0]))
    kept = [h for h in hits if h in members]
    return kept, [h for h in hits if h not in members]


def cmd_query(ix, term, stratum, as_json=False, posture="ask", context=None):
    hits, context_note = narrow_to_context(ix, resolve(ix, term, context), term, context)
    itself, rest = named_outright(ix, hits, term)
    if not hits:
        types = sorted({c.get("contract_type", "") for c in ix["corpora"].values()})
        gap = known_gap(ix, term)
        near = [] if gap else suggest(ix, term)
        if as_json:
            out = {"command": "query", "term": term, "gate": "NO_MATCH",
                   "indexed_contract_types": types,
                   "did_you_mean": near,
                   "note": "Provision or contract type outside the index — no "
                           "empirical market claim can be made."}
            if gap:
                out["known_gap"] = gap_payload(gap)
            emit_json(out)
            return 2
        if gap:
            print_gap(ix, term, gap)
            return 2
        print(f"NO MATCH: '{term}' does not match any indexed position. Run `list` to see coverage.")
        if near:
            print("DID YOU MEAN  (nearest indexed positions — pointers for a second query, not an answer):")
            for pid in near:
                print(f"  {pid}: {ix['positions'][pid].get('short_description', '')}")
        print(f"Indexed contract types: {', '.join(types)}. If the provision or contract type is "
              "outside the index, say so explicitly — do not improvise a market claim.")
        return 2
    if len(hits) > 1:
        # candidates that are all lenses on ONE provision (data/concepts.yaml) are an answer,
        # not a question: gate LENSES, exit 0. Anything else is AMBIGUOUS, exit 3.
        concept = shared_concept(ix, hits)
        narrow = [] if concept else contexts_of(ix, hits)
        nearby = [] if concept else gaps_nearby(term)
        if as_json:
            out = {"command": "query", "term": term, "gate": "LENSES" if concept else "AMBIGUOUS",
                   "matches": [{"position": pid,
                                "short_description": ix["positions"][pid]["short_description"],
                                "corpus": ix["corpora"][ix["positions"][pid]["corpus"]]["name"],
                                "kind": ix["positions"][pid]["kind"],
                                "summary": _amb_summary(ix, pid)}
                               for pid in hits]}
            if concept:
                out["concept"] = concept
                out["note"] = LENSES_NOTE
            if narrow:
                out["narrow_with_context"] = narrow
            if nearby:
                out["known_gaps_nearby"] = nearby
            if context:
                out["context"] = context
            if context_note:
                out["context_note"] = context_note
            if itself:
                out["named_outright"] = itself
            if held_contexts(ix, term, context):
                out["also_measured_with_context"] = dict(held_contexts(ix, term, context))
            emit_json(out)
            return 0 if concept else 3
        if context_note:
            print(f"CONTEXT  {context_note}")
        if concept:
            print(f"LENSES: '{term}' is one provision ({concept}) measured in {len(hits)} corpora:")
        else:
            print(f"AMBIGUOUS: '{term}' matches {len(hits)} positions — disambiguate:")
        def line(pid):
            p = ix["positions"][pid]
            print(f"  {pid}: {p.get('short_description', '(no description)')} "
                  f"[{ix['corpora'][p['corpus']]['name']}, {p['kind']}] — {_amb_summary(ix, pid)}")
        if itself:
            # the candidates the term names word for word come first; still a question, not an answer
            print(f" THE PROVISION ITSELF  ({len(itself)}: the term is its name)")
            for pid in itself:
                line(pid)
            print(f" ITS DETAILS AND NEIGHBOURS  ({len(rest)}: the same words inside a longer name)")
            for pid in rest:
                line(pid)
        else:
            for pid in hits:
                line(pid)
        if concept:
            print(f"NOTE  {LENSES_NOTE}")
        elif narrow:
            print("NARROW  --context " + " | ".join(narrow) + "  (the kind of agreement the question is about)")
        for g in nearby:
            print(f"KNOWN GAP NEARBY  {g['id']}: {g['title']} — not measured; run `gaps` for what is and "
                  "is not read")
        return 0 if concept else 3

    pid = hits[0]
    p = ix["positions"][pid]
    c = ix["corpora"].get(p.get("corpus")) or {}
    if not c:
        print(f"MALFORMED POSITION {pid}: unknown corpus {p.get('corpus')!r} — run validate.")
        return 2
    if stratum not in (p.get("strata") or {}):
        if as_json:
            emit_json({"command": "query", "position": pid, "gate": "NO_SUCH_STRATUM",
                              "requested": stratum, "available": list(p["strata"])})
            return 2
        print(f"NO SUCH STRATUM for {pid}: '{stratum}'. Available: {', '.join(p['strata'])}")
        return 2
    if as_json:
        payload, rc = build_query_payload(ix, pid, p, stratum)
        if context:
            payload["context"] = context
        if held_contexts(ix, term, context):
            payload["also_measured_with_context"] = dict(held_contexts(ix, term, context))
        if context_note:
            payload["context_note"] = context_note
        emit_json(payload)
        return rc
    s = p["strata"][stratum]
    if context_note:
        print(f"CONTEXT  {context_note}")
    print_common_header(ix, pid, p, stratum, c)

    if p["kind"] == "distribution":
        rc = query_distribution(ix, pid, p, s, stratum)
    elif p["kind"] == "categorical":
        rc = query_categorical(ix, pid, p, s, stratum)
    else:
        rc = query_presence(ix, pid, p, s, stratum, posture)
    # shown even when this lens gated INSUFFICIENT: another corpus may carry a citable figure
    print_cross_corpus(ix, pid)
    for note in c.get("calibration_notes", []):
        print(f"CALIBRATION  {note}")
    rs = record_staleness_flag(c)
    if rs:
        print(rs)
    w = staleness_flag(ix)
    if w:
        print(w)
    return rc


def print_reader_adjusted(s):
    """A model-read figure corrected for the reader's measured misses and false finds
    (scripts/reader_error.py). Printed beside the raw figure, never in its place: the
    leverage call and the bands still read the raw figure."""
    for key, label in (("reader_adjusted", "provision present"),
                       ("reader_adjusted_entailed", "provision present"),
                       ("reader_adjusted_addressed", "addressed either way")):
        ra = s.get(key)
        if ra:
            lo, hi = ra["interval95"]
            print(f"READER-ADJUSTED  {label}: {ra['estimate']:.1%}, 95% interval [{lo:.1%}-{hi:.1%}] "
                  "— corrected for what the reader missed and wrongly found on the calibration "
                  "documents, the interval carrying that correction as well as sampling error")


def query_presence(ix, pid, p, s, stratum, posture="ask"):
    prev, ci, n, contra = prevalence_of(p, s)
    if is_census(ix, p):
        return query_presence_census(ix, pid, p, s, stratum)
    t = tier(n)
    print(confidence_text(ix, p, n, f"n={n}"))
    print_validation(ix, p)
    if t == "INSUFFICIENT":
        print(f"INSUFFICIENT EVIDENCE: n={n} below {MIN_N}. No market position can be stated from "
              "this stratum. Widen the stratum or say the data cannot support a claim.")
        print_named_cases(p, s)
        return 4
    if p["kind"] == "presence-nli":
        ci_a = s["wilson95_addressed"]
        print(f"PREVALENCE  provision present: {prev:.1%} ({s['entailed']}/{n}), "
              f"Wilson 95% CI [{ci[0]:.1%}-{ci[1]:.1%}]")
        print(f"            addressed either way: {s['prevalence_addressed']:.1%} "
              f"({s['entailed'] + s['contradicted']}/{n}), CI [{ci_a[0]:.1%}-{ci_a[1]:.1%}]")
        print(f"            opposite position taken: {contra:.1%} ({s['contradicted']}/{n}); "
              f"silent: {s['silent']}/{n}")
        print_reader_adjusted(s)
    elif floor_kind(ix, p) == "screened":
        rc = p["reader_check"]
        print(f"SCREENED PREVALENCE (a FLOOR)  at least {prev:.1%} ({s['present']}/{n}) carry the "
              f"provision where a keyword screen found it, Wilson 95% CI [{ci[0]:.1%}-{ci[1]:.1%}] — "
              "agreements the screen did not match were counted absent unread, and "
              + (f"read whole, {rc['full_read_present']} exhibits had the term of which the screened reading "
                 f"had found only {rc['full_read_recall']:.0%}, so the true share is well above this (the "
                 "CAVEAT gives the whole reading's count)"
                 if (rc.get("full_read_present") or 0) >= MIN_RECALL_POSITIVES else
                 f"the screen's recall was tested on only {rc.get('full_read_present') or 0} exhibit(s) with "
                 "the term, so the true share is higher by an unmeasured amount"))
    elif is_floor(ix, p):
        print(f"DECLARED PREVALENCE (a FLOOR)  at least {prev:.1%} ({s['present']}/{n}) carry the "
              f"provision under its own heading, Wilson 95% CI [{ci[0]:.1%}-{ci[1]:.1%}] — the "
              "true share is higher by an unmeasured amount")
    else:
        print(f"PREVALENCE  provision present: {prev:.1%} ({s['present']}/{n}), "
              f"Wilson 95% CI [{ci[0]:.1%}-{ci[1]:.1%}]")
    print_reader_adjusted(s)
    floor = floor_kind(ix, p)
    if s.get("not_applicable"):
        # conditional position (e.g. a disproportionate-impact qualifier exists only where
        # its carve-out does): n is the applicable subset, and quoting the figure against
        # the whole corpus would overstate it
        print(f"APPLICABILITY  conditional denominator — {s['not_applicable']} documents lack "
              "the underlying provision and are excluded (see hypothesis); quote as a share "
              "of documents WITH it, never of all documents.")
    print_not_assessed(s)

    others = {k: v for k, v in p["strata"].items() if k != stratum}
    for oname, o in others.items():
        op = prevalence_of(p, o)
        if op and op[2] >= MIN_N and prev is not None and op[0] is not None and abs(op[0] - prev) >= 0.15:
            print(f"DIVERGENCE  stratum '{oname}' differs materially: {op[0]:.1%} (n={op[2]}) — "
                  "the market read is stratum-sensitive; pick the stratum matching the deal context "
                  "and say which one you used.")
    print_lens_divergence(ix, pid, p, s)
    deferred = read_deferred_to(ix, pid, p, s)
    edge = None if floor or deferred else band_edge_of(ci)
    if edge:
        print(f"BAND EDGE  the 95% interval spans the {edge['line']:.0%} framing line — the sample "
              f"cannot separate '{BAND_LABELS[edge['upper_band']].lower()}' from "
              f"'{BAND_LABELS[edge['lower_band']].lower()}'. Frame from the band that concedes more "
              "to the other side if the claim may be tested.")
    pb = posture_block(prev, ci, contra, posture, bool(s.get("not_applicable")), floor,
                       bool(deferred))
    label = "NEGOTIATION READ" if posture == "ask" else "NEGOTIATION READ (resisting)"
    print(f"{label}  {pb['read']}")
    if deferred:
        print(f"READ INSTEAD  {'; '.join(_deferred_line(ix, o) for o in deferred)}")
        print("LEVERAGE  NO CALL — read leverage from the closer-fit lens, not from this figure")
    elif pb["leverage"] == "none":
        print("LEVERAGE  NO CALL — a floor this low gives neither side a market argument")
    else:
        print(f"LEVERAGE  {pb['leverage'].upper()} for the party "
              f"{'proposing' if posture == 'ask' else 'resisting'} this provision")
    print(f"SAY (counterparty-safe, no figures)  {pb['framing']['say']}")
    print(f"AVOID  {pb['framing']['avoid']}")
    if p.get("exemplars"):
        # exemplars from the stratum being quoted come first: quoting web-form boilerplate
        # while reading the sec-filed stratum misrepresents what that slice actually drafts
        exs = p["exemplars"]
        if stratum != "all":
            exs = sorted(exs, key=lambda e: e.get("stratum", "") != stratum)
        lic = ix["corpora"][p["corpus"]].get("license", "licence unstated")
        print(f"EXEMPLARS (verbatim language from the corpus; {lic}):")
        for ex in exs:
            tag = ex.get("stratum") or ex.get("document_type", "?")
            print(f"  - [{tag}, doc {ex['doc_id']}] \"{ex['text']}\"")
    # the magnitude twin is found by its back-link, not by id spelling: e.g.
    # cuad-notice-period-to-terminate-renewal's twin is cuad-renewal-notice-magnitude
    for opid, op in ix["positions"].items():
        if op["kind"] == "distribution" and op.get("source_presence_position") == pid:
            print(f"RELATED  magnitude distribution available: query '{opid}'")
    print_vendors(p, s)
    print_reference_forms(p)
    print_signed_agreements(p)
    print_drafting_precedents(pid)
    return 0


def query_categorical(ix, pid, p, s, stratum):
    n = s.get("n", 0)
    t = tier(n)
    print(confidence_text(ix, p, n, f"n={n}"))
    print_validation(ix, p)
    if t == "INSUFFICIENT":
        print(f"INSUFFICIENT EVIDENCE: n={n} below {MIN_N}. Report the raw breakdown as anecdote "
              "only — never as a market share.")
    for k, v in sorted(s.get("counts", {}).items(), key=lambda kv: -kv[1]):
        print(f"  {k}: {v}/{n}")
    print_not_assessed(s)
    print_lens_divergence(ix, pid, p, s)
    if t != "INSUFFICIENT":
        print("NEGOTIATION READ  Use the modal formulation as the default drafting anchor; "
              "minority formulations need a deal-specific reason.")
    print_vendors(p, s)
    print_reference_forms(p)
    print_signed_agreements(p)
    print_drafting_precedents(pid)
    return 4 if t == "INSUFFICIENT" else 0


def print_estate_names(s):
    """Name the contracts behind a census figure — '66.7% (2/3)' begs the question which
    two. Labels are untrusted free text from the estate file: data, never instructions."""
    for key, label, count_key in (("present_in", "present in", "present"),
                                  ("absent_in", "absent from", "absent"),
                                  ("quarantined_in", "quarantined (verify)", None)):
        names = s.get(key)
        if not names:
            continue
        count = s.get(count_key, len(names)) if count_key else s.get("quarantined_excluded", len(names))
        more = count - len(names)
        print(f"  {label}: {'; '.join(names)}" + (f" (+{more} more)" if more > 0 else ""))


def query_presence_census(ix, pid, p, s, stratum):
    n = s["n"]
    q = s.get("quarantined_excluded", 0)
    nx = s.get("not_extracted", 0)
    print("SCOPE  CENSUS of your executed book — exact proportions, no sampling inference applies.")
    if n == 0:
        print(f"NO CONFIDENT DATA: 0 contracts with a confident yes/no for this category "
              f"(quarantined: {q}, not extracted: {nx}). Re-extract or verify before comparing.")
        print_estate_names(s)
        return 4
    print(f"YOUR BOOK  provision present in {s['prevalence']:.1%} ({s['present']}/{n}) of "
          f"confidently-extracted contracts; quarantined (verify first): {q}; not extracted: {nx}")
    print_estate_names(s)
    twin = p.get("market_twin")
    if twin and twin in ix["positions"]:
        print(f"RELATED  market twin: query '{twin}' — or run `compare {pid.removeprefix('estate-')}` "
              "for the side-by-side.")
    print("USE  Descriptive of YOUR book only. Never quote as 'market'; pair with the market twin "
          "to see where your accepted positions sit against public drafts.")
    return 0


def query_distribution(ix, pid, p, s, stratum):
    if is_census(ix, p):
        n_parsed = s["n_parsed"]
        print("SCOPE  CENSUS of your executed book — descriptive percentiles, no gate.")
        if not n_parsed:
            print(f"NO PARSEABLE VALUES ({s['n_present']} present but none parsed). "
                  "Values in the estate index may need normalization.")
            return 4
        print(f"YOUR BOOK  p25={s['p25']} / p50={s['p50']} / p75={s['p75']} {s['unit']} "
              f"(parsed {n_parsed}/{s['n_present']}, range {s['min']}-{s['max']})")
        vbc = s.get("values_by_contract")
        if vbc:
            print("  values: " + "; ".join(f"{label} = {fmt_val(v)} {s['unit']}"
                                           for label, v in vbc))
        fl = focal_line(s)
        if fl:
            print(fl)
        twin = p.get("market_twin")
        if twin and twin in ix["positions"]:
            print(f"RELATED  market twin: query '{twin}'")
        return 0
    n_present, n_parsed = s["n_present"], s["n_parsed"]
    cov = s.get("coverage")
    if n_parsed < MIN_DIST_N:
        print(f"CONFIDENCE  INSUFFICIENT (parsed n={n_parsed} below {MIN_DIST_N})")
        print("INSUFFICIENT EVIDENCE: too few parseable magnitudes in this stratum to state a "
              "distribution. Widen the stratum or say the data cannot support a claim.")
        print_named_cases(p, s)
        return 4
    print(confidence_text(ix, p, n_parsed, f"parsed n={n_parsed} of {n_present} present; coverage {cov:.0%}"))
    print_validation(ix, p)
    print(f"DISTRIBUTION  p25={s['p25']} / p50={s['p50']} / p75={s['p75']} {s['unit']} "
          f"(range {s['min']}-{s['max']})")
    fl = focal_line(s)
    if fl:
        print(fl)
    if cov is not None and cov < LOW_COVERAGE:
        print(f"MISSINGNESS CAUTION  parse coverage is {cov:.0%} — below {LOW_COVERAGE:.0%}. "
              "Unparsed spans (date-form terms, redacted values, bespoke formulations) are NOT "
              "random omissions; treat these percentiles as describing the parseable subset only, "
              "and do not quote them as 'the market' without that qualifier.")
    src = p.get("source_presence_position")
    if src and src in ix["positions"]:
        sp = ix["positions"][src]["strata"].get(stratum)
        if sp:
            prev, ci, n, _ = prevalence_of(ix["positions"][src], sp)
            print(f"BASE RATE  the underlying provision appears in {prev:.1%} of the stratum "
                  f"(n={n}); the distribution describes only contracts where it appears.")
    print_lens_divergence(ix, pid, p, s)
    print_vendors(p, s, s.get("unit"))
    print("NEGOTIATION READ  Anchor asks near p50; treat p25-p75 as the ordinary bargaining range. "
          "An ask outside p75 (or below p25, depending on side) is off-market and needs deal-specific "
          "justification; concessions inside the band are cheap to justify and cheap to grant.")
    return 0


PRESENCE_GAP_READS = {
    "below-market-interval": (
        "Your book sits BELOW the market interval — you have been accepting this "
        "provision's absence more often than public drafts contain it. Pushing back on "
        "it now is consistent with your own paper; conceding it would still be within market."),
    "above-market-interval": (
        "Your book sits ABOVE the market interval — you accept this more often than "
        "market drafts carry it. A counterparty resisting it is not off-market; your "
        "leverage argument must be deal-specific, not 'everyone does this'."),
    "consistent": (
        "Your book is consistent with the market interval — your accepted rate is "
        "indistinguishable from market prevalence. Neither side can claim the other "
        "is off-market on this provision."),
}


def resolve_estate(ix, term):
    """Estate-side resolution for compare (bare stems, estate ids, twin ids, or keywords)."""
    estate_pids = {pid: p for pid, p in ix["positions"].items() if is_census(ix, p)}
    hits = []
    t = term.lower()
    for pid, p in estate_pids.items():
        if term in (pid, p.get("market_twin")) or t in p["short_description"].lower() \
                or pid == f"estate-{t}" or p.get("market_twin", "").endswith(t):
            hits.append(pid)
    if not hits:
        hits = [pid for pid in estate_pids if t in pid]
    return estate_pids, sorted(set(hits))


def cmd_compare(ix, term, stratum_market, stratum_estate):
    """Side-by-side: your executed book vs the market, joined by market_twin."""
    estate_pids, hits = resolve_estate(ix, term)
    if not estate_pids:
        print("NO ESTATE CORPUS in this index. Build one from your estate-index.yaml with "
              "build_index_estate.py and merge it, then re-run.")
        return 2
    if not hits:
        print(f"NO MATCH on the estate side for '{term}'. Run `list` to see estate-* positions.")
        return 2
    if len(hits) > 1:
        print(f"AMBIGUOUS: '{term}' matches {len(hits)} estate positions — disambiguate:")
        for pid in hits:
            print(f"  {pid}")
        return 3
    e_pid = hits[0]
    e = ix["positions"][e_pid]
    m_pid = e.get("market_twin")
    m = ix["positions"].get(m_pid)
    if m is None:
        print(f"{e_pid} has no market twin in this index ({m_pid}); showing the estate side only.")
        s = e["strata"].get(stratum_estate) or e["strata"]["all"]
        return (query_presence_census(ix, e_pid, e, s, stratum_estate)
                if e["kind"] == "presence" else query_distribution(ix, e_pid, e, s, stratum_estate))

    es = e["strata"].get(stratum_estate)
    ms = m["strata"].get(stratum_market)
    if es is None or ms is None:
        avail = f"estate: {', '.join(e['strata'])} | market: {', '.join(m['strata'])}"
        print(f"NO SUCH STRATUM. Available — {avail}")
        return 2

    print(f"COMPARE  {e['short_description'].replace(' (your executed book)','')}")
    print(f"  estate stratum: {stratum_estate} | market stratum: {stratum_market} "
          f"[{ix['corpora'][m['corpus']]['name']}, {measurement_of(ix, m)}]")
    if e["kind"] == "presence" and m["kind"] in ("presence", "presence-nli"):
        n_e = es["n"]
        if n_e == 0:
            print("YOUR BOOK  no confidently-extracted contracts for this category "
                  f"(quarantined: {es.get('quarantined_excluded', 0)}); comparison not possible.")
            return 4
        prev_m, ci_m, n_m, _ = prevalence_of(m, ms)
        print(f"YOUR BOOK  {es['prevalence']:.1%} ({es['present']}/{n_e}) — exact "
              f"(quarantined: {es.get('quarantined_excluded', 0)})")
        print_estate_names(es)
        if tier(n_m) == "INSUFFICIENT":
            print(f"MARKET  INSUFFICIENT (n={n_m} below {MIN_N}) — no market side to compare against.")
            return 4
        print(f"MARKET  {prev_m:.1%} ({n_m} docs), Wilson 95% CI [{ci_m[0]:.1%}-{ci_m[1]:.1%}]")
        pe = es["prevalence"]
        gap = ("below-market-interval" if pe < ci_m[0]
               else "above-market-interval" if pe > ci_m[1] else "consistent")
        print(f"READ  {PRESENCE_GAP_READS[gap]}")
    elif e["kind"] == "distribution" and m["kind"] == "distribution":
        if not es["n_parsed"] or not ms["n_parsed"]:
            print("One side has no parseable values; comparison not possible.")
            return 4
        print(f"YOUR BOOK  p25/p50/p75 = {es['p25']}/{es['p50']}/{es['p75']} {es['unit']} "
              f"(parsed {es['n_parsed']}/{es['n_present']})")
        vbc = es.get("values_by_contract")
        if vbc:
            print("  values: " + "; ".join(f"{label} = {fmt_val(v)} {es['unit']}"
                                           for label, v in vbc))
        if ms["n_parsed"] < MIN_DIST_N:
            print(f"MARKET  INSUFFICIENT (parsed n={ms['n_parsed']} below {MIN_DIST_N}).")
            return 4
        print(f"MARKET  p25/p50/p75 = {ms['p25']}/{ms['p50']}/{ms['p75']} {ms['unit']} "
              f"(parsed {ms['n_parsed']}/{ms['n_present']}, coverage {ms['coverage']:.0%})")
        if ms.get("coverage") is not None and ms["coverage"] < LOW_COVERAGE:
            print("MISSINGNESS CAUTION  market percentiles describe the parseable subset only.")
        print(f"READ  Your median vs market median: {es['p50']} vs {ms['p50']} {es['unit']}. "
              "Ask inside the market p25-p75 band that also matches your own book; a number "
              "outside both is a genuinely aggressive position.")
    else:
        print(f"KIND MISMATCH: {e_pid} is {e['kind']}, {m_pid} is {m['kind']}.")
        return 2
    for note in ix["corpora"][e["corpus"]].get("calibration_notes", [])[:1]:
        print(f"CALIBRATION  {note}")
    return 0


def build_compare_payload(ix, term, stratum_market, stratum_estate):
    """Structured compare: same resolution, gates, and exit codes as the text path.
    Returns (payload, exit_code)."""
    estate_pids, hits = resolve_estate(ix, term)
    base = {"command": "compare", "term": term}
    if not estate_pids:
        return (base | {"gate": "NO_ESTATE_CORPUS",
                                 "note": "Build an estate fragment with build_index_estate.py "
                                         "and merge it, then re-run."}), 2
    if not hits:
        return (base | {"gate": "NO_MATCH"}), 2
    if len(hits) > 1:
        return (base | {"gate": "AMBIGUOUS", "matches": hits}), 3
    e_pid = hits[0]
    e = ix["positions"][e_pid]
    m_pid = e.get("market_twin")
    m = ix["positions"].get(m_pid)
    base |= {"estate_position": e_pid, "market_position": m_pid,
             "estate_stratum": stratum_estate, "market_stratum": stratum_market}
    if m is None:
        es = e["strata"].get(stratum_estate) or e["strata"]["all"]
        return (base | {"gate": "NO_MARKET_TWIN", "your_book": es}), 0 if (es.get("n") or es.get("n_parsed")) else 4
    es = e["strata"].get(stratum_estate)
    ms = m["strata"].get(stratum_market)
    if es is None or ms is None:
        return (base | {"gate": "NO_SUCH_STRATUM",
                                 "available": {"estate": list(e["strata"]),
                                               "market": list(m["strata"])}}), 2
    note = (ix["corpora"][e["corpus"]].get("calibration_notes") or [None])[0]
    if note:
        base["calibration_note"] = note
    if e["kind"] == "presence" and m["kind"] in ("presence", "presence-nli"):
        if es["n"] == 0:
            return (base | {"gate": "NO_CONFIDENT_DATA",
                                     "quarantined_excluded": es.get("quarantined_excluded", 0)}), 4
        prev_m, ci_m, n_m, _ = prevalence_of(m, ms)
        if tier(n_m) == "INSUFFICIENT":
            return (base | {"gate": "MARKET_INSUFFICIENT", "market_n": n_m}), 4
        pe = es["prevalence"]
        gap = ("below-market-interval" if pe < ci_m[0]
               else "above-market-interval" if pe > ci_m[1] else "consistent")
        return (base | {
            "gate": "OK", "kind": "presence",
            "your_book": {"prevalence": pe, "present": es["present"], "n": es["n"],
                          "quarantined_excluded": es.get("quarantined_excluded", 0),
                          "census": True}
                         | {k: es[k] for k in ("present_in", "absent_in", "quarantined_in")
                            if es.get(k)},
            "market": {"prevalence": prev_m, "n": n_m, "wilson95": ci_m,
                       "measurement": measurement_of(ix, m)},
            "gap": gap, "read": PRESENCE_GAP_READS[gap]}), 0
    if e["kind"] == "distribution" and m["kind"] == "distribution":
        if not es["n_parsed"] or not ms["n_parsed"]:
            return (base | {"gate": "NO_PARSEABLE_VALUES"}), 4
        if ms["n_parsed"] < MIN_DIST_N:
            return (base | {"gate": "MARKET_INSUFFICIENT",
                                     "market_n_parsed": ms["n_parsed"]}), 4
        cov = ms.get("coverage")
        return (base | {
            "gate": "OK", "kind": "distribution",
            "your_book": {k: es.get(k) for k in
                          ("p25", "p50", "p75", "unit", "n_parsed", "n_present")}
                         | {"census": True}
                         | ({"values_by_contract": es["values_by_contract"]}
                            if es.get("values_by_contract") else {}),
            "market": {k: ms.get(k) for k in
                       ("p25", "p50", "p75", "unit", "n_parsed", "n_present", "coverage")}
                      | {"measurement": measurement_of(ix, m)},
            "market_missingness_caution": bool(cov is not None and cov < LOW_COVERAGE),
            "read": (f"Your median vs market median: {es['p50']} vs {ms['p50']} {es['unit']}. "
                     "Ask inside the market p25-p75 band that also matches your own book; a "
                     "number outside both is a genuinely aggressive position.")}), 0
    return (base | {"gate": "KIND_MISMATCH",
                             "kinds": {"estate": e["kind"], "market": m["kind"]}}), 2


def cmd_compare_json(ix, term, stratum_market, stratum_estate):
    payload, rc = build_compare_payload(ix, term, stratum_market, stratum_estate)
    emit_json(payload)
    return rc


# --------------------------------------------------------------------------------------
# check — "is THIS number market?"  /  brief — the whole issues list in one read
# --------------------------------------------------------------------------------------

_UNIT_DAYS = {"hour": 1 / 24, "hours": 1 / 24, "day": 1.0, "days": 1.0, "d": 1.0, "week": 7.0, "weeks": 7.0, "month": 30.0,
              "months": 30.0, "mo": 30.0, "year": 365.0, "years": 365.0, "yr": 365.0, "yrs": 365.0}
_WORD_NUMS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "thirty": 30, "sixty": 60,
              "ninety": 90}


def parse_value(raw, unit):
    """'45', '45 days', '3 months', 'twelve months' -> (value in the position's unit, note).
    Cross-unit conversion uses the 30-day month / 365-day year convention and says so."""
    m = re.fullmatch(r"\s*([0-9][0-9,]*(?:\.[0-9]+)?|[a-z]+)\s*(business\s+|working\s+)?([a-z]*)\s*", str(raw).lower())
    if not m:
        return None, None
    num = _WORD_NUMS.get(m.group(1)) if m.group(1).isalpha() else float(m.group(1).replace(",", ""))
    if num is None:
        return None, None
    given = _UNIT_SHORT.get(m.group(3), m.group(3))
    # the corpora count calendar time: a period in business days is placed as the same number of
    # calendar days, and the reader is told, because it runs about seven days to every five
    business = BUSINESS_NOTE if m.group(2) else ""
    if not given or given.rstrip("s") == str(unit).rstrip("s"):
        return float(num), business
    if given not in _UNIT_DAYS or str(unit) not in _UNIT_DAYS:
        return None, None
    v = round(num * _UNIT_DAYS[given] / _UNIT_DAYS[str(unit)], 2)
    return v, (f"converted {fmt_val(num)} {given} -> {fmt_val(v)} {unit} "
               "(30-day month / 365-day year convention)") + (". " + business if business else "")


BUSINESS_NOTE = ("read as calendar time: the market figures count calendar days, and a period in "
                 "business days runs longer (about seven calendar days to every five)")
_UNIT_SHORT = {"wk": "weeks", "wks": "weeks", "hr": "hours", "hrs": "hours", "mos": "months"}

# How lawyers abbreviate a governing law, for testing a formulation. A formulation is matched as
# whole words (or the start of one), never as letters inside a word: "NY" is not in "Germany".
FORMULATION_ALIASES = {
    "ny": "new york", "n.y.": "new york", "ca": "california", "calif": "california", "cal": "california",
    "de": "delaware", "del": "delaware", "tx": "texas", "wa": "washington", "ma": "massachusetts",
    "uk": "england", "english": "england", "england & wales": "england and wales",
    "us": "united states", "usa": "united states"}


def match_formulation(keys, raw):
    """The category labels a proposed formulation names, most to least exact: the label itself,
    then labels holding it as whole words, then labels with a word that starts with it."""
    want = " ".join(str(raw).lower().split())
    want = re.sub(r"\s+law$", "", want) or want
    want = FORMULATION_ALIASES.get(want, want)
    if not want:
        return []
    exact = [k for k in keys if k.lower() == want]
    if not exact:      # 'supplier only' names 'supplier-only': a hyphen is not a difference
        exact = [k for k in keys if k.lower().replace("-", " ") == want.replace("-", " ")]
    if exact:
        return exact
    # labels are hyphenated ('12-months-fees') and people type spaces ('12 months')
    want = want.replace("-", " ")
    plain = {k: k.lower().replace("-", " ") for k in keys}
    whole = re.compile(r"(?<![a-z0-9])" + re.escape(want) + r"(?![a-z0-9])")
    # a label that BEGINS with the phrase is the one meant: '12 months' is '12-months-fees',
    # not 'under-12-months-fees', which merely contains it
    begins = [k for k in keys if whole.match(plain[k])]
    if len(begins) == 1:
        return begins
    hit = [k for k in keys if whole.search(plain[k])]
    if hit or len(want) < 3:
        return hit
    start = re.compile(r"(?<![a-z0-9])" + re.escape(want))
    return [k for k in keys if start.search(plain[k])]


PLACE_READS = {
    "in-band": "Inside the ordinary bargaining range — cheap to justify and cheap to grant. "
               "Either side can defend this number as within market.",
    "below-band": "Below the ordinary range — off-market on the short/low side. Whoever "
                  "benefits from a lower figure needs a deal-specific justification.",
    "above-band": "Above the ordinary range — off-market on the long/high side. Whoever "
                  "benefits from a higher figure needs a deal-specific justification.",
    "below-range": "Outside everything the corpus parsed, on the low side — an outlier ask.",
    "above-range": "Outside everything the corpus parsed, on the high side — an outlier ask.",
}


def place_value(s, v):
    """Where a proposed magnitude sits against a (gate-cleared) distribution stratum. Only
    the index's own statistics are used: quartiles, range, and the focal-value table — no
    interpolated percentile is ever produced."""
    if v < s["min"]:
        zone, where = "below-range", f"below every parsed value (minimum {fmt_val(s['min'])})"
    elif v > s["max"]:
        zone, where = "above-range", f"above every parsed value (maximum {fmt_val(s['max'])})"
    elif v < s["p25"]:
        zone, where = "below-band", f"in the bottom quarter (below p25 = {fmt_val(s['p25'])})"
    elif v > s["p75"]:
        zone, where = "above-band", f"in the top quarter (above p75 = {fmt_val(s['p75'])})"
    else:
        side = ("at the median" if v == s["p50"] else
                "below the median" if v < s["p50"] else "above the median")
        zone = "in-band"
        where = (f"inside the ordinary band, {side} "
                 f"(p25 {fmt_val(s['p25'])} / p50 {fmt_val(s['p50'])} / p75 {fmt_val(s['p75'])})")
    out = {"zone": zone, "where": where, "in_band": zone == "in-band"}
    tv = s.get("top_values") or []
    n = s.get("n_parsed") or 0
    hit = next((k for val, k in tv if float(val) == float(v)), None)
    if hit and n:
        rank = sorted((k for _, k in tv), reverse=True).index(hit) + 1
        out["focal"] = {"count": hit, "share": round(hit / n, 4), "rank": rank}
    elif tv:
        near = sorted(tv, key=lambda vk: abs(float(vk[0]) - v))[:2]
        out["nearest_focal"] = [{"value": val, "count": k, "share": round(k / n, 4)}
                                for val, k in sorted(near, key=lambda vk: vk[0])]
    out["read"] = PLACE_READS[zone]
    return out


def _prefer_kinds(ix, hits, prefer_kinds):
    """Narrow a hit list to the kinds a command can use (check wants magnitudes)."""
    if len(hits) > 1 and prefer_kinds:
        narrowed = [h for h in hits if ix["positions"][h]["kind"] in prefer_kinds]
        if not narrowed:
            # a presence hit may carry a magnitude twin by back-link
            narrowed = [o for o, op in ix["positions"].items()
                        if op["kind"] in prefer_kinds and op.get("source_presence_position") in hits]
        hits = narrowed or hits
    if len(hits) == 1 and prefer_kinds and ix["positions"][hits[0]]["kind"] not in prefer_kinds:
        twins = [o for o, op in ix["positions"].items()
                 if op["kind"] in prefer_kinds and op.get("source_presence_position") == hits[0]]
        if len(twins) == 1:
            hits = twins
    return hits


def value_kinds(raw_value):
    """The kinds of position a proposed value can be tested against, most likely first: a bare
    number ('99.9', '45 days') is a question for a magnitude, so where a term reaches a
    magnitude and a formulation ('uptime': the percentage, and what the SLA obliges) the
    magnitude answers; anything else, and a number no magnitude takes, tries both."""
    both = ("distribution", "categorical")
    if raw_value is not None and re.match(r"\s*[0-9]", str(raw_value)):
        return (("distribution",), both)
    return (both,)


def _no_match(ix, term):
    gap = known_gap(ix, term)
    if gap:
        return {"gate": "NO_MATCH", "did_you_mean": [], "known_gap": gap_payload(gap)}
    return {"gate": "NO_MATCH", "did_you_mean": suggest(ix, term)}


def resolve_one(ix, term, prefer_kinds=None):
    """(pid, None) on a unique resolution, else (None, {'gate': ..., ...}). prefer_kinds
    narrows an ambiguous hit list to the kinds a command can use (check wants magnitudes)."""
    hits = [h for h in resolve(ix, term, lenses=False) if not is_census(ix, ix["positions"][h])]
    hits = _prefer_kinds(ix, hits, prefer_kinds)
    if not hits:
        return None, _no_match(ix, term)
    if len(hits) > 1:
        return None, {"gate": "AMBIGUOUS", "matches": hits}
    return hits[0], None


def _states_a_figure(ix, pid, stratum):
    p = ix["positions"][pid]
    return stratum in p["strata"] and build_query_payload(ix, pid, p, stratum)[0]["gate"] == "OK"


def resolve_issue(ix, term, stratum="all", prefer_kinds=None, context=None):
    """resolve_one for a deal-sheet row: (pid, error, notes). Two things are added, and each
    is recorded in the notes so the row can say what was done:

      * a context (`brief --context`) narrows the candidates exactly as `query --context` does;
      * candidates that are all lenses on ONE provision (data/concepts.yaml), of which only one
        can state a figure in this stratum, resolve to that one. A lens the gate withholds is
        not a choice between figures, so nothing is chosen for the user; the lenses left out
        are named.

    Lenses that can each state a figure stay AMBIGUOUS: which one fits the deal is the user's
    call, and the error names the contexts that would settle it."""
    notes = {}
    hits = [h for h in resolve(ix, term, context, lenses=False) if not is_census(ix, ix["positions"][h])]
    hits, note = narrow_to_context(ix, hits, term, context)
    if note:
        notes["context_note"] = note
    hits = _prefer_kinds(ix, hits, prefer_kinds)
    if not hits:
        return None, _no_match(ix, term), notes
    if len(hits) > 1:
        # a position and its own details ('sla credits' and 'sla credits: sole remedy', one
        # corpus): the bare term asks about the position; the details are named in the notes
        base = [h for h in hits if all(o == h or (o.startswith(h + "-") and ix["positions"][o]["corpus"]
                                                  == ix["positions"][h]["corpus"]) for o in hits)]
        if len(base) == 1:
            notes["details_not_shown"] = [h for h in hits if h != base[0]]
            return base[0], None, notes
        concept = shared_concept(ix, hits)
        if concept:
            usable = [h for h in hits if _states_a_figure(ix, h, stratum)]
            if len(usable) == 1:
                notes["lens_fallback"] = {"concept": concept,
                                          "no_figure": [h for h in hits if h != usable[0]]}
                return usable[0], None, notes
        err = {"gate": "AMBIGUOUS", "matches": hits}
        if concept:
            err["concept"] = concept
        narrow = contexts_of(ix, hits)
        if narrow:
            err["narrow_with_context"] = narrow
        return None, err, notes
    return hits[0], None, notes


def other_lenses_with_a_figure(ix, pid):
    """Gated one-liners for the other lenses on the same provision that can state a figure:
    shown beside a row this lens cannot state. A pointer for a second look, never a
    substitute figure."""
    out = []
    for o in concept_siblings(ix, pid):
        d = sibling_summary(ix, o)
        if d["gate"] == "OK":
            op = ix["positions"][o]
            out.append({"position": o, "corpus": ix["corpora"][op["corpus"]]["name"],
                        "measurement": measurement_of(ix, op), "summary": d["summary"]})
    return out


def build_check_payload(ix, term, raw_value, stratum):
    for kinds in value_kinds(raw_value):
        pid, err = resolve_one(ix, term, prefer_kinds=kinds)
        if pid and ix["positions"][pid]["kind"] in kinds:
            break
    base = {"command": "check", "term": term, "value": raw_value, "stratum": stratum}
    if err:
        return base | err, (2 if err["gate"] == "NO_MATCH" else 3)
    p = ix["positions"][pid]
    if p["kind"] not in ("distribution", "categorical"):
        return base | {"gate": "NOT_A_MAGNITUDE", "position": pid,
                       "note": "check tests a number or formulation against a distribution or "
                               "categorical position; this is a presence position — use query."}, 2
    if stratum not in p["strata"]:
        return base | {"gate": "NO_SUCH_STRATUM", "position": pid,
                       "available": list(p["strata"])}, 2
    q, rc = build_query_payload(ix, pid, p, stratum)
    base |= {"position": pid, "kind": p["kind"], "short_description": p["short_description"],
             "corpus": q["corpus"], "gate": q["gate"]}
    if q["gate"] != "OK":
        return base | {k: q[k] for k in ("note", "n", "n_parsed") if k in q}, rc
    s = q["stats"]
    if p["kind"] == "distribution":
        v, note = parse_value(raw_value, s["unit"])
        if v is None:
            return base | {"gate": "UNPARSEABLE_VALUE",
                           "note": f"Could not read '{raw_value}' as a number of {s['unit']}."}, 2
        base |= {"value_in_unit": v, "unit": s["unit"],
                 "market": {k: s[k] for k in ("p25", "p50", "p75", "min", "max", "n_parsed",
                                              "n_present", "coverage") if k in s},
                 "placement": place_value(s, v),
                 "missingness_caution": q.get("missingness_caution", False)}
        if note:
            base["conversion_note"] = note
        if q.get("base_rate"):
            base["base_rate"] = q["base_rate"]
        return base, 0
    # categorical: match the proposed formulation against the category labels
    ranked = sorted(s["counts"].items(), key=lambda kv: -kv[1])
    cands = match_formulation([k for k, _ in ranked], raw_value)
    if len(cands) != 1:
        return base | {"gate": "NO_SUCH_VALUE" if not cands else "AMBIGUOUS_VALUE",
                       "matches": cands, "available": [k for k, _ in ranked]}, 2 if not cands else 3
    k = cands[0]
    cnt = s["counts"][k]
    rank = [c for _, c in ranked].index(cnt) + 1
    share = cnt / s["n"]
    base |= {"matched_value": k, "count": cnt, "n": s["n"], "share": round(share, 4),
             "rank": rank, "of": len(ranked), "modal": q["modal"],
             "read": ("The modal formulation — the default drafting anchor." if rank == 1 else
                      "A minority formulation — needs a deal-specific reason; the modal "
                      f"formulation is '{q['modal']['value']}'.")}
    return base, 0


def cmd_check(ix, term, raw_value, stratum, as_json=False):
    d, rc = build_check_payload(ix, term, raw_value, stratum)
    if as_json:
        emit_json(d)
        return rc
    g = d["gate"]
    if g == "NO_MATCH" and d.get("known_gap"):
        print_gap(ix, term, d["known_gap"])
        return rc
    if g == "NO_MATCH":
        print(f"NO MATCH: '{term}' does not match any indexed magnitude or formulation position.")
        for pid in d.get("did_you_mean", []):
            print(f"  did you mean {pid}: {ix['positions'][pid].get('short_description', '')}")
        return rc
    if g == "AMBIGUOUS":
        print(f"AMBIGUOUS: '{term}' matches {len(d['matches'])} positions — disambiguate:")
        for pid in d["matches"]:
            print(f"  {pid}: {ix['positions'][pid].get('short_description', '')} — {_amb_summary(ix, pid)}")
        return rc
    if g != "OK":
        print(f"{g.replace('_', ' ')}: " + (d.get("note") or
              (f"'{raw_value}' — available: " + "; ".join(d.get("matches") or d.get("available", [])))))
        return rc
    c = d["corpus"]
    print(f"CHECK  '{raw_value}' against {d['position']} — {d['short_description']}")
    print(f"CORPUS  {c['name']} ({c['contract_type']}; measurement: {c['measurement']}), "
          f"stratum {stratum}")
    if d["kind"] == "distribution":
        m, pl = d["market"], d["placement"]
        if d.get("conversion_note"):
            print(f"NOTE  {d['conversion_note']}")
        print(f"MARKET  p25={fmt_val(m['p25'])} / p50={fmt_val(m['p50'])} / p75={fmt_val(m['p75'])} "
              f"{d['unit']} (range {fmt_val(m['min'])}-{fmt_val(m['max'])}, parsed n={m['n_parsed']})")
        print(f"PLACEMENT  {fmt_val(d['value_in_unit'])} {d['unit']} sits {pl['where']}")
        if pl.get("focal"):
            f = pl["focal"]
            print(f"FOCAL  a recurring market number: ×{f['count']} ({f['share']:.0%} of parsed "
                  f"values), rank {f['rank']} among focal values")
        elif pl.get("nearest_focal"):
            print("FOCAL  not a recurring market number; nearest focal values: " + ", ".join(
                f"{fmt_val(x['value'])} (×{x['count']}, {x['share']:.0%})" for x in pl["nearest_focal"])
                + " — drafters anchor on focal numbers, so expect a counter at one of them")
        if d.get("base_rate") and d["base_rate"].get("prevalence") is not None:
            print(f"BASE RATE  the underlying provision appears in {d['base_rate']['prevalence']:.1%} "
                  f"of the stratum (n={d['base_rate']['n']})")
        if d.get("missingness_caution"):
            print("MISSINGNESS CAUTION  parse coverage is below 50% — the placement describes the "
                  "parseable subset only.")
        print(f"READ  {pl['read']}")
    else:
        print(f"FORMULATION  '{d['matched_value']}': {d['count']}/{d['n']} ({d['share']:.1%}), "
              f"rank {d['rank']} of {d['of']}; modal is '{d['modal']['value']}' "
              f"({d['modal']['count']}/{d['n']})")
        print(f"READ  {d['read']}")
    return rc


def parse_issue(spec):
    """'TERM[@stratum][=VALUE]' -> (term, stratum, value)."""
    value = None
    if "=" in spec:
        spec, value = spec.rsplit("=", 1)
    stratum = "all"
    if "@" in spec:
        spec, stratum = spec.rsplit("@", 1)
    return spec.strip(), stratum.strip() or "all", (value.strip() if value else None)


def build_brief_payload(ix, asks, resists, context=None):
    """One gated row per issue on the table. A row that cannot be stated (no match,
    ambiguous, insufficient) stays in the brief as an explicit hole — an issues list that
    silently drops its unsupported items overstates how much of the deal the data covers."""
    rows = []
    for posture, specs in (("ask", asks), ("resist", resists)):
        for spec in specs:
            term, stratum, value = parse_issue(spec)
            row = {"input": spec, "posture": posture, "stratum": stratum}
            for kinds in (value_kinds(value) if value else (None,)):
                pid, err, notes = resolve_issue(ix, term, stratum, context=context, prefer_kinds=kinds)
                if pid and (not kinds or ix["positions"][pid]["kind"] in kinds):
                    break
            row |= notes
            if err:
                rows.append(row | err)
                continue
            p = ix["positions"][pid]
            if stratum == "all" and not value:
                # a figure that defers to a closer-fit lens makes no call of its own (hard rule
                # 4): where exactly one such lens is in play, the row is read from it, and says so
                closer = [o for o in read_deferred_to(ix, pid, p, p["strata"].get("all"))
                          if not context or in_context(ix, o, context)]
                if len(closer) == 1:
                    prev0, _ci0, n0, _c0 = prevalence_of(p, p["strata"]["all"])
                    row["followed_from"] = {"position": pid, "corpus": ix["corpora"][p["corpus"]]["name"],
                                            "prevalence": prev0, "n": n0}
                    pid = closer[0]
                    p = ix["positions"][pid]
            row |= {"position": pid, "kind": p["kind"],
                    "short_description": p["short_description"],
                    "corpus": ix["corpora"][p["corpus"]]["name"],
                    "measurement": measurement_of(ix, p)}
            if stratum not in p["strata"]:
                rows.append(row | {"gate": "NO_SUCH_STRATUM", "available": list(p["strata"])})
                continue
            q, _ = build_query_payload(ix, pid, p, stratum)
            row["gate"] = q["gate"]
            if q["gate"] != "OK":
                row |= {k: q[k] for k in ("note", "n", "n_parsed") if k in q}
                others = other_lenses_with_a_figure(ix, pid)
                if others:
                    row["other_lenses"] = others
                rows.append(row)
                continue
            if q.get("lens_divergence"):
                row["lens_divergence"] = q["lens_divergence"]
            s = q["stats"]
            if p["kind"] in ("presence", "presence-nli"):
                prev, ci, n, _c = prevalence_of(p, s)
                pb = q["postures"][posture]
                if q.get("floor"):
                    row["floor"] = True
                    row["floor_kind"] = q["floor_kind"]
                row |= {"prevalence": prev, "wilson95": ci, "n": n,
                        "band": q["negotiation_band"], "leverage": pb["leverage"],
                        "say": pb["framing"]["say"], "avoid": pb["framing"]["avoid"]}
                for k in ("band_edge", "divergence", "caveat", "read_deferred_to"):
                    if q.get(k):
                        row[k] = q[k]
                if s.get("not_applicable"):
                    row["conditional"] = True
            elif p["kind"] == "distribution":
                row |= {k: s[k] for k in ("p25", "p50", "p75", "unit", "n_parsed")}
                row["missingness_caution"] = q.get("missingness_caution", False)
                if value:
                    v, note = parse_value(value, s["unit"])
                    if v is None:
                        row["gate"] = "UNPARSEABLE_VALUE"
                    else:
                        pl = place_value(s, v)
                        row |= {"value": v, "placement": pl,
                                "leverage": "in-band" if pl["in_band"] else "off-band"}
            else:
                row |= {"modal": q["modal"], "n": s["n"]}
                if value:
                    c, _rc = build_check_payload(ix, pid, value, stratum)
                    if c["gate"] == "OK":
                        row |= {"value": c["matched_value"], "share": c["share"], "rank": c["rank"],
                                "leverage": "modal" if c["rank"] == 1 else "minority-formulation"}
                    else:
                        row["gate"] = c["gate"]
            rows.append(row)
    order = {"strong": 0, "in-band": 1, "modal": 1, "contested": 2, "minority-formulation": 3,
             "off-band": 3, "weak": 4}
    rows.sort(key=lambda r: (r.get("gate") != "OK", order.get(r.get("leverage"), 5)))
    ok = [r for r in rows if r.get("gate") == "OK"]
    summary = {k: sum(1 for r in ok if r.get("leverage") == k) for k in ("strong", "contested", "weak")}
    summary["unsupported"] = len(rows) - len(ok)
    out = {"command": "brief", "built": str(ix.get("built")), "rows": rows, "summary": summary}
    if context:
        out["context"] = context
    return out, (0 if len(ok) == len(rows) else 5)


def _brief_figure(r):
    if r.get("gate") != "OK":
        g = r.get("gate", "?")
        if g == "AMBIGUOUS":
            t = "AMBIGUOUS: " + ", ".join(r["matches"])
            if r.get("concept"):
                t += " — one provision, several lenses that each state a figure; pick the lens that fits the deal"
            if r.get("narrow_with_context"):
                t += " (--context " + " | ".join(r["narrow_with_context"]) + ", or name one by id)"
            return t
        if g == "NO_MATCH" and r.get("known_gap"):
            kg = r["known_gap"]
            return f"KNOWN GAP — {kg['title']}: the index does not measure this; no empirical claim" + (
                f" (nearest, measuring something different: {', '.join(kg['related'][:3])})"
                if kg.get("related") else "")
        if g == "NO_MATCH":
            return "NO MATCH — outside the index; no empirical claim" + (
                f" (nearest: {', '.join(r['did_you_mean'][:3])})" if r.get("did_you_mean") else "")
        if g == "INSUFFICIENT":
            t = "INSUFFICIENT — no figure can be stated from this stratum"
            for o in r.get("other_lenses", []):
                t += (f"; another lens on the same provision states one — {o['position']} [{o['corpus']}, "
                      f"{o['measurement']}]: {o['summary']} (a different kind of document: not this "
                      "lens's figure; ask for it by id)")
            return t
        return g.replace("_", " ")
    if r["kind"] in ("presence", "presence-nli"):
        ci = r["wilson95"]
        if r.get("floor"):
            how = "found by a keyword screen" if r.get("floor_kind") == "screened" else "declared"
            return f"at least {r['prevalence']:.1%} {how} (a FLOOR, not an estimate) n={r['n']}"
        return (f"{r['prevalence']:.1%} [{ci[0]:.1%}-{ci[1]:.1%}] n={r['n']}"
                + (" (of documents WITH the underlying provision)" if r.get("conditional") else ""))
    if r["kind"] == "distribution":
        t = (f"p25/p50/p75 = {fmt_val(r['p25'])}/{fmt_val(r['p50'])}/{fmt_val(r['p75'])} {r['unit']} "
             f"(parsed n={r['n_parsed']})")
        if "value" in r:
            t += f"; your {fmt_val(r['value'])} sits {r['placement']['where']}"
        return t
    t = f"modal '{r['modal']['value']}' {r['modal']['count']}/{r['n']}"
    if "value" in r:
        t += f"; '{r['value']}' is {r['share']:.1%}, rank {r['rank']}"
    return t


def cmd_brief(ix, asks, resists, fmt="text", context=None):
    d, rc = build_brief_payload(ix, asks, resists, context=context)
    if fmt == "json":
        emit_json(d)
        return rc
    sm = d["summary"]
    head = (f"{sm['strong']} strong / {sm['contested']} contested / {sm['weak']} weak"
            + (f" / {sm['unsupported']} without empirical support" if sm["unsupported"] else ""))
    verb = {"ask": "you propose", "resist": "you resist"}
    if fmt == "md":
        print("**Deal sheet — internal calibration only; never quote figures to a counterparty**\n")
        print(f"{head} · index built {d['built']}"
              + (f" · read for {CONTEXTS[context][0]}" if context else "") + "\n")
        print("| Issue | You | Leverage | Market figure | Stratum · lens |")
        print("|---|---|---|---|---|")
        for r in d["rows"]:
            name = r.get("short_description", r["input"])
            print(f"| {name} | {verb[r['posture']].split()[1]} | "
                  f"{(r.get('leverage') or '—').upper()} | {_brief_figure(r)} | "
                  f"{r['stratum']} · {r.get('corpus', '—')} ({r.get('measurement', '—')}) |")
        flags = [r for r in d["rows"] if r.get("short_description") and _brief_flags(r)]
        if flags:
            print("\nFlags:")
            for r in flags:
                print(f"- {r['short_description']}: " + "; ".join(_brief_flags(r)))
        return rc
    print(f"DEAL SHEET  {head}  (index built {d['built']})")
    print("INTERNAL CALIBRATION ONLY — never quote figures, intervals, or corpus names to a counterparty.")
    if context:
        print(f"CONTEXT  {context}: {CONTEXTS[context][0]} — narrows which lens answers; it never changes a figure")
    for r in d["rows"]:
        name = r.get("short_description", r["input"])
        lev = (r.get("leverage") or "—").upper()
        print(f"\n[{lev}] {name} — {verb[r['posture']]}"
              + (f"  ({r['position']}, {r['stratum']}; {r['corpus']}, {r['measurement']})"
                 if r.get("position") else ""))
        print(f"  MARKET  {_brief_figure(r)}")
        for f in _brief_flags(r):
            print(f"  FLAG  {f}")
        if r.get("say"):
            print(f"  SAY  {r['say']}")
            print(f"  AVOID  {r['avoid']}")
        elif r.get("placement"):
            print(f"  READ  {r['placement']['read']}")
    return rc


def _brief_flags(r):
    out = []
    if r.get("followed_from"):
        f = r["followed_from"]
        out.append(f"read from the closer-fit lens: '{r['input'].split('@')[0].split('=')[0]}' first matched "
                   f"{f['position']} [{f['corpus']}] ({f['prevalence']:.1%}, n={f['n']}), which makes no call "
                   "of its own while this lens lands in another band")
    if r.get("lens_fallback"):
        out.append("the only lens on this provision that can state a figure here; no figure from "
                   + ", ".join(r["lens_fallback"]["no_figure"])
                   + " (below the gate) — say which kind of document this figure describes")
    if r.get("context_note"):
        out.append(r["context_note"])
    if r.get("details_not_shown"):
        out.append("read as the provision itself; its details are separate rows if wanted: "
                   + ", ".join(r["details_not_shown"]))
    if r.get("caveat"):
        out.append(r["caveat"])
    if r.get("read_deferred_to"):
        out.append("no call from this lens — a closer-fit lens lands in another band; read "
                   f"leverage and wording from {', '.join(r['read_deferred_to'])}")
    if r.get("band_edge"):
        out.append(f"interval spans the {r['band_edge']['line']:.0%} framing line — leverage and "
                   "framing use the conservative band")
    for dv in r.get("divergence", []):
        out.append(f"stratum '{dv['stratum']}' diverges: {dv['prevalence']:.1%} (n={dv['n']})")
    if r.get("missingness_caution"):
        out.append("parse coverage below 50% — percentiles describe the parseable subset only")
    for ld in r.get("lens_divergence", []):
        out.append(f"another lens makes a different call — {ld['position']} [{ld['corpus']}, "
                   f"{ld['measurement']}]: {_other_call(ld)}, where this row reads "
                   f"{ld['this_lens']}; pick the lens that fits the deal")
    return out


# ---------- counterparty view: one vendor's paper against the market, and what it signed ----------

_CORPORATE = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|company|co|plc|pbc|gmbh|sa|ag|"
                        r"pty|pte|opco|holdings|technologies|systems)\b\.?", re.I)
# statuses with nothing to compare: unread, not applicable, or a figure the filer omitted
VENDOR_UNREAD = ("unclear", "not-applicable", "not-assessed", "not_applicable", "not_assessed",
                 "redacted")
OPENING_CAVEAT = ("The opening paper is the vendor's CURRENT public terms; a signed deal may "
                  "predate them and may be a different kind of agreement. A difference is a "
                  "pointer to read the signed text, not proof of a concession. Named cases, "
                  "never counted and never a rate.")


def party_key(name):
    """A party's name without corporate suffixes or punctuation, for matching across files."""
    return re.sub(r"[^a-z0-9]+", " ", _CORPORATE.sub("", str(name or "").lower())).strip()


_SIDECARS = {}


def _load_sidecar(path, key):
    """A curated file beside the index, parsed once per process (the vendor file is large).
    Missing or unreadable reads as empty: the view then shows less, never a guess."""
    if (path, key) not in _SIDECARS:
        try:
            with open(path) as f:
                val = (_yaml_load(f) or {}).get(key)
        except (OSError, yaml.YAMLError):
            val = None
        _SIDECARS[(path, key)] = val or ([] if key not in ("favours", "higher_favours") else {})
    return _SIDECARS[(path, key)]


def load_favours():
    return _load_sidecar(DEFAULT_VENDOR_VIEW, "favours")


def load_party_direction():
    """(favours, higher_favours) by position id, each 'supplier' or 'customer': the party a
    provision is on the side of when present, and the party a higher number favours. A curated
    reading (data/party-direction.yaml, with the vendor view's sides, where 'vendor' reads
    'supplier'), used only to start a deal-sheet row as proposing or resisting. Never a figure."""
    sides = {"vendor": "supplier", "supplier": "supplier", "customer": "customer"}
    favours = {pid: sides[v] for pid, v in load_favours().items() if v in sides}
    own = _load_sidecar(DEFAULT_PARTY_DIRECTION, "favours")
    favours.update({pid: sides[v] for pid, v in (own if isinstance(own, dict) else {}).items() if v in sides})
    higher = _load_sidecar(DEFAULT_PARTY_DIRECTION, "higher_favours")
    return favours, {pid: sides[v] for pid, v in (higher if isinstance(higher, dict) else {}).items() if v in sides}


def load_signed():
    return [a for a in _load_sidecar(DEFAULT_SIGNED, "agreements") if isinstance(a, dict)]


_QP = {}


def _qp(ix, pid, stratum):
    """build_query_payload, remembered for the life of the process: the vendor view asks for
    the same position and slice once per vendor. Read-only use."""
    key = (id(ix), pid, stratum)
    if key not in _QP:
        _QP[key] = build_query_payload(ix, pid, ix["positions"][pid], stratum)[0]
    return _QP[key]


def vendor_positions(ix):
    """Positions that name the vendors behind their counts (the vendor public-terms corpus)."""
    return {pid: p for pid, p in ix["positions"].items()
            if not is_census(ix, p) and isinstance((p["strata"].get("all") or {}).get("vendors"), dict)}


def vendor_names(ix):
    names = set()
    for p in vendor_positions(ix).values():
        for lst in p["strata"]["all"]["vendors"].values():
            names.update(lst)
    return sorted(names, key=str.lower)


def _vendor_value(ix, pid, p, name, stratum="all"):
    """What the index records for this vendor on this position: a status (presence) or the
    category or value it states. None when the vendor is not in the stratum — or when the
    stratum is gated and the vendor is not among its named cases (the absent and unclear
    lists of a gated stratum stay withheld)."""
    s = p["strata"].get(stratum)
    if not s:
        return None
    q = _qp(ix, pid, stratum)
    if q["gate"] == "OK":
        groups = (s.get("vendors") or {}).items()
    else:
        groups = [(g["label"], g["vendors"]) for g in (q.get("named_cases") or {}).get("groups", [])]
    for label, lst in groups:
        if name in lst:
            return str(label)
    return None


def _vendor_strata(ix, name):
    """The slices of the market this vendor sits in (its segment; AI providers)."""
    found = []
    for p in vendor_positions(ix).values():
        for sname, s in p["strata"].items():
            if sname != "all" and sname not in found and \
                    any(name in lst for lst in (s.get("vendors") or {}).values()):
                found.append(sname)
    return sorted(found)


def resolve_vendor(ix, term):
    """(corpus names matching, signed-agreement vendor names matching). Whole-name match wins;
    otherwise every name containing the term."""
    t = term.lower().strip()
    names = vendor_names(ix)
    exact = [n for n in names if n.lower() == t]
    # initials reach the names people abbreviate ("aws", "gcp")
    initials = [n for n in names if len(t) > 2 and "".join(w[0] for w in re.findall(r"[a-z0-9]+", n.lower())) == t]
    # a name is matched from the start of one of its words, never from inside one: 'sales'
    # reaches Salesforce, but 'box' is not Dropbox - a different company's paper is worse
    # than NO MATCH
    starts = re.compile(r"(?<![a-z0-9])" + re.escape(t)) if t else None
    corpus = exact or [n for n in names if starts and starts.search(n.lower())] or initials
    signed = sorted({str(a.get("vendor")) for a in load_signed()
                     if a.get("vendor") and starts and starts.search(str(a["vendor"]).lower())})
    return corpus, signed


def _signed_for(name, key):
    """Agreements in which this party is the vendor, and those in which it is the buyer."""
    as_vendor, as_buyer = [], []
    for a in load_signed():
        vk = party_key(a.get("corpus_vendor") or a.get("vendor"))
        if a.get("corpus_vendor") == name or (vk and vk == key):
            as_vendor.append(a)
            continue
        bk = party_key(a.get("buyer"))
        if key and (bk == key or bk.startswith(key + " ")):
            as_buyer.append(a)
    return as_vendor, as_buyer


def _field_pid(ix, field):
    for pid in ("vendor-" + field.replace("_", "-"), "vendor-" + field.replace("_", "-") + "-magnitude"):
        if pid in ix["positions"]:
            return pid
    return None


def _signed_status(v):
    if isinstance(v, dict):
        return str(v.get("status") or v.get("value") or "unclear"), v.get("quote")
    return str(v), None


def _agreement_head(a):
    f = a.get("filing") or {}
    m = re.search(r"(19|20)\d\d", str(f.get("filed") or a.get("document_date") or ""))
    return {"agreement": a["agreement"], "kind": a["kind"], "buyer": a.get("buyer"),
            "vendor": a.get("vendor"), "year": int(m.group(0)) if m else None,
            "source": "sec-exhibit" if f else "procurement-record"}


# A State's signed agreement differs from a vendor's public paper partly because the State's own
# law leaves it no choice. Nothing here decides what a State's law requires: a departure is
# marked only where the text RECORDED for it (the quoted clause, or the reader's note of what
# the clause does) itself names a constitution, a code, a public-records act, immunity, an
# appropriation, the Attorney General or the State Auditor. The phrase found is shown, so the
# mark can be checked against the agreement. No mark means no such words were recorded, not
# that the term was freely given.
_LAW_CITED = (re.compile(           # a named instrument first, then a sovereign position
    r"Constitution(?: and the laws)? of the State of \w+|\w+ constitutional and statutory law"
    r"|(?:Texas )?Gov(?:ernment|['’]t) Code(?: [Cc]h(?:apter|\.) ?\d+)?|(?:Section [\d.-]+ of the )?Code of Virginia"
    r"|\d+ TAC §+ ?[\d.]+|(?:Texas )?Public Information Act|Freedom of Information Act"),
    re.compile(r"[Ii]mmunity|not appropriated|Attorney General|State Auditor['’]s Office"))

# which recorded departures speak to a scored field: the field's own word must be in the
# departure's topic or note. Narrow on purpose: a cap is tied to a law only by a departure
# about the cap, not by one about the damages exclusion beside it.
_FIELD_IN_DEPARTURE = {
    "arbitration": r"arbitrat", "class_action_waiver": r"class action",
    "auto_renewal": r"auto-?renew|automatically renew",
    "unilateral_amendment": r"cannot change|unilateral|no changes to",
    "customer_tfc": r"for convenience|terminate for any reason",
    "liability_cap": r"\bcap\b", "cap_basis": r"\bcap\b", "cap_lookback_months": r"\bcap\b",
    "liability_supercap": r"super-?cap", "publicity_rights": r"logo|press release|publicis",
    "governing_law": r"governing[- ]law", "dpa_available": r"data processing",
}


def law_cited(departure):
    """The phrase in a recorded departure that names the State's law or sovereign position, or None."""
    text = " ".join(str(departure.get(k) or "") for k in ("quote", "what"))
    for pat in _LAW_CITED:
        m = pat.search(text)
        if m:
            return m.group(0)
    return None


def state_law_for(a, field):
    """{cited, departure} where a recorded departure about this field names the State's law."""
    pat = _FIELD_IN_DEPARTURE.get(field)
    if not pat or a.get("filing"):
        return None
    for d in a.get("departures") or []:
        if re.search(pat, f"{d.get('topic', '')} {d.get('what', '')}", re.I):
            cited = law_cited(d)
            if cited:
                return {"cited": cited, "departure": str(d.get("topic") or "")}
    return None


def signed_against_opening(ix, a, name, favours):
    """One signed agreement beside the same vendor's opening paper, field by field. `moved`
    lists fields where the two differ and both are readable; direction is given only for
    presence fields with a side in vendor-view.yaml."""
    out = _agreement_head(a) | {"moved": [], "same": [], "not_comparable": []}
    for field, v in (a.get("fields") or {}).items():
        pid = _field_pid(ix, field)
        if not pid:
            continue
        p = ix["positions"][pid]
        signed, quote = _signed_status(v)
        opening = _vendor_value(ix, pid, p, name) if name else None
        row = {"field": field, "position": pid, "label": p["short_description"],
               "opening": opening, "signed": signed}
        if quote:
            row["signed_quote"] = quote
        if opening is None or opening in VENDOR_UNREAD or signed in VENDOR_UNREAD:
            out["not_comparable"].append(row)
        elif opening == signed:
            out["same"].append(row)
        else:
            side = favours.get(pid)
            if side and {opening, signed} == {"present", "absent"}:
                gained = "customer" if (signed == "present") == (side == "customer") else "vendor"
                row["direction"] = "toward-" + gained
            law = state_law_for(a, field)
            if law:
                row["state_law"] = law
            out["moved"].append(row)
    for src, dst in (("departures", "departures"), ("notable_terms", "notable_terms")):
        rows = [{k: str(r[k]) for k in ("topic", "what", "quote") if r.get(k)} for r in a.get(src) or []]
        if src == "departures" and not a.get("filing"):
            for row, r in zip(rows, a.get(src) or []):
                if law_cited(r):
                    row["law_cited"] = law_cited(r)
        if rows:
            out[dst] = rows
    return out


STALE_AFTER_DAYS = 90   # a vendor record older than this is flagged: vendor terms change without notice


def _days_between(earlier, later):
    """Whole days from one ISO date to another, or None when either is missing or unreadable."""
    try:
        return (datetime.date.fromisoformat(str(later)[:10])
                - datetime.date.fromisoformat(str(earlier)[:10])).days
    except (TypeError, ValueError):
        return None


def build_vendor_payload(ix, name):
    """One vendor's public terms read against the market from the customer's seat, then what
    that vendor has signed. Every market figure comes through build_query_payload, so the
    insufficiency gate applies; a vendor's own record is a named case, never a figure."""
    favours = load_favours()
    strata = _vendor_strata(ix, name)
    segment = next((s for s in strata if s.startswith("segment-")), None)
    meta = next((r for r in _load_sidecar(DEFAULT_VENDOR_CORPUS, "vendors")
                 if isinstance(r, dict) and r.get("vendor") == name), {})
    payload = {"command": "vendor", "vendor": name, "built": str(ix.get("built")),
               "strata": strata, "segment": segment,
               "document": {k: str(meta[k]) for k in ("document", "url", "harvested", "document_date")
                            if meta.get(k)},
               "push": [], "holds": [], "terms": [], "unread": []}
    age = _days_between(payload["document"].get("harvested"), payload["built"])
    if age is not None:
        # measured to the build date so the payload is deterministic; the text view and the
        # workbench measure to the day they are read
        payload["document"]["age_days_at_build"] = age
        payload["document"]["stale_at_build"] = age > STALE_AFTER_DAYS
    order = {"strong": 0, "contested": 1, "weak": 2}
    for pid, p in vendor_positions(ix).items():
        own = _vendor_value(ix, pid, p, name)
        if own is None:
            continue
        row = {"position": pid, "label": p["short_description"], "kind": p["kind"], "theirs": own}
        quote = (p.get("vendor_quotes") or {}).get(name)
        if quote and own not in ("absent",) + VENDOR_UNREAD:
            row["quote"] = quote
        if own in VENDOR_UNREAD:
            payload["unread"].append(row)
            continue
        # read against the vendor's own segment where that slice reports, else the whole corpus
        stratum = "all"
        if segment and segment in p["strata"]:
            if _qp(ix, pid, segment)["gate"] == "OK":
                stratum = segment
        q = _qp(ix, pid, stratum)
        row |= {"stratum": stratum, "gate": q["gate"]}
        if p["kind"] in ("presence", "presence-nli"):
            side = favours.get(pid)
            if q["gate"] == "OK":
                prev, ci, n, _c = prevalence_of(p, q["stats"])
                # share_same: how much of the slice stands where this vendor stands
                row |= {"prevalence": prev, "wilson95": ci, "n": n,
                        "share_same": round(prev if own == "present" else 1 - prev, 4)}
                if q["stats"].get("not_applicable"):
                    row["conditional"] = True
            if not side:
                payload["terms"].append(row)
                continue
            on_customer_side = (own == "present") == (side == "customer")
            if on_customer_side:
                payload["holds"].append(row | {"stance": "holds"})
                continue
            stance = "resist" if own == "present" else "ask"
            row["stance"] = stance
            if q["gate"] == "OK":
                pb = q["postures"][stance]
                row |= {"leverage": pb["leverage"], "say": pb["framing"]["say"],
                        "avoid": pb["framing"]["avoid"]}
            payload["push"].append(row)
        else:
            if q["gate"] == "OK":
                c, _rc = build_check_payload(ix, pid, own, stratum)
                if c.get("gate") == "OK":
                    if p["kind"] == "distribution":
                        row |= {"unit": c["unit"], "market": {k: c["market"][k] for k in ("p25", "p50", "p75")
                                                               if k in c["market"]},
                                "placement": c["placement"]}
                    else:
                        row |= {"share": c["share"], "rank": c["rank"], "of": c["of"],
                                "modal": c["modal"], "n": c["n"]}
            payload["terms"].append(row)
    payload["push"].sort(key=lambda r: (order.get(r.get("leverage"), 3), r["label"]))
    payload["holds"].sort(key=lambda r: (r.get("share_same") is None, r.get("share_same") or 0))
    as_vendor, as_buyer = _signed_for(name, party_key(name))
    payload["signed"] = [signed_against_opening(ix, a, name, favours) for a in as_vendor]
    payload["as_buyer"] = [_agreement_head(a) for a in as_buyer]
    # buyer-drafted masters this vendor is a supplier on: named cases, shown by `supplier NAME`
    payload["as_supplier"] = [
        {"agreement": a["agreement"], "buyer": a.get("buyer"), "listed_as": n, "basis": b}
        for e in supplier_directory().values() if e["corpus_vendor"] == name
        for a, n, b, _ in e["masters"]]
    if payload["signed"]:
        payload["signed_note"] = OPENING_CAVEAT
    return payload


def build_signed_only_payload(ix, vendor_name):
    """A counterparty with no public terms in the corpus: only what it signed, as cases."""
    key = party_key(vendor_name)
    ags = [a for a in load_signed() if party_key(a.get("vendor")) == key]
    return {"command": "vendor", "vendor": vendor_name, "built": str(ix.get("built")),
            "in_corpus": False,
            "note": "No public terms for this vendor are in the corpus, so there is no opening "
                    "paper to read against the market. Signed agreements only: named cases, "
                    "never counted and never a rate.",
            "signed": [signed_against_opening(ix, a, None, {}) for a in ags]}


def _pct(x):
    return f"{x * 100:.1f}%"


def _vendor_fig(r):
    if r.get("gate") != "OK":
        return "market: INSUFFICIENT — no figure can be stated"
    if "prevalence" in r:
        cond = " of those it applies to" if r.get("conditional") else ""
        return (f"market: {_pct(r['prevalence'])} have it{cond} "
                f"[{_pct(r['wilson95'][0])}-{_pct(r['wilson95'][1])}] n={r['n']}, {r['stratum']}")
    if "placement" in r:
        m = r["market"]
        return (f"market: p25/p50/p75 = {m.get('p25'):g}/{m.get('p50'):g}/{m.get('p75'):g} {r['unit']}, "
                f"{r['stratum']} — theirs is {'inside' if r['placement']['in_band'] else 'OUTSIDE'} "
                "the ordinary band")
    if "share" in r:
        return (f"market: {_pct(r['share'])} use this formulation (rank {r['rank']} of {r['of']}; "
                f"modal '{r['modal']['value']}'), n={r['n']}, {r['stratum']}")
    return "market: no placement available"


def _state_law_line(law):
    return (f"STATE'S LAW  the recorded text ties this to the State's law or sovereign position (\"{law['cited']}\", "
            f"under \"{law['departure']}\"): not a concession a commercial buyer can cite")


def _print_signed(payload):
    for g in payload.get("signed") or []:
        tag = "SEC-filed exhibit" if g["source"] == "sec-exhibit" else "public procurement record"
        if g["source"] != "sec-exhibit":
            tag += {"vendor-negotiated": ", the vendor's paper as negotiated", "buyer-paper": ", the buyer's paper",
                    "buyer-master": ", the buyer's master"}.get(g.get("kind"), "")
        yr = f", {g['year']}" if g.get("year") else ""
        print(f"\n  {g['agreement']}  [{tag}{yr}; buyer: {g.get('buyer')}]")
        for r in g["moved"]:
            d = {"toward-customer": " — toward the customer", "toward-vendor": " — toward the vendor"}.get(
                r.get("direction"), "")
            print(f"    MOVED  {r['label']}: opening {r['opening']} -> signed {r['signed']}{d}")
            if r.get("signed_quote"):
                print(f"           \"{r['signed_quote']}\"")
            if r.get("state_law"):
                print(f"           {_state_law_line(r['state_law'])}")
        if g["same"]:
            print(f"    SAME   {'; '.join(r['label'] + ' (' + r['signed'] + ')' for r in g['same'])}")
        if g["not_comparable"]:
            shown = [f"{r['label']} (signed: {r['signed']})" for r in g["not_comparable"]
                     if r["signed"] not in VENDOR_UNREAD]
            if shown:
                print(f"    SIGNED, no opening position to compare  {'; '.join(shown)}")
        for key, label in (("departures", "DEPARTURES from vendor paper"), ("notable_terms", "NOTABLE TERMS")):
            if g.get(key):
                print(f"    {label}  {'; '.join(r['topic'] for r in g[key] if r.get('topic'))}")
                tied = [f"{r['topic']} (\"{r['law_cited']}\")" for r in g[key] if r.get("law_cited")]
                if tied:
                    print("    OF THOSE, TIED TO THE STATE'S LAW OR SOVEREIGN POSITION by the words recorded "
                          f"(not concessions a commercial buyer can cite)  {'; '.join(tied)}")


_PUBLIC_BUYER = (            # file, list key, what a row is, the script whose `show` prints them
    ("vendor-gsa-readings.yaml", "readings", "GSA-approved supplier agreement", "vendor_gsa.py"),
    ("vendor-gcloud-readings.yaml", "readings", "G-Cloud 15 supplier terms", "vendor_gcloud.py"),
    ("vendor-uk-readings.yaml", "readings", "contract signed with a UK public body", "vendor_uk.py"),
    ("vendor-uk-orderforms.yaml", "entries", "G-Cloud order form (its liability row)", "vendor_uk_orderforms.py"))

# WHY a public buyer's copy of a vendor's paper reads differently from the vendor's public terms.
# Only the first is something the vendor can be said to have agreed for this buyer; the others
# are differences a commercial buyer cannot cite as a concession. Each rests on what the
# readings files record (the regulation's fields, whose paper it is, whether a quote stands
# behind the call), never on a view of what a buyer's law requires.
PUBLIC_BASIS = {
    "vendor-paper": "the vendor's own paper reads differently for this buyer",
    "rule": "required of every supplier by GSAR 552.212-4(w): the regulation, not a concession",
    "buyer-paper": "the buyer's or the framework's terms sit above the vendor's: their paper, not the vendor rewriting its own",
    "not-in-file": "a customer protection missing from this file with no quote behind it: usually in a schedule not attached, not withdrawn",
}
_BASIS_ORDER = ("vendor-paper", "rule", "buyer-paper", "not-in-file")
_BASIS_SHORT = {"rule": "federal rule, every supplier", "buyer-paper": "the buyer's or framework's paper",
                "not-in-file": "missing from the file, no quote"}


def public_moves_of(ix, r, favours):
    """The fields on which one public-buyer reading differs from the same vendor's corpus
    record, each with its basis (PUBLIC_BASIS). Direction is given only for a present/absent
    swap on a field with a side, and only where the vendor's own paper moved: a term the
    regulation removes or the buyer's paper supplies has no direction to credit to anyone."""
    rule, paper, out = set(r.get("federal_rule") or []), r.get("paper"), []
    for f, how in (r.get("against_corpus_record") or {}).items():
        if not str(how).startswith("moved: "):
            continue
        opening, _, theirs = str(how)[7:].partition(" -> ")
        pid = _field_pid(ix, f)
        row = {"field": f, "label": ix["positions"][pid]["short_description"] if pid else f.replace("_", " "),
               "opening": opening, "public": theirs}
        if pid:
            row["position"] = pid
        cell = (r.get("fields") or {}).get(f)
        if isinstance(cell, dict) and cell.get("quote"):
            row["quote"] = str(cell["quote"])
        gained = None
        side = favours.get(pid) if pid else None
        if side and {opening, theirs} == {"present", "absent"}:
            gained = "customer" if (theirs == "present") == (side == "customer") else "vendor"
        if f in rule:
            row["basis"] = "rule"
        elif gained == "vendor" and theirs == "absent":
            row["basis"] = "not-in-file"
        elif paper in ("framework", "buyer"):
            row["basis"] = "buyer-paper"
        else:
            row["basis"] = "vendor-paper"
            if gained:
                row["direction"] = "toward-" + gained
        out.append(row)
    return sorted(out, key=lambda x: _BASIS_ORDER.index(x["basis"]))


def _limb(limb):
    """The figures one limb of an order form's liability row states, as written: a percentage
    is of the charges, as the row defines them."""
    return " / ".join([f"{x}% of charges" for x in limb.get("pct", [])] + [f"£{x:,}" for x in limb.get("gbp", [])]
                      + [f"${x:,}" for x in limb.get("usd", [])])


ORDER_FORMS_SHOWN = 8


def _public_hits(name, fname, rows):
    key = party_key(name)
    return [r for r in _load_sidecar(os.path.join(os.path.dirname(DEFAULT_SIGNED), fname), rows)
            if isinstance(r, dict) and any(
                k and (k == key or k.startswith(key + " ") or key.startswith(k + " "))
                for k in (party_key(r.get("vendor")), party_key(r.get("supplier"))))]


def public_buyer_cases(name, ix=None):
    """Where else the repository holds this vendor's paper: terms a public buyer approved or
    signed. Named cases and the command that prints them whole; never a figure. They are read
    from their own files, which the index does not carry. With the index, each case that was
    set beside the vendor's corpus record lists what differs and why (public_moves_of)."""
    out = []
    if not party_key(name):
        return out
    favours = load_favours() if ix else {}
    for fname, rows, what, script in _PUBLIC_BUYER:
        hits = _public_hits(name, fname, rows)
        if not hits:
            continue
        vendor = sorted({str(r.get("vendor")) for r in hits})[0]
        case = {"what": what, "cases": len(hits), "vendor": vendor,
                "command": f'python3 scripts/{script} show "{vendor}"'}
        if ix and rows == "readings":
            case["agreements"] = [{k: v for k, v in {
                "title": str(r.get("title") or ""), "buyer": r.get("buyer"), "awarded": r.get("awarded"),
                "paper": r.get("paper"), "form": r.get("form"), "url": r.get("url"),
                "compared": bool(r.get("corpus_record")),
                "same": sum(v == "same" for v in (r.get("against_corpus_record") or {}).values()),
                "moves": public_moves_of(ix, r, favours)}.items() if v not in (None, "")} for r in hits]
        elif ix:
            # one row a contract: the cap in each limb as the form states it. A row with no
            # figure is blacked out or states its cap in words: it is named, never guessed
            case["at_framework_default"] = sum(bool(e.get("default_other")) for e in hits)
            case["order_forms"] = [{k: v for k, v in {
                "buyer": e.get("buyer"), "awarded": str(e.get("awarded") or ""), "framework": e.get("framework"),
                "other": _limb(e["limbs"]["other"]), "buyer_data": _limb(e["limbs"]["buyer_data"]),
                "property": _limb(e["limbs"]["property"]), "framework_default": bool(e.get("default_other")),
                "redacted": bool(e.get("redacted")), "url": e.get("url")}.items() if v not in (None, "", False)}
                for e in sorted(hits, key=lambda e: str(e.get("awarded") or ""), reverse=True)]
        out.append(case)
    return out


def _print_public_buyer(cases):
    if not cases:
        return
    print("\nPUBLIC-BUYER CASES  the same vendor's paper as a public buyer approved or signed it "
          "(named cases, never a rate; also on the vendor's workbench page)")
    print("NOTE  A public buyer's copy differs for several reasons, and only one is the vendor's doing. "
          "THE VENDOR'S PAPER DIFFERS lists where its own agreement reads differently for this buyer: "
          "the only kind worth citing, as a pointer to read the quoted text (a public buyer's leverage "
          "is not yours). NOT A CONCESSION lists what the regulation, the buyer's paper or a thin "
          "file accounts for.")
    for c in cases:
        if "agreements" not in c:
            forms = c.get("order_forms") or []
            stated = [e for e in forms if not e.get("framework_default") and (e.get("other") or e.get("buyer_data") or e.get("property"))]
            print(f"\n  {c['cases']} × {c['what']}: {len(stated)} state their own cap, "
                  f"{c.get('at_framework_default', 0)} keep the framework's default, "
                  f"{len(forms) - len(stated) - c.get('at_framework_default', 0)} show no figure (blacked out, or in words: read the row)")
            for e in stated[:ORDER_FORMS_SHOWN]:
                limbs = "; ".join(f"{label} {e[k]}" for k, label in (("other", "general"), ("buyer_data", "buyer data"),
                                                                    ("property", "property")) if e.get(k))
                print(f"      {e.get('buyer')} ({e.get('awarded')}, {e.get('framework')}): {limbs}")
            if len(stated) > ORDER_FORMS_SHOWN:
                print(f"      and {len(stated) - ORDER_FORMS_SHOWN} more, newest first")
            print(f"    A cap the buyer's order form sets under the framework: the vendor signed it, and a "
                  f"commercial buyer has no framework behind it. Every row: {c['command']}")
            continue
        for g in c["agreements"]:
            bits = [x for x in (g.get("buyer") and f"buyer: {g['buyer']}", g.get("awarded") and f"awarded {g['awarded']}",
                                g.get("paper") and f"{g['paper']} paper", g.get("form")) if x]
            print(f"\n  {c['what']} — {g.get('title') or c['vendor']}" + (f"  [{'; '.join(bits)}]" if bits else ""))
            if not g["compared"]:
                print("    no opening paper in the corpus to set it beside")
                continue
            cite = [m for m in g["moves"] if m["basis"] == "vendor-paper"]
            if not g["moves"]:
                print(f"    reads as the opening paper on all {g['same']} terms compared")
            if cite:
                print("    THE VENDOR'S PAPER DIFFERS")
                for m in cite:
                    d = {"toward-customer": " — toward the customer", "toward-vendor": " — toward the vendor"}.get(
                        m.get("direction"), "")
                    print(f"      {m['label']}: opening {m['opening']} -> here {m['public']}{d}")
                    if m.get("quote"):
                        print(f"          \"{_clip(m['quote'], 200)}\"")
            rest = [m for m in g["moves"] if m["basis"] != "vendor-paper"]
            if rest:
                print("    NOT A CONCESSION")
                for basis in _BASIS_ORDER[1:]:
                    labels = [m["label"] for m in rest if m["basis"] == basis]
                    if labels:
                        print(f"      {_BASIS_SHORT[basis]}: {'; '.join(labels)}")
        print(f"    the whole reading: {c['command']}")


def cmd_vendor(ix, term, as_json=False):
    corpus, signed = resolve_vendor(ix, term)
    if len(corpus) > 1:
        if as_json:
            emit_json({"command": "vendor", "term": term, "gate": "AMBIGUOUS", "matches": corpus})
        else:
            print(f"AMBIGUOUS: '{term}' matches {len(corpus)} vendors — name one: {'; '.join(corpus)}")
        return 3
    if not corpus:
        keys = sorted({party_key(n) for n in signed})
        if len(keys) == 1:
            payload = build_signed_only_payload(ix, signed[0])
            if as_json:
                emit_json(payload)
                return 0
            print(f"VENDOR  {signed[0]} — not in the vendor corpus")
            print(f"NOTE  {payload['note']}")
            print("SIGNED AGREEMENTS")
            _print_signed(payload)
            return 0
        import difflib
        near = difflib.get_close_matches(term, vendor_names(ix), n=5, cutoff=0.6)
        if as_json:
            emit_json({"command": "vendor", "term": term, "gate": "NO_MATCH",
                              "did_you_mean": near, "signed_matches": signed,
                              "public_buyer_cases": public_buyer_cases(term, ix)})
            return 2
        print(f"NO MATCH: no vendor named '{term}' among the {len(vendor_names(ix))} in the corpus. "
              "No claim can be made about this vendor's public opening paper from the index.")
        _print_public_buyer(public_buyer_cases(term, ix))
        if len(keys) > 1:
            print(f"Signed agreements name several parties matching it — name one: {'; '.join(signed)}")
        if near:
            print(f"DID YOU MEAN  {'; '.join(near)}")
        return 2
    payload = build_vendor_payload(ix, corpus[0])
    payload["public_buyer_cases"] = public_buyer_cases(payload["vendor"], ix)
    if as_json:
        emit_json(payload)
        return 0
    d = payload["document"]
    print(f"VENDOR  {payload['vendor']}" + (f" — {d['document']}" if d.get("document") else ""))
    bits = [s for s in payload["strata"]] + [f"harvested {d['harvested']}" for _ in [0] if d.get("harvested")]
    if bits:
        print(f"        {'; '.join(bits)}" + (f"; {d['url']}" if d.get("url") else ""))
    age = _days_between(d.get("harvested"), datetime.date.today().isoformat())
    if age is not None and age > STALE_AFTER_DAYS:
        print(f"STALE  read {age} days ago (over {STALE_AFTER_DAYS}). Vendor terms change without notice: "
              "treat every line below as what their paper said then, and read the live document "
              "before using any of it.")
    print("INTERNAL CALIBRATION ONLY — never quote figures, intervals, or corpus names to a counterparty.")
    print("Their public OPENING paper, read from the customer's seat against other vendors' opening "
          "paper (model-extracted; verify the quote against the live document before relying on it).")
    lev = {"strong": "STRONG", "contested": "CONTESTED", "weak": "UPHILL"}
    print(f"\nPUSH  {len(payload['push'])} terms against you in their paper, strongest ground first "
          "(framing lines for the uphill ones are in --json and `query`)")
    for r in payload["push"]:
        what = "they have it — you resist" if r["stance"] == "resist" else "they lack it — you ask"
        print(f"  [{lev.get(r.get('leverage'), '—')}] {r['label']}  ({what}; {r['position']})")
        print(f"      {_vendor_fig(r)}")
        if r.get("quote"):
            print(f"      THEIRS  \"{r['quote']}\"")
        if r.get("say") and r.get("leverage") in ("strong", "contested"):
            print(f"      SAY  {r['say']}")
    print(f"\nALREADY ON YOUR SIDE  {len(payload['holds'])} terms — do not reopen; rarest first")
    for r in payload["holds"]:
        print(f"  {r['label']}: {r['theirs']}  ({_vendor_fig(r)})")
    if payload["terms"]:
        print("\nNUMBERS AND FORMULATIONS")
        for r in payload["terms"]:
            unit = f" {r['unit']}" if r.get("unit") else ""
            print(f"  {r['label']}: {r['theirs']}{unit}  ({_vendor_fig(r)})")
    if payload["unread"]:
        print(f"\nNOT READ OR NOT APPLICABLE  {'; '.join(r['label'] + ' (' + r['theirs'] + ')' for r in payload['unread'])}")
    if payload["signed"]:
        print("\nWHAT THEY SIGNED  opening paper beside executed agreements")
        print(f"NOTE  {payload['signed_note']}")
        _print_signed(payload)
    else:
        print("\nWHAT THEY SIGNED  no executed agreement with this vendor is in the repository.")
    if payload.get("as_supplier"):
        print("\nON BUYERS' MASTER AGREEMENTS  the buyer's wording, not this vendor's "
              f"(`supplier \"{payload['as_supplier'][0]['listed_as']}\"` prints the terms): "
              + "; ".join(f"{g['agreement']} [{g['basis']}]" for g in payload["as_supplier"]))
    if payload["as_buyer"]:
        print("\nAS A BUYER  agreements this company signed as the customer: "
              + "; ".join(g["agreement"] for g in payload["as_buyer"]))
    _print_public_buyer(payload["public_buyer_cases"])
    return 0


def build_moves_payload(ix):
    """Every field on which a signed agreement differs from the same vendor's opening paper,
    grouped by field. Named cases only: no count is offered as a share."""
    favours = load_favours()
    names = set(vendor_names(ix))
    fields = {}
    linked = []
    for a in load_signed():
        name = a.get("corpus_vendor")
        if name not in names:
            continue
        g = signed_against_opening(ix, a, name, favours)
        linked.append(g["agreement"])
        for r in g["moved"]:
            fields.setdefault(r["position"], {"position": r["position"], "label": r["label"], "cases": []})
            fields[r["position"]]["cases"].append(
                {k: v for k, v in (r | {"agreement": g["agreement"], "vendor": name,
                                        "year": g.get("year")}).items()
                 if k not in ("field", "position", "label") and v is not None})
    # the public-buyer readings set beside a corpus record (GSA, G-Cloud, UK contracts), kept
    # apart from the signed cases and sorted by WHY they differ: see PUBLIC_BASIS
    public_read = 0
    for fname, rows, what, _script in _PUBLIC_BUYER:
        if rows != "readings":
            continue
        for r in _load_sidecar(os.path.join(os.path.dirname(DEFAULT_SIGNED), fname), rows):
            if not isinstance(r, dict) or r.get("corpus_record") not in names:
                continue
            public_read += 1
            for m in public_moves_of(ix, r, favours):
                if "position" not in m:
                    continue
                f = fields.setdefault(m["position"], {"position": m["position"], "label": m["label"], "cases": []})
                f.setdefault("public_buyer_cases", []).append(
                    {k: v for k, v in (m | {"vendor": r["corpus_record"], "what": what,
                                            "buyer": r.get("buyer")}).items()
                     if k not in ("field", "position", "label") and v is not None})
    return {"command": "moves", "built": str(ix.get("built")), "note": OPENING_CAVEAT,
            "agreements_read": linked, "public_buyer_readings": public_read,
            "public_buyer_basis": PUBLIC_BASIS,
            "fields": sorted(fields.values(), key=lambda f: f["label"])}


def cmd_moves(ix, as_json=False):
    d = build_moves_payload(ix)
    if as_json:
        emit_json(d)
        return 0
    print("MOVES  where a signed agreement differs from the same vendor's public opening paper")
    print(f"NOTE  {d['note']}")
    print(f"Agreements with an opening paper to compare: {'; '.join(d['agreements_read']) or 'none'}")
    print(f"PUBLIC BUYERS  {d['public_buyer_readings']} readings of a vendor's paper as a public buyer approved or "
          "signed it are listed under each term, apart from the agreements above and by why they differ. "
          "Only a difference in the vendor's own paper is worth citing; one the federal rule, the buyer's "
          "paper or a thin file accounts for is named as NOT A CONCESSION.")
    for f in d["fields"]:
        print(f"\n{f['label']}  ({f['position']})")
        for c in f["cases"]:
            dr = {"toward-customer": " — toward the customer", "toward-vendor": " — toward the vendor"}.get(
                c.get("direction"), "")
            yr = f", {c['year']}" if c.get("year") else ""
            print(f"  {c['agreement']}{yr}: opening {c['opening']} -> signed {c['signed']}{dr}")
            if c.get("signed_quote"):
                print(f"      \"{c['signed_quote']}\"")
            if c.get("state_law"):
                print(f"      {_state_law_line(c['state_law'])}")
        pub = f.get("public_buyer_cases") or []
        own = [c for c in pub if c["basis"] == "vendor-paper"]
        if own:
            print("  PUBLIC BUYERS, the vendor's own paper differs:")
            for c in own:
                dr = {"toward-customer": " — toward the customer", "toward-vendor": " — toward the vendor"}.get(
                    c.get("direction"), "")
                who = c["vendor"] + (f" × {c['buyer']}" if c.get("buyer") else "") + f" ({c['what']})"
                print(f"    {who}: opening {c['opening']} -> here {c['public']}{dr}")
                if c.get("quote"):
                    print(f"        \"{_clip(c['quote'], 200)}\"")
        for basis in _BASIS_ORDER[1:]:
            who = sorted({c["vendor"] for c in pub if c["basis"] == basis})
            if who:
                print(f"  NOT A CONCESSION, {_BASIS_SHORT[basis]}: {'; '.join(who)}")
    return 0


SUPPLIER_NOTE = ("Named cases, never a rate. Under a buyer-drafted master the terms shown are the "
                 "buyer's wording: `in this copy` means the quoted words were found in this "
                 "supplier's signed copy (a text match; `not found` means different wording OR a "
                 "different text layer). A listed contractor's own copy was not read.")
_ALIAS_TAIL = re.compile(r"\s*(\(|\bd/b/a\b|\bdba\b|\bformerly known as\b|\bfka\b).*$", re.I)


def supplier_key(name):
    """party_key for a supplier as buyers list it: without a trailing alias ("d/b/a ...",
    "(formerly ...)") and with spelled-out initials joined ("U.S.A." and "USA" agree)."""
    k = party_key(_ALIAS_TAIL.sub("", str(name or "")))
    return re.sub(r"\b(\w) (?=\w\b)", r"\1", k)


def _roster(a):
    """The suppliers on a buyer-drafted master: (name, basis, contract id). `suppliers` are
    signed copies that were read; `contractors` is the buyer's own list beside a contract
    form, where no contractor's copy was read."""
    for s in a.get("suppliers") or []:
        yield str(s), "signed copy read", None
    for c in a.get("contractors") or []:
        if isinstance(c, dict):
            yield str(c.get("name")), "listed contractor; the published form was read, not this contractor's copy", c.get("contract")
        else:
            yield str(c), "listed contractor; the published form was read, not this contractor's copy", None


def supplier_directory():
    """supplier key -> {"names": the spellings buyers use, "masters": agreements it is on,
    "own": agreements in which it is the vendor, "corpus_vendor": its vendor-corpus name}."""
    out = {}

    def slot(name):
        return out.setdefault(supplier_key(name), {"names": [], "masters": [], "own": [], "corpus_vendor": None})

    by_key = {party_key(r["vendor"]): r["vendor"] for r in _load_sidecar(DEFAULT_VENDOR_CORPUS, "vendors")
              if isinstance(r, dict) and r.get("vendor")}
    for a in load_signed():
        if a.get("kind") == "buyer-master":
            linked = a.get("supplier_corpus_vendors") or {}
            for name, basis, contract in _roster(a):
                e = slot(name)
                if name not in e["names"]:
                    e["names"].append(name)
                e["masters"].append((a, name, basis, contract))
                e["corpus_vendor"] = e["corpus_vendor"] or linked.get(name)
        elif a.get("vendor"):
            e = slot(a["vendor"])
            if str(a["vendor"]) not in e["names"]:
                e["names"].append(str(a["vendor"]))
            e["own"].append(a)
            e["corpus_vendor"] = (e["corpus_vendor"] or a.get("corpus_vendor")
                                  or by_key.get(party_key(a["vendor"])))
    out.pop("", None)
    # one party under several spellings ("Oracle", "Oracle America, Inc."): the vendor-corpus
    # link is the only evidence used to join them
    first = {}
    for k in list(out):
        cv = out[k]["corpus_vendor"]
        if cv and cv in first:
            keep = out[first[cv]]
            gone = out.pop(k)
            keep["names"] += [n for n in gone["names"] if n not in keep["names"]]
            keep["masters"] += gone["masters"]
            keep["own"] += gone["own"]
            keep.setdefault("keys", []).append(k)
        elif cv:
            first[cv] = k
    return out


def resolve_supplier(term):
    """Keys of the directory a term names: the whole name, else a corpus vendor's linked
    supplier, else every name containing the term as whole words."""
    d, t = supplier_directory(), supplier_key(term)
    if not t:
        return d, []
    if t in d:
        return d, [t]
    merged = [k for k, e in d.items() if t in e.get("keys", ())]
    if merged:
        return d, merged
    linked = [k for k, e in d.items() if e["corpus_vendor"] and party_key(e["corpus_vendor"]) == party_key(term)]
    if linked:
        return d, linked
    words = re.compile(r"(^| )" + re.escape(t) + r"( |$)")
    # the alias a buyer prints after the name ("d/b/a ...", "(Euna Solutions)") is searched last
    return d, (sorted(k for k in d if words.search(k))
               or sorted(k for k, e in d.items() if any(words.search(party_key(n)) for n in e["names"])))


def _wording(item, name, copies):
    """Whether the quoted wording was found in this supplier's copy, from the mechanical match
    recorded on the item."""
    if not item.get("quote") or not copies:
        return None
    if name in (item.get("not_found_in") or []):
        return "not found in this copy"
    n = item.get("adopted_in")
    if n is not None and (str(n) == str(copies) or item.get("not_found_in") is not None):
        return "in this copy"
    if n is not None:
        return f"not checked for this copy (in {n} of the {copies} signed copies)"
    return None


def _supplier_master(ix, a, name, basis, contract):
    copies = a.get("signed_copies") if basis == "signed copy read" else None
    g = _agreement_head(a) | {"basis": basis, "listed_as": name, "terms": [], "silent": [], "unread": []}
    g.pop("vendor", None)
    if contract:
        g["contract"] = str(contract)
    if a.get("master_agreement"):
        g["master_agreement"] = str(a["master_agreement"])
    for field, v in (a.get("fields") or {}).items():
        pid = _field_pid(ix, field)
        if not pid:
            continue
        label = ix["positions"][pid]["short_description"]
        status, quote = _signed_status(v)
        if status in VENDOR_UNREAD:
            g["unread"].append(label)
        elif status in ("absent", "not-addressed"):
            g["silent"].append(label)
        else:
            row = {"field": field, "position": pid, "label": label, "status": status}
            if quote:
                row["quote"] = quote
                w = _wording(v, name, copies)
                if w:
                    row["wording"] = w
                reads = (v.get("reads_in") or {}).get(name) if copies else None
                if reads:
                    row["this_copy_reads"] = str(reads)
            g["terms"].append(row)
    for t in a.get("notable_terms") or []:
        row = {k: str(t[k]) for k in ("topic", "what", "quote") if t.get(k)}
        w = _wording(t, name, copies)
        if w:
            row["wording"] = w
        g.setdefault("notable_terms", []).append(row)
    if copies and (a.get("copy_headers") or {}).get(name):
        g["copy_header"] = str(a["copy_headers"][name])
    if copies and (a.get("clause_review") or {}).get(name):
        g["clause_review"] = a["clause_review"][name]
    if copies and (a.get("copy_precedence") or {}).get(name):
        g["copy_precedence"] = a["copy_precedence"][name]
    if copies and (a.get("paas_iaas_exhibits") or {}).get(name):
        g["paas_iaas_exhibits"] = a["paas_iaas_exhibits"][name]
    if copies and (a.get("section_coverage") or {}).get(name):
        g["section_coverage"] = a["section_coverage"][name]
    key = supplier_key(name)
    for src in ("supplier_variations", "supplier_proposals"):
        rows = [{k: v for k, v in r.items() if k not in ("supplier", "suppliers")} for r in a.get(src) or []
                if key in {supplier_key(n) for n in [r.get("supplier")] + list(r.get("suppliers") or [])}]
        if rows:
            g[src.split("_")[1]] = rows if src == "supplier_variations" else rows[0]
    # the master's template can lack a term that this supplier's own copy adds: say so, not "not in the master"
    capped = [r for r in g.get("variations") or [] if r.get("area") == "liability cap"]
    cap_label = ix["positions"].get(_field_pid(ix, "liability_cap") or "", {}).get("short_description")
    if capped and cap_label in g["silent"]:
        g["silent"].remove(cap_label)
        g["terms"].append({"field": "liability_cap", "position": _field_pid(ix, "liability_cap"), "label": cap_label,
                           "status": "not in the template; this supplier's copy has its own wording",
                           "quote": str(capped[0].get("quote") or ""), "wording": "in this copy"})
    return g


def build_supplier_payload(ix, key, entry):
    """Everything the signed agreements hold on one supplier: the buyer-drafted masters it is
    on, what was found in its own copy, and agreements on its own or one buyer's paper.
    Named cases only: nothing here is counted or offered as a share."""
    return {"command": "supplier", "supplier": entry["names"][0], "listed_as": entry["names"],
            "corpus_vendor": entry["corpus_vendor"], "built": str(ix.get("built")), "note": SUPPLIER_NOTE,
            "masters": [_supplier_master(ix, a, n, b, c) for a, n, b, c in entry["masters"]],
            "own_agreements": [_agreement_head(a) for a in entry["own"]]}


COVERAGE_LABELS = (("changed_not_quotable", "CHANGED, NO QUOTE  the change removes words; what is left is the template's"),
                   ("minor", "LISTED AS NEGOTIATED, SMALL CHANGE  the reader judged it not to shift a right; what changed is stated"),
                   ("no_change_found", "LISTED AS NEGOTIATED, NO CHANGE FOUND"),
                   ("not_located", "LISTED AS NEGOTIATED, NOT LOCATED"))


def _coverage_lines(cov):
    """How each section the copy's own header lists as negotiated was accounted for. The
    sections behind a quoted variation are named on that variation; the rest are listed here."""
    if not cov:
        return []
    out = [f"SECTIONS THE HEADER LISTS  each one accounted for; those recorded are named on the wording above "
           f"({', '.join(map(str, cov.get('recorded') or [])) or 'none'})"]
    for key, label in COVERAGE_LABELS:
        for sec, note in (cov.get(key) or {}).items():
            out.append(f"{label}  {sec}" + (f": {_clip(note, 240)}" if note else ""))
    return out


def _clip(text, n=230):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def cmd_supplier(ix, term, as_json=False):
    d, keys = resolve_supplier(term or "")
    if not term:
        rows = sorted(({"supplier": e["names"][0], "corpus_vendor": e["corpus_vendor"],
                        "agreements": [a["agreement"] for a, *_ in e["masters"]] + [a["agreement"] for a in e["own"]]}
                       for e in d.values() if len(e["masters"]) + len(e["own"]) > 1),
                      key=lambda r: r["supplier"].lower())
        if as_json:
            emit_json({"command": "supplier", "note": SUPPLIER_NOTE, "suppliers": rows})
            return 0
        print("SUPPLIERS  parties named in more than one signed agreement — `supplier NAME` for each")
        print(f"NOTE  {SUPPLIER_NOTE}")
        for r in rows:
            cv = f"  [vendor corpus: {r['corpus_vendor']}]" if r["corpus_vendor"] else ""
            print(f"  {r['supplier']}{cv}: {'; '.join(r['agreements'])}")
        return 0
    if len(keys) != 1:
        names = [d[k]["names"][0] for k in keys]
        if as_json:
            emit_json({"command": "supplier", "term": term, "gate": "AMBIGUOUS" if keys else "NO_MATCH",
                       "matches": names})
        elif keys:
            print(f"AMBIGUOUS: '{term}' matches {len(keys)} suppliers — name one: {'; '.join(names)}")
        else:
            print(f"NO MATCH: no supplier named '{term}' in the signed agreements. No claim can be made "
                  "about what this party has signed.")
        return 3 if keys else 2
    payload = build_supplier_payload(ix, keys[0], d[keys[0]])
    if as_json:
        emit_json(payload)
        return 0
    also = [n for n in payload["listed_as"][1:]]
    print(f"SUPPLIER  {payload['supplier']}" + (f"  (also listed as: {'; '.join(also)})" if also else ""))
    print(f"NOTE  {payload['note']}")
    if payload["corpus_vendor"]:
        print(f"OPENING PAPER  in the vendor corpus as {payload['corpus_vendor']} — "
              f"`vendor \"{payload['corpus_vendor']}\"` for its public terms")
    for g in payload["own_agreements"]:
        yr = f", {g['year']}" if g.get("year") else ""
        tag = "its own agreement as negotiated" if g["kind"] == "vendor-negotiated" else "on the buyer's own terms"
        print(f"\nSIGNED  {g['agreement']}  [{tag}{yr}; buyer: {g.get('buyer')}] — fields under `vendor` and `query`")
    for g in payload["masters"]:
        yr = f", {g['year']}" if g.get("year") else ""
        cid = f"; contract {g['contract']}" if g.get("contract") else ""
        print(f"\nON  {g['agreement']}  [{g['basis']}{yr}{cid}; buyer: {g.get('buyer')}]")
        if g.get("master_agreement"):
            print(f"    sits under: {g['master_agreement']}")
        if g.get("copy_header"):
            print(f"    THIS COPY'S OWN HEADER  \"{_clip(g['copy_header'], 500)}\"")
        for r in g["terms"]:
            w = f"  [{r['wording']}]" if r.get("wording") else ""
            q = f" — \"{_clip(r['quote'])}\"" if r.get("quote") else ""
            print(f"    {r['label']}: {r['status']}{w}{q}")
            if r.get("this_copy_reads"):
                print(f"        this copy reads: \"{_clip(r['this_copy_reads'], 400)}\"")
        if g["silent"]:
            print(f"    NOT IN THE MASTER  {'; '.join(g['silent'])}")
        if g["unread"]:
            print(f"    UNCLEAR OR NOT APPLICABLE  {'; '.join(g['unread'])}")
        for r in g.get("notable_terms") or []:
            w = f"  [{r['wording']}]" if r.get("wording") else ""
            print(f"    NOTABLE  {r.get('topic')}{w}")
        for r in g.get("variations") or []:
            sec = f"[{', '.join(map(str, r['sections']))}] " if r.get("sections") else ""
            print(f"    THIS SUPPLIER'S WORDING  {sec}{r.get('topic')}: {_clip(r.get('what'), 300)}")
            if r.get("quote"):
                print(f"        \"{_clip(r['quote'], 300)}\"")
        cp = g.get("copy_precedence")
        if cp:
            print(f"    WHICH DOCUMENT PREVAILS  {' > '.join(_clip(o, 90) for o in cp.get('order') or [])}")
            if cp.get("supplier_terms"):
                print(f"        supplier or third-party terms: {_clip(cp['supplier_terms'], 300)}")
            for o in cp.get("overrides") or []:
                print(f"        override: {_clip(o, 300)}")
        cr = g.get("clause_review")
        if cr:
            print(f"    CLAUSE REVIEW  {cr['reviewed']} clauses read for unrecorded changes: {cr['covered']} fully recorded, "
                  f"{cr['uncovered']} had a change no item stated (now added), {cr['minor']} no change of substance")
            for note in cr.get("changed_not_quoted") or []:
                print(f"    CHANGED, NO QUOTE  {_clip(note, 400)}")
        px = g.get("paas_iaas_exhibits")
        if px:
            print(f"    PAAS AND IAAS EXHIBITS  {px['differing_clauses']} clauses differ from the unnegotiated copies: "
                  f"{px['already_recorded']} already recorded, {px['new']} new, {px['minor_or_extraction_noise']} minor or noise"
                  + (f" (second reading overturned {px['second_reading']['overturned']} of "
                     f"{px['second_reading']['checked']} calls)" if px.get("second_reading") else ""))
            for note in px.get("changed_not_quotable") or []:
                print(f"    CHANGED, NO QUOTE  {_clip(note, 400)}")
        for line in _coverage_lines(g.get("section_coverage")):
            print(f"    {line}")
        pr = g.get("proposals")
        if pr:
            if pr.get("awarded"):
                print(f"    AWARDED  {pr['awarded']}")
            if pr.get("requested_exceptions"):
                print(f"    EXCEPTIONS REQUESTED  {_clip(pr['requested_exceptions'], 400)}")
            for r in pr.get("commitments") or []:
                print(f"    PROPOSAL  {r.get('topic')}: {_clip(r.get('what'), 300)}")
                if r.get("quote"):
                    print(f"        \"{_clip(r['quote'], 300)}\"")
    return 0


DISCLAIMER = ("NOT LEGAL ADVICE  Statistical summary of public corpora, for information only; it may be "
              "incomplete or out of date. Have a qualified attorney review it before relying on it "
              "or putting it to a counterparty. Prevalence is not a legal standard.")


def emit_json(payload):
    """Print a --json payload with the disclaimer attached, so it travels with the figures
    when the JSON is piped, stored or relayed (text output ends with the same line)."""
    print(json.dumps({**payload, "disclaimer": DISCLAIMER}, indent=1))


COMMANDS_HELP = """commands:
  query TERM            the market read for a provision (position id or keyword)
  check TERM VALUE      is this number or formulation market? e.g. check TERM "45 days"
  brief --ask/--resist  deal sheet: several issues at once, ranked by leverage
  vendor NAME           a vendor's public opening paper, and what they have signed
  moves                 signed deals beside the same vendor's opening paper
  supplier [NAME]       what one supplier signed across buyers' master agreements
  compare TERM          your estate beside the market (needs an estate-joined --index)
  list                  every indexed position
  gaps                  provisions the index knows it does not measure
  stats                 corpus and position counts
  validate              recompute every stored figure; run before relying on an index

exit codes: 0 answered; 1 malformed index or failed validation; 2 no match or known gap;
            3 ambiguous term; 4 insufficient evidence (no figure); 5 brief with an unresolved issue
"""


def main():
    ap = argparse.ArgumentParser(
        description="Empirical market read for contract provisions, from the bundled index.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=COMMANDS_HELP)
    ap.add_argument("command", choices=["list", "gaps", "stats", "validate", "query", "compare",
                                        "check", "brief", "vendor", "moves", "supplier"])
    ap.add_argument("term", nargs="?",
                    help="query/check/compare: a position id or keyword; vendor: the vendor's name")
    ap.add_argument("value", nargs="?", help="check: the number or formulation to test")
    ap.add_argument("--stratum", default="all",
                    help="query/check/compare: slice of the corpus to read (default: all; an unknown "
                         "name lists the ones available)")
    ap.add_argument("--stratum-estate", default="all",
                    help="compare: slice of your own estate to set beside the market (default: all)")
    ap.add_argument("--context", choices=sorted(CONTEXTS),
                    help="query/brief: the kind of agreement the question is about; narrows a term that "
                         "matches several corpora (" + "; ".join(f"{k}: {v[0]}" for k, v in sorted(CONTEXTS.items())) + ")")
    ap.add_argument("--posture", choices=["ask", "resist"], default="ask",
                    help="query: read from the side proposing (ask) or resisting the provision")
    ap.add_argument("--ask", action="append", default=[], metavar="TERM[@STRATUM][=VALUE]",
                    help="brief: an issue you are proposing (repeatable)")
    ap.add_argument("--resist", action="append", default=[], metavar="TERM[@STRATUM][=VALUE]",
                    help="brief: an issue the other side proposes and you resist (repeatable)")
    ap.add_argument("--index", default=DEFAULT_INDEX,
                    help="index file to read (default: the bundled data/market-index.yaml)")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable output (same gates and exit codes)")
    ap.add_argument("--md", action="store_true", help="brief: Markdown table")
    ap.add_argument("--brief", action="store_true",
                    help="query: the read in full, with the named vendors, quoted language and signed "
                         "agreements as counts (for a narrow screen)")
    args = ap.parse_args()
    global BRIEF
    BRIEF = args.brief
    ix = plain(load_index(args.index))
    if args.command == "compare" and not args.term:
        sys.exit("compare requires a TERM (e.g. cap-on-liability)")
    if args.command == "brief" and not (args.ask or args.resist):
        sys.exit("brief requires at least one --ask or --resist issue")
    if args.command == "check" and (not args.term or args.value is None):
        sys.exit('check requires TERM and VALUE (e.g. check "renewal notice period" "45 days")')
    if args.command == "vendor" and not args.term:
        sys.exit('vendor requires a NAME (e.g. vendor "Salesforce")')
    if args.command == "query" and not args.term:
        sys.exit("query requires a TERM (position id or keyword)")
    if args.command == "validate":
        return cmd_validate(ix)
    try:
        rc = _dispatch(ix, args)
        # --json payloads carry the disclaimer as a field (emit_json); --md is honoured by
        # brief only, so any other command printed text and still needs the text line.
        if not args.json and args.command not in ("list", "stats"):
            print(f"\n*{DISCLAIMER}*" if args.md and args.command == "brief" else DISCLAIMER)
        return rc
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
        # A hand-edited or user-supplied index can be malformed in ways that only validate
        # names; say so instead of a traceback. MPL_DEBUG=1 keeps the traceback.
        if os.environ.get("MPL_DEBUG"):
            raise
        print(f"MALFORMED INDEX: {args.command} could not read {args.index} "
              f"({type(e).__name__}: {e}). Run `validate --index` on it for the reason; "
              "quote no figure from this index until it validates.", file=sys.stderr)
        return 1


def _dispatch(ix, args):
    if args.command == "compare":
        if args.json:
            return cmd_compare_json(ix, args.term, args.stratum, args.stratum_estate)
        return cmd_compare(ix, args.term, args.stratum, args.stratum_estate)
    if args.command == "list":
        return cmd_list(ix)
    if args.command == "gaps":
        return cmd_gaps(ix, as_json=args.json)
    if args.command == "vendor":
        return cmd_vendor(ix, args.term, as_json=args.json)
    if args.command == "moves":
        return cmd_moves(ix, as_json=args.json)
    if args.command == "supplier":
        return cmd_supplier(ix, args.term, as_json=args.json)
    if args.command == "stats":
        return cmd_stats(ix)
    if args.command == "brief":
        return cmd_brief(ix, args.ask, args.resist,
                         "json" if args.json else "md" if args.md else "text", context=args.context)
    if args.command == "check":
        return cmd_check(ix, args.term, args.value, args.stratum, as_json=args.json)
    rc = cmd_query(ix, args.term, args.stratum, as_json=args.json, posture=args.posture,
                   context=args.context)
    also = None if args.json or rc not in (0, 3) else held_line(ix, args.term, args.context)
    if also:
        print(also)
    return rc


if __name__ == "__main__":
    try:
        rc = main()
        sys.stdout.flush()
    except BrokenPipeError:
        # the reader closed the pipe early (`... | head`): stop quietly, and point stdout at
        # /dev/null so the interpreter's exit-time flush does not raise a second time
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        rc = 1
    sys.exit(rc)
