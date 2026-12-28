#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Does the shipped index follow from its inputs? Rebuild it and compare.

The tests rebuild one corpus at a time. This runs the whole recipe (references/rebuild-recipe.md) in a
scratch copy of the repository and compares the result with what is committed: every corpus
block and every position of data/market-index.yaml, and every audit file a builder writes
beside it. Nothing in the working tree is touched.

Each corpus is rebuilt from the deepest input available:

  source      from the published raw corpus (ContractNLI, CUAD, MAUD, LEDGAR), when its path
              is given in the environment or on the command line
  committed   from the readings, manifests and records committed under data/ (the vendor
              corpus and the four 2022-onward EDGAR corpora: their raw inputs are filings and
              web pages that are read once and recorded, so the record is the input)
  carried     not rebuilt: the raw corpus was not supplied, so the shipped fragment is passed
              through the merge unchanged. A carried corpus proves nothing and says so.

    python3 scripts/rebuild_check.py                       # committed inputs only
    MPL_CNLI_DIR=... MPL_CUAD_JSON=... MPL_MAUD_CSV=... [MPL_LEDGAR_JSONL=...] \\
        python3 scripts/rebuild_check.py --require-source  # exit 1 if an expert corpus is carried
    python3 scripts/rebuild_check.py --json

Exit 0 when everything rebuilt is identical to what is shipped, 1 otherwise. The `built` date
is not compared (it is the day of the build). The order of corpora and positions is reported
when it differs and does not fail the check: the engine does not read order.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
INDEX = os.path.join("data", "market-index.yaml")

# corpus id -> (how it is rebuilt from source, the environment variables that supply the raw files)
FRAGMENTS = [
    ("contractnli-v1", ["build_index_contractnli.py", "--data-dir", "{MPL_CNLI_DIR}"], ["MPL_CNLI_DIR"]),
    ("cuad-v1", ["build_index_cuad.py", "--cuad-json", "{MPL_CUAD_JSON}"], ["MPL_CUAD_JSON"]),
    ("vendor-terms-v1", ["build_index_vendor.py", "--corpus", "data/vendor-corpus.yaml"], []),
    ("cuad-v1-caps", ["build_index_cap_classes.py", "--cuad-json", "{MPL_CUAD_JSON}",
                      "--audit", "data/cap-class-audit.json"], ["MPL_CUAD_JSON"]),
    ("maud-v1", ["build_index_maud.py", "--maud-csv", "{MPL_MAUD_CSV}"], ["MPL_MAUD_CSV"]),
    ("ledgar-2016-2019", ["build_index_ledgar.py", "--jsonl", "{MPL_LEDGAR_JSONL}",
                          "--audit", "data/ledgar-audit.json", "--cuad-json", "{MPL_CUAD_JSON}"],
     ["MPL_LEDGAR_JSONL", "MPL_CUAD_JSON"]),
]
# spliced into the merged index, in the recipe's order (the terms lens reads the EX-10 lens's relationships)
SPLICED = [
    ("edgar-mergers-2022", ["build_index_merger_edgar.py", "build", "--from-readings"]),
    ("edgar-ex10-2022", ["build_index_ex10_edgar.py", "build"]),
    ("edgar-ex10-tech-terms-2022", ["build_index_ex10_terms.py", "build"]),
    ("edgar-ex10-clauses-2022", ["build_index_ex10_clauses.py", "build"]),
    ("edgar-ex10-payment-2022", ["build_index_ex10_payment.py", "build"]),
    ("edgar-ex10-indemnity-acceptance-2022", ["build_index_ex10_indemnity.py", "build"]),
    ("edgar-ex10-nondisparagement-2022", ["build_index_ex10_nondisparagement.py", "build"]),
    ("edgar-ex10-coc-tfc-mfn-2022", ["build_index_ex10_coc_tfc_mfn.py", "build"]),
    ("edgar-ex10-excl-uncap-transition-2022", ["build_index_ex10_excl_uncap_transition.py", "build"]),
    ("edgar-ex10-rare-clauses-2022", ["build_index_ex10_rare_clauses.py", "build"]),
    ("edgar-ex10-licences-2022", ["build_index_ex10_licences.py", "build"]),
    ("edgar-ex10-renewal-notice-2022", ["build_index_ex10_renewal_notice.py", "build"]),
    ("edgar-ex10-tech-gaps-2022", ["build_index_ex10_tech_gaps.py", "build"]),
    ("edgar-ex10-tech-gaps-2-2022", ["build_index_ex10_tech_gaps_2.py", "build"]),
    ("edgar-ex10-whole-read-2022", ["build_index_ex10_whole_read.py", "build"]),
    ("edgar-nda-tender-2022", ["build_index_nda_edgar.py", "build"]),
    ("edgar-private-deals-2022", ["build_index_private_edgar.py", "build"]),
    ("edgar-licdist-2022", ["build_index_licdist_edgar.py", "build"]),
    ("edgar-rega-2022", ["build_index_rega_edgar.py", "build"]),
    ("edgar-rega-licence-2022", ["build_index_rega_edgar.py", "build", "--set", "licence"]),
    ("gsa-csa-2026", ["build_index_gsa.py", "build"]),
    ("gcloud15-saas-2026", ["build_index_gcloud.py", "build"]),
]
EXPERT = ("contractnli-v1", "cuad-v1", "cuad-v1-caps", "maud-v1")
# written by a builder as a sampled manual-audit aid, not an input or an output of the index
NOT_COMPARED = ("cuad-parse-audit.json",)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def fingerprint(index):
    """SHA-256 of the index's content, `built` left out, keys sorted: the same for the same figures."""
    body = {k: v for k, v in index.items() if k != "built"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
                          .encode("utf-8")).hexdigest()


def run(tree, argv):
    r = subprocess.run([sys.executable, os.path.join("scripts", argv[0]), *argv[1:]],
                       cwd=tree, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"FATAL: {' '.join(argv)} failed:\n{(r.stderr or r.stdout)[-1200:]}")


def first_difference(a, b, path=""):
    """A short description of where two structures first differ, or None."""
    if type(a) is not type(b):
        return f"{path or '.'}: {type(a).__name__} vs {type(b).__name__}"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a:
                return f"{path}/{k}: only in the rebuild"
            if k not in b:
                return f"{path}/{k}: only in the shipped file"
            d = first_difference(a[k], b[k], f"{path}/{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: {len(a)} items shipped, {len(b)} rebuilt"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_difference(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if a == b else f"{path}: shipped {a!r:.80}, rebuilt {b!r:.80}"


def check(raw):
    shipped = load(os.path.join(ROOT, INDEX))
    report = {"corpora": {}, "files": {}, "order": []}
    with tempfile.TemporaryDirectory() as tmp:
        tree = os.path.join(tmp, "repo")
        os.makedirs(tree)
        for d in ("scripts", "data", "references"):
            shutil.copytree(os.path.join(ROOT, d), os.path.join(tree, d),
                            ignore=shutil.ignore_patterns("__pycache__"))
        frag_dir = os.path.join(tmp, "fragments")
        os.makedirs(frag_dir)
        paths = []
        for cid, argv, needs in FRAGMENTS:
            out = os.path.join(frag_dir, cid + ".yaml")
            if all(raw.get(k) for k in needs):
                run(tree, [a.format(**raw) for a in argv] + ["--out", out])
                how = "source" if needs else "committed"
            else:
                with open(out, "w", encoding="utf-8") as fh:
                    yaml.safe_dump({"schema_version": shipped["schema_version"],
                                    "corpora": {cid: shipped["corpora"][cid]},
                                    "positions": {k: v for k, v in shipped["positions"].items()
                                                  if v["corpus"] == cid}},
                                   fh, sort_keys=False, allow_unicode=True, width=110)
                how = "carried"
            report["corpora"][cid] = {"rebuilt_from": how}
            paths.append(out)
        run(tree, ["merge_indexes.py", *paths, "--out", INDEX])
        for cid, argv in SPLICED:
            run(tree, argv + ["--into", INDEX])
            report["corpora"][cid] = {"rebuilt_from": "committed"}
        rebuilt = load(os.path.join(tree, INDEX))

        for cid in sorted(set(shipped["corpora"]) | set(rebuilt["corpora"]), key=str):
            entry = report["corpora"].setdefault(cid, {"rebuilt_from": "nothing: no builder ran"})
            s = {"corpus": shipped["corpora"].get(cid),
                 "positions": {k: v for k, v in shipped["positions"].items() if v["corpus"] == cid}}
            r = {"corpus": rebuilt["corpora"].get(cid),
                 "positions": {k: v for k, v in rebuilt["positions"].items() if v["corpus"] == cid}}
            entry["positions"] = len(s["positions"])
            entry["difference"] = first_difference(s, r)
            entry["identical"] = entry["difference"] is None
            if entry["difference"] and entry["difference"].startswith("/positions/"):
                pid = entry["difference"].split("/")[2].split(":")[0]
                key = entry["difference"].split("/")[3].split(":")[0].split("[")[0] if entry["difference"].count("/") > 2 else None
                if pid in r["positions"] and key in r["positions"][pid]:
                    entry["rebuilt_value"] = {"position": pid, "key": key, "value": r["positions"][pid][key]}
        if list(shipped["corpora"]) != list(rebuilt["corpora"]):
            report["order"].append("corpora are in a different order from the recipe's")
        if list(shipped["positions"]) != list(rebuilt["positions"]):
            report["order"].append("positions are in a different order from the recipe's")

        # everything else a builder wrote under data/: audits, readings it re-serialises
        for name in sorted(os.listdir(os.path.join(tree, "data"))):
            if name == os.path.basename(INDEX) or name in NOT_COMPARED:
                continue
            a, b = os.path.join(ROOT, "data", name), os.path.join(tree, "data", name)
            if not os.path.exists(a):
                report["files"][name] = "written by the rebuild, not in the repository"
                continue
            with open(a, "rb") as fa, open(b, "rb") as fb:
                if fa.read() == fb.read():
                    continue
            if name.endswith(".json"):
                with open(a) as fa, open(b) as fb:
                    d = first_difference(json.load(fa), json.load(fb))
            else:
                d = first_difference(load(a), load(b))
            if d:
                report["files"][name] = d
    report["fingerprint"] = {"shipped": fingerprint(shipped), "rebuilt": fingerprint(rebuilt)}
    report["identical"] = (all(c["identical"] for c in report["corpora"].values())
                           and not report["files"]
                           and report["fingerprint"]["shipped"] == report["fingerprint"]["rebuilt"])
    report["carried"] = [c for c, e in report["corpora"].items() if e["rebuilt_from"] == "carried"]
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for var in ("MPL_CNLI_DIR", "MPL_CUAD_JSON", "MPL_MAUD_CSV", "MPL_LEDGAR_JSONL"):
        ap.add_argument("--" + var[4:].lower().replace("_", "-"), dest=var, default=os.environ.get(var),
                        help=f"raw corpus path (default: ${var})")
    ap.add_argument("--require-source", action="store_true",
                    help="fail if an expert-annotated corpus was carried instead of rebuilt")
    ap.add_argument("--require-ledgar", action="store_true", help="fail if LEDGAR was carried")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    raw = {k: (os.path.abspath(v) if v else None) for k, v in vars(args).items() if k.startswith("MPL_")}
    for k, v in raw.items():
        if v and not os.path.exists(v):
            raise SystemExit(f"FATAL: {k}={v} does not exist")
    rep = check(raw)
    missing = [c for c in rep["carried"]
               if (args.require_source and c in EXPERT) or (args.require_ledgar and c == "ledgar-2016-2019")]
    ok = rep["identical"] and not missing
    if args.json:
        print(json.dumps(rep, indent=1))
    else:
        for cid, e in rep["corpora"].items():
            mark = "identical" if e["identical"] else f"DIFFERS  {e['difference']}"
            print(f"{cid:28s} {e['positions']:4d} positions  from {e['rebuilt_from']:10s} {mark}")
            if "rebuilt_value" in e:
                rv = e["rebuilt_value"]
                print(f"  rebuilt {rv['position']}.{rv['key']}:\n" + json.dumps(rv["value"], indent=1, ensure_ascii=False))
        for name, d in rep["files"].items():
            print(f"data/{name}: DIFFERS  {d}")
        for line in rep["order"]:
            print(f"note: {line} (not a failure)")
        print(f"fingerprint shipped {rep['fingerprint']['shipped'][:16]}  rebuilt {rep['fingerprint']['rebuilt'][:16]}")
        if rep["carried"]:
            print(f"carried, not rebuilt (raw corpus not supplied): {', '.join(rep['carried'])}")
        if missing:
            print(f"REQUIRED FROM SOURCE BUT CARRIED: {', '.join(missing)}")
        print("REBUILD OK: the shipped index follows from its inputs" if ok else "REBUILD FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
