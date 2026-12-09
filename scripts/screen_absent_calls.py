#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Keyword screen of `absent` calls in the vendor corpus against the pinned archive text.

A `present` field carries a quote that `ota_sync.py verify` re-checks; an `absent` field
carries nothing, so nothing re-checks it. This screen reads each pinned record's snapshot
(main document only) and prints every `absent` field whose usual wording appears in the
text, with context. A hit is a prompt for a human read, not an error: most are the word
used in another sense. The 2026-11-29 run screened 374 calls, printed 43 hits and found
five wrong calls.

    python3 scripts/screen_absent_calls.py --corpus data/vendor-corpus.yaml \\
        --ota-clone DIR [--ota-clone DIR ...] [--field liability_cap]

Clones as for ota_sync.py (blobless is enough). Exit code is always 0.
"""
import argparse
import os
import re
import subprocess

import yaml

from ota_sync import safe_ref

PATTERNS = {
    "liability_cap": r"(aggregate|total|entire|maximum|cumulative)[^.]{0,80}liab[^.]{0,200}"
                     r"(exceed|limited to|more than|greater of)|liab[^.]{0,120}(shall|will) not exceed",
    "arbitration": r"\barbitrat",
    "class_action_waiver": r"class[ -]action|class[- ]wide|on an individual basis",
    "auto_renewal": r"auto(matically)?[ -]?renew|renews? automatically|automatic renewal",
    "customer_tfc": r"(you|customer) may (cancel|terminate)[^.]{0,80}"
                    r"(any time|for any reason|for convenience|without cause)",
    "vendor_ip_indemnity": r"(defend|indemnif)[^.]{0,160}(infring|misappropriat)",
    "publicity_rights": r"(your|customer'?s?) (name|logo|trademark)[^.]{0,120}"
                        r"(customer list|marketing|promotional|website|publicity)|refer to you as a customer",
    "beta_carveout": r"\b(beta|preview|early access|pre-release|experimental)\b",
    "dpa_available": r"data (processing|protection) (addendum|agreement)|\bDPA\b",
    "breach_notification": r"notif[^.]{0,120}(security incident|data breach|security breach)"
                           r"|(security incident|data breach|security breach)[^.]{0,120}notif",
    "sla_commitment": r"service level agreement|\b99\.\d+ ?%|monthly uptime",
    "liability_supercap": r"(two|three|five|2|3|5) ?(times|x)\b[^.]{0,80}(fees|amount)",
    "renewal_price_increase_cap": r"increase[^.]{0,100}(not|no) (more|exceed|greater)[^.]{0,40}%|\bCPI\b",
    "model_deprecation_notice": r"(prior|advance) notice[^.]{0,80}(deprecat|discontinu|retir)"
                                r"|(deprecat|discontinu|retir)[^.]{0,80}(prior|advance) notice",
    "output_ip_indemnity": r"(defend|indemnif)[^.]{0,200}output",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--ota-clone", action="append", required=True)
    ap.add_argument("--field")
    a = ap.parse_args()
    clones = {}
    for d in a.ota_clone:
        url = subprocess.run(["git", "-C", d, "remote", "get-url", "origin"],
                             capture_output=True, text=True).stdout.strip()
        clones[url.rstrip("/").removesuffix(".git").split("/")[-1]] = d
    with open(a.corpus) as f:
        recs = yaml.safe_load(f)["vendors"]
    screened = hits = 0
    for r in recs:
        o = r.get("ota")
        clone = clones.get(os.path.basename(o["repo"])) if o else None
        if not clone:
            continue
        try:
            # the corpus is user-held: an option-shaped commit or path must never reach git
            commit, path = safe_ref(o.get("commit"), o.get("path"))
        except ValueError as e:
            print(f"SKIP {r.get('vendor')}: {e}")
            continue
        text = subprocess.run(["git", "-C", clone, "show", f"{commit}:{path}"],
                              capture_output=True, text=True).stdout
        text = re.sub(r"\s+", " ", text)
        for field, v in r["fields"].items():
            if not (isinstance(v, dict) and v.get("status") == "absent" and field in PATTERNS):
                continue
            if a.field and field != a.field:
                continue
            screened += 1
            m = re.search(PATTERNS[field], text, re.I)
            if m:
                hits += 1
                print(f"[{field}] {r['vendor']} @ {o['version_date']}: "
                      f"...{text[max(0, m.start() - 150):m.end() + 250]}...\n")
    print(f"SCREEN  {screened} absent calls on pinned records, {hits} keyword hits to read")


if __name__ == "__main__":
    main()
