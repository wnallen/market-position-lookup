# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The reading of what stands outside the contractor's cap in Michigan's capped contracts."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import michigan_carveout as m  # noqa: E402


class Passage(unittest.TestCase):
    def test_the_passage_is_the_clause_around_the_cap_and_no_more(self):
        cap = "liability is limited to the fees."
        text = "x" * 1000 + " " + cap + " This limitation does not apply to infringement. " + "y" * 5000
        words = m.passage(text, cap)
        self.assertIn("does not apply to infringement", words)
        self.assertEqual(len(words), m.BEFORE + len(cap) + m.AFTER)
        self.assertEqual(m.passage(text, "a cap that is not there"), "")

    def test_heads_are_proposed_only_from_sentences_that_except(self):
        words = ("The cap does not apply to claims of infringement or to gross negligence. "
                 "State Data is confidential and the contractor keeps it secure.")
        self.assertEqual(m.proposed(words), ["ip", "misconduct"])


class Readings(unittest.TestCase):
    def setUp(self):
        self.doc = m.readings()
        self.rows = self.doc["contracts"]

    def test_every_capped_contract_is_read_once(self):
        frame = [(r["contract"], r["vendor"], r["scope"]) for r in m.frame()]
        self.assertEqual([(x["contract"], x["vendor"], x["scope"]) for x in self.rows], frame)
        self.assertEqual(self.doc["counts"], m.counts(self.rows))

    def test_each_reading_keeps_the_rubrics_shape(self):
        for x in self.rows:
            self.assertIn(x["exceptions"], m.ANSWERS)
            if x["exceptions"] == "yes":
                self.assertTrue(x["quote"].strip() and x["heads"], x["contract"])
                for head, state in x["heads"].items():
                    self.assertIn(head, m.HEADS)
                    self.assertIn(state, m.STATES)
                if "own-cap" in x["heads"].values() or "other" in x["heads"]:
                    self.assertTrue(x.get("note"), x["contract"])
            else:
                self.assertNotIn("quote", x)
                self.assertNotIn("heads", x)


if __name__ == "__main__":
    unittest.main()
