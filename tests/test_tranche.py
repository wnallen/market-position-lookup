# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Vendors added after the audits were drawn (scripts/vendor_tranche.py)."""
import copy
import os
import random
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import vendor_dpa_terms as dpa  # noqa: E402
import vendor_reharvest as rh  # noqa: E402
import vendor_second_reading as v  # noqa: E402
import vendor_termination_terms as term  # noqa: E402
import vendor_tranche as t  # noqa: E402

RECORDS = v.load(v.CORPUS)["vendors"]
TRANCHE = v.load(t.TRANCHE) if os.path.exists(t.TRANCHE) else None


class Draws(unittest.TestCase):
    def test_an_added_vendor_moves_no_seeded_draw(self):
        old = [r for r in RECORDS if not r.get(t.MARK)]
        self.assertEqual(v.sample(old), v.sample(RECORDS))
        extra = copy.deepcopy(old[0])
        extra.update({"vendor": "Aaa Added Later", t.MARK: t.DATE})
        for blk in rh.BLOCK.values():
            extra[blk] = {"read": t.DATE, t.MARK: t.DATE}
        self.assertEqual(v.sample(old), v.sample(old + [extra]))
        self.assertEqual(v.supplement_vendors(old, set(), {}), v.supplement_vendors(old + [extra], set(), {}))
        for blk, mod in (("dpa_terms", dpa), (rh.BLOCK["term"], term)):
            self.assertFalse(v.in_draw_pool(extra, blk))
            pools = [sorted((r["vendor"] for r in recs if v.in_draw_pool(r, blk)), key=str.lower)
                     for recs in (old, old + [extra])]
            self.assertEqual(pools[0], pools[1])
            self.assertEqual(random.Random(mod.SEED).sample(pools[0], mod.SECOND_SAMPLE),
                             random.Random(mod.SEED).sample(pools[1], mod.SECOND_SAMPLE))

    def test_marked_records_carry_marked_blocks(self):
        for r in RECORDS:
            for blk in rh.BLOCK.values():
                if r.get(blk):
                    self.assertEqual(bool(r.get(t.MARK)), bool(r[blk].get(t.MARK)), (r["vendor"], blk))


class Sla(unittest.TestCase):
    F = {"sla_termination_right": {"status": "absent"}, "sla_credits_sole_remedy": {"status": "absent"}}

    def _r(self, ob, cr):
        return {"sla_answers": {"obligation": {"value": ob}, "credit": {"status": cr}}}

    def test_common_answer_or_unclear(self):
        self.assertEqual(t.sla_fields(self.F, self._r("firm", "present"), self._r("firm", "present"))[:2],
                         ("firm", "credit"))
        self.assertEqual(t.sla_fields(self.F, self._r("firm", "present"), self._r("efforts", "absent"))[:2],
                         ("unclear", "unclear"))
        f = dict(self.F, sla_termination_right={"status": "present", "quote": "q"})
        self.assertEqual(t.sla_fields(f, self._r("efforts", "absent"), self._r("efforts", "absent"))[:2],
                         ("efforts", "termination"))
        self.assertEqual(t.sla_fields(self.F, {}, {})[:2], ("unclear", "unclear"))

    def test_no_remedy_never_beside_a_credit(self):
        f = dict(self.F, sla_max_credit_pct=10)
        ob, rem, note = t.sla_fields(f, self._r("firm", "absent"), self._r("firm", "absent"))
        self.assertEqual((ob, rem), ("firm", "unclear"))
        self.assertIn("remedy_withheld", note)

    def test_prompt_is_the_reharvests_with_the_two_sla_answers(self):
        p = t.reader_prompt()
        self.assertIn("sla_obligation", p)
        self.assertIn("sla_credit", p)
        self.assertIn("read from `dpa` ALONE", p)


@unittest.skipUnless(TRANCHE and TRANCHE.get("applied"), "no tranche applied")
class Applied(unittest.TestCase):
    def test_records_follow_from_the_readings(self):
        recs = {r["vendor"]: r for r in RECORDS}
        man = {e["vendor"]: e for e in v.load(v.MANIFEST)["vendors"]}
        batches = rh.batches_of_applied(TRANCHE)
        applied = set().union(*(set(b["applied"]["vendors"]) for b in batches.values()))
        self.assertEqual({n for n, r in recs.items() if r.get(t.MARK)}, applied)
        for n, part in sorted(batches.items()):
            calls = {(c["vendor"], c["field"]): c for c in part.get("calls") or []}
            for name, a, b in rh._pairs(part):
                self.assertNotEqual(a["reader_model"], b["reader_model"])
                rec = recs[name]
                new, unresolved, kept, second = rh._corrected_reading(name, a, b, calls)
                note = part["applied"]["vendors"][name]
                self.assertEqual(note["unresolved_recorded_unclear"], unresolved)
                later = {x["field"] for x in rec.get("refreshed") or [] if x["batch"] > n}
                again = any(m > n and name in p["applied"]["vendors"] for m, p in batches.items())
                if note.get("dpa_fetched_later"):
                    # only the DPA terms, and a breach notice that was unclear, follow from this batch
                    moved = {x["field"] for x in rec["refreshed"] if x["batch"] == n}
                    self.assertEqual(sorted(moved), sorted(note["refreshed"]))
                    roles = note.get("fetched_later") or ["dpa"]
                    open_keys = (set(t.DPA_KEYS) | {"breach_notification", "breach_notification_hours"}
                                 if "dpa" in roles else set()) \
                        | (set(t.SLA_KEYS) if "sla" in roles else set())
                    self.assertLessEqual(moved, open_keys)
                    for key in ((moved | (open_keys - {"breach_notification"})) & set(rh.PRESENCE)) - later:  # noqa: E501
                        self.assertEqual(rh._status(rec["fields"], key), rh._status(new["fields"], key), (name, key))
                    if "sla" in roles and rh._status(rec["fields"], "sla_commitment") == "present":
                        self.assertEqual((rec["fields"]["sla_obligation"], rec["fields"]["sla_remedy"]),
                                         t.sla_fields(rec["fields"], a, b)[:2])
                    if not again:
                        self.assertEqual(rec["dpa_terms"]["sha256"],
                                         [d["sha256"] for d in part["texts"][name] if d["role"] == "dpa"][0])
                        self.assertEqual([d["sha256"] for d in man[name]["documents"]],
                                         [d["sha256"] for d in part["texts"][name]])
                    continue
                self.assertEqual(note["resolved_for_second"], second)
                self.assertEqual((rec["segment"], rec["ai_product"]), (new["segment"], new["ai_product"]))
                self.assertEqual(rec["first_harvested"], rec["harvested"])
                for key in rh.PRESENCE:
                    if key in new["fields"] and key not in later:
                        self.assertEqual(rh._status(rec["fields"], key), rh._status(new["fields"], key), (name, key))
                if not again:
                    self.assertEqual([d["sha256"] for d in man[name]["documents"]],
                                     [d["sha256"] for d in part["texts"][name]])
                self.assertEqual(man[name]["quotes_not_found"], [])
                if rh._status(rec["fields"], "sla_commitment") == "present" and "sla_commitment" not in later:
                    self.assertEqual((rec["fields"]["sla_obligation"], rec["fields"]["sla_remedy"]),
                                     t.sla_fields(rec["fields"], a, b)[:2])

    def test_census_counts_every_compared_call(self):
        c = TRANCHE["census"]["total"]
        self.assertEqual(c["compared"], c["agreed"] + c["resolved_for_first"] + c["resolved_for_second"]
                         + c["unresolved"])


if __name__ == "__main__":
    unittest.main()
