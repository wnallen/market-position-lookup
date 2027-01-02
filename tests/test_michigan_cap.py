# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The reading of the contractor's cap in Michigan's contracts: the patterns, the frame, the counts."""
import os
import sys
import unittest

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import michigan_cap as m  # noqa: E402
import michigan_pilot as pilot  # noqa: E402

STATE = ("19.2 IN NO EVENT WILL THE STATE’S AGGREGATE LIABILITY TO CONTRACTOR UNDER THIS CONTRACT, FOR ANY CLAIM "
         "RELATED TO OR ARISING UNDER THIS CONTRACT, EXCEED THE MAXIMUM AMOUNT OF FEES PAYABLE UNDER THIS CONTRACT. ")
LOSSES = ("“Losses” means all losses, including but not limited to, damages and liabilities of the Contractor. ")


class Patterns(unittest.TestCase):
    def test_the_form_capping_the_state_alone_is_classed_mechanically(self):
        found = m.passages(LOSSES + STATE + "20. Disclosure of Litigation.", "Acme Software Inc")
        self.assertEqual([(kind, whose) for _, kind, whose, _ in found], [("current", "state")])
        self.assertEqual(m.mechanical(found), "uncapped")

    def test_any_limit_on_the_contractor_sends_the_contract_to_a_reader(self):
        for more in ("IN NO EVENT WILL THE CONTRACTOR’S AGGREGATE LIABILITY UNDER THIS CONTRACT EXCEED $5,000,000. ",
                     "IN NO EVENT WILL EITHER PARTY’S AGGREGATE LIABILITY TO THE OTHER EXCEED THE FEES PAID. ",
                     "The Contractor's liability for damages to the State is limited to the value of the Contract. ",
                     "Contractor’s total liability for all defaults shall be limited to an aggregate total of $50,000. ",
                     "IN ANY CASE, AASHTO’S ENTIRE LIABILITY SHALL BE LIMITED TO THE AMOUNT ACTUALLY PAID BY THE LICENSEE. ",
                     "UNDER NO CIRCUMSTANCES SHALL ACME BE LIABLE FOR DAMAGES IN EXCESS OF THE PAID LICENSE FEES. "):
            found = m.passages(STATE + more + "20. Next.", "Acme Software Inc")
            self.assertGreater(len(found), 1, more)
            self.assertIsNone(m.mechanical(found), more)

    def test_no_clause_and_a_cap_that_does_not_stand_first_are_not_mechanical(self):
        self.assertIsNone(m.mechanical(m.passages("A price sheet. Nothing else.", "Acme")))
        older = "The State's liability for damages to the Contractor is limited to the value of the Contract. "
        self.assertIsNone(m.mechanical(m.passages(older + STATE, "Acme")))

    def test_words_that_only_sound_like_a_limit_are_passed_over(self):
        self.assertEqual(m.passages(LOSSES + "Contractor's liabilities include, but are not limited to, fees.", "Acme"), [])


@unittest.skipUnless(os.path.exists(m.FRAME), "the frame is not in this copy")
class Frame(unittest.TestCase):
    def test_the_frame_is_the_pilots_and_every_row_is_marked(self):
        with open(m.FRAME) as f:
            doc = yaml.safe_load(f)
        rows = doc["rows"]
        self.assertEqual(sorted(r["contract"] for r in rows), sorted(r["contract"] for r in pilot.frame()))
        self.assertEqual({r["scope"] for r in rows}, {"in", "out"})
        self.assertEqual((doc["contracts"], doc["in_scope"], doc["out_of_scope"]),
                         (len(rows), sum(r["scope"] == "in" for r in rows), sum(r["scope"] == "out" for r in rows)))
        self.assertTrue(os.path.exists(os.path.join(m.HERE, "..", doc["rubric"])))


@unittest.skipUnless(os.path.exists(m.READINGS), "the readings are not in this copy")
class Readings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = m.readings()
        cls.rows = cls.doc["contracts"]

    def test_every_contract_of_the_frame_is_read_once_and_the_counts_follow(self):
        frame = {r["contract"]: r for r in m.frame()}
        self.assertEqual(sorted(x["contract"] for x in self.rows), sorted(frame))
        for x in self.rows:
            self.assertEqual((x["vendor"], x["scope"]), (frame[x["contract"]]["vendor"], frame[x["contract"]]["scope"]))
        self.assertEqual(self.doc["counts"], m.counts(self.rows))

    def test_a_reading_carries_what_the_rubric_asks_of_its_class(self):
        for x in self.rows:
            c = x["contract"]
            self.assertIn(x["class"], m.CLASSES, c)
            self.assertIn(x["read_by"], ("pattern", "reader", "none"), c)
            self.assertEqual(bool(x.get("quote")), x["class"] in ("capped", "uncapped", "capped-in-part"), c)
            if x["class"] == "capped":
                self.assertIn(x["basis"], m.BASES, c)
                self.assertIn(x["form"], ("current", "older", "other"), c)
                self.assertIsInstance(x["mutual"], bool, c)
                if x["basis"] == "fixed-sum":
                    self.assertGreater(x["sum"], 0, c)
                if x["basis"] == "fees-period":
                    self.assertGreater(x["months"], 0, c)
            else:
                self.assertNotIn("basis", x, c)
            if x["read_by"] == "pattern":
                self.assertEqual(x["class"], "uncapped", c)
            if x["class"] == "not-read":
                self.assertEqual(x["read_by"], "none", c)


if __name__ == "__main__":
    unittest.main()
