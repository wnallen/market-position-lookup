# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The whole reading of every exhibit of the signed services and technology agreements: what it
indexes itself (force majeure, security obligations), and the recall it gives the two
keyword-screened readings."""
import json
import os
import sys
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_index_ex10_tech_gaps as tg  # noqa: E402
import build_index_ex10_tech_gaps_2 as tg2  # noqa: E402
import build_index_ex10_whole_read as wr  # noqa: E402
import query_market as qm  # noqa: E402

with open(os.path.join(ROOT, "data", "market-index.yaml")) as _fh:
    IX = yaml.load(_fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
with open(wr.AUDIT) as _fh:
    AUDIT = json.load(_fh)
RD = wr.load()

TEXT = ("Neither party shall be liable for any delay or failure to perform caused by events beyond its "
        "reasonable control, including epidemics. If such event continues for more than three (3) months, "
        "either party may terminate this Agreement on notice.")
RAW = {"present": True, "who": "both", "payment_excluded": False, "epidemic_named": True,
       "notice_required": False, "termination_right": True, "termination_days": 90,
       "quote": "Neither party shall be liable for any delay or failure to perform caused by events beyond its "
                "reasonable control",
       "termination_quote": "If such event continues for more than three (3) months, either party may terminate"}


class Reading(unittest.TestCase):
    def test_a_quote_must_be_in_the_text_and_a_number_in_its_quote(self):
        r = wr.fm_reading_of(RAW, TEXT)
        self.assertEqual((r["present"], r["who"], r["termination_days"]), (True, "both", 90))
        self.assertEqual(wr.fm_reading_of({**RAW, "termination_days": 60}, TEXT)["dropped"],
                         ["force_majeure.termination_days"])
        bad = wr.fm_reading_of({**RAW, "quote": "performance is excused for acts of God and the like"}, TEXT)
        self.assertEqual((bad["present"], bad["quotes_not_found"]), (None, ["force_majeure"]))
        lost = wr.fm_reading_of({**RAW, "termination_quote": "may terminate after ninety days of it"}, TEXT)
        self.assertEqual((lost["present"], lost["termination_right"]), (True, None))
        self.assertEqual(wr.fm_reading_of({"present": False}, TEXT)["present"], False)

    def test_every_exhibit_was_read_and_every_stored_answer_has_its_quote(self):
        units, _by_id = wr.clauses.units_and_exhibits()
        self.assertEqual({r["id"] for r in RD["readings"]}, {e for u in units for e in u["exhibits"]})
        self.assertEqual(len(RD["second_readings"]), wr.SECOND_READS)
        first_model = {r["id"]: r["reader_model"] for r in RD["readings"]}
        for s in RD["second_readings"]:
            self.assertNotEqual(s["reader_model"], first_model[s["id"]])
        for r in RD["readings"]:
            fm = r["force_majeure"]
            if fm["present"] is True:
                self.assertGreaterEqual(len(fm["quote"]), 20)
                if fm.get("termination_days") is not None:
                    self.assertTrue(wr._days_ok(fm["termination_days"], fm["termination_quote"]), r["id"])


class Checks(unittest.TestCase):
    def test_the_audit_is_what_the_readings_give(self):
        self.assertEqual(AUDIT["second_reader"], json.loads(json.dumps(wr.second_reader_check(RD))))
        for part, mod in wr.MODULES.items():
            self.assertEqual(AUDIT["recall_of_screened_readings"][part],
                             json.loads(json.dumps(wr.recall_check(part, mod.load(), RD))), part)

    def test_a_term_is_indexed_only_past_the_second_reader(self):
        fields = AUDIT["second_reader"]["fields"]
        for part, f in wr.OWN:
            pid = wr.SHORT[f][0]
            self.assertEqual(pid in IX["positions"], bool(fields[f"{part}.{f}"]["passed"]), pid)
        self.assertIn("edgar-ex10-force-majeure", IX["positions"])
        self.assertIn("edgar-ex10-security-obligations", IX["positions"])
        # change control: 87% agreement on 60 exhibits, under the 90% a term needs
        self.assertNotIn("edgar-ex10-change-control", IX["positions"])
        self.assertLess(fields["tech_gaps_2.change_control"]["agreement"], wr.PASS_AGREEMENT)
        self.assertTrue(qm.known_gap(IX, "change control procedure"))

    def test_the_new_positions_are_estimates_held_to_moderate(self):
        for pid, p in IX["positions"].items():
            if p["corpus"] != wr.CORPUS_ID:
                continue
            self.assertIsNone(qm.floor_kind(IX, p), pid)
            self.assertIn("NO EXPERT LABEL", p["caveat"], pid)
        d, _rc = qm.build_query_payload(IX, "edgar-ex10-force-majeure", IX["positions"]["edgar-ex10-force-majeure"], "all")
        self.assertEqual(d["gate"], "OK")
        self.assertTrue(d["confidence"].startswith("MODERATE"), d["confidence"])
        a = IX["positions"]["edgar-ex10-force-majeure"]["strata"]["all"]
        self.assertEqual((a["present"], a["n"]), (227, 275))


class Recall(unittest.TestCase):
    def test_the_screened_figures_did_not_move(self):
        for mod in (tg, tg2):
            recs = mod.records(mod.load())
            for f in mod.FIELDS:
                pid = mod.SHORT[f][0]
                if pid in IX["positions"] and IX["positions"][pid]["corpus"] == mod.CORPUS_ID:
                    a = IX["positions"][pid]["strata"]["all"]
                    self.assertEqual(a["present"], sum(1 for r in recs if r[f]["present"] is True), pid)

    def test_recall_is_counted_per_exhibit_against_the_whole_reading(self):
        for part, mod in wr.MODULES.items():
            first = {r["id"]: r for r in mod.load()["readings"]}
            rows = AUDIT["recall_of_screened_readings"][part]
            for f in mod.FIELDS:
                found = [r["id"] for r in RD["readings"] if r[part][f]["present"] is True]
                caught = [i for i in found if i in first and first[i][f]["present"] is True]
                row = rows[f]
                self.assertEqual((row["whole_read_present"], row["screened_reading_found"]),
                                 (len(found), len(caught)), f)
                self.assertEqual(row["missed_by_screen"] + row["missed_in_reading"], len(found) - len(caught), f)
                pid = mod.SHORT[f][0]
                p = IX["positions"].get(pid)
                if p and p["corpus"] == mod.CORPUS_ID:
                    self.assertEqual(p["reader_check"]["full_read_present"], len(found), pid)
                    kept = len(found) >= wr.RECALL_MIN and len(caught) / len(found) >= wr.RECALL_FLOOR
                    self.assertEqual(qm.floor_kind(IX, p) is None, kept, pid)

    def test_the_twenty_exhibit_check_still_decides_what_a_screened_reading_indexes(self):
        with open(tg.AUDIT) as fh:
            a = json.load(fh)
        self.assertIn("whole_read_check", a)
        self.assertEqual(a["withheld"]["edgar-ex10-security-obligations"], ["security_obligations (full read)"])
        self.assertEqual(IX["positions"]["edgar-ex10-security-obligations"]["corpus"], wr.CORPUS_ID)


if __name__ == "__main__":
    unittest.main()
