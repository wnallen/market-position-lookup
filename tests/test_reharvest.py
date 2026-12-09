# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""scripts/vendor_reharvest.py (rules of 2026-12-06), on small fixtures: no network, no text store.

    python3 -m unittest tests.test_reharvest
"""
import copy
import contextlib
import hashlib
import io
import json
import os
import random
import sys
import tempfile
import unittest

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ota_sync  # noqa: E402
import vendor_reharvest as rh  # noqa: E402
import vendor_second_reading as v  # noqa: E402
import vendor_dpa_terms as dpa  # noqa: E402
import vendor_termination_terms as term  # noqa: E402

MAIN = ("1. Fees. Customer will pay all fees stated in the order form within thirty days of invoice.\n"
        "2. Liability. Our total liability will not exceed the fees paid by you in the twelve months "
        "before the claim arose.\n"
        "3. Termination. Either party may terminate this Agreement if the other party materially breaches it "
        "and the breach remains uncured thirty (30) days after written notice.\n"
        "4. Warranty. THE SERVICES ARE PROVIDED AS IS AND WE DISCLAIM ALL IMPLIED WARRANTIES OF MERCHANTABILITY.\n"
        "5. Data. Our Data Processing Addendum forms part of this Agreement and governs personal data.\n")
DPA = ("1. Subprocessors. We will notify Customer at least thirty (30) days before any new subprocessor "
       "begins processing Customer Personal Data.\n"
       "2. Objection. Customer may object to a new subprocessor on reasonable data protection grounds.\n"
       "3. Deletion. Within ninety (90) days after termination we will delete all Customer Personal Data.\n")
Q_CAP = "Our total liability will not exceed the fees paid by you in the twelve months before the claim arose"
Q_CAUSE = "Either party may terminate this Agreement if the other party materially breaches it"
Q_CURE = "the breach remains uncured thirty (30) days after written notice"
Q_WARR = "THE SERVICES ARE PROVIDED AS IS AND WE DISCLAIM ALL IMPLIED WARRANTIES OF MERCHANTABILITY"
Q_DPA = "Our Data Processing Addendum forms part of this Agreement and governs personal data"
Q_NOTICE = "We will notify Customer at least thirty (30) days before any new subprocessor begins processing"


def make_store(d, vendors):
    """vendors: {name: {role: text}} -> a text store laid out as the re-harvest expects."""
    listing = []
    for name, docs in vendors.items():
        slug = v.slug(name)
        os.makedirs(os.path.join(d, slug), exist_ok=True)
        entry = {"vendor": name, "slug": slug, "documents": []}
        for role, text in docs.items():
            with open(os.path.join(d, slug, role + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(text)
            entry["documents"].append({"role": role, "document": f"{name} {role}", "url": f"https://{slug}.example/{role}",
                                       "source": "vendor page as it stood on 2026-12-06 (fixture)",
                                       "words": len(text.split()),
                                       "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
        listing.append(entry)
    with open(os.path.join(d, "documents.json"), "w") as fh:
        json.dump(listing, fh)


def raw_reading(**over):
    """A complete reader output for the fixture texts, ai_product false, no SLA."""
    f = {k: {"status": "absent"} for k in rh.PRESENCE if k != rh.SLA_TERM}
    for k in rh.AI:
        f[k] = {"status": "not-applicable"}
    f.update({
        "liability_cap": {"status": "present", "quote": Q_CAP, "source": "main"}, "cap_basis": "fees-lookback",
        "cap_lookback_months": 12,
        "warranty_disclaimer": {"status": "present", "quote": Q_WARR, "source": "main"},
        "dpa_available": {"status": "present", "quote": Q_DPA, "source": "main"},
        "sla_credits_sole_remedy": {"status": "not-applicable"},
        "customer_data_training": {"value": "not-addressed"},
        "subprocessor_notice": {"status": "present", "quote": Q_NOTICE, "source": "dpa"},
        "subprocessor_notice_days": 30,
        "customer_termination_for_cause": {"status": "present", "quote": Q_CAUSE, "source": "main"},
        "cure_period": {"status": "present", "quote": Q_CURE, "source": "main"}, "cure_period_days": 30,
        "refund_on_termination_for_cause": {"status": "absent"}})
    out = {"segment": "enterprise", "segment_reason": "order form", "ai_product": False,
           "governing_law": "Delaware", "fields": f, "instruction_like_text": []}
    for k, x in over.items():
        if k in out:
            out[k] = x
        else:
            f[k] = x
    return out


def texts_of(docs):
    return {r: ota_sync.norm(t) for r, t in docs.items()}


def reading(vendor, raw, docs, model):
    r, bad, changes = rh.clean(raw, texts_of(docs))
    return {"vendor": vendor, "read": "2026-12-06", "reader_model": model, "documents_read": list(docs), **r,
            "quotes_not_found_recorded_unclear": bad, "rule_changes": changes}


class Prepare(unittest.TestCase):
    def test_prepare_is_deterministic_and_neutral(self):
        vendors = {f"Vendor {c}": {"main": MAIN + c, "dpa": DPA} for c in "ABCDEF"}
        with tempfile.TemporaryDirectory() as d:
            store = os.path.join(d, "store")
            make_store(store, vendors)
            with contextlib.redirect_stdout(io.StringIO()):
                k1 = rh.prepare(store, os.path.join(d, "r1"))
                k1b = rh.prepare(store, os.path.join(d, "r1b"))
                k2 = rh.prepare(store, os.path.join(d, "r2"), second=True)
            self.assertEqual(k1, k1b)
            for name, meta in k1.items():
                with open(os.path.join(d, "r1", meta["batch"], "docs", name + ".txt")) as a, \
                        open(os.path.join(d, "r1b", meta["batch"], "docs", name + ".txt")) as b:
                    self.assertEqual(a.read(), b.read())
                self.assertTrue(os.path.isdir(os.path.join(d, "r1", meta["batch"], "out")))
                self.assertEqual(meta["roles"], ["main", "dpa"])
                self.assertEqual(meta["texts"][0]["sha256"],
                                 hashlib.sha256((MAIN + meta["vendor"][-1]).encode()).hexdigest())
            self.assertEqual(len({m["batch"] for m in k1.values()}), len(vendors))       # one vendor a batch
            self.assertNotEqual([m["vendor"] for _, m in sorted(k1.items())],
                                [m["vendor"] for _, m in sorted(k2.items())])
            with open(os.path.join(d, "r1", "prompt.txt")) as fh:
                prompt = fh.read()
            self.assertIn("{BATCH_DIR}", prompt)
            self.assertIn("| sla_credits_sole_remedy | presence, conditional |", prompt)     # quoted, not paraphrased
            self.assertIn("| customer_audit_right | presence |", prompt)
            self.assertIn("| cure_period_days | int |", prompt)
            self.assertIn("instruction_like_text", prompt)
            for name in k1:
                self.assertNotIn("Vendor", name)


class Collect(unittest.TestCase):
    docs = {"main": MAIN, "dpa": DPA}

    def test_quotes_are_checked_against_the_document_named(self):
        raw = raw_reading(arbitration={"status": "present", "quote": "a passage that is in no document at all",
                                       "source": "main"},
                          subprocessor_objection={"status": "present", "quote": Q_CAP, "source": "main"},
                          audit_reports={"status": "present", "quote": Q_NOTICE, "source": "main"})
        r, bad, _ = rh.clean(raw, texts_of(self.docs))
        f = r["fields"]
        self.assertEqual(f["arbitration"], {"status": "unclear"})
        self.assertEqual(f["subprocessor_objection"], {"status": "unclear"})     # a DPA term from the main terms
        self.assertEqual(f["audit_reports"]["quote_source"], "dpa")              # found in the DPA: recorded so
        self.assertEqual(sorted(bad), ["arbitration", "subprocessor_objection"])
        self.assertNotIn("quote_source", f["liability_cap"])                     # main terms: no source mark
        self.assertEqual(f["customer_termination_for_cause"]["quote_source"], "main")
        self.assertEqual(f["cure_period_days"], 30)

    def test_field_rules(self):
        raw = raw_reading(ai_product=True, output_ownership={"status": "not-applicable"},
                          sla_commitment={"status": "present", "quote": Q_CAP, "source": "main"},
                          renewal_notice_days=30, customer_termination_for_cause={"status": "absent"},
                          refund_on_termination_for_cause={"status": "present", "quote": Q_CAUSE, "source": "main"},
                          cure_period_days=45)
        r, _, changes = rh.clean(raw, texts_of(self.docs))
        f = r["fields"]
        self.assertEqual(f["output_ownership"], {"status": "unclear"})           # AI product: N/A not allowed
        self.assertEqual(f["sla_commitment"], {"status": "unclear"})             # no percentage read
        self.assertEqual(f["sla_credits_sole_remedy"], {"status": "unclear"})
        self.assertNotIn("renewal_notice_days", f)                               # parent absent
        self.assertEqual(f["refund_on_termination_for_cause"], {"status": "not-applicable"})
        self.assertNotIn("cure_period_days", f)                                  # 45 is not in its quote
        self.assertTrue({c["field"] for c in changes} >= {"output_ownership", "sla_commitment", "renewal_notice_days"})
        # no DPA read: the DPA terms are unclear; offered none: not-applicable
        r, _, _ = rh.clean(raw_reading(), texts_of({"main": MAIN}))
        self.assertEqual({r["fields"][k]["status"] for k in rh.DPA_PRESENCE}, {"unclear"})
        self.assertNotIn("subprocessor_notice_days", r["fields"])
        r, _, _ = rh.clean(raw_reading(dpa_available={"status": "absent"}), texts_of({"main": MAIN}))
        self.assertEqual({r["fields"][k]["status"] for k in rh.DPA_PRESENCE}, {"not-applicable"})
        # a DPA that was read exists
        r, _, _ = rh.clean(raw_reading(dpa_available={"status": "absent"}), texts_of(self.docs))
        self.assertEqual(r["fields"]["dpa_available"], {"status": "unclear"})


class Apply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = v.load(v.CORPUS)
        cls.man = v.load(v.MANIFEST)

    def run_apply(self, edit_old, first_raw, second_raw, calls=(), docs=None, nf=None, batch=1, check=None):
        docs = docs or {"main": MAIN, "dpa": DPA}
        with tempfile.TemporaryDirectory() as d:
            store = os.path.join(d, "store")
            make_store(store, {"Acme": docs})
            corpus = copy.deepcopy(self.corpus)
            records = {r["vendor"]: r for r in corpus["vendors"]}
            old = records["Scribe"]
            for k in ("refreshed", "corrected", "dpa_terms", "termination_terms"):
                old.pop(k, None)        # the record as it stood before any re-harvest
            old["ota"] = {"repo": "OpenTermsArchive/genai-versions", "service": "Scribe", "path": "Scribe/x.md",
                          "commit": "0" * 40, "status": "verified", "quotes_verified": "1/1"}
            edit_old(old)
            paths = {k: os.path.join(d, k + ".yaml") for k in ("corpus", "manifest", "reharvest")}
            with open(paths["corpus"], "w") as fh:
                fh.write("# header\n")
                yaml.safe_dump(corpus, fh, sort_keys=False)
            v.dump(self.man, paths["manifest"])
            texts = rh.store_texts(store)[0]["documents"]
            part = {"texts": {"Scribe": texts},
                    "first": [reading("Scribe", first_raw, docs, "model-a")],
                    "second": [reading("Scribe", second_raw, docs, "model-b")],
                    "adjudicators": {"a": "x", "b": "y"}, "calls": list(calls)}
            if nf:
                part["not_fetchable"] = {"Scribe": nf}
            if batch == 1:
                reh = part
            else:                           # a later batch beside the committed first one
                reh = v.load(rh.REHARVEST)
                reh["batches"] = {batch: {"date": rh.DATE, **part}}
            # the store is keyed by the vendor's slug
            os.rename(os.path.join(store, "acme"), os.path.join(store, "scribe"))
            with open(os.path.join(store, "documents.json")) as fh:
                listing = json.load(fh)
            listing[0].update(vendor="Scribe", slug="scribe", **({"not_fetchable": nf} if nf else {}))
            with open(os.path.join(store, "documents.json"), "w") as fh:
                json.dump(listing, fh)
            with contextlib.redirect_stdout(io.StringIO()):     # the fixture lists no hash: the note is expected
                part["texts"]["Scribe"] = rh.store_texts(store)[0]["documents"]
            v.dump(reh, paths["reharvest"])
            with open(paths["reharvest"]) as fh:
                before = fh.read()
            with contextlib.redirect_stdout(io.StringIO()):
                rh.apply(store, paths["corpus"], paths["manifest"], paths["reharvest"], batch=batch)
            if check:
                check(before, paths, store)
            out = {r["vendor"]: r for r in v.load(paths["corpus"])["vendors"]}
            with open(paths["corpus"]) as fh:
                self.assertEqual(fh.readline(), "# header\n")
            return old, out["Scribe"], v.load(paths["reharvest"]), \
                {e["vendor"]: e for e in v.load(paths["manifest"])["vendors"]}["Scribe"], out

    def test_records_the_corrected_first_reading_and_lists_every_move(self):
        first = raw_reading(arbitration={"status": "absent"})
        second = raw_reading(arbitration={"status": "present", "quote": Q_WARR, "source": "main"},
                             cap_basis="fees-paid", class_action_waiver={"status": "present", "quote": Q_DPA,
                                                                         "source": "main"})
        calls = [{"vendor": "Scribe", "field": "arbitration", "a": {"answer": "present"}, "b": {"answer": "present"}},
                 {"vendor": "Scribe", "field": "cap_basis", "a": {"answer": "fees-paid"}, "b": {"answer": "fees-lookback"}},
                 {"vendor": "Scribe", "field": "class_action_waiver", "a": {"answer": "present"},
                  "b": {"answer": "absent"}}]
        old, new, reh, entry, everyone = self.run_apply(lambda r: None, first, second, calls)
        f = new["fields"]
        self.assertEqual(f["arbitration"]["status"], "present")                 # resolved for the second
        self.assertEqual(f["class_action_waiver"], {"status": "unclear"})        # unresolved
        self.assertEqual(f["cap_basis"], "fees-lookback")                       # unresolved, kept (no unclear form)
        note = reh["applied"]["vendors"]["Scribe"]
        self.assertEqual([u["field"] for u in note["unresolved_recorded_unclear"]], ["class_action_waiver"])
        self.assertEqual([u["field"] for u in note["unresolved_kept_first_reading"]], ["cap_basis"])
        self.assertEqual(note["resolved_for_second"], ["arbitration"])
        # every call that moved is listed, with what the record said before
        oldc, newc = rh._calls_of(old), rh._calls_of(new)
        moved = {k for k in oldc if not rh._same_or_none(oldc[k], newc[k])}
        marks = {m["field"]: m for m in new["refreshed"]}
        self.assertEqual(set(marks), moved)
        for k, m in marks.items():
            self.assertEqual((m["was"], m["now"], m["on"]), (oldc[k], newc[k], rh.DATE), k)
        self.assertIn("governing_law", marks)
        self.assertEqual(new["harvested"], rh.DATE)
        self.assertEqual(new["first_harvested"], old["first_harvested"])
        self.assertNotIn("ota", new)
        self.assertEqual(note["ota_pin_removed"], old["ota"])
        # new blocks are marked and stay out of the seeded draws' pools
        for blk in ("dpa_terms", "termination_terms"):
            self.assertEqual(new[blk]["reharvest"], rh.DATE)
            self.assertNotIn("replaces", new[blk])
            self.assertFalse(v.in_draw_pool(new, blk))
        self.assertEqual(new["supplements"][0]["name"], "dpa")
        self.assertEqual(entry["documents"][0]["role"], "main")
        self.assertIn("before_reharvest", entry)
        self.assertEqual(reh["census"]["vendors"]["Scribe"],
                         {"compared": reh["census"]["total"]["compared"], "agreed": reh["census"]["total"]["agreed"],
                          "resolved_for_first": 0, "resolved_for_second": 1, "unresolved": 2})
        # the other records are untouched
        for r in self.corpus["vendors"]:
            if r["vendor"] != "Scribe":
                self.assertEqual(json.dumps(everyone[r["vendor"]], default=str), json.dumps(r, default=str))

    def test_confirmed_base_is_untouched_and_replaced_blocks_stay_in_the_pool(self):
        """The Microsoft exception: every quote of the base record is found in the new texts, so
        the base fields stay; the DPA and termination terms come from the new reading."""
        def edit(old):
            for k, x in old["fields"].items():
                if isinstance(x, dict) and x.get("quote"):
                    x["quote"] = Q_WARR if k not in rh.GROUP_OF else x["quote"]
                    x.pop("quote_source", None)
            for k in rh.DPA_PRESENCE + rh.TERM_PRESENCE:
                old["fields"][k] = {"status": "unclear"}
            old["fields"]["refund_on_termination_for_cause"] = {"status": "not-applicable"}
            old["fields"]["customer_tfc"] = {"status": "absent"}
            for k in ("cure_period_days", "subprocessor_notice_days", "data_deletion_days"):
                old["fields"].pop(k, None)
            old["dpa_terms"] = {"read": "2026-12-05", "sha256": "f" * 64, "source": "a navigation page"}
            old["termination_terms"] = {"read": "2026-12-06", "sha256": "e" * 64, "source": "a navigation page"}
        first = raw_reading(customer_tfc={"status": "present", "quote": Q_CAP, "source": "main"})
        old, new, reh, _, _ = self.run_apply(edit, first, first)
        for k in rh.BASE_PRESENCE + ["cap_basis", "customer_data_training"]:
            self.assertEqual(new["fields"].get(k), old["fields"].get(k), k)
        for k in ("segment", "ai_product", "governing_law", "first_harvested"):
            self.assertEqual(new.get(k), old.get(k), k)
        self.assertEqual(new["fields"]["subprocessor_notice"]["status"], "present")
        self.assertEqual(new["fields"]["customer_termination_for_cause"]["status"], "present")
        for blk in ("dpa_terms", "termination_terms"):
            self.assertEqual(new[blk]["replaces"]["sha256"], old[blk]["sha256"])
            self.assertTrue(v.in_draw_pool(new, blk))
        note = reh["applied"]["vendors"]["Scribe"]
        self.assertTrue(note["base_confirmed"])
        cmp_ = note["base_compared_with_new_readings"]
        self.assertEqual(old["fields"]["customer_tfc"]["status"], "absent")
        self.assertTrue(any(r["field"] == "customer_tfc" for r in cmp_["differing"]))
        self.assertEqual({m["field"] for m in new["refreshed"]} - set(rh.GROUP_OF), set())

    def test_a_block_read_from_the_same_text_is_kept(self):
        """Sana's DPA and termination terms were read on 2026-12-05 from the very files read now."""
        sha = {"main": hashlib.sha256(MAIN.encode()).hexdigest(), "dpa": hashlib.sha256(DPA.encode()).hexdigest()}

        def edit(old):
            old["dpa_terms"] = {"read": "2026-12-05", "sha256": sha["dpa"]}
            old["termination_terms"] = {"read": "2026-12-06", "sha256": sha["main"]}
        old, new, reh, _, _ = self.run_apply(edit, raw_reading(), raw_reading())
        for k in rh.DPA_PRESENCE + rh.TERM_PRESENCE:
            self.assertEqual(new["fields"][k], old["fields"][k], k)
        self.assertEqual(new["dpa_terms"], old["dpa_terms"])
        self.assertIn("dpa_terms_compared_with_new_readings", reh["applied"]["vendors"]["Scribe"])


    def test_a_supplement_that_cannot_be_fetched_keeps_its_calls(self):
        """Protocol step 6 (rule added 2026-12-06 after the first batch): the calls taken from a
        DPA that cannot be fetched again stay as they are, with its own read date and source."""
        dpa_sup = {"name": "dpa", "document": "Old DPA", "url": "https://scribe.example/old-dpa",
                   "source": "live fetch of the vendor page, 2026-12-02", "read": "2026-12-02"}

        def edit(old):
            old["supplements"] = [dpa_sup]
            old["fields"]["dpa_available"] = {"status": "present", "quote": Q_DPA}
            old["fields"]["breach_notification"] = {"status": "present", "quote": "Customer will be told of any "
                                                    "breach without undue delay", "quote_source": "dpa"}
            old["fields"]["breach_notification_hours"] = 48
            for k in rh.DPA_PRESENCE:
                old["fields"][k] = {"status": "unclear"}
        nf = [{"role": "dpa", "document": "Old DPA", "url": "https://scribe.example/old-dpa", "reason": "HTTP 403"}]
        first = raw_reading(breach_notification={"status": "absent"})
        old, new, reh, entry, _ = self.run_apply(edit, first, first, docs={"main": MAIN}, nf=nf)
        f = new["fields"]
        self.assertEqual(f["breach_notification"], old["fields"]["breach_notification"])
        self.assertEqual(f["breach_notification_hours"], 48)
        self.assertEqual({f[k]["status"] for k in rh.DPA_PRESENCE}, {"unclear"})
        self.assertIn(dpa_sup, new["supplements"])                  # its own read date and source
        note = reh["applied"]["vendors"]["Scribe"]
        self.assertEqual(note["not_fetchable"]["documents"], nf)
        self.assertIn("breach_notification", note["not_fetchable"]["kept_as_they_stand"])
        self.assertNotIn("supplements_dropped", note)
        self.assertNotIn("breach_notification", [m["field"] for m in new.get("refreshed") or []])
        self.assertEqual(entry["quotes_not_checked"]["fields"], ["breach_notification"])
        self.assertNotIn("breach_notification", entry["quotes_not_found"])

    def test_a_supplement_fetched_later_reenters_for_what_was_kept_only(self):
        """Rule added 2026-12-06 after batch 2 was applied: once the supplement a batch kept calls
        for is fetched, a later batch writes those calls, the DPA terms and a new dpa_terms block
        (out of the seeded pool), the supplement entry and the manifest entry; nothing else."""
        dpa_sup = {"name": "dpa", "document": "Old DPA", "url": "https://scribe.example/old-dpa",
                   "source": "live fetch of the vendor page, 2026-12-02", "read": "2026-12-02"}

        def edit(old):
            old["supplements"] = [dpa_sup]
            old["fields"]["dpa_available"] = {"status": "present", "quote": Q_DPA}
            old["fields"]["breach_notification"] = {"status": "present", "quote": "Customer will be told of any "
                                                    "breach without undue delay", "quote_source": "dpa"}
            old["fields"]["breach_notification_hours"] = 48
            for k in rh.DPA_PRESENCE:
                old["fields"][k] = {"status": "unclear"}
        nf = [{"role": "dpa", "document": "Old DPA", "url": "https://scribe.example/old-dpa", "reason": "HTTP 403"}]
        seen = {}

        def batch3(before, paths, store):
            with open(os.path.join(store, "scribe", "dpa.txt"), "w", encoding="utf-8") as fh:
                fh.write(DPA)
            with open(os.path.join(store, "documents.json")) as fh:
                listing = json.load(fh)
            listing[0].pop("not_fetchable")
            listing[0]["documents"].append({"role": "dpa", "document": "New DPA", "url": "https://scribe.example/dpa",
                                            "source": "vendor page as it stood on 2026-12-06 (fixture)",
                                            "words": 0, "sha256": ""})
            with open(os.path.join(store, "documents.json"), "w") as fh:
                json.dump(listing, fh)
            docs = {"main": MAIN, "dpa": DPA}
            arb = {"status": "present", "quote": Q_WARR, "source": "main"}     # differs from the record
            raw = raw_reading(breach_notification={"status": "absent"}, arbitration=arb)
            seen["before"] = {r["vendor"]: r for r in v.load(paths["corpus"])["vendors"]}["Scribe"]
            seen["manifest_before"] = {e["vendor"]: e for e in v.load(paths["manifest"])["vendors"]}["Scribe"]
            reh = v.load(paths["reharvest"])
            with contextlib.redirect_stdout(io.StringIO()):     # the fixture lists no hash: the note is expected
                texts = rh.store_texts(store)[0]["documents"]
            reh["batches"][3] = {"date": rh.DATE, "texts": {"Scribe": texts},
                                 "first": [reading("Scribe", raw, docs, "model-a")],
                                 "second": [reading("Scribe", raw, docs, "model-b")],
                                 "adjudicators": {"a": "x", "b": "y"}, "calls": []}
            v.dump(reh, paths["reharvest"])
            with open(paths["reharvest"]) as fh:
                seen["text_before"] = fh.read()
            with contextlib.redirect_stdout(io.StringIO()):
                rh.apply(store, paths["corpus"], paths["manifest"], paths["reharvest"], batch=3)
            seen["after"] = {r["vendor"]: r for r in v.load(paths["corpus"])["vendors"]}["Scribe"]
            seen["manifest"] = {e["vendor"]: e for e in v.load(paths["manifest"])["vendors"]}["Scribe"]
            with open(paths["reharvest"]) as fh:
                seen["text_after"] = fh.read()
            seen["reh"] = v.load(paths["reharvest"])
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                rh.apply(store, paths["corpus"], paths["manifest"], paths["reharvest"], batch=3)
            reh = v.load(paths["reharvest"])            # the ground is spent: a fourth batch is refused
            reh["batches"][4] = copy.deepcopy(reh["batches"][3])
            for k in ("applied", "census"):
                reh["batches"][4].pop(k, None)
            v.dump(reh, paths["reharvest"])
            self.assertIsNone(rh.reentry_of(reh, "Scribe", 4))
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                rh.apply(store, paths["corpus"], paths["manifest"], paths["reharvest"], batch=4)

        self.run_apply(edit, raw_reading(breach_notification={"status": "absent"}), raw_reading(),
                       docs={"main": MAIN}, nf=nf, batch=2, check=batch3)
        b, a = seen["before"], seen["after"]
        self.assertEqual(b["fields"]["breach_notification"]["status"], "present")      # kept by batch 2
        self.assertEqual(a["fields"]["breach_notification"], {"status": "absent"})     # written now
        self.assertNotIn("breach_notification_hours", a["fields"])
        self.assertEqual(a["fields"]["subprocessor_notice"]["status"], "present")
        self.assertEqual(a["fields"]["subprocessor_notice_days"], 30)
        # everything else stays as batch 2 left it, though both readings differ on arbitration
        written = set(rh.DPA_PRESENCE) | set(rh.DPA_NUMBERS) | {"breach_notification", "breach_notification_hours"}
        for k in set(a["fields"]) | set(b["fields"]):
            if k not in written:
                self.assertEqual(a["fields"].get(k), b["fields"].get(k), k)
        for k in set(a) | set(b):
            if k not in ("fields", "supplements", "notes", "refreshed", "dpa_terms"):
                self.assertEqual(a.get(k), b.get(k), k)
        note = seen["reh"]["batches"][3]["applied"]["vendors"]["Scribe"]
        self.assertEqual(note["reentry"]["earlier_batch"], 2)
        self.assertIn("arbitration", [r["field"] for r in note["untouched_compared_with_new_readings"]["differing"]])
        # the new block replaces nothing and stays out of the seeded DPA pool
        self.assertEqual(a["dpa_terms"]["reharvest"], rh.DATE)
        self.assertNotIn("replaces", a["dpa_terms"])
        self.assertFalse(v.in_draw_pool(a, "dpa_terms"))
        # the supplement entry is the document fetched now
        self.assertNotIn(dpa_sup, a["supplements"])
        self.assertIn({"name": "dpa", "document": "New DPA", "url": "https://scribe.example/dpa",
                       "source": "vendor page as it stood on 2026-12-06 (fixture)", "read": rh.DATE}, a["supplements"])
        # moves listed with the batch; the audited call keeps its was value
        marks = {m["field"]: m for m in a["refreshed"] if m.get("batch") == 3}
        self.assertEqual(marks["breach_notification"]["was"], "present")
        self.assertTrue(set(marks) <= written)
        # manifest: every document, quotes checked again, nothing left unchecked
        m = seen["manifest"]
        self.assertEqual([d["role"] for d in m["documents"]], ["main", "dpa"])
        self.assertNotIn("quotes_not_checked", m)
        self.assertIn("quotes_not_checked", seen["manifest_before"])
        self.assertEqual(m["before_reharvest"], seen["manifest_before"]["before_reharvest"])
        # batches 1 and 2 stay byte for byte
        self.assertTrue(seen["text_after"].startswith(seen["text_before"].split("\n  3:\n", 1)[0]))

    def test_a_later_batch_leaves_the_first_alone(self):
        """Batch 2 (rules added 2026-12-06 after the first batch was applied): the first batch's
        entries stay byte for byte, the census is per batch and in total, and apply runs once."""
        def check(before, paths, store):
            with open(paths["reharvest"]) as fh:
                after = fh.read()
            first_batch = before.split("\nbatches:", 1)[0]
            self.assertTrue(after.startswith(first_batch))
            reh = v.load(paths["reharvest"])
            self.assertEqual(reh["census"], v.load(rh.REHARVEST)["census"])
            per = reh["census_by_batch"]
            self.assertEqual(sorted(per["batches"]), [1, 2])
            for k, n in per["total"].items():
                self.assertEqual(n, per["batches"][1]["total"][k] + per["batches"][2]["total"][k], k)
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                rh.apply(store, paths["corpus"], paths["manifest"], paths["reharvest"], batch=2)
            marks = [m for r in v.load(paths["corpus"])["vendors"] if r["vendor"] == "Scribe"
                     for m in r.get("refreshed") or []]
            self.assertTrue(marks and all(m["batch"] == 2 for m in marks))
        self.run_apply(lambda r: None, raw_reading(), raw_reading(), batch=2, check=check)

    def test_batch_seeds_differ(self):
        self.assertEqual(rh._seed("first", 1), rh.SEED + rh.OFFSET["first"])
        self.assertNotEqual(rh._seed("first", 2), rh._seed("first", 1))


class FrozenDraws(unittest.TestCase):
    def test_committed_draws_reproduce(self):
        """The DPA-terms draw (seed 20261205) and the termination draw (seed 20261206) follow from
        the committed corpus, whatever blocks a re-harvest has written since."""
        recs = v.load(v.CORPUS)["vendors"]
        second = v.load(v.SECOND)["readings"]
        for mod, blk, name in ((dpa, "dpa_terms", v.DPA_SUPPLEMENT), (term, "termination_terms", v.TERM_SUPPLEMENT)):
            pool = sorted((r["vendor"] for r in recs if v.in_draw_pool(r, blk)), key=str.lower)
            drawn = sorted(random.Random(mod.SEED).sample(pool, mod.SECOND_SAMPLE), key=str.lower)
            got = sorted((s["vendor"] for s in second if s.get("supplement") == name), key=str.lower)
            self.assertEqual(drawn, got, name)

    def test_pool_rule(self):
        self.assertFalse(v.in_draw_pool({}, "dpa_terms"))
        self.assertTrue(v.in_draw_pool({"dpa_terms": {"read": "2026-12-05"}}, "dpa_terms"))
        self.assertFalse(v.in_draw_pool({"dpa_terms": {"reharvest": "2026-12-06"}}, "dpa_terms"))
        self.assertTrue(v.in_draw_pool({"dpa_terms": {"reharvest": "2026-12-06", "replaces": {"read": "x"}}},
                                       "dpa_terms"))

    def test_a_replaced_block_is_scored_on_its_was_values(self):
        """An own second reading of a block a re-harvest replaced compares with the `was` values."""
        recs = v.load(v.CORPUS)["vendors"]
        second = v.load(v.SECOND)
        adj = v.load(v.ADJUDICATION)
        s = next(x for x in second["readings"] if x.get("supplement") == v.TERM_SUPPLEMENT)
        rec = next(r for r in recs if r["vendor"] == s["vendor"])
        orig = copy.deepcopy(rec)
        fields = rec["fields"]
        marks = []
        for k in rh.TERM_PRESENCE:
            was = fields[k]["status"]
            now = "absent" if was == "present" else "present"
            fields[k] = {"status": now, "quote": "x" * 20, "quote_source": "main"}
            marks.append({"field": k, "was": was, "now": now, "on": rh.DATE, "basis": rh.BASIS})
        fields[term.REFUND] = {"status": "absent"}
        rec["refreshed"] = (rec.get("refreshed") or []) + marks
        rec["termination_terms"] = {"read": rh.DATE, "sha256": "d" * 64, "reharvest": rh.DATE,
                                    "replaces": orig["termination_terms"]}
        with tempfile.TemporaryDirectory() as d:
            saved = (v.CORPUS, v.SECOND, v.ADJUDICATION)
            try:
                v.CORPUS = os.path.join(d, "c.yaml")
                v.SECOND, v.ADJUDICATION = saved[1], saved[2]
                v.dump({"vendors": recs}, v.CORPUS)
                again = json.loads(json.dumps(v.audit()))
            finally:
                v.CORPUS, v.SECOND, v.ADJUDICATION = saved
        with open(v.AUDIT) as fh:
            shipped = json.load(fh)
        for k in ("fields", "corrections", "unresolved"):
            self.assertEqual(again[k], shipped[k], k)
        self.assertTrue(adj)


if __name__ == "__main__":
    unittest.main()
