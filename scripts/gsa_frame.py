#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""GSA-approved supplier agreements: which files are not a whole agreement, and the paired vendors.

Rules fixed on 2026-12-25, before any figure was recomputed. What had been seen: the number of
undecided fields per file (0 to 5 in 288 files, 9 to 17 in twelve, nothing between), the per-vendor
comparisons vendor_gsa.py already wrote, and the two readers' reports on the LinkedIn file.

1. FRAGMENTS. A file is a fragment when the counted first reading, as it stands on the file
   alone, leaves FRAGMENT_AT or more of the eighteen SCREEN_FIELDS 'unclear': the terms sit in
   a document the file does not hold. The list of fields is fixed here, so the screen does not
   move with the audit. A fragment leaves the frame: it is in no figure, and stays listed with
   its reading in data/gsa-csa-readings.yaml. The second reading takes no part in the screen.

2. NOT CUSTOMER TERMS. One file is named, not found by rule: LinkedIn's is its channel
   partnership agreement with the reseller, as both readers of the linked-page reading reported
   and its title says. A title screen of the first 250 words of all 300 files (channel, partner,
   reseller, distributor, referral or alliance within 30 characters before 'agreement') matched
   nine; read, the other eight are end-user terms that mention a reseller. No other file was
   screened by reading for this.

3. PAIRS. The vendors of data/vendor-gsa-readings.yaml that have a corpus record and whose GSA
   file is a whole agreement (an overlay is silent on most terms). For each presence field the
   corpus record and the GSA reading are set side by side: in both, in neither, dropped in the
   federal paper, added in it, or not comparable (either side undecided). Counts and the
   vendors' names, never a rate and no interval: these are named cases, chosen because the
   vendor is in the corpus, and each was read once. The corpus record is the vendor's public
   terms today; the GSA file is the version GSA approved, which may be older.

    python3 scripts/gsa_frame.py write
"""
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
READINGS = os.path.join(DATA, "gsa-csa-readings.yaml")
NAMED = os.path.join(DATA, "vendor-gsa-readings.yaml")
CORPUS = os.path.join(DATA, "vendor-corpus.yaml")
EXCLUDED = os.path.join(DATA, "gsa-csa-frame-exclusions.yaml")
PAIRS = os.path.join(DATA, "gsa-paired-vendors.yaml")
FRAGMENT_AT = 9
SCREEN_FIELDS = ("liability_cap", "auto_renewal", "customer_tfc", "unilateral_amendment", "arbitration",
                 "class_action_waiver", "vendor_ip_indemnity", "warranty_disclaimer", "dpa_available",
                 "publicity_rights", "liability_supercap", "sla_commitment", "sla_credits_sole_remedy",
                 "breach_notification", "suspension_right", "renewal_price_increase_cap", "beta_carveout",
                 "sla_termination_right")
NOT_CUSTOMER_TERMS = {"a916d0e99273225430324651f6dda49a4d35cec1a1054a62418fa3d6d64c3825":
                      "the manufacturer's channel partnership agreement with the reseller, not terms for a customer"}
OUTCOMES = ("in both", "in neither", "dropped in the federal paper", "added in the federal paper", "not comparable")


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _status(fields, key):
    v = fields.get(key)
    return v.get("status") if isinstance(v, dict) else None


def undecided(reading):
    return sum(_status(reading["fields"], k) == "unclear" for k in SCREEN_FIELDS)


def exclusions(readings=None):
    """sha256 -> why the file is out of the frame. From the readings as they stand on file."""
    out = {}
    for r in readings if readings is not None else _load(READINGS)["readings"]:
        if r["sha256"] in NOT_CUSTOMER_TERMS:
            out[r["sha256"]] = {"manufacturer": r["manufacturer"], "why": "not customer terms",
                                "detail": NOT_CUSTOMER_TERMS[r["sha256"]]}
        elif undecided(r) >= FRAGMENT_AT:
            out[r["sha256"]] = {"manufacturer": r["manufacturer"], "why": "fragment", "words": r["words"],
                                "undecided": undecided(r), "of": len(SCREEN_FIELDS)}
    return out


def pairs():
    corpus = {v["vendor"]: v for v in _load(CORPUS)["vendors"]}
    rows = [r for r in _load(NAMED)["readings"] if r.get("corpus_record") and r.get("form") == "whole"]
    out = {}
    for key in SCREEN_FIELDS:
        tally = {o: [] for o in OUTCOMES}
        for r in rows:
            a, b = _status(corpus[r["corpus_record"]]["fields"], key), _status(r["fields"], key)
            if a not in ("present", "absent") or b not in ("present", "absent"):
                o = "not comparable"
            elif a == b:
                o = "in both" if a == "present" else "in neither"
            else:
                o = "dropped in the federal paper" if a == "present" else "added in the federal paper"
            tally[o].append(r["vendor"])
        out[key] = {"counts": {o: len(v) for o, v in tally.items()},
                    "dropped": sorted(tally["dropped in the federal paper"]),
                    "added": sorted(tally["added in the federal paper"])}
    return {"vendors": sorted(r["vendor"] for r in rows), "fields": out}


def pair_note(key, p=None):
    """One sentence for a position's caveat, or '' when the field has no comparable pair."""
    p = p or pairs()
    c = p["fields"].get(key, {}).get("counts")
    if not c or sum(c.values()) == c["not comparable"]:
        return ""
    return (f" Named cases, not a rate: of {len(p['vendors'])} corpus vendors whose GSA-approved agreement was read "
            f"beside their public terms, {c['in both']} have this in both, {c['in neither']} in neither, "
            f"{c['dropped in the federal paper']} only in the public terms and {c['added in the federal paper']} "
            f"only in the federal paper ({c['not comparable']} not comparable); data/gsa-paired-vendors.yaml.")


def write():
    ex = exclusions()
    doc = {"what": ("files of the surveyed GSA frame that are in no figure of corpus gsa-csa-2026: fragments, whose "
                    "terms sit in a document the file does not hold, and one file that is not customer terms. "
                    "Their readings stay in data/gsa-csa-readings.yaml"),
           "rule": {"fragment": f"{FRAGMENT_AT} or more of the {len(SCREEN_FIELDS)} screen fields 'unclear' in the "
                                "first reading of the file alone", "screen_fields": list(SCREEN_FIELDS),
                    "not_customer_terms": "named in scripts/gsa_frame.py, not found by rule"},
           "excluded": len(ex), "fragments": sum(e["why"] == "fragment" for e in ex.values()),
           "files": [{"sha256": k, **v} for k, v in sorted(ex.items(), key=lambda kv: kv[1]["manufacturer"].lower())]}
    with open(EXCLUDED, "w", encoding="utf-8") as fh:
        yaml.safe_dump(doc, fh, sort_keys=False, width=110, allow_unicode=True)
    p = pairs()
    with open(PAIRS, "w", encoding="utf-8") as fh:
        yaml.safe_dump({"what": ("corpus vendors whose whole GSA-approved agreement was read beside their public "
                                 "terms (vendor_gsa.py), tallied field by field. Named cases: counts and names, "
                                 "never a rate. One reading each; the public terms are today's, the GSA file is "
                                 "the version GSA approved"),
                        "pairs": len(p["vendors"]), **p}, fh, sort_keys=False, width=110, allow_unicode=True)
    print(EXCLUDED, doc["excluded"], "excluded;", PAIRS, len(p["vendors"]), "pairs")


if __name__ == "__main__":
    if sys.argv[1:] != ["write"]:
        sys.exit(__doc__)
    write()
