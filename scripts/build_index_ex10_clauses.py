#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: termination, assignment, disputes, insurance,
key personnel and residuals, read from every exhibit of the 275 EX-10 relationships.

The first reading (build_index_ex10_edgar.py) answered CUAD's categories. Until 2026-12-07 the
index carried these as known gaps: termination for cause and for insolvency in signed paper,
the exceptions to anti-assignment, contractual limitation periods, escalation and mediation
before a dispute, the types and limits of insurance, key personnel, and residuals. This reading
goes back to every exhibit of every relationship, technology and other services alike, under
one rubric fixed before reading (references/ex10-clauses-rubric.md).

  prepare   one-off: lays out every exhibit and a second copy of a random thirty (for an
            independent second reader of a different model), in batches, neutral names.
  collect   one-off: checks every quote and number against the text read and writes
            data/edgar-ex10-clauses-readings.yaml.
  build     from the committed readings only (no network, no model): writes
            data/ex10-clauses-audit.json and the corpus edgar-ex10-clauses-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_clauses.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_ex10_clauses.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_clauses.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-07, before any exhibit was read under this rubric (those of the terms
lens for a term with no expert label, unchanged):

  * QUOTES. A `true` whose quote is not found verbatim in the text read is not counted either
    way (present: null). A number not found in its quote is dropped; the call stands.
  * NO EXPERT LABEL EXISTS for any of these terms. Thirty exhibits, drawn at random (seed
    20261207), are read a second time by a reader of a different model that has not seen the
    first reading. A term is indexed only if the two readings agree on at least 90% of the
    exhibits where both calls count; the agreement, and the fact that it measures consistency
    and not accuracy, print in its caveat. A number is indexed with its presence term and its
    agreement published (no test below five pairs; below 90% on five or more it is withheld).
    `mediation` is compared only where both readers found an escalation step.
  * The first reading of each exhibit is the one counted; the second is only a check.
  * The unit is the relationship of the first lens. A term is present if any exhibit of the
    relationship has it; unclear if none has it and any exhibit failed its quote check;
    otherwise absent. A number comes from the exhibit whose quote is used, else the first
    other exhibit that states one.
  * The assignment exceptions are reported of relationships whose first reading found an
    anti-assignment restriction (a passed CUAD-checked field); a relationship with none has
    no exception to make and is not applicable.
"""
import argparse
import collections
import datetime
import json
import os
import random
import re
import textwrap

import yaml

import build_index_ex10_edgar as first
import build_index_licdist_edgar as licdist
import build_index_ex10_terms as terms
from personal_data import names_a_person

DATA = terms.DATA
CORPUS_ID = "edgar-ex10-clauses-2022"
RUBRIC = "references/ex10-clauses-rubric.md"
SEED = 20261207
SECOND_READS = 30
READINGS = os.path.join(DATA, "edgar-ex10-clauses-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-clauses-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
MIN_PAIRS = terms.MIN_PAIRS
MIN_STRATUM = 30

FIELDS = ("termination_for_breach", "termination_for_insolvency", "assignment_affiliate", "assignment_merger",
          "limitation_period", "dispute_escalation", "insurance_cgl", "insurance_eo", "insurance_cyber",
          "key_personnel", "residuals")
# field -> (number key, test of the number against its quote)
NUMBERS = {
    "termination_for_breach": ("cure_days", lambda n, q: terms.plain_in(n, q)
                               or (n % 30 == 0 and terms.plain_in(n / 30, q) and "month" in q.lower())),
    "limitation_period": ("months", lambda n, q: terms.plain_in(n, q)
                          or (n % 12 == 0 and terms.plain_in(n / 12, q) and "year" in q.lower())
                          or (n == 12 and re.search(r"\b(one|1)\s*\(?1?\)?\s*year", q, re.I) is not None)),
    "insurance_cgl": ("cgl_limit_usd", terms.amount_in),
    "insurance_eo": ("eo_limit_usd", terms.amount_in),
    "insurance_cyber": ("cyber_limit_usd", terms.amount_in),
}
MAGNITUDES = tuple(k for k, _t in NUMBERS.values())


# ------------------------------------------------------------------------------------ prepare

def units_and_exhibits():
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml")) as fh:
        readings = yaml.safe_load(fh)["readings"]
    return first.relationships(readings), {r["id"]: r for r in readings}


def prepare(run, cache, seed=SEED):
    import edgar_client
    import harvest_edgar
    units, by_id = units_and_exhibits()
    rng = random.Random(seed)
    items = []
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            items.append({"src": "edgar", "key": eid, "words": len(text.split()), "text": text})
    seconds = [dict(it, src="edgar-second") for it in rng.sample(items, SECOND_READS)]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds):      # second copies in batches of their own
        load = None
        for it in group:
            if load is None or load[0] >= first.BATCH_DOCS or load[1] + it["words"] > first.BATCH_WORDS:
                batch, load = batch + 1, [0, 0]
            load = [load[0] + 1, load[1] + it["words"]]
            n += 1
            b, name = f"b{batch:03d}", f"doc_{n:03d}"
            os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
            os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
            with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                                   for ln in it["text"].split("\n")))
            keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    c = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(c)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")


# ------------------------------------------------------------------------------------ collect

def reading_of(raw, text):
    """One reader's JSON, checked against the text: quotes verbatim, numbers inside their quotes."""
    ntext = terms._norm(text)
    out, bad, dropped = {}, [], []
    for f in FIELDS:
        b = raw.get(f) if isinstance(raw.get(f), dict) else {}
        p, q = b.get("present"), b.get("quote")
        if p is True:
            if isinstance(q, str) and len(q) >= 20 and terms._norm(q) in ntext:
                out[f] = {"present": True, "quote": " ".join(q.split())}
            else:
                out[f] = {"present": None}
                bad.append(f)
        elif p is False:
            out[f] = {"present": False}
        else:
            out[f] = {"present": None}
        if f in NUMBERS and out[f]["present"] is True:
            key, test = NUMBERS[f]
            v = terms._num(b.get(key))
            if v is not None and v > 0:
                if test(v, out[f]["quote"]):
                    out[f][key] = terms._tidy(v)
                else:
                    dropped.append(f"{f}.{key}")
        if f == "dispute_escalation" and out[f]["present"] is True:
            m = b.get("mediation")
            out[f]["mediation"] = m if isinstance(m, bool) else None
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def collect(run, default_model, second_model, models_path, reading_of=None, out=READINGS, seed=SEED,
            rubric=RUBRIC):
    """`reading_of`, `out`, `seed` and `rubric` let a later reading of the same exhibits (the payment
    terms) be collected by the same steps."""
    reading_of = reading_of or globals()["reading_of"]
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    model_of = {}                       # batch -> the model that read it, where not the default
    if models_path:
        with open(models_path) as fh:
            for line in fh:
                if line.split():
                    model_of[line.split()[0]] = line.split(None, 1)[1].strip()
    _units, by_id = units_and_exhibits()
    firsts, seconds, missing = [], [], []
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            rd = reading_of(raw, fh.read())
        m = by_id[meta["key"]]
        is_first = meta["src"] == "edgar"
        model = model_of.get(meta["batch"], default_model if is_first else second_model)
        who = {"id": m["id"], "read": today, "reader_model": model}
        (firsts if is_first else seconds).append(
            {**who, "filer": m["filer"], "filed": m["filed"], "url": m["url"], "title": m["title"],
             "words": meta["words"], **rd} if is_first else {**who, **rd})
    if missing:
        raise SystemExit(f"missing outputs: {missing}")
    by_first = {r["id"]: r["reader_model"] for r in firsts}
    same = [s["id"] for s in seconds if by_first.get(s["id"]) == s["reader_model"]]
    counts = lambda rs: json.dumps(dict(collections.Counter(r["reader_model"] for r in rs).most_common()))  # noqa: E731
    with open(out, "w") as fh:
        yaml.safe_dump({
            "rubric": rubric, "read": today, "seed": seed,
            "reader": "general-purpose models, one batch of up to three exhibits per reader, neutral file names; "
                      "each reading names its model: " + counts(firsts),
            "second_reader": "had not seen the first reading; a different model from the first reader of the "
                             "same exhibit" + (f" except {len(same)}: {same}" if same else "") + ": " + counts(seconds),
            "checks": "every quote was found verbatim in the text read; a 'present' whose quote was not found has "
                      "present: null; a number not found in its quote is listed under 'dropped'",
            "exhibits": len(firsts), "readings": firsts,
            "second_readings_note": "the same exhibit read again; a check, never counted",
            "second_readings": seconds}, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} first and {len(seconds)} second readings")


# ------------------------------------------------------------------------------------ build

def load():
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def _view(r, key):
    if key in FIELDS:
        return r[key]["present"]
    if key == "mediation":
        d = r["dispute_escalation"]
        return d.get("mediation") if d["present"] is True else None
    f = next(f for f, (k, _t) in NUMBERS.items() if k == key)
    return r[f].get(key) if r[f]["present"] is True else None


def second_reader_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    pairs = [(firsts[s["id"]], s) for s in rd["second_readings"] if s["id"] in firsts]
    out = {}
    for key in list(FIELDS) + ["mediation"] + list(MAGNITUDES):
        both = [(_view(a, key), _view(b, key)) for a, b in pairs]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key in FIELDS:
            row["passed"] = bool(both) and row["agreement"] >= PASS_AGREEMENT
            row["both_present"] = sum(1 for a, b in both if a is True and b is True)
        else:
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def records(rd):
    units, _by_id = units_and_exhibits()
    by_id = {r["id"]: r for r in rd["readings"]}
    recs = []
    for u in units:
        rs = [by_id[e] for e in u["exhibits"] if e in by_id]
        if not rs:
            continue
        rec = {"lead": u["lead"], "filer": u["filer"], "filed": u["filed"], "type": u["type"],
               "signed_year": u["signed_year"],
               "anti_assignment": u["answers"]["anti_assignment"], "exhibits": [r["id"] for r in rs]}
        for f in FIELDS:
            vals = [r[f]["present"] for r in rs]
            hit = next((r for r in rs if r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
            if f in NUMBERS and hit and rec[f].get(NUMBERS[f][0]) is None:
                key = NUMBERS[f][0]
                other = next((r for r in rs if r[f]["present"] is True and r[f].get(key) is not None), None)
                if other:
                    rec[f][key] = other[f][key]
        recs.append(rec)
    return recs


def _strata(recs):
    return {"all": recs, "technology": [r for r in recs if r["type"] == "technology"],
            "other-services": [r for r in recs if r["type"] == "other-services"],
            **first.sample_strata(recs)}


def presence(recs, value, applies=lambda r: True):
    per = {}
    for s, rs in _strata(recs).items():
        on = [r for r in rs if applies(r)]
        yes = sum(1 for r in on if value(r) is True)
        no = sum(1 for r in on if value(r) is False)
        lo, hi = terms.wilson_ci(yes, yes + no)
        per[s] = {"n": yes + no, "present": yes, "absent": no, "unclear_excluded": len(on) - yes - no,
                  "prevalence": round(yes / (yes + no), 4) if yes + no else None,
                  "wilson95": [round(lo, 4), round(hi, 4)]}
        if len(on) != len(rs):
            per[s]["not_applicable"] = len(rs) - len(on)
    return per


def distribution(recs, value, applies, unit):
    per = {}
    for s, rs in _strata(recs).items():
        on = [r for r in rs if applies(r)]
        vals = sorted(value(r) for r in on if value(r) is not None)
        d = {"n_present": len(on), "n_parsed": len(vals),
             "coverage": round(len(vals) / len(on), 4) if on else None, "unit": unit}
        if vals:
            d.update({"p25": terms._pct(vals, .25), "p50": terms._pct(vals, .5), "p75": terms._pct(vals, .75),
                      "min": vals[0], "max": vals[-1]})
            top = [[v, k] for v, k in sorted(collections.Counter(vals).items(), key=lambda kv: (-kv[1], kv[0]))
                   if k >= 2][:6]
            if top:
                d["top_values"] = top
        per[s] = d
    return per


def lean(c, narrower=False):
    """Which way the screen and reader err against CUAD's experts, if clearly one way: the licence and
    distribution lens's rule (build_index_licdist_edgar.LEAN). A term narrower than CUAD's label by design
    is expected to say no where CUAD says yes, so it is never called low on that count."""
    factor, least = licdist.LEAN
    fy, fn = c["false_positive"], c["false_negative"]
    if fy >= least and fy >= factor * fn:
        return "high"
    if fn >= least and fn >= factor * fy and not narrower:
        return "low"
    return None


def lean_note(c, narrower=False):
    side = lean(c, narrower)
    if side == "high":
        return (f"LEANS HIGH: on the CUAD check the screen and reader said yes where CUAD's experts said no "
                f"{c['false_positive']} times and the reverse {c['false_negative']}, so the figure is more likely "
                "too high than too low; its interval does not allow for that. ")
    if side == "low":
        return (f"LEANS LOW: on the CUAD check the screen and reader said no where CUAD's experts said yes "
                f"{c['false_negative']} times and the reverse {c['false_positive']}, so the figure is more likely "
                "too low than too high. ")
    return ""


def with_lean(check, c, narrower=False):
    side = lean(c, narrower)
    return dict(check, leans=side) if side else check


def exemplars(recs, field, limit=3, when=lambda r: True):
    exs = []
    for r in sorted(recs, key=lambda r: r["filed"], reverse=True):
        q = r[field].get("quote")
        if r[field]["present"] is True and when(r) and q and not names_a_person(q) and len(exs) < limit:
            exs.append({"doc_id": r[field]["doc"], "stratum": r["type"], "filer": r["filer"], "text": q})
    return exs


POPULATION = ("Services and technology agreements a public company filed as material since 2022, found by a "
              "data-processing-addendum search or by the name of a technology agreement: not a sample of all "
              "negotiated paper.")

# field -> (position id, short description, hypothesis, see_also)
PRESENCE = {
    "termination_for_breach": (
        "edgar-ex10-termination-for-breach", "Termination for the other party's breach",
        "Either party may terminate the agreement (or the services, an order or a statement of work) because the "
        "other breached it: a material or uncured breach, a breach of a named obligation, or non-payment.",
        "vendor-customer-termination-for-cause"),
    "termination_for_insolvency": (
        "edgar-ex10-termination-for-insolvency", "Termination for the other party's insolvency",
        "Either party may terminate (or the agreement ends) if the other becomes insolvent or bankrupt, files "
        "or suffers a bankruptcy petition, assigns for the benefit of creditors, has a receiver appointed, "
        "enters liquidation or ceases business.", None),
    "assignment_affiliate": (
        "edgar-ex10-assignment-to-affiliate", "Assignment to an affiliate without consent",
        "Of agreements that restrict assignment: a party may assign or transfer the agreement to its affiliate "
        "without the other's consent (with or without notice).", "edgar-ex10-anti-assignment"),
    "assignment_merger": (
        "edgar-ex10-assignment-on-merger", "Assignment to a successor in a merger or sale without consent",
        "Of agreements that restrict assignment: a party may assign or transfer the agreement without the "
        "other's consent to a successor in a merger, acquisition, change of control or sale of all or "
        "substantially all of its business or assets (with or without notice).", "edgar-ex10-anti-assignment"),
    "limitation_period": (
        "edgar-ex10-limitation-period", "Contractual limitation period for claims",
        "The agreement limits the time within which a party may bring a claim or action under it, or alters "
        "the statutory limitation period. Warranty and survival periods, and deadlines to contest an invoice, are not counted.",
        "cuad-cap-on-liability"),
    "dispute_escalation": (
        "edgar-ex10-dispute-escalation", "Escalation or mediation before litigation or arbitration",
        "Before litigation or arbitration the agreement requires (or lets either party require) a prior step: "
        "referral to managers, executives or a governance committee, or mediation. A bare promise to try to "
        "settle in good faith is absent.", "ledgar-arbitration"),
    "insurance_cgl": (
        "edgar-ex10-insurance-cgl", "Supplier must carry commercial general liability insurance",
        "The supplier must maintain commercial general liability (or public liability) insurance.",
        "edgar-ex10-insurance"),
    "insurance_eo": (
        "edgar-ex10-insurance-eo", "Supplier must carry professional liability (E&O) insurance",
        "The supplier must maintain professional liability, errors and omissions, or technology errors and "
        "omissions insurance.", "edgar-ex10-insurance"),
    "insurance_cyber": (
        "edgar-ex10-insurance-cyber", "Supplier must carry cyber liability insurance (incl. data-breach cover)",
        "The supplier must maintain cyber, network security or data-breach liability insurance "
        "(including cover combined with technology E&O).", "edgar-ex10-insurance"),
    "key_personnel": (
        "edgar-ex10-key-personnel", "Key personnel the supplier may not freely remove",
        "The agreement designates individuals or roles as key personnel whom the supplier must assign and "
        "restricts their removal or replacement (consent, notice, a minimum period or a like-for-like "
        "replacement). A right to require removal of staff alone is absent.", None),
    "residuals": (
        "edgar-ex10-residuals", "Residuals: use of what personnel remember",
        "A party may use information or know-how retained in the unaided memory of its personnel (a residuals "
        "clause), however qualified.", "edgar-nda-residuals"),
}
# number key -> (position id, presence field, short, hypothesis, unit, see_also)
DISTRIBUTIONS = {
    "cure_days": ("edgar-ex10-cure-period-magnitude", "termination_for_breach",
                  "Cure period before termination for breach — magnitude (days)",
                  "Of agreements with termination for breach: the days the breaching party has to cure, where one "
                  "period for breach generally is stated (months counted as 30 days).", "days",
                  "vendor-cure-period-magnitude"),
    "months": ("edgar-ex10-limitation-period-magnitude", "limitation_period",
               "Contractual limitation period — magnitude (months)",
               "Of agreements with a contractual limitation period: its length in months (years counted as 12).",
               "months", None),
    "cgl_limit_usd": ("edgar-ex10-insurance-cgl-limit-magnitude", "insurance_cgl",
                      "Commercial general liability insurance limit — magnitude (US dollars per occurrence)",
                      "Of agreements requiring the supplier to carry CGL insurance: the per-occurrence limit in US "
                      "dollars where stated.", "usd", None),
    "eo_limit_usd": ("edgar-ex10-insurance-eo-limit-magnitude", "insurance_eo",
                     "Professional liability (E&O) insurance limit — magnitude (US dollars per claim)",
                     "Of agreements requiring the supplier to carry E&O insurance: the per-claim limit in US dollars "
                     "where stated.", "usd", None),
    "cyber_limit_usd": ("edgar-ex10-insurance-cyber-limit-magnitude", "insurance_cyber",
                        "Cyber liability insurance limit — magnitude (US dollars per claim)",
                        "Of agreements requiring the supplier to carry cyber insurance: the per-claim limit in US "
                        "dollars where stated.", "usd", None),
}


def build_positions(recs, audit):
    second = audit["second_reader"]["fields"]
    restricted = lambda r: r["anti_assignment"] is True     # noqa: E731
    positions, withheld = {}, {}

    def note(key):
        a = second[key]
        return (f"two independent readers agreed on {a['agreement']:.0%} of the {a['compared']} exhibits read "
                f"twice where both calls count")

    def caveat(key, extra=""):
        a = second[key]
        rare = (f" They both found it present in {'none' if not a['both_present'] else 'only ' + str(a['both_present'])} of them, so agreement mostly reflects "
                f"agreed absences." if a.get("both_present", 99) < 5 else "")
        return (f"MODEL-READ, AND NO EXPERT LABEL EXISTS FOR THIS TERM. The only check is consistency: {note(key)}."
                f"{rare} That is not a measure of accuracy. {extra}Every 'present' rests on a quote found verbatim "
                "in the filed text, and every number on its appearing in that quote; 'absent' has no quote behind "
                "it and is the weaker call. Figures omitted under Item 601(b)(10)(iv) cannot be read. " + POPULATION)

    def pos(kind, short, hyp, strata, key, see, extra=""):
        p = {"corpus": CORPUS_ID, "kind": kind,
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp, "strata": strata, "caveat": caveat(key, extra),
             "reader_check": {"kind": "second-reader", "agreement": second[key]["agreement"],
                              "compared": second[key]["compared"]}}
        if see:
            p["see_also"] = see
        return p

    for f, (pid, short, hyp, see) in PRESENCE.items():
        failed = [f] if second[f]["passed"] is False else []
        if failed:
            withheld[pid] = failed
            continue
        applies = restricted if f.startswith("assignment_") else (lambda r: True)
        extra = ("CONDITIONAL: a share of the relationships whose first reading found an anti-assignment "
                 "restriction, never of all. ") if f.startswith("assignment_") else ""
        p = pos("presence", short, hyp, presence(recs, lambda r, f=f: r[f]["present"], applies), f, see, extra)
        exs = exemplars(recs, f, when=applies)
        if exs:
            p["exemplars"] = exs
        positions[pid] = p
    if "edgar-ex10-dispute-escalation" in positions:
        pid = "edgar-ex10-mediation"
        if second["mediation"]["passed"] is False:
            withheld[pid] = ["mediation"]
        else:
            esc = lambda r: r["dispute_escalation"]["present"] is True and r["dispute_escalation"].get("mediation") is not None  # noqa: E731
            p = pos("presence", "Mediation as a step before litigation or arbitration",
                    "Of agreements with an escalation step before a dispute: mediation is one of the steps.",
                    presence(recs, lambda r: r["dispute_escalation"].get("mediation"), esc), "dispute_escalation",
                    None, "CONDITIONAL: a share of the agreements with an escalation step, never of all. Mediation: "
                    + (f"the two readers agreed in {second['mediation']['agree']} of {second['mediation']['compared']} "
                       "exhibits where both found a step. " if second["mediation"]["compared"] else
                       "too few exhibits read twice to compare. "))
            exs = exemplars(recs, "dispute_escalation", when=lambda r: r["dispute_escalation"].get("mediation") is True)
            if exs:
                p["exemplars"] = exs
            positions[pid] = p
    for key, (pid, f, short, hyp, unit, see) in DISTRIBUTIONS.items():
        if PRESENCE[f][0] not in positions or second[key]["passed"] is False:
            withheld[pid] = [k for k in (f, key) if second[k]["passed"] is False]
            continue
        a = second[key]
        extra = (f"The number: the two readers gave the same one in {a['agree']} of {a['compared']} exhibits where "
                 "both gave one" + ("" if a["passed"] is not None else " (too few to test)") + ". ")
        p = pos("distribution", short, hyp,
                distribution(recs, lambda r, f=f, key=key: r[f].get(key), lambda r, f=f: r[f]["present"] is True, unit),
                f, see, extra)
        p["source_presence_position"] = PRESENCE[f][0]
        positions[pid] = p
    return positions, withheld


def build(into):
    rd = load()
    recs = records(rd)
    audit = {
        "what": "checks on the clause reading of the signed services and technology agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-07 before reading; see the docstring of scripts/build_index_ex10_clauses.py",
        "second_reader": second_reader_check(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common())},
        "limits": ["Second-reader agreement shows two readers of different models read alike. It cannot show "
                   "that either is right, and a shared habit of misreading would not appear.",
                   f"{SECOND_READS} exhibits read twice: each agreement rate carries a wide interval, and for a "
                   "rare term most agreed calls are agreed absences."],
    }
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = _strata(recs)
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: termination, assignment, "
                "disputes, insurance, personnel, residuals",
        "measurement": "model-extracted",
        "citation": ("The relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC EDGAR since "
                     "2022-01-01), every exhibit read again under " + RUBRIC + "; checked by a second reader "
                     "of a different model on a random thirty"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": len(recs),
        "contract_type": "signed services and technology agreements filed as material contracts (US filers)",
        "exhibits_read": len(rd["readings"]),
        "positions_withheld": withheld,
        "strata_definitions": {
            "all": f"All {len(recs)} commercial relationships with governing terms on file",
            "technology": f"Software, cloud, data, compute, platform or outsourced technology services, n={len(st['technology'])}",
            "other-services": f"Other services (clinical, logistics, administration, marketing), n={len(st['other-services'])}",
            **first.sample_definitions(recs)},
        "calibration_notes": [
            "MODEL-READ: a model read each exhibit in full under a fixed rubric. Every 'present' rests on a quote "
            "found verbatim in the filed text and every number on its appearing inside that quote; a call that "
            "failed either check is not counted. 'Absent' has no quote behind it.",
            f"NO EXPERT LABEL EXISTS for any of these terms. {audit['second_reader']['exhibits_read_twice']} "
            "exhibits were read twice by readers of different models, the second blind to the first; a term is "
            "indexed only at 90% agreement between them. That shows consistency, not accuracy. Withheld: "
            f"{', '.join(sorted(withheld)) or 'none'}.",
            "The supplier's insurance and key-personnel duties are read of the party providing the services; the "
            "termination, assignment, limitation, escalation and residuals terms of either party.",
            "CONDITIONAL positions (assignment exceptions: of agreements with an anti-assignment restriction; "
            "mediation: of agreements with an escalation step; magnitudes: of agreements with the term) must be "
            "quoted as a share of those agreements, never of all.",
            "Population: what public companies filed as material and what the searches found; exhibits over "
            "45,000 words were never read. The unit is a relationship between two parties.",
            *first.sample_notes(recs)
        ],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        index["positions"] = {k: v for k, v in index["positions"].items() if v["corpus"] != CORPUS_ID}
        index["corpora"].pop(CORPUS_ID, None)
        index["corpora"][CORPUS_ID] = corpus
        index["positions"].update(positions)
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(recs)} relationships; {len(positions)} positions; withheld: {withheld}")
    return recs, audit, positions


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--default-model", required=True, help="model of a first-reading batch not named in --models")
    c.add_argument("--second-model", required=True, help="model of a second-reading batch not named in --models")
    c.add_argument("--models", help="lines of '<batch> <model>' for batches read by another model")
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cache)
    elif args.cmd == "collect":
        collect(args.run, args.default_model, args.second_model, args.models)
    else:
        build(args.into)
