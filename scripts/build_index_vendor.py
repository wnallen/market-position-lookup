#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build a schema-1.2 market-index fragment from vendor-corpus.yaml (P2 vendor public terms).

Presence positions count `present` over (present + absent); `unclear` records are excluded from
the denominator and their share is reported per position as an extraction-honesty metric.
Numeric fields feed distributions. Model-extracted corpus — every present field must carry a
quote or the builder hard-fails.

Field set v2 (v0.15.0: AI-era and operational terms) is assessed per record: a record either
carries `v2_assessed` and every v2 field, or neither. Records without it count as
`not_assessed` on v2 positions — excluded from the denominator and reported, like `unclear`.
AI-only fields (and the SLA sole-remedy field) are CONDITIONAL: `not-applicable` records are
reported as `not_applicable` and the figure is a share of the applicable subset only.

Strata: `all`, the document's commercial segment, and AI providers. Standard-form agreements
in reference-forms.yaml (beside the corpus file) are attached to positions as
`reference_forms` — context for the reader, never a record and never in a denominator.

Usage: python3 build_index_vendor.py --corpus vendor-corpus.yaml --out vendor-index.yaml
"""
import argparse
import datetime
import json
import math
import os
import sys

import yaml

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "vendor-terms-v1"

PRESENCE_FIELDS = {
    "liability_cap": "Liability cap (vendor aggregate liability capped)",
    "auto_renewal": "Auto-renewal of subscription term",
    "customer_tfc": "Customer termination for convenience",
    "unilateral_amendment": "Vendor unilateral amendment right",
    "arbitration": "Binding arbitration",
    "class_action_waiver": "Class action waiver",
    "vendor_ip_indemnity": "Vendor IP indemnity to customer",
    "warranty_disclaimer": "Warranty disclaimer (AS-IS)",
    "dpa_available": "DPA linked/incorporated",
    "publicity_rights": "Vendor publicity/logo rights",
}
NUMERIC_FIELDS = {
    "renewal_notice_days": ("vendor-renewal-notice-magnitude", "days",
                             "Renewal notice period — magnitude (days)"),
    "cap_lookback_months": ("vendor-cap-lookback-magnitude", "months",
                             "Liability cap fee lookback — magnitude (months)"),
}
# v2 presence fields: description, and what the field is conditional on (None = every vendor).
#   "ai"  -> only meaningful for AI products; `not-applicable` when the record's ai_product is false
#   "sla" -> only meaningful where an SLA exists; `not-applicable` when sla_commitment is absent
V2_PRESENCE_FIELDS = {
    "output_ownership": ("Customer owns AI output", "ai"),
    "output_ip_indemnity": ("Vendor IP indemnity extends to AI output", "ai"),
    "model_deprecation_notice": ("Advance notice of model/API deprecation", "ai"),
    "liability_supercap": ("Elevated liability cap (super-cap) for data/security claims", None),
    "sla_commitment": ("Quantified service-level commitment (SLA)", None),
    "sla_credits_sole_remedy": ("Service credits as sole remedy for SLA failure", "sla"),
    "breach_notification": ("Security-incident / data-breach notification commitment", None),
    "suspension_right": ("Vendor may suspend without prior notice", None),
    "renewal_price_increase_cap": ("Cap on renewal price increases", None),
    "beta_carveout": ("Beta/preview features carved out (as-is)", None),
    # DPA terms (added 2026-12-05): read from the vendor's DPA alone, under
    # references/vendor-dpa-terms-rubric.md. `not-applicable` exactly when the terms offer no DPA;
    # `unclear` when a DPA exists and was not read.
    "subprocessor_notice": ("DPA: advance notice of new subprocessors", "dpa"),
    "subprocessor_objection": ("DPA: customer may object to a new subprocessor", "dpa"),
    "data_deletion_at_exit": ("DPA: deletion or return of the data at termination", "dpa"),
    "customer_audit_right": ("DPA: customer may audit or inspect the vendor", "dpa"),
    "audit_reports": ("DPA: third-party audit reports or certifications made available", "dpa"),
    # Termination for cause (added 2026-12-06): read from the vendor's main terms alone, under
    # references/vendor-termination-rubric.md. A STAGED group (see STAGED below): until the
    # reading is collected no record carries it and no position is built from it.
    "customer_termination_for_cause": ("Customer may terminate for the vendor's material breach", "term"),
    "cure_period": ("Notice and an opportunity to cure before termination", "term"),
    "refund_on_termination_for_cause": ("Refund of prepaid fees when the customer terminates for breach",
                                        "term"),
    "vendor_termination_for_convenience": ("Vendor may terminate without cause", "term"),
    # Data, feedback and usage terms (added 2027-01-01): read from the vendor's main terms alone,
    # under references/vendor-data-use-rubric.md. A STAGED group like the termination terms.
    "customer_data_ownership": ("Customer owns or keeps its rights in customer data", "data"),
    "usage_data_rights": ("Vendor may use usage, aggregated or anonymised data for its own purposes", "data"),
    "feedback_licence": ("Vendor may use the customer's feedback freely", "data"),
    "overage_fees": ("Use beyond the purchased quantity is charged (overage fees)", "data"),
    "acceptable_use_policy": ("Customer bound to a separate acceptable use policy", "data"),
    "data_export_at_exit": ("Customer may retrieve or export its data after termination", "data"),
}
# Position ids that do not follow vendor-<field>: the derived ids would put 'termination for
# cause' or 'termination for convenience' into a second position's id and make those queries
# ambiguous (resolve() matches ids as phrases).
POSITION_IDS = {
    "refund_on_termination_for_cause": "vendor-breach-termination-refund",
    "vendor_termination_for_convenience": "vendor-vendor-tfc",
}


def pid_of(fname):
    return POSITION_IDS.get(fname, f"vendor-{fname.replace('_', '-')}")


DPA_NUMERIC = {
    "subprocessor_notice_days": ("vendor-subprocessor-notice-magnitude", "days",
                                 "DPA: advance notice of a new subprocessor — magnitude (days)",
                                 "subprocessor_notice",
                                 "that commit to advance notice; notice with no stated period does not parse"),
    "data_deletion_days": ("vendor-data-deletion-magnitude", "days",
                           "DPA: deadline to delete or return the data after termination — magnitude (days)",
                           "data_deletion_at_exit",
                           "that commit to deletion or return; a period in months is counted at 30 days a "
                           "month, and a commitment with no stated period does not parse"),
}
TERM_NUMERIC = {
    "cure_period_days": ("vendor-cure-period-magnitude", "days",
                         "Time allowed to cure a breach before termination — magnitude (days)",
                         "cure_period",
                         "that give notice and an opportunity to cure; the period for a breach generally, "
                         "not a shorter one for non-payment; a period in months is counted at 30 days a "
                         "month, and an opportunity to cure with no stated period does not parse"),
}
DATA_NUMERIC = {
    "data_retrieval_days": ("vendor-data-retrieval-magnitude", "days",
                            "Time to retrieve customer data after termination — magnitude (days)",
                            "data_export_at_exit",
                            "that let the customer retrieve or export its data after termination; a period "
                            "in months is counted at 30 days a month, and a right with no stated period "
                            "does not parse"),
}
# numbers read with a field group: group -> (table, what was read, largest value in days)
NUMERIC_GROUPS = {"dpa": (DPA_NUMERIC, "DPAs", 3650), "term": (TERM_NUMERIC, "main terms", 365),
                  "data": (DATA_NUMERIC, "main terms", 365)}
# Field groups read after the rest of the record, each recorded with its own block on the record.
# A record carries a staged group whole or not at all; once one record carries it every
# v2-assessed record must (read, or `unclear` where the text was not read), and only then does
# the builder emit the group's positions. Records without it validate and build as before.
STAGED = {"term": "termination_terms", "data": "data_use_terms"}
CONDITION_TEXT = {
    "ai": ("Of AI providers' public customer terms (vendors whose product is not an AI "
           "product are excluded as not applicable): "),
    "sla": ("Of vendor public terms that carry a quantified SLA (vendors without one are "
            "excluded as not applicable): "),
    "dpa": ("Of vendors whose published data processing addendum was read (vendors that offer no DPA "
            "are excluded as not applicable; a DPA that exists and was not read is unclear): the DPA's "
            "own text. "),
    "term": ("Of vendors whose main terms were read for termination rights (a record whose main terms "
             "were not read is unclear): the main terms' own text. "),
    "data": ("Of vendors whose main terms were read for data, feedback and usage terms (a record whose "
             "main terms were not read is unclear; so is a matter the main terms leave to a document "
             "that was not read): the main terms' own text. "),
}
# a field whose denominator is narrower than its group's (its hypothesis uses this text instead)
FIELD_CONDITION_TEXT = {
    "cure_period": ("Of vendors whose main terms were read for termination rights and let a party end "
                    "the agreement for breach (terms with no such clause at all are excluded as not "
                    "applicable; main terms that were not read are unclear): the cure period that applies "
                    "to the customer ending it for the vendor's breach, or to the vendor ending it where "
                    "the customer has no such right. "),
    "refund_on_termination_for_cause": ("Of vendors whose main terms let the customer end the agreement "
                                        "for the vendor's breach (all others, including those where that "
                                        "right is unclear, are excluded as not applicable): "),
}
ENUM_FIELDS = {"cap_basis": "Liability cap basis"}
V2_ENUM_FIELDS = {"customer_data_training": "Use of customer content to train models"}
# Allowed values per references/vendor-harvest-protocol.md. Enforced rather than trusted: enum
# values become categorical keys that the query engine PRINTS, so an unconstrained value is a
# path for model-extracted text from a fetched vendor page to reach agent-facing output.
ENUM_ALLOWED = {
    "cap_basis": {"fees-lookback", "fees-paid", "fixed", "greater-of", "other"},
    "customer_data_training": {"no-training", "opt-out", "opt-in", "permitted", "not-addressed"},
    "segment": {"enterprise", "self-serve", "prosumer"},
}
V2_NUMERIC = {"breach_notification_hours": ("vendor-breach-notification-magnitude", "hours",
                                              "Breach notification deadline — magnitude (hours)",
                                              "breach_notification")}
# SLA detail set (added v0.17.0): recorded exactly when sla_commitment is `present`, from the
# SLA document named in the record's `sla_document`. A vendor with many SLAs is scored on the
# SLA of its core service (harvest protocol), so these describe one named commitment each.
SLA_NUMERIC = {
    "sla_uptime_pct": ("vendor-sla-uptime-magnitude", "percent",
                       "SLA uptime commitment — magnitude (percent)",
                       "the uptime or availability percentage the vendor commits to"),
    "sla_max_credit_pct": ("vendor-sla-max-credit-magnitude", "percent of monthly fees",
                           "SLA maximum service credit — magnitude (percent of monthly fees)",
                           "the largest service credit available, as a share of the monthly "
                           "fees for the affected service; SLAs that state no percentage "
                           "(pro-rated refunds, no credits at all) do not parse"),
}
SLA_TERMINATION = ("sla_termination_right", "Customer may terminate for repeated SLA failure")
SLA_SCOPE = ("sla_plan_scope", "SLA coverage: all paid plans or named plans only")
ENUM_ALLOWED["sla_plan_scope"] = {"all-paid", "plan-gated"}
# Added 2026-12-19 with the rule that any undertaken uptime number is an SLA: how the number is
# framed, and what the document gives the customer when it is missed. `unclear` is a reading that
# could not be settled or a text that could not be fetched; it is counted and left out of shares.
SLA_OBLIGATION = ("sla_obligation", "SLA obligation: firm commitment or efforts undertaking")
SLA_REMEDY = ("sla_remedy", "SLA remedy: credit, termination right, both or none stated")
ENUM_ALLOWED["sla_obligation"] = {"firm", "efforts", "unclear"}
ENUM_ALLOWED["sla_remedy"] = {"credit", "termination", "credit-and-termination", "none", "unclear"}

STRATA = {
    "all": ("All {n} harvested vendors", lambda r: True),
    "segment-enterprise": ("Document segment 'enterprise' (terms written for business customers "
                           "buying on an order form, quote or signed agreement), n={n}",
                           lambda r: r["segment"] == "enterprise"),
    "segment-self-serve": ("Document segment 'self-serve' (click-through terms for a business or "
                           "developer product bought online), n={n}",
                           lambda r: r["segment"] == "self-serve"),
    "segment-prosumer": ("Document segment 'prosumer' (one set of terms for consumers and "
                         "businesses alike), n={n}", lambda r: r["segment"] == "prosumer"),
    "ai-provider": ("Vendors whose product is an AI model, model API or AI-native application, "
                    "n={n}", lambda r: r["ai_product"] is True),
}
REFERENCE_STATUSES = ("present", "absent")


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def _pct_raw(vals, q):
    idx = (len(vals) - 1) * q
    lo, hi = int(idx), min(int(idx) + 1, len(vals) - 1)
    return vals[lo] * (1 - (idx - lo)) + vals[hi] * (idx - lo)


def percentile(vals, q):
    if not vals:
        return None
    return round(_pct_raw(vals, q), 1)


def top_values(vals, limit=6):
    """Focal-value table: [[value, count], ...], most common first (ties: smaller value);
    values occurring once stay out. Percentiles hide the focal numbers the market writes."""
    counts = {}
    for v in vals:
        counts[v] = counts.get(v, 0) + 1
    top = [[v, k] for v, k in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])) if k >= 2]
    return top[:limit] or None


def fail(msg):
    sys.exit(f"FATAL: {msg}")


def staged_fields(cond):
    return [n for n, (_, c) in V2_PRESENCE_FIELDS.items() if c == cond]


def carries(records, cond):
    """Does the corpus carry this staged field group? (validate() makes it all or nothing)"""
    return any(n in r["fields"] for r in records for n in staged_fields(cond))


def validate(records):
    seen = set()
    for r in records:
        v = r.get("vendor", "?")
        for key in ("vendor", "document", "url", "harvested", "fields", "segment", "ai_product"):
            if key not in r:
                fail(f"record for {v} missing '{key}'")
        if r["vendor"] in seen:
            fail(f"duplicate vendor record: {v}")
        seen.add(r["vendor"])
        if r["segment"] not in ENUM_ALLOWED["segment"]:
            fail(f"{v}.segment: {r['segment']!r} is not one of {sorted(ENUM_ALLOWED['segment'])}")
        if not isinstance(r["ai_product"], bool):
            fail(f"{v}.ai_product must be true or false")
        f = r["fields"]
        for fname in PRESENCE_FIELDS:
            fv = f.get(fname)
            if fv is None:
                fail(f"{v} missing presence field '{fname}' (record it as unclear if unknown)")
            if fv.get("status") not in ("present", "absent", "unclear"):
                fail(f"{v}.{fname}: bad status {fv.get('status')}")
            if fv["status"] == "present" and not fv.get("quote"):
                fail(f"{v}.{fname} present without quote — unauditable")
        cb = f.get("cap_basis")
        if cb is not None and cb not in ENUM_ALLOWED["cap_basis"]:
            fail(f"{v}.cap_basis: value {cb!r} is not one of {sorted(ENUM_ALLOWED['cap_basis'])} "
                 "— enum values are printed in query output and are not free text; fix the "
                 "record or extend ENUM_ALLOWED deliberately")
        v2_names = [n for n, (_, c) in V2_PRESENCE_FIELDS.items() if c not in STAGED] + list(V2_ENUM_FIELDS)
        numbers = list(V2_NUMERIC) + [n for table, _, _ in NUMERIC_GROUPS.values() for n in table]
        have = [n for n in list(V2_PRESENCE_FIELDS) + list(V2_ENUM_FIELDS) if n in f]
        if not r.get("v2_assessed"):
            if have or any(n in f for n in numbers) or any(r.get(b) for b in STAGED.values()):
                fail(f"{v} carries v2 fields {have} without v2_assessed — a record is assessed "
                     "on the whole v2 field set or not at all")
            continue
        missing = sorted(set(v2_names) - set(have))
        if missing:
            fail(f"{v} is v2_assessed but lacks {missing}")
        for cond, block in STAGED.items():
            got = [n for n in staged_fields(cond) if n in f]
            if got and len(got) != len(staged_fields(cond)):
                fail(f"{v} carries part of the '{cond}' field group {got}: it is carried whole or not at all")
            if r.get(block) and not got:
                fail(f"{v} has a {block} block without the '{cond}' fields")
        for fname, (_, cond) in V2_PRESENCE_FIELDS.items():
            if fname not in f:
                continue                # a staged group this record does not carry (checked above)
            fv = f[fname]
            st = fv.get("status")
            if st not in ("present", "absent", "unclear", "not-applicable"):
                fail(f"{v}.{fname}: bad status {st}")
            if st == "present" and not fv.get("quote"):
                fail(f"{v}.{fname} present without quote — unauditable")
            na = st == "not-applicable"
            if cond == "ai" and na != (not r["ai_product"]):
                fail(f"{v}.{fname}: AI-only field must be not-applicable exactly when "
                     "ai_product is false")
            if cond == "sla" and na != (f["sla_commitment"]["status"] == "absent"):
                fail(f"{v}.{fname}: must be not-applicable exactly when sla_commitment is absent")
            if cond == "dpa" and na != (f["dpa_available"]["status"] == "absent"):
                fail(f"{v}.{fname}: must be not-applicable exactly when dpa_available is absent")
            if cond == "term":
                cause = f["customer_termination_for_cause"]["status"]
                if fname == "refund_on_termination_for_cause":
                    if na != (cause != "present"):
                        fail(f"{v}.{fname}: must be not-applicable exactly when "
                             "customer_termination_for_cause is not present")
                elif fname == "cure_period":
                    if na and cause == "present":
                        fail(f"{v}.{fname}: cannot be not-applicable beside a present "
                             "customer_termination_for_cause (a termination-for-breach clause exists)")
                elif na:
                    fail(f"{v}.{fname}: not-applicable is not a valid status for this field")
            if cond == "data" and na:
                fail(f"{v}.{fname}: not-applicable is not a valid status for this field")
            if cond is None and na:
                fail(f"{v}.{fname}: not-applicable is not a valid status for this field")
        for table, _, most in NUMERIC_GROUPS.values():
            for fname, spec in table.items():
                if fname in f:
                    if isinstance(f[fname], bool) or not isinstance(f[fname], int) or not 0 <= f[fname] <= most:
                        fail(f"{v}.{fname}: must be a whole number of days, got {f[fname]!r}")
                    if (f.get(spec[3]) or {}).get("status") != "present":
                        fail(f"{v}.{fname} without a present {spec[3]}")
        sla_keys = list(SLA_NUMERIC) + [SLA_TERMINATION[0], SLA_SCOPE[0], SLA_OBLIGATION[0], SLA_REMEDY[0]]
        if f["sla_commitment"]["status"] != "present":
            extra = [k for k in sla_keys if k in f] + (["sla_document"] if r.get("sla_document") else [])
            if extra:
                fail(f"{v} carries SLA detail {extra} without a present sla_commitment")
        else:
            up = f.get("sla_uptime_pct")
            if isinstance(up, bool) or not isinstance(up, (int, float)) or not 90 <= up <= 100:
                fail(f"{v}.sla_uptime_pct: a present SLA needs its percentage (90-100), got {up!r}")
            mc = f.get("sla_max_credit_pct")
            if mc is not None and (isinstance(mc, bool) or not isinstance(mc, (int, float))
                                   or not 0 < mc <= 100):
                fail(f"{v}.sla_max_credit_pct: must be a percentage in (0, 100], got {mc!r}")
            if f.get(SLA_SCOPE[0]) not in ENUM_ALLOWED["sla_plan_scope"]:
                fail(f"{v}.sla_plan_scope: must be one of {sorted(ENUM_ALLOWED['sla_plan_scope'])}")
            tr = f.get(SLA_TERMINATION[0]) or {}
            if tr.get("status") not in ("present", "absent", "unclear"):
                fail(f"{v}.sla_termination_right: bad status {tr.get('status')}")
            if tr["status"] == "present" and not tr.get("quote"):
                fail(f"{v}.sla_termination_right present without quote — unauditable")
            if not str(r.get("sla_document") or "").strip():
                fail(f"{v}: a present SLA must name the SLA read in sla_document")
            for key in (SLA_OBLIGATION[0], SLA_REMEDY[0]):
                if f.get(key) not in ENUM_ALLOWED[key]:
                    fail(f"{v}.{key}: must be one of {sorted(ENUM_ALLOWED[key])}, got {f.get(key)!r}")
            rem = f[SLA_REMEDY[0]]
            if rem != "unclear" and tr["status"] != "unclear" \
                    and ("termination" in rem) != (tr["status"] == "present"):
                fail(f"{v}.sla_remedy {rem!r} disagrees with sla_termination_right {tr['status']}")
            if rem in ("none", "termination") and (mc is not None or f["sla_credits_sole_remedy"]["status"] == "present"):
                fail(f"{v}.sla_remedy {rem!r} but the record carries a service credit")
        for fname in V2_ENUM_FIELDS:
            fv = f[fname]
            if not isinstance(fv, dict) or fv.get("value") not in ENUM_ALLOWED[fname] | {"unclear"}:
                fail(f"{v}.{fname}: value must be one of {sorted(ENUM_ALLOWED[fname])} or unclear")
            if fv["value"] not in ("not-addressed", "unclear") and not fv.get("quote"):
                fail(f"{v}.{fname}={fv['value']} without quote — unauditable")
    for cond in STAGED:
        assessed = [r for r in records if r.get("v2_assessed")]
        n = sum(1 for r in assessed if staged_fields(cond)[0] in r["fields"])
        if n and n != len(assessed):
            fail(f"{n} of {len(assessed)} v2-assessed records carry the '{cond}' field group: once it is "
                 "collected every v2-assessed record carries it (unclear where its text was not read)")


def presence_stats(records, fname, v2):
    assessed = [r for r in records if not v2 or r.get("v2_assessed")]
    st = [r["fields"][fname]["status"] for r in assessed]
    present, absent = st.count("present"), st.count("absent")
    n = present + absent
    lo, hi = wilson_ci(present, n)
    s = {"n": n, "present": present, "absent": absent,
         "unclear_excluded": st.count("unclear"),
         "prevalence": round(present / n, 4) if n else None,
         "wilson95": [round(lo, 4), round(hi, 4)]}
    if st.count("not-applicable"):
        s["not_applicable"] = st.count("not-applicable")
    if v2 and len(records) - len(assessed):
        s["not_assessed"] = len(records) - len(assessed)
    return s


def numeric_values(records, fname):
    return sorted(r["fields"][fname] for r in records
                  if isinstance(r["fields"].get(fname), (int, float))
                  and not isinstance(r["fields"].get(fname), bool))


def distribution_stats(vals, unit, n_present=None, ndigits=1):
    n_present = len(vals) if n_present is None else n_present
    pc = lambda q: None if not vals else round(_pct_raw(vals, q), ndigits)
    s = {"n_present": n_present, "n_parsed": len(vals),
         "coverage": round(len(vals) / n_present, 4) if n_present else None, "unit": unit,
         "p25": pc(0.25), "p50": pc(0.50),
         "p75": pc(0.75),
         "min": vals[0] if vals else None, "max": vals[-1] if vals else None}
    if n_present == len(vals) and vals:
        s["coverage"] = 1.0
    tv = top_values(vals)
    if tv:
        s["top_values"] = tv
    return s


def governing_law_root(r):
    v = r.get("governing_law")
    if not v:
        return None
    # Normalize to the primary jurisdiction so a categorical tally groups correctly:
    # "California" and "California (Ireland if customer in EMEA)" are one bucket, not two.
    # The parenthetical conditional is dropped for counting; the verbatim string stays in
    # vendor-corpus.yaml for audit.
    root = str(v).split("(")[0].strip().rstrip(",").strip()
    # 'not stated' is a record-level fact, not a jurisdiction: counting it as a
    # category would let non-answers pad the categorical toward the n>=30 gate
    if root.lower() in ("not stated", "none", "n/a", "unclear"):
        return None
    return root


def governing_law_counts(records):
    gl = {}
    for r in records:
        root = governing_law_root(r)
        if root:
            gl[root] = gl.get(root, 0) + 1
    return gl


def vendor_groups(records, call):
    """Name the vendors behind each count: {call: [vendor, ...]} for one stratum, plus the
    evidentiary quote per vendor. `call(record)` returns (label, quote) or None to leave the
    record out. The lists are the same records the statistics count, so a figure such as
    '6/64' can be opened into WHICH six without reading vendor-corpus.yaml."""
    groups, quotes = {}, {}
    for r in sorted(records, key=lambda r: str(r["vendor"]).lower()):
        got = call(r)
        if not got or got[0] is None:
            continue
        label, quote = got
        groups.setdefault(str(label), []).append(r["vendor"])
        if quote:
            quotes[r["vendor"]] = " ".join(str(quote).split())
    return groups, quotes


def load_reference_forms(corpus_path):
    """Standard-form agreements (Common Paper, Bonterms): committee-drafted templates, one
    document each. They are attached to positions as context and are NEVER records: no form
    enters a numerator, a denominator or a stratum."""
    path = os.path.join(os.path.dirname(os.path.abspath(corpus_path)), "reference-forms.yaml")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        forms = (yaml.safe_load(f) or {}).get("forms") or []
    for fm in forms:
        for key in ("form", "license", "source", "commit", "fields"):
            if key not in fm:
                fail(f"reference form {fm.get('form', '?')} missing '{key}'")
    return forms


def load_signed_agreements(corpus_path):
    """Executed agreements (signed-agreements.yaml beside the corpus) — public procurement
    records and SEC-filed exhibits: what a named buyer and vendor actually signed. Attached to positions as individual cases beside
    the opening-paper figure; like reference forms, never a record and never counted."""
    path = os.path.join(os.path.dirname(os.path.abspath(corpus_path)), "signed-agreements.yaml")
    if not os.path.exists(path):
        return []
    with open(path) as f:
        ags = (yaml.safe_load(f) or {}).get("agreements") or []
    for a in ags:
        for key in ("agreement", "kind", "buyer", "license", "fields"):
            if key not in a:
                fail(f"signed agreement {a.get('agreement', '?')} missing '{key}'")
        if "filing" in a:
            for key in ("filer", "form", "filed", "exhibit", "accession", "url"):
                if key not in a["filing"]:
                    fail(f"signed agreement {a['agreement']}: filing missing '{key}'")
        if a["kind"] not in ("vendor-negotiated", "buyer-master", "buyer-paper"):
            fail(f"signed agreement {a['agreement']}: unknown kind {a['kind']!r}")
    return ags


def signed_entries(agreements, fname, records):
    by_vendor = {r["vendor"]: r for r in records}
    out = []
    for a in agreements:
        fv = a["fields"].get(fname)
        if not isinstance(fv, dict):
            continue
        val = fv.get("status") or fv.get("value")
        if fv.get("status") is not None and val not in REFERENCE_STATUSES:
            continue
        if fv.get("status") is None and val not in ENUM_ALLOWED.get(fname, ()):
            continue
        if val == "present" and not fv.get("quote"):
            fail(f"signed agreement {a['agreement']}.{fname} present without quote")
        e = {"agreement": a["agreement"], "kind": a["kind"], "position": val}
        if a.get("filing"):
            # an SEC exhibit: private-sector paper, with figures the filer was allowed to omit
            e["source"] = "sec-exhibit"
            e["filed"] = str(a["filing"]["filed"])
        if fv.get("quote"):
            e["quote"] = fv["quote"]
        if a["kind"] == "buyer-master" and "adopted_in" in fv:
            if not 0 <= fv["adopted_in"] <= a["signed_copies"]:
                fail(f"signed agreement {a['agreement']}.{fname}: adopted_in out of range")
            e["adopted_in"] = f"{fv['adopted_in']} of {a['signed_copies']}"
        sa = a.get("state_addenda")
        if sa and fname == "liability_cap":
            # the master may be silent while individual States add a cap in their addendum
            e["state_addenda"] = {
                "readable": sa["with_text_layer"], "with_cap": sa["with_liability_cap_sentence"],
                "states": sa["states_with_one"],
                "examples": [{"state": f["state"], "addenda": f["addenda"], "quote": f["quote"]}
                             for f in sa["cap_formulations"][:4]]}
        # the same vendor's OPENING paper, where the corpus holds it: opening vs signed
        rec = by_vendor.get(a.get("corpus_vendor"))
        if rec is not None:
            ov = rec["fields"].get(fname)
            if isinstance(ov, dict) and (ov.get("status") or ov.get("value")):
                e["opening"] = ov.get("status") or ov.get("value")
        out.append(e)
    return out


def reference_entries(forms, fname):
    out = []
    for fm in forms:
        fv = fm["fields"].get(fname)
        if not isinstance(fv, dict):
            continue
        val = fv.get("status") or fv.get("value")
        if fv.get("status") is not None and val not in REFERENCE_STATUSES:
            continue                      # out-of-scope / unclear: the form says nothing here
        if fv.get("status") is None and val not in ENUM_ALLOWED.get(fname, ()):
            continue
        if val == "present" and not fv.get("quote"):
            fail(f"reference form {fm['form']}.{fname} present without quote")
        e = {"form": fm["form"], "license": fm["license"], "position": val}
        if fv.get("quote"):
            e["quote"] = fv["quote"]
        if fv.get("cover_page_variable"):
            e["cover_page_variable"] = True
        out.append(e)
    return out


def _pc(x):
    return f"{100 * x:.0f}%"


# A field group read from one document alone, with its own blind second reading
# (scripts/vendor_second_reading.py, OWN_READINGS): the audit marks each such field
# `compared_in_<tag>_reading` and describes the reading under <block>.
#   tag -> (audit block, what the reader was given, what was read, the block's count of them)
OWN_READINGS = {
    "dpa": ("dpa_reading", "the vendor's DPA alone", "DPAs read", "dpas_read"),
    "termination": ("termination_reading", "the vendor's main terms alone, read for termination rights",
                    "main terms read for them", "main_terms_read"),
    "data_use": ("data_use_reading", "the vendor's main terms alone, read for data, feedback and usage terms",
                 "main terms read for them", "main_terms_read"),
}


def second_reading_note(a, field):
    """(caveat, reader_check) for one field from data/vendor-reader-audit.json, or for a field the
    second reading did not cover when `field` is None."""
    n_v = a["sample"]["vendors"]
    tail = ("Both readings and the adjudicators are models, not experts: two readings that agree "
            "in error are not detected, so this is an upper bound on accuracy. The interval on the "
            "figure is sampling error only.")
    f = a["fields"].get(field) if field else None
    if not f:
        return ("MODEL-READ, and this term was not part of the second reading of "
                f"{n_v} sampled vendors: it has no accuracy check.", None)
    check = {"kind": "second-reader", "sampled_vendors": n_v, "compared": f["compared"],
             "agreement": f["agreement"], "first_reading_accuracy": f["first_reading_accuracy"],
             "accuracy_wilson95": f["accuracy_wilson95"], "corrected": f["resolved_for_second"],
             "unresolved": f["unresolved"], "status": f["status"]}
    supp = f.get("compared_in_supplement")
    own = next((spec for tag, spec in OWN_READINGS.items() if f"compared_in_{tag}_reading" in f), None)
    if own:
        block, read_from, what, count = own
        d = a.get(block) or {}
        check[f"{block.rsplit('_', 1)[0]}_second_readings"] = d.get("vendors", 0)
        head = (f"MODEL-READ from {read_from}. {d.get('vendors', 0)} of the {d.get(count, '?')} "
                f"{what} were read a second time, blind, under the same rubric; on this term the two "
                f"readings agreed on {f['readings_agreed']} of {f['compared']} compared calls")
    elif supp:
        # few vendors carry this term, so the sample alone could not check it (rules of 2026-12-05)
        check["compared_in_sample"], check["compared_in_supplement"] = f["compared_in_sample"], supp
        check["supplement_vendors"] = a["supplement"]["vendors"]
        head = (f"MODEL-READ. {n_v} sampled vendors, and {a['supplement']['vendors']} more whose record "
                "carries an SLA or a breach-notification deadline, were read a second time, blind, under "
                f"the same protocol; on this term the two readings agreed on {f['readings_agreed']} of "
                f"{f['compared']} compared calls ({f['compared_in_sample']} in the sample, {supp} among the "
                "others, who were chosen because the first reading found the term: one it missed altogether "
                "is not caught there)")
    else:
        head = (f"MODEL-READ. {n_v} sampled vendors were read a second time, blind, under the same "
                f"protocol; on this term the two readings agreed on {f['readings_agreed']} of "
                f"{f['compared']} compared calls")
    fresh = f.get("fresh_check")
    if f["status"] == "passed-on-fresh-check":
        lo, hi = fresh["accuracy_wilson95"]
        check["fresh_check"] = {k: fresh[k] for k in ("drawn", "scored", "accuracy", "accuracy_wilson95", "status")}
        right = fresh["agreed"] + fresh["resolved_for_record"]
        return (f"MODEL-READ from {read_from}. The first reading FAILED its check on this term: "
                f"{f['agreed_in_error'] + f['resolved_for_second'] + f['unresolved']} of {f['compared']} audited "
                "calls were wrong, mostly a licence over customer content taken for a right in usage data. The "
                "rule was spelled out, every record whose quote did not show the right was re-read and "
                f"corrected, and the corrected records were checked afresh: {fresh['drawn']} drawn and read "
                f"blind by a different model, {right} of the {fresh['scored']} present-or-absent calls stood, "
                f"{_pc(fresh['accuracy'])} (95% interval {_pc(lo)}-{_pc(hi)}), against a pass rule of 90%. {tail}",
                check)
    diff = f["compared"] - f["readings_agreed"]
    if diff:
        head += (f", and of the {diff} that differed two adjudicators, apart, found "
                 f"{f['resolved_for_first']} for the record, {f['resolved_for_second']} against it "
                 f"(corrected) and split on {f['unresolved']} (counted against it)")
    if f["status"] == "not-checked":
        return (f"{head}. That is fewer than the 15 compared calls the check needs: NOT CHECKED, "
                f"the agreement is reported and proves little. {tail}", check)
    lo, hi = f["accuracy_wilson95"]
    return (f"{head}: first-reading accuracy {_pc(f['first_reading_accuracy'])} (95% interval "
            f"{_pc(lo)}-{_pc(hi)}), against a pass rule of 90%. {tail}", check)


def build(corpus_path, out_path):
    with open(corpus_path) as f:
        corpus = yaml.safe_load(f)
    records = corpus.get("vendors", [])
    if not records:
        sys.exit("FATAL: vendor corpus is empty")
    validate(records)
    forms = load_reference_forms(corpus_path)
    signed = load_signed_agreements(corpus_path)

    n_vendors = len(records)
    oldest = min(str(r["harvested"]) for r in records)
    subsets = {name: [r for r in records if pred(r)] for name, (_, pred) in STRATA.items()}
    positions = {}

    def add(pid, kind, desc, hypothesis, stat, fname=None, call=None, **extra):
        positions[pid] = {"corpus": CORPUS_ID, "kind": kind, "short_description": desc,
                          "hypothesis": hypothesis, **extra,
                          "strata": {name: stat(sub) for name, sub in subsets.items()}}
        if call:
            for name, sub in subsets.items():
                groups, quotes = vendor_groups(sub, call)
                if groups:
                    positions[pid]["strata"][name]["vendors"] = groups
                if name == "all" and quotes:
                    positions[pid]["vendor_quotes"] = quotes
        refs = reference_entries(forms, fname) if fname else []
        if refs:
            positions[pid]["reference_forms"] = refs
        sig = signed_entries(signed, fname, records) if fname else []
        if sig:
            positions[pid]["signed_agreements"] = sig

    def status_call(fname, v2):
        def call(r):
            if v2 and not r.get("v2_assessed"):
                return "not-assessed", None
            fv = r["fields"][fname]
            return fv["status"], fv.get("quote") if fv["status"] == "present" else None
        return call

    def number_call(fname, src=None):
        def call(r):
            if src and not (r.get("v2_assessed") and r["fields"][src]["status"] == "present"):
                return None
            v = r["fields"].get(fname)
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                return None
            return v, None
        return call

    for fname, desc in PRESENCE_FIELDS.items():
        add(f"vendor-{fname.replace('_', '-')}", "presence", desc,
            f"The vendor's public customer terms contain: {desc}.",
            lambda sub, fname=fname: presence_stats(sub, fname, False), fname,
            call=status_call(fname, False))

    staged = {cond for cond in STAGED if carries(records, cond)}
    for fname, (desc, cond) in V2_PRESENCE_FIELDS.items():
        if cond in STAGED and cond not in staged:
            continue
        add(pid_of(fname), "presence", desc,
            f"{FIELD_CONDITION_TEXT.get(fname, CONDITION_TEXT.get(cond, ''))}The vendor's public customer "
            f"terms contain: {desc}.",
            lambda sub, fname=fname: presence_stats(sub, fname, True), fname,
            call=status_call(fname, True))

    for fname, (slug, unit, desc) in NUMERIC_FIELDS.items():
        add(slug, "distribution", desc,
            f"Distribution of {desc.lower()} across vendor public terms.",
            lambda sub, fname=fname, unit=unit: distribution_stats(numeric_values(sub, fname), unit),
            call=number_call(fname))

    for fname, (slug, unit, desc, src) in V2_NUMERIC.items():
        src_pid = f"vendor-{src.replace('_', '-')}"
        add(slug, "distribution", desc,
            f"Distribution of {desc.lower()} across vendor public terms that commit to "
            "notification; open-ended standards ('without undue delay') carry no number and "
            "do not parse.",
            lambda sub, fname=fname, unit=unit, src=src: distribution_stats(
                numeric_values([r for r in sub if r.get("v2_assessed")
                                and r["fields"][src]["status"] == "present"], fname), unit,
                sum(1 for r in sub if r.get("v2_assessed")
                    and r["fields"][src]["status"] == "present")),
            call=number_call(fname, src), source_presence_position=src_pid)

    for cond, (table, read, _) in NUMERIC_GROUPS.items():
        if cond in STAGED and cond not in staged:
            continue
        for fname, (slug, unit, desc, src, how) in table.items():
            add(slug, "distribution", desc,
                f"{FIELD_CONDITION_TEXT.get(src, CONDITION_TEXT[cond])}Distribution of the stated period "
                f"across {read} {how}.",
                lambda sub, fname=fname, unit=unit, src=src: distribution_stats(
                    numeric_values([r for r in sub if r.get("v2_assessed")
                                    and r["fields"][src]["status"] == "present"], fname), unit,
                    sum(1 for r in sub if r.get("v2_assessed")
                        and r["fields"][src]["status"] == "present")),
                call=number_call(fname, src), source_presence_position=pid_of(src))

    # ---- SLA detail set: conditional on a present SLA ------------------------------------
    def with_sla(sub):
        return [r for r in sub if r.get("v2_assessed")
                and r["fields"]["sla_commitment"]["status"] == "present"]

    def sla_exclusions(sub, s):
        """Records outside the conditional denominator, reported like every other position."""
        a = [r for r in sub if r.get("v2_assessed")]
        st = [r["fields"]["sla_commitment"]["status"] for r in a]
        if st.count("absent"):
            s["not_applicable"] = st.count("absent")
        if len(sub) - len(a):
            s["not_assessed"] = len(sub) - len(a)
        return st.count("unclear")

    for fname, (slug, unit, desc, what) in SLA_NUMERIC.items():
        add(slug, "distribution", desc,
            f"{CONDITION_TEXT['sla']}{what}, read from the SLA of the vendor's core service.",
            lambda sub, fname=fname, unit=unit: distribution_stats(
                numeric_values(with_sla(sub), fname), unit, len(with_sla(sub)), ndigits=3),
            call=number_call(fname, "sla_commitment"),
            source_presence_position="vendor-sla-commitment")

    def sla_termination_stats(sub):
        st = [r["fields"][SLA_TERMINATION[0]]["status"] for r in with_sla(sub)]
        present, absent = st.count("present"), st.count("absent")
        n = present + absent
        lo, hi = wilson_ci(present, n)
        s = {"n": n, "present": present, "absent": absent,
             "prevalence": round(present / n, 4) if n else None,
             "wilson95": [round(lo, 4), round(hi, 4)]}
        s["unclear_excluded"] = st.count("unclear") + sla_exclusions(sub, s)
        return s

    def sla_status_call(r):
        if not r.get("v2_assessed"):
            return "not-assessed", None
        sla = r["fields"]["sla_commitment"]["status"]
        if sla != "present":
            return ("not-applicable" if sla == "absent" else "unclear"), None
        fv = r["fields"][SLA_TERMINATION[0]]
        return fv["status"], fv.get("quote") if fv["status"] == "present" else None

    add("vendor-sla-termination-right", "presence", SLA_TERMINATION[1],
        f"{CONDITION_TEXT['sla']}the SLA or the terms' SLA clause lets the customer terminate "
        "after repeated or sustained failure to meet the commitment.",
        sla_termination_stats, call=sla_status_call)

    def sla_scope_stats(sub):
        counts = {}
        for r in with_sla(sub):
            v = r["fields"][SLA_SCOPE[0]]
            counts[v] = counts.get(v, 0) + 1
        s = {"n": sum(counts.values()), "counts": counts}
        unclear = sla_exclusions(sub, s)
        if unclear:
            s["unclear_excluded"] = unclear
        return s

    add("vendor-sla-plan-scope", "categorical", SLA_SCOPE[1],
        f"{CONDITION_TEXT['sla']}whether the commitment covers every paid plan ('all-paid') or "
        "only named plans, tiers or deployment sizes ('plan-gated').",
        sla_scope_stats,
        call=lambda r: ((r["fields"].get(SLA_SCOPE[0]), None) if r in with_sla([r]) else None))

    def sla_enum_stats(key):
        def stats(sub):
            counts, unclear = {}, 0
            for r in with_sla(sub):
                v = r["fields"][key]
                if v == "unclear":
                    unclear += 1
                else:
                    counts[v] = counts.get(v, 0) + 1
            s = {"n": sum(counts.values()), "counts": counts}
            unclear += sla_exclusions(sub, s)
            if unclear:
                s["unclear_excluded"] = unclear
            return s
        return stats

    def sla_enum_call(key):
        return lambda r: ((r["fields"][key], None)
                          if r in with_sla([r]) and r["fields"][key] != "unclear" else None)

    add("vendor-sla-obligation", "categorical", SLA_OBLIGATION[1],
        f"{CONDITION_TEXT['sla']}whether the uptime number is a firm commitment ('firm': the level "
        "will be met) or an efforts undertaking ('efforts': commercially reasonable efforts, "
        "reasonable endeavours, a target or an objective).",
        sla_enum_stats(SLA_OBLIGATION[0]), call=sla_enum_call(SLA_OBLIGATION[0]))
    add("vendor-sla-remedy", "categorical", SLA_REMEDY[1],
        f"{CONDITION_TEXT['sla']}what the document gives the customer when the level is missed: a "
        "service credit or refund ('credit'), a right to terminate for repeated or sustained "
        "failure ('termination'), both, or nothing stated ('none': the customer is left with the "
        "general remedies of the agreement).",
        sla_enum_stats(SLA_REMEDY[0]), call=sla_enum_call(SLA_REMEDY[0]))

    def cap_basis_stats(sub):
        counts = {}
        for r in sub:
            v = r["fields"].get("cap_basis")
            if v:
                counts[v] = counts.get(v, 0) + 1
        return {"n": sum(counts.values()), "counts": counts}
    add("vendor-cap-basis", "categorical", ENUM_FIELDS["cap_basis"],
        "Breakdown of liability cap basis formulations where a cap exists.", cap_basis_stats,
        call=lambda r: (r["fields"].get("cap_basis") or None,
                        (r["fields"].get("liability_cap") or {}).get("quote")))

    for fname, desc in V2_ENUM_FIELDS.items():
        def enum_stats(sub, fname=fname):
            counts = {}
            assessed = [r for r in sub if r.get("v2_assessed")]
            unclear = 0
            for r in assessed:
                v = r["fields"][fname]["value"]
                if v == "unclear":       # the answer lives in a document that was not read
                    unclear += 1
                    continue
                counts[v] = counts.get(v, 0) + 1
            s = {"n": sum(counts.values()), "counts": counts}
            if unclear:
                s["unclear_excluded"] = unclear
            if len(sub) - len(assessed):
                s["not_assessed"] = len(sub) - len(assessed)
            return s
        add(f"vendor-{fname.replace('_', '-')}", "categorical", desc,
            "Breakdown of what vendor public terms say about using customer content (inputs, "
            "outputs, customer data) to train or improve models; 'not-addressed' means the "
            "terms are silent.", enum_stats, fname,
            call=lambda r, fname=fname: (
                (r["fields"][fname]["value"], r["fields"][fname].get("quote"))
                if r.get("v2_assessed") else ("not-assessed", None)))

    def gl_stats(sub):
        gl = governing_law_counts(sub)
        return {"n": sum(gl.values()), "counts": gl}
    add("vendor-governing-law", "categorical", "Governing law (primary jurisdiction as stated)",
        "Breakdown of governing-law jurisdictions in vendor public terms.", gl_stats,
        call=lambda r: (governing_law_root(r), None))

    n_v2 = sum(1 for r in records if r.get("v2_assessed"))
    audit_path = os.path.join(os.path.dirname(os.path.abspath(corpus_path)), "vendor-reader-audit.json")
    audit = None
    if os.path.exists(audit_path):
        with open(audit_path) as f:
            audit = json.load(f)
        # A field that fails its second reading is withheld: it builds no position. Only the data,
        # feedback and usage group can be (rules of 2027-01-01); a number goes with the presence
        # field it hangs on.
        data_fields = set(staged_fields("data")) | set(DATA_NUMERIC)
        if set(audit["failed"]) - data_fields:
            sys.exit(f"FATAL: the second reading failed {audit['failed']}; a failed field is withheld "
                     "from rates (scripts/vendor_second_reading.py) and this builder can withhold only "
                     f"{sorted(data_fields)}")
        for fname in audit["failed"]:
            positions.pop(DATA_NUMERIC[fname][0] if fname in DATA_NUMERIC else pid_of(fname), None)
            for num, spec in DATA_NUMERIC.items():
                if spec[3] == fname:
                    positions.pop(spec[0], None)
        field_of = {slug: fname for table in (NUMERIC_FIELDS, V2_NUMERIC, SLA_NUMERIC, DPA_NUMERIC, TERM_NUMERIC,
                                                  DATA_NUMERIC)
                    for fname, (slug, *_) in table.items()}
        field_of.update({pid: fname for fname, pid in POSITION_IDS.items()})
        for pid, p in positions.items():
            field = field_of.get(pid, pid[len("vendor-"):].replace("-", "_"))
            p["caveat"], check = second_reading_note(audit, field if field in audit["fields"] else None)
            if check:
                p["reader_check"] = check
        # DPAs read at the re-check of 2026-12-19 (scripts/vendor_dpa_recheck.py) are outside the seeded draw
        rechecked = sum(1 for r in records if (r.get("dpa_terms") or {}).get("recheck"))
        if rechecked:
            dpa_fields = {k for k, (_, cond) in V2_PRESENCE_FIELDS.items() if cond == "dpa"} | set(DPA_NUMERIC)
            for pid, p in positions.items():
                if field_of.get(pid, pid[len("vendor-"):].replace("-", "_")) in dpa_fields:
                    p["caveat"] += (
                        f" {rechecked} more DPAs were read on 2026-12-19 at a re-check, each by two readers of "
                        "different models working apart, a call written only where they agreed; those records "
                        "are outside the second-reading draw above and have no accuracy check.")
        # vendors added after the audits were drawn (scripts/vendor_tranche.py) are outside every seeded draw
        added = sum(1 for r in records if r.get("tranche"))
        if added:
            for pid, p in positions.items():
                if field_of.get(pid, pid[len("vendor-"):].replace("-", "_")) in data_fields:
                    continue        # read on 2027-01-01 with every other record, and inside that draw
                p["caveat"] += (
                    f" {added} of the records were added after the second reading was drawn, each read by two "
                    "readers of different models working apart with every difference adjudicated twice; they are "
                    "outside the audit above and have no accuracy check.")
        # the data, feedback and usage terms were read from the main terms as fetched on a later day
        blocks = [r[STAGED["data"]] for r in records if r.get(STAGED["data"])]
        if blocks:
            man_path = os.path.join(os.path.dirname(os.path.abspath(corpus_path)), "vendor-text-manifest.yaml")
            rests_on = {}
            if os.path.exists(man_path):
                with open(man_path) as f:
                    rests_on = {e["vendor"]: next((d["sha256"] for d in e["documents"] if d["role"] == "main"), None)
                                for e in yaml.safe_load(f)["vendors"]}
            later = sum(1 for r in records if r.get(STAGED["data"])
                        and r[STAGED["data"]]["sha256"] != rests_on.get(r["vendor"]))
            day = max(str(b["read"]) for b in blocks)
            for pid, p in positions.items():
                if field_of.get(pid, pid[len("vendor-"):].replace("-", "_")) in data_fields:
                    p["caveat"] += (
                        f" Read on {day} from each vendor's main terms as fetched that day: for {later} of the "
                        f"{len(blocks)} read, that text is not the one the rest of the record rests on (the page "
                        "had changed, or an archived copy was read). A matter the main terms leave to another "
                        "document (a DPA, an order form, a separate policy) is unclear, not absent.")
        rescore_path = os.path.join(os.path.dirname(os.path.abspath(corpus_path)), "vendor-sla-rescore.yaml")
        if os.path.exists(rescore_path):
            with open(rescore_path) as f:
                rescore = yaml.safe_load(f)
            moved = sorted(e["vendor"] for e in rescore["vendors"]
                           if e["was"] == "absent" and e.get("now") == "present")
            read = sum(1 for e in rescore["vendors"] if e.get("readings"))
            ag = rescore["agreement_of_readers_a_and_b"]
            for pid, key in (("vendor-sla-obligation", "sla_obligation"), ("vendor-sla-remedy", "sla_credit")):
                positions[pid]["caveat"] = (
                    f"MODEL-READ on 2026-12-19 by two readers of different models working apart, from the "
                    f"SLA text of {read} vendors as it stood that day; on "
                    f"{'the framing' if key == 'sla_obligation' else 'whether a credit or refund is given'} "
                    f"they agreed on {ag[key]} calls, and a third reader settled the rest. Agreement between "
                    "model readers is not accuracy and this term has no accuracy check. 'Efforts' and 'firm' "
                    "describe the wording; what either is worth depends on the governing law. 'None' means "
                    "the SLA names no remedy, not that the customer has none.")
                positions[pid].pop("reader_check", None)
            positions["vendor-sla-commitment"]["caveat"] += (
                " RULE CHANGED 2026-12-19: an uptime number counts however the undertaking is framed (firm, or "
                "commercially reasonable efforts, reasonable endeavours, a target); until then an efforts-framed "
                f"number with no credit behind it was scored absent. {len(moved)} records moved to present on that "
                f"change ({', '.join(moved)}). The second-reading figures above were measured under the earlier rule.")
    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "Vendor Public Terms",
            "measurement": "model-extracted",
            "citation": ("Public customer agreements (ToS/MSA) of SaaS and AI vendors, from "
                          "vendor websites, vendor repositories and the Open Terms Archive; "
                          "see per-record sources and harvest dates in vendor-corpus.yaml"),
            "license": "facts extracted from public documents; quotes are brief excerpts for audit",
            "n_documents": n_vendors,
            "contract_type": "saas and ai vendor public terms",
            # machine-readable record ages: vendor terms change without notice, so this
            # corpus goes stale record-by-record, independently of the index build date —
            # the query engine warns from these when the oldest record ages out
            "oldest_record": oldest,
            "newest_record": max(str(r["harvested"]) for r in records),
            # provenance coverage of the OTA pin layer (scripts/ota_sync.py): how many
            # records anchor to an immutable archive snapshot, and how many of those had
            # every evidentiary quote re-verified against it
            "ota_pinned": sum(1 for r in records if r.get("ota")),
            "ota_verified": sum(1 for r in records
                                if (r.get("ota") or {}).get("status") == "verified"),
            "v2_assessed": n_v2,
            "reference_forms": [fm["form"] for fm in forms],
            "signed_agreements": [a["agreement"] for a in signed],
            "strata_definitions": {name: text.format(n=len(subsets[name]))
                                   for name, (text, _) in STRATA.items()},
            "calibration_notes": [
                "Self-selected sample: vendors with public, fetchable terms; enterprise-negotiated paper is invisible and often differs materially — treat prevalence as describing the vendor's OPENING paper, not negotiated outcomes.",
                "Model-extracted, not expert-labeled: present-fields carry verbatim quotes for audit; 'unclear' records are excluded from denominators and their count is shown per position.",
                f"Point-in-time: oldest record harvested {oldest}; vendor terms change without notice.",
                "This corpus grows by harvest tranches; small-n gates apply until it crosses the reporting thresholds.",
                *([f"Second reading ({audit['sample']['vendors']} vendors, half of them AI products, read again blind; every difference adjudicated twice against the text; rules fixed before the sample was drawn): {len(audit['passed'])} terms pass at 90% first-reading accuracy, {len(audit['not_checked'])} had fewer than 15 compared calls and are not checked, {('none failed' if not audit['failed'] else str(len(audit['failed'])) + ' failed and build no position (' + ', '.join(audit['failed']) + ')')}.{(' One more failed, and passed a fresh check once its records were corrected (' + ', '.join(audit['passed_on_fresh_check']) + ').') if audit.get('passed_on_fresh_check') else ''} {len(audit['corrections'])} calls were corrected and {len(audit['unresolved'])} stay unresolved{(' (a third reading settled ' + str(sum(1 for u in audit['unresolved'] if u.get('settled_for'))) + ' of them and the records follow it: they still count against the first reading)') if any(u.get('settled_for') for u in audit['unresolved']) else ''}.{(' The SLA details and the breach-notification deadline were checked on ' + str(audit['supplement']['vendors']) + ' further vendors that carry them.') if audit.get('supplement') else ''} The segment and AI-product labels the strata rest on were re-read too (segment {_pc(audit['fields']['segment']['first_reading_accuracy'])}, AI product {_pc(audit['fields']['ai_product']['first_reading_accuracy'])}). The second reader and the adjudicators are models, not experts: this bounds accuracy from above. Per-term figures: data/vendor-reader-audit.json."] if audit else []),
                f"Field set v2 (AI-era and operational terms) is assessed on {n_v2} of {n_vendors} records; the rest are 'not assessed', excluded from those denominators and counted per position. AI-only positions and the SLA sole-remedy position are conditional: their denominator is the applicable subset.",
                "The sample is not balanced across segments or product types: AI providers and self-serve terms are over-represented relative to the enterprise SaaS market, and the largest enterprise vendors' agreements are mostly absent. Read the segment and ai-provider strata before treating 'all' as one market.",
                "Segment and AI-product labels classify the harvested DOCUMENT by a written rubric (harvest protocol), not the company; they are curated judgments, not vendor self-descriptions.",
                "A commitment that lives in a separate document that was not read (a DPA, an SLA) is recorded 'unclear', not 'absent' — so breach-notification and SLA figures describe what the read documents state.",
                "'absent' means absent from the documents read. Many vendors incorporate service-specific or product terms that were not read; where the main terms do not point to them for a topic, a commitment sitting there is invisible and the field reads 'absent' (SLA, beta and price-change terms are the most exposed). Where the document read is only one part of the agreement and the liability, amendment or dispute clauses sit in another part, that part is read too and listed under the record's supplements.",
            ],
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    print(f"Wrote {out_path}: {len(positions)} positions from {n_vendors} vendors "
          f"({n_v2} v2-assessed, {len(forms)} reference forms)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.corpus, args.out)
