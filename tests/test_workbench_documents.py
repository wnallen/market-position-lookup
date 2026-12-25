# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The documents behind a figure, as the workbench ships them: a list is shipped only where it
rebuilds the published count exactly, never for a withheld figure, and never with a quote or
title that names a person."""
import json
import os
import re
import sys
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_workbench as bw  # noqa: E402
import workbench_documents as wd  # noqa: E402
from personal_data import names_a_person  # noqa: E402

with open(os.path.join(ROOT, "data", "market-index.yaml")) as _fh:
    IX = yaml.load(_fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
with open(os.path.join(ROOT, "workbench", "market-workbench.html"), encoding="utf-8") as _fh:
    PAGE = _fh.read()


def blob(block_id):
    m = re.search(r'<script type="application/json" id="%s">(.*?)</script>' % block_id, PAGE, re.S)
    return json.loads(m.group(1))


DATA, DOCS = blob("mpl-data"), blob("mpl-docs")
POS = {p["id"]: p for p in DATA["positions"]}


class Documents(unittest.TestCase):
    def test_every_shipped_list_rebuilds_the_published_count(self):
        self.assertGreaterEqual(len(DOCS["lists"]), 140)
        for pid, lst in DOCS["lists"].items():
            s = IX["positions"][pid]["strata"]["all"]
            got = (len(lst.get("p", [])), len(lst.get("a", [])), len(lst.get("c", [])))
            if IX["positions"][pid]["kind"] == "presence-nli":
                want = (s["entailed"], s["silent"], s["contradicted"])
            else:
                want = (s["present"], s["absent"], 0)
            self.assertEqual(got, want, pid)

    def test_a_document_is_counted_once_in_a_list(self):
        for pid, lst in DOCS["lists"].items():
            seen = [r[0] if isinstance(r, list) else r for k in "pacu" for r in lst.get(k, [])]
            self.assertEqual(len(seen), len(set(seen)), pid)
            self.assertTrue(all(0 <= i < len(DOCS["docs"]) for i in seen), pid)

    def test_a_withheld_figure_ships_no_list(self):
        for pid in DOCS["lists"]:
            self.assertEqual(POS[pid]["strata"]["all"]["gate"], "OK", pid)
            self.assertTrue(POS[pid].get("docs"), pid)
        for pid, p in POS.items():
            if pid not in DOCS["lists"]:
                self.assertFalse(p.get("docs"), pid)

    def test_no_quote_or_title_names_a_person(self):
        for d in DOCS["docs"]:
            self.assertFalse(d.get("t") and names_a_person(d["t"]), d.get("k"))
        for pid, lst in DOCS["lists"].items():
            for k in "pc":
                for _i, q in lst.get(k, []):
                    self.assertFalse(q and names_a_person(q), pid)
                    self.assertLessEqual(len(q), wd.QUOTE_MAX + 2, pid)

    def test_document_keys_are_unique_and_links_are_the_public_record(self):
        keys = [d["k"] for d in DOCS["docs"]]
        self.assertEqual(len(keys), len(set(keys)))
        for d in DOCS["docs"]:
            self.assertIn(d["c"], DATA["corpora"])
            if d.get("u"):
                self.assertTrue(d["u"].startswith("https://"), d["u"])

    def test_every_source_says_what_was_looked_for_and_withheld(self):
        told = [cid for cid, c in DATA["corpora"].items() if c.get("withheld")]
        self.assertGreaterEqual(len(told), 5)
        for cid, c in IX["corpora"].items():        # what a builder records as tried reaches the page
            tried = sum(len(c.get(k) or []) for k in ("fields_failed", "hypotheses_failed",
                        "reader_questions_failed", "positions_withheld", "values_withheld"))
            self.assertEqual(bool(tried), cid in told, cid)

    def test_the_page_carries_no_invisible_characters(self):
        self.assertEqual(re.findall("[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]", PAGE), [])
        self.assertEqual(bw._UNSEEN.sub("", bw._JOINED.sub(" ", "\u202dsole\u202c\u202dand\u202c \u202dexclusive\u202c\u200b")),
                         "sole and exclusive")

    def test_the_block_cannot_close_its_script_element(self):
        raw = re.search(r'id="mpl-docs">(.*?)</script>', PAGE, re.S).group(1)
        self.assertNotIn("<", raw)


if __name__ == "__main__":
    unittest.main()
