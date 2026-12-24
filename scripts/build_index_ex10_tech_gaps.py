#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: data residency, named security standards,
concrete security obligations and business continuity, read from screened passages of every
exhibit of the 275 EX-10 relationships. No expert labels exist for any of them.

These four were known gaps: no bundled corpus labels them and CUAD has no category for them. A
fixed screen per term finds passages near its words and only those are read, under a rubric fixed
before reading (references/ex10-tech-gaps-rubric.md).

  prepare   one-off: screens every exhibit; lays out the passages of every screened exhibit;
            a second copy of a random SECOND_READS screened exhibits for a blind second reader of
            a different model; and the WHOLE text of a random FULL_READS exhibits (screened or
            not), read by the first reader's model without the screen, to measure what the
            screen and the passage reading miss. All under neutral names, in batches.
  collect   one-off: checks every quote and number, writes data/edgar-ex10-tech-gaps-readings.yaml.
  build     from the committed readings only: writes data/ex10-tech-gaps-audit.json and the
            corpus edgar-ex10-tech-gaps-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_tech_gaps.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_ex10_tech_gaps.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_tech_gaps.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-22, before any passage was read under the rubric:

  * SCREEN. Each term has a pattern and a window (SCREENS); a document is laid out with the
    passages of every term's matches. An exhibit with no match for a term is absent on it unread.
    The patterns were drafted from the rubric's own words, without reading any exhibit.
  * QUOTES. A `true` whose quote is not found verbatim in the text read is not counted either
    way. `rto_hours` must appear in its quote (or the days it converts from) or it is dropped
    (the call stands).
  * NO EXPERT LABEL. Agreement between readers measures consistency, not accuracy, and every
    caveat says so. Two checks, each fixed now:
      - SECOND READER: a random SECOND_READS screened exhibits read again, blind, by a reader of a
        different model. A term needs 90% agreement and, where either reader found it in at least
        five exhibits, 80% positive agreement. A detail is compared where both found the term;
        untested below five pairs, withheld below 90% on five or more.
      - FULL READ: a random FULL_READS exhibits read whole, without the screen, blind. Of the
        exhibits where the full read finds a term, the screened reading must find it in at least
        80% (FULL_FLOOR) when there are five or more (FULL_MIN); fewer is untested. Each miss is
        sorted into a screen miss (the full read's quote is not in the passages laid out) or a
        reading miss (it is).
  * The first, screened reading counts; the second and the full read are only checks. The unit
    is the relationship of the first lens: a term is present if any exhibit has it, unclear if
    none has it and one failed its quote check, otherwise absent. A yes/no detail is yes if any
    exhibit with the term says yes; rto_hours comes from the first exhibit with the term that
    gives one.
"""
import argparse
import collections
import datetime
import json
import os
import random
import re

import yaml

import build_index_ex10_clauses as clauses
import build_index_ex10_nondisparagement as nd
import build_index_ex10_terms as terms

DATA = terms.DATA
CORPUS_ID = "edgar-ex10-tech-gaps-2022"
RUBRIC = "references/ex10-tech-gaps-rubric.md"
SEED = 20261227
READINGS = os.path.join(DATA, "edgar-ex10-tech-gaps-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-tech-gaps-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
POSITIVE_AGREEMENT = 0.80
POSITIVE_MIN = 5
MIN_PAIRS = terms.MIN_PAIRS
FULL_FLOOR, FULL_MIN = 0.80, 5
SECOND_READS = 60
FULL_READS = 20
BATCH_DOCS, BATCH_WORDS = 6, 14000

DR, STD, SEC, BC = "data_residency", "security_standard", "security_obligations", "business_continuity"
FIELDS = (DR, STD, SEC, BC)
_REGION = r"(?:the\s+)?(?:united|u\.\s?s|us\b|european|eea|eu\b|canada|country|countries|territor|jurisdiction|region)"
SCREENS = {
    DR: (r"resid|locali[sz]|\blocated\b|location|(?:stor(?:e|ed|age)|host\w*|process\w*)\s+(?:\w+\s+){0,5}"
         r"(?:in|within|outside)\s+" + _REGION + r"|outside\s+(?:of\s+)?" + _REGION + r"|cross[\s-]border|"
         r"transfer\w*\s+(?:\w+\s+){0,6}(?:outside|across|abroad|countr)|standard\s+contractual|\bsccs?\b|"
         r"privacy\s+(?:framework|shield)|offshor|onshor|sovereign", 250),
    STD: (r"soc\s*[12]|ssae|isae|iso[\s/-]*(?:iec\s*)?27\d{3}|\bpci\b|\bnist\b|fedramp|hitrust|cis\s+controls|"
          r"csa\s+star|certifi|attestation", 250),
    SEC: (r"(?:information|data|cyber|network|physical|technical|organi[sz]ational|administrative|system)[\s-]+secur|"
          r"security\s+(?:program|policy|policies|standard|requirement|measure|control|safeguard|incident|breach|"
          r"exhibit|schedule|addendum|practices)|encrypt|firewall|access\s+controls?|vulnerab|penetration|malware|"
          r"safeguard", 250),
    BC: (r"continuity|disaster|recovery\s+(?:time|point|plan)|\bbcp\b|\bdrp?\b|\brto\b|\brpo\b|back[\s-]?ups?\b|"
         r"redundan|fail[\s-]?over", 250),
}
_SCREENS = {k: (re.compile(p, re.I), pad) for k, (p, pad) in SCREENS.items()}
YN = (True, False)
# detail key -> (field, allowed values or None for a number)
DETAILS = {"fixed_location": (DR, YN), "soc2": (STD, YN), "iso27001": (STD, YN), "tested": (BC, YN),
           "rto_hours": (BC, None)}


def spans(text, fields=FIELDS):
    out = []
    for f in fields:
        pat, pad = _SCREENS[f]
        out += [[max(0, m.start() - pad), min(len(text), m.end() + pad)] for m in pat.finditer(text)]
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [text[a:b] for a, b in merged]


def matched(text):
    return [f for f in FIELDS if _SCREENS[f][0].search(text)]


# ------------------------------------------------------------------------------------ prepare

def prepare(run, cache, seed=SEED):
    import edgar_client
    import harvest_edgar
    units, by_id = clauses.units_and_exhibits()
    rng = random.Random(seed)
    screen, items, texts = {}, [], {}
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            texts[eid] = text
            ps = spans(text)
            screen[eid] = {"words": len(text.split()), "matched": matched(text)}
            if ps:
                items.append({"src": "edgar", "key": eid, "passages": ps})
    for it in items:
        it["words"] = sum(len(p.split()) for p in it["passages"])
    seconds = [dict(it, src="edgar-second") for it in rng.sample(items, SECOND_READS)]
    fulls = [{"src": "edgar-full", "key": e, "passages": [texts[e]], "words": screen[e]["words"]}
             for e in rng.sample(sorted(texts), FULL_READS)]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds, fulls):
        load = None
        for it in group:
            if load is None or load[0] >= BATCH_DOCS or load[1] + it["words"] > BATCH_WORDS:
                batch, load = batch + 1, [0, 0]
            load = [load[0] + 1, load[1] + it["words"]]
            n += 1
            b, name = f"b{batch:03d}", f"doc_{n:04d}"
            nd._write(run, b, name, it["passages"])
            keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    with open(os.path.join(run, "screen.json"), "w") as fh:
        json.dump(screen, fh, indent=1)
    c = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(c)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")


# ------------------------------------------------------------------------------------ collect

def _number_ok(v, quote):
    low = quote.lower()
    return terms.plain_in(v, quote) or (v % 24 == 0 and terms.plain_in(v / 24, quote) and "day" in low)


def reading_of(raw, text):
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
    for key, (f, allowed) in DETAILS.items():
        if out[f]["present"] is not True:
            continue
        raw_v = (raw.get(f) or {}).get(key)
        if allowed is None:
            v = terms._num(raw_v)
            if v is not None and v > 0:
                if _number_ok(v, out[f]["quote"]):
                    out[f][key] = terms._tidy(v)
                else:
                    dropped.append(f"{f}.{key}")
                    out[f][key] = None
            else:
                out[f][key] = None
        else:
            out[f][key] = raw_v if isinstance(raw_v, bool) else None
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def collect(run, default_model, second_model, models_path):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    with open(os.path.join(run, "screen.json")) as fh:
        screen = json.load(fh)
    model_of = {}
    if models_path:
        with open(models_path) as fh:
            for line in fh:
                if line.split():
                    model_of[line.split()[0]] = line.split(None, 1)[1].strip()
    _units, by_id = clauses.units_and_exhibits()
    firsts, seconds, fulls, missing = [], [], [], []
    passages_of = {}
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            text = fh.read()
        rd = reading_of(raw, text)
        second = meta["src"] == "edgar-second"
        model = model_of.get(meta["batch"], second_model if second else default_model)
        m = by_id[meta["key"]]
        who = {"id": m["id"], "read": today, "reader_model": model}
        if second:
            seconds.append({**who, **rd})
        elif meta["src"] == "edgar-full":
            fulls.append({**who, "words": meta["words"], **rd})
        else:
            passages_of[m["id"]] = terms._norm(text)
            firsts.append({**who, "filer": m["filer"], "filed": m["filed"], "url": m["url"], "title": m["title"],
                           "passage_words": meta["words"], **rd})
    if missing:
        raise SystemExit(f"missing outputs: {missing}")
    for r in fulls:      # was the full read's quote inside the passages the screen laid out?
        r["quote_in_screened_passages"] = {
            f: (terms._norm(r[f]["quote"]) in passages_of.get(r["id"], "")) for f in FIELDS
            if r[f]["present"] is True}
    by_first = {r["id"]: r["reader_model"] for r in firsts}
    same = [s["id"] for s in seconds if by_first.get(s["id"]) == s["reader_model"]]
    counts = lambda rs: json.dumps(dict(collections.Counter(r["reader_model"] for r in rs).most_common()))  # noqa: E731
    with open(READINGS, "w") as fh:
        yaml.safe_dump({
            "rubric": RUBRIC, "read": today, "seed": SEED,
            "screen": {"patterns": {f: {"pattern": p, "pad_characters": pad} for f, (p, pad) in SCREENS.items()},
                       "note": "an exhibit with no match for any term was not read and is absent on every term"},
            "reader": "general-purpose models, one batch of up to six screened exhibits (neutral file names) per "
                      "reader; each reading names its model: " + counts(firsts),
            "second_reader": f"a random {SECOND_READS} screened exhibits again; had not seen the first reading; a "
                             "different model from the first reader of the same exhibit"
                             + (f" except {len(same)}: {same}" if same else "") + ": " + counts(seconds),
            "full_reader": f"a random {FULL_READS} exhibits (screened or not) read whole, without the screen, blind: "
                           + counts(fulls),
            "checks": "every quote was found verbatim in the text read; a 'present' whose quote was not found has "
                      "present: null",
            "edgar_screen": screen,
            "exhibits_read": len(firsts), "readings": firsts,
            "second_readings_note": "the same screened passages read again; a check, never counted",
            "second_readings": seconds,
            "full_readings_note": "the whole exhibit read without the screen; a check, never counted",
            "full_readings": fulls}, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} first, {len(seconds)} second and {len(fulls)} full readings")


# ------------------------------------------------------------------------------------ build

def load():
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def _view(r, key):
    if key in FIELDS:
        return r[key]["present"]
    f = DETAILS[key][0]
    return r[f].get(key) if r[f]["present"] is True else None


def second_reader_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    pairs = [(firsts[s["id"]], s) for s in rd["second_readings"] if s["id"] in firsts]
    out = {}
    for key in list(FIELDS) + list(DETAILS):
        both = [(_view(a, key), _view(b, key)) for a, b in pairs]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key in FIELDS:
            yy = sum(1 for a, b in both if a is True and b is True)
            fy, sy = sum(1 for a, _b in both if a is True), sum(1 for _a, b in both if b is True)
            pa = round(2 * yy / (fy + sy), 4) if fy + sy else None
            row.update({"both_present": yy, "first_only": fy - yy, "second_only": sy - yy, "positive_agreement": pa,
                        "positive_tested": max(fy, sy) >= POSITIVE_MIN})
            row["passed"] = (bool(both) and row["agreement"] >= PASS_AGREEMENT
                             and (not row["positive_tested"] or pa >= POSITIVE_AGREEMENT))
        else:
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def full_read_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    out = {"exhibits_read_whole": len(rd["full_readings"])}
    for f in FIELDS:
        found = [r for r in rd["full_readings"] if r[f]["present"] is True]
        caught, screen_miss, read_miss = [], [], []
        for r in found:
            first = firsts.get(r["id"])
            if first and first[f]["present"] is True:
                caught.append(r["id"])
            elif r["quote_in_screened_passages"].get(f):
                read_miss.append(r["id"])
            else:
                screen_miss.append(r["id"])
        extra = [r["id"] for r in rd["full_readings"] if r[f]["present"] is False
                 and firsts.get(r["id"]) and firsts[r["id"]][f]["present"] is True]
        n = len(found)
        out[f] = {"full_read_present": n, "screened_reading_found": len(caught),
                  "recall": round(len(caught) / n, 4) if n else None,
                  "missed_by_screen": screen_miss, "missed_in_reading": read_miss,
                  "screened_only": extra,
                  "passed": None if n < FULL_MIN else len(caught) / n >= FULL_FLOOR}
    return out


def records(rd):
    units, _by_id = clauses.units_and_exhibits()
    by_id = {r["id"]: r for r in rd["readings"]}
    screen = rd["edgar_screen"]
    recs = []
    for u in units:
        if not all(e in screen for e in u["exhibits"]):
            continue
        rs = [by_id.get(e) for e in u["exhibits"]]
        rec = {"lead": u["lead"], "filer": u["filer"], "filed": u["filed"], "type": u["type"],
               "signed_year": u["signed_year"],
               "exhibits": list(u["exhibits"])}
        for f in FIELDS:
            vals = [r[f]["present"] if r else False for r in rs]
            withs = [r for r in rs if r and r[f]["present"] is True]
            hit = withs[0] if withs else None
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None, **({"quote": hit[f]["quote"]} if hit else {})}
            for key, (df, allowed) in DETAILS.items():
                if df != f or not hit:
                    continue
                vs = [r[f].get(key) for r in withs if r[f].get(key) is not None]
                if allowed is None:
                    rec[f][key] = vs[0] if vs else None
                else:
                    rec[f][key] = True if True in vs else (False if vs else None)
        recs.append(rec)
    return recs


POPULATION = clauses.POPULATION
SHORT = {
    DR: ("edgar-ex10-data-residency", "Limits on where data is kept or sent (residency, or a condition on "
         "cross-border transfer)",
         "The agreement limits where customer data may be stored, processed or accessed: it must stay in a named "
         "country or region, may not leave one (or only with consent), or may leave only under a stated transfer "
         "mechanism such as standard contractual clauses. A bare duty to comply with data protection law is absent."),
    STD: ("edgar-ex10-security-standard", "Supplier bound to a named security standard or certification",
          "The supplier must hold, maintain, comply with or report against a named external security standard "
          "(SOC 1 or 2, SSAE 16/18, ISAE 3402, ISO 27001, PCI DSS, NIST, FedRAMP, HITRUST and the like). "
          "'Industry standard' security with no standard named, and a named law alone, are absent."),
    SEC: ("edgar-ex10-security-obligations", "Supplier bound to concrete security safeguards",
          "The supplier must maintain a written information security programme or at least one concrete "
          "safeguard (encryption, access controls, vulnerability testing, logging, background checks, a security "
          "exhibit given in the filing). Bare confidentiality, 'reasonable security' and breach notice alone are "
          "absent."),
    BC: ("edgar-ex10-business-continuity", "Business continuity or disaster recovery obligation",
         "The supplier must maintain a business continuity or disaster recovery plan or capability, back up the "
         "customer's data on a stated basis, or meet a recovery time or point objective. A force majeure clause "
         "that only excuses performance, and an uptime commitment alone, are absent."),
}
_yes = lambda f, k: (lambda r: r[f].get(k) is True)  # noqa: E731
_known = lambda f, k: (lambda r: r[f].get(k) is not None)  # noqa: E731
# conditional positions: id -> (field, short, hypothesis, value of the record, applies, detail)
CONDITIONAL = {
    "edgar-ex10-data-residency-fixed-location": (
        DR, "Data residency names a country or region the data must stay in",
        "Of agreements with a data residency term: it names a country or region the data must stay in, rather "
        "than only setting conditions for a transfer.", _yes(DR, "fixed_location"), _known(DR, "fixed_location"),
        "fixed_location"),
    "edgar-ex10-security-standard-soc2": (
        STD, "The named security standard includes a SOC 2 (or SSAE 16/18 SOC) report",
        "Of agreements binding the supplier to a named security standard: a SOC 2 or SSAE 16/18 SOC report is "
        "named.", _yes(STD, "soc2"), _known(STD, "soc2"), "soc2"),
    "edgar-ex10-security-standard-iso27001": (
        STD, "The named security standard includes ISO/IEC 27001",
        "Of agreements binding the supplier to a named security standard: ISO/IEC 27001 is named.",
        _yes(STD, "iso27001"), _known(STD, "iso27001"), "iso27001"),
    "edgar-ex10-business-continuity-tested": (
        BC, "Business continuity plan must be tested",
        "Of agreements with a business continuity or disaster recovery obligation: the plan must be tested, or "
        "its test results shared.", _yes(BC, "tested"), _known(BC, "tested"), "tested"),
}
RTO = ("edgar-ex10-business-continuity-rto-magnitude", "Recovery time objective (hours)",
       "Of agreements with a business continuity obligation: the recovery time objective in hours, where one is "
       "stated (a day counted as 24 hours).")


def build_positions(recs, audit):
    second, full = audit["second_reader"]["fields"], audit["full_read_check"]
    positions, withheld = {}, {}

    def checks(f):
        a, fr = second[f], full[f]
        return ("NO EXPERT LABEL EXISTS FOR THIS TERM: the checks below measure whether readers and the screen "
                "agree, not whether they are right. MODEL-READ THROUGH A KEYWORD SCREEN. On "
                f"{a['compared']} exhibits read twice by readers of different models they agreed on "
                f"{a['agreement']:.0%}"
                + (f" (positive agreement {a['positive_agreement']:.0%})" if a["positive_agreement"] is not None else "")
                + f". Of {full['exhibits_read_whole']} random exhibits read whole without the screen, "
                + (f"{fr['full_read_present']} had the term and the screened reading found {fr['screened_reading_found']}"
                   + ("" if fr["passed"] is not None else " (too few to test)")
                   if fr["full_read_present"] else "none had the term (untested)") + ". ")

    tail = ("Every 'present' rests on a quote found verbatim in the filed text; 'absent' has no quote behind it, and "
            "an exhibit the screen did not match is absent unread. A term in a policy or exhibit referred to but not "
            "filed counts as absent. " + POPULATION)

    def wider(f):
        if f != DR:
            return ""
        has = [r for r in recs if r[DR]["present"] is True]
        fixed = sum(1 for r in has if r[DR].get("fixed_location") is True)
        return (f"WIDER THAN DATA RESIDENCY: a clause that lets data leave a region only with consent, or only under "
                f"a transfer mechanism such as standard contractual clauses, counts; {fixed} of the {len(has)} "
                "agreements with the term keep data in a named place (edgar-ex10-data-residency-fixed-location). "
                "Do not quote this figure as the share with a residency requirement. ")

    whole = audit.get("whole_read_check")      # every exhibit read whole, later: build_index_ex10_whole_read.py

    def check_of(f):
        a, fr = second[f], full[f]
        out = {"kind": "second-reader", "agreement": a["agreement"], "compared": a["compared"],
               "positive_agreement": a["positive_agreement"], "full_read_recall": fr["recall"],
               "full_read_present": fr["full_read_present"]}
        if whole:       # the larger check replaces the 20-exhibit one as the measure of recall
            out.update(full_read_recall=whole[f]["recall"], full_read_present=whole[f]["whole_read_present"])
        return out

    def recall_note(f):
        if not whole:
            return ""
        import build_index_ex10_whole_read as whole_read
        return whole_read.recall_sentence(whole[f])

    for f in FIELDS:
        pid, short, hyp = SHORT[f]
        fails = [k for k, ok in ((f"{f} (second reader)", second[f]["passed"]),
                                 (f"{f} (full read)", full[f]["passed"] is not False)) if not ok]
        if fails:
            withheld[pid] = fails
            continue
        p = {"corpus": CORPUS_ID, "kind": "presence",
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp, "strata": clauses.presence(recs, lambda r, f=f: r[f]["present"]),
             "caveat": wider(f) + checks(f) + recall_note(f) + tail, "reader_check": check_of(f)}
        exs = clauses.exemplars(recs, f)
        if exs:
            p["exemplars"] = exs
        positions[pid] = p
    for pid, (f, short, hyp, value, applies, detail) in CONDITIONAL.items():
        parent = SHORT[f][0]
        a = second[detail]
        if parent not in positions or a["passed"] is False:
            withheld[pid] = [k for k, ok in ((f, parent in positions), (detail, a["passed"] is not False)) if not ok]
            continue
        p = {"corpus": CORPUS_ID, "kind": "presence",
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp,
             "strata": clauses.presence(recs, lambda r, v=value, ap=applies: (bool(v(r)) if ap(r) else None),
                                        lambda r, f=f, ap=applies: r[f]["present"] is True and ap(r)),
             "caveat": ("CONDITIONAL: a share of the agreements with the term, never of all. The detail: two readers "
                        f"gave the same answer in {a['agree']} of {a['compared']} exhibits where both found the term"
                        + ("" if a["passed"] is not None else " (too few to test)") + ". " + checks(f) + tail),
             "reader_check": {"kind": "second-reader", "agreement": a["agreement"], "compared": a["compared"]},
             "see_also": parent}
        exs = clauses.exemplars(recs, f, when=lambda r, v=value, ap=applies: ap(r) and bool(v(r)))
        if exs:
            p["exemplars"] = exs
        positions[pid] = p
    pid, short, hyp = RTO
    a = second["rto_hours"]
    if SHORT[BC][0] not in positions or a["passed"] is False:
        withheld[pid] = [k for k, ok in ((BC, SHORT[BC][0] in positions),
                                         ("rto_hours (second reader)", a["passed"] is not False)) if not ok]
    else:
        positions[pid] = {
            "corpus": CORPUS_ID, "kind": "distribution",
            "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
            "hypothesis": hyp,
            "strata": clauses.distribution(recs, lambda r: r[BC].get("rto_hours"),
                                           lambda r: r[BC]["present"] is True, "hours"),
            "caveat": (f"The number: two readers gave the same one in {a['agree']} of {a['compared']} exhibits where "
                       "both gave one" + ("" if a["passed"] is not None else " (too few to test)") + ". "
                       + checks(BC) + tail),
            "reader_check": {"kind": "second-reader", "agreement": a["agreement"], "compared": a["compared"]},
            "source_presence_position": SHORT[BC][0]}
    return positions, withheld


def _whole_read(rd):
    """The recall of this screened reading against the later whole reading of every exhibit, where
    that reading is on file. It never gates a position: the 20-exhibit check fixed on 2026-12-22 does."""
    import build_index_ex10_whole_read as whole_read
    if not whole_read.available():
        return {}
    return {"whole_read_check": whole_read.recall_check("tech_gaps", rd)}


def build(into):
    rd = load()
    recs = records(rd)
    scr = rd["edgar_screen"]
    audit = {
        "what": "checks on the data residency, security and continuity reading of the signed services and technology "
                "agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-22 before reading; see the docstring of scripts/build_index_ex10_tech_gaps.py",
        "screen": {"patterns": {f: {"pattern": p, "pad_characters": pad} for f, (p, pad) in SCREENS.items()},
                   "exhibits": len(scr), "exhibits_screened": sum(1 for v in scr.values() if v["matched"]),
                   "exhibits_matched_by_term": {f: sum(1 for v in scr.values() if f in v["matched"]) for f in FIELDS}},
        "second_reader": second_reader_check(rd),
        "full_read_check": full_read_check(rd),
        **_whole_read(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common()),
                   "corrections": rd.get("corrections", [])},
        "limits": ["No expert label exists for any of these terms: second-reader agreement shows two readers of "
                   "different models read alike, and the full read shows what the screen loses, not that any "
                   "reading is right.",
                   "A clause worded without any listed word is missed and counted absent.",
                   f"{SECOND_READS} exhibits read twice and {FULL_READS} read whole: each rate carries a wide interval."],
    }
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = clauses._strata(recs)
    sr, fr = audit["second_reader"], audit["full_read_check"]
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: data residency, security and continuity",
        "measurement": "model-extracted",
        "citation": ("The relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC EDGAR since "
                     "2022-01-01), every exhibit screened and the passages found read under " + RUBRIC
                     + f"; checked by a second reader of a different model on a random {SECOND_READS} exhibits and "
                     f"by reading a random {FULL_READS} exhibits whole; no expert labels exist"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": len(recs),
        "contract_type": "signed services and technology agreements filed as material contracts (US filers)",
        "exhibits_read": len(rd["readings"]),
        "positions_withheld": withheld,
        "strata_definitions": {
            "all": f"All {len(recs)} commercial relationships with governing terms on file",
            "technology": f"Software, cloud, data, compute, platform or outsourced technology services, n={len(st['technology'])}",
            "other-services": f"Other services (clinical, logistics, administration, marketing), n={len(st['other-services'])}",
            **clauses.first.sample_definitions(recs)},
        "calibration_notes": [
            "NO EXPERT LABEL: no bundled corpus labels these terms, so nothing here is checked against an expert. "
            "Reader agreement measures consistency, not accuracy.",
            "SCREENED, THEN MODEL-READ: every exhibit was searched for fixed word lists, one per term; only passages "
            f"near a match were read ({audit['screen']['exhibits_screened']} of {audit['screen']['exhibits']} "
            "exhibits). An exhibit without a match is absent unread.",
            f"SECOND READER: {sr['exhibits_read_twice']} random screened exhibits read again, blind, by a different "
            "model: " + "; ".join(f"{f.replace('_', ' ')} {sr['fields'][f]['agreement']:.0%}" for f in FIELDS)
            + ". A term is indexed only at 90% agreement (and 80% positive agreement with five or more positives).",
            f"FULL READ: {fr['exhibits_read_whole']} random exhibits read whole without the screen; the screened "
            "reading found " + "; ".join(
                f"{f.replace('_', ' ')} {fr[f]['screened_reading_found']} of {fr[f]['full_read_present']}"
                for f in FIELDS) + ". A term needs 80% here with five or more found.",
            "Withheld: " + (", ".join(sorted(withheld)) or "none") + ".",
            "A security policy, data protection addendum or continuity plan referred to by name but not filed is not "
            "read, so a term that lives only there is counted absent: the figures are a floor.",
            "CONDITIONAL positions (fixed location, SOC 2, ISO 27001, testing, recovery time) are shares of "
            "agreements with the term, never of all.",
            "Population: what public companies filed as material and what the searches found; exhibits over 45,000 "
            "words were never read by the first lens. The unit is a relationship between two parties.",
            *clauses.first.sample_notes(recs)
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
    c.add_argument("--default-model", required=True)
    c.add_argument("--second-model", required=True)
    c.add_argument("--models")
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cache)
    elif args.cmd == "collect":
        collect(args.run, args.default_model, args.second_model, args.models)
    else:
        build(args.into)
