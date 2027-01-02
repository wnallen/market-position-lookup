# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""scripts/state_contracts.py: a public buyer's contracts are held to their files one way,
whichever state they come from (references/state-contracts-protocol.md)."""
import os
import sys
import tempfile
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import personal_data  # noqa: E402
import state_contract_values as scv  # noqa: E402
import state_contracts as sc  # noqa: E402

TEXT = ("MASTER AGREEMENT\n\nContractor's aggregate liability shall not exceed. in aggregate, twice the\n"
        "   value of the Contract.  The State may terminate this Contract at any time\nfor convenience "
        "upon thirty (30) days’ notice.\n\fSchedule B\nThe Service will be available 99.9% of the time.\n")


def record(**fields):
    return {"agreement": "Somewhere × Vendor (X-1)", "kind": "buyer-paper", "buyer": "State of Somewhere",
            "contract_id": "X-1", "documents": [{"name": "contract", "url": "https://example.gov/x-1.pdf"},
                                                  {"name": "sla", "url": "https://example.gov/x-1-sla.pdf"}],
            "fields": fields}


class Check(unittest.TestCase):
    def run_check(self, rec, texts=(TEXT, "Credits are the sole remedy."), pins=False):
        with tempfile.TemporaryDirectory() as d:
            for doc, text in zip(rec["documents"], texts):
                path = sc.file_of(d, rec, doc)
                with open(path, "wb") as fh:
                    fh.write(b"%PDF-stand-in " + text.encode())
                with open(path + ".txt", "w", encoding="utf-8") as fh:
                    fh.write(text)
                if doc.get("pin"):
                    doc["sha256"] = sc.sha256_of(path) if doc.pop("pin") == "right" else "0" * 64
            said = []
            return sc.check([rec], d, pins, said.append), "\n".join(said)

    def test_a_quote_is_found_across_line_breaks_and_typographic_marks(self):
        rc, said = self.run_check(record(customer_tfc={
            "status": "present", "quote": "may terminate this Contract at any time for convenience upon thirty (30) days' notice",
            "quote_source": "contract"}))
        self.assertEqual(rc, 0, said)
        self.assertIn("ok  ", said)

    def test_a_quote_that_is_not_in_the_file_fails(self):
        rc, said = self.run_check(record(arbitration={"status": "present", "quote": "shall be settled by binding arbitration"}))
        self.assertEqual(rc, 1)
        self.assertIn("not found - arbitration", said)

    def test_a_quote_is_held_to_the_document_it_names(self):
        fv = {"status": "present", "quote": "The Service will be available 99.9% of the time.", "quote_source": "sla"}
        rc, said = self.run_check(record(sla_commitment=fv))
        self.assertEqual(rc, 1)                      # it is in the contract, not in the document named
        self.assertIn("not found in sla", said)
        fv["quote_source"] = "contract"
        self.assertEqual(self.run_check(record(sla_commitment=fv))[0], 0)
        fv["quote_source"] = "terms"                 # not a document's name: any document of the record
        self.assertEqual(self.run_check(record(sla_commitment=fv))[0], 0)

    def test_an_elided_quote_is_its_segments_and_a_contra_quote_is_checked_too(self):
        rc, said = self.run_check(record(
            customer_tfc={"status": "present", "quote": "The State may terminate this Contract ... upon thirty (30) days’ notice"},
            sla_credits_sole_remedy={"status": "absent", "contra_quote": "Credits are never the sole remedy."}))
        self.assertEqual(rc, 1)
        self.assertNotIn("customer_tfc:", said)
        self.assertIn("sla_credits_sole_remedy (contra)", said)

    def test_a_scanned_page_is_matched_by_letters_and_digits_and_counted_apart(self):
        rc, said = self.run_check(record(liability_cap={
            "status": "present", "quote": "liability shall not exceed, in aggregate, twice the value of the Contract"}))
        self.assertEqual(rc, 0, said)
        self.assertIn("1 by letters and digits only", said)
        # a letter o read as a nought is the same letter; a different number is never the same number
        self.assertEqual(sc.loose("access t0 the Service 0r"), sc.loose("access to the Service or"))
        self.assertNotEqual(sc.loose("within 15 days"), sc.loose("within 75 days"))
        # too short to be told from chance once the marks are gone
        self.assertEqual(self.run_check(record(liability_cap={"status": "present", "quote": "twice, the value"}))[0], 1)

    def test_a_pinned_file_that_changed_fails_and_pins_can_be_required(self):
        rec = record()
        rec["documents"][0]["pin"] = "wrong"
        rc, said = self.run_check(rec)
        self.assertEqual(rc, 1)
        self.assertIn("not the one that was read", said)
        rec = record()
        rec["documents"][0]["pin"] = "right"
        self.assertEqual(self.run_check(rec)[0], 0)
        rc, said = self.run_check(rec, pins=True)    # the second document has no hash
        self.assertEqual(rc, 1)
        self.assertIn("sla: no sha256 recorded", said)

    def test_a_viewer_page_names_the_file_it_draws_on_its_own_host_only(self):
        page = b'<html><a href="/content/ab12/original/X-1-Contract.pdf?u=k&amp;download=true">Download</a></html>'
        self.assertEqual(sc.original_of(page, "https://buyer.example.gov/view/pdf/ab12/X-1.pdf"),
                         "https://buyer.example.gov/content/ab12/original/X-1-Contract.pdf?u=k&download=true")
        self.assertIsNone(sc.original_of(b"%PDF-1.7 /content/a/original/b.pdf", "https://buyer.example.gov/x"))
        self.assertIsNone(sc.original_of(b'<a href="https://elsewhere.example/content/a/original/b.pdf">', "https://buyer.example.gov/x"))

    def test_a_stored_file_is_named_by_the_record_not_by_the_address(self):
        rec = record()
        rec["contract_id"] = "../../etc/x"
        rec["documents"][0]["name"] = "../passwd"
        path = sc.file_of("/cache", rec, rec["documents"][0])
        self.assertEqual(os.path.dirname(path), "/cache")
        self.assertRegex(os.path.basename(path), r"^[a-z0-9-]+$")


class Values(unittest.TestCase):
    """The value that chooses a contract is taken from its own papers, never guessed."""

    def test_michigan_takes_the_newest_cover_sheet(self):
        text = ("   CURRENT VALUE   VALUE OF CHANGE NOTICE   ESTIMATED AGGREGATE CONTRACT VALUE\n"
                "   $7,000,000.00   $500,000.00              $7,500,000.00\n DESCRIPTION\n"
                "   CURRENT VALUE   VALUE OF CHANGE NOTICE   ESTIMATED AGGREGATE CONTRACT VALUE\n"
                "   $1.00           $6,999,999.00            $7,000,000.00\n"
                "ESTIMATED CONTRACT VALUE AT TIME OF EXECUTION:    $1.00\n")
        self.assertEqual(scv.michigan_value(text), (7_500_000.0, "newest change notice"))
        self.assertEqual(scv.michigan_value("ESTIMATED CONTRACT VALUE AT TIME OF EXECUTION:   $12,345,678.90\n"),
                         (12_345_678.90, "notice of contract"))
        self.assertEqual(scv.michigan_value("the fee is $9,000,000.00"), (None, None))

    def test_indiana_takes_the_latest_action_that_states_a_ceiling(self):
        texts = [("original", "Total remuneration under this Contract shall not exceed $400,000.00."),
                 ("amendment 1", "Total remuneration under the Contract is not to exceed\n$863,740.46."),
                 ("amendment 2", "The parties extend the term.")]
        self.assertEqual(scv.indiana_value(texts), (863_740.46, "amendment 1"))
        # a scanned figure with its dollar sign misread is no figure
        self.assertEqual(scv.indiana_value([("original", "Total remuneration is not to exceed 3192,327.00.")]), (None, None))

    def test_a_value_of_a_dollar_is_no_value(self):
        r = scv.row("Michigan", {"contract": "X", "vendor": "V"}, 1.0, "notice of contract", False)
        self.assertIsNone(r["value"])
        self.assertEqual(scv.select([r, {"state": "Michigan", "value": 5}], 5), [{"state": "Michigan", "value": 5}])


class ShippedRecords(unittest.TestCase):
    """Every state follows one protocol: a procurement record names its documents, and those
    added under the protocol pin each file and quote only the documents they name."""

    @classmethod
    def setUpClass(cls):
        cls.recs = sc.records()
        with open(os.path.join(ROOT, "data", "vendor-corpus.yaml"), encoding="utf-8") as fh:
            cls.vendors = {v["vendor"] for v in yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))["vendors"]}

    def test_the_states_listed_are_the_states_recorded(self):
        buyers = " ".join(str(r.get("buyer")) for r in self.recs)
        for state in ("Texas", "New York", "Virginia", "Michigan", "Indiana"):
            self.assertIn(state, buyers)

    def test_records_under_the_protocol_are_pinned_and_whole(self):
        pinned = [r for r in self.recs if any(d.get("sha256") for d in r["documents"])]
        self.assertGreaterEqual(len(pinned), 4)
        for r in pinned:
            names = {d["name"] for d in r["documents"]}
            for d in r["documents"]:
                self.assertRegex(d["sha256"], r"^[0-9a-f]{64}$", r["agreement"])
                self.assertTrue(d["url"].startswith("https://"), r["agreement"])
                self.assertIsInstance(d["pages"], int)
            capped = r["fields"]["liability_cap"].get("status") == "present"     # a basis only where there is a cap
            self.assertEqual(set(FIELDS) - r["fields"].keys(), set() if capped else {"cap_basis"}, r["agreement"])
            self.assertTrue(r.get("notes"), r["agreement"])
            self.assertTrue(r.get("retrieved") and r.get("contract_id") and r.get("governing_law"), r["agreement"])
            quotes = list(sc.quotes_of({**r, "documents": [{"name": "\0"}]}))
            self.assertGreaterEqual(len(quotes), 8, r["agreement"])
            for where, q, _ in quotes:
                self.assertFalse(personal_data.names_a_person(q), f"{r['agreement']}: {where}")
                self.assertLessEqual(len(q), 400, f"{r['agreement']}: {where}")
                self.assertNotRegex(q, r"\.\.\.|…", f"{r['agreement']}: {where}")
            for fv in r["fields"].values():
                if isinstance(fv, dict):
                    for key in ("quote_source", "contra_source"):
                        if fv.get(key):
                            self.assertIn(fv[key], names, r["agreement"])


FIELDS = ("liability_cap", "cap_basis", "auto_renewal", "customer_tfc", "unilateral_amendment", "arbitration",
          "class_action_waiver", "vendor_ip_indemnity", "warranty_disclaimer", "dpa_available", "publicity_rights",
          "customer_data_training", "output_ownership", "output_ip_indemnity", "liability_supercap", "sla_commitment",
          "sla_credits_sole_remedy", "breach_notification", "suspension_right", "renewal_price_increase_cap",
          "model_deprecation_notice", "beta_carveout")


if __name__ == "__main__":
    unittest.main()
