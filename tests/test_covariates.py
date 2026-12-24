# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The covariates of a filed exhibit (scripts/edgar_covariates.py): the side that filed it,
whether terms were omitted from it, and the filer's industry. Each splits every figure of the
filed-agreement lenses."""
import os
import subprocess
import sys
import unittest

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import edgar_covariates as ec  # noqa: E402

with open(os.path.join(ROOT, "data", "market-index.yaml")) as fh:
    IX = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
NEW = (*ec.SIDE_STRATA, *ec.REDACTION_STRATA, *ec.INDUSTRY_STRATA, *ec.SIZE_STRATA)


def run(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "query_market.py"), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class FilerSide(unittest.TestCase):
    def test_a_name_places_the_filer_on_one_side(self):
        self.assertEqual(ec.side_of("Cashlin", "Cashlin", "Titanis Tech LLC"), ("supplier", "name"))
        # EDGAR's tickers and state suffix are not part of the name; nor is the company form
        self.assertEqual(ec.side_of("Serve Robotics Inc. /DE/  (SERV)", "Magna New Mobility USA, Inc.",
                                    "Serve Robotics Inc."), ("customer", "name"))
        self.assertEqual(ec.side_of("Syra Health Corp  (SYRA)", "SyraHealth", "PRECISIONvalue, LLC"),
                         ("supplier", "name"))

    def test_a_parent_is_placed_by_its_first_word_and_says_so(self):
        self.assertEqual(ec.side_of("Polestar Automotive Holding UK Ltd  (PSNY)", "Volvo Car Corporation",
                                    "Polestar Performance AB"), ("customer", "first-word"))
        # a common first word ties nobody to anybody
        self.assertEqual(ec.side_of("American Widgets Inc", "American Express Company", "Zed LLC"), (None, None))

    def test_what_cannot_be_placed_is_not_placed(self):
        # an agreement inside one group: the filer matches both parties
        self.assertEqual(ec.side_of("Golub Capital Direct Lending Corp", "Golub Capital LLC",
                                    "Golub Capital Direct Lending Corp"), (None, None))
        # a parent under an unrelated name, and a party the reading could not name
        self.assertEqual(ec.side_of("NAAC Holdco, Inc.", "Proximus", "TeleSign Corporation"), (None, None))
        self.assertEqual(ec.side_of("Tesspay Inc.", None, None), (None, None))
        # an acquisition company shares a word with its sponsor, and files its target's contracts
        self.assertEqual(ec.side_of("Andretti Acquisition Corp.", "Zapata Computing Inc.",
                                    "Andretti Autosport Holding Company, LLC"), (None, None))

    def test_a_university_is_never_the_filer(self):
        self.assertEqual(ec.side_of("Aclarion, Inc.", "The Regents of the University of California", "Nocimed, LLC"),
                         ("customer", "institution"))

    def test_a_former_name_or_a_co_registrant_places_a_filer_its_own_name_could_not(self):
        args = ("Invivyd, Inc.  (IVVD)", "WuXi Biologics (Hong Kong) Limited", "Adagio Therapeutics, Inc.")
        self.assertEqual(ec.side_of(*args), (None, None))
        self.assertEqual(ec.side_of(*args, ("Adagio Therapeutics, Inc.",)), ("customer", "former-name"))
        # an acquisition company is placed by the target it files with, never by a shared word
        self.assertEqual(ec.side_of("Ares Acquisition Corp II  (AACT)", "Kodiak Robotics, Inc.",
                                    "Fountainhead Logistics LLC", ("Kodiak Robotics, Inc.",)),
                         ("supplier", "former-name"))
        # a filer its own name matched to BOTH parties stays unplaced whatever it used to be called
        self.assertEqual(ec.side_of("MARRIOTT INTERNATIONAL INC /MD/", "Marriott International, Inc.",
                                    "Marriott Vacations Worldwide Corporation", ("NEW MARRIOTT MI INC",)),
                         (None, None))
        # other names that point both ways place nothing
        self.assertEqual(ec.side_of("Zed Holdings", "Alpha Widgets Inc", "Bravo Gadgets LLC",
                                    ("Alpha Widgets Inc", "Bravo Gadgets LLC")), (None, None))
        # the rule only ever adds: what the first rules place, the profile does not move
        by_basis = [b for _s, b in ec._side_table().values()]
        self.assertEqual(by_basis.count("former-name"), 20)

    def test_a_relationship_whose_exhibits_disagree_is_in_neither_stratum(self):
        table = ec._side_table()
        ids = {s: next(e for e, (side, _b) in table.items() if side == s) for s in ("supplier", "customer")}
        self.assertEqual(ec.side({"exhibits": [ids["supplier"]]}), "supplier")
        self.assertIsNone(ec.side({"exhibits": list(ids.values())}))


class Size(unittest.TestCase):
    def test_a_category_falls_in_one_of_two_groups_or_neither(self):
        for cat, want in ((["Large accelerated filer"], "large"),
                          (["Non-accelerated filer", "Smaller reporting company"], "smaller"),
                          (["Emerging growth company"], "smaller"),
                          (["Accelerated filer", "Smaller reporting company"], "smaller"),
                          (["Accelerated filer"], None), ([], None), (None, None)):
            self.assertEqual(ec.size_of(cat), want, cat)

    def test_the_submissions_path_is_the_only_one_fetched_from_the_data_host(self):
        import edgar_client
        self.assertTrue(edgar_client.allowed(edgar_client.SUBMISSIONS.format(31667)))
        for url in ("https://data.sec.gov/api/xbrl/companyfacts/CIK0000031667.json",
                    "https://data.sec.gov/submissions/CIK31667.json",
                    "http://data.sec.gov/submissions/CIK0000031667.json"):
            self.assertFalse(edgar_client.allowed(url), url)

    def test_the_profile_keeps_the_category_and_nothing_else_of_the_record(self):
        rows = ec._load(ec.PROFILE)["filers"]
        self.assertGreater(sum(1 for r in rows if r.get("category")), 440)
        self.assertLessEqual({k for r in rows for k in r},
                             {"cik", "filing", "name", "sic", "sic_name", "former_names", "co_registrants",
                              "category"})


class Industry(unittest.TestCase):
    def test_a_code_falls_in_one_of_three_groups(self):
        for sic, want in (("7372", "technology"), ("3674", "technology"), ("4813", "technology"),
                          ("2834", "life-sciences"), ("3841", "life-sciences"), ("8731", "life-sciences"),
                          ("6199", "other"), ("3711", "other"), ("8000", "other"), (None, None), ("", None)):
            self.assertEqual(ec.industry_of(sic), want, sic)

    def test_the_header_is_read_per_registrant(self):
        raw = ("<SEC-HEADER>\nFILER:\n\n\tCOMPANY DATA:\t\n\t\tCOMPANY CONFORMED NAME:\t\t\tAcme Acquisition Corp\n"
               "\t\tCENTRAL INDEX KEY:\t\t\t0000000011\n\t\tSTANDARD INDUSTRIAL CLASSIFICATION:\tBLANK CHECKS [6770]\n"
               "\n\tFORMER COMPANY:\t\n\t\tFORMER CONFORMED NAME:\tOld Acme Corp\n\t\tDATE OF NAME CHANGE:\t20200101\n"
               "\nFILER:\n\n\tCOMPANY DATA:\t\n\t\tCOMPANY CONFORMED NAME:\t\t\tTarget Robotics, Inc.\n"
               "\t\tCENTRAL INDEX KEY:\t\t\t0000000022\n</SEC-HEADER>")
        self.assertEqual(ec.parse_header(raw), [
            {"cik": 11, "name": "Acme Acquisition Corp", "sic": "6770", "sic_name": "BLANK CHECKS",
             "former_names": ["Old Acme Corp"]},
            {"cik": 22, "name": "Target Robotics, Inc."}])

    def test_every_filer_of_both_lenses_has_a_profile(self):
        prof = ec._profiles()
        ciks = {r["cik"] for name in ec.LENSES.values() for r in ec._load(name)["readings"]}
        self.assertEqual(ciks, set(prof))
        self.assertGreaterEqual(sum(1 for f in prof.values() if f.get("sic")), 0.95 * len(prof))

    def test_a_relationship_filed_from_two_industries_is_in_no_group(self):
        table = ec._industry_table()
        ids = {g: next(e for e, x in table.items() if x == g) for g in ("technology", "life-sciences")}
        self.assertEqual(ec.industry({"exhibits": [ids["technology"]]}), "technology")
        self.assertIsNone(ec.industry({"exhibits": list(ids.values())}))


class Redaction(unittest.TestCase):
    def test_marks_are_counted_by_kind(self):
        s = ec.scan("Fees: $[***] a month, capped at [* * *]. See note [*]. Rate *** percent. [**Redacted**]")
        self.assertEqual((s["marks"], s["lone"], s["bare"]), (3, 1, 1))

    def test_a_withheld_contact_detail_is_not_an_omitted_term(self):
        s = ec.scan("Notices to: Attention: [***] Email: [***] [***] Telephone: [****]\nABA# [******], account number [******]\n"
                    "Fees are due within [***] days.")
        self.assertEqual(s["marks"], 1)

    def test_a_blank_in_a_form_is_not_an_omission(self):
        s = ec.scan("dated as of [•], 20[●] between [Customer] and [ ] at [Address] on [DATE]")
        self.assertEqual((s["marks"], s["lone"], s["bare"], s["legend"]), (0, 0, 0, False))

    def test_the_legend_is_the_filers_notice_not_a_clause(self):
        self.assertTrue(ec.scan("Exhibit 10.1\nCERTAIN INFORMATION HAS BEEN EXCLUDED FROM THIS EXHIBIT BECAUSE IT "
                                "IS BOTH NOT MATERIAL AND PRIVATE.")["legend"])
        self.assertTrue(ec.scan("Confidential treatment has been requested for portions of this exhibit.")["legend"])
        clause = ("word " * 400) + "Each party shall request confidential treatment of this Agreement in any filing."
        self.assertFalse(ec.scan(clause)["legend"])
        self.assertFalse(ec.scan("TABLE OF CONTENTS\n7.3 Confidential Treatment of Reports 16")["legend"])

    def test_one_stray_mark_does_not_make_an_exhibit_redacted(self):
        row = {"marks": 1, "lone": 2, "bare": 1, "legend": False}
        self.assertFalse(ec.is_redacted(row))
        self.assertTrue(ec.is_redacted(row | {"marks": 2}))
        self.assertTrue(ec.is_redacted(row | {"legend": True}))
        self.assertIsNone(ec.is_redacted({"unreadable": True}))

    def test_every_exhibit_of_both_lenses_was_scanned(self):
        scanned = {r["id"] for r in ec._load(ec.REDACTION)["exhibits"]}
        for name in ec.LENSES.values():
            self.assertLessEqual({r["id"] for r in ec._load(name)["readings"]}, scanned, name)


class InTheIndex(unittest.TestCase):
    def test_every_filed_agreement_position_is_split_both_ways(self):
        split = [cid for cid, c in IX["corpora"].items() if "filer-is-customer" in c["strata_definitions"]]
        self.assertEqual(len(split), 15)
        self.assertEqual(split, [cid for cid, c in IX["corpora"].items() if "signed-pre-2022" in c["strata_definitions"]])
        for cid in split:
            c = IX["corpora"][cid]
            self.assertLessEqual(set(NEW), set(c["strata_definitions"]), cid)
            self.assertTrue(any(n.startswith("WHOSE FILING") for n in c["calibration_notes"]), cid)
            self.assertTrue(any(n.startswith("OMITTED TERMS") for n in c["calibration_notes"]), cid)
            self.assertTrue(any(n.startswith("WHOSE INDUSTRY") for n in c["calibration_notes"]), cid)
        for pid, p in IX["positions"].items():
            if p["corpus"] not in split:
                continue
            self.assertLessEqual(set(NEW), set(p["strata"]), pid)
            if p["kind"] == "presence":
                a = p["strata"]["all"]
                for group in (ec.SIDE_STRATA, ec.REDACTION_STRATA, ec.INDUSTRY_STRATA, ec.SIZE_STRATA):
                    parts = [p["strata"][k] for k in group]
                    # the parts never hold more than the whole: what could not be placed is in none
                    self.assertLessEqual(sum(x["n"] for x in parts), a["n"], pid)
                    self.assertLessEqual(sum(x["present"] for x in parts), a["present"], pid)

    def test_the_counts_are_the_ones_the_notes_give(self):
        ex10 = IX["positions"]["edgar-ex10-cap-on-liability"]["strata"]
        self.assertEqual([ex10[k]["n"] for k in NEW], [130, 68, 149, 125, 70, 59, 141, 39, 201])
        ld = IX["positions"]["edgar-ld-audit-rights"]["strata"]
        self.assertEqual([ld[k]["n"] for k in NEW], [109, 62, 137, 105, 22, 130, 85, 23, 183])
        _rc, out = run("query", "edgar-ex10-early-termination-for-convenience")
        self.assertIn("DIVERGENCE  stratum 'filer-is-supplier' differs materially", out)
        _rc, out = run("query", "edgar-ld-insurance")
        self.assertIn("DIVERGENCE  stratum 'filed-in-full' differs materially", out)

        _rc, out = run("query", "edgar-ex10-ip-ownership-assignment")
        self.assertIn("DIVERGENCE  stratum 'filer-industry-life-sciences' differs materially", out)
        _rc, out = run("query", "edgar-ex10-audit-rights")
        self.assertIn("DIVERGENCE  stratum 'filer-size-large' differs materially", out)
        self.assertIn("HOW LARGE A FILER", out)

    def test_a_split_reads_like_any_other_stratum(self):
        rc, out = run("query", "edgar-ex10-cap-on-liability", "--stratum", "filer-is-customer")
        self.assertEqual(rc, 0, out)
        self.assertIn("STRATUM  filer-is-customer: Filed by the customer", out)
        rc, out = run("query", "edgar-ld-audit-rights", "--stratum", "terms-omitted")
        self.assertEqual(rc, 0, out)
        self.assertIn("STRATUM  terms-omitted: The filer omitted terms", out)


if __name__ == "__main__":
    unittest.main()
