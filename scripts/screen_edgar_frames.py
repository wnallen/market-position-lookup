#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Do the `baa` and `aup` frames hold enough documents to count? A mechanical screen.

The two frames (data/edgar-baa-manifest.yaml, data/edgar-aup-manifest.yaml) list EX-10 exhibits
whose text NAMES a business associate agreement or an acceptable use policy. Naming one is not
carrying one: a credit agreement lists a business associate agreement among a borrower's
contracts. This reads no term. For every distinct exhibit, the ones already in a technology
manifest included, it counts the mentions and looks for the document's own heading on a line
by itself, and writes data/edgar-frame-screen.yaml.

    python3 scripts/screen_edgar_frames.py [--cache .edgar-cache]

The disposition was decided on 2026-12-24 with the counts in view, not before: it applies the
floor the index already uses everywhere (30 documents for a rate) to the exhibits that carry
the document under its own heading AND speak of it at least MIN_MENTIONS times, which a
heading in a table of contents or a list of schedules does not. Under 30 the frame is closed:
no rubric is written for it and nothing is read. The test is mechanical and generous; a
reader would find no more documents than it does.
"""
import argparse
import datetime
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import edgar_client  # noqa: E402
import harvest_edgar  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(DATA, "edgar-frame-screen.yaml")
MIN_CARRIED = 30               # the index's floor for a rate
MIN_MENTIONS = 5
_LEAD = r"^\W*(?:(?:exhibit|schedule|appendix|attachment|annex|addendum)\s+\S+\W+)?"
FRAMES = {
    "baa": ("a business associate agreement", r"business\s+associate",
            _LEAD + r"(?:hipaa\s+)?business\s+associate\s+(?:agreement|addendum)\W*$"),
    "aup": ("an acceptable use policy", r"acceptable\s+use",
            _LEAD + r".{0,30}acceptable\s+use\s+polic(?:y|ies)\W*$"),
}


def screen(cache):
    out = {"what": "a mechanical screen of two harvested frames: which exhibits carry the document under its "
                   "own heading, and which only mention it. No term is read and no figure moves",
           "screened": datetime.date.today().isoformat(),
           "rule": f"carried = the document's own heading on a line by itself and at least {MIN_MENTIONS} mentions. "
                   f"A frame with fewer than {MIN_CARRIED} carried is closed; decided with the counts in view",
           "frames": {}}
    for name, (what, term, head) in FRAMES.items():
        with open(os.path.join(DATA, f"edgar-{name}-manifest.yaml"), encoding="utf-8") as fh:
            rows = [r for r in yaml.safe_load(fh)["exhibits"] if "duplicate_of" not in r and "same_form_as" not in r]
        ex = []
        for r in rows:
            text = harvest_edgar.to_text(edgar_client.get(r["url"], cache))
            n = len(re.findall(term, text, re.I))
            ex.append({"id": r["id"], "words": r["words"], "mentions": n,
                       "own_heading": bool(re.search(head, text, re.I | re.M)),
                       **({"in_manifest": r["in_manifest"]} if "in_manifest" in r else {})})
        carried = sum(e["own_heading"] and e["mentions"] >= MIN_MENTIONS for e in ex)
        out["frames"][name] = {
            "document": what, "distinct_exhibits": len(ex),
            "own_heading": sum(e["own_heading"] for e in ex), "carried": carried,
                        "mentioned_once_or_twice_only": sum(e["mentions"] <= 2 and not e["own_heading"] for e in ex),
            "disposition": ("to be read" if carried >= MIN_CARRIED else
                            f"closed: {carried} is under {MIN_CARRIED}. No rubric, nothing read, no position"),
            "exhibits": ex}
        print(name, len(ex), "distinct;", carried, "carry", what, ":",
              out["frames"][name]["disposition"])
    with open(OUT, "w", encoding="utf-8") as fh:
        yaml.safe_dump(out, fh, sort_keys=False, width=110, allow_unicode=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default=".edgar-cache")
    screen(ap.parse_args().cache)
