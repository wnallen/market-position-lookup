# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Michigan's MiDEAL contracts, listed (scripts/michigan_catalogue.py)."""
import json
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


def definition(columns=None, filter_entity=m.TABLE, tables=1):
    """A report definition shaped as the service gives one: one page, its filters, and its table."""
    shown = columns or [f"{e}.{c}" for e, c, _ in m.COLUMNS] + ["tblUser.BuyerName_Email"]
    table = {"filePath": "visuals/t/visual.json", "content": {"visual": {"visualType": "tableEx", "query": {
        "queryState": {"Values": {"projections": [{"queryRef": q} for q in shown]}}}}}}
    cond = {"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}},
                                                              "Property": "ActivityStatus"}}],
                                 "Values": [[{"Literal": {"Value": "'Active'"}}]]}}}
    page = {"filePath": "p/page.json", "content": {"filterConfig": {"filters": [
        {"field": {"Column": {"Property": "ActivityStatus"}},
         "filter": {"From": [{"Name": "t", "Entity": filter_entity, "Type": 0}], "Where": [cond]}},
        {"field": {"Column": {"Property": "Unused"}}}]}}}
    doc = {"pages": [page], "visuals": [table] * tables}
    return {"models": [{"id": 7}], "exploration": {"report": {"displayName": "Contract List"},
                                                   "explorationContent": {"explorationDocument": json.dumps(doc)}}}


class Report(unittest.TestCase):
    def test_the_query_is_the_tables_columns_less_the_buyer_under_the_pages_own_filters(self):
        model, name, where, words = m.report_query(definition())
        self.assertEqual((model, name, len(where), len(words)), (7, "Contract List", 1, 1))
        # the filter's own name for the table is replaced by the query's
        self.assertEqual(where[0]["Condition"]["In"]["Expressions"][0]["Column"]["Expression"]["SourceRef"],
                         {"Source": m.ALIAS[m.TABLE]})
        body = m.query_body(model, where)
        sent = json.dumps(body)
        self.assertEqual(body["modelId"], 7)
        self.assertNotIn("Buyer", sent)
        self.assertNotIn("tblUser", sent)
        self.assertNotIn("RestartTokens", sent)
        select = body["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]["Query"]["Select"]
        self.assertEqual([x["Name"] for x in select], [f"{e}.{c}" for e, c, _ in m.COLUMNS])
        self.assertIn("RestartTokens", json.dumps(m.query_body(model, where, [["'x'"]])))

    def test_a_changed_report_stops_the_run(self):
        for changed in (definition(columns=["tblSIGMAContract.VendorName"]), definition(filter_entity="tblOther"),
                        definition(tables=2)):
            with self.assertRaises(SystemExit):
                m.report_query(changed)

    def test_an_answer_is_decoded_row_by_row(self):
        dsr = {"DS": [{"ValueDicts": {"D0": ["A1", "A2"], "D1": ["V one", "V two"]}, "RT": [["'A2'"]], "PH": [{"DM0": [
            {"S": [{"N": "G0", "DN": "D0"}, {"N": "G1", "DN": "D1"}, {"N": "G2"}, {"N": "G3", "DN": "D0"}],
             "C": [0, 0, 1830211200000, 1]},
            {"C": [1, 1], "R": 4, "Ø": 8},               # the date repeats, the last column is empty
            {"C": ["spelt out"], "R": 13}]}]}]}          # only the second column is given, and not by index
        rows, restart = m.decode(dsr)
        self.assertEqual(rows, [["A1", "V one", 1830211200000, "A2"], ["A2", "V two", 1830211200000, None],
                                ["A2", "spelt out", 1830211200000, None]])
        self.assertEqual(restart, [["'A2'"]])
        self.assertEqual((m._date(1830211200000), m._date(None)), ("2027-12-31", ""))


class Person(unittest.TestCase):
    def test_a_person_under_their_own_name_is_told_from_a_company(self):
        for name in ("Jane Doe", "JOHN Q PUBLIC", "Mary Ann O'Neil-Smith", "Robert E. Example Jr."):
            self.assertTrue(m.is_person(name), name)
        for name in ("John Doe LLC", "Mark Anthony Architects", "Edward W Sparrow Hospital", "Kelly Services",
                     "Oracle America Inc", "Common Ground", "Jordan", "Thomas & Sons", "James 2 Design", ""):
            self.assertFalse(m.is_person(name), name)


@unittest.skipUnless(os.path.exists(m.CONTRACT_LIST), "the contract list is not in this copy")
class ContractList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(m.CONTRACT_LIST) as f:
            cls.c = yaml.safe_load(f)

    def test_the_counts_follow_from_the_rows(self):
        c, rows = self.c, self.c["rows"]
        self.assertEqual(c["contracts"], len(rows))
        self.assertEqual(c["contracts_the_report_shows"], len(rows) + c["contracts_of_individuals_not_listed"])
        self.assertEqual([r["vendor"] for r in rows if m.is_person(r["vendor"])], [])
        self.assertEqual(len({r["contract"] for r in rows}), len(rows))
        self.assertEqual(c["vendors"], len({r["vendor"] for r in rows if r["vendor"]}))
        linked = [r for r in rows if r["document"]]
        self.assertEqual((c["with_a_document"], c["documents"]), (len(linked), len({r["document"].lower() for r in linked})))
        self.assertEqual(sum(c["by_agency"].values()), len(rows))
        self.assertEqual(len(c["filters_the_report_applies"]), 3)

    def test_a_row_holds_the_six_things_asked_for_and_no_person(self):
        for r in self.c["rows"]:
            self.assertEqual(list(r), [k for _, _, k in m.COLUMNS], r)
            self.assertRegex(r["expires"], r"^(\d{4}-\d\d-\d\d)?$")
            self.assertRegex(r["document"], r"^(https?://www\.michigan\.gov/[^?]+)?$")
            self.assertNotRegex(" ".join(r.values()), r"[\w.+-]+@[\w-]+\.\w")      # no e-mail address


if __name__ == "__main__":
    unittest.main()
