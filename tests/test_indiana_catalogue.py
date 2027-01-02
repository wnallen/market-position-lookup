# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2027 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The Indiana listing: actions become contracts, the expired and individuals are left out, the file adds up."""
import os
import sys
import unittest

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import indiana_catalogue as m  # noqa: E402


def action(cid, amendment, vendor="ACME SOFTWARE INC", ends="2028-06-30", kind="Amendment"):
    return {"actionType": "New" if amendment == 0 else kind, "agencyName": m.UNIT_NAME, "amendment": amendment,
            "businessUnit": m.UNIT, "id": cid, "endDate": ends + "T00:00:00.0000000", "zipCode": "46204",
            "pdfUrl": f"{m.DOCUMENTS}{cid.lstrip('0')}-{amendment:03d}.pdf", "startDate": "2024-07-01T00:00:00.0000000",
            "vendorName": vendor, "amount": 1, "contractTypeFlags": 0, "approvals": []}


class Grouping(unittest.TestCase):
    def test_actions_of_one_id_are_one_contract_in_amendment_order(self):
        rows = [action("000123", 2), action("000123", 0), action("000123", 1, kind="Renewal"), action("000123", 1)]
        active, expired, people = m.contracts(rows, "2027-01-02")
        self.assertEqual((len(active), expired, people), (1, 0, 0))
        c = active[0]
        self.assertEqual((c["contract"], c["original_listed"]), ("123", True))
        self.assertEqual([a["amendment"] for a in c["actions"]], [0, 1, 2])

    def test_a_contract_is_active_by_its_latest_end_date(self):
        rows = [action("1", 0, ends="2025-01-01"), action("1", 1, ends="2027-01-02"), action("2", 0, ends="2027-01-01"),
                action("3", 4, ends="9999-01-01")]
        active, expired, _ = m.contracts(rows, "2027-01-02")
        self.assertEqual(([c["contract"] for c in active], expired), (["1", "3"], 1))
        self.assertEqual([c["ends"] for c in active], ["2027-01-02", "none stated"])
        self.assertFalse(active[1]["original_listed"])

    def test_a_person_is_counted_and_not_listed_and_no_zip_code_is_kept(self):
        rows = [action("1", 0, vendor="GERRY S BAILEY"), action("2", 0, vendor="JOHN SMITH"), action("3", 0)]
        active, _, people = m.contracts(rows, "2027-01-02")
        self.assertEqual((people, [c["vendor"] for c in active]), (2, ["ACME SOFTWARE INC"]))
        self.assertNotIn("46204", yaml.safe_dump(active))

    def test_a_row_of_another_shape_stops_the_listing(self):
        bad = action("1", 0)
        del bad["pdfUrl"]
        with self.assertRaises(SystemExit):
            m.contracts([bad], "2027-01-02")
        with self.assertRaises(SystemExit):
            m.contracts([dict(action("1", 0), pdfUrl="https://example.com/x.pdf")], "2027-01-02")


class TheFile(unittest.TestCase):
    def setUp(self):
        with open(m.OUT, encoding="utf-8") as fh:
            self.d = yaml.safe_load(fh)

    def test_the_counts_are_the_rows(self):
        d, rows = self.d, self.d["rows"]
        self.assertEqual(d["contracts"], len(rows))
        self.assertEqual(d["contracts_the_search_shows"],
                         len(rows) + d["contracts_expired_not_listed"] + d["contracts_of_individuals_not_listed"])
        self.assertEqual(d["vendors"], len({r["vendor"].lower() for r in rows}))
        self.assertEqual(d["with_the_original_document"], sum(r["original_listed"] for r in rows))
        self.assertEqual(d["documents"], sum(len(r["actions"]) for r in rows))
        self.assertEqual(len({r["contract"] for r in rows}), len(rows))

    def test_every_row_is_active_an_organisation_and_on_the_states_host(self):
        for r in self.d["rows"]:
            self.assertTrue(r["ends"] == "none stated" or r["ends"] >= self.d["listed"], r["contract"])
            self.assertFalse(m.is_person(r["vendor"]), r["vendor"])
            self.assertEqual(set(r), {"contract", "vendor", "starts", "ends", "original_listed", "actions"})
            for a in r["actions"]:
                self.assertTrue(a["url"].startswith(m.DOCUMENTS) and a["url"].endswith(".pdf"), a["url"])


if __name__ == "__main__":
    unittest.main()
