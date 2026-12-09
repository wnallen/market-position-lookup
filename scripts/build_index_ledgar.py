#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build a schema-1.2 fragment from LEDGAR (Tuggener et al., LREC 2020): DECLARED prevalence.

LEDGAR is every paragraph of an EDGAR EX-10 exhibit (10-K/10-Q/8-K filings, 2016-2019, HTML
only) that opens with an underlined or bold inline heading: the heading is the label, the rest
of the paragraph the provision. A contract "declares" a concept when at least one of its
paragraphs is HEADED with a label that rolls up to that concept. That is a different
measurement from an expert reading the whole contract (CUAD): content under another heading,
un-headed paragraphs and paragraphs whose heading the scraper did not capture do not count.
Every figure is therefore a FLOOR on presence, and the fragment declares
`measurement: declared` so the query engine never reads a low figure as a minority position.

Input is the authors' PRE-DEDUPLICATION file (`sec_corpus_2016-2019.jsonl`, shipped as
LEDGAR_2016-2019.jsonl.zip). The better-known `_clean` file removes every verbatim-repeated
provision corpus-wide and keeps the first, which strips boilerplate out of every later
contract: a paragraph headed exactly "governing law" appears in 27% of contracts on the clean
file and 45% on this one (32% and 57% once variant headings are rolled up). Prevalence must be computed before that step.

Denominator: contracts with at least MIN_PROVISIONS labelled paragraphs. A contract that
entered the corpus through one captured heading is not a parsed contract, and counting it
depresses every figure; the audit file reports each position at K = 1, 5 and the shipped K.

Usage:
  python3 build_index_ledgar.py --jsonl sec_corpus_2016-2019.jsonl --out ledgar.yaml \\
      [--label-map data/ledgar-label-map.yaml] [--audit data/ledgar-audit.json] \\
      [--cuad-json CUADv1.json] [--no-exemplars]
The raw jsonl (1.4 GB) is never committed. Hard-fails off the corpus size recorded below.
"""
import argparse
import collections
import datetime
import hashlib
import json
import math
import os
import random
import re
import sys

import yaml

from personal_data import names_a_person  # noqa: E402

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "ledgar-2016-2019"
N_PROVISIONS, N_CONTRACTS = 1850284, 72605       # observed in sec_corpus_2016-2019.jsonl
MIN_PROVISIONS = 8
SENSITIVITY_K = (1, 5, MIN_PROVISIONS)
RE_SOURCE = re.compile(r"^(\d{4})/QTR[1-4]/\d+/[^/]+$")
RE_TOKEN = re.compile(r"[a-z0-9]+")
GAP_SHIP_MAX = 0.15          # a CUAD twin ships only if its measured false-negative share is <= this
MATCH_COVERAGE = 0.9         # share of a LEDGAR contract's long provisions found in the CUAD text
MIN_OVERLAP = 30             # ... on at least this many overlapping gold-present documents
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LICENSE = ("MIT License (Copyright 2019 Zurich University of Applied Sciences), as stated in the "
           "README of the authors' corpus folder; provision text originates in public SEC filings")


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def lem(tok):
    """Plural -> singular, crudely and deterministically; headings are short noun phrases."""
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith(("xes", "ses")) and not tok.endswith("sses"):
        return tok[:-2] if tok.endswith("xes") else tok[:-1]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def lemmas(text):
    return tuple(lem(t) for t in RE_TOKEN.findall(str(text).lower().replace("'", "")))


def has_run(tokens, run, prefix_last=False):
    n = len(run)
    for i in range(len(tokens) - n + 1):
        if tokens[i:i + n - 1] == run[:-1] and (
                tokens[i + n - 1].startswith(run[-1]) if prefix_last else tokens[i + n - 1] == run[-1]):
            return True
    return False


class LabelMap:
    def __init__(self, path):
        with open(path) as f:
            m = yaml.safe_load(f)
        self.concepts, self.families = {}, []
        for pid, c in m["concepts"].items():
            self.concepts[pid] = {
                "desc": c["desc"],
                "heads": [lemmas(h) for h in c.get("heads", [])],
                "exact": {lemmas(h) for h in c.get("exact", [])},
                "exclude": [lemmas(h) for h in c.get("exclude", [])],
                "cuad_twin": c.get("cuad_twin"), "twin_position": c.get("twin_position"),
            }
        for name, fam in m["families"].items():
            self.families.append((name, fam["min"], [lemmas(s) for s in fam["signals"]],
                                  bool(fam.get("strictly_highest"))))
        self._c, self._f = {}, {}

    def concepts_of(self, label):
        """Concept ids a lemmatised label (token tuple) rolls into."""
        if label not in self._c:
            hit = []
            for pid, c in self.concepts.items():
                if any(has_run(label, x, prefix_last=True) for x in c["exclude"]):
                    continue
                if label in c["exact"] or any(has_run(label, h) for h in c["heads"]):
                    hit.append(pid)
            self._c[label] = tuple(hit)
        return self._c[label]

    def signals_of(self, label):
        if label not in self._f:
            self._f[label] = tuple((fi, si) for fi, (_, _, sigs, _) in enumerate(self.families)
                                   for si, s in enumerate(sigs) if has_run(label, s))
        return self._f[label]

    def family_of(self, labels):
        score = collections.Counter()
        seen = set()
        for lab in labels:
            for fi, si in self.signals_of(lab):
                if (fi, si) not in seen:
                    seen.add((fi, si))
                    score[fi] += 1
        best, best_score = None, 0
        for fi, (name, minimum, _, strict) in enumerate(self.families):
            if strict:
                # a deliberately hard-to-enter family: enough signals AND strictly more than
                # every other family scored, whether or not that family reached its minimum
                if score[fi] >= minimum and all(score[fi] > score[o] for o in range(len(self.families)) if o != fi):
                    return name
                continue
            if score[fi] >= minimum and score[fi] > best_score:
                best, best_score = name, score[fi]
        return best or "other"


def exemplar_ok(text):
    return 120 <= len(text) <= 520 and text[0].isupper() and text.rstrip().endswith(".") \
        and "[" not in text and "__" not in text and not names_a_person(text)


def read_corpus(path, lm, want_exemplars):
    docs = {}                                   # source -> [n_provisions, set(lemmatised labels)]
    cands = collections.defaultdict(list)       # concept -> [(rank key, source, label, text)]
    n = 0
    with open(path) as f:
        for line in f:
            d = json.loads(line)
            if set(d) != {"provision", "label", "source"} or not RE_SOURCE.match(str(d["source"])):
                sys.exit(f"FATAL: record {n + 1} is not a LEDGAR record "
                         "({provision, label, source: year/QTRn/accession/file})")
            n += 1
            rec = docs.setdefault(d["source"], [0, set()])
            rec[0] += 1
            for raw in d["label"]:
                lab = lemmas(raw)
                rec[1].add(lab)
                if want_exemplars:
                    text = " ".join(str(d["provision"]).split())
                    if exemplar_ok(text):
                        for pid in lm.concepts_of(lab):
                            # deterministic pseudo-random order: a stable sample, not the
                            # first filings in the file
                            key = hashlib.sha1((pid + d["source"] + text[:40]).encode()).hexdigest()
                            bucket = cands[pid]
                            if len(bucket) < 400:
                                bucket.append((key, d["source"], raw, text))
                            elif key < max(bucket)[0]:
                                bucket.remove(max(bucket))
                                bucket.append((key, d["source"], raw, text))
    if n != N_PROVISIONS or len(docs) != N_CONTRACTS:
        sys.exit(f"FATAL: expected {N_PROVISIONS} provisions / {N_CONTRACTS} contracts (the "
                 f"pre-deduplication LEDGAR file), found {n} / {len(docs)}")
    return docs, cands, n


def cuad_calibration(cuad_path, jsonl_path, docs, lm):
    """Document-overlap calibration: find CUAD contracts that are also LEDGAR contracts (by
    provision text), then compare CUAD's expert label with LEDGAR's declared label on the SAME
    documents. The false-negative share is the measured size of the floor gap per concept.

    "Same document" is decided by COVERAGE, not by a hit count: at least MATCH_COVERAGE of the
    LEDGAR contract's own long provisions must open somewhere in the CUAD text. Three shared
    provision openings prove nothing — unrelated contracts from one law firm's precedent share
    that much boilerplate — and an earlier version that accepted any three hits paired 114
    documents of which about 80 were different contracts (a 2003 development agreement with a
    2018 one; two spin-offs with the same third filing). Coverage is bimodal on the real data:
    genuine pairs sit at 0.9-1.0, collisions below 0.75. One LEDGAR contract pairs with at
    most one CUAD contract (CUAD holds a few documents twice)."""
    def norm(t):
        return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()
    with open(cuad_path) as f:
        cuad = json.load(f)["data"]
    if len(cuad) != 510:
        sys.exit(f"FATAL: CUAD v1 has 510 contracts, found {len(cuad)}")
    width = 90
    keys = {}                                    # first `width` normalised chars -> set(sources)
    n_keys = collections.Counter()               # source -> distinct long-provision openings
    with open(jsonl_path) as f:
        for line in f:
            d = json.loads(line)
            t = norm(d["provision"])
            if len(t) >= 160:
                srcs = keys.setdefault(t[:width], set())
                if d["source"] not in srcs:
                    srcs.add(d["source"])
                    n_keys[d["source"]] += 1
    by_source = {}
    for doc in cuad:
        text = norm(doc["paragraphs"][0]["context"])
        hits = collections.Counter()
        seen = set()
        pos = 0
        while pos < len(text) - width:
            k = text[pos:pos + width]
            if k in keys and k not in seen:
                seen.add(k)
                for s in keys[k]:
                    hits[s] += 1
            nxt = text.find(" ", pos)
            if nxt < 0:
                break
            pos = nxt + 1
        if hits:
            src, c = max(hits.items(), key=lambda sc: (sc[1] / n_keys[sc[0]], sc[1], sc[0]))
            cov = c / n_keys[src]
            if c >= 3 and cov >= MATCH_COVERAGE:
                prev = by_source.get(src)
                if prev is None or (cov, c) > prev[1:3]:
                    by_source[src] = (doc["title"], cov, c, doc)
    pairs = {title: (src, c, doc, cov) for src, (title, cov, c, doc) in by_source.items()}
    table = {}
    for pid, c in lm.concepts.items():
        cat = c["cuad_twin"]
        if not cat:
            continue
        tp = fn = fp = tn = 0
        for title, (src, _, doc, _cov) in pairs.items():
            gold = any(q["answers"] for q in doc["paragraphs"][0]["qas"]
                       if q["id"].endswith("__" + cat))
            declared = any(pid in lm.concepts_of(lab) for lab in docs[src][1])
            tp += gold and declared
            fn += gold and not declared
            fp += (not gold) and declared
            tn += (not gold) and not declared
        gold_n = tp + fn
        table[pid] = {
            "cuad_category": cat, "overlap_documents": len(pairs),
            "gold_present": gold_n, "declared_of_gold_present": tp,
            "false_negative": fn, "declared_but_gold_absent": fp, "neither": tn,
            "false_negative_share": round(fn / gold_n, 4) if gold_n else None,
        }
    matched = sorted((t, s, c, round(cov, 3)) for t, (s, c, _, cov) in pairs.items())
    return table, matched


def build(args):
    lm = LabelMap(args.label_map)
    docs, cands, n_prov = read_corpus(args.jsonl, lm, not args.no_exemplars)
    n_raw = len(docs)

    family = {s: lm.family_of(labs) for s, (_, labs) in docs.items()}
    concepts_of_doc = {s: {pid for lab in labs for pid in lm.concepts_of(lab)}
                       for s, (_, labs) in docs.items()}

    def denominator(k):
        return [s for s, (np_, _) in docs.items() if np_ >= k]
    base = denominator(MIN_PROVISIONS)
    fam_names = [name for name, _, _, _ in lm.families]
    subsets = {"all": base}
    for y in ("2016", "2017", "2018", "2019"):
        subsets[f"filed-{y}"] = [s for s in base if s.startswith(y)]
    for name in fam_names:
        subsets[f"family-{name}"] = [s for s in base if family[s] == name]

    calibration, matched = ({}, [])
    if args.cuad_json:
        calibration, matched = cuad_calibration(args.cuad_json, args.jsonl, docs, lm)

    positions, audit_positions, withheld = {}, {}, {}
    for pid, c in lm.concepts.items():
        consumed = collections.Counter()
        for s in base:
            for lab in docs[s][1]:
                if pid in lm.concepts_of(lab):
                    consumed[" ".join(lab)] += 1
        sens = {}
        for k in SENSITIVITY_K:
            den = denominator(k)
            sens[f"K={k}"] = {"n": len(den),
                              "prevalence": round(sum(pid in concepts_of_doc[s] for s in den) / len(den), 4)}
        cal = calibration.get(pid)
        audit_positions[pid] = {"labels_consumed": consumed.most_common(25),
                                "distinct_labels_consumed": len(consumed),
                                "denominator_sensitivity": sens, "cuad_calibration": cal}
        caveat = ("DECLARED prevalence — a FLOOR. Counts contracts with a paragraph HEADED as this "
                  "provision; the same content under another heading, or in a paragraph whose "
                  "heading was not captured, does not count. A low figure does NOT show the "
                  "provision is uncommon.")
        if c["cuad_twin"]:
            if not cal or cal["gold_present"] < MIN_OVERLAP:
                withheld[pid] = (f"CUAD twin '{c['cuad_twin']}': only "
                                 f"{cal['gold_present'] if cal else 0} overlapping gold-present "
                                 f"documents (need {MIN_OVERLAP}) — floor gap not measurable")
                continue
            if cal["false_negative_share"] > GAP_SHIP_MAX:
                withheld[pid] = (f"CUAD twin '{c['cuad_twin']}': declared heading misses "
                                 f"{cal['false_negative_share']:.0%} of expert-labelled contracts "
                                 f"on {cal['gold_present']} overlapping documents (ship limit "
                                 f"{GAP_SHIP_MAX:.0%})")
                continue
            caveat += (f" Measured gap: on {cal['gold_present']} contracts that CUAD's experts "
                       f"labelled as having this provision, the declared heading missed "
                       f"{cal['false_negative_share']:.0%}.")
        strata = {}
        for name, sub in subsets.items():
            present = sum(pid in concepts_of_doc[s] for s in sub)
            lo, hi = wilson_ci(present, len(sub))
            strata[name] = {"n": len(sub), "present": present, "absent": len(sub) - present,
                            "prevalence": round(present / len(sub), 4) if sub else None,
                            "wilson95": [round(lo, 4), round(hi, 4)]}
        pos = {"corpus": CORPUS_ID, "kind": "presence", "short_description": c["desc"],
               "hypothesis": (f"The contract has a paragraph headed as: {c['desc'].split(' (')[0]} "
                              "(declared by its own heading)."),
               "caveat": caveat, "strata": strata}
        if c["twin_position"]:
            pos["see_also"] = c["twin_position"]
        if not args.no_exemplars:
            picked, used = [], set()
            order = ["commercial"] + [f for f in fam_names if f != "commercial"] + ["other"]
            pool = sorted(x for x in cands.get(pid, []) if docs[x[1]][0] >= MIN_PROVISIONS)
            for fam in order:
                for _, src, raw, text in pool:
                    if family[src] == fam and src not in used:
                        used.add(src)
                        picked.append({"text": text, "doc_id": src,
                                       "stratum": f"family-{fam}" if fam != "other" else "all",
                                       "heading": raw})
                        break
                if len(picked) == 3:
                    break
            if picked:
                pos["exemplars"] = picked
        positions[pid] = pos

    # family-classifier audit sample: deterministic, for the hand review recorded in the audit
    rng = random.Random(20261128)
    sample = rng.sample(sorted(base), 60)
    fam_sample = [{"source": s, "family": family[s], "n_provisions": docs[s][0],
                   "labels": sorted(" ".join(lab) for lab in docs[s][1])[:40]} for s in sample]
    comm = rng.sample(sorted(subsets["family-commercial"]), 30)
    comm_sample = [{"source": s, "n_provisions": docs[s][0],
                    "labels": sorted(" ".join(lab) for lab in docs[s][1])[:40]} for s in comm]
    unmatched = collections.Counter()
    for s in base:
        for lab in docs[s][1]:
            if not lm.concepts_of(lab):
                unmatched[" ".join(lab)] += 1

    fam_counts = collections.Counter(family[s] for s in base)
    strata_defs = {"all": (f"All {len(base)} contracts with at least {MIN_PROVISIONS} labelled "
                           f"provisions (of {n_raw} in the file) — every EX-10 family mixed")}
    for y in ("2016", "2017", "2018", "2019"):
        strata_defs[f"filed-{y}"] = f"Filed in {y} (filing year from the EDGAR path), n={len(subsets['filed-' + y])}"
    for name in fam_names:
        strata_defs[f"family-{name}"] = (f"Contract family '{name}', classified from the contract's "
                                         f"own heading signature, n={fam_counts[name]}")
    # hand review of the commercial-family sample (written into the audit file by a person);
    # it only counts while it describes the sample this label map produces
    review_note = ("The family-commercial stratum has NOT been hand-reviewed for the current "
                   "label map — treat its composition as unverified.")
    prev_review = None
    if args.audit and os.path.exists(args.audit):
        with open(args.audit) as f:
            prev_review = (json.load(f).get("family_audit_review") or {}).get("commercial")
    if prev_review and prev_review.get("sources") == [x["source"] for x in comm_sample]:
        review_note = (
            f"Hand review of the family-commercial stratum ({prev_review['date']}): "
            f"{prev_review['correct']} of {prev_review['reviewed']} sampled contracts were "
            "commercial agreements (licence, supply, distribution, services, collaboration); the "
            "rest were financing, securities or asset-purchase paper that carried commercial-"
            "sounding headings. The stratum is a commercial-leaning slice, not a clean one.")
    gap_note = None
    if calibration:
        n_pairs = next(iter(calibration.values()))["overlap_documents"]
        measured = {pid: c for pid, c in calibration.items() if c["gold_present"] >= MIN_OVERLAP}
        if measured:
            lo = min(measured.values(), key=lambda c: c["false_negative_share"])
            hi = max(measured.values(), key=lambda c: c["false_negative_share"])
            gap_note = (
                f"Measured floor gap: {n_pairs} CUAD contracts are also in this corpus. On those "
                f"documents the declared heading missed between {lo['false_negative_share']:.0%} "
                f"({lo['cuad_category']}) and {hi['false_negative_share']:.0%} "
                f"({hi['cuad_category']}) of the contracts CUAD's experts labelled as having the "
                "provision — smallest for boilerplate that is almost always headed, largest for "
                f"substantive clauses. No concept met the {GAP_SHIP_MAX:.0%} limit, so every "
                "concept CUAD also labels is withheld from this corpus (see the audit file); the "
                "positions shipped are ones CUAD does not label, whose gap could not be measured "
                "and should be assumed to be at least the boilerplate figure.")
        else:
            big = max(calibration.values(), key=lambda c: c["gold_present"])
            gap_note = (
                f"Floor gap NOT measured: only {n_pairs} CUAD contracts are also in this corpus "
                f"(same document, matched on at least {MATCH_COVERAGE:.0%} of the contract's own "
                f"provisions), and no concept has the {MIN_OVERLAP} expert-labelled contracts "
                f"needed to size the gap (the most is {big['gold_present']}, for "
                f"{big['cuad_category']}). Every concept CUAD also labels is therefore withheld "
                "from this corpus (see the audit file, which lists the pairs and the raw counts "
                "as a descriptive read only). For the positions shipped, which CUAD does not "
                "label, the size of the gap is unknown: treat each figure as a floor and nothing "
                "more.")
    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "LEDGAR",
            "measurement": "declared",
            "citation": ("Tuggener, D., von Däniken, P., Peetz, T. & Cieliebak, M., 'LEDGAR: A "
                          "Large-Scale Multi-label Corpus for Text Classification of Legal "
                          "Provisions in Contracts', LREC 2020"),
            "license": LICENSE,
            "n_documents": len(base), "n_documents_raw": n_raw, "n_provisions": n_prov,
            "min_provisions": MIN_PROVISIONS,
            "contract_type": "EDGAR EX-10 material-contract exhibits, 2016-2019 filings (mixed families)",
            "strata_definitions": strata_defs,
            "calibration_notes": [
                "DECLARED prevalence: a contract counts as carrying a provision when at least one of its paragraphs is HEADED with a label that rolls up to it. Content under other headings, un-headed paragraphs, and paragraphs whose heading is not underlined or bold inline do not count. Every figure is a FLOOR on presence — a high figure is informative, a low one is not.",
                "Population is every HTML EX-10 exhibit to a 10-K, 10-Q or 8-K: employment, equity-award, credit, lease, securities and commercial agreements together. For a commercial-contract question quote the family-commercial stratum, not 'all'.",
                f"Denominator is contracts with at least {MIN_PROVISIONS} labelled provisions ({len(base)} of {n_raw}); a contract that entered the corpus through a few captured headings is not a parsed contract. The audit file gives every figure at K=1, 5 and {MIN_PROVISIONS}.",
                "Built from the authors' pre-deduplication file. The widely used 'clean' LEDGAR file removes verbatim-repeated provisions corpus-wide, which strips boilerplate from every contract after the first and roughly halves boilerplate prevalence; do not compare these figures with ones computed on it.",
                "Family strata are classified from each contract's own heading signature (label map), hand-audited on a sample recorded in the audit file; 'other' contracts (no family signature) appear only in 'all'.",
                "Label-to-concept roll-up is a curated map over lemmatised heading text; the labels each position consumed are listed in the audit file.",
                "2016-2019 filings: not current practice, and filing year is not agreement year.",
                review_note,
            ] + ([gap_note] if gap_note else []),
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(args.out, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    if args.audit:
        prev = {}
        if os.path.exists(args.audit):
            with open(args.audit) as f:
                prev = json.load(f)
        audit = {
            "corpus": CORPUS_ID, "source_file": os.path.basename(args.jsonl),
            "observed": {"provisions": n_prov, "contracts": n_raw,
                         "contracts_in_denominator": len(base), "min_provisions": MIN_PROVISIONS},
            "family_counts": dict(fam_counts),
            "positions": audit_positions,
            "withheld_cuad_twins": withheld,
            "cuad_overlap_matches": [{"cuad_title": t, "ledgar_source": s, "provision_hits": c,
                                      "coverage": cov} for t, s, c, cov in matched],
            "unmatched_labels_top": unmatched.most_common(60),
            "family_audit_sample": fam_sample,
            "family_commercial_sample": comm_sample,
            # the hand review of the sample is written by a person and survives rebuilds
            "family_audit_review": prev.get("family_audit_review"),
        }
        with open(args.audit, "w") as f:
            json.dump(audit, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"Wrote {args.out}: {len(positions)} positions over {len(base)} contracts "
          f"({n_raw} in file, {n_prov} provisions); {len(withheld)} CUAD twins withheld")
    for pid, why in withheld.items():
        print(f"  withheld {pid}: {why}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label-map", default=os.path.join(ROOT, "data", "ledgar-label-map.yaml"))
    ap.add_argument("--audit")
    ap.add_argument("--cuad-json")
    ap.add_argument("--no-exemplars", action="store_true")
    build(ap.parse_args())
