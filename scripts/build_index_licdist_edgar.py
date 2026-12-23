#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Licence and distribution EX-10 agreements filed on EDGAR since 2022, model-read and checked
against CUAD.

CUAD's licensing and distribution-reseller strata are mostly older filings. This is the dated
lens on the same two families: a random sample of the EX-10 exhibits that full-text search
lists under the name of a licence or a distribution agreement
(data/edgar-licdist-manifest.yaml), screened by title on CUAD's own rule for the two families,
then read whole by a model under references/licdist-reading-rubric.md: the nineteen CUAD
categories of the services and technology lens, definitions unchanged. CUAD licence and
distribution contracts were read blind in the same batches, so the reader's agreement with
CUAD's experts prints beside every figure. Two runs: the first read a seeded sample with fifty
CUAD contracts (draw 1); the second read every other screened exhibit within the word limit,
with the rest of the CUAD pool (draw 2).

  prepare   lays the reading sample and the CUAD calibration draw out in batches.
  collect   checks every quote against the text that was read; writes the committed readings.
  build     from the committed files only: scores the calibration readings against CUAD
            (data/licdist-reader-audit.json) and writes positions for the fields that pass.

    python3 scripts/build_index_licdist_edgar.py prepare --run <dir> --cuad-json CUADv1.json
    python3 scripts/build_index_licdist_edgar.py prepare --run <dir2> --cuad-json CUADv1.json --rest
    python3 scripts/build_index_licdist_edgar.py collect --run <dir> --run <dir2> --cuad-json CUADv1.json
    python3 scripts/build_index_licdist_edgar.py build [--into data/market-index.yaml]

Rules fixed on 2026-12-20, before any exhibit of the frame was opened:
  * the pass rule, the quote check and the relationship unit are those of
    build_index_ex10_edgar.py: 90% agreement with CUAD's experts on this lens's own
    calibration draw, at least five contracts in which the experts marked the term, a
    "present" without a verbatim quote counted neither way;
  * the calibration draw is from CUAD contracts whose title names a licence, distribution, a
    reseller or a franchise, and that no earlier reading run used;
  * a stratum is decided by the exhibit's own title, on CUAD's rule (a title naming a licence
    is `licensing`; one naming distribution, a reseller or a franchise is
    `distribution-reseller`; a title may be both), never by the reader;
  * the reader's type call only removes: an exhibit it calls not-commercial, or one without
    the governing terms, is left out.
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_index_ex10_edgar as first  # noqa: E402
import reader_error  # noqa: E402,F401  (used through first.audit_of)
from personal_data import names_a_person  # noqa: E402

CORPUS_ID = "edgar-licdist-2022"
DATA = os.path.join(HERE, "..", "data")
RUBRIC = "references/licdist-reading-rubric.md"
READINGS, CALIB, AUDIT = "edgar-licdist-readings.yaml", "licdist-calibration-readings.yaml", "licdist-reader-audit.json"
YES_CHECK = "licdist-yes-check.yaml"   # optional: every corpus "yes" of some fields read again from its quote
LEAN = 2, 5             # a field leans one way when one kind of disagreement is >= 2x the other and >= 5
SEED = 20261220
PER_SIDE = 70           # exhibits read with a licence title, and with a distribution title
CALIBRATION = 50
CUAD_TITLES = r"licen[sc]e|distribut|reseller|franchise"
FAMILIES = {"licence": ("licensing",), "distribution": ("distribution-reseller",),
            "licence-and-distribution": ("licensing", "distribution-reseller")}
COMMERCIAL = ("licence", "distribution", "licence-and-distribution", "other-commercial")
FIELDS = first.FIELDS
MAX_WORDS, BATCH_DOCS, BATCH_WORDS = first.MAX_WORDS, first.BATCH_DOCS, first.BATCH_WORDS
MIN_STRATUM = first.MIN_STRATUM


def _load(name):
    with open(os.path.join(DATA, name)) as fh:
        return yaml.safe_load(fh)


def eligible(manifest):
    """Counted exhibits whose title names a licence or a distribution agreement."""
    return [r for r in manifest["exhibits"]
            if r["family"] in FAMILIES and "duplicate_of" not in r and "same_form_as" not in r]


def reading_sample(manifest):
    """PER_SIDE exhibits for each stratum, in an order fixed by SEED; too-long ones stepped over."""
    rows = sorted(eligible(manifest), key=lambda r: r["id"])
    random.Random(SEED).shuffle(rows)
    took, n, too_long = [], collections.Counter(), []
    for r in rows:
        strata = [s for s in FAMILIES[r["family"]] if n[s] < PER_SIDE]
        if not strata:
            continue
        if r["words"] > MAX_WORDS:
            too_long.append(r["id"])
            continue
        for s in FAMILIES[r["family"]]:
            n[s] += 1
        took.append(r)
    return took, too_long


def prepare(run, cuad_json, cache, rest=False):
    """rest: the second run. Every eligible exhibit the first run's sample left, and the CUAD
    contracts of the calibration pool the first draw left, as draw 2."""
    import edgar_client
    import harvest_edgar
    manifest = _load("edgar-licdist-manifest.yaml")
    took, too_long = reading_sample(manifest)
    if rest:
        first_run = {r["id"] for r in took}
        left = sorted((r for r in eligible(manifest) if r["id"] not in first_run), key=lambda r: r["id"])
        took = [r for r in left if r["words"] <= MAX_WORDS]
        too_long = [r["id"] for r in left if r["words"] > MAX_WORDS]
    used = {r["title"] for r in _load("ex10-calibration-readings.yaml")["readings"]}
    items = []
    for row in took:
        text = harvest_edgar.to_text(edgar_client.get(row["url"], cache))
        items.append({"src": "edgar", "key": row["id"], "words": len(text.split()), "text": text})
    with open(cuad_json) as fh:
        cuad = sorted((d for d in json.load(fh)["data"]
                       if re.search(CUAD_TITLES, d["title"], re.I) and d["title"] not in used
                       and len(d["paragraphs"][0]["context"].split()) <= MAX_WORDS),
                      key=lambda d: d["title"])
    rng = random.Random(SEED)
    drawn = rng.sample(cuad, CALIBRATION)
    if rest:
        one = {d["title"] for d in drawn}
        drawn = [d for d in cuad if d["title"] not in one]
        rng = random.Random(SEED + 1)
    for d in drawn:
        text = d["paragraphs"][0]["context"]
        items.append({"src": "cuad", "key": d["title"], "words": len(text.split()), "text": text})
    rng.shuffle(items)
    keymap, batch, load = {}, 1, [0, 0]
    for i, it in enumerate(items):
        if load[0] and (load[0] >= BATCH_DOCS or load[1] + it["words"] > BATCH_WORDS):
            batch, load = batch + 1, [0, 0]
        load = [load[0] + 1, load[1] + it["words"]]
        b, name = f"b{batch:03d}", f"doc_{i + 1 + (500 if rest else 0):03d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in it["text"].split("\n")))
        keymap[name] = {"src": it["src"], "key": it["key"], "words": it["words"], "batch": b,
                        "draw": 2 if rest else 1}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    n = collections.Counter(v["src"] for v in keymap.values())
    print(f"{run}: {dict(n)} in {batch} batches, {sum(v['words'] for v in keymap.values())} words; "
          f"{len(cuad)} CUAD contracts in the calibration pool; over {MAX_WORDS} words, stepped over: {too_long}")


def collect(runs, cuad_json):
    """runs: the reading runs in order (the first sample, then the rest)."""
    keymap = {}
    for run in runs:
        with open(os.path.join(run, "keymap.json")) as fh:
            keymap |= {k: v | {"run": run} for k, v in json.load(fh).items()}
    with open(cuad_json) as fh:
        cuad = {d["title"]: d for d in json.load(fh)["data"]}
    manifest = {r["id"]: r for r in _load("edgar-licdist-manifest.yaml")["exhibits"]}
    edgar, calib, missing = [], [], []
    today = datetime.date.today().isoformat()
    for name, meta in sorted(keymap.items()):
        sub = os.path.join(meta["run"], meta["batch"])
        try:
            with open(os.path.join(sub, "out", name + ".json")) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(sub, "docs", name + ".txt")) as fh:
            text = fh.read()
        answers, quotes, bad = first._answers(raw, text)
        gl = raw.get("governing_law")
        if gl and gl != "multiple" and first._norm(raw.get("governing_law_quote") or "\0") not in first._norm(text):
            gl = None
        if meta["src"] == "cuad":
            qas = {qa["id"].split("__")[-1]: qa["answers"] for qa in cuad[meta["key"]]["paragraphs"][0]["qas"]}
            calib.append({"title": meta["key"], "draw": meta.get("draw", 1), "reader_model": None,
                          "answers": answers, "quotes_not_found": bad,
                          "expert": {k: bool(qas[v[0]]) for k, v in FIELDS.items()},
                          "governing_law": gl,
                          "expert_governing_law": [a["text"] for a in qas["Governing Law"]]})
        else:
            m = manifest[meta["key"]]
            party = lambda v: None if v is None else ("an individual (name withheld)"
                                                      if names_a_person(str(v)) else str(v))
            edgar.append({"id": m["id"], "read": today, "reader_model": None, "run": meta.get("draw", 1),
                          "filer": m["filer"], "cik": m["cik"], "filed": m["filed"],
                          "exhibit": m["exhibit"], "url": m["url"], "title": m["title"],
                          "title_family": m["family"], "words": meta["words"],
                          "agreement_type": raw.get("agreement_type"), "scope": raw.get("scope"),
                          "supplier": party(raw.get("supplier")), "customer": party(raw.get("customer")),
                          "agreement_year": raw.get("agreement_year"), "governing_law": gl,
                          "answers": answers, "quotes": quotes, "quotes_not_found": bad})
    head = {"rubric": RUBRIC, "read": today,
            "reader": "a general-purpose model, one batch of documents per run, calibration contracts "
                      "mixed in under neutral file names",
            "answer_values": "true = present, with a quote found verbatim in the document; false = absent; "
                             "null = marked present but the quote was not found, so not counted"}
    with open(os.path.join(DATA, READINGS), "w") as fh:
        yaml.safe_dump(head | {"agreements": len(edgar), "readings": edgar}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    with open(os.path.join(DATA, CALIB), "w") as fh:
        yaml.safe_dump(head | {"source": f"CUAD v1 (CC BY 4.0): every contract whose title names a licence, "
                                         "distribution, a reseller or a franchise and that no earlier reading "
                                         f"run used. Draw 1 is {CALIBRATION} of them at random (seed {SEED}), "
                                         "read with the first sample; draw 2 is the rest, read with the "
                                         "remaining exhibits",
                               "contracts": len(calib), "readings": calib}, fh, sort_keys=False,
                       width=110, allow_unicode=True)
    print(f"{len(edgar)} EDGAR and {len(calib)} calibration readings collected; missing: {missing}")


# -------------------------------------------------------------------------------------- build

def relationships(readings):
    """Exhibits between the same two parties are one observation; governing terms required."""
    groups = collections.defaultdict(list)
    for r in readings:
        if r["agreement_type"] not in COMMERCIAL or r["title_family"] not in FAMILIES:
            continue
        pair = frozenset((first._party(r["supplier"]), first._party(r["customer"])))
        groups[(None if len(pair) == 2 and "" not in pair else r["cik"], pair)].append(r)
    units = []
    for _key, rs in sorted(groups.items(), key=lambda kv: min(r["filed"] for r in kv[1])):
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
        units.append({"lead": lead["id"], "exhibits": [r["id"] for r in rs], "filer": lead["filer"],
                      "supplier": lead["supplier"], "customer": lead["customer"],
                      "filed": min(r["filed"] for r in rs),
                      "strata": sorted({s for r in rs for s in FAMILIES[r["title_family"]]}),
                      "governing_law": next((r["governing_law"] for r in rs if r["governing_law"]), None),
                      "signed_year": first.signed_year(rs),
                      "answers": answers, "quotes": quotes})
    return units


def lean(a):
    """Which way the reader errs on the calibration draw, if it clearly errs one way."""
    yn, ny = a["reader_yes_expert_no"], a["reader_no_expert_yes"]
    if yn >= LEAN[1] and yn >= LEAN[0] * ny:
        return "over"
    if ny >= LEAN[1] and ny >= LEAN[0] * yn:
        return "under"
    return None


def lean_note(a):
    side = lean(a)
    if side == "over":
        return (f" LEANS HIGH: on the calibration draw the reader said yes where CUAD's experts said no "
                f"{a['reader_yes_expert_no']} times and the reverse {a['reader_no_expert_yes']}, so the "
                "figure is more likely too high than too low; its interval does not allow for that.")
    if side == "under":
        return (f" LEANS LOW: on the calibration draw the reader said no where CUAD's experts said yes "
                f"{a['reader_no_expert_yes']} times and the reverse {a['reader_yes_expert_no']}, so the "
                "figure is more likely too low than too high.")
    return ""


def yes_check_note(rows, strata, key):
    """The share of each stratum left if only the 'clear' rechecked yeses counted."""
    verdict = {r["lead"]: r["verdict"] for r in rows}
    tally = collections.Counter(r["verdict"] for r in rows)
    parts = []
    for s in ("licensing", "distribution-reseller"):
        us = strata[s]
        n = sum(1 for u in us if u["answers"][key] in (True, False))
        clear = sum(1 for u in us if u["answers"][key] is True and verdict.get(u["lead"]) == "clear")
        yes = sum(1 for u in us if u["answers"][key] is True)
        parts.append(f"{s} {clear / n:.1%} against {yes / n:.1%}")
    return (f" RECHECKED: every one of the {len(rows)} 'yes' answers was read again from its quote alone "
            f"(by a model, not a person; {YES_CHECK}): {tally['clear']} clear, {tally['arguable']} arguable, "
            f"{tally['not']} not. Counting only the clear ones: {'; '.join(parts)}: a rough floor for what the "
            "reader found, not a corrected figure. No count was changed.")


def build_positions(units, audit, pop):
    strata = {"all": units,
              "licensing": [u for u in units if "licensing" in u["strata"]],
              "distribution-reseller": [u for u in units if "distribution-reseller" in u["strata"]],
              **first.sample_strata(units)}
    positions = {}
    path = os.path.join(DATA, YES_CHECK)
    checked = _load(YES_CHECK)["fields"] if os.path.exists(path) else {}
    for key in audit["passed"]:
        _cat, twin, short, hyp = FIELDS[key]
        a = audit["fields"][key]
        per = {}
        for s, us in strata.items():
            yes = sum(1 for u in us if u["answers"][key] is True)
            no = sum(1 for u in us if u["answers"][key] is False)
            n = yes + no
            lo, hi = first.wilson_ci(yes, n)
            per[s] = {"n": n, "present": yes, "absent": no, "unclear_excluded": len(us) - n,
                      "prevalence": round(yes / n, 4) if n else None,
                      "wilson95": [round(lo, 4), round(hi, 4)]}
        pos = {"corpus": CORPUS_ID, "kind": "presence",
               "short_description": f"{short} (licence and distribution agreements, filed 2022 onward)",
               "hypothesis": hyp, "strata": per,
               "caveat": (f"MODEL-READ from a random sample: {len(units)} relationships out of about {pop} "
                          f"listed exhibits, so quote the interval. On {a['compared']} CUAD licence and "
                          "distribution contracts read blind under the same rubric the reader agreed with "
                          f"CUAD's experts on {a['agreement']:.0%} (95% interval "
                          f"{a['agreement_wilson95'][0]:.0%}-{a['agreement_wilson95'][1]:.0%}): "
                          f"{a['reader_yes_expert_no']} reader-yes/expert-no, {a['reader_no_expert_yes']} "
                          "reader-no/expert-yes, none adjudicated. The interval on the figure is sampling "
                          "error only. Agreements a public company filed as material, with many "
                          "drug and medical-product licences among them; not a sample of "
                          "all licence or distribution paper. Use the `licensing` or `distribution-reseller` "
                          "stratum, not `all`, which only mixes the two halves of the sample."
                          + lean_note(a)
                          + (yes_check_note(checked[key], strata, key) if key in checked else "")),
               "reader_check": {"agreement": a["agreement"], "compared": a["compared"],
                                "false_yes": a["reader_yes_expert_no"], "false_no": a["reader_no_expert_yes"]}}
        if lean(a):
            pos["reader_check"]["leans"] = "high" if lean(a) == "over" else "low"
        if twin:
            pos["see_also"] = twin
        exs, seen = [], set()
        clear = {r["lead"] for r in checked[key] if r["verdict"] == "clear"} if key in checked else None
        for u in sorted(units, key=lambda u: u["filed"], reverse=True):
            q = u["quotes"].get(key)
            if clear is not None and u["lead"] not in clear:
                continue
            if q and u["strata"][0] not in seen and not names_a_person(q["text"]):
                seen.add(u["strata"][0])
                exs.append({"doc_id": q["doc_id"], "stratum": u["strata"][0], "filer": u["filer"],
                            "text": q["text"]})
        if exs:
            pos["exemplars"] = exs
        positions[f"edgar-ld-{key.replace('_', '-')}"] = pos
    return positions, strata


def build(into):
    rd, calib = _load(READINGS), _load(CALIB)["readings"]
    manifest = _load("edgar-licdist-manifest.yaml")
    audit = first.audit_of(calib)
    audit["what"] = ("model reader compared with CUAD expert labels on licence and distribution contracts "
                     "read blind in the same batches as the EDGAR agreements")
    audit["limits"][-1] = ("The calibration draw is from CUAD titles naming a licence, distribution, a "
                           "reseller or a franchise: the same two families as the corpus.")
    readings = rd["readings"]
    units = relationships(readings)
    types = collections.Counter(r["agreement_type"] for r in readings)
    runs = collections.Counter(r.get("run", 1) for r in readings)
    draws = collections.Counter(r.get("draw", 1) for r in calib)
    # what the listing holds: the title screen's share of the downloaded sample, scaled up
    sampled, elig = manifest["exhibits_sampled"], len(eligible(manifest))
    sm = manifest["sampled"]
    listed = sum(sm["listed"].values())
    by_side = collections.Counter(r["side"] for r in eligible(manifest))
    pop = int(round(sum(sm["listed"][g] * by_side[g] / sm["downloaded"][g] for g in sm["listed"]), -1))
    audit["corpus"] = {"exhibits_listed": listed, "exhibits_downloaded": sampled,
                       "titled_licence_or_distribution_and_distinct": elig,
                       "estimated_such_exhibits_in_the_listing": pop,
                       "exhibits_read": len(readings), "exhibits_read_by_run": {str(k): v for k, v in sorted(runs.items())},
                       "by_reader_type": dict(types),
                       "relationships_with_governing_terms": len(units),
                       "present_answers_quote_not_found": sum(len(r["quotes_not_found"]) for r in readings)}
    with open(os.path.join(DATA, AUDIT), "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    positions, strata = build_positions(units, audit, pop)
    n = len(units)
    corpus = {
        "name": "EDGAR licence and distribution agreements, filed 2022 onward",
        "measurement": "model-extracted",
        "citation": (f"EX-10 exhibits filed on SEC EDGAR from {manifest['filed_from']} to "
                     f"{manifest['filed_to']}, listed by full-text search under the name of a licence or a "
                     "distribution agreement (exclusive, patent, software, trademark and technology licence; "
                     "licence and distribution; exclusive distribution, distributor, reseller, supply and "
                     f"distribution, franchise); a random sample screened by title and read under {RUBRIC}; "
                     "reader checked against CUAD (Hendrycks et al. 2021)"),
        "license": "facts extracted from public SEC filings; quotes are brief excerpts for audit",
        "n_documents": n,
        "contract_type": "signed licence, distribution, reseller and franchise agreements filed as material contracts (US filers)",
        "exhibits_read": len(readings),
        "fields_passed": len(audit["passed"]), "fields_failed": audit["failed"],
        "strata_definitions": {
            "all": f"All {n} relationships read: two half-samples side by side, not a population mix",
            "licensing": f"The exhibit's title names a licence (CUAD's rule for its licensing stratum), n={len(strata['licensing'])}",
            "distribution-reseller": "The exhibit's title names distribution, a reseller or a franchise (CUAD's rule), "
                                     f"n={len(strata['distribution-reseller'])}",
            **first.sample_definitions(strata["all"], roles=("licensee, distributor or franchisee", "licensor, supplier or franchisor"))},
        "calibration_notes": [
            f"A SAMPLE. Full-text search listed {listed} EX-10 exhibits containing one of the names; "
            f"{sampled} were downloaded: {sm['downloaded']['licence']} of the {sm['listed']['licence']} under a "
            f"licence name, drawn at random (seed {sm['seed']}), and all {sm['downloaded']['distribution']} "
            f"under a distribution name; {elig} of those are distinct exhibits "
            "whose own title names a licence or a distribution agreement (not an amendment), which puts "
            f"about {pop} such exhibits in the listing. {len(readings)} of them were read: {runs[1]} in a first "
            f"run, a seeded random {PER_SIDE} to a stratum, and {runs[2]} in a second, every other such "
            f"exhibit of at most {MAX_WORDS:,} words ({elig - len(readings)} longer ones were not read). A year whose search returned 10,000 hits is listed "
            "only to that limit, in the search's own order (see search_documents_total in the manifest).",
            "MODEL-READ: a model read each agreement in full under a fixed rubric using CUAD's own category "
            "definitions. Every 'present' rests on a quote found verbatim in the filed text; a 'present' whose "
            "quote was not found is not counted. 'Absent' has no quote behind it and is the weaker call.",
            f"The same readers read {audit['contracts']} CUAD licence and distribution contracts blind, "
            f"{draws[1]} with the first run (draw 1) and {draws[2]} with the second (draw 2). A field is in the "
            f"index only at {first.PASS_AGREEMENT:.0%} agreement with CUAD's experts over both draws, at "
            f"least {first.MIN_EXPERT_YES} contracts the experts marked, and at least {first.DRAW_FLOOR:.0%} "
            "on draw 2 alone, a rule set before the second run was read; withheld: "
            f"{', '.join(audit['failed']) or 'none'}. {audit['contracts']} contracts give each agreement rate "
            f"an interval of about {round(100 * 1.96 * math.sqrt(0.09 / max(1, audit['contracts'])))} points "
            "either way. Reader-expert disagreements were not adjudicated.",
            "Population: agreements a public company judged material enough to file. By a keyword count, about four in ten "
            "of the licences read are drug or medical-product licences; distribution includes franchise agreements, as CUAD's "
            "stratum does. Exhibits already listed by the technology searches (edgar-ex10-2022) were not taken.",
            "The unit is a relationship between two parties: several exhibits between them count once. "
            "Amendments and side letters filed without the governing terms are left out.",
            "Filers may omit terms under Item 601(b)(10)(iv); a clause with an omitted figure still counts as present.",
            *first.sample_notes(units, roles=("licensee, distributor or franchisee", "licensor, supplier or franchisor")),
            "The nearest like-for-like comparison is the same stratum of the cuad-* twin (same title rule), "
            "which is mostly older filings.",
        ],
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
    print(f"{len(readings)} exhibits read; {n} relationships ({len(strata['licensing'])} licensing, "
          f"{len(strata['distribution-reseller'])} distribution); {len(positions)} positions; "
          f"failed: {audit['failed']}")
    return units, audit, positions


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("prepare")
    pr.add_argument("--run", required=True)
    pr.add_argument("--cuad-json", required=True)
    pr.add_argument("--cache", default=".edgar-cache")
    pr.add_argument("--rest", action="store_true", help="the second run: everything the first sample left")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True, action="append", help="once per reading run, in order")
    c.add_argument("--cuad-json", required=True)
    b = sub.add_parser("build")
    b.add_argument("--into")
    args = ap.parse_args()
    if args.cmd == "prepare":
        prepare(args.run, args.cuad_json, args.cache, args.rest)
    elif args.cmd == "collect":
        collect(args.run, args.cuad_json)
    else:
        build(args.into)


if __name__ == "__main__":
    main()
