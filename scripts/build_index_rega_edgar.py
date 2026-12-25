#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Services and technology agreements of Regulation A issuers, model-read and checked against CUAD.

The frame is data/edgar-rega-manifest.yaml: material contracts (exhibit type EX1A-6) filed with
Form 1-A offering statements since 2022. The filers are small companies that are not reporting
companies, a population the EX-10 lenses never reach.

The reading is the EX-10 lens's own, unchanged: the same rubric
(references/ex10-reading-rubric.md), the same nineteen CUAD categories, the same quote check
and the same batch layout (scripts/build_index_ex10_edgar.py, whose functions this imports).

  prepare   lays the exhibits to read and the calibration contracts out in batches under
            neutral file names.
  collect   takes the readers' JSON files, checks every quote against the text that was read,
            and writes data/edgar-rega-readings.yaml and data/rega-calibration-readings.yaml.
  audit     from the committed files only: scores the calibration readings against CUAD's
            labels (data/rega-reader-audit.json) and prints what was read.

    python3 scripts/build_index_rega_edgar.py prepare --run <dir> --cuad-json CUADv1.json
    python3 scripts/build_index_rega_edgar.py collect --run <dir> --cuad-json CUADv1.json
    python3 scripts/build_index_rega_edgar.py audit

Rules fixed on 2026-12-24, before any of these exhibits was read:
  * what is read: every exhibit of the manifest that is not a duplicate, not a second copy of
    a form already listed and not over the word limit, whose title the screen calls services
    and software or could not place (families `services-and-software`, `other`, `untitled`):
    the EX-10 lens's own rule. Titles that name a licence, collaboration or supply agreement
    are NOT read here; they belong under the licence and distribution rubric and are left
    for a later run;
  * calibration: every CUAD contract with a services, outsourcing, maintenance, support,
    hosting, software or development title that the EX-10 lens has not already used as
    calibration (41 remain of 141), read blind in the same batches. No draw: all of them;
  * a "present" whose quote is not found verbatim in the document is not counted either way;
  * a field passes only if the reader agreed with CUAD's experts on at least 90% of the
    calibration contracts and the experts marked the term in at least five of them;
  * the unit is a commercial relationship, and only services and technology agreements count,
    by the reader's own type call (as in the EX-10 lens);
  * THIS SCRIPT WRITES NO INDEX POSITION. The readings and the audit are committed; whether
    they become a corpus is decided afterwards, and if they do, only fields that passed above
    and only where at least 30 relationships were read (the EX-10 lens's stratum floor).

Rules for a second reading, fixed on 2026-12-24 AFTER the first reading was scored (6 of 19
fields passed; data/rega-reader-audit.json) and BEFORE any second reading was made:
  * every one of the 89 exhibits and the 41 calibration contracts is read again, blind, by a
    reader of a different model, in the same batches under the same rubric and the same quote
    check (`collect --second`: data/edgar-rega-second-readings.yaml,
    data/rega-second-calibration-readings.yaml);
  * the second reading can only WITHHOLD. A field the first reading failed stays failed
    whatever the second reader scores. A field the first reading passed is indexed only if
      (a) the two readers gave the same answer on at least 90% of the exhibits both answered
          (an answer whose quote was not found is not compared), and
      (b) where either reader found the term in at least five exhibits, at least 80% positive
          agreement (2 x both-yes / (first-yes + second-yes)): the whole-read lens's rule, and
      (c) the second reader agreed with CUAD's experts on at least 85% of the calibration
          contracts (the EX-10 lens's floor for a later draw);
  * the counted answer is the FIRST reader's. The second reader's answers are published beside
    it and never replace it, and disagreements are not adjudicated;
  * the unit, the type call and the party names are the first reader's;
  * if at least one field survives, `build` writes the corpus edgar-rega-2022 with those
    fields only, each over the services and technology relationships (at least 30, or nothing
    is written). If none survives, no corpus is written and the audit says so.

The licence set (`--set licence`). Rules fixed on 2026-12-24, before any of its exhibits was
opened by a reader:
  * the 42 draftings the frame titles as licence, collaboration or supply agreements
    (family `licence-collaboration-supply`), none over the word limit left in, are read under
    references/licdist-reading-rubric.md: the same nineteen fields, the licence lens's type
    values and party labels;
  * every CUAD contract whose title names a licence, distribution, a reseller or a franchise
    was already read by the licence and distribution lens, so none is unused. The calibration
    contracts are 41 of them drawn at random (seed 20261224) and read afresh, blind, by these
    readers under neutral file names. No earlier answer on them is used;
  * two readers of different models read every exhibit and calibration contract, each blind
    to the other; the first is the counted one. The pass rule (90% against CUAD, five expert
    yes) and the three second-reading rules above apply unchanged, and the second reading can
    only withhold;
  * the unit is the relationship between two parties with governing terms on file, of any
    type the first reader calls commercial (licence, distribution, both, other commercial);
  * a corpus (edgar-rega-licence-2022) is written only if at least 30 such relationships were
    read and at least one field survives both checks. Otherwise the readings are a record
    with no position, and the audit says so.
"""
import argparse
import collections
import datetime
import json
import os
import random
import re
import sys
import textwrap

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_index_ex10_edgar as ex10  # noqa: E402
import build_index_licdist_edgar as licdist  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
INDEX = os.path.join(DATA, "market-index.yaml")
MANIFEST = os.path.join(DATA, "edgar-rega-manifest.yaml")
READINGS = os.path.join(DATA, "edgar-rega-readings.yaml")
CALIBRATION = os.path.join(DATA, "rega-calibration-readings.yaml")
AUDIT = os.path.join(DATA, "rega-reader-audit.json")
SECOND = os.path.join(DATA, "edgar-rega-second-readings.yaml")
SECOND_CALIBRATION = os.path.join(DATA, "rega-second-calibration-readings.yaml")
PAIR_AGREEMENT = 0.90       # the two readers, exhibit by exhibit
POSITIVE_AGREEMENT = 0.80   # where either found the term in MIN_FOUND exhibits or more
MIN_FOUND = 5
SECOND_FLOOR = ex10.DRAW_FLOOR   # the second reader against CUAD
SHUFFLE_SEED = 20261224
FIELDS = ex10.FIELDS
CORPUS_ID = "edgar-rega-2022"
RUBRIC = "references/ex10-reading-rubric.md"
FAMILIES = ex10.READ_FAMILIES
COUNTED = ex10.SERVICE_TYPES            # the reader's type calls that are counted
CALL_KEY = "same_services_or_technology_call"
LICENCE_CALIBRATION = 41
LICENCE_TYPES = ("licence", "licence-and-distribution")
_SERVICES = {k: globals()[k] for k in ("READINGS", "CALIBRATION", "AUDIT", "SECOND", "SECOND_CALIBRATION",
                                       "CORPUS_ID", "RUBRIC", "FAMILIES", "COUNTED", "CALL_KEY")}


def use(name):
    """Switch the module to the licence set: its families, rubric, files and corpus id."""
    g = globals()
    g.update(_SERVICES)
    if name == "services":
        return
    for k in ("READINGS", "CALIBRATION", "AUDIT", "SECOND", "SECOND_CALIBRATION"):
        g[k] = g[k].replace("rega-", "rega-licence-")
    g.update(CORPUS_ID="edgar-rega-licence-2022", RUBRIC=licdist.RUBRIC,
             FAMILIES=("licence-collaboration-supply",), COUNTED=licdist.COMMERCIAL,
             CALL_KEY="same_commercial_call")


def units_of(readings):
    """Relationships with governing terms, of the types this set counts."""
    if COUNTED == ex10.SERVICE_TYPES:
        return ex10.relationships(readings)
    by = {r["id"]: r for r in readings}
    units = ex10.relationships([dict(r, agreement_type="other-services") for r in readings
                                if r["agreement_type"] in COUNTED])
    for u in units:
        types = {by[i]["agreement_type"] for i in u["exhibits"]}
        u["type"] = ("licence" if types & set(LICENCE_TYPES)
                     else "distribution" if "distribution" in types else "other-commercial")
    return units


def calibration_pool(cuad):
    """The CUAD contracts read blind beside the exhibits."""
    if COUNTED == ex10.SERVICE_TYPES:
        used = {r["title"] for r in _load(os.path.join(DATA, "ex10-calibration-readings.yaml"))["readings"]}
        return sorted((d for d in cuad if re.search(ex10.CUAD_TITLES, d["title"], re.I)
                       and d["title"] not in used), key=lambda d: d["title"])
    pool = sorted((d for d in cuad if re.search(licdist.CUAD_TITLES, d["title"], re.I)
                   and len(d["paragraphs"][0]["context"].split()) <= ex10.MAX_WORDS),
                  key=lambda d: d["title"])
    return sorted(random.Random(SHUFFLE_SEED).sample(pool, LICENCE_CALIBRATION), key=lambda d: d["title"])


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def to_read(manifest):
    return [r for r in manifest
            if not any(k in r for k in ("duplicate_of", "same_form_as", "in_manifest"))
            and r["family"] in FAMILIES]


def prepare(run, cuad_json, cache):
    import edgar_client
    import harvest_edgar
    items, too_long = [], []
    for row in to_read(_load(MANIFEST)["exhibits"]):
        text = harvest_edgar.to_text(edgar_client.get(row["url"], cache))
        if len(text.split()) > ex10.MAX_WORDS:
            too_long.append(row["id"])
            continue
        items.append({"src": "edgar", "key": row["id"], "words": len(text.split()), "text": text})
    with open(cuad_json) as fh:
        cuad = calibration_pool(json.load(fh)["data"])
    for d in cuad:
        text = d["paragraphs"][0]["context"]
        items.append({"src": "cuad", "key": d["title"], "words": len(text.split()), "text": text})
    random.Random(SHUFFLE_SEED).shuffle(items)
    keymap, batch, load = {}, 1, [0, 0]
    for i, it in enumerate(items):
        if load[0] and (load[0] >= ex10.BATCH_DOCS or load[1] + it["words"] > ex10.BATCH_WORDS):
            batch, load = batch + 1, [0, 0]
        load = [load[0] + 1, load[1] + it["words"]]
        b, name = f"b{batch:03d}", f"doc_{i + 1:03d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in it["text"].split("\n")))
        keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    with open(os.path.join(run, "too_long.json"), "w") as fh:
        json.dump(too_long, fh, indent=1)
    n = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(n)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words; "
          f"{len(too_long)} over {ex10.MAX_WORDS} words left unread")


def collect(run, cuad_json, second=False):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    with open(cuad_json) as fh:
        cuad = {d["title"]: d for d in json.load(fh)["data"]}
    manifest = {r["id"]: r for r in _load(MANIFEST)["exhibits"]}
    models = {}
    if os.path.exists(os.path.join(run, "models.json")):
        with open(os.path.join(run, "models.json")) as fh:
            models = json.load(fh)
    today = datetime.date.today().isoformat()
    edgar, calib, missing = [], [], []
    for name, meta in sorted(keymap.items()):
        sub = os.path.join(run, meta["batch"])
        try:
            with open(os.path.join(sub, "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        if not isinstance(raw, dict):
            missing.append(name)
            continue
        with open(os.path.join(sub, "docs", name + ".txt"), encoding="utf-8") as fh:
            text = fh.read()
        answers, quotes, bad = ex10._answers(raw, text)
        gl = raw.get("governing_law")
        if gl and gl != "multiple" and ex10._norm(raw.get("governing_law_quote") or "\0") not in ex10._norm(text):
            gl = None
        if meta["src"] == "cuad":
            qas = {qa["id"].split("__")[-1]: qa["answers"] for qa in cuad[meta["key"]]["paragraphs"][0]["qas"]}
            calib.append({"title": meta["key"], "draw": 1, "reader_model": models.get(meta["batch"]),
                          "answers": answers, "quotes_not_found": bad,
                          "expert": {k: bool(qas[v[0]]) for k, v in FIELDS.items()},
                          "governing_law": gl,
                          "expert_governing_law": [a["text"] for a in qas["Governing Law"]]})
        else:
            m = manifest[meta["key"]]
            edgar.append({"id": m["id"], "frame": "rega", "read": today,
                          "reader_model": models.get(meta["batch"]),
                          "filer": m["filer"], "cik": m["cik"], "filed": m["filed"], "form": m["form"],
                          "exhibit": m["exhibit"], "url": m["url"], "title": m["title"],
                          "title_family": m["family"], "words": meta["words"],
                          "agreement_type": raw.get("agreement_type"), "scope": raw.get("scope"),
                          "supplier": raw.get("supplier"), "customer": raw.get("customer"),
                          "agreement_year": raw.get("agreement_year"), "governing_law": gl,
                          "answers": answers, "quotes": quotes, "quotes_not_found": bad})
    head = {"rubric": RUBRIC,
            "reader": "a general-purpose model, one batch of documents per run, calibration contracts "
                      "mixed in under neutral file names",
            "answer_values": "true = present, with a quote found verbatim in the document; false = absent; "
                             "null = marked present but the quote was not found, so not counted",
            "not_read": missing}
    if second:
        head["reader"] += "; the SECOND reading of the same documents, by a reader of a different model"
    with open(SECOND if second else READINGS, "w", encoding="utf-8") as fh:
        yaml.safe_dump(head | {"frame": "data/edgar-rega-manifest.yaml", "agreements": len(edgar),
                               "readings": edgar}, fh, sort_keys=False, width=110, allow_unicode=True)
    with open(SECOND_CALIBRATION if second else CALIBRATION, "w", encoding="utf-8") as fh:
        source = ("CUAD v1 (CC BY 4.0): every contract with a services, outsourcing, maintenance, support, "
                  "hosting, software or development title that the EX-10 lens had not used as calibration"
                  if COUNTED == ex10.SERVICE_TYPES else
                  f"CUAD v1 (CC BY 4.0): {LICENCE_CALIBRATION} contracts drawn at random (seed {SHUFFLE_SEED}) "
                  "from those whose title names a licence, distribution, a reseller or a franchise; the "
                  "licence and distribution lens read them before, and these are fresh blind readings")
        yaml.safe_dump(head | {"source": source,
                               "contracts": len(calib), "readings": calib}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    print(f"{len(edgar)} EDGAR and {len(calib)} calibration readings collected; missing: {missing}")


def summary():
    """What was read, from the committed readings: counts only, by the reader's own type call."""
    readings = _load(READINGS)["readings"]
    units = units_of(readings)
    out = {"exhibits_read": len(readings),
           "by_agreement_type": dict(collections.Counter(r["agreement_type"] for r in readings).most_common()),
           "by_scope": dict(collections.Counter(r["scope"] for r in readings).most_common()),
           "relationships_with_governing_terms": len(units),
           "relationships_by_type": dict(collections.Counter(u["type"] for u in units).most_common()),
           "fields": {}}
    for key in FIELDS:
        vals = [u["answers"][key] for u in units]
        k, n = sum(1 for v in vals if v is True), sum(1 for v in vals if v is not None)
        lo, hi = ex10.wilson_ci(k, n)
        out["fields"][key] = {"present": k, "of": n, "wilson95": [round(lo, 4), round(hi, 4)]}
    return out


def second_check(first_passed):
    """The second reading against the first (exhibit by exhibit) and against CUAD. Only withholds."""
    first = {r["id"]: r for r in _load(READINGS)["readings"]}
    second = {r["id"]: r for r in _load(SECOND)["readings"]}
    cal = ex10.audit_of(_load(SECOND_CALIBRATION)["readings"])
    ids = sorted(set(first) & set(second))
    out = {"what": "every exhibit and calibration contract read a second time, blind, by a reader of a "
                   "different model; the counted answer stays the first reader's",
           "reader_models": sorted({r["reader_model"] for r in second.values() if r.get("reader_model")}),
           "exhibits_read_twice": len(ids), "exhibits_not_read_twice": sorted(set(first) - set(second)),
           "same_agreement_type": sum(1 for i in ids
                                      if first[i]["agreement_type"] == second[i]["agreement_type"]),
           CALL_KEY: sum(1 for i in ids if (first[i]["agreement_type"] in COUNTED)
                         == (second[i]["agreement_type"] in COUNTED)),
           "rule": (f"a field the first reading passed is indexed only with pair agreement of at least "
                    f"{PAIR_AGREEMENT}, positive agreement of at least {POSITIVE_AGREEMENT} where either "
                    f"reader found the term in {MIN_FOUND} exhibits or more, and the second reader at "
                    f"{SECOND_FLOOR} or more against CUAD; set before the second reading was made"),
           "fields": {}}
    for key in FIELDS:
        pairs = [(first[i]["answers"][key], second[i]["answers"][key]) for i in ids]
        pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
        yy = sum(1 for a, b in pairs if a and b)
        nn = sum(1 for a, b in pairs if not a and not b)
        y1, y2 = sum(1 for a, _ in pairs if a), sum(1 for _, b in pairs if b)
        agree = (yy + nn) / len(pairs) if pairs else None
        pos = 2 * yy / (y1 + y2) if y1 + y2 else None
        tested = max(y1, y2) >= MIN_FOUND
        cuad = cal["fields"][key]["agreement"]
        ok = bool(agree is not None and agree >= PAIR_AGREEMENT
                  and (not tested or pos >= POSITIVE_AGREEMENT) and cuad >= SECOND_FLOOR)
        out["fields"][key] = {"compared": len(pairs), "both_yes": yy, "both_no": nn,
                              "first_yes": y1, "second_yes": y2,
                              "pair_agreement": None if agree is None else round(agree, 4),
                              "positive_agreement": None if pos is None else round(pos, 4),
                              "positive_agreement_tested": tested,
                              "second_reader_agreement_with_cuad": cuad,
                              "passed_second_reading": ok,
                              "indexable": bool(ok and key in first_passed)}
    out["indexable"] = sorted(k for k, f in out["fields"].items() if f["indexable"])
    out["withheld_by_second_reading"] = sorted(k for k in first_passed if not out["fields"][k]["indexable"])
    return out


def audit():
    a = ex10.audit_of(_load(CALIBRATION)["readings"])
    a["limits"][2] = ("The calibration contracts are the services, software and support titles the EX-10 lens "
                      "left unused: the nearest CUAD has, and filed by reporting companies, not Regulation A "
                      "issuers." if COUNTED == ex10.SERVICE_TYPES else
                      "The calibration contracts are CUAD's licence and distribution titles, filed by "
                      "reporting companies, not Regulation A issuers.")
    a["pass_rule"] = (f"agreement of at least {ex10.PASS_AGREEMENT} over the calibration contracts and at least "
                      f"{ex10.MIN_EXPERT_YES} contracts in which CUAD's experts marked the term; both set "
                      "before any exhibit was read")
    a["read"] = summary()
    a["read"]["note"] = ("counts of what the readings hold, for the record. Index positions are written by "
                         "`build`, only for fields that pass both checks")
    if os.path.exists(SECOND):
        a["second_reading"] = second_check(a["passed"])
    with open(AUDIT, "w", encoding="utf-8") as fh:
        json.dump(a, fh, indent=1, sort_keys=True)
        fh.write("\n")
    return a



def build(into):
    """From the committed readings and audit rules only: the corpus, if any field survives both checks."""
    a = audit()
    second = a.get("second_reading")
    if not second or not second["indexable"]:
        print("no field passed both the CUAD check and the second reading: no corpus is written")
        return {}
    readings = _load(READINGS)["readings"]
    units = units_of(readings)
    lic = COUNTED != ex10.SERVICE_TYPES
    prefix = CORPUS_ID[:-len("-2022")]
    if len(units) < ex10.MIN_STRATUM:
        print(f"{len(units)} relationships, under {ex10.MIN_STRATUM}: no corpus is written")
        return {}
    strata = {"all": units} | {t: [u for u in units if u["type"] == t]
                               for t in (("licence",) if lic else ("technology", "other-services"))}
    strata = {k: v for k, v in strata.items() if k == "all" or len(v) >= ex10.MIN_STRATUM}
    with open(into or INDEX) as fh:
        known = yaml.safe_load(fh)["positions"]
    positions = {}
    for key in second["indexable"]:
        cat, twin, short, hyp = ex10.FIELDS[key]
        f, s2 = a["fields"][key], second["fields"][key]
        per = {}
        for s, us in strata.items():
            yes = sum(1 for u in us if u["answers"][key] is True)
            no = sum(1 for u in us if u["answers"][key] is False)
            lo, hi = ex10.wilson_ci(yes, yes + no)
            per[s] = {"n": yes + no, "present": yes, "absent": no, "unclear_excluded": len(us) - yes - no,
                      "prevalence": round(yes / (yes + no), 4) if yes + no else None,
                      "wilson95": [round(lo, 4), round(hi, 4)]}
        pos = {"corpus": CORPUS_ID, "kind": "presence",
               "short_description": f"{short} ({'licence and distribution ' if lic else ''}agreements of "
                                    "Regulation A issuers, filed 2022 onward)",
               "hypothesis": hyp, "strata": per,
               "caveat": (f"MODEL-READ. On {f['compared']} CUAD contracts read blind under the same rubric the "
                          f"reader agreed with CUAD's experts on {f['agreement']:.0%} (95% interval "
                          f"{f['agreement_wilson95'][0]:.0%}-{f['agreement_wilson95'][1]:.0%}): "
                          f"{f['reader_yes_expert_no']} reader-yes/expert-no, {f['reader_no_expert_yes']} "
                          f"reader-no/expert-yes. A second reader of a different model read all "
                          f"{second['exhibits_read_twice']} exhibits again, blind, and gave the same answer on "
                          f"{s2['pair_agreement']:.0%} (first reader found it in {s2['first_yes']}, second in "
                          f"{s2['second_yes']}, both in {s2['both_yes']}); the figure is the first reader's "
                          "and disagreements were not adjudicated. The interval on the figure is sampling "
                          "error only. Material contracts that small companies filed with a Regulation A "
                          "offering statement, found by the name of a "
                          + ("licence, distribution or supply" if lic else "services")
                          + " agreement: a small sample of small issuers, not all negotiated paper."),
               "reader_check": {"agreement": f["agreement"], "compared": f["compared"],
                                "false_yes": f["reader_yes_expert_no"], "false_no": f["reader_no_expert_yes"],
                                "second_reader": {"exhibits": s2["compared"],
                                                  "pair_agreement": s2["pair_agreement"],
                                                  "positive_agreement": s2["positive_agreement"],
                                                  "agreement_with_cuad": s2["second_reader_agreement_with_cuad"]}}}
        slug = key.replace("_", "-")
        for near in ((f"edgar-ld-{slug}",) if lic else ()) + (f"edgar-ex10-{slug}", twin):
            if near in known:
                pos["see_also"] = near
                break
        exs, seen = [], set()
        for u in sorted(units, key=lambda u: u["filed"], reverse=True):
            q = u["quotes"].get(key)
            # a party who is an individual may be the contract's defined term: no such quote is shown
            withheld = "name withheld" in f"{u['supplier']} {u['customer']}"
            if q and len(exs) < 3 and not withheld and not ex10.names_a_person(q["text"]):
                seen.add(u["type"])
                exs.append({"doc_id": q["doc_id"], "stratum": u["type"] if u["type"] in strata else "all",
                            "filer": u["filer"], "text": q["text"]})
        if exs:
            pos["exemplars"] = exs
        positions[f"{prefix}-{slug}"] = pos
    n = len(units)
    withheld = sorted(set(FIELDS) - set(second["indexable"]))
    corpus = {
        "name": ("EDGAR licence, distribution and supply agreements" if lic else
                 "EDGAR services and technology agreements") + " of Regulation A issuers, filed 2022 onward",
        "measurement": "model-extracted",
        "citation": ("EX1A-6 material contracts filed with Form 1-A offering statements on SEC EDGAR since "
                     "2022-01-01, found by full-text search for the name of a services, licence, distribution "
                     "or supply agreement and screened by title (data/edgar-rega-manifest.yaml); read under "
                     f"{RUBRIC}; reader checked against CUAD (Hendrycks et al. 2021) "
                     "and against a second reader of a different model"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": ("licence, distribution and supply" if lic else "services and technology")
        + " agreements filed as material contracts by Regulation A issuers",
        "exhibits_read": len(readings),
        "fields_passed": len(positions), "fields_failed": withheld,
        "strata_definitions": {
            "all": f"All {n} commercial relationships with governing terms on file",
            **({"licence": "The reader called it a licence, alone or with distribution, "
                           f"n={len(strata['licence'])}"} if "licence" in strata else {}),
            **({"technology": "Software, cloud, data, compute, platform or outsourced technology services, "
                              f"n={len(strata['technology'])}"} if "technology" in strata else {}),
            **({"other-services": "Other services (administration, management, marketing, broker-dealer and "
                                  f"transfer-agent services), n={len(strata['other-services'])}"}
               if "other-services" in strata else {})},
        "calibration_notes": [
            "MODEL-READ: a model read each agreement in full under " + ("the licence and distribution" if lic else "the EX-10") + " lens's rubric, CUAD's own category "
            "definitions. Every 'present' rests on a quote found verbatim in the filed text; a 'present' whose "
            "quote was not found is not counted. 'Absent' has no quote behind it and is the weaker call.",
            f"Two checks, both fixed beforehand. The reader read {a['contracts']} CUAD contracts blind: a field "
            f"needs {ex10.PASS_AGREEMENT:.0%} agreement with CUAD's experts and at least {ex10.MIN_EXPERT_YES} "
            f"contracts in which they marked the term. A second reader of a different model then read every "
            f"exhibit again, blind: a field needs {PAIR_AGREEMENT:.0%} agreement between the readers, "
            f"{POSITIVE_AGREEMENT:.0%} positive agreement where either found the term in {MIN_FOUND} exhibits, "
            f"and the second reader at {SECOND_FLOOR:.0%} against CUAD. Withheld: {', '.join(withheld)}.",
            f"SMALL: {n} relationships. An interval near the middle of the range is about 12 points either way.",
            "Population: contracts a company making a Regulation A offering (at most $75 million a year, no "
            "reporting-company status needed) filed as material, found by the name of a "
            + ("licence, distribution or supply agreement. The issuers are small. It is not the population of "
               "the licence and distribution lens (reporting companies' EX-10 exhibits) and not all negotiated "
               "paper. The calibration contracts were read before by that lens; these readers read them afresh."
               if lic else
               "services agreement. The issuers are small, and some of the agreements are with an affiliate, a "
               "manager or an offering platform. It is not the EX-10 population and not all negotiated paper."),
            "The unit is a relationship between two parties: several exhibits between them count once. Order "
            "forms and statements of work filed without their governing terms are left out. "
            + ("Licence, distribution and other commercial" if lic else "Technology and other services")
            + " are the reader's own call; a stratum under 30 relationships is not published.",
            "Compare with the " + ("edgar-ld-*" if lic else "edgar-ex10-*")
            + " twin only loosely: those are reporting companies' EX-10 exhibits."],
    }
    if into:
        with open(into) as fh:
            index = yaml.safe_load(fh)
        kept = {k: (positions[k] if v["corpus"] == CORPUS_ID else v) for k, v in index["positions"].items()
                if v["corpus"] != CORPUS_ID or k in positions}
        index["positions"] = kept | {k: v for k, v in positions.items() if k not in kept}
        index["corpora"][CORPUS_ID] = corpus
        index["built"] = datetime.date.today().isoformat()
        with open(into, "w") as fh:
            yaml.safe_dump(index, fh, sort_keys=False, allow_unicode=True, width=110)
    print(f"{len(readings)} exhibits read; {n} relationships; {len(positions)} positions: {sorted(positions)}")
    return positions


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--run", required=True)
    p.add_argument("--cuad-json", required=True)
    p.add_argument("--cache", default=".edgar-cache")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--cuad-json", required=True)
    c.add_argument("--second", action="store_true", help="the run is the second reading")
    au = sub.add_parser("audit")
    b = sub.add_parser("build")
    b.add_argument("--into")
    for x in (p, c, au, b):
        x.add_argument("--set", choices=("services", "licence"), default="services")
    a = ap.parse_args()
    use(a.set)
    if a.cmd == "prepare":
        prepare(a.run, a.cuad_json, a.cache)
    elif a.cmd == "collect":
        collect(a.run, a.cuad_json, a.second)
    elif a.cmd == "build":
        build(a.into)
    else:
        r = audit()
        print(f"{AUDIT}: {r['contracts']} calibration contracts; passed {r['passed']}; "
              f"{r['read']['relationships_with_governing_terms']} relationships read")


if __name__ == "__main__":
    main()
