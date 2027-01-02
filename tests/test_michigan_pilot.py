# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The Michigan pilot: the patterns find what the form says, and the two files agree with each other."""
import os
import sys
import unittest

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import michigan_pilot as m  # noqa: E402

FORM = m.flat("""
19.2 The State's Limitation of Liability. IN NO EVENT WILL THE STATE’S AGGREGATE LIABILITY TO CONTRACTOR UNDER
THIS CONTRACT, FOR ANY CLAIM RELATED TO OR ARISING UNDER THIS CONTRACT, EXCEED THE MAXIMUM AMOUNT OF FEES
PAYABLE UNDER THIS CONTRACT. 19.3 IN NO EVENT WILL THE CONTRACTOR’S AGGREGATE LIABILITY UNDER THIS CONTRACT
EXCEED TWO TIMES THE MAXIMUM AMOUNT OF FEES PAYABLE UNDER THIS CONTRACT. 20. Disclosure.
Contractor must maintain a Recovery Point Objective (RPO) of 24 hours, and a Recovery Time Objective (RTO)
of 8 hours. The Hosted Services will be Available 99.98% of the time. Contractor must notify the State as soon
as practicable but no later than twenty-four (24) hours of becoming aware of such occurrence.
The Contractor's liability for damages to the State is limited to two times the value of the Contract. 22. Next
""")


class Patterns(unittest.TestCase):
    def test_the_patterns_find_each_term_of_the_form(self):
        f = m.found(FORM)
        self.assertEqual([who for who, _ in f["caps"]], ["THE STATE’S", "THE CONTRACTOR’S"])
        self.assertEqual(f["caps"][1][1], "TWO TIMES THE MAXIMUM AMOUNT OF FEES PAYABLE UNDER THIS CONTRACT")
        self.assertEqual(f["older_form_caps"], ["two times the value of the Contract"])
        self.assertEqual((f["rpo"], f["rto"]), (["24 hours"], ["8 hours"]))
        self.assertEqual((f["available"], f["compromise"]), (["99.98"], ["twenty-four (24) hours"]))

    def test_a_text_with_none_of_them_finds_nothing(self):
        self.assertEqual(set(map(len, m.found("Nothing of the kind is here.").values())), {0})

    def test_the_frame_rule_is_a_word_match_on_the_description(self):
        for d in ("Case Management Software", "SaaS solution", "IT staffing", "Data Analytics"):
            self.assertTrue(m.TECH.search(d), d)
        for d in ("Road salt", "Janitorial services", "Fruit"):
            self.assertFalse(m.TECH.search(d), d)


@unittest.skipUnless(os.path.exists(m.SAMPLE) and os.path.exists(m.READINGS), "the pilot is not in this copy")
class Files(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(m.SAMPLE) as f:
            cls.s = yaml.safe_load(f)
        with open(m.READINGS) as f:
            cls.r = yaml.safe_load(f)

    def test_the_sample_is_the_seeded_walk_of_the_frame(self):
        s, rows = self.s, self.s["contracts"]
        frame = m.frame()
        self.assertEqual((s["seed"], s["frame_contracts"], s["walked"]), (m.SEED, len(frame), len(rows)))
        vendors, walk = set(), []
        for r in frame:                      # the walk, again: one contract a vendor, in the seeded order
            if r["vendor"].lower() not in vendors:
                vendors.add(r["vendor"].lower())
                walk.append(r["contract"])
        self.assertEqual([r["contract"] for r in rows], walk[:len(rows)])
        self.assertEqual([r["order"] for r in rows], list(range(1, len(rows) + 1)))
        read = [r for r in rows if r["outcome"] == "read"]
        self.assertEqual((len(read), s["outcomes"]["read"], rows[-1]["outcome"]), (m.WANT, m.WANT, "read"))
        self.assertEqual(sum(s["outcomes"].values()), len(rows))
        self.assertEqual(s["words_total"], sum(r["words"] for r in read))
        for r in read:
            self.assertGreaterEqual(r["words"] / r["pages"], m.WORDS_A_PAGE)

    def test_the_readings_are_of_the_sample_and_their_counts_follow(self):
        r, rows = self.r, self.r["contracts"]
        read = [(e["order"], e["contract"], e["vendor"]) for e in self.s["contracts"] if e["outcome"] == "read"]
        self.assertEqual([(x["order"], x["contract"], x["vendor"]) for x in rows], read)
        capped = [x for x in rows if x["contractor_cap"] == "capped"]
        self.assertEqual({x["contractor_cap"] for x in rows}, {"capped", "uncapped"})
        self.assertEqual((r["contracts_read"], r["contractor_capped"], r["contractor_uncapped"]),
                         (len(rows), len(capped), len(rows) - len(capped)))
        self.assertEqual(r["with_recovery_objectives"], sum("rpo" in x for x in rows))
        self.assertEqual(r["with_an_availability_percent"], sum("availability_percent" in x for x in rows))
        self.assertEqual(r["with_hours_to_report_a_compromise"], sum("report_a_compromise_within" in x for x in rows))
        for x in rows:
            self.assertTrue(x["quotes"] and x["basis"], x["contract"])


if __name__ == "__main__":
    unittest.main()
