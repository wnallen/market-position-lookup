#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Playbook `market:` write-back (P4).

Annotates the user's YAML playbook suite with empirical market blocks drawn from
market-index.yaml, so the redliners can cite prevalence in Word comments and playbook
review can see which positions are aggressive vs market.

Three subcommands, deliberately separated so matching is always human-curated:

  suggest  Walk the suite with the SAME position-recognition heuristics as
           playbook-drift-auditor's inventory_positions.py (H1 tag-key / H2 ladder /
           H3 id+tag) and emit a mapping-file skeleton with ranked candidate market
           positions per playbook position. NOTHING is written to the playbooks.
  apply    Read a curated mapping.yaml and write a `market:` block into each mapped
           position record. Comment-preserving (ruamel round-trip); originals are
           never edited — annotated copies go to --out-dir. Idempotent: an existing
           `market:` block is replaced. Gated: INSUFFICIENT positions get
           status: insufficient and no citable numbers; contradiction-heavy NLI
           positions get status: caution.
  strip    Remove all `market:` blocks (round-trip back to a clean suite).

Usage:
  python3 annotate_playbook.py suggest --suite DIR --index market-index.yaml --out mapping-skeleton.yaml
  python3 annotate_playbook.py apply   --suite DIR --index market-index.yaml --mapping mapping.yaml --out-dir DIR2
  python3 annotate_playbook.py strip   --suite DIR --out-dir DIR2
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import yaml as pyyaml
from ruamel.yaml import YAML

ryaml = YAML()
ryaml.preserve_quotes = True
ryaml.width = 110

MIN_N = 30
MIN_DIST_N = 30
CONTRA_CAUTION = 0.15
MARKET_KEY = "market"
TOOL_TAG = "market-position-lookup"
# The query engine's own line (one wording, one place). It rides in every market block and
# in the write-back report, where the engine's footer never reaches; the write-back guide
# tells the redliners to carry it into any deliverable that cites a block.
from query_market import DISCLAIMER, bounded  # noqa: E402

# --- position recognition: mirrors playbook-drift-auditor/scripts/inventory_positions.py ---
TAG_VALUES = {"preferred", "fallback", "walkaway", "walk-away", "walk_away"}
TAG_KEYS = {"tag", "posture", "position", "stance"}
LADDER_KEYS = {"preferred", "fallback", "walk_away", "walkaway", "walk-away"}
ID_KEYS = ("id", "position_id", "pid")
NAME_KEYS = ("name", "title", "clause", "label", "heading")
STOP = {"the", "a", "an", "of", "to", "for", "on", "and", "or", "in", "by", "with", "period"}


def norm(v):
    return re.sub(r"[\s_\[\]-]", "", str(v)).lower()


def _get_ci(d, key):
    for k, v in d.items():
        if str(k).lower() == key:
            return v
    return None


def is_position(node):
    if not isinstance(node, dict):
        return False
    keys = {str(k).lower() for k in node}
    for k in TAG_KEYS & keys:
        val = _get_ci(node, k)
        if val is not None and norm(val) in {norm(t) for t in TAG_VALUES}:
            return True
    if len(LADDER_KEYS & keys) >= 2:
        return True
    if any(k in keys for k in ID_KEYS) and (keys & (TAG_KEYS | LADDER_KEYS)):
        return True
    return False


def best_id(node, path):
    for k in ID_KEYS + NAME_KEYS:
        v = _get_ci(node, k)
        if isinstance(v, (str, int)):
            return str(v)
    return path


MAX_DEPTH = 40             # no playbook nests this deep
MAX_NODES = 200_000        # nor holds this many values


def walk(node, path, out, depth=0, seen=None):
    """Every position block under `node`. A playbook is a file someone else may have written: YAML
    anchors let a few lines stand for billions of nodes, so a node reached a second time through
    an alias is not walked again, and the walk has a bound on its depth and on its size."""
    seen = {"ids": set(), "n": 0} if seen is None else seen
    if not isinstance(node, (dict, list)):
        return
    seen["n"] += 1
    if depth > MAX_DEPTH or seen["n"] > MAX_NODES:
        sys.exit("FATAL: the playbook is nested too deeply or is too large to read")
    if isinstance(node, dict) and is_position(node):     # a block shared through an alias is listed each time
        out.append((path, node))
        return
    if id(node) in seen["ids"]:
        return
    seen["ids"].add(id(node))
    if isinstance(node, dict):
        for k, v in node.items():
            walk(v, f"{path}.{k}" if path else str(k), out, depth + 1, seen)
    else:
        for i, v in enumerate(node):
            walk(v, f"{path}[{i}]", out, depth + 1, seen)


def suite_files(suite):
    p = Path(suite)
    if p.is_file():
        return [p]
    return sorted(list(p.rglob("*.yaml")) + list(p.rglob("*.yml")))


def tokens(s):
    return {t for t in re.split(r"[^a-z0-9]+", str(s).lower()) if len(t) > 2 and t not in STOP}


# ------------------------------------------------------------------ suggest
def cmd_suggest(args):
    ix = bounded(pyyaml.safe_load(Path(args.index).read_text()), "the index")
    market = {pid: p for pid, p in ix["positions"].items()
              if not ix["corpora"].get(p.get("corpus", ""), {}).get("census")}
    mtok = {pid: tokens(pid) | tokens(p.get("short_description", "")) | tokens(p.get("hypothesis", ""))
            for pid, p in market.items()}
    entries, total = [], 0
    for f in suite_files(args.suite):
        try:
            docs = [bounded(d, f"the playbook {f}") for d in pyyaml.safe_load_all(f.read_text())]
        except Exception as e:
            print(f"SKIP {f}: unparseable ({e})", file=sys.stderr)
            continue
        found = []
        for d in docs:
            walk(d, "", found)
        for path, node in found:
            total += 1
            ptok = tokens(best_id(node, path)) | tokens(path)
            for k in NAME_KEYS:
                v = _get_ci(node, k)
                if v:
                    ptok |= tokens(v)
            scored = sorted(((len(ptok & mt) / (len(ptok | mt) or 1), pid) for pid, mt in mtok.items()),
                            reverse=True)
            cands = [{"market_position": pid, "score": round(s, 3)} for s, pid in scored[:3] if s > 0.04]
            entries.append({
                "playbook_file": str(f), "yaml_path": path, "position_id": best_id(node, path),
                "market_position": None,   # <- curate: copy one candidate id here, or leave null to skip
                "stratum": "all",
                "candidates": cands or [{"note": "no plausible candidate — likely out of corpus"}],
            })
    out = {"generated": datetime.date.today().isoformat(),
           "curation_note": ("Human-curated mapping. For each entry, set market_position to ONE id "
                             "(usually from candidates) or leave null to skip. apply reads only "
                             "market_position/stratum; candidates and scores are ignored."),
           "mappings": entries}
    Path(args.out).write_text(pyyaml.safe_dump(out, sort_keys=False, allow_unicode=True, width=110))
    matched = sum(1 for e in entries if e["candidates"] and "score" in e["candidates"][0])
    print(f"Wrote {args.out}: {total} playbook positions found, {matched} with candidate suggestions. "
          "Curate market_position per entry before running apply.")
    return 0


# ------------------------------------------------------------------ market block
def build_block(ix, pid, stratum):
    """The market block for a position, or (None, error). Every block carries the disclaimer,
    the insufficient ones included: they return early from _build_block, so it is added here."""
    block, err = _build_block(ix, pid, stratum)
    if block is not None:
        block["disclaimer"] = DISCLAIMER
    return block, err


def _build_block(ix, pid, stratum):
    p = ix["positions"].get(pid)
    if p is None:
        return None, f"unknown market position: {pid}"
    s = p.get("strata", {}).get(stratum)
    if s is None:
        return None, f"{pid}: no stratum '{stratum}' (have: {', '.join(p['strata'])})"
    corpus = ix["corpora"][p["corpus"]]
    block = {
        "source": TOOL_TAG, "as_of": ix.get("built"), "position": pid,
        "corpus": p["corpus"], "stratum": stratum, "kind": p["kind"],
        # how the number was measured (expert-annotated / model-extracted / ...): travels
        # with the figure so a playbook consumer can never mistake a model-extracted or
        # declared figure for expert prevalence
        "measurement": corpus.get("measurement", "unstated (pre-1.2 index)"),
    }
    if p["kind"] in ("presence", "presence-nli"):
        if p["kind"] == "presence-nli":
            n = s["n"]
            contra = s.get("contradicted", 0) / n if n else 0
            prev, ci = s["prevalence_entailed"], s["wilson95_entailed"]
        else:
            n = s["n"]
            contra = 0.0
            prev, ci = s["prevalence"], s["wilson95"]
        block["n"] = n
        if n < MIN_N:
            block["status"] = "insufficient"
            block["note"] = f"n={n} below {MIN_N}: no citable market figure; do not quote in comments."
            return block, None
        block["prevalence"] = prev
        block["wilson95"] = ci
        if contra >= CONTRA_CAUTION:
            block["status"] = "caution"
            block["note"] = (f"{contra:.0%} of documents affirmatively contradict this position; "
                             "cite the split, not just the prevalence.")
        else:
            block["status"] = "ok"
        if s.get("not_applicable"):
            # conditional position: n is the applicable subset, and the qualification must
            # travel with the number or the figure reads as a share of all documents
            block["not_applicable"] = s["not_applicable"]
            block["note"] = (block.get("note", "") + " Conditional denominator: share of "
                             f"documents WITH the underlying provision ({s['not_applicable']} "
                             "not-applicable docs excluded); never quote against all "
                             "documents.").strip()
            block["status"] = "caution"
    elif p["kind"] == "distribution":
        n = s.get("n_parsed", 0)
        block["n"] = n
        if n < MIN_DIST_N:
            block["status"] = "insufficient"
            block["note"] = f"parsed n={n} below {MIN_DIST_N}: no citable distribution."
            return block, None
        block.update({"unit": s["unit"], "p25": s["p25"], "p50": s["p50"], "p75": s["p75"],
                      "coverage": s["coverage"], "status": "ok"})
        if s.get("coverage") is not None and s["coverage"] < 0.5:
            block["status"] = "caution"
            block["note"] = "percentiles describe the parseable subset only (coverage below 50%)."
    elif p["kind"] == "categorical":
        n = s.get("n", 0)
        counts = s.get("counts", {})
        block["n"] = n
        if n < MIN_N or not counts:
            block["status"] = "insufficient"
            block["note"] = f"n={n} below {MIN_N}: no citable breakdown."
            return block, None
        ranked = sorted(counts.items(), key=lambda kv: -kv[1])
        block["breakdown"] = {k: round(v / n, 4) for k, v in ranked}
        block["modal"] = ranked[0][0]
        block["modal_share"] = round(ranked[0][1] / n, 4)
        block["status"] = "ok"
        if block["modal_share"] < 0.5:
            block["status"] = "caution"
            block["note"] = (f"no majority formulation (modal '{ranked[0][0]}' at "
                             f"{block['modal_share']:.0%}); cite the spread, not the mode alone.")
    else:
        return None, f"{pid}: kind {p['kind']} not annotatable"
    if corpus.get("contract_type") == "saas vendor public terms":
        block["note"] = (block.get("note", "") +
                         " Describes vendors' OPENING paper, not negotiated outcomes.").strip()
    # A position-level caveat (e.g. cuad-cap-on-liability's "addresses liability limits,
    # not 'has a cap'") is a mandatory qualification: the query engine prints it on every
    # query, so a block that dropped it would let redliners cite the bare figure. Caution
    # status enforces the consumption rule that the note travels with the number.
    if p.get("caveat") and block.get("status") != "insufficient":
        block["note"] = (block.get("note", "") + " " + p["caveat"]).strip()
        block["status"] = "caution"
        if p.get("see_also"):
            block["see_also"] = p["see_also"]
    return block, None


def resolve_record(doc, yaml_path):
    """Follow a suggest-emitted path (dot keys + [i] list indexes) into a ruamel tree.

    A stale yaml_path (suite edited after suggest ran) must fail this one mapping entry,
    never the whole apply batch — so any resolution failure returns None rather than raising.
    """
    node = doc
    try:
        for part in re.findall(r"[^.\[\]]+|\[\d+\]", yaml_path):
            if part.startswith("["):
                node = node[int(part[1:-1])]
            else:
                if not isinstance(node, dict) or part not in node:
                    return None
                node = node[part]
    except (IndexError, TypeError, KeyError):
        return None
    return node if isinstance(node, dict) else None


def cmd_apply(args):
    ix = bounded(pyyaml.safe_load(Path(args.index).read_text()), "the index")
    mapping = bounded(pyyaml.safe_load(Path(args.mapping).read_text()), "the mapping")
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    by_file = {}
    for m in mapping.get("mappings", []):
        if m.get("market_position"):
            by_file.setdefault(m["playbook_file"], []).append(m)
    applied = skipped = errors = 0
    report = []
    suite_keys = {str(f) for f in suite_files(args.suite)}
    # A curated mapping whose playbook_file resolves to no file under --suite would otherwise be
    # dropped silently (apply reporting 0 written). This happens when suggest and apply are run
    # with differently-spelled --suite paths. Surface it as an error rather than a quiet no-op.
    for pf, ms in by_file.items():
        if pf not in suite_keys:
            for m in ms:
                errors += 1
                report.append({"path": m.get("yaml_path"), "playbook_file": pf,
                               "error": "playbook_file not found under --suite (path mismatch "
                                        "between suggest and apply?)"})
    for f in suite_files(args.suite):
        rel = Path(f).name if Path(args.suite).is_file() else Path(f).relative_to(args.suite)
        # One unparseable file in the suite must not abort the whole run (suggest already
        # tolerates this); report it and carry on with the rest.
        try:
            data = bounded(ryaml.load(Path(f).read_text()), f"the playbook {f}")
        except Exception as e:
            errors += 1
            report.append({"playbook_file": str(f), "error": f"unparseable YAML: {e}"})
            continue
        for m in by_file.get(str(f), []):
            rec = resolve_record(data, m["yaml_path"])
            if rec is None:
                errors += 1
                report.append({"path": m["yaml_path"], "error": "record not found at yaml_path"})
                continue
            block, err = build_block(ix, m["market_position"], m.get("stratum", "all"))
            if err:
                errors += 1
                report.append({"path": m["yaml_path"], "error": err})
                continue
            rec[MARKET_KEY] = block
            applied += 1
            if block["status"] != "ok":
                skipped += 1
            report.append({"path": m["yaml_path"], "market_position": m["market_position"],
                           "status": block["status"]})
        target = outdir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w") as fh:
            ryaml.dump(data, fh)
    Path(outdir / "market-writeback-report.json").write_text(json.dumps({
        "as_of": ix.get("built"), "applied": applied, "non_ok": skipped, "errors": errors,
        "detail": report, "disclaimer": DISCLAIMER}, indent=2))
    print(f"Annotated suite -> {outdir}: {applied} market blocks written "
          f"({skipped} non-ok status), {errors} errors. Report: market-writeback-report.json")
    return 1 if errors else 0


def cmd_strip(args):
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    removed = 0

    def scrub(node):
        nonlocal removed
        if isinstance(node, dict):
            blk = node.get(MARKET_KEY)
            if isinstance(blk, dict) and blk.get("source") == TOOL_TAG:
                del node[MARKET_KEY]
                removed += 1
            for v in node.values():
                scrub(v)
        elif isinstance(node, list):
            for v in node:
                scrub(v)

    skipped_files = 0
    for f in suite_files(args.suite):
        rel = Path(f).name if Path(args.suite).is_file() else Path(f).relative_to(args.suite)
        # strip is the reversal path: one unparseable file must not block un-annotating the rest.
        try:
            data = bounded(ryaml.load(Path(f).read_text()), f"the playbook {f}")
        except Exception as e:
            skipped_files += 1
            print(f"SKIP {f}: unparseable ({e})", file=sys.stderr)
            continue
        scrub(data)
        target = outdir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w") as fh:
            ryaml.dump(data, fh)
    suffix = f"; {skipped_files} file(s) skipped as unparseable" if skipped_files else ""
    print(f"Stripped {removed} market blocks -> {outdir}{suffix}")
    return 1 if skipped_files else 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("suggest")
    s1.add_argument("--suite", required=True)
    s1.add_argument("--index", required=True)
    s1.add_argument("--out", required=True)
    s2 = sub.add_parser("apply")
    s2.add_argument("--suite", required=True)
    s2.add_argument("--index", required=True)
    s2.add_argument("--mapping", required=True)
    s2.add_argument("--out-dir", required=True)
    s3 = sub.add_parser("strip")
    s3.add_argument("--suite", required=True)
    s3.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    return {"suggest": cmd_suggest, "apply": cmd_apply, "strip": cmd_strip}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
