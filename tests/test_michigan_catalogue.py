# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Michigan's MiDEAL contracts, listed (scripts/michigan_catalogue.py)."""
import os
import sys
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import michigan_catalogue as m  # noqa: E402

MEDIA = "/dtmb/-/media/Project/Websites/dtmb/Procurement/Contracts/MiDEAL-Media"
PAGE = f"""<html><body><h1>Cloud &amp; Hosting</h1>
<a href="{m.ROOT}/categories/folder-9/not-in-the-body">elsewhere</a>
<section class="x" id="pagebody"><div class="field-content">
<p><strong>Overview:&nbsp;</strong>Hosting. <a href="{MEDIA}/Locating-MiDEAL-Contracts.pdf">Click here</a></p>
<p><strong><img alt="logo" src="/logo.png" /><br /> First Vendor, Inc<br /> </strong>Contract #:&nbsp;
<a href="{MEDIA}/003/230000000198.pdf?rev=abc&amp;hash=DEF">230000000198</a><br />
Contact: A Person<br /> Email: <a href="mailto:a@example.com">a@example.com</a><br />
Contract Expires: 9/25/2030<br />
<a href="{MEDIA}/003/230000000198---Schedule-B-Pricing.pdf">Schedule B Pricing</a></p>
<div><strong>A heading<br />Second Vendor, LLC</strong><br />Contract: <a href="{MEDIA}/002/071B4300137_contract.pdf"></a>
<a href="{MEDIA}/002/071B4300137_contract.pdf"> </a><br />Contract Expires:&nbsp; 1/31/2027</div>
<p><strong>Third Builder</strong> Contract <a href="{MEDIA}/Contract-Third-Builder-01044.pdf">1044</a></p>
<a href="https://www.michigan.gov{m.ROOT}/Categories/Folder-1/Another/">another</a>
</div></section><section class="section__pagefooter"></section></body></html>"""


class Parse(unittest.TestCase):
    def test_a_page_gives_its_contracts_and_keeps_no_contact(self):
        title, contracts, other, links = m.parse(PAGE)
        self.assertEqual(title, "Cloud & Hosting")
        self.assertEqual(contracts, [
            {"vendor": "First Vendor, Inc", "contract": "230000000198", "expires": "9/25/2030",
             "document": f"{MEDIA}/003/230000000198.pdf"},
            {"vendor": "Second Vendor, LLC", "contract": "071B4300137", "expires": "1/31/2027",
             "document": f"{MEDIA}/002/071B4300137_contract.pdf"},
            {"vendor": "Third Builder", "contract": "1044", "expires": "",
             "document": f"{MEDIA}/Contract-Third-Builder-01044.pdf"}])
        # a guide and a price schedule are documents beside a contract, never contracts
        self.assertEqual([o["text"] for o in other], ["Click here", "Schedule B Pricing"])
        self.assertEqual(links, [f"{m.ROOT}/categories/folder-1/another", f"{m.ROOT}/categories/folder-9/not-in-the-body"])
        self.assertNotIn("example.com", repr(contracts))
        self.assertNotIn("A Person", repr(contracts))

    def test_a_page_with_no_body_lists_nothing(self):
        self.assertEqual(m.parse("<html><h1>x</h1></html>")[1:3], ([], []))


@unittest.skipUnless(os.path.exists(m.CATALOGUE), "the catalogue is not in this copy")
class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(m.CATALOGUE) as f:
            cls.c = yaml.safe_load(f)

    def test_the_counts_follow_from_the_rows(self):
        c, rows = self.c, self.c["contracts"]
        self.assertEqual(c["rows"], len(rows))
        self.assertEqual(c["documents"], len({r["document"].lower() for r in rows}))
        self.assertEqual(c["vendors"], len({r["vendor"] for r in rows if r["vendor"]}))
        self.assertEqual(c["pages_with_a_document"], len({r["page"] for r in rows}))
        self.assertEqual(c["pages_walked"], c["pages_with_a_document"] + len(c["pages_without_a_document"]))
        self.assertEqual(c["contracts_without_vendor"], sorted({r["page"] for r in rows if not r["vendor"]}))
        self.assertEqual(c["pages_not_obtained"], [])

    def test_every_row_is_a_contract_document_on_the_states_site(self):
        for r in self.c["contracts"]:
            self.assertTrue(r["document"].startswith("/dtmb/-/media/") and r["document"].lower().endswith(".pdf"), r)
            self.assertTrue(m.NUMBER.match(r["contract"]) or m.SHORT.match(r["contract"]), r)
            self.assertFalse(m.BESIDE.search(r["document"].rsplit("/", 1)[-1]), r)
            self.assertNotIn("@", r["vendor"])
            self.assertEqual(set(r), {"category", "page", "vendor", "contract", "expires", "document"})


if __name__ == "__main__":
    unittest.main()
