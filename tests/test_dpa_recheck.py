# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""scripts/vendor_dpa_recheck.py (rules of 2026-12-19), on small fixtures: no network, no texts.

    python3 -m unittest tests.test_dpa_recheck
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import ota_sync  # noqa: E402
import vendor_dpa_recheck as rc  # noqa: E402
import vendor_dpa_terms as dpa  # noqa: E402
import vendor_second_reading as vsr  # noqa: E402

P = lambda q="q": {"status": "present", "quote": q, "quote_source": "dpa"}  # noqa: E731
A, U = {"status": "absent"}, {"status": "unclear"}


def reading(**over):
    f = {k: P(k) for k in dpa.PRESENCE}
    f[rc.BREACH] = P("b")
    f.update(over)
    return {"fields": f}


def record(breach="unclear", hours=None):
    f = {k: dict(U) for k in dpa.PRESENCE}
    f[rc.BREACH] = {"status": breach, **({"quote": "main"} if breach == "present" else {})}
    if hours:
        f[rc.HOURS] = hours
    return f


class Settle(unittest.TestCase):
    def test_a_term_is_written_only_where_both_agree(self):
        k0, k1, k2 = dpa.PRESENCE[:3]
        e = {"readings": {"a": reading(**{k0: A, k1: P("x")}), "b": reading(**{k0: A, k1: A, k2: {"status": None}})}}
        out, diffs = rc.settle(e, record())
        self.assertEqual(out[k0], A)
        self.assertEqual(out[k1], U)
        self.assertEqual(out[k2], U)                      # a quote not found is no answer
        self.assertEqual(sum(d.startswith((k1, k2)) for d in diffs), 2)
        self.assertEqual(rc.settle({"readings": {"a": reading()}}, record())[0], None)

    def test_a_period_needs_a_present_term_and_one_number(self):
        (n1, p1), (n2, p2) = list(dpa.NUMBERS.items())[:2]
        e = {"readings": {"a": reading(**{n1: 30, n2: 90}), "b": reading(**{n1: 30, n2: 60})}}
        out, diffs = rc.settle(e, record())
        self.assertEqual(out[n1], 30)
        self.assertNotIn(n2, out)
        self.assertTrue(any(d.startswith(n2) for d in diffs))
        e = {"readings": {"a": reading(**{n1: 30}), "b": reading(**{n1: 30, p1: A})}}
        self.assertNotIn(n1, rc.settle(e, record())[0])

    def test_breach_notification_moves_only_from_unclear(self):
        h = rc.HOURS
        both = {"readings": {"a": reading(**{h: 72}), "b": reading(**{h: 72})}}
        out, _ = rc.settle(both, record())
        self.assertEqual((out[rc.BREACH]["status"], out[h]), ("present", 72))
        none = {"readings": {"a": reading(**{rc.BREACH: A}), "b": reading(**{rc.BREACH: A})}}
        self.assertEqual(rc.settle(none, record())[0][rc.BREACH], A)
        split = {"readings": {"a": reading(), "b": reading(**{rc.BREACH: A})}}
        out, diffs = rc.settle(split, record())
        self.assertNotIn(rc.BREACH, out)
        self.assertTrue(any("stays unclear" in d for d in diffs))
        # already present: the call stays; a deadline is added only where there was none
        out, _ = rc.settle(both, record("present"))
        self.assertEqual((out[rc.BREACH]["quote_source"], out[h]), ("dpa", 72))
        out, diffs = rc.settle(both, record("present", 48))
        self.assertNotIn(rc.BREACH, out)
        self.assertNotIn(h, out)
        self.assertTrue(any("not changed" in d for d in diffs))
        out, diffs = rc.settle(none, record("present"))
        self.assertNotIn(rc.BREACH, out)
        self.assertTrue(any("not changed" in d for d in diffs))

    def test_moves_lists_what_changes(self):
        f = record()
        out, _ = rc.settle({"readings": {"a": reading(**{rc.HOURS: 72}), "b": reading(**{rc.HOURS: 72})}}, f)
        m = {k: (was, now) for k, was, now in rc.moves(f, out)}
        self.assertEqual(m[rc.BREACH], ("unclear", "present"))
        self.assertEqual(m[rc.HOURS], (None, 72))
        self.assertEqual(len(m), len(dpa.PRESENCE) + 2)


class Reading(unittest.TestCase):
    def test_a_quote_not_in_the_text_is_no_answer(self):
        text = ota_sync.norm("Processor shall notify Controller without undue delay and within 48 hours of a breach.")
        raw = {"fields": {**{k: {"status": "absent"} for k in dpa.PRESENCE},
                          rc.BREACH: {"status": "present", "quote": "notify Controller without undue delay"},
                          rc.HOURS: 48}}
        out, bad = rc.clean(raw, text)
        self.assertEqual((out[rc.BREACH]["status"], out[rc.HOURS], bad), ("present", 48, []))
        raw["fields"][rc.BREACH]["quote"] = "notify the customer promptly"
        out, bad = rc.clean(raw, text)
        self.assertEqual((out[rc.BREACH]["status"], bad), (None, [rc.BREACH]))
        self.assertNotIn(rc.HOURS, out)

    def test_the_prompt_quotes_the_rubric_and_the_two_protocol_rows(self):
        p = rc.prompt()
        self.assertIn("| breach_notification_hours | int |", p)
        self.assertIn("| customer_audit_right | presence |", p)

    def test_a_rechecked_block_stays_out_of_the_seeded_pool(self):
        self.assertTrue(vsr.in_draw_pool({"dpa_terms": {"read": "2026-12-05"}}, "dpa_terms"))
        self.assertFalse(vsr.in_draw_pool({"dpa_terms": {"read": rc.READ_ON, "recheck": rc.READ_ON}}, "dpa_terms"))


if __name__ == "__main__":
    unittest.main()
