#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: non-disparagement, read from every exhibit of the
275 EX-10 relationships through a keyword screen whose recall and reader are checked against
CUAD's experts on all 510 CUAD contracts.

Until 2026-12-21 the index carried non-disparagement from CUAD alone (cuad-non-disparagement,
contracts collected c. 2020-2021). Reading every exhibit in full for one rare term would cost
about 3.3 million words; this lens reads only the passages a fixed screen finds, and measures
what that costs in recall on the CUAD contracts, where an expert label exists for every one.

  prepare   one-off: screens every exhibit of the relationships and every CUAD contract, lays
            the passages found out in batches under neutral names (EDGAR and CUAD mixed, so the
            reader cannot tell them apart), and a second copy of every screened EDGAR exhibit
            for an independent second reader of a different model.
  collect   one-off: checks every quote against the passages read, records CUAD's expert label
            beside each CUAD contract, and writes data/edgar-ex10-nondisparagement-readings.yaml.
  build     from the committed readings only (no network, no model): writes
            data/ex10-nondisparagement-audit.json and the corpus edgar-ex10-nondisparagement-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_nondisparagement.py prepare --run <dir> --cuad-json CUADv1.json [--cache DIR]
    python3 scripts/build_index_ex10_nondisparagement.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_nondisparagement.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-21, before any passage was read under the rubric
(references/ex10-nondisparagement-rubric.md):

  * SCREEN. The pattern SCREEN below, with PAD characters either side of each match (overlapping
    windows merged), decides what is read. An exhibit or CUAD contract with no match is absent
    on every term without being read. The vocabulary was widened on CUAD's 38 expert positives
    (to catch reputation-conduct clauses CUAD files under this label) before any EDGAR passage
    was read under the rubric; its recall on CUAD is therefore in-sample and is published as
    such. An exploratory keyword pass over 215 technology exhibits (overlapping this population)
    preceded the rubric and is not used.
  * QUOTES. A `true` whose quote is not found verbatim in the passages read is not counted
    either way (present: null). `cuad_scope` is true wherever `statements` is true (the rubric
    says so; a reading that breaks it is set true and counted under `enforced`).
  * CUAD CHECK (cuad_scope only: CUAD's label is the broad term). The screen and the reader
    together are scored against CUAD's experts on all 510 contracts. cuad_scope is indexed only
    if agreement is at least 90% and sensitivity and specificity are each at least
    CLASS_FLOOR (80%).
  * SECOND READER. Every screened EDGAR exhibit is read again, blind, by a reader of a different
    model. A term is indexed only if the two agree on at least 90% of the exhibits where both
    calls count AND, because a rare term's agreement is mostly agreed absences, their positive
    agreement (2 x both-present / (first-present + second-present)) is at least 80%. `mutual`
    is compared only where both found `statements`; no test below five pairs, withheld below 90%
    on five or more.
  * `statements` has NO EXPERT LABEL (CUAD's label is wider). Its only checks are the second
    reader and, published but not gating, how many CUAD contracts the experts left unlabelled
    were read as having it.
  * The first reading of each exhibit is the one counted; the second is only a check.
  * The unit is the relationship of the first lens. A term is present if any exhibit of the
    relationship has it; unclear if none has it and any exhibit failed its quote check;
    otherwise absent. `mutual` comes from the exhibit whose `statements` quote is used.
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

import build_index_ex10_clauses as clauses
import build_index_ex10_terms as terms

DATA = terms.DATA
CORPUS_ID = "edgar-ex10-nondisparagement-2022"
RUBRIC = "references/ex10-nondisparagement-rubric.md"
SEED = 20261221
READINGS = os.path.join(DATA, "edgar-ex10-nondisparagement-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-nondisparagement-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
POSITIVE_AGREEMENT = 0.80
CLASS_FLOOR = 0.80
MIN_PAIRS = terms.MIN_PAIRS
CUAD_QUESTION = "__Non-Disparagement"
BATCH_DOCS, BATCH_WORDS = 8, 12000
SEP = "[...]"

SCREEN = (r"disparag|defam|derogat|disrepute|tarnish|critici[sz]|impugn|ridicule|scorn|scandal|slander|libel|"
          r"reflect\w*\s+(?:adversely|negatively|poorly|unfavou?rably)|"
          r"(?:negative|adverse|unfavou?rable)\s+(?:\w+\s+){0,2}(?:statement|comment|remark|publicity)|"
          r"reputation|goodwill|\bimage\b|attack\w*")
PAD = 1200
_SCREEN = re.compile(SCREEN, re.I)
FIELDS = ("statements", "cuad_scope")


def windows(text, pad=PAD):
    """The passages of `text` within `pad` characters of a screen match, overlaps merged."""
    spans = []
    for m in _SCREEN.finditer(text):
        a, b = max(0, m.start() - pad), min(len(text), m.end() + pad)
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    return [text[a:b] for a, b in spans]


def cuad_docs(cuad_json):
    with open(cuad_json) as fh:
        data = json.load(fh)["data"]
    out = []
    for doc in data:
        para = doc["paragraphs"][0]
        qa = next(q for q in para["qas"] if q["id"].endswith(CUAD_QUESTION))
        out.append({"title": doc["title"], "text": para["context"], "expert": bool(qa["answers"])})
    if len(out) != 510:
        raise SystemExit(f"expected CUAD's 510 contracts, found {len(out)}")
    return out


# ------------------------------------------------------------------------------------ prepare

def _write(run, b, name, passages):
    os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
    os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
    body = f"\n{SEP}\n".join(
        "\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                  for ln in p.split("\n") if ln.strip()) for p in passages)
    with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
        fh.write(body + "\n")


def prepare(run, cache, cuad_json, seed=SEED):
    import edgar_client
    import harvest_edgar
    units, by_id = clauses.units_and_exhibits()
    screen = {"edgar": {}, "cuad": {}}
    items = []
    for u in units:
        for eid in u["exhibits"]:
            text = harvest_edgar.to_text(edgar_client.get(by_id[eid]["url"], cache))
            ws = windows(text)
            screen["edgar"][eid] = {"words": len(text.split()), "windows": len(ws)}
            if ws:
                items.append({"src": "edgar", "key": eid, "passages": ws})
    for d in cuad_docs(cuad_json):
        ws = windows(d["text"])
        screen["cuad"][d["title"]] = {"expert": d["expert"], "windows": len(ws)}
        if ws:
            items.append({"src": "cuad", "key": d["title"], "passages": ws})
    for it in items:
        it["words"] = sum(len(p.split()) for p in it["passages"])
    rng = random.Random(seed)
    seconds = [dict(it, src="edgar-second") for it in items if it["src"] == "edgar"]
    rng.shuffle(items)
    rng.shuffle(seconds)
    keymap, batch, n = {}, 0, 0
    for group in (items, seconds):      # second copies in batches of their own
        load = None
        for it in group:
            if load is None or load[0] >= BATCH_DOCS or load[1] + it["words"] > BATCH_WORDS:
                batch, load = batch + 1, [0, 0]
            load = [load[0] + 1, load[1] + it["words"]]
            n += 1
            b, name = f"b{batch:03d}", f"doc_{n:03d}"
            _write(run, b, name, it["passages"])
            keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    with open(os.path.join(run, "screen.json"), "w") as fh:
        json.dump(screen, fh, indent=1)
    c = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(c)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")


# ------------------------------------------------------------------------------------ collect

def reading_of(raw, text):
    """One reader's JSON, checked against the passages: quotes verbatim, cuad_scope >= statements."""
    ntext = terms._norm(text)
    out, bad = {}, []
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
        if f == "statements" and out[f]["present"] is True:
            m = b.get("mutual")
            out[f]["mutual"] = m if isinstance(m, bool) else None
    enforced = False
    if out["statements"]["present"] is True and out["cuad_scope"]["present"] is not True:
        out["cuad_scope"] = {"present": True, "quote": out["statements"]["quote"]}
        enforced = True
    out["quotes_not_found"], out["enforced"] = bad, enforced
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
    calibration = []
    for title, s in sorted(screen["cuad"].items()):
        calibration.append({"title": title, "expert": s["expert"], "windows": s["windows"],
                            **({"reading": cuad[title]} if title in cuad else {})})
    by_first = {r["id"]: r["reader_model"] for r in firsts}
    same = [s["id"] for s in seconds if by_first.get(s["id"]) == s["reader_model"]]
    counts = lambda rs: json.dumps(dict(collections.Counter(r["reader_model"] for r in rs).most_common()))  # noqa: E731
    with open(READINGS, "w") as fh:
        yaml.safe_dump({
            "rubric": RUBRIC, "read": today, "seed": SEED,
            "screen": {"pattern": SCREEN, "pad_characters": PAD,
                       "note": "an exhibit or contract with no match was not read and is absent on every term"},
            "reader": "general-purpose models, one batch of up to eight screened documents (EDGAR exhibits and CUAD "
                      "contracts mixed, neutral file names) per reader; each reading names its model: "
                      + counts(firsts + list(cuad.values())),
            "second_reader": "every screened EDGAR exhibit again; had not seen the first reading; a different model "
                             "from the first reader of the same exhibit" + (f" except {len(same)}: {same}" if same else "")
                             + ": " + counts(seconds),
            "checks": "every quote was found verbatim in the passages read; a 'present' whose quote was not found has "
                      "present: null; cuad_scope set true where statements is true ('enforced')",
            "edgar_screen": screen["edgar"],
            "exhibits_read": len(firsts), "readings": firsts,
            "cuad_calibration_note": "all 510 CUAD contracts; 'expert' is CUAD's Non-Disparagement label (any "
                                     "answer span); a contract with no screen match has no reading and counts as "
                                     "absent",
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
    d = r["statements"]
    return d.get("mutual") if d["present"] is True else None


def second_reader_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    pairs = [(firsts[s["id"]], s) for s in rd["second_readings"] if s["id"] in firsts]
    out = {}
    for key in list(FIELDS) + ["mutual"]:
        both = [(_view(a, key), _view(b, key)) for a, b in pairs]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key in FIELDS:
            yy = sum(1 for a, b in both if a is True and b is True)
            fy, sy = sum(1 for a, _b in both if a is True), sum(1 for _a, b in both if b is True)
            row.update({"both_present": yy, "first_only": fy - yy, "second_only": sy - yy,
                        "positive_agreement": round(2 * yy / (fy + sy), 4) if fy + sy else None})
            row["passed"] = (bool(both) and row["agreement"] >= PASS_AGREEMENT
                             and (row["positive_agreement"] or 0) >= POSITIVE_AGREEMENT)
        else:
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def cuad_check(rd):
    """Screen plus reader against CUAD's experts, all 510 contracts."""
    cal = rd["cuad_calibration"]
    pos = [c for c in cal if c["expert"]]

    def call(c, f):
        return c["reading"][f]["present"] if "reading" in c else False

    rows = [(call(c, "cuad_scope"), c["expert"]) for c in cal]
    unclear = sum(1 for r, _e in rows if r is None)
    rows = [(r, e) for r, e in rows if r is not None]
    tp = sum(1 for r, e in rows if r and e)
    fp = sum(1 for r, e in rows if r and not e)
    fn = sum(1 for r, e in rows if not r and e)
    tn = sum(1 for r, e in rows if not r and not e)
    agree = terms._rate(tp + tn, len(rows))
    sens, spec = tp / (tp + fn) if tp + fn else None, tn / (tn + fp) if tn + fp else None
    st_yes_expert_no = [c["title"] for c in cal if not c["expert"] and call(c, "statements") is True]
    st_yes_expert_yes = sum(1 for c in pos if call(c, "statements") is True)
    return {
        "contracts": len(cal), "expert_present": len(pos),
        "screen_recall": {"expert_present_screened": sum(1 for c in pos if c["windows"]),
                          "expert_present": len(pos),
                          "note": "in-sample: the screen's vocabulary was widened on these contracts"},
        "screened": sum(1 for c in cal if c["windows"]),
        "cuad_scope": {**agree, "true_positive": tp, "false_positive": fp, "false_negative": fn,
                       "true_negative": tn, "unclear_excluded": unclear,
                       "sensitivity": round(sens, 4) if sens is not None else None,
                       "specificity": round(spec, 4) if spec is not None else None,
                       "false_positive_titles": [c["title"] for c in cal if not c["expert"] and call(c, "cuad_scope")],
                       "false_negative_titles": [c["title"] for c in pos if call(c, "cuad_scope") is False],
                       "passed": (agree["agreement"] or 0) >= PASS_AGREEMENT and (sens or 0) >= CLASS_FLOOR
                       and (spec or 0) >= CLASS_FLOOR},
        "statements": {"read_present_expert_present": st_yes_expert_yes,
                       "read_present_expert_absent": len(st_yes_expert_no),
                       "read_present_expert_absent_titles": st_yes_expert_no,
                       "note": "no expert label exists for statements; CUAD's label is the wider term, so a "
                               "statements call where the experts found nothing is a likely misreading"},
    }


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
            vals = [r[f]["present"] if r else False for r in rs]      # unscreened: absent
            hit = next((r for r in rs if r and r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
        recs.append(rec)
    return recs


POPULATION = clauses.POPULATION
CUAD_TWIN = "cuad-non-disparagement"


def build_positions(recs, audit):
    second = audit["second_reader"]["fields"]
    cuad = audit["cuad_check"]
    positions, withheld = {}, {}

    def consistency(key):
        a = second[key]
        return (f"Two independent readers of different models read every screened exhibit; they agreed on "
                f"{a['agreement']:.0%} of the {a['compared']} where both calls count, and on {a['both_present']} of "
                f"the {a['both_present'] + a['first_only'] + a['second_only']} that either found it "
                f"(positive agreement {a['positive_agreement']:.0%}). ")

    screen_note = (f"SCREENED: only passages near a fixed list of words were read; an exhibit without one is "
                   f"absent unread. On CUAD the screen reached {cuad['screen_recall']['expert_present_screened']} of "
                   f"{cuad['screen_recall']['expert_present']} expert-labelled contracts, in-sample (the word list "
                   "was settled on them). ")
    tail = ("Every 'present' rests on a quote found verbatim in the filed text; 'absent' has no quote behind it. "
            + POPULATION)

    def pos(short, hyp, strata, caveat, check, see):
        p = {"corpus": CORPUS_ID, "kind": "presence",
             "short_description": f"{short} (signed services and technology agreements, filed 2022 onward)",
             "hypothesis": hyp, "strata": strata, "caveat": caveat, "reader_check": check}
        if see:
            p["see_also"] = see
        return p

    # statements: second reader only
    a = second["statements"]
    if not a["passed"]:
        withheld["edgar-ex10-non-disparagement"] = ["statements"]
    else:
        p = pos("Non-disparagement covenant (statements about the other party)",
                "A party promises not to make statements that disparage, defame, criticise or reflect adversely on "
                "the other party, its business, products, services or people. Restraints only on how a party uses "
                "the other's marks, and conduct-only reputation clauses, are absent (CUAD's wider label counts them).",
                clauses.presence(recs, lambda r: r["statements"]["present"]),
                "MODEL-READ, AND NO EXPERT LABEL EXISTS FOR THIS TERM (CUAD's label is wider). " + consistency(
                    "statements") + "That is consistency, not accuracy. "
                f"On CUAD, {cuad['statements']['read_present_expert_absent']} contracts the experts left unlabelled "
                "were read as having it. " + screen_note + tail,
                {"kind": "second-reader", "agreement": a["agreement"], "compared": a["compared"],
                 "positive_agreement": a["positive_agreement"]},
                CUAD_TWIN)
        exs = clauses.exemplars(recs, "statements")
        if exs:
            p["exemplars"] = exs
        positions["edgar-ex10-non-disparagement"] = p
        m = second["mutual"]
        if m["passed"] is False:
            withheld["edgar-ex10-non-disparagement-mutual"] = ["mutual"]
        else:
            on = lambda r: r["statements"]["present"] is True and r["statements"].get("mutual") is not None  # noqa: E731
            p = pos("Non-disparagement binds both parties",
                    "Of agreements with a non-disparagement covenant: it binds both parties, not one.",
                    clauses.presence(recs, lambda r: r["statements"].get("mutual"), on),
                    "CONDITIONAL: a share of the agreements with a non-disparagement covenant, never of all. "
                    f"The two readers gave the same answer in {m['agree']} of {m['compared']} exhibits where both "
                    "found the covenant" + ("" if m["passed"] is not None else " (too few to test)") + ". "
                    "MODEL-READ, NO EXPERT LABEL. " + tail,
                    {"kind": "second-reader", "agreement": m["agreement"], "compared": m["compared"]},
                    "edgar-ex10-non-disparagement")
            exs = clauses.exemplars(recs, "statements", when=lambda r: r["statements"].get("mutual") is True)
            if exs:
                p["exemplars"] = exs
            positions["edgar-ex10-non-disparagement-mutual"] = p

    # cuad_scope: CUAD experts and second reader
    c, b = cuad["cuad_scope"], second["cuad_scope"]
    if not (c["passed"] and b["passed"]):
        withheld["edgar-ex10-non-disparagement-cuad-scope"] = [
            k for k, ok in (("cuad_scope (CUAD check)", c["passed"]), ("cuad_scope (second reader)", b["passed"])) if not ok]
    else:
        p = pos("Non-disparagement in CUAD's wider sense (statements, use of marks, reputation conduct)",
                "The agreement has a non-disparagement covenant, or bars using the other's marks or materials in a "
                "way that disparages or tarnishes it, or bars conduct harming the other's reputation or goodwill, "
                "or lets a party terminate for such conduct: the scope CUAD's annotators labelled "
                "'Non-Disparagement'.",
                clauses.presence(recs, lambda r: r["cuad_scope"]["present"]),
                f"MODEL-READ THROUGH A KEYWORD SCREEN. On all {cuad['contracts']} CUAD contracts the screen and "
                f"reader together agreed with CUAD's experts on {c['agreement']:.0%}: sensitivity "
                f"{c['sensitivity']:.0%} ({c['true_positive']} of {c['true_positive'] + c['false_negative']}), "
                f"specificity {c['specificity']:.0%}, {c['false_positive']} reader-yes/expert-no. "
                + consistency("cuad_scope") + screen_note + tail,
                {"kind": "expert", "agreement": c["agreement"], "compared": c["compared"],
                 "sensitivity": c["sensitivity"], "specificity": c["specificity"],
                 "false_yes": c["false_positive"], "false_no": c["false_negative"]},
                CUAD_TWIN)
        exs = clauses.exemplars(recs, "cuad_scope", when=lambda r: r["statements"]["present"] is not True)
        if exs:
            p["exemplars"] = exs
        positions["edgar-ex10-non-disparagement-cuad-scope"] = p
        if "edgar-ex10-non-disparagement" in positions:
            positions["edgar-ex10-non-disparagement"]["see_also"] = "edgar-ex10-non-disparagement-cuad-scope"
    return positions, withheld


def build(into):
    rd = load()
    recs = records(rd)
    scr = rd["edgar_screen"]
    audit = {
        "what": "checks on the non-disparagement reading of the signed services and technology agreements (" + RUBRIC + ")",
        "rules": "fixed 2026-12-21 before reading; see the docstring of scripts/build_index_ex10_nondisparagement.py",
        "screen": {"pattern": SCREEN, "pad_characters": PAD, "exhibits": len(scr),
                   "exhibits_screened": sum(1 for v in scr.values() if v["windows"]),
                   "exhibits_without_text": sorted(k for k, v in scr.items() if not v["words"])},
        "cuad_check": cuad_check(rd),
        "second_reader": second_reader_check(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "cuad_scope_enforced": sum(1 for r in rd["readings"] if r["enforced"]),
                   "corrections": rd.get("corrections", [])},
        "limits": ["Second-reader agreement shows two readers of different models read alike. It cannot show "
                   "that either is right, and a shared habit of misreading would not appear.",
                   "The screen's recall on CUAD is in-sample. A clause worded without any listed word is missed, "
                   "and a missed clause is counted absent.",
                   "CUAD's contracts predate 2021 and are a different population; the reader's accuracy on them "
                   "is a guide to, not a measure of, its accuracy on the 2022-onward exhibits."],
    }
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = clauses._strata(recs)
    cs = audit["cuad_check"]
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: non-disparagement",
        "measurement": "model-extracted",
        "citation": ("The relationships of the edgar-ex10-2022 corpus (EX-10 exhibits filed on SEC EDGAR since "
                     "2022-01-01), every exhibit screened and the passages found read under " + RUBRIC
                     + "; checked against CUAD's experts on all 510 CUAD contracts and by a second reader of a "
                     "different model on every screened exhibit"),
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
            f"SCREENED, THEN MODEL-READ: every exhibit was searched for a fixed list of words; only passages "
            f"near a match were read ({audit['screen']['exhibits_screened']} of {audit['screen']['exhibits']} "
            "exhibits had one). An exhibit without a match is absent unread. On CUAD the screen reached "
            f"{cs['screen_recall']['expert_present_screened']} of {cs['screen_recall']['expert_present']} "
            "expert-labelled contracts; that recall is in-sample, as the list was settled on them.",
            "TWO TERMS. 'Non-disparagement' is the covenant lawyers usually mean: no disparaging statements about "
            "the other party. CUAD's annotators used the label more widely (marks-use restraints, conduct "
            "harming reputation, morals-clause termination). A CUAD-scope position measures that where it passes "
            "its gates; " + ("it is indexed and is the one to set beside cuad-non-disparagement."
                             if "edgar-ex10-non-disparagement-cuad-scope" in positions else
                             "it is WITHHELD here (see the CUAD check), so set the narrower figure beside "
                             "cuad-non-disparagement only with the difference in scope stated."),
            f"CUAD CHECK (CUAD scope only): agreement {cs['cuad_scope']['agreement']:.0%}, sensitivity "
            f"{cs['cuad_scope']['sensitivity']:.0%}, specificity {cs['cuad_scope']['specificity']:.0%} on all "
            f"{cs['contracts']} contracts. The narrow covenant has no expert label; its check is a second reader.",
            f"SECOND READER: all {audit['second_reader']['exhibits_read_twice']} screened exhibits read again, "
            "blind, by a different model; a term is indexed only at 90% agreement and 80% positive agreement. "
            f"Withheld: {', '.join(sorted(withheld)) or 'none'}.",
            "CONDITIONAL position (mutual): a share of agreements with the covenant, never of all.",
            "Population: what public companies filed as material and what the searches found; exhibits over "
            "45,000 words were never read by the first lens. The unit is a relationship between two parties.",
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
    c.add_argument("--default-model", required=True, help="model of a first-reading batch not named in --models")
    c.add_argument("--second-model", required=True, help="model of a second-reading batch not named in --models")
    c.add_argument("--models", help="lines of '<batch> <model>' for batches read by another model")
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cache, args.cuad_json)
    elif args.cmd == "collect":
        collect(args.run, args.default_model, args.second_model, args.models)
    else:
        build(args.into)
