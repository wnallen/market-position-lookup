#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Services and technology EX-10 agreements filed on EDGAR since 2022, model-read and checked
against CUAD.

Two search frames feed one corpus: exhibits that carry a data processing addendum or agreement
(data/edgar-dpa-manifest.yaml, read 2026-12-01) and exhibits found by the name of a technology
agreement (data/edgar-tech-manifest.yaml, read 2026-12-02). Every reading records its frame.

The agreements were read by a model under one fixed rubric
(references/ex10-reading-rubric.md): nineteen of CUAD's categories, each answered present or
absent with a verbatim quote behind every "present". In each reading run fifty CUAD contracts
(a fresh draw each time) were read blind in the same batches under the same rubric, so the
reader's agreement with CUAD's experts can be published beside every figure.

  prepare   one-off, before a reading run: lays the unread exhibits of a manifest and a fresh
            CUAD calibration draw out in batches under neutral file names.
  collect   one-off, after a reading run: takes the readers' JSON files, checks every quote
            against the text that was read, and adds them to the two committed readings files.
  build     from the committed files only (no network, no model): scores the calibration
            readings against CUAD's labels (data/ex10-reader-audit.json) and writes index
            positions for the fields that pass.

    python3 scripts/build_index_ex10_edgar.py prepare --run <dir> --frame tech --cuad-json CUADv1.json
    python3 scripts/build_index_ex10_edgar.py collect --run <dir with docs/ out/ keymap.json> --cuad-json CUADv1.json
    python3 scripts/build_index_ex10_edgar.py build [--into data/market-index.yaml]

Rules fixed before any reading was scored:
  * a "present" whose quote is not found verbatim in the document is not counted either way
    (unclear_excluded), in the calibration and in the corpus alike;
  * a field is indexed only if the reader agreed with CUAD's experts on at least 90% of the
    calibration contracts; the rate and both kinds of error print in the field's caveat
    (one further condition, added after scoring, only withholds: see MIN_EXPERT_YES);
  * with a second run (fixed 2026-12-02, before that run was read): the 90% rule applies to
    the calibration contracts of both draws together, and a field whose second draw alone
    falls under 85% is withheld whatever the pooled rate, because that would mean the second
    run's readers read differently. A field the first run passed can therefore be withdrawn
    and one it withheld can pass; the rate of each draw is published;
  * the unit is a commercial relationship: exhibits between the same two parties are one
    observation (a term is present if any of them has it), and an order form or statement of
    work filed without its governing terms is left out;
  * only services and technology agreements count, by the reader's own type call.
"""
import argparse
import collections
import datetime
import json
import math
import os
import random
import re
import sys
import textwrap

import yaml

from personal_data import names_a_person  # noqa: E402
import adjudicate_readers  # noqa: E402
import edgar_covariates  # noqa: E402
import reader_error  # noqa: E402

CORPUS_ID = "edgar-ex10-2022"       # "edgar-ex10-dpa-2022" until the second frame was added
FRAMES = {"dpa": "found by a data-processing-addendum search",
          "tech": "found by the name of a technology agreement",
          "tech2": "found by wider technology-agreement wording"}
DRAW_SEEDS = {1: 20261201, 2: 20261202}
CALIBRATION = 50
CUAD_TITLES = r"service|outsourc|maintenance|support|hosting|software|development"
# title families read in a frame: what the title screen calls services and software, and
# what it cannot place (the reader's own type call decides what counts)
READ_FAMILIES = ("services-and-software", "other", "untitled")
BATCH_DOCS, BATCH_WORDS = 3, 26000
MAX_WORDS = 45000       # a longer exhibit cannot be read in full by one reader and is left unread
PASS_AGREEMENT = 0.90
DRAW_FLOOR = 0.85       # a later draw alone below this withholds the field: see audit_of
MIN_EXPERT_YES = 5      # added after scoring, and only withholds: see audit_of
MIN_STRATUM = 30
CLASS_FLOOR = adjudicate_readers.CLASS_FLOOR   # sensitivity and specificity after adjudication
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")

# rubric key -> (CUAD category, CUAD twin position or None, short description, hypothesis)
FIELDS = {
    "cap_on_liability": ("Cap On Liability", "cuad-cap-on-liability", "Cap on liability",
                         "The agreement limits a party's liability: a monetary cap, a time limit on claims, or (as CUAD's annotators also counted) an exclusion of consequential damages."),
    "uncapped_liability": ("Uncapped Liability", "cuad-uncapped-liability", "Uncapped liability for some breaches",
                           "A party's liability is uncapped, generally or for named breaches such as IP infringement or confidentiality."),
    "audit_rights": ("Audit Rights", "cuad-audit-rights", "Audit rights",
                     "A party may audit the other's books, records or premises for compliance."),
    "anti_assignment": ("Anti-Assignment", "cuad-anti-assignment", "Anti-assignment",
                        "Consent or notice is required to assign the agreement."),
    "change_of_control": ("Change Of Control", "cuad-change-of-control", "Change-of-control clause",
                          "A change of control of a party gives the other a termination right or needs its consent or notice."),
    "termination_for_convenience": ("Termination For Convenience", "cuad-termination-for-convenience",
                                    "Termination for convenience",
                                    "A party may terminate without cause on notice."),
    "renewal_term": ("Renewal Term", "cuad-renewal-term", "Renewal or extension term",
                     "The agreement provides for renewal or extension after the initial term."),
    "insurance": ("Insurance", "cuad-insurance", "Insurance requirement",
                  "A party must maintain insurance for the other's benefit."),
    "exclusivity": ("Exclusivity", "cuad-exclusivity", "Exclusivity",
                    "The agreement contains an exclusive-dealing commitment."),
    "non_compete": ("Non-Compete", "cuad-non-compete", "Non-compete",
                    "A party is restricted from competing or from operating in a field or territory."),
    "no_solicit_of_employees": ("No-Solicit Of Employees", "cuad-no-solicit-of-employees",
                                "No-solicit of employees",
                                "A party may not solicit or hire the other's employees or contractors."),
    "most_favored_nation": ("Most Favored Nation", "cuad-most-favored-nation", "Most-favoured-nation clause",
                            "The buyer is entitled to better terms given to a third party."),
    "liquidated_damages": ("Liquidated Damages", "cuad-liquidated-damages", "Liquidated damages or termination fee",
                           "The agreement awards liquidated damages for breach or a fee on termination."),
    "minimum_commitment": ("Minimum Commitment", "cuad-minimum-commitment", "Minimum commitment",
                           "A party must buy a minimum amount or volume."),
    "ip_ownership_assignment": ("Ip Ownership Assignment", "cuad-ip-ownership-assignment", "IP ownership assignment",
                                "Intellectual property created by one party becomes the other's property."),
    "post_termination_services": ("Post-Termination Services", "cuad-post-termination-services",
                                  "Post-termination obligations",
                                  "A party has obligations after termination, such as transition, wind-down or transfer."),
    "warranty_duration": ("Warranty Duration", "cuad-warranty-duration", "Stated warranty duration",
                          "The agreement states a duration for a warranty against defects or errors."),
    "source_code_escrow": ("Source Code Escrow", "cuad-source-code-escrow", "Source-code escrow",
                           "A party must deposit source code in escrow for release on stated events."),
    "price_restrictions": ("Price Restrictions", "cuad-price-restrictions", "Price restrictions",
                           "A party's ability to raise or reduce prices is restricted."),
}
SERVICE_TYPES = ("technology", "other-services")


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
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


# ------------------------------------------------------------------------------------ collect

def _answers(raw, text):
    """{field: True | False | None}, quotes, and how many quotes failed the check."""
    ntext = _norm(text)
    out, quotes, bad = {}, {}, []
    for key in FIELDS:
        f = (raw.get("fields") or {}).get(key) or {}
        if f.get("present") is True:
            q = f.get("quote") or ""
            if len(q) >= 20 and _norm(q) in ntext:
                out[key], quotes[key] = True, re.sub(r"\s+", " ", q).strip()
            else:
                out[key] = None
                bad.append(key)
        elif f.get("present") is False:
            out[key] = False
        else:
            out[key] = None
    return out, quotes, bad


def prepare(run, frame, cuad_json, cache, draw, calibration=CALIBRATION):
    """Lay out one reading run: unread exhibits of a frame plus a fresh calibration draw."""
    sys.path.insert(0, HERE)
    import edgar_client
    import harvest_edgar
    with open(os.path.join(DATA, f"edgar-{frame}-manifest.yaml")) as fh:
        manifest = yaml.safe_load(fh)["exhibits"]
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml")) as fh:
        done = {r["id"] for r in yaml.safe_load(fh)["readings"]}
    with open(os.path.join(DATA, "ex10-calibration-readings.yaml")) as fh:
        used = {r["title"] for r in yaml.safe_load(fh)["readings"]}
    items, too_long = [], []
    for row in manifest:
        if any(k in row for k in ("duplicate_of", "same_form_as", "in_manifest")) \
                or row["family"] not in READ_FAMILIES or row["id"] in done:
            continue
        text = harvest_edgar.to_text(edgar_client.get(row["url"], cache))
        if len(text.split()) > MAX_WORDS:
            too_long.append(row["id"])
            continue
        items.append({"src": "edgar", "key": row["id"], "words": len(text.split()), "text": text})
    with open(cuad_json) as fh:
        cuad = sorted((d for d in json.load(fh)["data"]
                       if re.search(CUAD_TITLES, d["title"], re.I) and d["title"] not in used),
                      key=lambda d: d["title"])
    rng = random.Random(DRAW_SEEDS[draw])
    for d in rng.sample(cuad, calibration):
        text = d["paragraphs"][0]["context"]
        items.append({"src": "cuad", "key": d["title"], "words": len(text.split()), "text": text})
    rng.shuffle(items)
    keymap, batch, load = {}, 1, [0, 0]
    for i, it in enumerate(items):
        if load[0] and (load[0] >= BATCH_DOCS or load[1] + it["words"] > BATCH_WORDS):
            batch, load = batch + 1, [0, 0]
        load = [load[0] + 1, load[1] + it["words"]]
        b, name = f"b{batch:03d}", f"doc_{i + 1:03d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        # long paragraphs are wrapped so a reader's tool shows every line whole; quotes are
        # checked with white space collapsed, so wrapping cannot break a quote
        with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in it["text"].split("\n")))
        keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b,
                        "frame": frame, "draw": draw}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    with open(os.path.join(run, "too_long.json"), "w") as fh:
        json.dump(too_long, fh, indent=1)
    print(f"{len(too_long)} exhibits over {MAX_WORDS} words left unread")
    n = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(n)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words")


def collect(run, cuad_json):
    """Add one run's readings to the committed files (a re-collected document replaces itself)."""
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    with open(cuad_json) as fh:
        cuad = {d["title"]: d for d in json.load(fh)["data"]}
    manifests = {}
    for frame in FRAMES:
        path = os.path.join(DATA, f"edgar-{frame}-manifest.yaml")
        if os.path.exists(path):
            with open(path) as fh:
                manifests[frame] = {r["id"]: r for r in yaml.safe_load(fh)["exhibits"]}
    edgar, calib, missing = [], [], []
    today = datetime.date.today().isoformat()
    # which model read each batch, noted by whoever dispatched the run
    models = {}
    if os.path.exists(os.path.join(run, "models.json")):
        with open(os.path.join(run, "models.json")) as fh:
            models = json.load(fh)
    for name, meta in sorted(keymap.items()):
        sub = os.path.join(run, meta["batch"]) if "batch" in meta else run
        path = os.path.join(sub, "out", name + ".json")
        if not os.path.exists(path):
            missing.append(name)
            continue
        try:
            with open(path) as fh:
                raw = json.load(fh)
        except ValueError:
            missing.append(name)
            continue
        with open(os.path.join(sub, "docs", name + ".txt")) as fh:
            text = fh.read()
        answers, quotes, bad = _answers(raw, text)
        gl = raw.get("governing_law")
        if gl and gl != "multiple" and _norm(raw.get("governing_law_quote") or "\0") not in _norm(text):
            gl = None
        if meta["src"] == "cuad":
            qas = {qa["id"].split("__")[-1]: qa["answers"] for qa in cuad[meta["key"]]["paragraphs"][0]["qas"]}
            calib.append({"title": meta["key"], "draw": meta.get("draw", 1),
                          "reader_model": models.get(meta.get("batch")), "answers": answers,
                          "quotes_not_found": bad,
                          "expert": {k: bool(qas[v[0]]) for k, v in FIELDS.items()},
                          "governing_law": gl,
                          "expert_governing_law": [a["text"] for a in qas["Governing Law"]]})
        else:
            frame = meta.get("frame", "dpa")
            m = manifests[frame][meta["key"]]
            edgar.append({"id": m["id"], "frame": frame, "read": today,
                          "reader_model": models.get(meta.get("batch")),
                          "filer": m["filer"], "cik": m["cik"], "filed": m["filed"],
                          "exhibit": m["exhibit"], "url": m["url"], "title": m["title"],
                          "title_family": m["family"], "words": meta["words"],
                          "agreement_type": raw.get("agreement_type"), "scope": raw.get("scope"),
                          "supplier": raw.get("supplier"), "customer": raw.get("customer"),
                          "agreement_year": raw.get("agreement_year"), "governing_law": gl,
                          "answers": answers, "quotes": quotes, "quotes_not_found": bad})
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml")) as fh:
        old = yaml.safe_load(fh)["readings"]
    with open(os.path.join(DATA, "ex10-calibration-readings.yaml")) as fh:
        old_calib = yaml.safe_load(fh)["readings"]
    new_ids, new_titles = {r["id"] for r in edgar}, {r["title"] for r in calib}
    edgar = [r for r in old if r["id"] not in new_ids] + edgar
    calib = [r for r in old_calib if r["title"] not in new_titles] + calib
    head = {"rubric": "references/ex10-reading-rubric.md",
            "read": "2026-12-01 (frame dpa, calibration draw 1) and 2026-12-02 on (frame tech, draw 2); "
                    "each reading carries its own date",
            "reader": "a general-purpose model, one batch of documents per run, calibration contracts "
                      "mixed in under neutral file names",
            "answer_values": "true = present, with a quote found verbatim in the document; false = absent; "
                             "null = marked present but the quote was not found, so not counted",
            "frames": FRAMES}
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml"), "w") as fh:
        yaml.safe_dump(head | {"agreements": len(edgar), "readings": edgar}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    with open(os.path.join(DATA, "ex10-calibration-readings.yaml"), "w") as fh:
        yaml.safe_dump(head | {"source": f"CUAD v1 (CC BY 4.0): {CALIBRATION} contracts for each reading run, drawn "
                                         f"at random (seeds {DRAW_SEEDS[1]} and {DRAW_SEEDS[2]}; the second draw "
                                         "from those the first left) from contracts whose title names services, "
                                         "outsourcing, maintenance, support, hosting, software or development",
                               "contracts": len(calib), "readings": calib}, fh, sort_keys=False,
                      width=110, allow_unicode=True)
    print(f"{len(new_ids)} EDGAR and {len(new_titles)} calibration readings collected "
          f"({len(edgar)} and {len(calib)} on file); missing: {missing}")


# -------------------------------------------------------------------------------------- build

def _tally(calib, key):
    t = collections.Counter()
    for r in calib:
        a, g = r["answers"][key], r["expert"][key]
        if a is None:
            t["unverified"] += 1
        else:
            t[("T" if a == g else "F") + ("P" if a else "N")] += 1
    n = t["TP"] + t["TN"] + t["FP"] + t["FN"]
    return t, n, ((t["TP"] + t["TN"]) / n if n else 0.0)


def _counts(r):
    """reader_error's confusion counts back from a published rates block."""
    return {"tp": r["found"], "fn": r["missed"], "tn": r["left"], "fp": r["false_finds"]}


def audit_of(calib, verdicts=None):
    """verdicts: {(title, field): reader | expert | unclear} for every disagreement, or empty."""
    verdicts = verdicts or {}
    draws = sorted({r.get("draw", 1) for r in calib})
    fields = {}
    for key in FIELDS:
        t, n, agree = _tally(calib, key)
        lo, hi = wilson_ci(t["TP"] + t["TN"], n)
        by_draw = {}
        for d in draws:
            _, dn, dagree = _tally([r for r in calib if r.get("draw", 1) == d], key)
            by_draw[str(d)] = {"compared": dn, "agreement": round(dagree, 4)}
        later_ok = all(by_draw[str(d)]["agreement"] >= DRAW_FLOOR for d in draws if d > 1)
        fields[key] = {"cuad_category": FIELDS[key][0], "compared": n, "agreement": round(agree, 4),
                       "agreement_wilson95": [round(lo, 4), round(hi, 4)],
                       "by_draw": by_draw,
                       "reader_yes_expert_yes": t["TP"], "reader_no_expert_no": t["TN"],
                       "reader_yes_expert_no": t["FP"], "reader_no_expert_yes": t["FN"],
                       "expert_yes_total": t["TP"] + t["FN"],
                       "quote_not_found": t["unverified"],
                       # where the experts marked the term in fewer than five contracts, agreement is
                       # mostly agreement that it is absent and cannot show the reader finds it
                       "passed": bool(agree >= PASS_AGREEMENT and t["TP"] + t["FN"] >= MIN_EXPERT_YES
                                      and later_ok)}
        f = fields[key]
        f["on_expert_reference"] = reader_error.rates(reader_error.confusion(
            (r["answers"][key], r["expert"][key]) for r in calib))
        if verdicts:
            # the adjudicated reference: the experts' label, changed only where both
            # adjudicators gave the reader's answer
            cells = [(r, verdicts[(r["title"], key)]) for r in calib
                     if r["answers"][key] is not None and r["answers"][key] != r["expert"][key]]
            ref = lambda r: (r["answers"][key] if r["answers"][key] is not None
                             and r["answers"][key] != r["expert"][key]
                             and verdicts[(r["title"], key)] == "reader" else r["expert"][key])
            adj = reader_error.rates(reader_error.confusion((r["answers"][key], ref(r)) for r in calib))
            vc = collections.Counter(v for _, v in cells)
            f["adjudication"] = {"cells": len(cells), "for_reader": vc["reader"], "for_expert": vc["expert"],
                                 "unclear": vc["unclear"]}
            f["on_adjudicated_reference"] = adj
            f["agreement_on_adjudicated_reference"] = round((adj["found"] + adj["left"]) / n, 4) if n else None
            classes_ok = all(adj[k] is not None and adj[k] >= CLASS_FLOOR for k in ("sensitivity", "specificity"))
            f["passed_agreement_rule"] = f["passed"]
            if f["passed"] and not classes_ok:
                f["passed"] = False
                f["withheld_by_adjudication"] = (
                    f"sensitivity {adj['sensitivity']} or specificity {adj['specificity']} below {CLASS_FLOOR}")
            if not f["passed_agreement_rule"]:
                # reported, never admitted: see scripts/adjudicate_readers.py
                f["would_pass_on_adjudicated_reference"] = bool(
                    f["agreement_on_adjudicated_reference"] >= PASS_AGREEMENT
                    and adj["reference_yes"] >= MIN_EXPERT_YES and classes_ok)
    gl = collections.Counter()
    for r in calib:
        spans = " ".join(r["expert_governing_law"]).lower()
        if r["governing_law"] in (None, "multiple"):
            gl["both none" if not spans else "reader none or multiple, expert named"] += 1
        else:
            gl["same" if r["governing_law"].lower().replace(" and ", " ") .split(" ")[0] in spans else
               ("reader named, expert none" if not spans else "different")] += 1
    yes = sum(1 for r in calib for k in FIELDS if r["answers"][k] is not None and (r["answers"][k] or False))
    bad = sum(len(r["quotes_not_found"]) for r in calib)
    half = round(100 * 1.96 * math.sqrt(0.9 * 0.1 / max(1, len(calib))))
    vall = collections.Counter(verdicts.values())
    return {
        "what": "model reader compared with CUAD expert labels on calibration contracts read blind "
                "in the same batches as the EDGAR agreements",
        **({"adjudication": {
            "what": "every reader-expert disagreement read again against CUAD's text by two adjudicators "
                    "working apart (data/reader-adjudication.yaml; rules in scripts/adjudicate_readers.py)",
            "cells": len(verdicts), "for_reader": vall["reader"], "for_expert": vall["expert"],
            "unclear": vall["unclear"],
            "gate": f"a field that passed stays only if sensitivity and specificity on the adjudicated "
                    f"reference are each at least {CLASS_FLOOR}; adjudication admits nothing",
            "withheld": sorted(k for k, v in fields.items() if v.get("withheld_by_adjudication")),
            "would_pass_but_not_admitted": sorted(k for k, v in fields.items()
                                                  if v.get("would_pass_on_adjudicated_reference"))}}
           if verdicts else {}),
        "contracts": len(calib),
        "draws": {str(d): sum(1 for r in calib if r.get("draw", 1) == d) for d in draws},
        "pass_rule": (f"agreement of at least {PASS_AGREEMENT} over the calibration contracts of every draw "
                      "together, set before the first readings were scored; at least "
                      f"{MIN_EXPERT_YES} contracts in which CUAD's experts marked the term, a condition added "
                      "after the first scoring because agreement on a term that rare is agreement about "
                      f"absence; and, set before the second run was read, at least {DRAW_FLOOR} on a later "
                      "draw taken alone. The last two can only withhold a field"),
        "limits": [f"{len(calib)} contracts: each agreement rate carries the interval shown, roughly plus or "
                   f"minus {half} points near 90%.",
                   "CUAD's contracts are older than the corpus and were labelled span by span; a 'reader yes, "
                   "expert no' can be a reader error or a clause the annotators did not mark. "
                   + ("Each was read again by two model adjudicators (see adjudication); they are not experts, "
                      "and a cell they split on keeps CUAD's label." if verdicts else "Neither was adjudicated."),
                   "The calibration draws are from services, software and support titles, the nearest CUAD has to the corpus."],
        "quotes": {"present_answers_with_quote_found": yes, "present_answers_quote_not_found": bad},
        "governing_law": dict(gl),
        "passed": sorted(k for k, v in fields.items() if v["passed"]),
        "failed": sorted(k for k, v in fields.items() if not v["passed"]),
        "fields": fields,
    }


def _party(s):
    s = re.sub(r"[^a-z0-9 ]", "", (s or "").lower())
    s = re.sub(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|plc|lp|gmbh|sa|ab|the|holdings?)\b", "", s)
    return "".join(s.split())[:14]


def relationships(readings):
    """Group exhibits into commercial relationships and keep those with governing terms."""
    groups = collections.defaultdict(list)
    for r in readings:
        if r["agreement_type"] not in SERVICE_TYPES:
            continue
        pair = frozenset((_party(r["supplier"]), _party(r["customer"])))
        # two named parties identify the relationship whoever filed it (each side may file its
        # own copy); where a name is missing or redacted the filer keeps exhibits apart
        groups[(None if len(pair) == 2 and "" not in pair else r["cik"], pair)].append(r)
    units = []
    for (_cik, _pair), rs in sorted(groups.items(), key=lambda kv: min(r["filed"] for r in kv[1])):
        if not any(r["scope"] == "full-agreement" for r in rs):
            continue
        rs = sorted(rs, key=lambda r: (r["scope"] != "full-agreement", r["filed"]))
        lead = rs[0]
        answers, quotes = {}, {}
        for key in FIELDS:
            vals = [r["answers"][key] for r in rs]
            answers[key] = True if True in vals else (None if None in vals else False)
            for r in rs:
                if r["answers"][key] is True:
                    quotes[key] = {"doc_id": r["id"], "text": r["quotes"][key]}
                    break
        types = {r["agreement_type"] for r in rs}
        units.append({"lead": lead["id"], "exhibits": [r["id"] for r in rs], "filer": lead["filer"],
                      "supplier": lead["supplier"], "customer": lead["customer"],
                      "filed": min(r["filed"] for r in rs),
                      "type": "technology" if "technology" in types else "other-services",
                      "frame": "dpa" if any(r.get("frame", "dpa") == "dpa" for r in rs) else "title",
                      "governing_law": next((r["governing_law"] for r in rs if r["governing_law"]), None),
                      "signed_year": signed_year(rs),
                      "answers": answers, "quotes": quotes})
    return units


# "2022 onward" is the FILING window. An exhibit filed since 2022 may have been signed long before
# (filed late, refiled with a later report, or amended), so the signing year is a stratum.
SIGNED_CUT = 2022
SIGNED_STRATA = ("signed-2022-plus", "signed-pre-2022")


def signed_year(rs):
    """The year the governing terms were signed: the lead exhibit's (full agreements first, then
    the earliest filed), else the earliest year any exhibit of the relationship states."""
    years = [r.get("agreement_year") for r in rs]
    return years[0] or min((y for y in years if y), default=None)


def signed_strata(recs):
    return {"signed-2022-plus": [r for r in recs if (r.get("signed_year") or 0) >= SIGNED_CUT],
            "signed-pre-2022": [r for r in recs if r.get("signed_year") and r["signed_year"] < SIGNED_CUT]}


def signed_definitions(recs, unit="relationships"):
    st = signed_strata(recs)
    undated = len(recs) - len(st["signed-2022-plus"]) - len(st["signed-pre-2022"])
    tail = f"; {undated} with no stated year appear in neither" if undated else ""
    return {"signed-2022-plus": f"Agreement dated {SIGNED_CUT} or later (the year the agreement states), "
                                f"n={len(st['signed-2022-plus'])}{tail}",
            "signed-pre-2022": f"Agreement dated before {SIGNED_CUT} and filed since, n={len(st['signed-pre-2022'])}{tail}"}


def signed_note(recs, unit="relationships"):
    st = signed_strata(recs)
    post, pre = len(st["signed-2022-plus"]), len(st["signed-pre-2022"])
    years = sorted(r["signed_year"] for r in st["signed-pre-2022"])
    return (f"'2022 onward' is when the exhibit was FILED, not when the agreement was signed. Of {len(recs)} "
            f"{unit}, {post} are dated {SIGNED_CUT} or later, {pre} earlier "
            f"({pre / (post + pre):.0%} of the dated ones; earliest {years[0]}, "
            f"{sum(1 for y in years if y < 2020)} before 2020) and {len(recs) - post - pre} state no year. "
            "The strata signed-2022-plus and signed-pre-2022 split every figure by that year; quote "
            "signed-2022-plus when the claim is about recent drafting, and read a pre-2022 figure as older "
            "paper still in force, not as today's practice.")


# What every position of the filed-agreement lenses is also split by: the year signed (above),
# the side that filed, and whether the filer omitted terms (scripts/edgar_covariates.py).
def sample_strata(recs):
    return {**signed_strata(recs), **edgar_covariates.strata(recs)}


def sample_definitions(recs, roles=("customer", "supplier")):
    return {**signed_definitions(recs), **edgar_covariates.definitions(recs, roles)}


def sample_notes(recs, unit="relationships", roles=("customer", "supplier")):
    return [signed_note(recs, unit), *edgar_covariates.notes(recs, unit, roles)]


def _adjudicated_note(a):
    if "adjudication" not in a:
        return ""
    j, r, e = a["adjudication"], a["on_adjudicated_reference"], a["on_expert_reference"]
    return (f"Two model adjudicators then read each of those {j['cells']} against CUAD's text, apart: "
            f"{j['for_reader']} for the reader, {j['for_expert']} for the experts, {j['unclear']} split (kept as "
            "the experts'). They are models of the reader's own family, so their siding with it is weaker "
            "evidence than an expert's would be. READER-ADJUSTED beside the figure corrects for the "
            f"reader's misses and false finds, with an interval wide enough to hold both views of who was "
            f"right (sensitivity {e['sensitivity']:.0%} by the experts' labels, {r['sensitivity']:.0%} after "
            f"adjudication; specificity {e['specificity']:.0%} and {r['specificity']:.0%}); it assumes the "
            "reader errs on these agreements as on CUAD's. ")


def build_positions(units, audit):
    strata = {"all": units, "technology": [u for u in units if u["type"] == "technology"],
              "other-services": [u for u in units if u["type"] == "other-services"]}
    if any(u["frame"] == "title" for u in units):
        strata["found-by-dpa"] = [u for u in units if u["frame"] == "dpa"]
        strata["found-by-title"] = [u for u in units if u["frame"] == "title"]
    strata.update(sample_strata(units))
    positions = {}
    for key in audit["passed"]:
        cat, twin, short, hyp = FIELDS[key]
        a = audit["fields"][key]
        per = {}
        for s, us in strata.items():
            yes = sum(1 for u in us if u["answers"][key] is True)
            no = sum(1 for u in us if u["answers"][key] is False)
            n = yes + no
            lo, hi = wilson_ci(yes, n)
            per[s] = {"n": n, "present": yes, "absent": no, "unclear_excluded": len(us) - n,
                      "prevalence": round(yes / n, 4) if n else None,
                      "wilson95": [round(lo, 4), round(hi, 4)]}
            if "on_adjudicated_reference" in a and n:
                ra = reader_error.adjusted_envelope(yes, n, _counts(a["on_expert_reference"]),
                                                    _counts(a["on_adjudicated_reference"]))
                if ra:
                    per[s]["reader_adjusted"] = {"estimate": ra["estimate"], "interval95": ra["interval95"]}
        pos = {"corpus": CORPUS_ID, "kind": "presence",
               "short_description": f"{short} (negotiated agreements, filed 2022 onward)", "hypothesis": hyp,
               "strata": per,
               "caveat": (f"MODEL-READ. On {a['compared']} CUAD contracts read blind under the same rubric the "
                          f"reader agreed with CUAD's experts on {a['agreement']:.0%} "
                          f"(95% interval {a['agreement_wilson95'][0]:.0%}-{a['agreement_wilson95'][1]:.0%}): "
                          f"{a['reader_yes_expert_no']} reader-yes/expert-no, {a['reader_no_expert_yes']} "
                          "reader-no/expert-yes. " + _adjudicated_note(a) +
                          "The interval on the figure is sampling error only. Agreements "
                          "a public company filed as material, found by a data-processing-addendum search or by "
                          "the name of a technology agreement: not a sample of all negotiated paper."),
               "reader_check": {"agreement": a["agreement"], "compared": a["compared"],
                                "false_yes": a["reader_yes_expert_no"], "false_no": a["reader_no_expert_yes"],
                                **({"adjudicated": {
                                    "for_reader": a["adjudication"]["for_reader"],
                                    "for_expert": a["adjudication"]["for_expert"],
                                    "unclear": a["adjudication"]["unclear"],
                                    "sensitivity": a["on_adjudicated_reference"]["sensitivity"],
                                    "specificity": a["on_adjudicated_reference"]["specificity"]}}
                                   if "adjudication" in a else {})}}
        if twin:
            pos["see_also"] = twin
        exs, seen = [], set()
        for u in sorted(units, key=lambda u: u["filed"], reverse=True):
            q = u["quotes"].get(key)
            if q and u["type"] not in seen and len(exs) < 3 and not names_a_person(q["text"]):
                seen.add(u["type"]) if len(seen) < 2 else None
                exs.append({"doc_id": q["doc_id"], "stratum": u["type"], "filer": u["filer"], "text": q["text"]})
        if exs:
            pos["exemplars"] = exs
        positions[f"edgar-ex10-{key.replace('_', '-')}"] = pos
    return positions, strata


def build(into):
    with open(os.path.join(DATA, "edgar-ex10-readings.yaml")) as fh:
        rd = yaml.safe_load(fh)
    with open(os.path.join(DATA, "ex10-calibration-readings.yaml")) as fh:
        calib = yaml.safe_load(fh)["readings"]
    audit = audit_of(calib, adjudicate_readers.verdicts("ex10"))
    readings = rd["readings"]
    units = relationships(readings)
    types = collections.Counter(r["agreement_type"] for r in readings)
    audit["corpus"] = {"exhibits_read": len(readings), "by_reader_type": dict(types),
                       "services_exhibits": sum(types[t] for t in SERVICE_TYPES),
                       "relationships_with_governing_terms": len(units),
                       "present_answers_quote_not_found": sum(len(r["quotes_not_found"]) for r in readings)}
    with open(os.path.join(DATA, "ex10-reader-audit.json"), "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    positions, strata = build_positions(units, audit)
    n = len(units)
    corpus = {
        "name": "EDGAR negotiated services and technology agreements, filed 2022 onward",
        "measurement": "model-extracted",
        "citation": ("EX-10 exhibits filed on SEC EDGAR since 2022-01-01, found by two full-text searches: "
                     "'data processing addendum' or 'data processing agreement', and the names of technology "
                     "agreements (master subscription, software as a service, cloud, hosting, platform, managed "
                     "and technology services; master services agreements that speak of software as a service, "
                     "service levels or uptime); read under references/ex10-reading-rubric.md; reader checked "
                     "against CUAD (Hendrycks et al. 2021)"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "signed services and technology agreements filed as material contracts (US filers)",
        "exhibits_read": len(readings),
        "fields_passed": len(audit["passed"]), "fields_failed": audit["failed"],
        "strata_definitions": {
            "all": f"All {n} commercial relationships with governing terms on file",
            "technology": f"Software, cloud, data, compute, platform or outsourced technology services, n={len(strata['technology'])}",
            "other-services": f"Other services (clinical, logistics, administration, marketing), n={len(strata['other-services'])}",
            **({"found-by-dpa": "Relationships with an exhibit found by the data-processing-addendum search "
                                f"(the whole corpus until 2026-12-02), n={len(strata['found-by-dpa'])}",
                "found-by-title": "Relationships found only by the name of a technology agreement, "
                                  f"n={len(strata['found-by-title'])}"} if "found-by-title" in strata else {}),
            **sample_definitions(strata["all"])},
        "calibration_notes": [
            "MODEL-READ: a model read each agreement in full under a fixed rubric using CUAD's own category "
            "definitions. Every 'present' rests on a quote found verbatim in the filed text; a 'present' whose "
            "quote was not found is not counted. 'Absent' has no quote behind it and is the weaker call.",
            f"The same reader read {audit['contracts']} CUAD contracts blind. A field is in the index only at "
            f"{PASS_AGREEMENT:.0%} agreement with CUAD's experts; withheld: {', '.join(audit['failed']) or 'none'}. "
            f"{audit['contracts']} contracts give each agreement rate an interval of about "
            f"{round(100 * 1.96 * math.sqrt(0.09 / audit['contracts']))} points either way.",
            "Population: agreements a public company judged material enough to file, found either because "
            "they carry a data processing addendum or agreement or because they name themselves a technology "
            "agreement (subscription, SaaS, cloud, hosting, platform, managed or technology services, or a "
            "master services agreement that speaks of software as a service, service levels or uptime). That "
            "selects deals that matter to the filer. It is not all negotiated technology paper, small filers "
            "are over-represented, and the two search frames are strata (found-by-dpa, found-by-title).",
            "The unit is a relationship between two parties: several exhibits between them count once. Order "
            "forms and statements of work filed without their governing terms are left out.",
            "Filers may omit terms under Item 601(b)(10)(iv); a clause with an omitted figure still counts as present.",
            "Compare with the cuad-* twin only loosely: CUAD is mixed commercial contracts collected by 2021, "
            "many signed years earlier.",
            *sample_notes(units)
        ],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        # in place: a position keeps its place in the index, a withheld one leaves, a new one goes last
        kept = {k: (positions[k] if v["corpus"] == CORPUS_ID else v) for k, v in index["positions"].items()
                if v["corpus"] != CORPUS_ID or k in positions}
        index["positions"] = kept | {k: v for k, v in positions.items() if k not in kept}
        index["corpora"][CORPUS_ID] = corpus
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(readings)} exhibits read; {n} relationships ({len(strata['technology'])} technology); "
          f"{len(positions)} positions; failed: {audit['failed']}")
    return units, audit, positions


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--frame", choices=sorted(FRAMES), default="tech")
    pr.add_argument("--cuad-json", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    pr.add_argument("--draw", type=int, default=2)
    pr.add_argument("--calibration", type=int, default=CALIBRATION,
                    help="calibration contracts to mix in (0 for a run by readers already checked)")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--cuad-json", required=True)
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.frame, args.cuad_json, args.cache, args.draw, args.calibration)
    elif args.cmd == "collect":
        collect(args.run, args.cuad_json)
    else:
        build(args.into)


if __name__ == "__main__":
    main()
