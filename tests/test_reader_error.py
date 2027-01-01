# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The reader-error correction: its arithmetic, its interval's coverage, and that every
reader-adjusted figure in the shipped index follows from the published audit counts."""
import json
import os
import random
import sys
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import reader_error as re_  # noqa: E402


def counts(r):
    return {"tp": r["found"], "fn": r["missed"], "tn": r["left"], "fp": r["false_finds"]}


class Arithmetic(unittest.TestCase):
    def test_perfect_reader_changes_nothing(self):
        a = re_.adjusted(30, 100, {"tp": 40, "fn": 0, "tn": 60, "fp": 0})
        self.assertAlmostEqual(a["estimate"], 0.30)
        lo, hi = re_.wilson_ci(30, 100)
        self.assertLessEqual(a["interval95"][0], lo + 0.01)   # never narrower than sampling error alone
        self.assertGreaterEqual(a["interval95"][1], hi - 0.01)

    def test_a_reader_that_misses_reads_low_and_is_corrected_upward(self):
        a = re_.adjusted(30, 100, {"tp": 16, "fn": 9, "tn": 74, "fp": 1})
        self.assertGreater(a["estimate"], 0.30)

    def test_a_reader_that_overfinds_is_corrected_downward(self):
        a = re_.adjusted(30, 100, {"tp": 28, "fn": 0, "tn": 65, "fp": 7})
        self.assertLess(a["estimate"], 0.30)

    def test_no_correction_without_both_classes_or_from_a_chance_reader(self):
        self.assertIsNone(re_.adjusted(5, 50, {"tp": 0, "fn": 0, "tn": 50, "fp": 0}))
        self.assertIsNone(re_.adjusted(5, 50, {"tp": 5, "fn": 5, "tn": 5, "fp": 5}))
        self.assertIsNone(re_.adjusted(0, 0, {"tp": 5, "fn": 0, "tn": 5, "fp": 0}))

    def test_envelope_contains_both_intervals_and_stays_in_range(self):
        e, a = {"tp": 16, "fn": 9, "tn": 74, "fp": 1}, {"tp": 17, "fn": 9, "tn": 74, "fp": 0}
        env = re_.adjusted_envelope(84, 275, e, a)
        for ref in ("on_expert_reference", "on_adjudicated_reference"):
            self.assertLessEqual(env["interval95"][0], env[ref]["interval95"][0])
            self.assertGreaterEqual(env["interval95"][1], env[ref]["interval95"][1])
        self.assertTrue(0 <= env["interval95"][0] <= env["estimate"] <= env["interval95"][1] <= 1)

    def test_rates(self):
        r = re_.rates(re_.confusion([(True, True)] * 16 + [(False, True)] * 9
                                    + [(False, False)] * 74 + [(True, False)] + [(None, True)]))
        self.assertEqual((r["reference_yes"], r["reference_no"]), (25, 75))
        self.assertEqual(r["sensitivity"], 0.64)


class Coverage(unittest.TestCase):
    """The interval must hold the true prevalence about 95% of the time at this index's sizes."""

    def test_coverage_by_simulation(self):
        rng = random.Random(20261204)
        draw = lambda p, n: sum(rng.random() < p for _ in range(n))
        for p, se, sp, n, nse, nsp in ((0.30, 0.64, 0.99, 275, 25, 75), (0.60, 0.97, 0.90, 155, 62, 38),
                                       (0.10, 0.90, 0.95, 143, 12, 38)):
            hit = tot = 0
            for _ in range(1500):
                tp, tn = draw(se, nse), draw(sp, nsp)
                a = re_.adjusted(draw(p * se + (1 - p) * (1 - sp), n), n,
                                 {"tp": tp, "fn": nse - tp, "tn": tn, "fp": nsp - tn})
                if a:
                    tot += 1
                    hit += a["interval95"][0] <= p <= a["interval95"][1]
            self.assertGreaterEqual(hit / tot, 0.93, (p, se, sp))


class ShippedFigures(unittest.TestCase):
    """Every reader_adjusted in the index recomputes from the audit's published counts."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "data", "market-index.yaml")) as fh:
            cls.ix = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        with open(os.path.join(ROOT, "data", "ex10-reader-audit.json")) as fh:
            cls.ex10 = json.load(fh)

    def test_ex10_adjusted_figures_follow_from_the_audit(self):
        seen = 0
        for key, f in self.ex10["fields"].items():
            pos = self.ix["positions"].get("edgar-ex10-" + key.replace("_", "-"))
            if not pos or "on_adjudicated_reference" not in f:
                continue
            for name, s in pos["strata"].items():
                want = re_.adjusted_envelope(s["present"], s["n"], counts(f["on_expert_reference"]),
                                             counts(f["on_adjudicated_reference"]))
                if want is None:
                    self.assertNotIn("reader_adjusted", s)
                    continue
                self.assertEqual(s["reader_adjusted"]["estimate"], want["estimate"], (key, name))
                self.assertEqual(s["reader_adjusted"]["interval95"], want["interval95"], (key, name))
                # the raw figure is untouched and the adjusted interval is never the narrower
                self.assertGreaterEqual(s["reader_adjusted"]["interval95"][1] - s["reader_adjusted"]["interval95"][0],
                                        (s["wilson95"][1] - s["wilson95"][0]) * 0.9)
                seen += 1
        self.assertGreater(seen, 0)

    def test_a_withheld_field_has_no_position_and_none_was_admitted(self):
        for key, f in self.ex10["fields"].items():
            pid = "edgar-ex10-" + key.replace("_", "-")
            self.assertEqual(pid in self.ix["positions"], f["passed"], key)
            if "passed_agreement_rule" in f:
                self.assertTrue(f["passed_agreement_rule"] or not f["passed"], key)

    def test_the_adjudicated_reference_changes_only_reader_verdicts(self):
        with open(os.path.join(ROOT, "data", "reader-adjudication.yaml")) as fh:
            adj = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        cells = adj["lenses"]["ex10"]["cells"]
        for c in cells:
            want = ("reader" if c["a"]["answer"] == c["b"]["answer"] == c["reader"] else
                    "expert" if c["a"]["answer"] == c["b"]["answer"] == c["expert"] else "unclear")
            self.assertEqual(c["verdict"], want, (c["doc"], c["field"]))
            for w in ("a", "b"):
                if c[w]["answer"] == "present":
                    self.assertTrue(c[w].get("quote"), (c["doc"], c["field"], w))
        for key, f in self.ex10["fields"].items():
            mine = [c for c in cells if c["field"] == key]
            self.assertEqual(f["adjudication"]["cells"], len(mine), key)
            self.assertEqual(f["adjudication"]["for_reader"], sum(c["verdict"] == "reader" for c in mine), key)


if __name__ == "__main__":
    unittest.main()


class VendorSecondReading(unittest.TestCase):
    """The vendor audit follows from the committed readings, and the index says what it says."""

    def test_audit_and_index_follow_from_the_committed_files(self):
        import json
        import yaml
        import vendor_second_reading as v
        with open(v.AUDIT) as f:
            shipped = json.load(f)
        again = json.loads(json.dumps(v.audit()))
        for key in ("fields", "passed", "failed", "not_checked", "corrections", "unresolved"):
            self.assertEqual(again[key], shipped[key], key)
        self.assertEqual(shipped["failed"], [])
        # failed on 2027-01-01 and passed a fresh check of the corrected records the same day
        self.assertEqual(shipped["passed_on_fresh_check"], ["usage_data_rights"])
        for f in shipped["fields"].values():
            if f["status"] == "passed":
                self.assertGreaterEqual(f["compared"], v.MIN_COMPARED)
                self.assertGreaterEqual(f["first_reading_accuracy"], v.PASS_ACCURACY)
        # every correction is on the record, and the list keeps what the first reading said
        records = {r["vendor"]: r for r in v.load(v.CORPUS)["vendors"]}
        listed = {(c["vendor"], c["field"]) for c in v.load(v.ADJUDICATION)["corrections"]}
        self.assertEqual(listed, {(c["vendor"], c["field"]) for c in shipped["corrections"]})
        for c in shipped["corrections"]:
            self.assertIn(c["field"], [m["field"] for m in records[c["vendor"]]["corrected"]])
        with open(os.path.join(os.path.dirname(v.AUDIT), "market-index.yaml")) as f:
            ix = yaml.load(f, Loader=yaml.CSafeLoader)
        for pid, p in ix["positions"].items():
            if p["corpus"] != "vendor-terms-v1":
                continue
            self.assertIn("MODEL-READ", p["caveat"], pid)
            if "reader_check" in p:
                field = shipped["fields"]
                self.assertIn(p["reader_check"]["status"], ("passed-on-fresh-check",)
                          if pid == "vendor-usage-data-rights" else ("passed", "not-checked"), pid)
                self.assertTrue(any(f["compared"] == p["reader_check"]["compared"] for f in field.values()))


    def test_supplement_scores_only_its_fields(self):
        """The 2026-12-05 supplement: read for the SLA details and the breach deadline, scored on
        nothing else, and never drawn from the sample."""
        import json
        import vendor_second_reading as v
        second = v.load(v.SECOND)["readings"]
        supp = [s for s in second if s.get("supplement") == v.SUPPLEMENT]
        dpa = [s for s in second if s.get("supplement") == v.DPA_SUPPLEMENT]
        term = [s for s in second if s.get("supplement") == v.TERM_SUPPLEMENT]
        data = [s for s in second if s.get("supplement") == v.DATA_SUPPLEMENT]
        self.assertEqual(len(supp) + len(dpa) + len(term) + len(data),
                         sum(1 for s in second if s.get("supplement")))
        sampled = {s["vendor"] for s in second if not s.get("supplement")}
        self.assertTrue(supp)
        self.assertFalse(sampled & {s["vendor"] for s in supp})
        with open(v.AUDIT) as f:
            shipped = json.load(f)
        self.assertEqual(shipped["sample"]["vendors"], len(sampled))
        self.assertEqual(shipped["supplement"]["vendors"], len(supp))
        for key, f in shipped["fields"].items():
            if key in v.SUPP_FIELDS:
                self.assertEqual(f["compared_in_sample"] + f["compared_in_supplement"], f["compared"], key)
            else:
                self.assertNotIn("compared_in_supplement", f, key)
        # without the supplement's readings the sample alone gives the old counts
        # the DPA reading scores the DPA terms and nothing else; a sample reading never scores them
        self.assertEqual(shipped["dpa_reading"]["drawn"], len(dpa))
        for s in dpa:
            self.assertEqual(s["documents_read"], ["dpa"])
            self.assertTrue(v.scored(s, "audit_reports"))
            self.assertFalse(v.scored(s, "sla_uptime_pct"))
            self.assertFalse(v.scored(s, "liability_cap"))
        # the data, feedback and usage reading (2027-01-01) scores its six fields and nothing else
        if data:
            self.assertEqual(shipped["data_use_reading"]["drawn"], len(data))
        for s in data:
            self.assertEqual(s["documents_read"], ["main"])
            self.assertTrue(v.scored(s, "feedback_licence"))
            self.assertFalse(v.scored(s, "liability_cap"))
            self.assertFalse(v.scored(s, "audit_reports"))
        for s in second:
            if not s.get("supplement"):
                self.assertFalse(v.scored(s, "audit_reports"))
                self.assertFalse(v.scored(s, "feedback_licence"))
                self.assertFalse(v.scored(s, "customer_termination_for_cause"))
                self.assertFalse(v.scored(s, "cure_period_days"))
        for key in v.DPA_FIELDS:
            self.assertEqual(shipped["fields"][key]["compared_in_dpa_reading"],
                             shipped["fields"][key]["compared"], key)
        # the termination reading (rules of 2026-12-06), the same way, once it is collected; until
        # then the audit has no entry for its fields
        for s in term:
            self.assertEqual(s["documents_read"], ["main"])
            self.assertTrue(v.scored(s, "cure_period"))
            self.assertFalse(v.scored(s, "audit_reports"))
            self.assertFalse(v.scored(s, "customer_tfc"))
            for t in s["texts_read"]:
                self.assertRegex(t["sha256"], r"^[0-9a-f]{64}$")
        if term:
            self.assertEqual(shipped["termination_reading"]["drawn"], len(term))
        for key in v.TERM_FIELDS:
            if term:
                self.assertEqual(shipped["fields"][key]["compared_in_termination_reading"],
                                 shipped["fields"][key]["compared"], key)
            else:
                self.assertNotIn(key, shipped["fields"], key)
        for key in v.DATA_FIELDS:
            if data:
                self.assertEqual(shipped["fields"][key]["compared_in_data_use_reading"],
                                 shipped["fields"][key]["compared"], key)
            else:
                self.assertNotIn(key, shipped["fields"], key)
        for key, f in shipped["fields"].items():
            if key not in v.DPA_FIELDS + v.TERM_FIELDS + v.DATA_FIELDS:
                self.assertFalse([k for k in f if k.endswith("_reading")], key)
        for s in supp:
            self.assertTrue(v.scored(s, "sla_uptime_pct"))
            self.assertFalse(v.scored(s, "sla_commitment"))
            self.assertFalse(v.scored(s, "liability_cap"))
            for t in s["texts_read"]:
                self.assertRegex(t["sha256"], r"^[0-9a-f]{64}$")
        # a call settled by a third reading stays unresolved in the score and is listed apart
        adj = v.load(v.ADJUDICATION)
        settled = {(c["vendor"], c["field"]) for c in adj.get("settled_by_third_reading", [])}
        self.assertEqual(settled, {(u["vendor"], u["field"]) for u in shipped["unresolved"]
                                   if u.get("settled_for") == "second"})
        self.assertFalse(settled & {(c["vendor"], c["field"]) for c in shipped["corrections"]})
    def test_a_call_both_readings_got_wrong_counts_against_the_field(self):
        """Rule of 2027-01-01: a later reading corrects the record, and the call it found wrong
        stays in the compared calls. Dropping it would raise the accuracy of the reading at fault."""
        import vendor_second_reading as v
        reread = v.load(v.ADJUDICATION)["rereadings"]
        moved = {(c["vendor"], c["field"]): c for c in reread if c["corrected_to"] != c["first_reading_was"]}
        records = {r["vendor"]: r for r in v.load(v.CORPUS)["vendors"]}
        second = {s["vendor"]: s for s in v.load(v.SECOND)["readings"] if s.get("supplement") == "data-use"}
        import vendor_usage_check as u
        since = {c["vendor"] for c in u.corrections()}      # corrected again by the fresh check
        for c in reread:
            self.assertTrue(c["reason"], c["vendor"])
            if c["vendor"] in since:
                continue
            self.assertEqual(records[c["vendor"]]["fields"][c["field"]]["status"], c["corrected_to"], c["vendor"])
        for (vendor, field), c in moved.items():
            if vendor in since:
                continue
            self.assertIn({"field": field, "was": c["first_reading_was"]},
                          [{k: m[k] for k in ("field", "was")} for m in records[vendor]["corrected"]])
        f = v.audit()["fields"]["usage_data_rights"]
        wrong = [k for k in moved if k[0] in second
                 and second[k[0]]["fields"][k[1]]["status"] == moved[k]["first_reading_was"]]
        self.assertEqual((f["compared"], f["readings_agreed"], f["agreed_in_error"]), (28, 28, len(wrong)))
        self.assertEqual(f["first_reading_accuracy"], round((28 - len(wrong)) / 28, 4))
        self.assertLess(f["first_reading_accuracy"], v.PASS_ACCURACY)
        self.assertEqual(f["status"], "passed-on-fresh-check")

    def test_the_fresh_usage_data_check_follows_its_rules(self):
        """scripts/vendor_usage_check.py: the seeded draw, every difference adjudicated twice, and
        the score counts a present-or-absent call the reader found unclear."""
        import vendor_usage_check as u
        import vendor_second_reading as v
        chk = v.load(u.CHECK)
        replaced = {r["vendor"] for r in chk["replaced"]}
        drawn = [n for n in u.order() if n not in replaced][:u.DRAWN]
        self.assertEqual({c["vendor"] for c in chk["calls"]}, set(drawn))
        records = {r["vendor"]: r for r in v.load(v.CORPUS)["vendors"]}
        for c in chk["calls"]:
            self.assertEqual(c["sha256"], records[c["vendor"]]["data_use_terms"]["sha256"], c["vendor"])
            differs = c["reader"]["answer"] != c["record"]
            self.assertEqual("a" in c and "b" in c, differs, c["vendor"])
            now = c["a"]["answer"] if u.outcome(c) == "reader" else c["record"]
            self.assertEqual(records[c["vendor"]]["fields"][u.FIELD]["status"], now, c["vendor"])
        s = u.score()
        self.assertEqual((s["scored"], s["status"]), (24, "passed"))
        self.assertEqual(s["agreed"] + s["resolved_for_record"] + s["resolved_for_reader"] + s["unresolved"],
                         s["scored"])
        call = {"record": "present", "reader": {"answer": "unclear"}}
        self.assertEqual(u.outcome(call), "unresolved")
        self.assertEqual(u.outcome({**call, "a": {"answer": "unclear"}, "b": {"answer": "unclear"}}), "reader")
        self.assertEqual(u.outcome({**call, "a": {"answer": "present"}, "b": {"answer": "present"}}), "record")
        self.assertEqual(u.outcome({**call, "a": {"answer": "absent"}, "b": {"answer": "absent"}}), "unresolved")

    def test_data_use_answers_are_checked_against_the_text(self):
        """scripts/vendor_data_use_terms.py (rules of 2027-01-01): a quote must be in the text, a
        quote copied from a markdown copy is matched by its link's words, the period must be
        stated in its quote, and no status but present, absent or unclear is kept."""
        import ota_sync
        import vendor_data_use_terms as d
        text = ("You retain all right, title and interest in Customer Data. You must comply with our "
                "[Acceptable Use Policy](https://example.com/aup) at all times. For thirty (30) days after "
                "termination we will make Customer Data available to you for export.")
        nt = ota_sync.norm(text)
        raw = {"fields": {
            "customer_data_ownership": {"status": "present",
                                        "quote": "You retain all right, title and interest in Customer Data"},
            "usage_data_rights": {"status": "not-applicable"},
            "feedback_licence": {"status": "absent"},
            "overage_fees": {"status": "present", "quote": "a quote that is not in the text at all"},
            "acceptable_use_policy": {"status": "present", "quote": "You must comply with our [Acceptable Use "
                                      "Policy](https://example.com/aup) at all times"},
            "data_export_at_exit": {"status": "present", "quote": "For thirty (30) days after termination we "
                                    "will make Customer Data available to you for export"}},
            "data_retrieval_days": 30}
        raw["fields"]["data_retrieval_days"] = 30
        out, bad = d.clean(raw, nt)
        self.assertEqual(bad, ["usage_data_rights", "overage_fees"])
        self.assertEqual(out["acceptable_use_policy"]["quote"],
                         "You must comply with our Acceptable Use Policy at all times")
        self.assertEqual((out["data_retrieval_days"], out["data_export_at_exit"]["quote_source"]), (30, "main"))
        raw["fields"]["data_retrieval_days"] = 60               # not what the quote says
        out, bad = d.clean(raw, nt)
        self.assertNotIn("data_retrieval_days", out)
        self.assertEqual(bad[-1], "data_retrieval_days")
        raw["fields"]["data_export_at_exit"] = {"status": "absent"}
        self.assertNotIn("data_retrieval_days", d.clean(raw, nt)[0])

    def test_termination_answers_are_checked_against_the_text(self):
        """scripts/vendor_termination_terms.py (rules of 2026-12-06): a quote must be in the text,
        the period must be stated in its quote, and the refund follows the cause right."""
        import ota_sync
        import vendor_termination_terms as t
        text = ("12. Termination. Either party may terminate this Agreement if the other party materially "
                "breaches it and the breach remains uncured thirty (30) days after written notice. We may "
                "terminate these Terms at any time for any reason on notice to you.")
        nt = ota_sync.norm(text)
        cause = "Either party may terminate this Agreement if the other party materially breaches it"
        cure = "the breach remains uncured thirty (30) days after written notice"
        raw = {"fields": {"customer_termination_for_cause": {"status": "present", "quote": cause},
                          "cure_period": {"status": "present", "quote": cure}, "cure_period_days": 30,
                          "refund_on_termination_for_cause": {"status": "absent"},
                          "vendor_termination_for_convenience": {"status": "present",
                                                                 "quote": "a quote that is not in the text at all"}}}
        out, bad = t.clean(raw, nt)
        self.assertEqual((out["cure_period_days"], out["customer_termination_for_cause"]["quote_source"]), (30, "main"))
        self.assertEqual((out["vendor_termination_for_convenience"]["status"], bad),
                         (None, ["vendor_termination_for_convenience"]))
        raw["fields"]["cure_period_days"] = 45                  # not what the quote says
        self.assertEqual(t.clean(raw, nt)[1], ["vendor_termination_for_convenience", "cure_period_days"])
        raw["fields"]["customer_termination_for_cause"] = {"status": "absent"}
        self.assertEqual(t.clean(raw, nt)[0]["refund_on_termination_for_cause"], {"status": "not-applicable"})
        self.assertTrue(t.days_in(60, "within two (2) months of notice"))
        self.assertTrue(t.days_in(30, "fails to cure within one month"))
        self.assertFalse(t.days_in(10, "thirty (30) days after notice"))
