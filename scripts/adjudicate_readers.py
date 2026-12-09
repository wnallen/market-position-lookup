#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Every disagreement between a model reader and the experts, read again against the text.

The model-read lenses are admitted on agreement with expert labels (CUAD for the signed
services and technology lens, ContractNLI for the tender-offer NDA lens). Where reader and
expert differ, the audits said only that it "can be a reader error or a clause the annotators
did not mark". This reads each such cell again, so the two can be told apart, and so the
reader's misses and false finds can be measured separately instead of as one agreement rate.

  cells     list the disagreement cells in the committed calibration files (no network)
  prepare   lay the cells out for adjudicators: one case per document, the corpus text, the
            definition, and for each cell the answers in dispute
  collect   take one adjudicator's answers, check every quote against the text, and write
            them into data/reader-adjudication.yaml

    python3 scripts/adjudicate_readers.py cells
    python3 scripts/adjudicate_readers.py prepare --lens ex10 --cuad-json CUADv1.json --run DIR
    python3 scripts/adjudicate_readers.py prepare --lens nda --contract-nli DIR --run DIR
    python3 scripts/adjudicate_readers.py collect --lens ex10 --run DIR --adjudicator a|b [--model NAME]

The builders (build_index_ex10_edgar.py, build_index_nda_edgar.py) read the adjudication file
when it is there and apply the rules below; without it they build as before.

Rules fixed on 2026-12-04, after the raw error tables were published (they are in the audits
of v0.30.0) and before any cell was adjudicated:

  * EVERY cell is adjudicated, on fields that passed and fields that failed alike.
  * TWO adjudicators work apart. Each is given the document, the definition quoted from the
    rubric, and the answers in dispute; neither is told which answer is the reader's and which
    the experts'. Where the experts marked a passage it is shown as "a passage one reader
    marked", because whether that passage meets the definition is the question.
  * An adjudicator answers for itself: for CUAD present / absent / unclear, for ContractNLI one
    of the three labels or unclear. A `present`, `Entailment` or `Contradiction` needs a quote
    found verbatim in the document; without it the answer is not counted.
  * VERDICT. `reader` only when both adjudicators give the reader's answer; `expert` when both
    give the experts'; anything else is `unclear`.
  * THE ADJUDICATED REFERENCE is the experts' labels, changed only in the cells whose verdict
    is `reader`. An `unclear` cell keeps the experts' label.
  * GATE (can only withhold). A field that passed the agreement rule stays in the index only
    if, on the adjudicated reference, the reader's sensitivity and specificity are each at
    least 0.80. For ContractNLI the same is asked of each published share: Entailment against
    the rest, and addressed (Entailment or Contradiction) against NotMentioned.
  * NOTHING IS ADMITTED by adjudication. A field that failed the agreement rule and would pass
    on the adjudicated reference is reported as such and stays out: the adjudicators are
    models, and moving a line the experts drew is a decision for a person.
  * ADJUSTED FIGURE. Each indexed figure gains a reader-adjusted estimate
    (scripts/reader_error.py): the Rogan-Gladen correction on the adjudicated reference, with
    an interval that is the envelope of the Lang-Reiczigel intervals on the experts' reference
    and on the adjudicated one. The raw figure and its Wilson interval do not change.
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys
import textwrap

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(DATA, "reader-adjudication.yaml")
CLASS_FLOOR = 0.80
BATCH_CASES, BATCH_WORDS = 6, 60000
LENSES = {"ex10": ("ex10-calibration-readings.yaml", "references/ex10-reading-rubric.md"),
          "nda": ("nda-calibration-readings.yaml", "references/nda-reading-rubric.md")}
NLI = ("Entailment", "Contradiction", "NotMentioned")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def _norm(s):
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = s.replace("–", "-").replace("—", "-").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def definitions(lens):
    """{key: definition} from the rubric's table, so adjudicators judge by the reader's words."""
    out = {}
    with open(os.path.join(HERE, "..", LENSES[lens][1]), encoding="utf-8") as fh:
        for ln in fh:
            m = re.match(r"\|\s*`([a-z0-9_-]+)`\s*\|\s*(.+?)\s*\|\s*$", ln)
            if m:
                out[m.group(1)] = m.group(2)
    return out


def cells(lens):
    """[(document key, field, reader answer, expert answer)] for every disagreement."""
    out = []
    for r in load(os.path.join(DATA, LENSES[lens][0]))["readings"]:
        if lens == "ex10":
            for k, a in r["answers"].items():
                if a is not None and a != r["expert"][k]:
                    out.append((r["title"], k, a, r["expert"][k]))
        else:
            for k, a in r["labels"].items():
                if a is not None and a != r["expert"][k]:
                    out.append((str(r["doc_id"]), k, a, r["expert"][k]))
    return out


def _say(lens, v):
    return ("present" if v else "absent") if lens == "ex10" else v


def prepare(lens, run, cuad_json=None, cnli_dir=None):
    defs = definitions(lens)
    todo = collections.defaultdict(list)
    for doc, field, a, g in cells(lens):
        todo[doc].append((field, a, g))
    texts, marked = {}, {}
    if lens == "ex10":
        with open(cuad_json) as fh:
            cuad = {d["title"]: d for d in json.load(fh)["data"]}
        sys.path.insert(0, HERE)
        import build_index_ex10_edgar as ex10
        cats = {k: v[0] for k, v in ex10.FIELDS.items()}
        for doc in todo:
            para = cuad[doc]["paragraphs"][0]
            texts[doc] = para["context"]
            qas = {qa["id"].split("__")[-1]: qa["answers"] for qa in para["qas"]}
            marked[doc] = {k: [a["text"] for a in qas[cats[k]]] for k in cats}
    else:
        for split in ("train", "dev", "test"):
            with open(os.path.join(cnli_dir, split + ".json"), encoding="utf-8") as fh:
                for d in json.load(fh)["documents"]:
                    if str(d["id"]) in todo:
                        texts[str(d["id"])] = d["text"]
                        ann = d["annotation_sets"][0]["annotations"]
                        marked[str(d["id"])] = {
                            k: [d["text"][d["spans"][i][0]:d["spans"][i][1]] for i in v.get("spans", [])]
                            for k, v in ann.items()}
    order = sorted(todo, key=lambda d: (len(texts[d].split()), d))
    cases, keymap, batch, load_ = [], {}, 1, [0, 0]
    for i, doc in enumerate(order):
        words = len(texts[doc].split())
        if load_[0] and (load_[0] >= BATCH_CASES or load_[1] + words > BATCH_WORDS):
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + words]
        b, name = f"b{batch:02d}", f"case_{i + 1:03d}"
        for sub in ("docs", "out_a", "out_b"):
            os.makedirs(os.path.join(run, b, sub), exist_ok=True)
        with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                               for ln in texts[doc].split("\n")))
        qs = []
        for field, a, g in sorted(todo[doc]):
            key = field if lens == "ex10" else field.replace("nda-", "nda_")
            q = {"field": field, "definition": defs.get(field) or defs.get(key, ""),
                 # in a fixed order that does not depend on who said what
                 "answers_in_dispute": sorted({_say(lens, a), _say(lens, g)})}
            spans = [s for s in marked[doc].get(field, []) if s.strip()]
            if spans:
                q["a_passage_one_reader_marked"] = spans[:4]
            qs.append(q)
        cases.append({"case": name, "batch": b, "file": f"{b}/docs/{name}.txt", "questions": qs})
        keymap[name] = {"doc": doc, "batch": b}
    for b in sorted({c["batch"] for c in cases}):
        with open(os.path.join(run, b, "cases.json"), "w") as fh:
            json.dump([c for c in cases if c["batch"] == b], fh, indent=1, ensure_ascii=False)
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    print(f"{lens}: {sum(len(c['questions']) for c in cases)} cells in {len(cases)} documents, {batch} batches")


def collect(lens, run, who, model=None):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    adj = load(OUT) if os.path.exists(OUT) else {
        "what": "every cell on which a model reader and the corpus's experts differ on the calibration "
                "documents, answered again against the text by two adjudicators working apart",
        "rules": "scripts/adjudicate_readers.py (docstring), fixed 2026-12-04 before any cell was read",
        "answer_values": "an adjudicator's own answer; a present, Entailment or Contradiction whose "
                         "quote was not found verbatim in the document is null and counts for nobody",
        "lenses": {}}
    L = adj["lenses"].setdefault(lens, {"adjudicators": {}, "cells": []})
    L["adjudicators"][who] = {"model": model, "read": datetime.date.today().isoformat()}
    known = {(c["doc"], c["field"]): c for c in L["cells"]}
    for doc, field, a, g in cells(lens):
        known.setdefault((doc, field), {"doc": doc, "field": field,
                                        "reader": _say(lens, a), "expert": _say(lens, g)})
    allowed = ("present", "absent", "unclear") if lens == "ex10" else NLI + ("unclear",)
    n = bad = 0
    for name, meta in sorted(keymap.items()):
        path = os.path.join(run, meta["batch"], "out_" + who, name + ".json")
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            raw = json.load(fh)
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = _norm(fh.read())
        for field, ans in (raw.get("answers") or {}).items():
            c = known.get((meta["doc"], field))
            if c is None:
                continue
            value, quote = ans.get("answer"), ans.get("quote") or ""
            ok = len(quote) >= 20 and _norm(quote) in ntext
            if value not in allowed or (value in ("present", "Entailment", "Contradiction") and not ok):
                value, bad = None, bad + 1
            c[who] = {"answer": value, **({"quote": re.sub(r"\s+", " ", quote).strip()} if ok else {}),
                      **({"reason": str(ans["reason"])[:300]} if ans.get("reason") else {})}
            n += 1
    for c in known.values():
        c["verdict"] = verdict(c)
    L["cells"] = sorted(known.values(), key=lambda c: (c["doc"], c["field"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        yaml.safe_dump(adj, fh, sort_keys=False, allow_unicode=True, width=110)
    v = collections.Counter(c["verdict"] for c in L["cells"])
    print(f"{lens} adjudicator {who}: {n} answers taken, {bad} not counted; verdicts so far {dict(v)}")


def verdict(cell):
    """reader | expert | unclear | None (not yet answered by both)."""
    if "a" not in cell or "b" not in cell:
        return None
    a, b = cell["a"]["answer"], cell["b"]["answer"]
    if a == b == cell["reader"]:
        return "reader"
    if a == b == cell["expert"]:
        return "expert"
    return "unclear"


def verdicts(lens):
    """{(doc, field): verdict} from the committed file; {} when there is none or it is partial."""
    if not os.path.exists(OUT):
        return {}
    L = load(OUT)["lenses"].get(lens)
    if not L:
        return {}
    out = {(c["doc"], c["field"]): c.get("verdict") for c in L["cells"]}
    want = {(d, f) for d, f, _, _ in cells(lens)}
    if set(out) != want or any(v is None for v in out.values()):
        return {}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cells")
    p = sub.add_parser("prepare")
    p.add_argument("--lens", choices=sorted(LENSES), required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--cuad-json")
    p.add_argument("--contract-nli")
    c = sub.add_parser("collect")
    c.add_argument("--lens", choices=sorted(LENSES), required=True)
    c.add_argument("--run", required=True)
    c.add_argument("--adjudicator", choices=("a", "b"), required=True)
    c.add_argument("--model")
    args = ap.parse_args()
    if args.cmd == "cells":
        for lens in sorted(LENSES):
            cs = cells(lens)
            by = collections.Counter(f for _, f, _, _ in cs)
            print(f"{lens}: {len(cs)} cells in {len({d for d, _, _, _ in cs})} documents")
            for f, k in sorted(by.items(), key=lambda kv: -kv[1]):
                print(f"    {f}: {k}")
    elif args.cmd == "prepare":
        prepare(args.lens, args.run, args.cuad_json, args.contract_nli)
    else:
        collect(args.lens, args.run, args.adjudicator, args.model)


if __name__ == "__main__":
    main()
