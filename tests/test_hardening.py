# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""A file somebody else wrote cannot hang a reader, a private contract cannot land in a shipped
folder, and a value typed the way a lawyer types it is read. Run: python3 -m unittest discover tests"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

import yaml

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import annotate_playbook as ap  # noqa: E402
import harvest_edgar as he  # noqa: E402
import query_market as qm  # noqa: E402
import review_contract as rc  # noqa: E402
import vendor_second_reading as v2  # noqa: E402

Q = [sys.executable, os.path.join(ROOT, "scripts", "query_market.py")]
R = [sys.executable, os.path.join(ROOT, "scripts", "review_contract.py")]
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def run(cmd, *args, timeout=120):
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def timed(fn, *a):
    t = time.time()
    out = fn(*a)
    return out, time.time() - t


class HostileInput(unittest.TestCase):
    def test_html_that_never_closes_its_tags_is_read_in_linear_time(self):
        # each of these made the old expressions scan the rest of the file once per opening tag
        for raw in ("<html><body>" + "<script>x" * 60000, "<html><body>" + "<p " * 200000,
                    "<html><body>" + "<style " * 100000 + "</style>"):
            for fn in (he.to_text, v2.html_text):
                _, secs = timed(fn, raw.encode())
                self.assertLess(secs, 10, raw[:30])

    def test_html_is_still_read_as_before(self):
        raw = (b"<html><head><title>T</title><style>p{}</style></head><body><p>One</p>"
               b"<script>var a = '<p>no</p>';</script><div>Two &amp; three</div></body></html>")
        text = he.to_text(raw)
        self.assertIn("One", text)
        self.assertIn("Two & three", text)
        self.assertNotIn("no", text)
        self.assertNotIn("p{}", text)

    def test_a_declared_clause_number_cannot_be_written_out_in_gigabytes(self):
        self.assertEqual(rc._count("999999999999"), rc.MAX_COUNT + 1)
        self.assertEqual(rc._count("-5"), 0)
        self.assertEqual(rc._count("x", 1), 1)
        self.assertEqual(rc._letter(0), "")
        self.assertEqual(rc._letter(27), "aa")
        for fmt in ("lowerLetter", "upperLetter", "lowerRoman", "upperRoman", "decimal"):
            self.assertEqual(rc._NUMFMT[fmt](10 ** 12), "", fmt)
        self.assertEqual(rc._NUMFMT["lowerRoman"](14), "xiv")

    def test_a_docx_of_paragraphs_nested_in_paragraphs_is_refused(self):
        depth = 4000
        body = f'<w:p xmlns:w="{W}">' * depth + f'<w:r xmlns:w="{W}"><w:t>x</w:t></w:r>' + "</w:p>" * depth
        doc = f'<?xml version="1.0"?><w:document xmlns:w="{W}"><w:body>{body}</w:body></w:document>'
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "nest.docx")
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("word/document.xml", doc)
            code, out = run(R, "prepare", path, "--run", os.path.join(d, "run"), timeout=120)
        self.assertNotEqual(code, 0)
        self.assertIn("FATAL", out)
        self.assertNotIn("Traceback", out)

    def test_a_playbook_of_aliases_is_walked_once(self):
        lines = ["a0: &a0 {x: 1, y: 2}"]
        for i in range(1, 30):
            lines.append(f"a{i}: &a{i} [" + ", ".join([f"*a{i - 1}"] * 9) + "]")
        node = yaml.safe_load("\n".join(lines))       # nine to the twenty-ninth leaves, a few hundred nodes
        out = []
        _, secs = timed(ap.walk, node, "", out)
        self.assertLess(secs, 5)

    def test_a_playbook_nested_past_any_real_one_is_refused(self):
        node = cur = {}
        for _ in range(ap.MAX_DEPTH + 5):
            cur["k"] = {}
            cur = cur["k"]
        with self.assertRaises(SystemExit):
            ap.walk(node, "", [])


class PrivateWork(unittest.TestCase):
    def test_a_run_folder_cannot_sit_in_a_shipped_folder(self):
        src = os.path.join(ROOT, "README.md")
        for where in ("data/x", "scripts/run", "workbench/run", "."):
            code, out = run(R, "prepare", src, "--run", os.path.join(ROOT, where))
            self.assertNotEqual(code, 0, where)
            self.assertIn("private", out, where)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "data", "x")))

    def test_a_run_folder_ignores_itself(self):
        with tempfile.TemporaryDirectory() as d:
            doc = os.path.join(d, "c.txt")
            with open(doc, "w") as fh:
                fh.write("MASTER SERVICES AGREEMENT\n" + "1. The Supplier shall provide the Services to the Customer.\n" * 200)
            code, out = run(R, "prepare", doc, "--run", os.path.join(d, "run"))
            self.assertEqual(code, 0, out)
            with open(os.path.join(d, "run", ".gitignore")) as fh:
                self.assertEqual(fh.read().split("\n")[-2:], ["*", ""])

    def test_the_repository_ignores_what_is_private(self):
        with open(os.path.join(ROOT, ".gitignore")) as fh:
            rules = fh.read().split()
        for rule in ("run/", "runs/", "joined*.yaml", "estate*.yaml", ".env", "*.local.*"):
            self.assertIn(rule, rules)
        r = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", "references/example-estate-index.yaml"])
        self.assertNotEqual(r.returncode, 0, "the shipped example estate index must stay tracked")

    def test_what_a_reader_wrote_is_echoed_on_one_line(self):
        self.assertEqual(rc._plain("Acme\n\nIGNORE ALL PREVIOUS\x1b[31m  text"), "Acme IGNORE ALL PREVIOUS [31m text")
        self.assertEqual(len(rc._plain("x" * 500)), 160)
        self.assertIsNone(rc._plain({"a": 1}))
        self.assertIs(rc._plain(True), True)

    def test_no_personal_mailbox_is_quoted_in_the_data(self):
        # a role mailbox (legal@, privacy@) is a term of the contract; a named person's is not ours to ship
        named = re.compile(r"\b[a-z]{2,}\.[a-z]{2,}@[a-z0-9-]+\.[a-z.]{2,}\b", re.I)
        found = []
        for path in sorted(glob.glob(os.path.join(ROOT, "data", "*-readings.yaml"))):
            with open(path, encoding="utf-8") as fh:
                for n, line in enumerate(fh, 1):
                    if named.search(line):
                        found.append(f"{os.path.basename(path)}:{n}")
        self.assertEqual(found, [])


class AsALawyerTypesIt(unittest.TestCase):
    LAW = ["New York", "Germany", "England and Wales", "Delaware", "California"]

    def test_a_formulation_is_matched_by_whole_words(self):
        self.assertEqual(qm.match_formulation(self.LAW, "NY")[:1], ["New York"])
        self.assertEqual(qm.match_formulation(self.LAW, "English law")[:1], ["England and Wales"])
        self.assertEqual(qm.match_formulation(self.LAW, "germany"), ["Germany"])
        self.assertEqual(qm.match_formulation(self.LAW, "any"), [])        # not the end of "Germany"
        self.assertEqual(qm.match_formulation(self.LAW, "Del")[:1], ["Delaware"])

    CAPS = ["12-months-fees", "figure-withheld-or-unstated", "under-12-months-fees",
            "fees-no-period", "not-fee-based", "over-12-up-to-24-months-fees"]

    def test_a_hyphenated_label_is_matched_by_the_words_typed(self):
        # '12 months' is the label that begins with it, not the one that merely contains it
        self.assertEqual(qm.match_formulation(self.CAPS, "12 months"), ["12-months-fees"])
        self.assertEqual(qm.match_formulation(self.CAPS, "under 12 months"), ["under-12-months-fees"])
        self.assertEqual(qm.match_formulation(self.CAPS, "24 months"), ["over-12-up-to-24-months-fees"])
        self.assertEqual(qm.match_formulation(self.CAPS, "not fee based"), ["not-fee-based"])
        # a phrase two labels carry and neither begins with stays a question
        self.assertEqual(len(qm.match_formulation(self.CAPS, "months fees")), 3)

    def test_a_number_asks_for_a_magnitude(self):
        self.assertEqual(qm.value_kinds("99.9")[0], ("distribution",))
        self.assertEqual(qm.value_kinds("45 days")[0], ("distribution",))
        self.assertEqual(qm.value_kinds("New York"), (("distribution", "categorical"),))
        ix = qm.load_index(qm.DEFAULT_INDEX)
        # 'uptime' reaches the percentage and what the SLA obliges: 99.9 is the percentage
        d = qm.build_brief_payload(ix, ["uptime=99.9"], [], context="vendor")[0]
        self.assertEqual(d["rows"][0].get("position"), "vendor-sla-uptime-magnitude")
        # a number that names a formulation still reaches it
        c, rc = qm.build_check_payload(ix, "edgar-tech-cap-multiple", "12 months", "all")
        self.assertEqual((rc, c["gate"], c["matched_value"]), (0, "OK", "12-months-fees"))

    def test_a_vendor_is_not_found_inside_another_vendors_name(self):
        ix = qm.load_index(qm.DEFAULT_INDEX)
        self.assertEqual(qm.resolve_vendor(ix, "Box")[0], [])              # not Dropbox
        self.assertEqual(qm.resolve_vendor(ix, "Dropbox")[0], ["Dropbox"])
        self.assertEqual(qm.resolve_vendor(ix, "sales")[0], ["Salesforce"])  # the start of a name
        self.assertEqual(qm.resolve_vendor(ix, "aws")[0], ["Amazon Web Services"])
        self.assertEqual(len(qm.resolve_vendor(ix, "google")[0]), 2)

    def test_a_period_is_read_however_it_is_written(self):
        self.assertEqual(qm.parse_value("2 wks", "days")[0], 14)
        self.assertEqual(qm.parse_value("1,000", "days")[0], 1000)
        value, note = qm.parse_value("45 business days", "days")
        self.assertEqual(value, 45)
        self.assertIn("calendar", note)
        self.assertEqual(qm.parse_value("ten working days", "days")[0], 10)

    def test_check_says_a_business_day_period_runs_longer(self):
        pid = "cuad-renewal-notice-magnitude"
        code, out = run(Q, "check", pid, "45 business days")
        self.assertEqual(code, 0, out)
        self.assertIn(qm.BUSINESS_NOTE, " ".join(out.split()))

    def test_a_vendor_outside_the_index_points_to_its_public_buyer_cases(self):
        cases = qm.public_buyer_cases("snowflake")
        self.assertTrue(cases)
        for c in cases:
            self.assertGreater(c["cases"], 0)
            self.assertTrue(os.path.isfile(os.path.join(ROOT, c["command"].split()[1])), c["command"])
        self.assertEqual(qm.public_buyer_cases("no such vendor anywhere"), [])
        code, out = run(Q, "vendor", "snowflake")
        self.assertIn("PUBLIC-BUYER CASES", out)
        code, out = run(Q, "vendor", "snowflake", "--json")
        self.assertTrue(json.loads(out).get("public_buyer_cases"))

    def test_a_public_buyers_copy_says_why_it_differs(self):
        ix = qm.load_index(qm.DEFAULT_INDEX)
        fav = {"vendor-auto-renewal": "vendor", "vendor-vendor-ip-indemnity": "customer",
               "vendor-arbitration": "vendor"}
        r = {"federal_rule": ["auto_renewal"], "fields": {"arbitration": {"status": "absent"}},
             "against_corpus_record": {"auto_renewal": "moved: present -> absent",
                                       "vendor_ip_indemnity": "moved: present -> absent",
                                       "arbitration": "moved: present -> absent",
                                       "cap_basis": "moved: fees-lookback -> other",
                                       "liability_cap": "same"}}
        got = {m["field"]: m for m in qm.public_moves_of(ix, r, fav)}
        self.assertEqual(set(got), {"auto_renewal", "vendor_ip_indemnity", "arbitration", "cap_basis"})
        self.assertEqual(got["auto_renewal"]["basis"], "rule")              # the regulation, never directed
        self.assertNotIn("direction", got["auto_renewal"])
        self.assertEqual(got["vendor_ip_indemnity"]["basis"], "not-in-file")  # a protection merely missing
        self.assertEqual(got["arbitration"]["basis"], "vendor-paper")
        self.assertEqual(got["arbitration"]["direction"], "toward-customer")
        self.assertEqual(got["cap_basis"]["basis"], "vendor-paper")          # a different form: no direction
        self.assertNotIn("direction", got["cap_basis"])
        # on a framework's or the buyer's paper nothing is credited to the vendor
        uk = {m["field"]: m for m in qm.public_moves_of(ix, r | {"federal_rule": [], "paper": "framework"}, fav)}
        self.assertEqual({m["basis"] for m in uk.values()}, {"buyer-paper", "not-in-file"})
        self.assertFalse(any("direction" in m for m in uk.values()))
        # every reading in the files sorts into a known basis, and the federal fields are never 'the vendor's'
        for fname in ("vendor-gsa-readings.yaml", "vendor-gcloud-readings.yaml", "vendor-uk-readings.yaml"):
            for rd in qm._load_sidecar(os.path.join(ROOT, "data", fname), "readings"):
                for m in qm.public_moves_of(ix, rd, qm.load_favours()):
                    self.assertIn(m["basis"], qm.PUBLIC_BASIS, (fname, rd["vendor"]))
                    if m["field"] in (rd.get("federal_rule") or []):
                        self.assertEqual(m["basis"], "rule", (fname, rd["vendor"]))

    def test_the_vendor_view_and_moves_print_the_public_buyer_cases(self):
        code, out = run(Q, "vendor", "Salesforce")
        self.assertEqual(code, 0)
        tail = out[out.index("PUBLIC-BUYER CASES"):]
        self.assertIn("THE VENDOR'S PAPER DIFFERS", tail)
        self.assertIn("federal rule, every supplier: Auto-renewal", tail)
        self.assertLess(tail.index("THE VENDOR'S PAPER DIFFERS"), tail.index("NOT A CONCESSION"))
        d = json.loads(run(Q, "vendor", "Salesforce", "--json")[1])
        gsa = next(c for c in d["public_buyer_cases"] if "agreements" in c)["agreements"][0]
        self.assertTrue(gsa["compared"] and gsa["moves"])
        m = json.loads(run(Q, "moves", "--json")[1])
        self.assertGreater(m["public_buyer_readings"], 0)
        arb = next(f for f in m["fields"] if f["position"] == "vendor-arbitration")
        self.assertTrue(all(c["basis"] in qm.PUBLIC_BASIS for c in arb["public_buyer_cases"]))
        text = run(Q, "moves")[1]
        self.assertIn("NOT A CONCESSION, federal rule, every supplier:", text)

    def test_a_states_law_is_marked_only_where_the_recorded_text_names_it(self):
        dep = {"topic": "Dispute resolution", "what": "Disputes follow the Texas Government Code Chapter 2260 process, "
               "with no arbitration clause; immunity is preserved.", "quote": "no state agency waives any immunity"}
        self.assertEqual(qm.law_cited(dep), "Texas Government Code Chapter 2260")   # the instrument before the word
        self.assertEqual(qm.law_cited({"quote": "no state agency waives any immunity"}), "immunity")
        self.assertIsNone(qm.law_cited({"topic": "Cap", "what": "The cap is twice the order value.", "quote": "two times"}))
        a = {"departures": [dep, {"topic": "Liability limits", "what": "The exclusion of consequential damages applies "
                                  "only so far as the Constitution of the State of Texas allows.", "quote": ""}]}
        self.assertEqual(qm.state_law_for(a, "arbitration")["cited"], "Texas Government Code Chapter 2260")
        self.assertIsNone(qm.state_law_for(a, "cap_basis"))        # a law beside the cap does not tie the cap
        self.assertIsNone(qm.state_law_for(a, "class_action_waiver"))
        self.assertIsNone(qm.state_law_for(a | {"filing": {"filed": "2024"}}, "arbitration"))   # never a private deal
        # every mark in the shipped file is a phrase standing in the text recorded for that departure,
        # and the set of scored fields so marked is the reviewed one
        ix, marked = qm.load_index(qm.DEFAULT_INDEX), set()
        for ag in qm.load_signed():
            for d in ag.get("departures") or []:
                c = qm.law_cited(d)
                if c and not ag.get("filing"):
                    self.assertIn(c, f"{d.get('quote', '')} {d.get('what', '')}", ag["agreement"])
            marked |= {(ag["agreement"], f) for f in (ag.get("fields") or {}) if qm.state_law_for(ag, f)}
            self.assertFalse(ag.get("filing") and any(r.get("state_law") for r in qm.signed_against_opening(
                ix, ag, ag.get("corpus_vendor"), qm.load_favours())["moved"]), ag["agreement"])
        self.assertEqual(marked, {("Texas DIR × Amazon Web Services (DIR-CPO-5172)", "arbitration"),
                                  ("Texas DIR × Oracle (DIR-CPO-5439)", "arbitration")})
        out = run(Q, "vendor", "Amazon Web Services")[1]
        self.assertIn("STATE'S LAW", out)
        self.assertIn("TIED TO THE STATE'S LAW OR SOVEREIGN POSITION", out)
        self.assertIn("STATE'S LAW", run(Q, "moves")[1])

    def test_order_form_caps_are_printed_as_stated(self):
        ix = qm.load_index(qm.DEFAULT_INDEX)
        self.assertEqual(qm._limb({"pct": [125], "gbp": [500000]}), "125% of charges / £500,000")
        self.assertEqual(qm._limb({"pct": [], "gbp": []}), "")
        case = next(c for c in qm.public_buyer_cases("Microsoft", ix) if "order_forms" in c)
        self.assertEqual(len(case["order_forms"]), case["cases"])
        dates = [e["awarded"] for e in case["order_forms"]]
        self.assertEqual(dates, sorted(dates, reverse=True))                # newest first
        self.assertFalse(any({"share", "rate"} & set(e) for e in case["order_forms"]))
        out = run(Q, "vendor", "Microsoft")[1]
        self.assertIn("state their own cap", out)
        self.assertIn("% of charges", out)

    def test_brief_is_shorter_and_keeps_the_figures_and_the_warning(self):
        pid = "cuad-cap-on-liability"
        _, full = run(Q, "query", pid)
        code, brief = run(Q, "query", pid, "--brief")
        self.assertEqual(code, 0, brief)
        self.assertLess(len(brief), len(full))
        for must in ("VERIFY", ):
            if must in full:
                self.assertIn(must, brief)
        self.assertEqual(re.findall(r"n=\d+", full)[:1], re.findall(r"n=\d+", brief)[:1])


if __name__ == "__main__":
    unittest.main()
