#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""What a reader's measured error does to a prevalence figure.

A model-read figure is "the share of agreements in which the reader said yes". The reader
misses some clauses and finds some that are not there, and the two errors need not cancel. On
the calibration documents both are counted against a reference, so the figure can be corrected
for them and its interval widened to carry the uncertainty of that correction.

  sensitivity   of the documents where the reference says present, the share the reader found
  specificity   of the documents where the reference says absent, the share the reader left

  adjusted = (observed + specificity - 1) / (sensitivity + specificity - 1)     (Rogan-Gladen)

The interval is Lang and Reiczigel's (Lang, Z. & Reiczigel, J., 'Confidence limits for
prevalence of disease adjusted for estimated sensitivity and specificity', Preventive
Veterinary Medicine 113 (2014) 13-22): closed form, and it carries the sampling error of the
figure, of the sensitivity and of the specificity together. tests/test_reader_error.py checks
its coverage by simulation at the sample sizes this index has.

Two references are scored, because nobody knows which is right where they differ:
  expert        the corpus's own labels, as published;
  adjudicated   the same labels, changed only where two adjudicators working apart both
                found, with a quote verified in the text, that the reader was right.
The published interval is the ENVELOPE of the two: it runs from the lower of the two lower
limits to the higher of the two upper limits. The point figure is the adjudicated one.

What this does not do: it assumes the reader errs on the corpus as it errs on the calibration
documents, which are older and of other kinds; and where the unit is a relationship of several
exhibits it applies a per-document error to the group. Both are stated beside the figure.
"""
import math

Z95 = 1.959964


def wilson_ci(k, n, z=Z95):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def confusion(pairs):
    """pairs of (reader, reference) booleans -> counts. A None on either side is left out."""
    t = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    for a, g in pairs:
        if a is None or g is None:
            continue
        t[("t" if a == g else "f") + ("p" if a else "n")] += 1
    return t


def rates(t):
    """Sensitivity and specificity with their Wilson intervals, from confusion counts."""
    pos, neg = t["tp"] + t["fn"], t["tn"] + t["fp"]
    out = {"reference_yes": pos, "reference_no": neg,
           "found": t["tp"], "missed": t["fn"], "left": t["tn"], "false_finds": t["fp"]}
    for name, k, n in (("sensitivity", t["tp"], pos), ("specificity", t["tn"], neg)):
        lo, hi = wilson_ci(k, n)
        out[name] = round(k / n, 4) if n else None
        out[name + "_wilson95"] = [round(lo, 4), round(hi, 4)] if n else None
    return out


def adjusted(k, n, t, z=Z95):
    """Rogan-Gladen point figure and Lang-Reiczigel interval.

    k of n documents read as present; t the reader's confusion counts on the calibration set.
    Returns None where the calibration set cannot support a correction (no reference-yes or
    no reference-no documents, or a reader no better than chance)."""
    n_se, n_sp = t["tp"] + t["fn"], t["tn"] + t["fp"]
    if not n or not n_se or not n_sp:
        return None
    se, sp = t["tp"] / n_se, t["tn"] / n_sp
    if se + sp - 1 <= 0:
        return None
    point = min(1.0, max(0.0, (k / n + sp - 1) / (se + sp - 1)))
    # Lang-Reiczigel: each proportion is shrunk a little towards one half before the delta
    # method, which is what keeps the interval honest at small samples and at 0 or 1
    n_, p_ = n + z * z, (k + z * z / 2) / (n + z * z)
    nse_, se_ = n_se + 2, (t["tp"] + 1) / (n_se + 2)
    nsp_, sp_ = n_sp + 2, (t["tn"] + 1) / (n_sp + 2)
    youden = se_ + sp_ - 1
    if youden <= 0:
        return None
    est = (p_ + sp_ - 1) / youden
    se_est = math.sqrt(p_ * (1 - p_) / n_
                       + se_ * (1 - se_) / nse_ * est ** 2
                       + sp_ * (1 - sp_) / nsp_ * (1 - est) ** 2) / abs(youden)
    shift = 2 * z * z * (se_ * (1 - se_) / nse_ * est - sp_ * (1 - sp_) / nsp_ * (1 - est))
    lo = min(1.0, max(0.0, est + shift - z * se_est))
    hi = min(1.0, max(0.0, est + shift + z * se_est))
    return {"estimate": point, "interval95": [min(lo, point), max(hi, point)]}


def adjusted_envelope(k, n, t_expert, t_adjudicated):
    """The published correction: adjudicated point figure, envelope of both intervals.

    Returns None unless both references support a correction."""
    a, e = adjusted(k, n, t_adjudicated), adjusted(k, n, t_expert)
    if a is None or e is None:
        return None
    return {"estimate": round(a["estimate"], 4),
            "interval95": [round(min(a["interval95"][0], e["interval95"][0]), 4),
                           round(max(a["interval95"][1], e["interval95"][1]), 4)],
            "on_expert_reference": {"estimate": round(e["estimate"], 4),
                                    "interval95": [round(x, 4) for x in e["interval95"]]},
            "on_adjudicated_reference": {"estimate": round(a["estimate"], 4),
                                         "interval95": [round(x, 4) for x in a["interval95"]]}}
