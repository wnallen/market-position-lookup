#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Signed services and technology agreements: the terms of an indemnity (its own limit, whether
the general cap is said to apply, a basket, notice of claims, control of the defence, consent to
settle) and the customer's acceptance of deliverables (a procedure, deemed acceptance and its
period, the exit after repeated failure), read from every exhibit of the 275 EX-10 relationships.

Until 2026-12-19 the index carried caps and baskets on indemnities, the claims procedure and
acceptance testing as known gaps: CUAD has no such category and no earlier rubric asked. This
reading goes back to every exhibit of every relationship under one rubric fixed before reading
(references/ex10-indemnity-acceptance-rubric.md). The steps are those of
build_index_ex10_clauses.py and build_index_ex10_payment.py.

  prepare   one-off: lays out every exhibit and a second copy of a random thirty (for an
            independent second reader of a different model), in batches, neutral names.
  collect   one-off: checks every quote and number against the text read and writes
            data/edgar-ex10-indemnity-readings.yaml.
  build     from the committed readings only (no network, no model): writes
            data/ex10-indemnity-audit.json and the corpus edgar-ex10-indemnity-acceptance-2022.

    EDGAR_USER_AGENT="<name> <contact email>" \\
        python3 scripts/build_index_ex10_indemnity.py prepare --run <dir> [--cache DIR]
    python3 scripts/build_index_ex10_indemnity.py collect --run <dir> --default-model M --second-model M2 [--models FILE]
    python3 scripts/build_index_ex10_indemnity.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-19, before any exhibit was read under this rubric (those of the payment
reading, with one made stricter for the questions that hang on another):

  * QUOTES. A `true` whose quote is not found verbatim in the text read is not counted either
    way (present: null). A number not found in its quote is dropped; the call stands.
  * NO EXPERT LABEL EXISTS for any of these terms. Thirty exhibits, drawn at random (seed
    2026121902), are read a second time by a reader of a different model that has not seen the
    first reading. A term is indexed only if the two readings agree on at least 90% of the
    exhibits where both calls count; the agreement, and the fact that it measures consistency
    and not accuracy, print in its caveat.
  * DEPENDENT QUESTIONS. Seven questions are asked about an indemnity and two about an
    acceptance procedure. Each is compared only on the exhibits where BOTH readers found the
    parent term, so that agreed absences of the parent cannot carry it; it is indexed only at
    90% agreement on at least five such exhibits, and withheld as untested below five. Its
    figure is a share of the relationships that have the parent term, never of all.
  * A number is indexed with its presence term and its agreement published (no test below
    five pairs; below 90% on five or more it is withheld).
  * The first reading of each exhibit is the one counted; the second is only a check.
  * A first reading found on review to break the rubric is corrected in the readings file, under
    `corrections` (what it was, what it now is, why), and the audit lists every correction.
  * The unit is the relationship of the first lens. A term is present if any exhibit of the
    relationship has it; unclear if none has it and any exhibit sends it to a document not on
    file or failed its quote check; otherwise absent. A number comes from the exhibit whose
    quote is used, else the first other exhibit that states one.

Added on 2026-12-19 after the first build, and fixed before any exhibit was read again:

  * TARGETED RE-READ. The random thirty held almost no exhibit with a limit, a basket or an
    acceptance procedure, so agreement on those terms was agreement on absence. Every exhibit
    in which the first reader found one of TARGETED (below), and which the random thirty had
    not already covered, is read again in full, under the whole rubric, by a reader of a
    different model that knows neither the first reading nor why the exhibit was chosen:

        prepare-targeted --run <dir> --first-run <dir of the first reading>
        collect-targeted --run <dir> --model M

    For each term in TARGETED_REPORT the audit gives, of the exhibits where the first reader
    found it and a second reading exists, the share where the second reader found it too
    ("confirmed"). The share prints in the caveat. A term confirmed in under 75% of them is
    withheld. This is not a random sample and does not enter the 90% gate: it tests the
    'present' calls only, and a term both readers miss is still invisible to it.
"""
import argparse
import collections
import datetime
import json
import os

import yaml

import build_index_ex10_clauses as clauses
import build_index_ex10_terms as terms

DATA = terms.DATA
CORPUS_ID = "edgar-ex10-indemnity-acceptance-2022"
RUBRIC = "references/ex10-indemnity-acceptance-rubric.md"
SEED = 2026121902
READINGS = os.path.join(DATA, "edgar-ex10-indemnity-readings.yaml")
AUDIT = os.path.join(DATA, "ex10-indemnity-audit.json")
PASS_AGREEMENT = terms.PASS_AGREEMENT
MIN_PAIRS = terms.MIN_PAIRS

# field -> the term it is asked about (None: asked of every exhibit)
PARENT = {
    "indemnity": None,
    "indemnity_own_limit": "indemnity",
    "indemnity_within_general_cap": "indemnity",
    "indemnity_basket": "indemnity",
    "claim_notice": "indemnity",
    "late_notice_prejudice": "indemnity",
    "defence_control": "indemnity",
    "settlement_consent": "indemnity",
    "acceptance_procedure": None,
    "deemed_acceptance": "acceptance_procedure",
    "repeated_failure_exit": "acceptance_procedure",
}
FIELDS = tuple(PARENT)


def _days_in(n, q):
    ql = q.lower()
    return (terms.plain_in(n, q) or (n % 30 == 0 and terms.plain_in(n / 30, q) and "month" in ql)
            or (n % 7 == 0 and terms.plain_in(n / 7, q) and "week" in ql))


# field -> (number key, test of the number against its quote)
NUMBERS = {"deemed_acceptance": ("days", _days_in)}
MAGNITUDES = tuple(k for k, _t in NUMBERS.values())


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
            if p == "elsewhere":
                out[f]["elsewhere"] = True
        if f in NUMBERS and out[f]["present"] is True:
            key, test = NUMBERS[f]
            v = terms._num(b.get(key))
            if v is not None and v > 0:
                if test(v, out[f]["quote"]):
                    out[f][key] = terms._tidy(v)
                else:
                    dropped.append(f"{f}.{key}")
    out["quotes_not_found"], out["dropped"] = bad, dropped
    return out


def load():
    with open(READINGS) as fh:
        return yaml.safe_load(fh)


def _view(r, key):
    if key in FIELDS:
        return r[key]["present"]
    f = next(f for f, (k, _t) in NUMBERS.items() if k == key)
    return r[f].get(key) if r[f]["present"] is True else None


TARGETED = ("indemnity_own_limit", "indemnity_within_general_cap", "indemnity_basket", "acceptance_procedure")
TARGETED_REPORT = TARGETED + ("deemed_acceptance", "repeated_failure_exit")
TARGETED_SEED = 2026121903
CONFIRM_FLOOR = 0.75


def prepare_targeted(run, first_run):
    """Lay out for a second reader every exhibit whose first reading found a TARGETED term and which
    was not read twice already. The text is the text the first reader was given."""
    import random
    import shutil
    rd = load()
    done = {s["id"] for s in rd["second_readings"]}
    want = {r["id"] for r in rd["readings"] if r["id"] not in done
            and any(r[f]["present"] is True for f in TARGETED)}
    with open(os.path.join(first_run, "keymap.json")) as fh:
        first = {m["key"]: (name, m) for name, m in json.load(fh).items() if m["src"] == "edgar"}
    items = sorted(want)
    random.Random(TARGETED_SEED).shuffle(items)
    keymap, batch, load_ = {}, 0, None
    for n, eid in enumerate(items, 1):
        name0, m = first[eid]
        if load_ is None or load_[0] >= clauses.first.BATCH_DOCS or load_[1] + m["words"] > clauses.first.BATCH_WORDS:
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + m["words"]]
        b, name = f"t{batch:03d}", f"doc_{n:03d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        shutil.copy(os.path.join(first_run, m["batch"], "docs", name0 + ".txt"),
                    os.path.join(run, b, "docs", name + ".txt"))
        keymap[name] = {"src": "edgar-targeted", "key": eid, "words": m["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    print(f"{run}: {len(keymap)} exhibits in {batch} batches, {sum(m['words'] for m in keymap.values())} words")


def collect_targeted(run, model):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    rd = load()
    by_first = {r["id"]: r["reader_model"] for r in rd["readings"]}
    today, out, missing = datetime.date.today().isoformat(), [], []
    for name, meta in sorted(keymap.items()):
        try:
            with open(os.path.join(run, meta["batch"], "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt")) as fh:
            out.append({"id": meta["key"], "read": today, "reader_model": model, **reading_of(raw, fh.read())})
    if missing:
        raise SystemExit(f"missing outputs: {missing}")
    same = [r["id"] for r in out if by_first.get(r["id"]) == model]
    if same:
        raise SystemExit(f"read by the model of the first reading: {same}")
    rd["targeted_second_readings_note"] = (
        "every exhibit in which the first reader found one of " + ", ".join(TARGETED) + " and which the random "
        "second readings had not covered, read again blind by a reader of a different model (" + model + "); "
        "chosen by the first reading, so not a random sample: a check on the 'present' calls, never counted "
        "and never part of the 90% gate")
    rd["targeted_second_readings"] = out
    with open(READINGS, "w") as fh:
        yaml.safe_dump(rd, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} targeted second readings")


def targeted_check(rd):
    """Of the exhibits where the first reader found a term and a second reading exists (random or
    targeted), how often the second reader found it too. None before the targeted re-read."""
    if not rd.get("targeted_second_readings"):
        return None
    firsts = {r["id"]: r for r in rd["readings"]}
    seconds = {s["id"]: s for s in rd["second_readings"]}
    seconds.update({s["id"]: s for s in rd["targeted_second_readings"]})
    out = {}
    for f in TARGETED_REPORT:
        found = [i for i, r in firsts.items() if r[f]["present"] is True]
        calls = [seconds[i][f]["present"] for i in found if i in seconds]
        calls = [c for c in calls if c is not None]
        row = terms._rate(sum(1 for c in calls if c is True), len(calls))
        out[f] = {"first_reader_found": len(found), "read_again": row["compared"], "confirmed": row["agree"],
                  "share": row["agreement"], "wilson95": row["wilson95"],
                  "passed": None if not calls else row["agreement"] >= CONFIRM_FLOOR}
    key, f = "days", "deemed_acceptance"
    both = [(firsts[i][f].get(key), s[f].get(key)) for i, s in seconds.items()
            if i in firsts and firsts[i][f]["present"] is True and s[f]["present"] is True]
    both = [(a, b) for a, b in both if a is not None and b is not None]
    out[key] = {"both_gave_a_number": len(both), "same": sum(1 for a, b in both if a == b)}
    return {"exhibits_read_again": len(rd["targeted_second_readings"]), "floor": CONFIRM_FLOOR, "fields": out}


def second_reader_check(rd):
    firsts = {r["id"]: r for r in rd["readings"]}
    pairs = [(firsts[s["id"]], s) for s in rd["second_readings"] if s["id"] in firsts]
    out = {}
    for key in list(FIELDS) + list(MAGNITUDES):
        parent = PARENT.get(key)
        on = [(a, b) for a, b in pairs
              if parent is None or (a[parent]["present"] is True and b[parent]["present"] is True)]
        both = [(_view(a, key), _view(b, key)) for a, b in on]
        both = [(a, b) for a, b in both if a is not None and b is not None]
        row = terms._rate(sum(1 for a, b in both if a == b), len(both))
        if key in FIELDS and parent is None:
            row["passed"] = bool(both) and row["agreement"] >= PASS_AGREEMENT
        else:                               # a dependent question or a number: no test below five pairs
            row["passed"] = None if len(both) < MIN_PAIRS else row["agreement"] >= PASS_AGREEMENT
        if key in FIELDS:
            row["both_present"] = sum(1 for a, b in both if a is True and b is True)
            if parent:
                row["compared_where_both_found"] = parent
        out[key] = row
    return {"exhibits_read_twice": len(pairs), "fields": out}


def records(rd):
    units, _by_id = clauses.units_and_exhibits()
    by_id = {r["id"]: r for r in rd["readings"]}
    recs = []
    for u in units:
        rs = [by_id[e] for e in u["exhibits"] if e in by_id]
        if not rs:
            continue
        rec = {"lead": u["lead"], "filer": u["filer"], "filed": u["filed"], "type": u["type"],
               "signed_year": u["signed_year"],
               "exhibits": [r["id"] for r in rs]}
        for f in FIELDS:
            vals = [r[f]["present"] for r in rs]
            hit = next((r for r in rs if r[f]["present"] is True), None)
            rec[f] = {"present": True if hit else (None if None in vals else False),
                      "doc": hit["id"] if hit else None,
                      **({k: v for k, v in hit[f].items() if k != "present"} if hit else {})}
            if not hit and any(r[f].get("elsewhere") for r in rs):
                rec[f]["elsewhere"] = True
            if f in NUMBERS and hit and rec[f].get(NUMBERS[f][0]) is None:
                key = NUMBERS[f][0]
                other = next((r for r in rs if r[f]["present"] is True and r[f].get(key) is not None), None)
                if other:
                    rec[f][key] = other[f][key]
        recs.append(rec)
    return recs


POPULATION = clauses.POPULATION
_OF_INDEMNITY = "Of agreements in which a party gives an indemnity: "
_OF_ACCEPTANCE = "Of agreements with an acceptance procedure: "

# field -> (position id, short description, hypothesis, see_also)
PRESENCE = {
    "indemnity": (
        "edgar-ex10-indemnity", "Indemnity given by either party",
        "Either party agrees to indemnify, defend or hold harmless the other against claims, losses or "
        "liabilities.", "edgar-tech-supplier-ip-indemnity"),
    "indemnity_own_limit": (
        "edgar-ex10-indemnity-own-limit", "A monetary limit stated for the indemnity itself",
        _OF_INDEMNITY + "a monetary limit is stated specifically for an indemnity or for indemnification "
        "claims, apart from the general limit of liability (a sum, a multiple of fees, or a separate ceiling "
        "naming them). An indemnity simply inside or outside the general limit is absent.", "edgar-tech-supercap"),
    "indemnity_within_general_cap": (
        "edgar-ex10-indemnity-within-general-cap", "General liability cap expressly applied to the indemnity",
        _OF_INDEMNITY + "the text expressly says the general limit of liability applies to an indemnification "
        "obligation. A limit clause that does not mention indemnities is absent, as is one that excludes them.",
        "edgar-tech-cap-carveout-indemnification"),
    "indemnity_basket": (
        "edgar-ex10-indemnity-basket", "Basket, threshold or deductible on the indemnity",
        _OF_INDEMNITY + "the indemnity applies only once losses pass a stated amount (a threshold, basket, "
        "deductible or minimum claim size).", "edgar-pd-basket-on-seller-claims"),
    "claim_notice": (
        "edgar-ex10-indemnity-claim-notice", "Indemnified party must give notice of the claim",
        _OF_INDEMNITY + "the party seeking indemnity must notify the indemnifying party of the claim, promptly "
        "or within a stated time.", None),
    "late_notice_prejudice": (
        "edgar-ex10-indemnity-late-notice-prejudice", "Late notice excuses the indemnity only so far as it prejudices",
        _OF_INDEMNITY + "a failure or delay in giving notice of a claim relieves the indemnifying party only to "
        "the extent it is prejudiced by it.", "edgar-ex10-indemnity-claim-notice"),
    "defence_control": (
        "edgar-ex10-indemnity-defence-control", "Indemnifying party controls the defence of the claim",
        _OF_INDEMNITY + "the indemnifying party has the right to control, conduct or assume the defence of the "
        "claim.", None),
    "settlement_consent": (
        "edgar-ex10-indemnity-settlement-consent", "No settlement without the indemnified party's consent",
        _OF_INDEMNITY + "the indemnifying party may not settle a claim without the indemnified party's consent, "
        "always or where the settlement would bind the indemnified party to pay, admit fault or accept an "
        "obligation.", "edgar-ex10-indemnity-defence-control"),
    "acceptance_procedure": (
        "edgar-ex10-acceptance-procedure", "Acceptance procedure for deliverables",
        "The customer may test, review or inspect what is delivered and accept or reject it against "
        "specifications or acceptance criteria, by a procedure the agreement states. A bare warranty, or payment "
        "due on delivery, is absent.", None),
    "deemed_acceptance": (
        "edgar-ex10-deemed-acceptance", "Deemed acceptance if the customer does not reject in time",
        _OF_ACCEPTANCE + "what is delivered is treated as accepted when the customer has not rejected it within "
        "a stated period, or when the customer puts it to productive use.", "edgar-ex10-acceptance-procedure"),
    "repeated_failure_exit": (
        "edgar-ex10-acceptance-failure-exit", "Termination or refund where a deliverable still fails after correction",
        _OF_ACCEPTANCE + "where a deliverable is rejected and still fails after the supplier has tried to "
        "correct it, the customer may terminate or receive a refund, credit or price reduction.",
        "edgar-ex10-acceptance-procedure"),
}
# number key -> (position id, presence field, short, hypothesis, unit, see_also)
DISTRIBUTIONS = {
    "days": ("edgar-ex10-deemed-acceptance-magnitude", "deemed_acceptance",
             "Deemed-acceptance period — magnitude (days)",
             "Of agreements with deemed acceptance: the days after which silence is acceptance, where one number "
             "is stated (business days as their number; a week counted as 7 and a month as 30).", "days", None),
}
_ELSEWHERE = {
    "indemnity": "",
    "acceptance_procedure": "Acceptance terms often sit in a statement of work or order that was not filed: a "
                            "relationship whose exhibits send the subject there is unclear and left out of the "
                            "figure. ",
}


def _applies(f):
    parent = PARENT[f]
    return (lambda r: True) if parent is None else (lambda r: r[parent]["present"] is True)


def build_positions(recs, audit):
    second = audit["second_reader"]["fields"]
    targeted = (audit.get("targeted_re_read") or {}).get("fields", {})
    positions, withheld = {}, {}

    def caveat(key, extra=""):
        a = second[key]
        parent = PARENT.get(key) or PARENT.get(next((f for f, (k, _t) in NUMBERS.items() if k == key), None))
        where = (f" in which both found {PRESENCE[parent][1].lower()}" if key in FIELDS and PARENT.get(key) else "")
        note = (f"two independent readers agreed on {a['agreement']:.0%} of the {a['compared']} exhibits read "
                f"twice{where} where both calls count")
        rare = (f" They both found it present in {'none' if not a['both_present'] else 'only ' + str(a['both_present'])} "
                "of them, so agreement mostly reflects agreed absences." if a.get("both_present", 99) < 5 else "")
        t = targeted.get(key)
        if t and t.get("read_again"):
            rare += (f" Every exhibit in which the first reader found it and a second reading exists "
                     f"({t['read_again']} of {t['first_reader_found']}) was read again blind by a reader of a "
                     f"different model, which found it too in {t['confirmed']} ({t['share']:.0%}); those exhibits "
                     "were chosen by the first reading, so this tests the 'present' calls only.")
        root = parent or key
        tail = _ELSEWHERE["acceptance_procedure" if root == "acceptance_procedure" else "indemnity"]
        return (f"MODEL-READ, AND NO EXPERT LABEL EXISTS FOR THIS TERM. The only check is consistency: {note}."
                f"{rare} That is not a measure of accuracy. {extra}Every 'present' rests on a quote found verbatim "
                "in the filed text, and every number on its appearing in that quote; 'absent' has no quote behind "
                f"it and is the weaker call. {tail}Figures omitted under Item 601(b)(10)(iv) cannot be read. "
                + POPULATION)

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
        parent = PARENT[f]
        if second[f]["passed"] is not True:
            withheld[pid] = [f] if second[f]["passed"] is False else [f + " (fewer than five exhibits to compare)"]
            continue
        if parent and PRESENCE[parent][0] not in positions:
            withheld[pid] = [parent]
            continue
        if targeted.get(f, {}).get("passed") is False:
            withheld[pid] = [f + " (the second reader confirmed under 75% of the first reader's finds)"]
            continue
        if see and see.startswith("edgar-ex10-indemnity") and see not in positions:
            see = None
        if see == "edgar-ex10-acceptance-procedure" and see not in positions:
            see = None
        extra = ""
        if parent:
            extra = ("CONDITIONAL: a share of the agreements that have "
                     + ("an indemnity" if parent == "indemnity" else "an acceptance procedure") + ", never of all. ")
        p = pos("presence", short, hyp,
                clauses.presence(recs, lambda r, f=f: r[f]["present"], _applies(f)), f, see, extra)
        exs = clauses.exemplars(recs, f, when=_applies(f))
        if exs:
            p["exemplars"] = exs
        if parent:
            p["source_presence_position"] = PRESENCE[parent][0]
        positions[pid] = p
    for key, (pid, f, short, hyp, unit, see) in DISTRIBUTIONS.items():
        if PRESENCE[f][0] not in positions or second[key]["passed"] is False:
            withheld[pid] = [f] if PRESENCE[f][0] not in positions else [key]
            continue
        a = second[key]
        extra = ("CONDITIONAL: of agreements with the term, never of all. "
                 f"The number: the two readers gave the same one in {a['agree']} of {a['compared']} exhibits where "
                 "both gave one" + ("" if a["passed"] is not None else " (too few to test)") + ". ")
        if targeted.get(key, {}).get("both_gave_a_number"):
            extra += (f"With the targeted re-read: the same number in {targeted[key]['same']} of "
                      f"{targeted[key]['both_gave_a_number']}. ")
        parent = PARENT[f]
        on = lambda r, f=f, parent=parent: (r[f]["present"] is True                    # noqa: E731
                                            and (parent is None or r[parent]["present"] is True))
        p = pos("distribution", short, hyp,
                clauses.distribution(recs, lambda r, f=f, key=key: r[f].get(key), on, unit), f, see, extra)
        p["source_presence_position"] = PRESENCE[f][0]
        positions[pid] = p
    return positions, withheld


def build(into):
    rd = load()
    recs = records(rd)
    orphans = {f: sum(1 for r in rd["readings"] if r[f]["present"] is True and r[p]["present"] is not True)
               for f, p in PARENT.items() if p}
    audit = {
        "what": "checks on the indemnity and acceptance reading of the signed services and technology agreements ("
                + RUBRIC + ")",
        "rules": "fixed 2026-12-19 before reading; see the docstring of scripts/build_index_ex10_indemnity.py",
        "second_reader": second_reader_check(rd),
        "corpus": {"exhibits_read": len(rd["readings"]), "relationships": len(recs),
                   "quotes_not_found": sum(len(r["quotes_not_found"]) for r in rd["readings"]),
                   "numbers_dropped": dict(collections.Counter(
                       d for r in rd["readings"] for d in r["dropped"]).most_common()),
                   "sent_elsewhere": {f: sum(1 for r in recs if r[f].get("elsewhere")) for f in FIELDS},
                   "dependent_term_without_its_parent": {f: n for f, n in orphans.items() if n},
                   "corrections": rd.get("corrections", [])},
        "limits": ["Second-reader agreement shows two readers of different models read alike. It cannot show "
                   "that either is right, and a shared habit of misreading would not appear.",
                   f"{clauses.SECOND_READS} exhibits read twice, and a dependent question is compared only where "
                   "both readers found its parent term: each agreement rate carries a wide interval.",
                   "A dependent term counted in an exhibit whose reader did not find the parent term there is "
                   "listed above; at the level of the relationship such a term is counted only where the parent "
                   "is present in some exhibit of it."],
    }
    tc = targeted_check(rd)
    if tc:
        audit["targeted_re_read"] = tc
        audit["limits"].append(
            "The targeted re-read covers exhibits chosen because the first reader found a term there. It shows "
            "how often a second reader finds the term in the same exhibit, not how often either misses it.")
    positions, withheld = build_positions(recs, audit)
    audit["indexed"], audit["withheld"] = sorted(positions), withheld
    with open(AUDIT, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    st = clauses._strata(recs)
    corpus = {
        "name": "EDGAR signed services and technology agreements, filed 2022 onward: indemnity terms and acceptance",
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
            **clauses.first.sample_definitions(recs)},
        "calibration_notes": [
            "MODEL-READ: a model read each exhibit in full under a fixed rubric. Every 'present' rests on a quote "
            "found verbatim in the filed text and every number on its appearing inside that quote; a call that "
            "failed either check is not counted. 'Absent' has no quote behind it.",
            f"NO EXPERT LABEL EXISTS for any of these terms. {audit['second_reader']['exhibits_read_twice']} "
            "exhibits were read twice by readers of different models, the second blind to the first; a term is "
            "indexed only at 90% agreement between them. That shows consistency, not accuracy. Withheld: "
            f"{', '.join(sorted(withheld)) or 'none'}.",
            "CONDITIONAL positions (the terms of an indemnity: of agreements in which a party gives one; deemed "
            "acceptance and the exit after repeated failure: of agreements with an acceptance procedure; the "
            "magnitude: of agreements with deemed acceptance) must be quoted as a share of those agreements, "
            "never of all. Each was compared only on exhibits where both readers found the parent term, and "
            "needed five such exhibits to be tested at all.",
            "An indemnity counts whichever party gives it. 'A limit of its own' and 'the general cap expressly "
            "applied' are both narrow: an indemnity under a general limit whose clause does not mention "
            "indemnities is counted in neither, so the two shares do not add up to 'capped'. Whether indemnities "
            "are carved out of the cap is a separate position in the technology-terms reading.",
            "Acceptance terms are often set in a statement of work that the filer did not file. Where no exhibit "
            "of a relationship has a term and one sends the subject to such a document, the relationship is "
            "unclear and excluded from that term's denominator; the count is printed on each position.",
            "Population: what public companies filed as material and what the searches found; exhibits over "
            "45,000 words were never read. The unit is a relationship between two parties.",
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
    c.add_argument("--default-model", required=True, help="model of a first-reading batch not named in --models")
    c.add_argument("--second-model", required=True, help="model of a second-reading batch not named in --models")
    c.add_argument("--models", help="lines of '<batch> <model>' for batches read by another model")
    pt = sub.add_parser("prepare-targeted")
    pt.add_argument("--run", required=True)
    pt.add_argument("--first-run", required=True)
    ct = sub.add_parser("collect-targeted")
    ct.add_argument("--run", required=True)
    ct.add_argument("--model", required=True)
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        clauses.prepare(args.run, args.cache, seed=SEED)
    elif args.cmd == "collect":
        clauses.collect(args.run, args.default_model, args.second_model, args.models, reading_of=reading_of,
                        out=READINGS, seed=SEED, rubric=RUBRIC)
    elif args.cmd == "prepare-targeted":
        prepare_targeted(args.run, args.first_run)
    elif args.cmd == "collect-targeted":
        collect_targeted(args.run, args.model)
    else:
        build(args.into)
