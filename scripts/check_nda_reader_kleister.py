#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The NDA reader's term, governing law and agreement year, checked against Kleister-NDA.

ContractNLI does not label an NDA's term or governing law, so the deal-NDA lens
(edgar-nda-tender-2022) ships its term figures with no agreement rate. Kleister-NDA
(Stanislawek et al., ICDAR 2021; github.com/applicaai/kleister-nda) is 540 NDAs from EDGAR
with human labels for party, jurisdiction, effective date and term. Sixty of its labelled
documents were read blind under the same fixed rubric (references/nda-reading-rubric.md) and
the three fields the rubric shares with Kleister-NDA were compared.

Kleister-NDA's repository states no licence. Nothing of it is bundled: not its text, and not
its labels. The committed readings hold the document's file name in that repository, what
the reader recorded, and whether each field matched; `score` needs a checkout at the pinned
commit to recompute them.

    python3 scripts/check_nda_reader_kleister.py prepare --kleister <checkout> --run <dir>
    python3 scripts/check_nda_reader_kleister.py collect --kleister <checkout> --run <dir>
    python3 scripts/check_nda_reader_kleister.py score

Rules fixed before any reading was scored:
  * the draw: 30 documents at random from those Kleister-NDA gives a term and 30 from those it
    does not, out of its train and dev-0 sets (test labels are not published), seed 20261219;
  * governing law: the reader's value and Kleister's jurisdiction name the same place after
    case and punctuation are dropped; a document where either side names none is compared as
    "none"; a reader's "multiple" never matches;
  * agreement year: the reader's year equals the year of Kleister's effective date, over
    documents where Kleister gives one;
  * term stated: the reader's term.stated against whether Kleister gives a term;
  * term length: over documents where both give one, the reader's months equal Kleister's
    term converted to months (a year is 12, a day 1/30.4375), to within half a month;
  * a term whose quote is not found verbatim in the text is not counted either way;
  * Kleister defines term as "length of the legal contract as expressed in the document";
    the rubric records when the confidentiality obligations end, adding a survival period.
    The two can differ on the same correct reading; the rate is reported as measured and
    the term fields are not called checked on the strength of it.
"""
import argparse
import datetime
import hashlib
import json
import lzma
import math
import os
import random
import re
import sys
import textwrap

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
SEED = 20261219
PER_STRATUM = 30
BATCH = 10
COMMIT = "c2c7bf069b919bfb618b268fda2a2c079c0db316"
PASS_AGREEMENT = 0.90
REVIEW = ("Governing law and agreement year pass. The two term fields do not, and the check cannot certify them: in all six length disagreements the reader's quote states the period it recorded for the confidentiality obligations (a survival or per-disclosure period) while Kleister-NDA's label is the shorter contract term; in the eight reader-yes cases Kleister-NDA gives no term though the reader quoted one; the two reader-no cases are agreements with an individual. Reviewed by one model on 2026-12-19, not adjudicated. No index figure or caveat was changed.")  # noqa: E501
UNIT_MONTHS = {"year": 12.0, "month": 1.0, "day": 1 / 30.4375, "week": 7 / 30.4375}


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(max(0.0, (c - h) / d), 4), round(min(1.0, (c + h) / d), 4)]


def _norm(s):
    return re.sub(r"\s+", " ", s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')).strip().lower()


def _place(s):
    return re.sub(r"[^a-z]", "", (s or "").lower().replace("state of", "").replace("commonwealth of", ""))


def kleister(path):
    """Labelled documents: file name -> {text, gold}."""
    docs = {}
    for split in ("train", "dev-0"):
        with lzma.open(os.path.join(path, split, "in.tsv.xz"), "rt", encoding="utf-8") as fh:
            rows = [ln.rstrip("\n").split("\t") for ln in fh]
        with open(os.path.join(path, split, "expected.tsv"), encoding="utf-8") as fh:
            gold = [ln.split() for ln in fh]
        assert len(rows) == len(gold)
        for r, g in zip(rows, gold):
            kv = {}
            for item in g:
                k, v = item.split("=", 1)
                kv.setdefault(k, []).append(v)
            docs[r[0]] = {"split": split, "text": r[5].replace("\\n", "\n").replace("\\t", " "), "gold": kv}
    return docs


def gold_months(kv):
    t = (kv.get("term") or [None])[0]
    if not t:
        return None
    m = re.fullmatch(r"([\d.]+)_(year|month|day|week)s?", t)
    return round(float(m.group(1)) * UNIT_MONTHS[m.group(2)], 2) if m else None


def draw(docs):
    names = sorted(docs)
    rng = random.Random(SEED)
    with_term = [n for n in names if "term" in docs[n]["gold"]]
    without = [n for n in names if "term" not in docs[n]["gold"]]
    chosen = rng.sample(with_term, PER_STRATUM) + rng.sample(without, PER_STRATUM)
    rng.shuffle(chosen)
    return chosen


def prepare(kl, run):
    docs = kleister(kl)
    keymap = {}
    for i, name in enumerate(draw(docs)):
        batch, doc = f"b{i // BATCH + 1:02d}", f"doc_{i + 1:03d}"
        os.makedirs(os.path.join(run, batch, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, batch, "out"), exist_ok=True)
        with open(os.path.join(run, batch, "docs", doc + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in docs[name]["text"].split("\n")))
        keymap[doc] = {"file": name, "batch": batch}
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    print(f"{run}: {len(keymap)} documents in {len(keymap) // BATCH} batches")


def collect(kl, run):
    docs = kleister(kl)
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    out, missing = [], []
    for doc, meta in sorted(keymap.items()):
        p = os.path.join(run, meta["batch"], "out", doc + ".json")
        if not os.path.exists(p):
            missing.append(doc)
            continue
        with open(p, encoding="utf-8") as fh:
            raw = json.load(fh)
        with open(os.path.join(run, meta["batch"], "docs", doc + ".txt"), encoding="utf-8") as fh:
            ntext = _norm(fh.read())

        def found(q):
            return bool(q) and len(q) >= 20 and _norm(q) in ntext

        g = docs[meta["file"]]["gold"]
        t = raw.get("term") or {}
        if t.get("stated") is True:
            if found(t.get("quote")):
                m = t.get("months")
                term = {"stated": True,
                        "months": m if isinstance(m, (int, float)) and not isinstance(m, bool) else None}
            else:
                term = {"stated": None}
        else:
            term = {"stated": False if t.get("stated") is False else None}
        gl = raw.get("governing_law")
        if gl and gl != "multiple" and not found(raw.get("governing_law_quote")):
            gl = None
        gj = (g.get("jurisdiction") or [None])[0]
        gy = (g.get("effective_date") or [None])[0]
        gm = gold_months(g)
        row = {"file": meta["file"], "split": docs[meta["file"]]["split"],
               "drawn_as": "kleister-term" if "term" in g else "kleister-no-term",
               "reader_document_type": raw.get("document_type"),
               "governing_law": gl, "agreement_year": raw.get("agreement_year"), "term": term,
               "matches": {
                   "governing_law": None if gl == "multiple" and not gj else _place(gl) == _place(gj),
                   "agreement_year": (raw.get("agreement_year") == int(gy[:4])) if gy else None,
                   "term_stated": None if term["stated"] is None else term["stated"] == ("term" in g),
                   "term_months": (abs(term["months"] - gm) <= 0.5)
                   if term.get("months") is not None and gm is not None else None}}
        out.append(row)
    sha = {}
    for split in ("train", "dev-0"):
        with open(os.path.join(kl, split, "expected.tsv"), "rb") as fh:
            sha[split + "/expected.tsv"] = hashlib.sha256(fh.read()).hexdigest()
    head = {"what": "sixty Kleister-NDA documents read blind under the fixed NDA rubric; each field the rubric "
                    "shares with Kleister-NDA's labels marked as matching them or not. Kleister-NDA states no "
                    "licence, so neither its text nor its labels are reproduced here",
            "source": {"repository": "applicaai/kleister-nda", "commit": COMMIT, "sha256": sha,
                       "citation": "Stanislawek et al., Kleister: Key Information Extraction Datasets Involving "
                                   "Long Documents with Complex Layouts, ICDAR 2021 (arXiv:2105.05796)"},
            "rubric": "references/nda-reading-rubric.md",
            "read": datetime.date.today().isoformat(),
            "reader": "a general-purpose model, one batch of ten documents per run, neutral file names",
            "draw": f"{PER_STRATUM} with a Kleister term and {PER_STRATUM} without, at random from train and "
                    f"dev-0 (seed {SEED})",
            "matches": "true or false against Kleister-NDA's label; null = not comparable under the rules in "
                       "scripts/check_nda_reader_kleister.py",
            "documents": len(out), "readings": out}
    with open(os.path.join(DATA, "nda-kleister-readings.yaml"), "w") as fh:
        yaml.safe_dump(head, fh, sort_keys=False, width=110, allow_unicode=True)
    print(f"{len(out)} readings collected; missing: {missing}")


def score(write=True):
    with open(os.path.join(DATA, "nda-kleister-readings.yaml")) as fh:
        d = yaml.safe_load(fh)
    rs = d["readings"]
    fields = {}
    for f in ("governing_law", "agreement_year", "term_stated", "term_months"):
        v = [r["matches"][f] for r in rs if r["matches"][f] is not None]
        k = sum(v)
        fields[f] = {"compared": len(v), "agreed": k, "agreement": round(k / len(v), 4) if v else None,
                     "agreement_wilson95": wilson_ci(k, len(v)),
                     "passes": bool(v) and k / len(v) >= PASS_AGREEMENT}
    ts = [r for r in rs if r["matches"]["term_stated"] is not None]
    fields["term_stated"]["reader_yes_kleister_no"] = sum(
        1 for r in ts if r["term"]["stated"] and r["drawn_as"] == "kleister-no-term")
    fields["term_stated"]["reader_no_kleister_yes"] = sum(
        1 for r in ts if not r["term"]["stated"] and r["drawn_as"] == "kleister-term")
    deal = [r for r in rs if r["reader_document_type"] == "deal-nda"]
    sub = {}
    for f in ("term_stated", "term_months"):
        v = [r["matches"][f] for r in deal if r["matches"][f] is not None]
        sub[f] = {"compared": len(v), "agreed": sum(v), "agreement_wilson95": wilson_ci(sum(v), len(v))}
    types = {}
    for r in rs:
        types[r["reader_document_type"]] = types.get(r["reader_document_type"], 0) + 1
    audit = {"what": "the NDA reader's governing law, agreement year and term compared with Kleister-NDA's "
                     "human labels on documents read blind under the fixed rubric",
             "source": d["source"], "documents": len(rs), "draw": d["draw"],
             "pass_rule": f"agreement of at least {PASS_AGREEMENT:.0%} on the compared documents; set before "
                          "the readings were scored",
             "limits": [
                 "Kleister-NDA's term is the length of the contract; the rubric's is when the confidentiality "
                 "obligations end, with any survival period added. A correct reading can differ from the label.",
                 "The draw is half documents with a Kleister term and half without, so the rates are not those "
                 "of a random Kleister document.",
                 "Kleister-NDA's documents are older EDGAR exhibits and include employee and commercial "
                 "confidentiality agreements; the corpus is deal agreements filed in tender offers since 2022.",
                 "Sixty documents: an agreement rate near 90% carries roughly plus or minus 8 points."],
             "reader_type_call": types, "fields": fields, "reader_called_deal_nda": sub,
             "reading_of_the_result": REVIEW}
    if not write:
        return audit
    with open(os.path.join(DATA, "nda-kleister-audit.json"), "w") as fh:
        json.dump(audit, fh, indent=1)
        fh.write("\n")
    for f, a in fields.items():
        print(f"{f:16s} {a['agreed']}/{a['compared']} = {a['agreement']}  {a['agreement_wilson95']}  "
              f"{'PASS' if a['passes'] else 'fail'}")
    return audit


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "collect"):
        p = sub.add_parser(name)
        p.add_argument("--kleister", required=True)
        p.add_argument("--run", required=True)
    sub.add_parser("score")
    a = ap.parse_args()
    if a.cmd == "prepare":
        prepare(a.kleister, a.run)
    elif a.cmd == "collect":
        collect(a.kleister, a.run)
    else:
        score()


if __name__ == "__main__":
    sys.exit(main())
