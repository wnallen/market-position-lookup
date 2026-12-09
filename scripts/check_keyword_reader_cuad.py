#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Could a keyword reader stand in for a model on commercial agreements? A measured no.

Runs one regular expression per CUAD category over the full text of CUAD's 510 contracts and
compares "the wording occurs somewhere" with the expert label "the category is present".
Written for the DPA-marked EX-10 corpus (data/edgar-dpa-manifest.yaml): the same test that
let pattern reading through for merger agreements (95% agreement with experts, on all
contracts and on a held-out half) keeps it out here, so that corpus needs a model reader with
its own published check. Writes data/dpa-keyword-pilot.json.

    python3 scripts/check_keyword_reader_cuad.py --cuad-json CUADv1.json

CUAD: github.com/TheAtticusProject/cuad (data.zip), CC BY 4.0. Standard library only.
"""
import argparse
import hashlib
import json
import re

PASS = 0.95
RX={
 "Cap On Liability": r"(?:aggregate|total|maximum|cumulative|entire)\s+(?:\w+\s+){0,4}liabilit(?:y|ies)[^.]{0,250}(?:exceed|limited to|greater of|lesser of|in excess of|more than)|liabilit(?:y|ies)[^.]{0,200}(?:shall|will|in no event|not)[^.]{0,80}(?:exceed|be limited to|in excess of)|in no event[^.]{0,250}(?:liable|liabilit)[^.]{0,250}(?:consequential|indirect|special|incidental|punitive|lost profits)|(?:consequential|indirect|incidental|punitive)[^.]{0,120}damages",
 "Anti-Assignment": r"(?:may|shall|will|can)\s+not[^.]{0,80}\bassign|\bassign\w*[^.]{0,200}without[^.]{0,60}(?:prior )?(?:written )?(?:consent|approval)|not\s+(?:be\s+)?assign(?:able|ed)|neither party[^.]{0,80}assign|no (?:party|assignment)[^.]{0,80}assign|non-?assignable",
 "Audit Rights": r"\baudit\w*[^.]{0,200}(?:books|records|accounts|compliance|facilit|premises)|(?:inspect|examine|review)\w*[^.]{0,120}(?:books|records)|(?:books|records)[^.]{0,200}(?:audit|inspect|examin)|right to audit",
 "Termination For Convenience": r"terminat\w*[^.]{0,200}(?:for (?:its |any )?convenience|without cause|for any reason(?: or (?:for )?no reason)?|at any time[^.]{0,80}(?:upon|on|by giving|with)[^.]{0,40}notice|at will)|(?:without cause|for convenience|for any or no reason)[^.]{0,120}terminat",
 "Insurance": r"\binsurance\b[^.]{0,200}(?:maintain|carry|procure|obtain|coverage|polic)|(?:maintain|carry|procure|obtain)[^.]{0,120}\binsurance\b",
 "Source Code Escrow": r"source code[^.]{0,300}escrow|escrow[^.]{0,300}source code",
 "Liquidated Damages": r"liquidated damages|(?:termination|break-?up) fee|early termination (?:fee|charge|payment)|as a penalty|not (?:as )?a penalty",
 "Governing Law": r"governed by|governing law|construed (?:and enforced )?(?:in accordance with|under|pursuant to) the laws?|laws? of the (?:State|Commonwealth|Province) of",
 "Renewal Term": r"(?:automatically|shall|will)\s+(?:be\s+)?(?:renew|extend)|renewal term|successive[^.]{0,60}(?:term|period)|renew\w*[^.]{0,80}(?:additional|successive|further)[^.]{0,40}(?:term|period|year)",
 "Non-Compete": r"\bnon-?compet|not[^.]{0,100}(?:compete|competing|competitive)|(?:compete|competing) with",
 "Exclusivity": r"\bexclusiv|sole and exclusive|\bsole (?:supplier|provider|distributor|source)",
 "Change Of Control": r"change (?:of|in) control|change in (?:the )?ownership|merger[^.]{0,120}(?:terminat|consent|assign)|controlling interest|sale of (?:all or )?substantially all",
 "Uncapped Liability": r"(?:limitation|cap|exclusion)s?[^.]{0,200}(?:shall|will|do(?:es)?) not apply|(?:shall|will|do(?:es)?) not (?:apply|limit)[^.]{0,200}(?:indemnif|gross negligence|willful|wilful|confidential|fraud)|except (?:for|with respect to|in the case of)[^.]{0,200}(?:indemnif|gross negligence|willful|wilful|confidential|fraud)[^.]{0,200}(?:liab|damages)",
 "Warranty Duration": r"warrant\w*[^.]{0,200}(?:for a period of|period of \w+|\(\d+\) (?:days|months|years)|\d+ (?:days|months|years))|warranty period",
 "Most Favored Nation": r"most favou?red|no less favou?rable|as favou?rable as|more favou?rable (?:terms|prices|pricing)|lowest price|best price",
 "Post-Termination Services": r"(?:after|following|upon|post-?)\s?(?:the )?(?:expiration|termination)[^.]{0,200}(?:continue to|transition|wind-?down|assist|sell[- ]off|remaining inventory)|transition (?:services|assistance|period)|wind-?down",
 "Ip Ownership Assignment": r"(?:hereby )?assigns?[^.]{0,200}(?:right, title|all rights?|intellectual property|invention|work product)|work(?:s)? made for hire|shall (?:be|become|remain) the (?:sole|exclusive)[^.]{0,60}property",
 "Minimum Commitment": r"minimum[^.]{0,80}(?:purchase|order|commitment|quantit|volume|royalt|payment|fee|guarantee|amount)|at least[^.]{0,60}(?:units|per (?:year|month|quarter))|take[- ]or[- ]pay",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cuad-json", required=True)
    ap.add_argument("--out", default="data/dpa-keyword-pilot.json")
    args = ap.parse_args()
    with open(args.cuad_json) as fh:
        docs = json.load(fh)["data"]
    tally = {c: {"TP": 0, "TN": 0, "FP": 0, "FN": 0, "held": 0, "held_n": 0} for c in RX}
    for doc in docs:
        text = doc["paragraphs"][0]["context"]
        held_out = int(hashlib.sha1(doc["title"].encode()).hexdigest(), 16) % 2 == 1
        gold = {qa["id"].split("__")[-1]: bool(qa["answers"]) for qa in doc["paragraphs"][0]["qas"]}
        for cat, rx in RX.items():
            read = bool(re.search(rx, text, re.I | re.S))
            t = tally[cat]
            t[("T" if read == gold[cat] else "F") + ("P" if read else "N")] += 1
            if held_out:
                t["held_n"] += 1
                t["held"] += read == gold[cat]
    cats = {}
    for cat, t in tally.items():
        n = t["TP"] + t["TN"] + t["FP"] + t["FN"]
        agree, held = (t["TP"] + t["TN"]) / n, t["held"] / t["held_n"]
        cats[cat] = {"agreement": round(agree, 4), "held_out_agreement": round(held, 4),
                     "reader_yes_expert_yes": t["TP"], "reader_no_expert_no": t["TN"],
                     "reader_yes_expert_no": t["FP"], "reader_no_expert_yes": t["FN"],
                     "passed": bool(agree >= PASS and held >= PASS)}
        print(f"{'PASS' if cats[cat]['passed'] else 'fail'}  {cat:30s} {agree:.3f} (held-out {held:.3f})")
    out = {"what": "keyword reader compared with CUAD expert labels, document level, 510 contracts",
           "pass_rule": f"agreement of at least {PASS} on all contracts and on the held-out half "
                        "(titles whose SHA-1 is odd)",
           "note": "The expressions were written once and not tuned; this is a floor on what keywords "
                   "can do, not a ceiling. No category whose answer turns on meaning (who may terminate, "
                   "what is carved out of a cap) came near the rule.",
           "passed": sorted(c for c, v in cats.items() if v["passed"]),
           "categories": cats}
    with open(args.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")


if __name__ == "__main__":
    main()
