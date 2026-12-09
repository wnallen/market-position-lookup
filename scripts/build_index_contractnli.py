#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build market-index.yaml from the raw ContractNLI dataset (train/dev/test JSON).

Offline builder — run once per index refresh, not at query time.

Usage:
    python3 build_index_contractnli.py --data-dir /path/to/contract-nli \
        --out ../data/market-index.yaml

Source: ContractNLI (Koreeda & Manning, Findings of EMNLP 2021), CC BY 4.0,
607 NDAs x 17 hypotheses, each labeled Entailment / Contradiction / NotMentioned.
"""
import argparse
import datetime
import json
import math
import os
import re
import sys

import yaml

from personal_data import names_a_person  # noqa: E402

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "contractnli-v1"

# Strata: document_type. sec-text and sec-html are both SEC-filed exhibits -> one stratum.
STRATA = {
    "all": lambda dt: True,
    "web-form": lambda dt: dt == "search-pdf",
    "sec-filed": lambda dt: dt in ("sec-text", "sec-html"),
}

EXEMPLAR_MIN = 120     # chars — skip fragments
EXEMPLAR_MAX = 420     # chars — keep the index compact
EXEMPLARS_PER_POSITION = 3
CLAUSE_RE = re.compile(r"\b(shall|agrees?|will|must|may not)\b", re.I)

# Exemplar relevance scoring. Gold evidence spans are annotated per document, not ranked for
# quotability: a span can entail the hypothesis obliquely (a non-circumvention clause entails
# no-solicitation) while being a poor thing to quote as "market language" for the position.
# Score spans by stemmed-token overlap with the hypothesis so the covenant that names the
# concept beats an oblique entailment. Ecosystem-generic NDA words are excluded from stems:
# they appear in every hypothesis and every clause, so they carry no signal.
EX_STOP = {"the", "and", "that", "this", "with", "from", "any", "all", "its", "their",
           "shall", "will", "must", "not", "may", "some", "upon", "party", "parties",
           "information", "confidential", "disclosing", "receiving", "agreement"}


def stem_set(text):
    return {t[:6] for t in re.split(r"[^a-z0-9]+", text.lower())
            if len(t) >= 4 and t not in EX_STOP}


def stratum_of(document_type):
    return "web-form" if document_type == "search-pdf" else "sec-filed"


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple:
    """Wilson score interval for a binomial proportion, 95% by default."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def load_documents(data_dir: str) -> tuple:
    docs, labels = [], None
    for split in ("train.json", "dev.json", "test.json"):
        path = os.path.join(data_dir, split)
        with open(path) as f:
            d = json.load(f)
        docs.extend(d["documents"])
        if labels is None:
            labels = d["labels"]
        elif set(labels) != set(d["labels"]):
            sys.exit(f"FATAL: hypothesis set differs across splits ({split})")
    return docs, labels


def clean_span(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def build(data_dir: str, out_path: str) -> None:
    docs, labels = load_documents(data_dir)
    n_docs = len(docs)
    if n_docs != 607:
        sys.exit(f"FATAL: expected 607 documents, found {n_docs} — corpus is not the published ContractNLI release")

    positions = {}
    for hyp_id, meta in sorted(labels.items()):
        per_stratum = {}
        exemplars = []
        for stratum, pred in STRATA.items():
            counts = {"Entailment": 0, "Contradiction": 0, "NotMentioned": 0}
            for doc in docs:
                if not pred(doc["document_type"]):
                    continue
                ann = doc["annotation_sets"][0]["annotations"].get(hyp_id)
                if ann is None:
                    sys.exit(f"FATAL: doc {doc['id']} missing annotation for {hyp_id}")
                counts[ann["choice"]] += 1
            n = sum(counts.values())
            k_ent = counts["Entailment"]
            k_addr = counts["Entailment"] + counts["Contradiction"]
            lo_e, hi_e = wilson_ci(k_ent, n)
            lo_a, hi_a = wilson_ci(k_addr, n)
            per_stratum[stratum] = {
                "n": n,
                "entailed": k_ent,
                "contradicted": counts["Contradiction"],
                "silent": counts["NotMentioned"],
                "prevalence_entailed": round(k_ent / n, 4) if n else None,
                "wilson95_entailed": [round(lo_e, 4), round(hi_e, 4)],
                "prevalence_addressed": round(k_addr / n, 4) if n else None,
                "wilson95_addressed": [round(lo_a, 4), round(hi_a, 4)],
            }

        # Exemplars: shortest clean entailed evidence spans, drawn from all docs.
        candidates = []
        for doc in docs:
            ann = doc["annotation_sets"][0]["annotations"][hyp_id]
            if ann["choice"] != "Entailment":
                continue
            for span_idx in ann.get("spans", []):
                s, e = doc["spans"][span_idx]
                text = clean_span(doc["text"][s:e])
                if (EXEMPLAR_MIN <= len(text) <= EXEMPLAR_MAX
                        and CLAUSE_RE.search(text)
                        and text[0].isupper()
                        and text[-1] in ".;"
                        and not names_a_person(text)):
                    candidates.append({
                        "text": text,
                        "doc_id": doc["id"],
                        "file_name": doc["file_name"],
                        "document_type": doc["document_type"],
                        "source_url": doc.get("url", ""),
                    })
        # Rank by hypothesis relevance (covenant shape early in the span is a small bonus,
        # length a small penalty), keep one span per document, and guarantee each stratum
        # contributes an exemplar when it has one — the query layer surfaces the exemplar
        # matching the stratum being quoted first.
        hyp_stems = stem_set(meta["hypothesis"]) | stem_set(meta["short_description"])
        for c in candidates:
            rel = len(stem_set(c["text"]) & hyp_stems) / max(1, len(hyp_stems))
            bonus = 0.5 if CLAUSE_RE.search(c["text"][:100]) else 0.0
            c["_score"] = 3.0 * rel + bonus - len(c["text"]) / 1000.0
        best_per_doc = {}
        for c in sorted(candidates, key=lambda x: (-x["_score"], len(x["text"]))):
            best_per_doc.setdefault(c["doc_id"], c)
        pool = sorted(best_per_doc.values(), key=lambda x: (-x["_score"], len(x["text"])))
        used = set()
        for target in ("sec-filed", "web-form"):
            for c in pool:
                if stratum_of(c["document_type"]) == target and c["doc_id"] not in used:
                    exemplars.append(c)
                    used.add(c["doc_id"])
                    break
        for c in pool:
            if len(exemplars) >= EXEMPLARS_PER_POSITION:
                break
            if c["doc_id"] not in used:
                exemplars.append(c)
                used.add(c["doc_id"])
        exemplars.sort(key=lambda x: -x["_score"])
        for c in exemplars:
            c["stratum"] = stratum_of(c["document_type"])
            del c["_score"]

        positions[hyp_id] = {
            "corpus": CORPUS_ID,
            "kind": "presence-nli",
            "short_description": meta["short_description"],
            "hypothesis": meta["hypothesis"],
            "strata": per_stratum,
            "exemplars": exemplars,
        }

    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "ContractNLI",
            "measurement": "expert-annotated",
            "citation": ("Koreeda, Y. & Manning, C. D., 'ContractNLI: A Dataset for "
                         "Document-level Natural Language Inference for Contracts', "
                         "Findings of EMNLP 2021"),
            "license": "CC BY 4.0",
            "n_documents": n_docs,
            "contract_type": "nda",
            "calibration_notes": [
                "Corpus skews toward shorter, simpler forms (web-sourced and SEC-filed NDAs); prevalence is a FLOOR for sophisticated B2B practice.",
                "Corpus mixes one-way and mutual NDAs; mutuality-specific positions are not captured.",
                "Documents were collected c. 2021; positions that emerged later (e.g., AI-training carve-outs) are absent by construction, not by market rejection.",
            ],
            "strata_definitions": {
                "all": "All 607 documents",
                "web-form": "document_type == search-pdf (NDAs found via web search — typical of forms exchanged in ordinary commercial practice)",
                "sec-filed": "document_type in (sec-text, sec-html) (NDAs filed as SEC exhibits — skew toward material, negotiated public-company agreements)",
            },
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    total_labels = sum(p["strata"]["all"]["n"] for p in positions.values())
    print(f"Wrote {out_path}: {len(positions)} positions, {n_docs} docs, {total_labels} labels")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.data_dir, args.out)
