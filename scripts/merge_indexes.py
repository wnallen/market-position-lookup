#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Merge schema-1.2 per-corpus index fragments into a single market-index.yaml.

Usage: python3 merge_indexes.py FRAGMENT [FRAGMENT ...] --out market-index.yaml
Hard-fails on schema mismatch, corpus-id collision, position-slug collision, or a corpus
with no declared measurement kind — the guard that keeps expert prevalence, model-extracted
figures, a census, and (future) declared or change-event layers from being presented as the
same kind of number. A 1.1 fragment must be rebuilt with the current builders.
"""
import argparse
import datetime
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import query_market as qm  # noqa: E402

# The six measurement kinds. 'declared' (heading-derived prevalence, e.g. LEDGAR) and
# 'change-event' (longitudinal terms tracking, e.g. Open Terms Archive) are reserved by the
# corpus roadmap (P7/P8) and validate here so those fragments need no schema bump later.
# 'pattern-read' is a fixed regular-expression reader whose agreement with an expert-labelled
# corpus is published on every position (EDGAR merger agreements, checked against MAUD).
VALID_MEASUREMENTS = {"expert-annotated", "model-extracted", "pattern-read", "census", "declared",
                      "change-event"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fragments", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    corpora, positions = {}, {}
    for path in args.fragments:
        with open(path) as f:
            frag = qm.bounded(yaml.safe_load(f), path)
        if not isinstance(frag, dict):
            sys.exit(f"FATAL: {path} is empty or not a YAML mapping")
        if frag.get("schema_version") != "1.2":
            sys.exit(f"FATAL: {path} is not schema 1.2 — rebuild the fragment with the "
                     "current builders (1.1 fragments predate measurement kinds)")
        if not isinstance(frag.get("corpora"), dict) or not isinstance(frag.get("positions"), dict):
            sys.exit(f"FATAL: {path} missing 'corpora' or 'positions' mapping")
        for cid, c in frag["corpora"].items():
            if cid in corpora:
                sys.exit(f"FATAL: corpus id collision: {cid}")
            if c.get("measurement") not in VALID_MEASUREMENTS:
                sys.exit(f"FATAL: corpus {cid} declares no valid measurement kind "
                         f"(got {c.get('measurement')!r}; need one of "
                         f"{sorted(VALID_MEASUREMENTS)})")
            # the census display exemptions (no CI, no n-gate) key off the census flag;
            # the two must agree or a corpus could claim census semantics without saying so
            if bool(c.get("census")) != (c["measurement"] == "census"):
                sys.exit(f"FATAL: corpus {cid}: census flag and measurement kind disagree")
            corpora[cid] = c
        for pid, p in frag["positions"].items():
            if pid in positions:
                sys.exit(f"FATAL: position slug collision: {pid}")
            if p.get("corpus") not in frag["corpora"]:
                sys.exit(f"FATAL: {pid} references unknown corpus {p.get('corpus')}")
            positions[pid] = p

    index = {
        "schema_version": "1.2",
        "corpora": corpora,
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(args.out, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    print(f"Wrote {args.out}: {len(positions)} positions across {len(corpora)} corpora "
          f"({', '.join(corpora)})")


if __name__ == "__main__":
    main()
