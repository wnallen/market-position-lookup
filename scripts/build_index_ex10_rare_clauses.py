#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: no-solicit of customers, third-party beneficiary,
covenant not to sue and rights of first refusal, offer or negotiation, read from screened
passages of every exhibit of the 275 EX-10 relationships and checked against CUAD's experts.

CUAD labels these four categories, but no lens had asked them of the 2022-onward agreements. They are
rare and distinctively worded, so a fixed screen finds the passages and only those are read,
under a rubric fixed before reading (references/ex10-rare-clauses-rubric.md). Every CUAD
contract the screen matches is read too, so each term is checked against CUAD's experts on all
510 contracts.

  prepare   one-off: screens every exhibit and every CUAD contract; lays out the passages of
            every screened exhibit and every screened CUAD contract, EDGAR and CUAD mixed under
            neutral names; and a second copy of a random SECOND_READS screened exhibits for a
            blind second reader of a different model.
  collect   one-off: checks every quote, records CUAD's expert labels, writes
            data/edgar-ex10-rare-clauses-readings.yaml.
  build     from the committed readings only: writes data/ex10-rare-clauses-audit.json and the
            corpus edgar-ex10-rare-clauses-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_rare_clauses.py prepare --run <dir> --cuad-json CUADv1.json [--cache DIR]
    python3 scripts/build_index_ex10_rare_clauses.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_rare_clauses.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-21, before any passage was read under the rubric:

  * SCREEN. Each term has a pattern and a window (SCREENS); the passages of a document are the
    union of every term's windows. A document with no match for any term is absent on every
    term unread. The patterns were settled on CUAD's expert positives, so the screen's recall
    on CUAD is in-sample and is published as such.
  * QUOTES. A `true` whose quote is not found verbatim in the passages read is not counted
    either way.
  * CUAD CHECK. Every term is scored on all 510 CUAD contracts (a contract the screen does not
    match is absent unread). A term is indexed only if the screen and reader together agree
    with CUAD's experts on at least 90% and reach CLASS_FLOOR (80%) sensitivity and specificity.
  * SECOND READER. A random SECOND_READS screened exhibits are read again, blind, by a reader of
    a different model. A term needs 90% agreement and, where either reader found it in at
    least five exhibits, 80% positive agreement. A detail (after_end, mutual, affiliates,
    ip_challenge, kind) is compared where both found the term; untested below five pairs,
    withheld below 90% on five or more.
  * The first reading counts; the second is only a check. The unit is the relationship of the
    first lens: a term is present if any exhibit has it, unclear if none has it and one failed
    its quote check, otherwise absent. Details come from the exhibit whose quote is used.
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
CORPUS_ID = "edgar-ex10-rare-clauses-2022"
RUBRIC = "references/ex10-rare-clauses-rubric.md"
SEED = 20261224
READINGS = os.path.join(DATA, "edgar-ex10-rare-clauses-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-rare-clauses-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
POSITIVE_AGREEMENT = 0.80
POSITIVE_MIN = 5
CLASS_FLOOR = 0.80
MIN_PAIRS = terms.MIN_PAIRS
CUAD_SAMPLE = 510  # every CUAD contract: the terms are rare
SECOND_READS = 60
BATCH_DOCS, BATCH_WORDS = 6, 14000

NOSOL, TPB, CNS, ROFR = "no_solicit_customers", "third_party_beneficiary", "covenant_not_to_sue", "rofr"
FIELDS = (NOSOL, TPB, CNS, ROFR)
CUAD_QUESTION = {NOSOL: "No-Solicit Of Customers", TPB: "Third Party Beneficiary", CNS: "Covenant Not To Sue",
                 ROFR: "Rofr/Rofo/Rofn"}
CUAD_TWIN = {NOSOL: "cuad-no-solicit-of-customers", TPB: "cuad-third-party-beneficiary",
             CNS: "cuad-covenant-not-to-sue", ROFR: "cuad-rofr-rofo-rofn"}
NARROWER = ()
SCREENS = {
    NOSOL: (r"solicit|entic|divert|\binduce|interfer\w*\s+with|take\s+away|(?:sell|supply|provide|market)\w*\s+"
            r"(?:\w+\s+){0,6}(?:directly\s+)?to\s+(?:any\s+)?(?:of\s+)?(?:the\s+)?(?:\w+\s+){0,2}customers|customers?\s+"
            r"(?:or\s+\w+\s+)?of\s+(?:the\s+)?(?:other\s+party|company|licensor|licensee|distributor|supplier|[A-Z]\w+)|"
            r"accept\s+(?:any\s+)?(?:business|orders?)\s+from|circumvent|contact\s+(?:any|the)\s+(?:of\s+)?(?:\w+\s+){0,2}"
            r"(?:customer|client)|recruit|(?:customers|clients|merchants)\s+(?:\w+\s+){0,4}(?:recruited|introduced|"
            r"referred|developed)|enter\s+into,?\s+or\s+otherwise\s+arrange|(?:sell|supply|provide)\s+(?:\w+\s+){0,4}to\s+"
            r"any\s+third|directly\s+or\s+indirectly", 250),
    TPB: (r"beneficiar|confer|other\s+than\s+the\s+parties|(?:is\s+)?not\s+a\s+party\s+(?:to|hereto)|enforceable\s+by|"
          r"right\s+to\s+enforce|entitled\s+to\s+enforce|privity|\bbenefits?\s+of\b|for\s+the\s+(?:sole\s+|exclusive\s+)?"
          r"benefit|successors?\s+of\s+any", 300),
    CNS: (r"\bsue\b|\bsuit\b|contest|challeng|dispute\s+(?:the|or)|deny\s+the\s+validity|\battack|impair\s+the|oppose|"
          r"assert\s+(?:any\s+)?(?:claim|action)|bring\s+(?:any\s+)?(?:claim|action)|invalid|validity|waive|releas|"
          r"not\s+(?:to\s+)?(?:\w+\s+){0,4}(?:register|claim)|any\s+claims?\b|acknowledg\w*\s+(?:\w+\s+){0,3}"
          r"(?:ownership|right|title)|do\s+or\s+suffer|any\s+act\s+(?:or\s+thing\s+)?(?:which|that)", 300),
    ROFR: (r"first\s+(?:right|refusal|offer|negotiat\w*|option|look|opportunity)|right\s+of\s+first|\boptions?\b|"
           r"right\s+to\s+match|match\s+(?:the|any|such)\s+(?:\w+\s+)?(?:offer|terms|bid)|negotiate\s+(?:in\s+good\s+"
           r"faith\s+)?(?:exclusively|first)|before\s+(?:offering|negotiating|entering|granting|selling)|prior\s+to\s+"
           r"(?:offering|negotiating|entering|granting|selling)|(?:first|prior)\s+offer\s+(?:it|them|such|the)|opportunit|"
           r"preferential|prior\s+right|first\s+consideration|shall\s+first|first\s+(?:make|provide|notify|offer|give|"
           r"present)|desires?\s+to\s+add|elects?\s+(?:not\s+)?to|go\s+forward|accept\s+or\s+reject|proposes?\s+to\s+"
           r"(?:sell|issue|license|grant)|intends?\s+to\s+(?:sell|abandon|license|transfer)|abandon|right\s+to\s+"
           r"(?:purchase|acquire|negotiate|buy)|consent,?\s+enter\s+into", 300),
}
_SCREENS = {k: (re.compile(p, re.I), pad) for k, (p, pad) in SCREENS.items()}
# detail key -> (field, allowed values)
DETAILS = {"after_end": (NOSOL, (True, False)),
           "mutual": (NOSOL, (True, False)),
           "affiliates": (TPB, (True, False)),
           "ip_challenge": (CNS, (True, False)),
           "kind": (ROFR, ("refusal", "offer", "negotiation", "other"))}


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


def cuad_docs(cuad_json):
    with open(cuad_json) as fh:
        data = json.load(fh)["data"]
    out = []
    for doc in data:
        para = doc["paragraphs"][0]
        expert = {}
        for f, q in CUAD_QUESTION.items():
            qa = next(x for x in para["qas"] if x["id"].endswith("__" + q))
            expert[f] = bool(qa["answers"])
        out.append({"title": doc["title"], "text": para["context"], "expert": expert})
    if len(out) != 510:
        raise SystemExit(f"expected CUAD's 510 contracts, found {len(out)}")
    return out


# ------------------------------------------------------------------------------------ prepare

def prepare(run, cache, cuad_json, seed=SEED):
    import edgar_client
    import harvest_edgar
    units, by_id = clauses.units_and_exhibits()
    rng = random.Random(seed)
    screen = {"edgar": {}, "cuad": {}}
    items = []
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            ps = spans(text)
            screen["edgar"][eid] = {"words": len(text.split()), "matched": matched(text)}
            if ps:
                items.append({"src": "edgar", "key": eid, "passages": ps})
    docs = cuad_docs(cuad_json)
    sample = set(rng.sample([d["title"] for d in docs], CUAD_SAMPLE))
    for d in docs:
        m = matched(d["text"])
        ps = spans(d["text"]) if d["title"] in sample else []
        screen["cuad"][d["title"]] = {"expert": d["expert"], "sample": d["title"] in sample, "matched": m,
                                      "read": bool(ps)}
        if ps:
            items.append({"src": "cuad", "key": d["title"], "passages": ps})
    for it in items:
        it["words"] = sum(len(p.split()) for p in it["passages"])
    edgar_items = [it for it in items if it["src"] == "edgar"]
    seconds = [dict(it, src="edgar-second") for it in rng.sample(edgar_items, SECOND_READS)]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds):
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
        v = (raw.get(f) or {}).get(key)
        out[f][key] = v if v in allowed else None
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
    firsts, cuad, seconds, missing = [], {}, [], []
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
        second = meta["src"] == "edgar-second"
        model = model_of.get(meta["batch"], second_model if second else default_model)
        if meta["src"] == "cuad":
            cuad[meta["key"]] = {"reader_model": model, **rd}
            continue
        m = by_id[meta["key"]]
        who = {"id": m["id"], "read": today, "reader_model": model}
        if second:
            seconds.append({**who, **rd})
        else:
            firsts.append({**who, "filer": m["filer"], "filed": m["filed"], "url": m["url"], "title": m["title"],
                           "passage_words": meta["words"], **rd})
    if missing:
        raise SystemExit(f"missing outputs: {missing}")
    calibration = [{"title": t, **s, **({"reading": cuad[t]} if t in cuad else {})}
                   for t, s in sorted(screen["cuad"].items())]
    by_first = {r["id"]: r["reader_model"] for r in firsts}
    same = [s["id"] for s in seconds if by_first.get(s["id"]) == s["reader_model"]]
    counts = lambda rs: json.dumps(dict(collections.Counter(r["reader_model"] for r in rs).most_common()))  # noqa: E731
    with open(READINGS, "w") as fh:
        yaml.safe_dump({
            "rubric": RUBRIC, "read": today, "seed": SEED,
            "screen": {"patterns": {f: {"pattern": p, "pad_characters": pad} for f, (p, pad) in SCREENS.items()},
                       "note": "a document with no match for any term was not read and is absent on every term"},
            "reader": "general-purpose models, one batch of up to six screened documents (EDGAR exhibits and CUAD "
                      "contracts mixed, neutral file names) per reader; each reading names its model: "
                      + counts(firsts + list(cuad.values())),
            "second_reader": f"a random {SECOND_READS} screened EDGAR exhibits again; had not seen the first reading; a "
                             "different model from the first reader of the same exhibit"
                             + (f" except {len(same)}: {same}" if same else "") + ": " + counts(seconds),
            "checks": "every quote was found verbatim in the passages read; a 'present' whose quote was not found has "
                      "present: null",
            "edgar_screen": screen["edgar"],
            "exhibits_read": len(firsts), "readings": firsts,
            "cuad_calibration_note": "all 510 CUAD contracts; 'expert' is CUAD's label per term (any answer span); "
                                     "every contract the screen matched was read ('read'); the others are absent unread",
            "cuad_calibration": calibration,
            "second_readings_note": "the same exhibit read again; a check, never counted",
            "second_readings": seconds}, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(firsts)} EDGAR first, {len(cuad)} CUAD and {len(seconds)} second readings")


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


def cuad_check(rd):
    cal = rd["cuad_calibration"]
    out = {"contracts": len(cal), "sample": sum(1 for c in cal if c["sample"])}
    for f in FIELDS:
        pop = cal
        rows = [(c["reading"][f]["present"] if "reading" in c else False, c["expert"][f]) for c in pop]
        unclear = sum(1 for r, _e in rows if r is None)
        rows = [(r, e) for r, e in rows if r is not None]
        tp = sum(1 for r, e in rows if r and e)
        fp = sum(1 for r, e in rows if r and not e)
        fn = sum(1 for r, e in rows if not r and e)
        tn = sum(1 for r, e in rows if not r and not e)
        agree = terms._rate(tp + tn, len(rows))
        sens = tp / (tp + fn) if tp + fn else None
        spec = tn / (tn + fp) if tn + fp else None
        pos = [c for c in pop if c["expert"][f]]
        out[f] = {"population": "all 510", "cuad_label": CUAD_QUESTION[f],
                  "gated_on": "specificity" if f in NARROWER else "agreement, sensitivity and specificity", **agree,
                  "true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn,
                  "unclear_excluded": unclear,
                  "sensitivity": round(sens, 4) if sens is not None else None,
                  "specificity": round(spec, 4) if spec is not None else None,
                  "screen_recall": {"expert_present": len(pos),
                                    "matched_by_term_pattern": sum(1 for c in pos if f in c["matched"]),
                                    "note": "in-sample: the patterns were settled on CUAD's expert positives"},
                  "false_positive_titles": [c["title"] for c in pop if not c["expert"][f]
                                            and "reading" in c and c["reading"][f]["present"] is True],
                  "false_negative_titles": [c["title"] for c in pos
                                            if not ("reading" in c and c["reading"][f]["present"] is True)],
                  "passed": ((spec or 0) >= CLASS_FLOOR if f in NARROWER else
                             (agree["agreement"] or 0) >= PASS_AGREEMENT and (sens or 0) >= CLASS_FLOOR
                             and (spec or 0) >= CLASS_FLOOR)}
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
            hit = next((r for r in rs if r and r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
        recs.append(rec)
    return recs


POPULATION = clauses.POPULATION
SHORT = {NOSOL: ("edgar-ex10-no-solicit-of-customers", "No-solicit of customers",
                 "A party may not solicit, divert, contact or take business from the other's customers, clients or "
                 "business partners (or those introduced under the agreement), during the term, after it or both. A "
                 "no-hire of employees alone, a general non-compete and confidentiality of customer lists are absent."),
         TPB: ("edgar-ex10-third-party-beneficiary", "A non-party may enforce the agreement",
               "Someone who is not a party (affiliates, indemnified persons, a named company) is expressly a "
               "beneficiary or may enforce some or all of the agreement, including where a no-third-party-beneficiary "
               "clause names an exception. A plain denial of third-party rights is absent."),
         CNS: ("edgar-ex10-covenant-not-to-sue", "Covenant not to sue, release or waiver of claims, or IP no-challenge",
               "A party may not contest the other's ownership or the validity of its intellectual property, or "
               "covenants not to sue or assert claims for matters outside the agreement (infringement, claims against "
               "customers, released claims). A general release or waiver of claims counts, as it does under CUAD's "
               "label. Limitations of liability, damages exclusions and indemnities are absent."),
         ROFR: ("edgar-ex10-rofr-rofo-rofn", "Right of first refusal, offer or negotiation",
                "A party has a first-in-line right to buy, license, market, distribute or supply something (equity, "
                "technology, assets, new products, an extension): the other must offer it first, notify it before "
                "dealing with others, or let it match. An ordinary renewal option is absent.")}
# conditional positions: id -> (field, short, hypothesis, value of the record, applies, detail)
_known = lambda f, k: (lambda r: r[f].get(k) is not None)  # noqa: E731
CONDITIONAL = {
    "edgar-ex10-no-solicit-of-customers-after-term": (
        NOSOL, "Customer no-solicit continues after the agreement ends",
        "Of agreements with a no-solicit of customers where the period is clear: it continues for a period after the "
        "agreement ends.", lambda r: r[NOSOL].get("after_end"), _known(NOSOL, "after_end"), "after_end"),
    "edgar-ex10-no-solicit-of-customers-mutual": (
        NOSOL, "Customer no-solicit binds both parties",
        "Of agreements with a no-solicit of customers: it binds both parties.",
        lambda r: r[NOSOL].get("mutual"), _known(NOSOL, "mutual"), "mutual"),
    "edgar-ex10-third-party-beneficiary-affiliates": (
        TPB, "Third-party beneficiaries include affiliates",
        "Of agreements a non-party may enforce: the beneficiaries include a party's affiliates.",
        lambda r: r[TPB].get("affiliates"), _known(TPB, "affiliates"), "affiliates"),
    "edgar-ex10-covenant-not-to-sue-ip-challenge": (
        CNS, "Covenant not to sue is an IP no-challenge",
        "Of agreements with a covenant not to sue or no-challenge: it bars contesting the other's ownership or the "
        "validity of its intellectual property.",
        lambda r: r[CNS].get("ip_challenge"), _known(CNS, "ip_challenge"), "ip_challenge"),
    "edgar-ex10-rofr-rofo-rofn-first-refusal": (
        ROFR, "First-in-line right is a right of first refusal",
        "Of agreements with a right of first refusal, offer or negotiation: it is a right to match or take up an offer "
        "(first refusal) rather than a first offer or negotiation.",
        lambda r: r[ROFR].get("kind") == "refusal", _known(ROFR, "kind"), "kind"),
}


def build_positions(recs, audit):
    second, cuad = audit["second_reader"]["fields"], audit["cuad_check"]
    positions, withheld = {}, {}

    def checks(f):
        c, a = cuad[f], second[f]
        return (f"MODEL-READ THROUGH A KEYWORD SCREEN. On {c['population']} CUAD contracts the screen and reader "
                f"together agreed with CUAD's experts on {c['agreement']:.0%}: sensitivity {c['sensitivity']:.0%} "
                f"({c['true_positive']} of {c['true_positive'] + c['false_negative']}), specificity "
                f"{c['specificity']:.0%}. On {a['compared']} exhibits read twice by readers of different models "
                f"they agreed on {a['agreement']:.0%}"
                + (f" (positive agreement {a['positive_agreement']:.0%})" if a["positive_agreement"] is not None else "")
                + ". The screen reached "
                f"{c['screen_recall']['matched_by_term_pattern']} of {c['screen_recall']['expert_present']} "
                "expert-labelled CUAD contracts, in-sample. ")

    tail = ("Every 'present' rests on a quote found verbatim in the filed text; 'absent' has no quote behind it, and "
            "an exhibit the screen did not match is absent unread. " + POPULATION)

    def check_of(f):
        c, a = cuad[f], second[f]
        return {"kind": "expert", "agreement": c["agreement"], "compared": c["compared"],
                "sensitivity": c["sensitivity"], "specificity": c["specificity"],
                "false_yes": c["false_positive"], "false_no": c["false_negative"],
                "second_reader_agreement": a["agreement"]}

    for f in FIELDS:
        pid, short, hyp = SHORT[f]
        fails = [k for k, ok in ((f"{f} (CUAD check)", cuad[f]["passed"]),
                                 (f"{f} (second reader)", second[f]["passed"])) if not ok]
        if fails:
            withheld[pid] = fails
            continue
        extra = ""
        if f == CNS:
            has = [r for r in recs if r[CNS]["present"] is True]
            ip = sum(1 for r in has if r[CNS].get("ip_challenge") is True)
            extra = (f"WIDER THAN A COVENANT NOT TO SUE: CUAD's label is followed, so a release or waiver of claims "
                     f"counts beside a covenant not to sue; {ip} of the {len(has)} agreements with the term bar a "
                     "challenge to intellectual property (edgar-ex10-covenant-not-to-sue-ip-challenge). Do not quote "
                     "this figure as the share with a covenant not to sue in the strict sense. ")
        p = {"corpus": CORPUS_ID, "kind": "presence",
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp, "strata": clauses.presence(recs, lambda r, f=f: r[f]["present"]),
             "caveat": checks(f) + extra + clauses.lean_note(cuad[f], f in NARROWER) + tail,
             "reader_check": clauses.with_lean(check_of(f), cuad[f], f in NARROWER), "see_also": CUAD_TWIN[f]}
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
    return positions, withheld


def build(into):
    rd = load()
    recs = records(rd)
    scr = rd["edgar_screen"]
    audit = {
        "what": "checks on the customer no-solicit, third-party beneficiary, covenant-not-to-sue and ROFR reading "
                "of the signed services and technology agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-21 before reading; see the docstring of scripts/build_index_ex10_rare_clauses.py",
        "screen": {"patterns": {f: {"pattern": p, "pad_characters": pad} for f, (p, pad) in SCREENS.items()},
                   "exhibits": len(scr), "exhibits_screened": sum(1 for v in scr.values() if v["matched"]),
                   "exhibits_matched_by_term": {f: sum(1 for v in scr.values() if f in v["matched"]) for f in FIELDS}},
        "cuad_check": cuad_check(rd),
        "second_reader": second_reader_check(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common()),
                   "corrections": rd.get("corrections", [])},
        "limits": ["Second-reader agreement shows two readers of different models read alike, not that either is "
                   "right; the CUAD check is the accuracy measure, on older contracts of every type.",
                   "The screen's recall on CUAD is in-sample. A clause worded without any listed word is missed and "
                   "counted absent.",
                   f"{SECOND_READS} exhibits read twice: the second-reader rates carry a wide interval, and positive "
                   "agreement on a rare term rests on few exhibits."],
    }
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = clauses._strata(recs)
    cs = audit["cuad_check"]
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: customer no-solicit, third-party "
                "beneficiary, covenant not to sue and ROFR",
        "measurement": "model-extracted",
        "citation": ("The relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC EDGAR since "
                     "2022-01-01), every exhibit screened and the passages found read under " + RUBRIC
                     + f"; checked against CUAD's experts and by a second reader of a different model on a random "
                     f"{SECOND_READS} exhibits"),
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
            "SCREENED, THEN MODEL-READ: every exhibit was searched for fixed word lists, one per term; only passages "
            f"near a match were read ({audit['screen']['exhibits_screened']} of {audit['screen']['exhibits']} "
            "exhibits). An exhibit without a match is absent unread. Screen recall on CUAD is in-sample.",
            "CUAD CHECK: " + "; ".join(
                f"{f.replace('_', ' ')} {cs[f]['agreement']:.0%} agreement, sensitivity {cs[f]['sensitivity']:.0%}, "
                f"specificity {cs[f]['specificity']:.0%} ({cs[f]['population']})" for f in FIELDS)
            + ". A term is indexed only at 90% agreement and 80% sensitivity and specificity.",
            f"SECOND READER: {audit['second_reader']['exhibits_read_twice']} random screened exhibits read again, blind, "
            "by a different model. Withheld: " + (", ".join(sorted(withheld)) or "none") + ".",
            "CONDITIONAL positions (customer no-solicit after the term and mutual, affiliates as beneficiaries, IP "
            "no-challenge, first refusal) are shares of agreements with the term, never of all.",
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
    pr.add_argument("--cuad-json", required=True)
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
        prepare(args.run, args.cache, args.cuad_json)
    elif args.cmd == "collect":
        collect(args.run, args.default_model, args.second_model, args.models)
    else:
        build(args.into)
