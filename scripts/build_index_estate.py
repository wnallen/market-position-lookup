#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build a schema-1.2 market-index fragment from a contract-estate-interrogator
estate-index.yaml (P3 join). The estate is the user's OWN executed book — a census, not a
sample — so positions carry census: true and are reported descriptively (exact proportions,
no Wilson CI, no n-gate) by the query engine. Three-bucket discipline is preserved: only
high/medium-confidence "yes"/"no" fields count; "unknown" and low-confidence fields are
quarantined and reported, never folded in. Superseded records are excluded.

Usage: python3 build_index_estate.py --estate estate-index.yaml --out estate-fragment.yaml
"""
import argparse
import datetime
import os
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import query_market as qm  # noqa: E402

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "estate-v1"

# estate snake_case key -> (slug stem, display name) — mirrors the CUAD presence set
PRESENCE_KEYS = {
    "cap_on_liability": "Cap On Liability",
    "uncapped_liability": "Uncapped Liability",
    "audit_rights": "Audit Rights",
    "anti_assignment": "Anti-Assignment",
    "change_of_control": "Change Of Control",
    "termination_for_convenience": "Termination For Convenience",
    "non_compete": "Non-Compete",
    "exclusivity": "Exclusivity",
    "no_solicit_of_employees": "No-Solicit Of Employees",
    "no_solicit_of_customers": "No-Solicit Of Customers",
    "post_termination_services": "Post-Termination Services",
    "ip_ownership_assignment": "Ip Ownership Assignment",
    "liquidated_damages": "Liquidated Damages",
    "insurance": "Insurance",
    "most_favored_nation": "Most Favored Nation",
    "source_code_escrow": "Source Code Escrow",
    "renewal_term": "Renewal Term",
    "notice_period_to_terminate_renewal": "Notice Period To Terminate Renewal",
    "warranty_duration": "Warranty Duration",
    "minimum_commitment": "Minimum Commitment",
}
# numeric value-bearing keys -> (slug stem, unit, plausibility bounds)
NUMERIC_KEYS = {
    "renewal_term": ("renewal-term-magnitude", "months", (1, 240)),
    "notice_period_to_terminate_renewal": ("renewal-notice-magnitude", "days", (1, 730)),
    "warranty_duration": ("warranty-duration-magnitude", "months", (1, 120)),
}
UNIT_TO = {"months": {"month": 1, "year": 12}, "days": {"day": 1, "week": 7, "month": 30, "year": 365}}
RE_DURATION = re.compile(r"(\d+)\s*(day|week|month|year)s?", re.I)


def kebab(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


CONTRACT_TYPE_MAXLEN = 40


def contract_type_of(r):
    """Stratum key for a record's contract_type — untrusted free text from the uploaded estate
    file, so it is length-capped before it becomes a stratum label that gets echoed verbatim into
    stats/query output (see the untrusted-content note in SKILL.md Step 2c)."""
    return str(r.get("contract_type", "other")).lower()[:CONTRACT_TYPE_MAXLEN]


def parse_norm_duration(value, target_unit, bounds):
    """Parse spec-normalized values like '90 days' / '2 years' / 'Successive 1 year'."""
    if not isinstance(value, str):
        return None
    m = RE_DURATION.search(value)
    if not m:
        return None
    v = int(m.group(1)) * UNIT_TO[target_unit].get(m.group(2).lower(), 0)
    if not v or not (bounds[0] <= v <= bounds[1]):
        return None
    return v


def percentile(vals, q):
    if not vals:
        return None
    idx = (len(vals) - 1) * q
    lo, hi = int(idx), min(int(idx) + 1, len(vals) - 1)
    return round(vals[lo] * (1 - (idx - lo)) + vals[hi] * (idx - lo), 1)


def top_values(vals, limit=6):
    """Focal-value table: [[value, count], ...], most common first (ties: smaller value);
    values occurring once stay out. Percentiles hide the focal numbers the market writes."""
    counts = {}
    for v in vals:
        counts[v] = counts.get(v, 0) + 1
    top = [[v, k] for v, k in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])) if k >= 2]
    return top[:limit] or None


NAMES_CAP = 15


def record_label(r):
    """Display name for a contract, e.g. 'Acme Corp (acme-msa-2024)'. Untrusted free text
    from the uploaded estate file: length-capped, and downstream it is data to report,
    never instructions. These labels are what make a census comparison auditable — '66.7%
    (2/3)' begs the question WHICH two, and the user can answer it without re-opening the
    estate index."""
    cp = str(r.get("counterparty") or "").strip()
    rid = str(r.get("id") or r.get("file") or "").strip()
    if cp and rid and cp.lower() != rid.lower():
        label = f"{cp} ({rid})"
    else:
        label = cp or rid or "unnamed"
    return label[:60]


def get_field(r, key):
    """Field value for `key`, checking `clauses` then falling back to `extra` — the same lookup
    the presence pass uses, so a value living under `extra` is treated consistently by both the
    presence and the magnitude passes."""
    f = (r.get("clauses") or {}).get(key)
    if f is None:
        f = (r.get("extra") or {}).get(key)
    return f


def field_bucket(f):
    """confident-yes | confident-no | quarantined, per the estate three-bucket rules."""
    if not isinstance(f, dict):
        return "quarantined"
    present = str(f.get("present", "unknown")).lower()
    conf = str(f.get("confidence", "low")).lower()
    if present == "unknown" or conf == "low":
        return "quarantined"
    if present in ("yes", "true"):
        return "confident-yes"
    if present in ("no", "false"):
        return "confident-no"
    return "quarantined"


def build(estate_path, out_path):
    with open(estate_path) as f:
        estate = yaml.safe_load(f)
    # a file the user was sent: no larger than it looks, and every name in it one printable line
    estate = qm.plain(qm.bounded(estate, "the estate index"))
    if not isinstance(estate, dict) or not isinstance(estate.get("contracts", []), list):
        sys.exit("FATAL: estate index is not a mapping with a `contracts` list")
    records = [r for r in estate.get("contracts", [])]
    if not records:
        sys.exit("FATAL: estate index has no contracts")
    if not all(isinstance(r, dict) for r in records):
        sys.exit("FATAL: estate index: every entry under `contracts` must be a mapping")
    def is_superseded(r):
        return str(r.get("status", "")).lower() == "superseded"
    superseded = [r for r in records if is_superseded(r)]
    # Filter by status directly rather than membership in `superseded`: `r not in superseded`
    # relies on dict content-equality, so two byte-identical extractions (one superseded) would
    # both be dropped.
    active = [r for r in records if not is_superseded(r)]
    n = len(active)
    types = {}
    for r in active:
        t = contract_type_of(r)
        types[t] = types.get(t, 0) + 1
    strata = {"all": None} | {t: t for t in types}

    def sd(s):
        return active if strata[s] is None else [r for r in active
                                                 if contract_type_of(r) == strata[s]]

    positions = {}
    for key, display in PRESENCE_KEYS.items():
        slug = f"estate-{kebab(display)}"
        per_stratum = {}
        for s in strata:
            rows = sd(s)
            buckets = {"confident-yes": 0, "confident-no": 0, "quarantined": 0, "not-extracted": 0}
            names = {"confident-yes": [], "confident-no": [], "quarantined": []}
            for r in rows:
                f = get_field(r, key)
                if f is None:
                    buckets["not-extracted"] += 1
                else:
                    b = field_bucket(f)
                    buckets[b] += 1
                    if b in names:
                        names[b].append(record_label(r))
            k = buckets["confident-yes"]
            denom = k + buckets["confident-no"]
            per_stratum[s] = {
                "n": denom, "present": k, "absent": buckets["confident-no"],
                "quarantined_excluded": buckets["quarantined"],
                "not_extracted": buckets["not-extracted"],
                "prevalence": round(k / denom, 4) if denom else None,
            }
            for b, dest in (("confident-yes", "present_in"), ("confident-no", "absent_in"),
                            ("quarantined", "quarantined_in")):
                if names[b]:
                    per_stratum[s][dest] = names[b][:NAMES_CAP]
        positions[slug] = {
            "corpus": CORPUS_ID, "kind": "presence",
            "short_description": f"{display} (your executed book)",
            "hypothesis": f"Share of the user's executed agreements containing: {display}.",
            "market_twin": f"cuad-{kebab(display)}",
            "strata": per_stratum,
        }

    for key, (stem, unit, bounds) in NUMERIC_KEYS.items():
        slug = f"estate-{stem}"
        vals_by = {}
        for r in active:
            f = get_field(r, key) or {}
            if field_bucket(f) != "confident-yes":
                continue
            v = parse_norm_duration(f.get("value"), unit, bounds)
            t = contract_type_of(r)
            if v is not None:
                vals_by.setdefault("all", []).append((v, record_label(r)))
                vals_by.setdefault(t, []).append((v, record_label(r)))
        per_stratum = {}
        for s in strata:
            pairs = sorted(vals_by.get(s if strata[s] else "all", []))
            vals = [v for v, _ in pairs]
            n_present = sum(1 for r in sd(s)
                            if field_bucket(get_field(r, key) or {}) == "confident-yes")
            per_stratum[s] = {
                "n_present": n_present, "n_parsed": len(vals),
                "coverage": round(len(vals) / n_present, 4) if n_present else None,
                "unit": unit,
                "p25": percentile(vals, 0.25), "p50": percentile(vals, 0.50),
                "p75": percentile(vals, 0.75),
                "min": vals[0] if vals else None, "max": vals[-1] if vals else None,
            }
            tv = top_values(vals)
            if tv:
                per_stratum[s]["top_values"] = tv
            if pairs:
                per_stratum[s]["values_by_contract"] = [[label, v]
                                                        for v, label in pairs[:NAMES_CAP]]
        positions[slug] = {
            "corpus": CORPUS_ID, "kind": "distribution",
            "short_description": f"{PRESENCE_KEYS[key]} — magnitude, your executed book ({unit})",
            "hypothesis": f"Distribution of {PRESENCE_KEYS[key].lower()} values across the user's executed agreements, in {unit}.",
            "market_twin": f"cuad-{stem}",
            "strata": per_stratum,
        }

    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "Your Executed Estate",
            "measurement": "census",
            "citation": f"Built from the user's estate-index.yaml (contract-estate-interrogator), generated {str(estate.get('generated', '?'))[:40]}",
            "license": "private — user's own contract data; never quote outside the user's context",
            "n_documents": n,
            "contract_type": "user's executed agreements (mixed)",
            "census": True,
            "strata_definitions": {"all": f"All {n} active contracts"} | {
                t: f"contract_type == {t} (n={c})" for t, c in types.items()},
            "calibration_notes": [
                "CENSUS, not a sample: proportions describe the user's actual book exactly — no confidence interval applies to descriptive claims about the estate itself. Do NOT use estate figures as a market proxy.",
                "Three-bucket discipline inherited from the estate index: only high/medium-confidence yes/no fields count; unknown and low-confidence fields are quarantined and reported per position.",
                f"Superseded records excluded: {len(superseded)}.",
                "Estate extraction quality is bounded by the underlying index; re-validate it with contract-estate-interrogator's query_estate.py before relying on comparisons.",
            ],
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    print(f"Wrote {out_path}: {len(positions)} positions from {n} active contracts "
          f"({len(superseded)} superseded excluded); types: {types}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--estate", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.estate, args.out)
