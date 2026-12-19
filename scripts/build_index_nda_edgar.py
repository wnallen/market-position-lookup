#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Confidentiality agreements filed in tender offers since 2022, model-read and checked
against ContractNLI.

The agreements in data/edgar-nda-manifest.yaml (exhibits (d) and (e) of Schedule TO-T and
Schedule 14D-9) were read by a model under one fixed rubric (references/nda-reading-rubric.md):
ContractNLI's seventeen hypotheses, each answered Entailment, Contradiction or NotMentioned
with a verbatim quote behind every answer that is not NotMentioned, plus a few deal terms
ContractNLI does not label (standstill, employee non-solicit period, term). Fifty ContractNLI
documents were read blind in the same batches under the same rubric, so the reader's agreement
with ContractNLI's annotators can be published beside every figure.

  prepare   lays out a reading run: the manifest's confidentiality agreements and fifty
            ContractNLI documents, shuffled together under neutral file names, in batches.
  collect   one-off, after a reading run: takes the readers' JSON files, checks every quote
            against the text that was read, and writes the two committed readings files.
  build     from the committed files only (no network, no model): scores the calibration
            readings against ContractNLI's labels (data/nda-reader-audit.json) and writes
            index positions for the hypotheses that pass.

    python3 scripts/build_index_nda_edgar.py prepare --run <dir> --contract-nli <dir with train/dev/test.json>
    python3 scripts/build_index_nda_edgar.py collect --run <dir>
    python3 scripts/build_index_nda_edgar.py build [--into data/market-index.yaml]

Rules fixed before any reading was scored:
  * an Entailment or Contradiction whose quote is not found verbatim in the document is not
    counted either way (unclear_excluded), in the calibration and in the corpus alike;
  * a hypothesis is indexed only if the reader gave the same one of the three labels as
    ContractNLI's annotators on at least 90% of the calibration documents, and the annotators
    marked it Entailment or Contradiction in at least five of them;
  * only documents the reader itself calls a deal confidentiality agreement count;
  * the deal terms ContractNLI does not label have no expert check. They are indexed as
    quote-audited model extraction and say so.
"""
import argparse
import collections
import datetime
import json
import math
import os
import random
import re
import statistics
import sys
import textwrap

import yaml

from personal_data import names_a_person  # noqa: E402
import adjudicate_readers  # noqa: E402
import reader_error  # noqa: E402

CORPUS_ID = "edgar-nda-tender-2022"
PASS_AGREEMENT = 0.90
MIN_EXPERT_ADDRESSED = 5
MIN_STRATUM = 30
CLASS_FLOOR = adjudicate_readers.CLASS_FLOOR
SEED = 20261201
CALIBRATION = 50
BATCH = 13
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
LABELS = ("Entailment", "Contradiction", "NotMentioned")

# ContractNLI's hypotheses, verbatim, and the short names the contractnli-v1 positions use
HYPOTHESES = {
    "nda-1": ("Explicit identification", "All Confidential Information shall be expressly identified by the Disclosing Party."),
    "nda-2": ("Non-inclusion of non-technical information", "Confidential Information shall only include technical information."),
    "nda-3": ("Inclusion of verbally conveyed information", "Confidential Information may include verbally conveyed information."),
    "nda-4": ("Limited use", "Receiving Party shall not use any Confidential Information for any purpose other than the purposes stated in Agreement."),
    "nda-5": ("Sharing with employees", "Receiving Party may share some Confidential Information with some of Receiving Party's employees."),
    "nda-7": ("Sharing with third-parties", "Receiving Party may share some Confidential Information with some third-parties (including consultants, agents and professional advisors)."),
    "nda-8": ("Notice on compelled disclosure", "Receiving Party shall notify Disclosing Party in case Receiving Party is required by law, regulation or judicial process to disclose any Confidential Information."),
    "nda-10": ("Confidentiality of Agreement", "Receiving Party shall not disclose the fact that Agreement was agreed or negotiated."),
    "nda-11": ("No reverse engineering", "Receiving Party shall not reverse engineer any objects which embody Disclosing Party's Confidential Information."),
    "nda-12": ("Permissible development of similar information", "Receiving Party may independently develop information similar to Confidential Information."),
    "nda-13": ("Permissible acquirement of similar information", "Receiving Party may acquire information similar to Confidential Information from a third party."),
    "nda-15": ("No licensing", "Agreement shall not grant Receiving Party any right to Confidential Information."),
    "nda-16": ("Return of confidential information", "Receiving Party shall destroy or return some Confidential Information upon the termination of Agreement."),
    "nda-17": ("Permissible copy", "Receiving Party may create a copy of some Confidential Information in some circumstances."),
    "nda-18": ("No solicitation", "Receiving Party shall not solicit some of Disclosing Party's representatives."),
    "nda-19": ("Survival of obligations", "Some obligations of Agreement may survive termination of Agreement."),
    "nda-20": ("Permissible post-agreement possession", "Receiving Party may retain some Confidential Information even after the return or destruction of Confidential Information."),
}
# deal terms the rubric records that ContractNLI does not label: key -> (flag name in the reading)
TERMS = {"standstill": "present", "employee_non_solicit": "present", "term": "stated"}


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def _norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def contract_nli(path):
    docs = []
    for split in ("train", "dev", "test"):
        with open(os.path.join(path, split + ".json"), encoding="utf-8") as fh:
            for d in json.load(fh)["documents"]:
                docs.append(d | {"split": split})
    return docs


# ------------------------------------------------------------------------------------ prepare

def prepare(run, cnli_dir, cache):
    sys.path.insert(0, HERE)
    import edgar_client
    import harvest_edgar
    with open(os.path.join(DATA, "edgar-nda-manifest.yaml")) as fh:
        manifest = yaml.safe_load(fh)
    items = []
    for row in manifest["exhibits"]:
        if "duplicate_of" in row or row["family"] != "confidentiality-agreement":
            continue
        text = harvest_edgar.to_text(edgar_client.get(row["url"], cache))
        items.append({"src": "edgar", "key": row["id"], "words": len(text.split()), "text": text})
    # the calibration draw: ContractNLI's SEC-filed documents, the population nearest the corpus
    sec = sorted((d for d in contract_nli(cnli_dir) if d["document_type"] in ("sec-text", "sec-html")),
                 key=lambda d: d["id"])
    rng = random.Random(SEED)
    for d in rng.sample(sec, CALIBRATION):
        items.append({"src": "contractnli", "key": d["id"], "words": len(d["text"].split()),
                      "text": d["text"]})
    rng.shuffle(items)
    keymap = {}
    for i, it in enumerate(items):
        batch = f"b{i // BATCH + 1:02d}"
        name = f"doc_{i + 1:03d}"
        os.makedirs(os.path.join(run, batch, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, batch, "out"), exist_ok=True)
        # long paragraphs are wrapped so a reader's tool shows every line whole; quotes are
        # checked with white space collapsed, so wrapping cannot break a quote
        with open(os.path.join(run, batch, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in it["text"].split("\n")))
        keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": batch}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    n = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(n)} in {len(items) // BATCH + bool(len(items) % BATCH)} batches, "
          f"{sum(v['words'] for v in keymap.values())} words")


# ------------------------------------------------------------------------------------ collect

def _checked(raw, text):
    """Labels and term answers with every quote checked against the text that was read."""
    ntext = _norm(text)

    def found(q):
        return bool(q) and len(q) >= 20 and _norm(q) in ntext

    labels, quotes, bad = {}, {}, []
    for key in HYPOTHESES:
        s = (raw.get("statements") or {}).get(key) or {}
        lab = s.get("label")
        if lab == "NotMentioned":
            labels[key] = lab
        elif lab in LABELS and found(s.get("quote")):
            labels[key], quotes[key] = lab, re.sub(r"\s+", " ", s["quote"]).strip()
        else:
            labels[key] = None
            bad.append(key)
    terms = {}
    for key, flag in TERMS.items():
        t = raw.get(key) or {}
        if t.get(flag) is True:
            if found(t.get("quote")):
                m = t.get("months")
                terms[key] = {"present": True, "quote": re.sub(r"\s+", " ", t["quote"]).strip(),
                              "months": m if isinstance(m, (int, float)) and not isinstance(m, bool) else None}
            else:
                terms[key] = {"present": None}
                bad.append(key)
        elif t.get(flag) is False:
            terms[key] = {"present": False}
        else:
            terms[key] = {"present": None}
    gl = raw.get("governing_law")
    if gl and gl != "multiple" and not found(raw.get("governing_law_quote")):
        gl = None
    return labels, quotes, terms, gl, bad


def collect(run, cnli_dir):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    with open(os.path.join(DATA, "edgar-nda-manifest.yaml")) as fh:
        manifest = {r["id"]: r for r in yaml.safe_load(fh)["exhibits"]}
    gold = {d["id"]: d for d in contract_nli(cnli_dir)}
    edgar, calib, missing = [], [], []
    for name, meta in sorted(keymap.items()):
        path = os.path.join(run, meta["batch"], "out", name + ".json")
        if not os.path.exists(path):
            missing.append(name)
            continue
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            text = fh.read()
        labels, quotes, terms, gl, bad = _checked(raw, text)
        if meta["src"] == "contractnli":
            d = gold[meta["key"]]
            ann = d["annotation_sets"][0]["annotations"]
            calib.append({"doc_id": d["id"], "file_name": d["file_name"], "split": d["split"],
                          "document_type": d["document_type"],
                          "reader_document_type": raw.get("document_type"),
                          "labels": labels, "quotes_not_found": bad,
                          "expert": {k: ann[k]["choice"] for k in HYPOTHESES}})
        else:
            m = manifest[meta["key"]]
            edgar.append({"id": m["id"], "filer": m["filer"], "cik": m["cik"], "form": m["form"],
                          "filed": m["filed"], "exhibit": m["exhibit"], "url": m["url"],
                          "title": m["title"], "words": meta["words"],
                          "document_type": raw.get("document_type"), "mutuality": raw.get("mutuality"),
                          "party_a": raw.get("party_a"), "party_b": raw.get("party_b"),
                          "agreement_year": raw.get("agreement_year"), "governing_law": gl,
                          "labels": labels, "quotes": quotes, "terms": terms, "quotes_not_found": bad}
                         | ({"same_form_as": m["same_form_as"]} if "same_form_as" in m else {}))
    head = {"rubric": "references/nda-reading-rubric.md",
            "read": datetime.date.today().isoformat(),
            "reader": "a general-purpose model, one batch of documents per run, calibration documents "
                      "mixed in under neutral file names",
            "label_values": "Entailment or Contradiction, each with a quote found verbatim in the document; "
                            "NotMentioned; null = Entailment or Contradiction whose quote was not found, "
                            "so not counted"}
    edgar.sort(key=lambda r: (r["filed"], r["id"]))
    calib.sort(key=lambda r: r["doc_id"])
    with open(os.path.join(DATA, "edgar-nda-readings.yaml"), "w") as fh:
        yaml.safe_dump(head | {"agreements": len(edgar), "readings": edgar}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    with open(os.path.join(DATA, "nda-calibration-readings.yaml"), "w") as fh:
        yaml.safe_dump(head | {"source": f"ContractNLI (CC BY 4.0): {CALIBRATION} documents drawn at random "
                                         f"(seed {SEED}) from its 232 SEC-filed documents",
                               "documents": len(calib), "readings": calib}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    print(f"{len(edgar)} EDGAR and {len(calib)} calibration readings collected; missing: {missing}")

# -------------------------------------------------------------------------------------- build

# The two yes/no questions a three-label reading answers: is the hypothesis entailed, and is
# the topic addressed either way. Reader error is measured, and corrected, on each.
VIEWS = {"entailed": lambda label: label == "Entailment",
         "addressed": lambda label: label != "NotMentioned"}


def _views(pairs):
    """{view: confusion counts} for pairs of (reader label, reference label)."""
    return {v: reader_error.confusion([(is_(a), is_(g)) for a, g in pairs]) for v, is_ in VIEWS.items()}


def audit_of(calib, verdicts=None):
    """verdicts: {(doc_id, hypothesis): reader | expert | unclear} for every disagreement, or empty."""
    verdicts = verdicts or {}
    hyps = {}
    for key in HYPOTHESES:
        n = agree = unverified = addressed = 0
        confusion = collections.Counter()
        for r in calib:
            a, g = r["labels"][key], r["expert"][key]
            if a is None:
                unverified += 1
                continue
            n += 1
            agree += a == g
            addressed += g != "NotMentioned"
            if a != g:
                confusion[f"expert: {g} | reader: {a}"] += 1
        rate = agree / n if n else 0.0
        lo, hi = wilson_ci(agree, n)
        hyps[key] = {"hypothesis": HYPOTHESES[key][1], "compared": n, "agreement": round(rate, 4),
                     "agreement_wilson95": [round(lo, 4), round(hi, 4)],
                     "disagreements": dict(sorted(confusion.items())),
                     "expert_addressed_total": addressed, "quote_not_found": unverified,
                     "passed": bool(rate >= PASS_AGREEMENT and addressed >= MIN_EXPERT_ADDRESSED)}
        h = hyps[key]
        scored = [r for r in calib if r["labels"][key] is not None]
        expert = _views([(r["labels"][key], r["expert"][key]) for r in scored])
        h["confusion_on_expert_reference"] = expert
        h["on_expert_reference"] = {v: reader_error.rates(t) for v, t in expert.items()}
        if verdicts:
            # the adjudicated reference: the annotators' label, changed only where both
            # adjudicators gave the reader's answer
            ref = lambda r: (r["labels"][key] if verdicts.get((str(r["doc_id"]), key)) == "reader"
                             else r["expert"][key])
            vc = collections.Counter(verdicts[(str(r["doc_id"]), key)] for r in scored
                                     if r["labels"][key] != r["expert"][key])
            adj = _views([(r["labels"][key], ref(r)) for r in scored])
            h["adjudication"] = {"cells": sum(vc.values()), "for_reader": vc["reader"],
                                 "for_expert": vc["expert"], "unclear": vc["unclear"]}
            h["confusion_on_adjudicated_reference"] = adj
            h["on_adjudicated_reference"] = {v: reader_error.rates(t) for v, t in adj.items()}
            h["agreement_on_adjudicated_reference"] = round(
                sum(r["labels"][key] == ref(r) for r in scored) / n, 4) if n else None
            h["passed_agreement_rule"] = h["passed"]
            ok = all(x is not None and x >= CLASS_FLOOR for v in VIEWS
                     for x in (h["on_adjudicated_reference"][v]["sensitivity"],
                               h["on_adjudicated_reference"][v]["specificity"]))
            if h["passed"] and not ok:
                h["passed"] = False
                h["withheld_by_adjudication"] = (
                    f"a sensitivity or specificity on the adjudicated reference is below {CLASS_FLOOR}")
            elif not h["passed"]:
                # reported, never admitted: see scripts/adjudicate_readers.py
                h["would_pass_on_adjudicated_reference"] = bool(
                    h["agreement_on_adjudicated_reference"] >= PASS_AGREEMENT
                    and addressed >= MIN_EXPERT_ADDRESSED and ok)
    return {
        "what": "model reader compared with ContractNLI's annotators on calibration documents read blind "
                "in the same batches as the EDGAR agreements",
        "documents": len(calib),
        "pass_rule": (f"the same one of three labels as the annotators on at least {PASS_AGREEMENT:.0%} of the "
                      f"documents, and at least {MIN_EXPERT_ADDRESSED} documents the annotators marked Entailment "
                      "or Contradiction; both set before the readings were scored"),
        "limits": ["Fifty documents: each agreement rate carries the interval shown, roughly plus or minus 8 points near 90%.",
                   "ContractNLI's SEC-filed documents are older than the corpus and include employee and "
                   "commercial confidentiality agreements; the corpus is deal agreements only.",
                   ("A disagreement can be a reader error or an annotation the reader would dispute. Each was read "
                    "again by two model adjudicators working apart; they are models of the reader's family, not "
                    "experts, and their siding with the reader is weaker evidence than an expert's would be."
                    if verdicts else
                    "A disagreement can be a reader error or an annotation the reader would dispute. None was adjudicated."),
                   "Standstill, employee non-solicit period and term are not labelled by ContractNLI and are not covered by this check."],
        "reader_type_call_on_calibration": dict(collections.Counter(r["reader_document_type"] for r in calib)),
        "passed": sorted((k for k, v in hyps.items() if v["passed"]), key=lambda k: int(k[4:])),
        "failed": sorted((k for k, v in hyps.items() if not v["passed"]), key=lambda k: int(k[4:])),
        **({"adjudication": {
            "what": "every reader-annotator disagreement read again against ContractNLI's text by two "
                    "adjudicators working apart (data/reader-adjudication.yaml; rules in "
                    "scripts/adjudicate_readers.py)",
            "cells": len(verdicts), **{f"for_{k}" if k != "unclear" else k: collections.Counter(verdicts.values())[k]
                                       for k in ("reader", "expert", "unclear")},
            "gate": f"a hypothesis that passed stays only if sensitivity and specificity on the adjudicated "
                    f"reference are each at least {CLASS_FLOOR}, for 'entailed' and for 'addressed'; "
                    "adjudication admits nothing",
            "withheld": sorted(k for k, v in hyps.items() if v.get("withheld_by_adjudication")),
            "would_pass_but_not_admitted": sorted(k for k, v in hyps.items()
                                                  if v.get("would_pass_on_adjudicated_reference"))}}
           if verdicts else {}),
        "hypotheses": hyps,
    }


def _strata(deals):
    out = {"all": deals}
    for y in sorted({r["filed"][:4] for r in deals}):
        out[f"filed-{y}"] = [r for r in deals if r["filed"][:4] == y]
    for m in ("mutual", "one-way"):
        out[m] = [r for r in deals if r["mutuality"] == m]
    return {k: v for k, v in out.items() if k == "all" or len(v) >= MIN_STRATUM}


def _adjudicated_note(a):
    j = a.get("adjudication")
    if not j:
        return ""
    if not j["cells"]:
        return "There was no disagreement to adjudicate. "
    return (f"Two model adjudicators then read each of the {j['cells']} disagreements against ContractNLI's "
            f"text, apart: {j['for_reader']} for the reader, {j['for_expert']} for the annotators, "
            f"{j['unclear']} split (kept as the annotators'). They are models of the reader's own family, so "
            "their siding with it is weaker evidence than an expert's would be. READER-ADJUSTED beside the "
            "figure corrects for the reader's measured misses and false finds, with an interval wide enough "
            "to hold both views of who was right; it assumes the reader errs on these agreements as on "
            "ContractNLI's. ")


def _nli(rs, key, a=None):
    c = collections.Counter(r["labels"][key] for r in rs)
    e, x, s = c["Entailment"], c["Contradiction"], c["NotMentioned"]
    n = e + x + s
    le, he = wilson_ci(e, n)
    la, ha = wilson_ci(e + x, n)
    extra = {}
    if a and "confusion_on_adjudicated_reference" in a:
        for view, k in (("entailed", e), ("addressed", e + x)):
            env = reader_error.adjusted_envelope(k, n, a["confusion_on_expert_reference"][view],
                                                 a["confusion_on_adjudicated_reference"][view])
            if env:
                extra[f"reader_adjusted_{view}"] = {"estimate": env["estimate"], "interval95": env["interval95"]}
    return {"n": n, "entailed": e, "contradicted": x, "silent": s, "unclear_excluded": len(rs) - n,
            "prevalence_entailed": round(e / n, 4) if n else None,
            "wilson95_entailed": [round(le, 4), round(he, 4)],
            "prevalence_addressed": round((e + x) / n, 4) if n else None,
            "wilson95_addressed": [round(la, 4), round(ha, 4)], **extra}


def _presence(rs, term):
    yes = sum(1 for r in rs if r["terms"][term]["present"] is True)
    no = sum(1 for r in rs if r["terms"][term]["present"] is False)
    n = yes + no
    lo, hi = wilson_ci(yes, n)
    return {"n": n, "present": yes, "absent": no, "unclear_excluded": len(rs) - n,
            "prevalence": round(yes / n, 4) if n else None, "wilson95": [round(lo, 4), round(hi, 4)]}


def _distribution(rs, term):
    have = [r for r in rs if r["terms"][term]["present"] is True]
    vals = sorted(r["terms"][term]["months"] for r in have if r["terms"][term].get("months"))
    out = {"n_present": len(have), "n_parsed": len(vals),
           "coverage": round(len(vals) / len(have), 4) if have else 0.0, "unit": "months"}
    if vals:
        q = statistics.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0]] * 3
        top = [[v, k] for v, k in collections.Counter(vals).most_common(4) if k >= 2]
        out |= {"p25": q[0], "p50": q[1], "p75": q[2], "min": vals[0], "max": vals[-1], "top_values": top}
    return out


UNCHECKED = ("MODEL-EXTRACTED and quote-audited, NOT checked against expert labels: ContractNLI does not "
             "label this term, so there is no agreement rate to print. Every 'present' rests on a quote "
             "found verbatim in the filed agreement; the period is the reader's reading of that quote. ")
POPULATION = ("Agreements filed in tender offers: signed before a negotiated public-company acquisition, "
              "pharma-heavy, and a different population from ordinary commercial NDAs.")


def build_positions(deals, audit):
    strata = _strata(deals)
    positions = {}
    for key in audit["passed"]:
        short, hyp = HYPOTHESES[key]
        a = audit["hypotheses"][key]
        pos = {"corpus": CORPUS_ID, "kind": "presence-nli",
               "short_description": f"{short} (deal NDAs, 2022 onward)", "hypothesis": hyp,
               "strata": {s: _nli(rs, key, a) for s, rs in strata.items()},
               "caveat": (f"MODEL-READ. On {a['compared']} ContractNLI documents read blind under the same rubric "
                          f"the reader gave the annotators' label on {a['agreement']:.0%} "
                          f"(95% interval {a['agreement_wilson95'][0]:.0%}-{a['agreement_wilson95'][1]:.0%}). "
                          + _adjudicated_note(a) +
                          "The interval on the figure is sampling error only. " + POPULATION
                          + f" Compare with {key} (sec-filed stratum) for agreements collected by 2021."),
               "reader_check": {"agreement": a["agreement"], "compared": a["compared"],
                                "expert_addressed_total": a["expert_addressed_total"],
                                **({"adjudicated": {**{k: a["adjudication"][k] for k in
                                                       ("for_reader", "for_expert", "unclear")},
                                                    "agreement": a["agreement_on_adjudicated_reference"]}}
                                   if "adjudication" in a else {})},
               "see_also": key}
        exs, years = [], set()
        for r in sorted(deals, key=lambda r: (r["filed"], r["id"]), reverse=True):
            y = r["filed"][:4]
            if r["labels"][key] == "Entailment" and y not in years and len(exs) < 3 \
                    and not names_a_person(r["quotes"][key]):
                years.add(y)
                exs.append({"doc_id": r["id"], "stratum": f"filed-{y}", "filer": r["filer"],
                            "text": r["quotes"][key]})
        if exs:
            pos["exemplars"] = exs
        positions[f"edgar-{key}"] = pos
    for term, slug, short, hyp in (
            ("standstill", "edgar-nda-standstill", "Standstill (deal NDAs, 2022 onward)",
             "A party agrees, for a period, not to acquire the other's securities or make an unsolicited bid."),
            ("term", "edgar-nda-term-stated", "Stated end to the confidentiality obligations (deal NDAs, 2022 onward)",
             "The agreement fixes when the confidentiality obligations end, by a period or a date.")):
        pos = {"corpus": CORPUS_ID, "kind": "presence", "short_description": short, "hypothesis": hyp,
               "strata": {s: _presence(rs, term) for s, rs in strata.items()},
               "caveat": UNCHECKED + POPULATION}
        exs = [{"doc_id": r["id"], "stratum": f"filed-{r['filed'][:4]}", "filer": r["filer"],
                "text": r["terms"][term]["quote"]}
               for r in sorted(deals, key=lambda r: (r["filed"], r["id"]), reverse=True)
               if r["terms"][term]["present"] is True][:3]
        if exs:
            pos["exemplars"] = exs
        positions[slug] = pos
    for term, slug, short, src in (
            ("standstill", "edgar-nda-standstill-magnitude", "Standstill period (months)", "edgar-nda-standstill"),
            ("employee_non_solicit", "edgar-nda-employee-non-solicit-magnitude",
             "Employee non-solicit period (months)", None),
            ("term", "edgar-nda-term-magnitude", "Confidentiality term (months)", "edgar-nda-term-stated")):
        pos = {"corpus": CORPUS_ID, "kind": "distribution",
               "short_description": f"{short}, deal NDAs, 2022 onward",
               "hypothesis": f"Distribution of the {short.lower()} across deal NDAs that state one.",
               "strata": {s: _distribution(rs, term) for s, rs in strata.items()},
               "caveat": UNCHECKED + "Agreements with a redacted or open-ended period are present but not parsed. Periods run from the agreement date: where obligations survive for a period after the agreement expires, both are added. "
                         + POPULATION}
        if src:
            pos["source_presence_position"] = src
        else:
            pos["see_also"] = "edgar-nda-18"
        positions[slug] = pos
    law = _governing_law(strata)
    if law:
        positions["edgar-nda-governing-law"] = law
    return positions, strata


def _governing_law(strata):
    """The governing-law breakdown, indexed only while the reader's governing law passes its
    check against Kleister-NDA's human labels (data/nda-kleister-audit.json)."""
    path = os.path.join(DATA, "nda-kleister-audit.json")
    if not os.path.exists(path):
        return None
    with open(path) as fh:
        k = json.load(fh)
    a = k["fields"]["governing_law"]
    if not a["passes"]:
        return None

    def stratum(rs):
        named = [{"England": "England and Wales"}.get(r["governing_law"], r["governing_law"])
                 for r in rs if r["governing_law"] not in (None, "multiple")]
        return {"n": len(named), "counts": dict(sorted(collections.Counter(named).items())),
                "multiple_excluded": sum(1 for r in rs if r["governing_law"] == "multiple"),
                "none_or_quote_not_found": sum(1 for r in rs if r["governing_law"] is None)}
    return {"corpus": CORPUS_ID, "kind": "categorical",
            "short_description": "Governing law, jurisdiction breakdown (deal NDAs, 2022 onward)",
            "hypothesis": "The single state or country whose law governs the agreement. Denominator = agreements "
                          "that name exactly one; agreements naming more than one (multiple_excluded), and those "
                          "naming none or whose quote was not found (none_or_quote_not_found), are excluded and counted.",
            "strata": {s: stratum(rs) for s, rs in strata.items()},
            "caveat": (f"MODEL-READ. On {a['compared']} Kleister-NDA documents (EDGAR NDAs with human labels; "
                       "Stanislawek et al. 2021) read blind under the same rubric, the reader named the labelled "
                       f"jurisdiction on {a['agreement']:.0%} (95% interval {a['agreement_wilson95'][0]:.0%}-"
                       f"{a['agreement_wilson95'][1]:.0%}). Every jurisdiction rests on a quote found verbatim in "
                       "the filed agreement. The interval on a share is sampling error only. " + POPULATION
                       + " Targets of tender offers are mostly Delaware companies, which the breakdown reflects."),
            "reader_check": {"agreement": a["agreement"], "compared": a["compared"], "kind": "kleister-nda"},
            "see_also": "cuad-governing-law"}


def build(into):
    with open(os.path.join(DATA, "edgar-nda-readings.yaml")) as fh:
        readings = yaml.safe_load(fh)["readings"]
    with open(os.path.join(DATA, "nda-calibration-readings.yaml")) as fh:
        calib = yaml.safe_load(fh)["readings"]
    audit = audit_of(calib, adjudicate_readers.verdicts("nda"))
    deals = [r for r in readings if r["document_type"] == "deal-nda"]
    audit["corpus"] = {"exhibits_read": len(readings),
                       "by_reader_type": dict(collections.Counter(r["document_type"] for r in readings)),
                       "deal_ndas": len(deals),
                       "mutuality": dict(collections.Counter(r["mutuality"] for r in deals)),
                       "answers_quote_not_found": sum(len(r["quotes_not_found"]) for r in readings)}
    with open(os.path.join(DATA, "nda-reader-audit.json"), "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    positions, strata = build_positions(deals, audit)
    import build_index_nda_residuals as residuals
    rrd = residuals.load()
    if rrd:
        pos, check = residuals.position(rrd, strata, CORPUS_ID, POPULATION, wilson_ci, names_a_person)
        audit["residuals"] = {"what": "a second reading of the deal NDAs for residuals (" + residuals.RUBRIC + ")",
                              "rules": "fixed 2026-12-07 before reading; see the docstring of "
                                       "scripts/build_index_nda_residuals.py",
                              "agreements_read": len(rrd["readings"]),
                              "quotes_not_found": sum(1 for r in rrd["readings"]
                                                      if r["residuals"].get("quote_not_found")),
                              "second_reader": check, "indexed": pos is not None}
        if pos:
            positions["edgar-nda-residuals"] = pos
        with open(os.path.join(DATA, "nda-reader-audit.json"), "w") as fh:
            json.dump(audit, fh, indent=1)
            fh.write("\n")
    n = len(deals)
    with open(os.path.join(DATA, "edgar-nda-manifest.yaml")) as fh:
        manifest = yaml.safe_load(fh)
    corpus = {
        "name": "EDGAR tender-offer confidentiality agreements, 2022 onward",
        "measurement": "model-extracted",
        "citation": ("Confidentiality agreements filed as exhibits (d) and (e) to Schedule TO-T and Schedule "
                     f"14D-9 on SEC EDGAR, {manifest['filed_from']} to {manifest['filed_to']}; read under "
                     "references/nda-reading-rubric.md; reader checked against ContractNLI (Koreeda & Manning 2021)"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "confidentiality agreements signed before a public-company tender offer (deal NDAs)",
        "filed_from": manifest["filed_from"], "filed_to": manifest["filed_to"],
        "exhibits_read": len(readings),
        "hypotheses_passed": len(audit["passed"]), "hypotheses_failed": audit["failed"],
        "strata_definitions": {s: (f"All {n} deal confidentiality agreements" if s == "all" else
                                   f"Filed in {s[-4:]}, n={len(rs)}" if s.startswith("filed-") else
                                   f"{'Both parties' if s == 'mutual' else 'One party only'} under confidentiality "
                                   f"obligations, by the reader's call, n={len(rs)}")
                               for s, rs in strata.items()},
        "calibration_notes": [
            "MODEL-READ: a model read each agreement in full under a fixed rubric using ContractNLI's own "
            "hypotheses. Every Entailment or Contradiction rests on a quote found verbatim in the filed text. "
            "NotMentioned has no quote behind it and is the weaker call.",
            f"The same reader read {audit['documents']} ContractNLI documents blind. A hypothesis is in the index "
            f"only at {PASS_AGREEMENT:.0%} agreement with ContractNLI's annotators; withheld: "
            f"{', '.join(audit['failed']) or 'none'}. Fifty documents give each rate an interval of about 8 points either way.",
            "Standstill, employee non-solicit period and term are NOT labelled by ContractNLI. They are indexed "
            "as quote-audited extraction with no agreement rate, and each says so in its caveat.",
            "Governing law is not labelled by ContractNLI either; the reader's governing law was checked "
            "against Kleister-NDA's human labels on sixty documents read blind (data/nda-kleister-audit.json) "
            "and is indexed on the strength of that. The same check does not certify the term: Kleister-NDA "
            "labels the contract's length, the rubric the end of the confidentiality obligations.",
            "Population: the confidentiality agreement a bidder and a target signed before a tender offer, "
            "filed because the offer rules require it. Negotiated, public-company, M&A; SIC 2834 "
            "(pharmaceuticals) leads. It is not ordinary commercial NDA practice.",
            "The unit is an agreement. The same agreement filed by both sides is counted once; a target's "
            "agreements with different bidders are separate agreements. Amendments, clean-team agreements and "
            "documents the reader did not call a deal confidentiality agreement are left out.",
            "Year is the filing year of the tender-offer schedule; the agreement is usually signed months earlier.",
        ],
    }
    if rrd:
        r = audit["residuals"]["second_reader"]
        corpus["calibration_notes"].append(
            "Residuals is NOT labelled by ContractNLI. The deal NDAs were read a second time for it alone "
            f"({residuals.RUBRIC}); a reader of a different model read {r['compared']} of them again blind and "
            f"gave the same one of three labels on {r['agreement']:.0%}, which measures consistency, not accuracy. "
            + ("Indexed as edgar-nda-residuals." if audit["residuals"]["indexed"] else "Withheld: below 90%."))
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        # in place, so the corpus keeps its place in the index; a position no longer built is dropped
        merged = {k: positions.get(k, v) for k, v in index["positions"].items()
                  if v["corpus"] != CORPUS_ID or k in positions}
        merged.update({k: v for k, v in positions.items() if k not in merged})
        index["positions"] = merged
        index["corpora"][CORPUS_ID] = corpus
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(readings)} exhibits read; {n} deal NDAs; strata {{{', '.join(f'{k}: {len(v)}' for k, v in strata.items())}}}; "
          f"{len(positions)} positions; passed {audit['passed']}; failed {audit['failed']}")
    return deals, audit, positions


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--run", required=True)
    p.add_argument("--contract-nli", required=True)
    p.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--contract-nli", required=True)
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.contract_nli, args.cache)
    elif args.cmd == "collect":
        collect(args.run, args.contract_nli)
    else:
        build(args.into)


if __name__ == "__main__":
    main()
