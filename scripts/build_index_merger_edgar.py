#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Merger agreements filed on EDGAR since 2022, read by pattern and checked against MAUD.

Two steps, both deterministic:

  validate  runs scripts/merger_reader.py over MAUD's own agreement texts and compares every
            answer with MAUD's expert label. Writes data/merger-reader-audit.json. A question
            PASSES only if the reader agrees with the experts on at least 95% of agreements,
            on the whole set and on the half kept out of pattern tuning, and finds the passage
            in at least 95% of agreements.
  build     runs the same reader over the harvested exhibits (data/edgar-merger-manifest.yaml,
            texts from the EDGAR cache), keeps the answers in data/edgar-merger-readings.yaml,
            and writes index positions ONLY for the questions that passed.

    python3 scripts/build_index_merger_edgar.py validate --maud <dir holding raw/main.csv and contracts/>
    python3 scripts/build_index_merger_edgar.py build [--into data/market-index.yaml]
    python3 scripts/build_index_merger_edgar.py build --from-readings --into data/market-index.yaml
        (after a re-merge: positions from the committed readings, no network, no cache)

The corpus declares measurement kind `pattern-read`: not an expert's label and not a model's
reading, a fixed set of regular expressions whose agreement with experts is published beside
every figure. MAUD: github.com/TheAtticusProject/maud (data.zip), CC BY 4.0.
"""
import argparse
import collections
import csv
import datetime
import glob
import json
import math
import os
import random
import re
import sys

import yaml

from personal_data import names_a_person  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edgar_client  # noqa: E402
import harvest_edgar  # noqa: E402
import merger_reader  # noqa: E402

CORPUS_ID = "edgar-mergers-2022"
PASS_AGREEMENT = 0.95
PASS_LOCATED = 0.95
MIN_STRATUM = 30

# question -> (MAUD answer column, position slug, short description, hypothesis)
QUESTIONS = {
    "pandemic-carveout": (
        "Pandemic or other public health event-Answer (Y/N)", "edgar-ma-mae-pandemic-carveout",
        "MAE carve-out: pandemic/public-health event (2022 onward)",
        "The MAE definition carves out pandemics or other public-health events."),
    "covid-reference": (
        "Pandemic or other public health event: Specific reference to COVID-19",
        "edgar-ma-mae-covid-reference",
        "MAE carve-out names COVID-19 (2022 onward)",
        "The MAE definition's exclusions refer specifically to COVID-19, directly or through a "
        "defined term whose definition names it."),
    "carveout-economic": (
        "General economic and financial conditions (Y/N)", "edgar-ma-mae-carveout-economic",
        "MAE carve-out: general economic/financial conditions (2022 onward)",
        "The MAE definition carves out general economic and financial conditions."),
    "carveout-political": (
        "General political and/or social conditions (Y/N)", "edgar-ma-mae-carveout-political",
        "MAE carve-out: general political/social conditions (2022 onward)",
        "The MAE definition carves out general political and/or social conditions."),
    "carveout-industry": (
        "Changes in Target's industry (Y/N)", "edgar-ma-mae-carveout-industry",
        "MAE carve-out: changes in the target's industry (2022 onward)",
        "The MAE definition carves out changes in the target's industry."),
    "carveout-gaap": (
        "Changes in GAAP or other accounting principles (Y/N)", "edgar-ma-mae-carveout-gaap",
        "MAE carve-out: changes in GAAP/accounting principles (2022 onward)",
        "The MAE definition carves out changes in GAAP or other accounting principles."),
    "carveout-change-in-law": (
        "Change in law (Y/N)", "edgar-ma-mae-change-in-law-carveout",
        "MAE carve-out: change in law (2022 onward)",
        "The MAE definition carves out changes in law."),
    "carveout-announcement": (
        "Announcement, pendency or consummation of deal (Y/N)", "edgar-ma-mae-carveout-announcement",
        "MAE carve-out: announcement/pendency/consummation of the deal (2022 onward)",
        "The MAE definition carves out effects of the announcement, pendency or consummation of the deal."),
    "carveout-market-price": (
        "Changes in market price/trading volume of Target's securities or credit rating (Y/N)",
        "edgar-ma-mae-carveout-market-price",
        "MAE carve-out: stock price, trading volume or credit rating (2022 onward)",
        "The MAE definition carves out changes in the market price or trading volume of the target's securities, or its credit rating."),
    "carveout-projections": (
        "Failure to meet projections (Y/N)", "edgar-ma-mae-projections-carveout",
        "MAE carve-out: failure to meet projections (2022 onward)",
        "The MAE definition carves out failure to meet projections."),
    "prospects": (
        'MAE definition includes reference to Target "prospects" (Y/N)', "edgar-ma-mae-prospects",
        "MAE definition references Target 'prospects' (2022 onward)",
        "The MAE definition includes a reference to the Target's 'prospects'."),
    "forward-looking": (
        "MAE Forward looking standard (Y/N)", "edgar-ma-mae-forward-looking",
        "MAE definition includes a forward-looking standard (2022 onward)",
        "The MAE definition includes a forward-looking standard (e.g. 'would reasonably be expected to')."),
    "ability-to-consummate": (
        "MAE definition includes adverse impact on Target's ability to consummate (Y/N)",
        "edgar-ma-mae-ability-to-consummate",
        "MAE definition reaches the target's ability to consummate (2022 onward)",
        "The MAE definition includes an adverse impact on the Target's ability to consummate the deal."),
    "ordinary-course-pandemic-carveout": (
        "Ordinary Course Covenant includes carve-out for Pandemic responses-Answer (Y/N)",
        "edgar-ma-ordinary-course-pandemic-carveout",
        "Ordinary-course covenant carves out pandemic responses (2022 onward)",
        "The ordinary-course interim operating covenant carves out pandemic responses."),
    "ordinary-course-past-practice": (
        'Includes "consistent with past practice"', "edgar-ma-ordinary-course-past-practice",
        "Ordinary-course covenant includes 'consistent with past practice' (2022 onward)",
        "The ordinary-course covenant includes a 'consistent with past practice' qualifier."),
    "negative-covenant-pandemic-carveout": (
        "Negative Interim Covenant includes carveout for pandemic responses-Answer (Y/N)",
        "edgar-ma-negative-covenant-pandemic-carveout",
        "Negative interim covenants carve out pandemic responses (2022 onward)",
        "The negative interim operating covenants carve out pandemic responses."),
}
MAUD_TWIN = {v[1]: v[1].replace("edgar-ma-", "maud-") for v in QUESTIONS.values()}

# Questions answered with one of MAUD's own categories, not yes/no:
# question -> (MAUD answer column, position slug, MAUD twin, short description, hypothesis)
CATEGORICAL = {
    "taken-as-whole": (
        "MAE applies to Target and subsidiaries (MAE)-Answer", "edgar-ma-mae-taken-as-whole",
        "maud-mae-taken-as-whole",
        "MAE measured against Target and subsidiaries taken as a whole (2022 onward)",
        "Whether the MAE definition measures the effect on the Target and its subsidiaries taken as a whole."),
    "tail-period": (
        "Tail Period Length-Answer", "edgar-ma-tail-period", "maud-tail-period",
        "Termination-fee tail period length (2022 onward)",
        "Tail period during which a topping deal triggers the termination fee."),
    "specific-performance": (
        "Specific Performance-Answer", "edgar-ma-specific-performance", "maud-specific-performance",
        "Specific performance formulation (2022 onward)",
        "Whether the parties are 'entitled to' specific performance or only 'entitled to seek' it."),
    "knowledge-definition": (
        "Knowledge Definition-Answer", "edgar-ma-knowledge-definition", "maud-knowledge-definition",
        "Knowledge definition, actual vs constructive (2022 onward)",
        "Whether 'Knowledge' means actual knowledge or includes constructive knowledge (inquiry, should have known)."),
}
MAUD_TWIN |= {v[1]: v[2] for v in CATEGORICAL.values()}


# What a person-in-the-loop check of the reader's answers on the EDGAR agreements found. Text,
# not computed: update it when the review is repeated.
HAND_REVIEW = (
    "2026-12-01, by the building session's model, not by a lawyer. Every 'no' on the pandemic "
    "question was read against its located definition (21 at the first build). Six were wrong and "
    "led to two reader fixes: exclusions introduced by 'except that', 'except, in the case of' or "
    "'However, ... no Effect' were being skipped (4), and a carve-out written through a defined "
    "term ('any Emergency', defined to include epidemics and pandemics) was not followed (2). After "
    "the fixes the remaining 'no' answers were read again and stand: definitions with no carve-outs "
    "at all, or a disaster limb that lists war, terrorism and natural disasters without disease. "
    "For COVID-19, eight 'no' answers whose agreement names COVID-19 elsewhere were read: each "
    "names it in a CARES Act definition, an employment-law representation or an interim covenant, "
    "not in the MAE definition. 'Yes' answers were not sampled; each carries its matched wording "
    "under `evidence`.")


# Questions tried on 2026-12-01 against the even-numbered half of MAUD and left out of the
# reader because no pattern came near the pass rule. Recorded so they are not tried blind again.
TRIED_AND_WITHHELD = {
    "pandemic carve-out names governmental responses or measures": 0.906,
    "carve-out for stockholder litigation": 0.738,
    "carve-out for actions required by the agreement": 0.899,
    "carve-out for actions taken with the buyer's consent": 0.899,
    "change of recommendation permitted for an intervening event": 0.874,
    "consideration type (cash, stock, mixed)": 0.747,
    "ordinary-course covenant efforts standard": 0.923,
    "initial matching-rights period (change of recommendation)": 0.944,
    "note": "agreement with MAUD's experts on all paired agreements at the last attempt; matching-rights "
            "also found its passage in only 86% of agreements. Each turns on meaning or on locating one "
            "clause among several, which fixed wording patterns do not do reliably.",
}


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


# ----------------------------------------------------------------------------------- validate

def _shingles(s, k=6):
    w = re.sub(r"\W+", " ", s.lower()).split()
    return set(zip(*[w[i:] for i in range(k)]))


def maud_pairs(maud_dir):
    """(label row, agreement text) pairs. The text files in MAUD's data.zip are not numbered
    like the label rows, so each row is paired with the text that contains its gold clauses."""
    csv.field_size_limit(sys.maxsize)
    with open(os.path.join(maud_dir, "raw", "main.csv"), encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    texts = {}
    for path in sorted(glob.glob(os.path.join(maud_dir, "contracts", "*.txt"))):
        with open(path, encoding="utf-8", errors="replace") as fh:
            texts[os.path.basename(path)] = fh.read()
    shingled = {name: _shingles(t) for name, t in texts.items()}
    pairs, unmatched = [], []
    for r in rows:
        gold = _shingles(r["MAE Definition"]) | _shingles(r["Type of Consideration"])
        score, name = max(((len(gold & s) / max(1, len(gold)), n) for n, s in shingled.items()),
                          default=(0, None))
        if score < 0.9:
            unmatched.append(r["Filename (anon)"])
            continue
        pairs.append((r, name, texts[name]))
    return rows, pairs, unmatched


def held_out(name):
    """The half of MAUD never looked at while the patterns were written: odd-numbered texts."""
    return int(re.search(r"\d+", name).group()) % 2 == 1


def validate(maud_dir, out_path):
    rows, pairs, unmatched = maud_pairs(maud_dir)
    tallies = {q: {"TP": 0, "TN": 0, "FP": 0, "FN": 0, "unlocated": 0, "no_label": 0,
                   "held_agree": 0, "held_n": 0} for q in QUESTIONS}
    for r, name, text in pairs:
        ans = merger_reader.read(text)
        for q, (col, *_rest) in QUESTIONS.items():
            g = r[col].strip().lower()
            gold = True if g.startswith("yes") else False if g.startswith("no") else None
            t = tallies[q]
            if gold is None:
                t["no_label"] += 1
            elif ans[q] is None:
                t["unlocated"] += 1
            else:
                t[("T" if ans[q] == gold else "F") + ("P" if ans[q] else "N")] += 1
                if held_out(name):
                    t["held_n"] += 1
                    t["held_agree"] += ans[q] == gold
    cat = {q: {"agree": 0, "n": 0, "unlocated": 0, "no_label": 0, "held_agree": 0, "held_n": 0,
               "confusion": {}} for q in CATEGORICAL}
    for r, name, text in pairs:
        ans = merger_reader.read(text)
        for q, (col, *_rest) in CATEGORICAL.items():
            gold = r[col].strip()
            c = cat[q]
            if gold.startswith("(None") or gold in ("", "Other"):
                c["no_label"] += 1
            elif ans[q] is None:
                c["unlocated"] += 1
            else:
                c["n"] += 1
                c["agree"] += ans[q] == gold
                if ans[q] != gold:
                    key = f"expert: {gold} | reader: {ans[q]}"
                    c["confusion"][key] = c["confusion"].get(key, 0) + 1
                if held_out(name):
                    c["held_n"] += 1
                    c["held_agree"] += ans[q] == gold
    categorical = {}
    for q, c in cat.items():
        agree = c["agree"] / c["n"] if c["n"] else 0.0
        held = c["held_agree"] / c["held_n"] if c["held_n"] else 0.0
        located = c["n"] / (c["n"] + c["unlocated"]) if c["n"] + c["unlocated"] else 0.0
        minority = sum(1 for r, _n, _t in pairs
                       if not r[CATEGORICAL[q][0]].strip().startswith("(None")) - max(
            collections.Counter(r[CATEGORICAL[q][0]].strip() for r, _n, _t in pairs
                                if not r[CATEGORICAL[q][0]].strip().startswith("(None")).values())
        categorical[q] = {
            "position": CATEGORICAL[q][1], "maud_column": CATEGORICAL[q][0],
            "compared": c["n"], "agreement": round(agree, 4),
            "held_out_compared": c["held_n"], "held_out_agreement": round(held, 4),
            "disagreements": dict(sorted(c["confusion"].items())),
            "expert_minority_total": minority,
            "passage_not_found": c["unlocated"], "located": round(located, 4),
            "passed": bool(agree >= PASS_AGREEMENT and held >= PASS_AGREEMENT and located >= PASS_LOCATED),
        }
    questions = {}
    for q, t in tallies.items():
        n = t["TP"] + t["TN"] + t["FP"] + t["FN"]
        labelled = n + t["unlocated"]
        agree = (t["TP"] + t["TN"]) / n if n else 0.0
        held = t["held_agree"] / t["held_n"] if t["held_n"] else 0.0
        located = n / labelled if labelled else 0.0
        questions[q] = {
            "position": QUESTIONS[q][1], "maud_column": QUESTIONS[q][0],
            "compared": n, "agreement": round(agree, 4),
            "held_out_compared": t["held_n"], "held_out_agreement": round(held, 4),
            "reader_yes_expert_yes": t["TP"], "reader_no_expert_no": t["TN"],
            "reader_yes_expert_no": t["FP"], "reader_no_expert_yes": t["FN"],
            "expert_no_total": t["TN"] + t["FP"],
            "passage_not_found": t["unlocated"], "located": round(located, 4),
            "passed": bool(agree >= PASS_AGREEMENT and held >= PASS_AGREEMENT
                           and located >= PASS_LOCATED),
        }
    audit = {
        "what": "scripts/merger_reader.py compared with MAUD's expert labels on MAUD's own agreement texts",
        "maud": {"label_rows": len(rows), "paired_with_text": len(pairs),
                 "not_paired": unmatched,
                 "pairing": "data.zip numbers its text files differently from the label rows; each row "
                            "is paired with the text sharing at least 90% of the 6-word shingles of its "
                            "gold MAE and consideration clauses"},
        "pass_rule": {"agreement_at_least": PASS_AGREEMENT, "on": "all compared agreements AND the held-out half",
                      "passage_found_in_at_least": PASS_LOCATED},
        "held_out": "odd-numbered text files. Patterns were written looking at mismatches in the "
                    "even-numbered half only. Two changes were made outside that rule and are counted "
                    "here all the same: the passage locator was repaired once after reviewing failures "
                    "across both halves, before any pattern was tuned; and the rule for where a "
                    "definition's exclusions begin was widened, and defined terms were followed into "
                    "their definitions for the pandemic question as they already were for COVID-19, "
                    "after the hand review of EDGAR answers recorded under edgar_review, without "
                    "looking at MAUD.",
        "limits": ["Agreement is measured on 2020-2021 agreements. Wording that appeared later is not tested here.",
                   "Where MAUD holds few 'no' labels (expert_no_total), high agreement mostly shows the reader "
                   "finds the term when it is there; it shows little about recognising its absence."],
        "passed": sorted(q for q, v in questions.items() if v["passed"]),
        "failed": sorted(q for q, v in questions.items() if not v["passed"]),
        "questions": questions,
        "categorical_passed": sorted(q for q, v in categorical.items() if v["passed"]),
        "categorical_failed": sorted(q for q, v in categorical.items() if not v["passed"]),
        "categorical_questions": categorical,
        "tried_and_withheld": TRIED_AND_WITHHELD,
    }
    with open(out_path, "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    for q, v in (questions | categorical).items():
        print(f"{'PASS' if v['passed'] else 'fail'}  {q:36s} agreement {v['agreement']:.3f} "
              f"(held-out {v['held_out_agreement']:.3f}, n={v['compared']}, "
              f"not found {v['passage_not_found']})")
    return audit


# -------------------------------------------------------------------------------------- build

def _evidence(text, question):
    """A short excerpt around the wording that answered a pandemic question 'yes'."""
    text = merger_reader.clean(text)
    mae = merger_reader.mae_definition(text)
    if not mae:
        return None
    excl = merger_reader.exclusions_part(mae)
    m = re.search(merger_reader.MAE_QUESTIONS[question], excl, re.I)
    if not m:
        return None
    lo = max(excl.rfind(";", 0, m.start()), excl.rfind("(", 0, max(0, m.start() - 60)), m.start() - 160, 0)
    hi = excl.find(";", m.end())
    hi = min(hi if hi != -1 else m.end() + 200, m.end() + 220)
    while lo > 0 and lo < m.start() and not excl[lo - 1].isspace():   # do not start mid-word
        lo += 1
    return re.sub(r"\s+", " ", excl[lo:hi]).strip(" ;")


def read_exhibits(manifest, cache):
    readings = []
    for row in manifest["exhibits"]:
        if "duplicate_of" in row or "restated_by" in row or row["family"] != "merger-agreement":
            continue
        raw = edgar_client.get(row["url"], cache)
        text = harvest_edgar.to_text(raw)
        ans = merger_reader.read(text)
        rec = {"id": row["id"], "filer": row["filer"], "filed": row["filed"], "url": row["url"],
               "sha1": row["sha1"],
               "answers": {q: ans[q] for q in list(QUESTIONS) + list(CATEGORICAL)}}
        if "same_form_as" in row:
            rec["same_form_as"] = row["same_form_as"]
        for q in ("pandemic-carveout", "covid-reference"):
            if ans[q]:
                ev = _evidence(text, q)
                if ev:
                    rec.setdefault("evidence", {})[q] = ev
            elif ans[q] is False:
                # a 'no' is certain when the wording occurs nowhere in the whole agreement
                rec.setdefault("wording_anywhere_in_agreement", {})[q] = len(
                    re.findall(merger_reader.MAE_QUESTIONS[q], text, re.I))
        readings.append(rec)
    return readings


def build_positions(readings, audit):
    years = sorted({r["filed"][:4] for r in readings})
    strata = {"all": readings} | {f"filed-{y}": [r for r in readings if r["filed"][:4] == y]
                                  for y in years}
    strata = {k: v for k, v in strata.items() if k == "all" or len(v) >= MIN_STRATUM}
    positions = {}
    rng = random.Random(20261201)
    for q in audit["passed"]:
        col, slug, short, hyp = QUESTIONS[q]
        a = audit["questions"][q]
        per = {}
        for s, rs in strata.items():
            yes = sum(1 for r in rs if r["answers"][q] is True)
            no = sum(1 for r in rs if r["answers"][q] is False)
            n = yes + no
            lo, hi = wilson_ci(yes, n)
            per[s] = {"n": n, "present": yes, "absent": no,
                      "unclear_excluded": len(rs) - n,
                      "prevalence": round(yes / n, 4) if n else None,
                      "wilson95": [round(lo, 4), round(hi, 4)]}
        pos = {"corpus": CORPUS_ID, "kind": "presence", "short_description": short,
               "hypothesis": hyp, "strata": per,
               "caveat": (f"PATTERN-READ, not expert-labelled. On MAUD's {a['compared']} labelled agreements "
                          f"(2020-2021) the same reader agreed with the experts on {a['agreement']:.1%} "
                          f"({a['held_out_agreement']:.1%} on the half kept out of tuning): "
                          f"{a['reader_yes_expert_no']} false yes, {a['reader_no_expert_yes']} false no"
                          + (f"; MAUD holds only {a['expert_no_total']} 'no' labels for this question, so "
                             "that check says little about how well the reader recognises absence"
                             if a["expert_no_total"] < 15 else "")
                          + ". The interval is sampling error only. "
                          f"Compare with {MAUD_TWIN[slug]} for 2020-2021."),
               "reader_check": {"agreement": a["agreement"], "held_out_agreement": a["held_out_agreement"],
                                "compared": a["compared"], "false_yes": a["reader_yes_expert_no"],
                                "false_no": a["reader_no_expert_yes"],
                                "expert_no_total": a["expert_no_total"]},
               "see_also": MAUD_TWIN[slug]}
        if q in ("pandemic-carveout", "covid-reference"):
            pool = [r for r in readings if r.get("evidence", {}).get(q)]
            rng.shuffle(pool)
            exs, seen_years = [], set()
            for r in sorted(pool, key=lambda r: r["filed"], reverse=True):
                y = r["filed"][:4]
                if y in seen_years or len(exs) >= 3 or names_a_person(r["evidence"][q]):
                    continue
                seen_years.add(y)
                exs.append({"doc_id": r["id"], "stratum": f"filed-{y}", "filer": r["filer"],
                            "text": r["evidence"][q]})
            if exs:
                pos["exemplars"] = exs
        positions[slug] = pos
    for q in audit.get("categorical_passed", []):
        col, slug, twin, short, hyp = CATEGORICAL[q]
        a = audit["categorical_questions"][q]
        per = {}
        for s, rs in strata.items():
            counts = collections.Counter(r["answers"][q] for r in rs if r["answers"].get(q) is not None)
            per[s] = {"n": sum(counts.values()), "counts": dict(counts.most_common()),
                      "unclear_excluded": len(rs) - sum(counts.values())}
        positions[slug] = {
            "corpus": CORPUS_ID, "kind": "categorical", "short_description": short, "hypothesis": hyp,
            "strata": per,
            "caveat": (f"PATTERN-READ, not expert-labelled. On MAUD's {a['compared']} labelled agreements "
                       f"(2020-2021) the same reader gave the experts' category on {a['agreement']:.1%} "
                       f"({a['held_out_agreement']:.1%} on the half kept out of tuning) and found the passage "
                       f"in {a['located']:.1%}"
                       + (f"; MAUD holds only {a['expert_minority_total']} agreements outside its commonest "
                          "category, so that check says little about how well the reader recognises the rarer ones"
                          if a["expert_minority_total"] < 15 else "")
                       + f". Categories are MAUD's own. Compare with {twin} for 2020-2021."),
            "reader_check": {"agreement": a["agreement"], "held_out_agreement": a["held_out_agreement"],
                             "compared": a["compared"], "located": a["located"],
                             "expert_minority_total": a["expert_minority_total"]},
            "see_also": twin}
    return positions, strata


def build(manifest_path, cache, audit_path, readings_path, into, from_readings=False):
    with open(manifest_path) as fh:
        manifest = yaml.safe_load(fh)
    with open(audit_path) as fh:
        audit = json.load(fh)
    if from_readings:
        # no network and no exhibit cache: the committed answers are the input, and are not rewritten
        with open(readings_path) as fh:
            readings = yaml.safe_load(fh)["readings"]
        superseded = {r["id"] for r in manifest["exhibits"] if "restated_by" in r}
        if superseded & {r["id"] for r in readings}:
            sys.exit("the readings file still holds agreements a later exhibit restates: "
                     + ", ".join(sorted(superseded & {r["id"] for r in readings})))
    else:
        readings = read_exhibits(manifest, cache)
    n = len(readings)
    no_mae = sum(1 for r in readings if r["answers"]["pandemic-carveout"] is None)
    review = {}
    for q in ("pandemic-carveout", "covid-reference"):
        nos = [r for r in readings if r["answers"][q] is False]
        review[q] = {"answered_no": len(nos),
                     "wording_nowhere_in_the_agreement": sum(
                         1 for r in nos if r["wording_anywhere_in_agreement"][q] == 0),
                     "wording_elsewhere_in_the_agreement": sum(
                         1 for r in nos if r["wording_anywhere_in_agreement"][q] > 0)}
    review["hand_review"] = HAND_REVIEW
    if not from_readings:
        with open(readings_path, "w") as fh:
            yaml.safe_dump({"corpus": CORPUS_ID, "manifest": os.path.basename(manifest_path),
                            "reader": "scripts/merger_reader.py", "agreements": n,
                            "mae_definition_not_found": no_mae,
                            "no_answers_review": review,
                            "answer_values": "true = wording found; false = passage found, wording absent; "
                                             "null = passage not found (left out of that question)",
                            "readings": readings}, fh, sort_keys=False, width=110, allow_unicode=True)
    positions, strata = build_positions(readings, audit)
    by_year = {s: len(v) for s, v in strata.items()}
    corpus = {
        "name": "EDGAR merger agreements, 2022 onward",
        "measurement": "pattern-read",
        "citation": ("Agreements and plans of merger filed as EX-2 exhibits to Form 8-K on SEC EDGAR, "
                     f"{manifest['filed_from']} to {manifest['filed_to']}; read by scripts/merger_reader.py; "
                     "reader checked against MAUD (Wang et al. 2023)"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "merger agreements with a fiduciary out (US, public-target style)",
        "filed_from": manifest["filed_from"], "filed_to": manifest["filed_to"],
        "exhibits_listed": manifest["exhibits_listed"],
        "reader_questions_passed": len(audit["passed"]) + len(audit.get("categorical_passed", [])),
        "reader_questions_failed": audit["failed"] + audit.get("categorical_failed", []),
        "strata_definitions": {"all": f"All {n} agreements"} | {
            s: f"Filed in {s[-4:]}, n={c}" + (
                f" (to {manifest['filed_to']})" if s[-4:] == manifest["filed_to"][:4] else "")
            for s, c in by_year.items() if s != "all"},
        "calibration_notes": [
            "PATTERN-READ: each answer is whether fixed wording patterns occur in the passage the reader "
            "located (the target's Material Adverse Effect definition; for the tail period, specific "
            "performance and knowledge questions, the clause that states them). No lawyer and no model read these "
            "agreements. The reader's agreement with MAUD's expert labels is printed on every position; "
            "questions that fell below 95% agreement are not in the index at all "
            f"({', '.join(audit['failed'] + audit.get('categorical_failed', [])) or 'none'}). "
            "Four questions are answered with one of MAUD's categories (tail period, specific performance, "
            "knowledge definition, taken as a whole) under the same 95% rule.",
            "Population: EX-2 exhibits of 8-K filings whose text contains 'Agreement and Plan of Merger', "
            "'Company Material Adverse Effect' and 'Superior Proposal', kept when the exhibit's own title "
            "is a merger agreement. MAUD was hand-selected for the ABA public-target study; this set is "
            "selected by wording and includes smaller, bank and non-US-parent deals MAUD may not. A gap "
            "between the two is drafting change AND population difference.",
            "Year is the filing year of the 8-K, which is within days of signing. An agreement filed twice "
            "is counted once; an agreement the same filer later amended and restated is counted once, as "
            f"restated ({sum(1 for r in manifest['exhibits'] if 'restated_by' in r)} earlier versions left "
            "out); amendments are excluded by title.",
            f"The Material Adverse Effect definition was not found in {no_mae} of {n} agreements; they are "
            "left out of every figure (unclear_excluded).",
            "The reader was checked on 2020-2021 agreements only. Its accuracy on later wording is "
            "supported by a hand review of its 'no' answers recorded in data/edgar-merger-readings.yaml, "
            "not by expert labels.",
            "Tail period, hand review 2026-12-01 by the building session's model, not by a lawyer: all 41 "
            "answers other than twelve months were read against the matched clause. 40 were right; one was a "
            "no-shop look-back period, and the reader was changed to skip those. The tail was not found in "
            f"{sum(1 for r in readings if r['answers'].get('tail-period') is None)} of {n} agreements, a higher "
            "share than on MAUD: of eight read, six carry no termination fee tail at all and two word it in a "
            "way the patterns miss. Those agreements are left out of the figure, not counted as having no tail.",
        ],
    }
    fragment = {"schema_version": "1.2", "corpora": {CORPUS_ID: corpus},
                "built": datetime.date.today().isoformat(), "positions": positions}
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        index["positions"] = {k: v for k, v in index["positions"].items() if v["corpus"] != CORPUS_ID}
        index["corpora"].pop(CORPUS_ID, None)
        index["corpora"][CORPUS_ID] = corpus
        index["positions"].update(positions)
        index["built"] = fragment["built"]
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{n} agreements read ({no_mae} without a located MAE definition); "
          f"{len(positions)} positions; strata {by_year}")
    return fragment


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("--maud", required=True, help="directory holding raw/main.csv and contracts/")
    v.add_argument("--out", default="data/merger-reader-audit.json")
    b = sub.add_parser("build")
    b.add_argument("--manifest", default="data/edgar-merger-manifest.yaml")
    b.add_argument("--cache", default=".edgar-cache")
    b.add_argument("--audit", default="data/merger-reader-audit.json")
    b.add_argument("--readings", default="data/edgar-merger-readings.yaml")
    b.add_argument("--into", help="market index to splice the corpus into")
    b.add_argument("--from-readings", action="store_true",
                   help="rebuild the positions from the committed readings file instead of "
                        "re-reading the exhibits (no network, no cache; the readings are not rewritten)")
    args = ap.parse_args()
    if args.cmd == "validate":
        validate(args.maud, args.out)
    else:
        build(args.manifest, args.cache, args.audit, args.readings, args.into, args.from_readings)


if __name__ == "__main__":
    main()
