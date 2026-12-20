#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Build a schema-1.2 market-index fragment from MAUD (Wang et al. 2023).

153 public-target merger agreements, expert-annotated for the 2021 ABA Public Target Deal
Points Study. Source: raw/main.csv inside data.zip of github.com/TheAtticusProject/maud
(one row per agreement; clause-text columns paired with expert answer columns).

Presence positions come from Yes/No answer columns; categorical positions from
multiple-choice answer columns. "(None entered)" cells are annotation gaps, not negative
answers: they are excluded from denominators and their count is reported per stratum.

Usage:
    python3 build_index_maud.py --maud-csv data/raw/main.csv --out maud.yaml
"""
import argparse
import csv
import datetime
import math
import sys

import yaml

INDEX_SCHEMA_VERSION = "1.2"
CORPUS_ID = "maud-v1"
EXPECTED_ROWS = 153
NONE = "(None entered)"

# Y/N answer columns -> presence positions (buyer-relevant deal points)
PRESENCE = {
    "maud-back-door-mae": ('Agreement includes "Back-Door" MAE-Answer',
        "Back-door MAE (standalone no-MAE closing condition)",
        "The agreement includes a 'back-door' MAE: a standalone no-MAE-since-signing closing condition beyond the R&W bringdown."),
    "maud-mae-forward-looking": ('MAE Forward looking standard (Y/N)',
        "MAE definition includes a forward-looking standard",
        "The MAE definition includes a forward-looking standard (e.g. 'would reasonably be expected to have')."),
    "maud-mae-prospects": ('MAE definition includes reference to Target "prospects" (Y/N)',
        "MAE definition references Target 'prospects'",
        "The MAE definition includes a reference to the Target's 'prospects'."),
    "maud-mae-pandemic-carveout": ('Pandemic or other public health event-Answer (Y/N)',
        "MAE carve-out: pandemic/public-health event",
        "The MAE definition carves out pandemics or other public-health events."),
    "maud-mae-covid-reference": ('Pandemic or other public health event: Specific reference to COVID-19',
        "MAE pandemic carve-out names COVID-19",
        "The pandemic carve-out refers specifically to COVID-19."),
    "maud-mae-projections-carveout": ('Failure to meet projections (Y/N)',
        "MAE carve-out: failure to meet projections",
        "The MAE definition carves out failure to meet projections."),
    "maud-mae-change-in-law-carveout": ('Change in law (Y/N)',
        "MAE carve-out: change in law",
        "The MAE definition carves out changes in law."),
    "maud-cor-intervening-event": ('COR permitted in response to Intervening Event',
        "Change of recommendation permitted for Intervening Event",
        "The target board may change its recommendation in response to an Intervening Event (not only a Superior Offer)."),
    "maud-no-shop-rep-liability": ('Liability for breaches of no-shop by Target Representatives (Y/N)',
        "Target liable for no-shop breaches by its representatives",
        "The target bears liability for no-shop breaches committed by its representatives."),
    "maud-ordinary-course-pandemic-carveout": ('Ordinary Course Covenant includes carve-out for Pandemic responses-Answer (Y/N)',
        "Ordinary-course covenant carves out pandemic responses",
        "The ordinary-course interim operating covenant carves out pandemic responses."),
    "maud-ordinary-course-past-practice": ('Includes "consistent with past practice"',
        "Ordinary-course covenant includes 'consistent with past practice'",
        "The ordinary-course covenant includes a 'consistent with past practice' qualifier."),
    # -- MAE carve-out taxonomy (P5b). Full 153-row coverage, no '(None entered)'.
    "maud-mae-carveout-economic": ('General economic and financial conditions (Y/N)',
        "MAE carve-out: general economic/financial conditions",
        "The MAE definition carves out general economic and financial conditions."),
    "maud-mae-carveout-political": ('General political and/or social conditions (Y/N)',
        "MAE carve-out: general political/social conditions",
        "The MAE definition carves out general political and/or social conditions."),
    "maud-mae-carveout-industry": ("Changes in Target's industry (Y/N)",
        "MAE carve-out: changes in the target's industry",
        "The MAE definition carves out changes in the target's industry."),
    "maud-mae-carveout-gaap": ('Changes in GAAP or other accounting principles (Y/N)',
        "MAE carve-out: changes in GAAP/accounting principles",
        "The MAE definition carves out changes in GAAP or other accounting principles."),
    "maud-mae-carveout-announcement": ('Announcement, pendency or consummation of deal (Y/N)',
        "MAE carve-out: announcement/pendency/consummation of the deal",
        "The MAE definition carves out effects of the announcement, pendency, or consummation of the deal itself (see maud-mae-apc-scope for which of the three)."),
    "maud-mae-carveout-market-price": ("Changes in market price/trading volume of Target's securities or credit rating (Y/N)",
        "MAE carve-out: target's stock price / trading volume / credit rating",
        "The MAE definition carves out changes in the market price or trading volume of the target's securities or its credit rating."),
    "maud-mae-carveout-war-fm": ('War, terrorism, natural disasters, "acts of God" or force majeure-Answer (Y/N)',
        "MAE carve-out: war/terrorism/natural disaster/force majeure",
        "The MAE definition carves out war, terrorism, natural disasters, 'acts of God' or force majeure (see maud-mae-wnaf-scope for which)."),
    "maud-mae-ability-to-consummate": ("MAE definition includes adverse impact on Target's ability to consummate (Y/N)",
        "MAE includes impact on target's ability to consummate",
        "The MAE definition includes an adverse impact on the target's ability to consummate the transaction."),
    "maud-mae-relational-carveout": ('Relational language (MAE carveout)-Answer (Y/N)',
        "MAE carve-outs use relational language",
        "The MAE carve-outs are measured relationally (effects counted only relative to other industry participants)."),
    "maud-negative-covenant-pandemic-carveout": ('Negative Interim Covenant includes carveout for pandemic responses-Answer (Y/N)',
        "Negative interim covenant carves out pandemic responses",
        "The negative interim operating covenants carve out pandemic responses."),
    # -- Disproportionate-impact modifiers, per carve-out, CONDITIONAL: the denominator is
    # agreements whose MAE definition carries that carve-out (4th tuple element = the
    # condition column; rows failing it are reported as not_applicable). NB the aggregate
    # 'A/P/C subject to "disproportionate impact" modifier-Answer (Y/N)' column reads 'No'
    # for all 153 rows and is contradicted by these per-carve-out columns (economic Yes=134)
    # — a CSV artifact, deliberately NOT indexed.
    "maud-mae-dispro-economic": ('General economic and financial conditions: subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the economic-conditions carve-out",
        "Among agreements whose MAE carves out general economic/financial conditions: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'General economic and financial conditions (Y/N)'),
    "maud-mae-dispro-political": ('General political and/or social conditions:  subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the political/social carve-out",
        "Among agreements whose MAE carves out political/social conditions: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'General political and/or social conditions (Y/N)'),
    "maud-mae-dispro-industry": ("Change in Target's industry: subject to \"disproportionate impact\" modifier",
        "Disproportionate-impact qualifier on the industry-changes carve-out",
        "Among agreements whose MAE carves out changes in the target's industry: the carve-out is subject to a 'disproportionate impact' qualifier.",
        "Changes in Target's industry (Y/N)"),
    "maud-mae-dispro-law": ('Change in law:  subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the change-in-law carve-out",
        "Among agreements whose MAE carves out changes in law: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'Change in law (Y/N)'),
    "maud-mae-dispro-gaap": ('Changes in GAAP or other accounting principles:  subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the GAAP carve-out",
        "Among agreements whose MAE carves out GAAP/accounting changes: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'Changes in GAAP or other accounting principles (Y/N)'),
    "maud-mae-dispro-projections": ('Failure to meet projections: subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the projections carve-out",
        "Among agreements whose MAE carves out failure to meet projections: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'Failure to meet projections (Y/N)'),
    "maud-mae-dispro-market-price": ("Target's securities or credit rating: subject to \"disproportionate impact\" modifier",
        "Disproportionate-impact qualifier on the stock-price/credit-rating carve-out",
        "Among agreements whose MAE carves out stock-price/trading-volume/credit-rating changes: the carve-out is subject to a 'disproportionate impact' qualifier.",
        "Changes in market price/trading volume of Target's securities or credit rating (Y/N)"),
    "maud-mae-dispro-pandemic": ('Pandemic or other public health event:  subject to "disproportionate impact" modifier',
        "Disproportionate-impact qualifier on the pandemic carve-out",
        "Among agreements whose MAE carves out pandemics/public-health events: the carve-out is subject to a 'disproportionate impact' qualifier.",
        'Pandemic or other public health event-Answer (Y/N)'),
}

# multiple-choice answer columns -> categorical positions
CATEGORICAL = {
    "maud-consideration-type": ('Type of Consideration-Answer',
        "Deal consideration type",
        "Breakdown of deal consideration (all cash / all stock / mixed)."),
    "maud-specific-performance": ('Specific Performance-Answer',
        "Specific performance formulation",
        "Whether the parties are 'entitled to' or only 'entitled to seek' specific performance."),
    "maud-rw-bringdown-standard": ('Accuracy of Target "General" R&W: Bringdown Standard Answer',
        "General R&W bringdown standard",
        "Closing-condition accuracy standard for the target's general R&Ws."),
    "maud-covenant-compliance-standard": ('Compliance with Target Covenant Closing Condition-Answer',
        "Covenant-compliance closing-condition standard",
        "Whether the covenant-compliance closing condition applies to all covenants in the aggregate or each covenant."),
    "maud-knowledge-definition": ('Knowledge Definition-Answer',
        "Knowledge definition (actual vs constructive)",
        "Whether 'knowledge' is defined as actual or constructive knowledge."),
    "maud-tail-period": ('Tail Period Length-Answer',
        "Termination-fee tail period length",
        "Tail period during which a topping deal triggers the termination fee."),
    "maud-matching-rights-period": ('Initial matching rights period (COR)-Answer',
        "Initial matching-rights period (change of recommendation)",
        "Length of the buyer's initial matching-rights period before a change of recommendation."),
    "maud-antitrust-efforts-standard": ('General Antitrust Efforts Standard-Answer',
        "General antitrust efforts standard",
        "The general antitrust efforts standard (reasonable best efforts / flat / commercially reasonable)."),
    "maud-antitrust-limitations": ('Limitations on Antitrust Efforts-Answer',
        "Limitations on antitrust efforts",
        "Limits on the buyer's antitrust divestiture/remedy obligations (incl. hell-or-high-water)."),
    "maud-ftr-triggers": ('FTR Triggers-Answer',
        "Fiduciary termination right triggers",
        "Triggers for the target's fiduciary termination right."),
    "maud-superior-offer-stock-threshold": ('Definition includes stock deals-Answer',
        "Superior Offer definition: stock-deal threshold",
        "Share threshold a competing stock deal must reach to qualify as a Superior Offer."),
    "maud-mae-taken-as-whole": ('MAE applies to Target and subsidiaries (MAE)-Answer',
        "MAE measured against Target and subsidiaries taken as a whole",
        "Whether the MAE definition applies to the Target and its subsidiaries 'taken as a whole'."),
    # -- P5b additions. NB 'COR standard (board determination only)-answer' is deliberately
    # NOT indexed: 143/153 rows are '(None entered)', leaving n=10 — permanently below the
    # n>=30 gate; the position would never clear.
    "maud-mae-fls-standard": ('FLS (MAE) Standard-Answer',
        "MAE forward-looking standard formulation",
        "Formulation of the MAE forward-looking standard ('would reasonably be expected to', bare 'would', 'could'); 'No' = no forward-looking standard (see maud-mae-forward-looking)."),
    "maud-mae-apc-scope": ('A/P/C application to-Answer',
        "Announcement carve-out scope (announcement/pendency/consummation)",
        "Which of announcement, pendency, and consummation the deal-announcement MAE carve-out covers; 'No' = no such carve-out."),
    "maud-mae-wnaf-scope": ('W/N/A/F applies to-Answer',
        "War/disaster carve-out scope",
        "Which of war-or-terrorism, natural disaster, 'act of God', and force majeure the MAE carve-out covers; 'No' = no such carve-out."),
    "maud-mae-wnaf-dispro-scope": ('W/N/A/F subject to "disproportionate impact"-Answer',
        "Disproportionate-impact qualifier scope on the war/disaster carve-out",
        "Which limbs of the war/terrorism/natural-disaster/force-majeure carve-out carry a 'disproportionate impact' qualifier; 'No' = none do."),
    "maud-ftr-matching-rights-period": ('Initial matching rights period (FTR)-Answer',
        "Initial matching-rights period (fiduciary termination right)",
        "Length of the buyer's initial matching-rights period before the target may terminate for a Superior Offer."),
    "maud-ftr-matching-rights-modifications": ('Additional matching rights period for modifications (FTR)-Answer',
        "Additional matching-rights period for modified offers (FTR)",
        "Additional matching-rights period when a Superior Offer is modified, on the fiduciary-termination path."),
    "maud-cor-matching-rights-modifications": ('Additional matching rights period for modifications (COR)-Answer',
        "Additional matching-rights period for modified offers (COR)",
        "Additional matching-rights period when a Superior Offer is modified, on the change-of-recommendation path; 'None' is a genuine answer (no additional period)."),
    "maud-ftr-limitations": ('Limitations on FTR Exercise-Answer',
        "Limitations on exercising the fiduciary termination right",
        "No-shop-breach limitations on the target's ability to exercise its fiduciary termination right."),
    "maud-no-shop-board-trigger": ('Fiduciary exception: Board determination trigger (no shop)-Answer',
        "Fiduciary-exception trigger to the no-shop",
        "What the target board must determine to engage with an unsolicited bidder: a Superior Offer (or one reasonably likely), or any Acquisition Proposal."),
    "maud-knowledge-constructive-basis": ('Constructive Knowledge-Answer',
        "Constructive-knowledge basis (investigation vs role)",
        "Among agreements defining knowledge constructively: whether it is based on investigation/inquiry or on role (see maud-knowledge-definition for the actual-vs-constructive split; actual-knowledge deals appear as unclear_excluded)."),
    "maud-ordinary-course-consent": ('Buyer consent requirement (ordinary course)-Answer',
        "Buyer-consent standard in the ordinary-course covenant",
        "Whether buyer consent to ordinary-course deviations is flat or may not be unreasonably withheld, conditioned or delayed."),
    "maud-ordinary-course-efforts": ('Ordinary course efforts standard-Answer',
        "Ordinary-course covenant efforts standard",
        "Efforts standard on the ordinary-course covenant: flat covenant, commercially reasonable efforts, or reasonable best efforts."),
    "maud-negative-covenant-consent": ('Buyer consent requirement (negative interim covenant)-Answer',
        "Buyer-consent standard in the negative interim covenants",
        "Whether buyer consent under the negative interim covenants is flat or may not be unreasonably withheld, conditioned or delayed."),
    "maud-negative-covenant-consent-application": ('Application of Buyer consent requirement (negative interim covenant)-Answer',
        "Scope of the negative-covenant consent standard",
        "Whether the reasonableness consent standard applies to all negative covenants or only specified ones."),
}

# strata: deal-consideration families with n >= 30
CONSIDERATION = 'Type of Consideration-Answer'
STRATA_MIN_N = 30


def wilson_ci(k, n, z=1.959964):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def stratum_key(row):
    v = row.get(CONSIDERATION, "")
    if v == "All Cash":
        return "all-cash"
    if v == "All Stock":
        return "all-stock"
    return "mixed-or-other"


def build(csv_path, out_path):
    csv.field_size_limit(sys.maxsize)
    with open(csv_path) as f:
        rows = list(csv.DictReader(f))
    n_docs = len(rows)
    uniq = len({r["Filename (anon)"] for r in rows})
    if n_docs != EXPECTED_ROWS or uniq != EXPECTED_ROWS:
        sys.exit(f"FATAL: expected {EXPECTED_ROWS} unique agreements, found {n_docs} rows / "
                 f"{uniq} unique — not the published MAUD raw/main.csv")

    strat_counts = {}
    for r in rows:
        k = stratum_key(r)
        strat_counts[k] = strat_counts.get(k, 0) + 1
    strata = {"all": None} | {k: k for k, c in sorted(strat_counts.items(), key=lambda x: -x[1])
                              if c >= STRATA_MIN_N}

    def stratum_rows(s):
        return rows if strata[s] is None else [r for r in rows if stratum_key(r) == strata[s]]

    # a renamed or missing column would silently zero a position; fail loud instead
    header = set(rows[0].keys())
    mapped = ({spec[0] for spec in PRESENCE.values()}
              | {spec[3] for spec in PRESENCE.values() if len(spec) > 3}
              | {spec[0] for spec in CATEGORICAL.values()})
    missing = sorted(c for c in mapped if c not in header)
    if missing:
        sys.exit(f"FATAL: {len(missing)} mapped columns absent from CSV (not the published "
                 f"MAUD raw/main.csv?): {missing[:3]}")

    positions = {}
    for slug, spec in PRESENCE.items():
        col, short, hyp = spec[0], spec[1], spec[2]
        cond_col = spec[3] if len(spec) > 3 else None
        per_stratum = {}
        for s in strata:
            srows = stratum_rows(s)
            if cond_col:
                # conditional position: denominator = rows where the condition column is Yes
                # (e.g. a disproportionate-impact qualifier only exists where its carve-out
                # does); rows failing the condition are not_applicable, never 'absent'
                app = [r for r in srows
                       if str(r.get(cond_col, "")).strip().lower().startswith("yes")]
                not_applicable = len(srows) - len(app)
            else:
                app, not_applicable = srows, 0
            vals = [str(r.get(col, "")).strip() for r in app]
            yes = sum(1 for v in vals if v.lower().startswith("yes"))
            no = sum(1 for v in vals if v.lower().startswith("no"))
            excluded = len(vals) - yes - no
            n = yes + no
            lo, hi = wilson_ci(yes, n)
            per_stratum[s] = {
                "n": n, "present": yes, "absent": no,
                "unclear_excluded": excluded,
                "prevalence": round(yes / n, 4) if n else None,
                "wilson95": [round(lo, 4), round(hi, 4)],
            }
            if cond_col:
                per_stratum[s]["not_applicable"] = not_applicable
        positions[slug] = {"corpus": CORPUS_ID, "kind": "presence",
                           "short_description": short, "hypothesis": hyp,
                           "strata": per_stratum}

    # MAUD's deals were signed in 2020 and 2021, when nearly every pandemic carve-out named
    # COVID-19. While the 2022-onward lens lands in another band the engine makes no call
    # from this figure (query_market.DEFERRED_READS); the figure is reported either way.
    if "maud-mae-covid-reference" in positions:
        positions["maud-mae-covid-reference"]["read_defers_to"] = ["edgar-ma-mae-covid-reference"]
        positions["maud-mae-covid-reference"]["caveat"] = (
            "VINTAGE: these agreements were signed in 2020 and 2021, at the height of the "
            "pandemic. For a deal signed now, read whether naming COVID-19 is market from "
            "edgar-ma-mae-covid-reference (2022 onward), not from this figure.")

    for slug, (col, short, hyp) in CATEGORICAL.items():
        per_stratum = {}
        for s in strata:
            counts = {}
            excluded = 0
            for r in stratum_rows(s):
                v = str(r.get(col, "")).strip()
                if not v or v == NONE:
                    excluded += 1
                    continue
                counts[v] = counts.get(v, 0) + 1
            per_stratum[s] = {"n": sum(counts.values()), "counts": counts,
                              "unclear_excluded": excluded}
        positions[slug] = {"corpus": CORPUS_ID, "kind": "categorical",
                           "short_description": short, "hypothesis": hyp,
                           "strata": per_stratum}

    # Source inconsistency the conditional positions would otherwise hide: rows where the
    # qualifier column says Yes although the carve-out column says No. They fall outside the
    # denominator (not_applicable); the count is published so a reader can see how many.
    stray = {slug: sum(1 for r in rows
                       if not str(r.get(spec[3], "")).strip().lower().startswith("yes")
                       and str(r.get(spec[0], "")).strip().lower().startswith("yes"))
             for slug, spec in PRESENCE.items() if len(spec) > 3}
    cond_note = []
    if sum(stray.values()):
        detail = ", ".join(f"{slug.replace('maud-mae-dispro-', '')} {k}"
                           for slug, k in stray.items() if k)
        cond_note = [
            f"Source inconsistency in the conditional positions: in {sum(stray.values())} cells the "
            "annotation records a disproportionate-impact qualifier on a carve-out the same row "
            f"says the MAE does not contain ({detail}). Those rows are not_applicable for that "
            "position — outside the denominator, never counted as a qualifier — so each figure "
            "could move by that many agreements if the carve-out answer, not the qualifier "
            "answer, is the mistaken one."]
    index = {
        "schema_version": INDEX_SCHEMA_VERSION,
        "corpora": {CORPUS_ID: {
            "name": "MAUD",
            "measurement": "expert-annotated",
            "citation": ("Wang, S. H. et al., 'MAUD: An Expert-Annotated Legal NLP Dataset for "
                         "Merger Agreement Understanding', arXiv:2301.00876 (2023); annotations "
                         "underlying the 2021 ABA Public Target Deal Points Study"),
            "license": "CC BY 4.0 (Atticus Project release)",
            "n_documents": n_docs,
            "contract_type": "public-target merger agreements (US)",
            "strata_definitions": {"all": f"All {n_docs} agreements"} | {
                s: f"Deal consideration '{s}', n={strat_counts.get(s)}"
                for s in strata if s != "all"},
            "calibration_notes": [
                "Public-target US merger agreements only — SEC-filed, heavily negotiated paper; private-deal practice differs materially and is not represented.",
                "Deal vintage clusters around 2020-2021 (the 2021 ABA study window); pandemic-era carve-out rates in particular reflect that moment, not a timeless baseline.",
                "Expert-annotated multiple-choice answers; '(None entered)' cells are annotation gaps, excluded from denominators and reported per stratum as unclear_excluded.",
                "Deal-point definitions follow the ABA study's taxonomy; check the position's hypothesis before matching it to a drafting question.",
                "maud-mae-dispro-* positions are CONDITIONAL: the denominator is agreements whose MAE carries that carve-out (rows without it are not_applicable, never 'absent'), so quote them as 'of deals with the carve-out, X% qualify it', never as a share of all deals. The CSV's aggregate A/P/C disproportionate-impact column reads 'No' for all 153 rows and is contradicted by the per-carve-out columns — it is a data artifact and is not indexed.",
            ] + cond_note,
        }},
        "built": datetime.date.today().isoformat(),
        "positions": positions,
    }
    with open(out_path, "w") as f:
        yaml.safe_dump(index, f, sort_keys=False, allow_unicode=True, width=110)
    print(f"Wrote {out_path}: {len(positions)} positions "
          f"({len(PRESENCE)} presence, {len(CATEGORICAL)} categorical) from {n_docs} agreements; "
          f"strata: {list(strata)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--maud-csv", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    build(args.maud_csv, args.out)
