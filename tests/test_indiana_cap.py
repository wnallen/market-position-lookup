# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2027 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The reading of the contractor's cap in Indiana's contracts: scope, the patterns, the frame, the counts."""
import os
import sys
import unittest

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import indiana_cap as m  # noqa: E402

STATE_FORM = ("PROFESSIONAL SERVICES CONTRACT Contract #1 The Contractor shall be and remain liable to the State in "
              "accordance with applicable law for all damages to the State caused by the Contractor's negligent "
              "performance. The State will not be liable for services performed after the effective date of "
              "termination. Commercial general liability, with minimum liability limits not less than $5,000,000. "
              "Acme LLC, a Nevada limited liability company, shall not exceed the speed limit. ")


class Scope(unittest.TestCase):
    def test_grants_memoranda_and_governmental_bodies_are_out(self):
        for vendor, head in (("BROWN COUNTY", "GRANT AGREEMENT Contract #1"), ("ACME TELEPHONE CO INC", "GRANT AGREEMENT"),
                             ("ACME INC", "MASTER BEAD SUBGRANT AGREEMENT"), ("STATERAMP INC", "MEMORANDUM OF AGREEMENT"),
                             ("INDIANA UNIV", "ADDENDUM"), ("ILLINOIS RACING BOARD", "CONTRACT"),
                             ("ACME INC", "ADDENDUM BETWEEN THE STATE AND A STATE EDUCATIONAL INSTITUTION")):
            self.assertEqual(m.scope(vendor, head), "out", (vendor, head))

    def test_a_supplier_under_a_contract_or_an_addendum_is_in(self):
        for vendor, head in (("SHI INTERNATIONAL CORP", "PROFESSIONAL SERVICES CONTRACT"), ("CALERO SOFTWARE LLC", "ADDENDUM"),
                             ("ACME INC", "")):
            self.assertEqual(m.scope(vendor, head), "in", (vendor, head))

    def test_only_the_head_of_the_file_is_looked_at(self):
        self.assertEqual(m.scope("ACME INC", "CONTRACT " + "x" * m.HEAD_OF_FILE + " grant"), "in")


class Patterns(unittest.TestCase):
    def test_the_states_form_prints_no_passage(self):
        self.assertEqual(m.passages(STATE_FORM), [])

    def test_a_cap_in_any_wording_is_printed(self):
        for cap in ("Calero's liability, regardless of the form of action, will not exceed the amount paid by Customer.",
                    "The upper limit of each party’s liability shall be calculated as the amount Customer paid.",
                    "SUPPLIER SHALL NOT HAVE ANY RESPONSIBILITY, LIABILITY OR OBLIGATION TO CUSTOMER FOR ANY DIRECT DAMAGE.",
                    "Bowman’s aggregate liability to the Client is limited to the Total Price paid.",
                    "Contractor's liability under this Contract is unlimited."):
            self.assertEqual([k for _, k, _ in m.passages(STATE_FORM + cap)], ["sentence"], cap)

    def test_a_heading_alone_is_printed_where_the_page_is_garbled(self):
        found = m.passages(STATE_FORM + "LIMITATION OF LIABILITY 2) To the fullest extent total Combined Single aggregate")
        self.assertEqual([k for _, k, _ in found], ["heading"])

    def test_an_insurance_heading_is_not(self):
        self.assertEqual(m.passages("Limitation of Liability insurance coverage of $1,000,000 per occurrence"), [])


class Mechanical(unittest.TestCase):
    def test_silence_is_classed_only_where_the_original_was_read(self):
        self.assertEqual(m.mechanical({"original": "read"}, {0: [], 1: []}), "uncapped-silent")
        self.assertEqual(m.mechanical({"original": "not-listed"}, {3: []}), "not-read")
        self.assertEqual(m.mechanical({"original": "no-text-layer"}, {}), "not-read")
        self.assertIsNone(m.mechanical({"original": "read"}, {0: [], 1: [(5, "sentence", "x")]}))

    def test_the_clause_is_bounded_and_empty_where_the_cap_is_not_there(self):
        text = "a" * 1000 + " THE CAP " + "b" * 5000
        self.assertEqual(len(m.clause_of(text, "THE CAP")), m.BEFORE + len("THE CAP") + m.AFTER)
        self.assertEqual(m.clause_of(text, "another cap"), "")


@unittest.skipUnless(os.path.exists(m.READINGS), "the readings are not in yet")
class TheFiles(unittest.TestCase):
    def setUp(self):
        with open(m.FRAME, encoding="utf-8") as fh:
            self.frame = yaml.safe_load(fh)
        self.doc = m.readings()
        self.rows = self.doc["contracts"]

    def test_the_frame_is_the_listing_and_the_readings_are_the_frame(self):
        self.assertEqual([r["contract"] for r in self.frame["rows"]], [r["contract"] for r in m.listed()])
        self.assertEqual([(r["contract"], r["scope"]) for r in self.frame["rows"]],
                         [(x["contract"], x["scope"]) for x in self.rows])
        self.assertEqual(self.frame["in_scope"] + self.frame["out_of_scope"], self.frame["contracts"])

    def test_the_counts_are_the_rows(self):
        self.assertEqual(self.doc["counts"], m.counts(self.rows))

    def test_every_row_is_in_the_rubrics_shape(self):
        for x in self.rows:
            self.assertIn(x["class"], m.CLASSES, x["contract"])
            self.assertIn(x["read_by"], ("pattern", "reader"))
            self.assertLessEqual(x["pages_without_text"], x["pages"])
            self.assertEqual(x["class"] in m.QUOTED, bool(x.get("quote")), x["contract"])
            if x["read_by"] == "pattern":
                self.assertIn(x["class"], ("uncapped-silent", "not-read"), x["contract"])
            if x["class"] == "capped":
                self.assertIn(x["basis"], m.BASES, x["contract"])
                self.assertIn(x["paper"], ("vendor", "state", "cooperative"))
                self.assertIn(x["exceptions"], ("yes", "no", "not-found"))
                self.assertEqual(x["exceptions"] == "yes", bool(x.get("heads")) and bool(x.get("exception_quote")))
                for head, state in x.get("heads", {}).items():
                    self.assertIn(head, m.HEADS)
                    self.assertIn(state, ("out", "own-cap"))
            else:
                self.assertNotIn("exceptions", x, x["contract"])


if __name__ == "__main__":
    unittest.main()
