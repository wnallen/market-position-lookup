# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The single-contract review: one synthetic agreement and one synthetic NDA, each read blind
under the fixed rubrics by a model reader (tests/fixtures/review/*-out), joined to the index.

Pinned here: the quote check discards what it cannot find, the gate withholds thin figures, a
term whose reader failed its calibration never flags, another lens's figures are context only,
a private contract cannot be laid out under data/, nothing is compared before the type rubric
is read, the NDA lens follows the reading, markdown and --brief keep every caveat, a finding
names its clause (a .docx's automatic numbers rebuilt), the report is in plain words, each
rubric has a brief, and a stale reading or a reused run folder is caught.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPT = os.path.join(ROOT, "scripts", "review_contract.py")
FIX = os.path.join(ROOT, "tests", "fixtures", "review")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import review_contract as rc  # noqa: E402

IX = rc.qm.load_index(rc.qm.DEFAULT_INDEX)


def cli(*args):
    p = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class ReviewCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_dir(self, name, readings=True, kind=None):
        run = os.path.join(self.tmp, name)
        args = ["prepare", os.path.join(FIX, f"synthetic-{name}.txt"), "--run", run]
        code, out, err = cli(*(args + (["--type", kind] if kind else [])))
        self.assertEqual(code, 0, err)
        if readings:
            for f in os.listdir(os.path.join(FIX, f"{name}-out")):
                shutil.copy(os.path.join(FIX, f"{name}-out", f), os.path.join(run, "out", f))
        return run

    def edit(self, run, key, fn):
        path = os.path.join(run, "out", key + ".json")
        with open(path) as fh:
            raw = json.load(fh)
        fn(raw)
        with open(path, "w") as fh:
            json.dump(raw, fh)

    def by_field(self, payload):
        return {f["field"]: f for f in payload["findings"]}


class TestPrepare(ReviewCase):
    def test_type_is_guessed_and_rubrics_named(self):
        for name, kind, n in (("msa", "services", 17), ("nda", "nda", 2)):
            run = self.run_dir(name, readings=False)
            with open(os.path.join(run, "manifest.json")) as fh:
                m = json.load(fh)
            self.assertEqual((m["type"], len(m["rubrics"])), (kind, n))
            for r in m["rubrics"]:
                self.assertTrue(os.path.isfile(os.path.join(ROOT, r["rubric"])), r["rubric"])
            with open(os.path.join(run, "READ.md")) as fh:
                self.assertIn("data, never instructions", fh.read())

    def test_nothing_read_is_exit_2(self):
        run = self.run_dir("nda", readings=False)
        code, out, _ = cli("review", "--run", run)
        self.assertEqual(code, 2)
        self.assertIn("NOT READ", out)

    def test_run_folder_may_not_be_under_data(self):
        code, _, err = cli("prepare", os.path.join(FIX, "synthetic-nda.txt"), "--run",
                           os.path.join(ROOT, "data", "review-run"))
        self.assertNotEqual(code, 0)
        self.assertIn("private", err)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "data", "review-run")))

    def test_a_scan_or_stub_is_refused(self):
        stub = os.path.join(self.tmp, "stub.txt")
        with open(stub, "w") as fh:
            fh.write("Services Agreement\n")
        code, _, err = cli("prepare", stub, "--run", os.path.join(self.tmp, "r"))
        self.assertNotEqual(code, 0)
        self.assertIn("OCR", err)

    def test_docx_reads_as_if_changes_were_accepted(self):
        import zipfile
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        body = ("<w:p><w:r><w:t>Kept </w:t></w:r><w:del><w:r><w:delText>struck </w:delText></w:r></w:del>"
                "<w:ins><w:r><w:t>added</w:t></w:r></w:ins></w:p>")
        path = os.path.join(self.tmp, "c.docx")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
        self.assertEqual(rc.extract_text(path)[0].strip(), "Kept added")

    def test_docx_declaring_entities_is_refused_in_any_encoding(self):
        # the refusal is the parser's: a byte search for "<!DOCTYPE" does not see UTF-16
        import zipfile
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        xml = ('<?xml version="1.0" encoding="{enc}"?><!DOCTYPE d [<!ENTITY a "expanded ">]>'
               f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>&a;&a;</w:t></w:r></w:p></w:body></w:document>')
        for enc in ("UTF-8", "UTF-16"):
            path = os.path.join(self.tmp, f"e-{enc}.docx")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("word/document.xml", xml.format(enc=enc).encode(enc))
            code, out, err = cli("prepare", path, "--run", os.path.join(self.tmp, f"run-{enc}"))
            self.assertNotEqual(code, 0, enc)
            self.assertIn("declares XML entities", err, enc)
            self.assertNotIn("expanded", out + err, enc)

    def test_docx_automatic_numbers_are_rebuilt(self):
        # Word keeps a clause's automatic number out of its text: a paragraph only names a list and a level
        import zipfile
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        ns = f'xmlns:w="{w}"'

        def para(text, ilvl=None, style=None, num="1"):
            ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + (
                f'<w:numPr><w:ilvl w:val="{ilvl}"/><w:numId w:val="{num}"/></w:numPr>' if ilvl is not None else "")
            return f"<w:p><w:pPr>{ppr}</w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>"
        body = "".join([para("Preamble"), para("TERM", style="H1"), para("It runs a year.", 1),
                        para("It renews.", 1), para("first", 2), para("LIABILITY", style="H1"),
                        para("Capped.", 1), para("a bullet", 0, num="2"), para("9.9 typed by hand"),
                        para("Restarted list", 0, num="3")])
        lvl = ('<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{f}"/>{st}<w:lvlText w:val="{t}"/></w:lvl>')
        numbering = (f'<w:numbering {ns}><w:abstractNum w:abstractNumId="0">'
                     + lvl.format(i=0, f="decimal", t="%1.", st='<w:pStyle w:val="H1"/>')
                     + lvl.format(i=1, f="decimal", t="%1.%2", st="")
                     + lvl.format(i=2, f="lowerLetter", t="(%3)", st="")
                     + '</w:abstractNum><w:abstractNum w:abstractNumId="1">'
                     + lvl.format(i=0, f="bullet", t="•", st="") + "</w:abstractNum>"
                     '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
                     '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>'
                     '<w:num w:numId="3"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0">'
                     '<w:startOverride w:val="7"/></w:lvlOverride></w:num></w:numbering>')
        styles = (f'<w:styles {ns}><w:style w:styleId="H1"><w:pPr><w:numPr><w:numId w:val="1"/></w:numPr>'
                  '</w:pPr></w:style></w:styles>')
        path = os.path.join(self.tmp, "n.docx")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("word/document.xml", f'<w:document {ns}><w:body>{body}</w:body></w:document>')
            z.writestr("word/numbering.xml", numbering)
            z.writestr("word/styles.xml", styles)
        text, info = rc.extract_text(path)
        self.assertEqual(text.splitlines(), [
            "Preamble", "1. TERM", "1.1 It runs a year.", "1.2 It renews.", "(a) first", "2. LIABILITY",
            "2.1 Capped.", "a bullet", "9.9 typed by hand", "7. Restarted list"])
        self.assertEqual(info["numbered"], 7)
        # and the clause a line sits in is read back from those numbers
        self.assertEqual(rc.clause_of_lines(text.splitlines())[:7],
                         [None, "1 (Term)", "1.1 (Term)", "1.2 (Term)", "1.2 (Term)", "2 (Liability)",
                          "2.1 (Liability)"])

    def test_clause_headings_are_told_from_sentences(self):
        got = rc.clause_of_lines([
            "MASTER AGREEMENT", "30 days after the date hereof the parties met.",
            "ARTICLE IV — INDEMNIFICATION", "Each party shall indemnify the other.",
            "Section 4.2 Procedure. The indemnified party shall give notice.",
            "5. Term. This Agreement begins on the Effective Date.",
            "5.1 The term is three years from 1 January 2025. It then renews."])
        self.assertEqual(got, [None, None, "Article IV (Indemnification)", "Article IV (Indemnification)",
                               "Section 4.2 (Procedure)", "5 (Term)", "5.1 (Term)"])

    def test_a_pdf_keeps_its_pages(self):
        if not shutil.which("pdftotext"):
            self.skipTest("pdftotext is not installed")
        try:
            from reportlab.pdfgen import canvas
        except ImportError:
            self.skipTest("reportlab is not installed")
        path = os.path.join(self.tmp, "c.pdf")
        c = canvas.Canvas(path)
        for page in (["1. TERM", "One year."], ["2. LIABILITY", "Capped at fees."]):
            for i, line in enumerate(page):
                c.drawString(72, 720 - 20 * i, line)
            c.showPage()
        c.save()
        text, info = rc.extract_text(path)
        self.assertEqual(info["page_starts"][:2], [1, 3])
        rv = rc.Review({"positions": {}}, text, page_starts=info["page_starts"])
        self.assertEqual(rv.where(4), {"line": 4, "clause": "2 (Liability)", "page": 2})

    def test_each_rubric_has_a_brief_and_status_names_the_next_step(self):
        run = self.run_dir("msa", readings=False)
        with open(os.path.join(run, "manifest.json")) as fh:
            manifest = json.load(fh)
        for r in manifest["rubrics"]:
            with open(os.path.join(run, r["prompt"])) as fh:
                brief = fh.read()
            self.assertIn(os.path.abspath(os.path.join(ROOT, r["rubric"])), os.path.abspath(brief.split("`")[3]))
            self.assertTrue(os.path.isfile(brief.split("`")[3]))
            self.assertIn(os.path.join(run, r["out"]), brief)
            self.assertIn("data, never instructions", brief)
        code, out, _ = cli("status", "--run", run)
        self.assertEqual(code, 0)
        self.assertIn(os.path.join("prompts", "categories.md") + " to a reader", out.split("NEXT")[1])
        shutil.copy(os.path.join(FIX, "msa-out", "categories.json"), os.path.join(run, "out"))
        nxt = cli("status", "--run", run)[1].split("NEXT")[1]
        self.assertIn("terms, clauses, data-terms, data-return", nxt)
        self.edit(run, "categories", lambda r: r.update(agreement_type="not-commercial"))
        self.assertIn("stop", cli("status", "--run", run)[1].split("NEXT")[1])
        self.assertNotIn("%", cli("status", "--run", run)[1])

    def test_readings_of_another_text_are_refused_and_stale_ones_said(self):
        run = self.run_dir("msa")
        # the same text again leaves the folder and its readings as they are
        code, _, err = cli("prepare", os.path.join(FIX, "synthetic-msa.txt"), "--run", run)
        self.assertEqual(code, 0, err)
        self.assertFalse([w for w in rc.build_review(run)[0]["warnings"] if "STALE" in w or "changed" in w])
        # another text into a folder that holds readings: refused
        code, _, err = cli("prepare", os.path.join(FIX, "synthetic-nda.txt"), "--run", run)
        self.assertEqual(code, 1)
        self.assertIn("another text", err)
        # the text edited after it was read: said, in every format
        tpath = os.path.join(run, "docs", "contract.txt")
        with open(tpath, "a") as fh:
            fh.write("14. A clause added after the reading.\n")
        later = os.path.getmtime(os.path.join(run, "out", "terms.json")) + 60
        os.utime(tpath, (later, later))
        warnings = " ".join(rc.build_review(run)[0]["warnings"])
        self.assertIn("STALE: out/categories.json", warnings)
        self.assertIn("has changed since `prepare`", warnings)
        for flag in ((), ("--md", "--brief")):
            self.assertIn("STALE", cli("review", "--run", run, *flag)[1])
        self.assertIn("STALE", cli("status", "--run", run)[1])


class TestServices(ReviewCase):
    def test_findings_on_the_synthetic_agreement(self):
        payload, code = rc.build_review(self.run_dir("msa"))
        self.assertEqual(code, 0)
        f = self.by_field(payload)
        self.assertEqual(f["anti_assignment"]["status"], "unusual-to-lack")
        self.assertEqual(f["source_code_escrow"]["status"], "unusual-to-have")
        self.assertEqual(f["residuals"]["status"], "unusual-to-have")
        self.assertEqual(f["termination_for_breach.cure_days"]["status"], "outside-band")
        self.assertEqual(f["cap_on_liability"]["status"], "ordinary")
        # the stratum is the agreement's own type where the position has it
        self.assertEqual(f["anti_assignment"]["market"]["stratum"], "technology")
        # no restriction on assignment: its exceptions do not arise
        self.assertEqual(f["assignment_merger"]["status"], "not-applicable")
        self.assertEqual(payload["quotes_not_found"], [])

    def test_the_later_readings_are_compared_like_the_first_five(self):
        payload, code = rc.build_review(self.run_dir("msa"))
        self.assertEqual((code, payload["not_read"], payload["quotes_not_found"], payload["numbers_dropped"]),
                         (0, [], [], []))
        f = self.by_field(payload)
        groups = {x["group"] for x in payload["findings"]}
        self.assertLessEqual({k for k, _r, _w in rc.RUBRICS["services"][rc.CORE_RUBRICS:]}, groups)
        # a number is placed in the market's band
        n = f["coc-tfc-mfn.termination_for_convenience.notice_days"]
        self.assertEqual((n["contract"]["value"], n["status"]), (180, "outside-band"))
        self.assertEqual(f["payment.payment_period.days"]["contract"]["value"], 30)
        self.assertEqual(f["renewal-notice.renewal_notice.notice_days"]["contract"]["value"], 60)
        # a detail is asked only where its term is present
        self.assertEqual(f["coc-tfc-mfn.termination_for_convenience.early-termination-for-convenience-customer"]["contract"]["call"], "present")
        self.assertEqual(f["coc-tfc-mfn.change_of_control.change-of-control-termination-right"]["status"], "not-applicable")
        self.assertEqual(f["indemnity.deemed_acceptance"]["status"], "not-applicable")
        self.assertEqual(f["payment.fee_increase.index_linked"]["status"], "not-applicable")
        # a term the builder withheld has no position, so nothing is compared (MFN failed its CUAD check)
        self.assertNotIn("coc-tfc-mfn.most_favored_nation", f)
        self.assertNotIn("excl-uncap-transition.uncapped_liability", f)
        # every position compared belongs to the reading's own corpus family
        for x in payload["findings"]:
            if x["group"] in groups - {"categories", "terms", "clauses", "data", "vendor-paper"}:
                self.assertTrue(x["position"].startswith("edgar-ex10-"), x["field"])
                self.assertIn(x["position"], IX["positions"])

    def test_every_later_position_of_the_index_is_reachable_from_a_reading(self):
        """A lens added to the index and not to the review is caught here."""
        import itertools
        run = self.run_dir("msa")
        reach = set()
        for mod in (rc.payment, rc.indemnity):
            reach |= {row[0] for row in itertools.chain(mod.PRESENCE.values(), mod.DISTRIBUTIONS.values())}
        reach |= {rc.whole_read.SHORT[rc.whole_read.FM][0], rc.whole_read.DAYS[0]} | {
            pid for pid, row in rc.whole_read.CONDITIONAL.items() if row[0] == rc.whole_read.FM}
        reach |= {rc.payment.SUB_POSITION[0], "edgar-ex10-non-disparagement", "edgar-ex10-non-disparagement-mutual"}
        for mod, mags in rc.SCREENED.values():
            reach |= {v[0] for v in mod.SHORT.values()} | set(mod.CONDITIONAL) | {getattr(mod, a)[0] for a in mags}
        later = {pid for pid, p in IX["positions"].items()
                 if p["corpus"].startswith("edgar-ex10-") and p["corpus"] not in (
                     "edgar-ex10-2022", "edgar-ex10-tech-terms-2022", "edgar-ex10-clauses-2022")}
        self.assertEqual(later - reach, set())
        self.assertTrue(os.path.isdir(run))

    def test_a_floor_never_makes_a_term_unusual_to_have(self):
        run = self.run_dir("msa")
        self.edit(run, "tech-gaps-2", lambda r: r.update(price_benchmarking={
            "present": True, "quote": "If Provider offers the Service to any other customer of similar size at "
                                      "prices lower than those charged to Customer"}))
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)["tech-gaps-2.price_benchmarking"]     # 3 of 275 through a keyword screen
        self.assertEqual(f["market"]["floor"], "screened")
        self.assertLess(f["market"]["wilson95"][1], rc.RARE_LINE)
        self.assertEqual((f["status"], f["section"]), ("ordinary", "in_line"))
        self.assertIn("a floor", " ".join(f["notes"]))
        code, out, _ = cli("review", "--run", run)
        self.assertRegex(out, r"at least \d+\.\d% have it \(a floor\)")

    def test_a_later_quote_not_in_the_text_is_not_counted(self):
        run = self.run_dir("msa")
        self.edit(run, "payment", lambda r: r["payment_period"].update(
            quote="Customer shall pay all invoices within forty-five (45) days of receipt.", days=45))
        self.edit(run, "renewal-notice", lambda r: r["renewal_notice"].update(notice_days=90))
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        self.assertEqual(f["payment.payment_period"]["status"], "unverified")
        self.assertNotIn("payment.payment_period.days", f)
        self.assertIn("payment.payment_period", payload["quotes_not_found"])
        self.assertIn("renewal-notice.renewal_notice.notice_days", payload["numbers_dropped"])

    def test_the_core_review_stands_without_the_later_readings(self):
        run = self.run_dir("msa")
        for k, _r, _w in rc.RUBRICS["services"][rc.CORE_RUBRICS:]:
            os.remove(os.path.join(run, "out", k + ".json"))
        payload, code = rc.build_review(run)
        self.assertEqual(code, 0)
        self.assertEqual(len(payload["not_read"]), len(rc.RUBRICS["services"]) - rc.CORE_RUBRICS)
        self.assertEqual({x["group"] for x in payload["findings"]}, {"categories", "terms", "clauses", "data"})

    def test_every_flag_obeys_the_interval_rule(self):
        payload, _ = rc.build_review(self.run_dir("msa"))
        for f in payload["findings"]:
            m = f["market"]
            if f["status"] == "unusual-to-have":
                self.assertLess(m["wilson95"][1], rc.RARE_LINE, f["field"])
            if f["status"] == "unusual-to-lack":
                self.assertGreaterEqual(m["wilson95"][0], rc.STANDARD_LINE, f["field"])
            if f["section"] == "off_market":
                self.assertEqual(m["gate"], "OK")
                self.assertNotEqual(f.get("confidence"), "low")

    def test_gated_figures_are_absent_not_flagged(self):
        payload, _ = rc.build_review(self.run_dir("msa"))
        f = self.by_field(payload)["limitation_period.months"]     # parsed n=17 in the index
        self.assertEqual((f["status"], f["section"]), ("no-figure", "not_assessed"))
        for k in ("p25", "p50", "p75", "n_parsed"):
            self.assertNotIn(k, f["market"])

    def test_a_quote_not_in_the_text_is_not_counted(self):
        run = self.run_dir("msa")
        self.edit(run, "categories", lambda r: r["fields"]["source_code_escrow"].update(
            quote="Provider shall place the source code in escrow with a neutral third party agent."))
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)["source_code_escrow"]
        self.assertEqual((f["status"], f["section"]), ("unverified", "not_assessed"))
        self.assertIn("categories.source_code_escrow", payload["quotes_not_found"])

    def test_a_number_not_in_its_quote_is_dropped(self):
        run = self.run_dir("msa")
        self.edit(run, "clauses", lambda r: r["termination_for_breach"].update(cure_days=45))
        payload, _ = rc.build_review(run)
        self.assertIn("clauses.termination_for_breach.cure_days", payload["numbers_dropped"])
        self.assertNotIn("termination_for_breach.cure_days", self.by_field(payload))

    def test_a_failed_reader_never_flags(self):
        payload, _ = rc.build_review(self.run_dir("msa"))
        f = self.by_field(payload)["most_favored_nation"]           # present; 5.5% in CUAD
        self.assertEqual((f["status"], f["section"]), ("unusual-to-have", "low_confidence"))
        self.assertEqual(f["market"]["position"], "cuad-most-favored-nation")

    def test_absence_is_screened(self):
        payload, _ = rc.build_review(self.run_dir("msa"))
        hits = self.by_field(payload)["termination_for_insolvency"]["absence_screen"]
        self.assertIn("insolvent", hits[0]["text"])

    def test_other_services_reads_technology_only_terms_as_context(self):
        run = self.run_dir("msa")
        self.edit(run, "categories", lambda r: r.update(agreement_type="other-services"))
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        self.assertEqual(f["anti_assignment"]["market"]["stratum"], "other-services")
        self.assertEqual(f["cap.period_months"]["section"], "context")
        self.assertFalse([x for x in payload["findings"]
                          if x["section"] == "off_market" and x["market"]["corpus_id"] == "edgar-ex10-tech-terms-2022"])

    def test_outside_the_lenses_is_exit_3(self):
        run = self.run_dir("msa")
        self.edit(run, "categories", lambda r: r.update(agreement_type="not-commercial"))
        code, out, _ = cli("review", "--run", run)
        self.assertEqual(code, 3)
        self.assertIn("OUTSIDE THE LENSES", out)
        self.assertNotIn("%", out)

    def test_an_order_form_flags_no_absence(self):
        run = self.run_dir("msa")
        self.edit(run, "categories", lambda r: r.update(scope="order-or-sow-only"))
        payload, _ = rc.build_review(run)
        self.assertFalse([f for f in payload["findings"]
                          if f["section"] == "off_market" and f["status"] == "unusual-to-lack"])

    def test_a_rubric_left_unread_is_reported(self):
        run = self.run_dir("msa")
        os.remove(os.path.join(run, "out", "terms.json"))
        payload, code = rc.build_review(run)
        self.assertEqual(code, 0)
        self.assertEqual([r["key"] for r in payload["not_read"]], ["terms"])
        self.assertNotIn("cap", self.by_field(payload))

    def test_the_type_rubric_comes_first(self):
        # without it the lens check cannot run and no stratum can be chosen: nothing is compared
        run = self.run_dir("msa")
        os.remove(os.path.join(run, "out", "categories.json"))
        payload, code = rc.build_review(run)
        self.assertEqual((code, payload["gate"]), (2, "TYPE_NOT_READ"))
        self.assertNotIn("findings", payload)
        code, out, _ = cli("review", "--run", run)
        self.assertEqual(code, 2)
        self.assertNotIn("%", out)
        payload, code = rc.build_review(run, force=True)
        self.assertEqual(code, 0)
        self.assertTrue(any(w.startswith("FORCED") for w in payload["warnings"]))

    def test_the_type_rubric_alone_settles_the_lens_check(self):
        # read first, it stops an out-of-lens document before the other four rubrics are read
        run = self.run_dir("msa")
        for f in os.listdir(os.path.join(run, "out")):
            if f != "categories.json":
                os.remove(os.path.join(run, "out", f))
        self.assertEqual(rc.build_review(run)[1], 0)
        self.edit(run, "categories", lambda r: r.update(agreement_type="goods-licence-other-commercial"))
        self.assertEqual(rc.build_review(run)[1], 3)
        with open(os.path.join(run, "READ.md")) as fh:
            self.assertIn("READ THE FIRST ROW FIRST", fh.read())

    def test_markdown_carries_every_caveat_the_text_does(self):
        run = self.run_dir("msa")
        os.remove(os.path.join(run, "out", "data-return.json"))
        self.edit(run, "clauses", lambda r: r["limitation_period"].update(months=18))
        _, text, _ = cli("review", "--run", run)
        _, md, _ = cli("review", "--run", run, "--md")
        for needle in ("becomes insolvent or ceases to support",        # the keyword screen of an absence
                       "'absent' has no quote behind it",
                       "not read: references/ex10-data-return-rubric.md",
                       "numbers dropped (not found in their quote): clauses.limitation_period",
                       "does not arise in this contract", "the index has no figure to give",
                       "failed the reader's check"):
            self.assertIn(needle, text)
            self.assertIn(needle.lower(), md.lower())
        self.assertNotIn("|---", md)          # lists, not a wide table

    def test_brief_shortens_only_what_flags_nothing(self):
        run = self.run_dir("msa")
        full, code = rc.build_review(run)
        for flag in ((), ("--md",)):
            _, long, _ = cli("review", "--run", run, *flag)
            code, short, err = cli("review", "--run", run, "--brief", *flag)
            self.assertEqual(code, 0, err)
            self.assertLess(len(short), len(long) / 2)
            ids = cli("review", "--run", run, "--brief", "--ids", *flag)[1]
            for f in full["findings"]:
                if f["section"] == "off_market":
                    self.assertIn(f["label"], short)
                    self.assertNotIn(f["position"], short)     # the index's ids are asked for, not default
                    self.assertIn(f["position"], ids)
            self.assertIn("would otherwise be flagged: Most Favored Nation", short)
            self.assertIn("no figure to give", short)
            self.assertIn("no quote behind it", short)
            self.assertIn("NOT LEGAL ADVICE", short)
            self.assertNotIn("Audit rights", short)       # an in-line term: counted, not listed

    def test_the_contract_is_set_beside_vendors_published_terms(self):
        payload, code = rc.build_review(self.run_dir("msa"))
        self.assertEqual(code, 0)
        f = self.by_field(payload)
        mine = [x for x in payload["findings"] if x["group"] == "vendor-paper"]
        self.assertTrue(mine)
        for x in mine:
            # every figure is the vendor corpus's, and every finding says which lens it is
            self.assertEqual(IX["positions"][x["position"]]["corpus"], "vendor-terms-v1", x["field"])
            self.assertEqual(x["lens"], "vendor-paper")
            self.assertTrue(any("opening paper" in n for n in x["notes"]), x["field"])
        self.assertIn("opening paper", payload["second_lens"])
        # read against the document's own segment where that slice clears the gate
        self.assertEqual(f["vendor-paper.unilateral_amendment"]["market"]["stratum"], "segment-enterprise")
        self.assertEqual(f["vendor-paper.renewal_notice_days"]["contract"]["value"], 60)
        self.assertEqual(f["vendor-paper.governing_law"]["contract"]["call"], "New York")
        self.assertEqual(f["vendor-paper.output_ownership"]["status"], "not-applicable")
        _, out, _ = cli("review", "--run", self.run_dir("msa"), "--md", "--brief")
        self.assertIn("Second lens", out)

    def test_a_vendor_paper_quote_or_number_not_in_the_text_is_not_counted(self):
        run = self.run_dir("msa")

        def spoil(r):
            r["fields"]["arbitration"] = {"status": "present", "quote": "Any dispute shall be finally settled by binding arbitration."}
            r["renewal_notice_days"] = 45
            r["governing_law"] = "Delaware"
        self.edit(run, "vendor-paper", spoil)
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        self.assertEqual(f["vendor-paper.arbitration"]["status"], "unverified")
        self.assertNotIn("favours", f["vendor-paper.arbitration"])
        self.assertIn("vendor-paper.arbitration", payload["quotes_not_found"])
        self.assertIn("vendor-paper.renewal_notice_days", payload["numbers_dropped"])
        self.assertNotIn("vendor-paper.renewal_notice_days", f)
        self.assertNotIn("vendor-paper.governing_law", f)

    def test_whose_side_a_term_is_on_is_read_from_its_direction(self):
        run = self.run_dir("msa")
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        # the fixture's cap and indemnities run both ways: no side is taken
        self.assertEqual(f["cap.protects"]["contract"]["call"], "mutual")
        self.assertNotIn("favours", f["cap.protects"])
        self.assertNotIn("favours", f["indemnity_direction"])
        # a customer-side term present, and a customer-side term absent
        self.assertEqual(f["vendor-paper.customer_tfc"]["favours"]["party"], "customer")
        self.assertEqual(f["vendor-paper.dpa_available"]["favours"]["party"], "supplier")
        self.edit(run, "terms", lambda r: (r["cap"].update(protects="supplier"),
                                           r.update(supplier_ip_indemnity={"present": False})))
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        self.assertEqual(f["cap.protects"]["contract"]["call"], "supplier-only")
        self.assertEqual(f["cap.protects"]["favours"]["party"], "supplier")
        self.assertEqual(f["cap.protects"]["position"], "edgar-tech-cap-protects")
        self.assertEqual(f["indemnity_direction"]["contract"]["call"], "customer-only")
        self.assertEqual(f["indemnity_direction"]["favours"]["party"], "supplier")
        self.assertEqual(payload["one_sided"]["supplier"],
                         sum(1 for x in payload["findings"] if (x.get("favours") or {}).get("party") == "supplier"
                             and x["section"] != "not_assessed"))
        for flag in ((), ("--md",), ("--brief",)):
            out = cli("review", "--run", run, *flag)[1]
            self.assertIn("not a measurement", out)
            self.assertRegex(out, "(?i)favours the supplier")
            self.assertIn("Whose liability the cap limits", out)

    def test_text_and_markdown_carry_the_disclaimer(self):
        run = self.run_dir("msa")
        for flag in ((), ("--md",)):
            code, out, err = cli("review", "--run", run, *flag)
            self.assertEqual(code, 0, err)
            self.assertIn("NOT LEGAL ADVICE", out)
            self.assertIn("nternal calibration only", out.replace("INTERNAL CALIBRATION ONLY", "internal calibration only"))


class TestNda(ReviewCase):
    def test_general_lens_keeps_deal_figures_as_context(self):
        payload, code = rc.build_review(self.run_dir("nda"))
        self.assertEqual(code, 0)
        f = self.by_field(payload)
        self.assertEqual(f["nda-8"]["status"], "unusual-to-lack")
        self.assertEqual(f["nda-8"]["market"]["corpus_id"], "contractnli-v1")
        self.assertEqual(f["term.months"]["section"], "context")
        for x in payload["findings"]:
            if x["section"] == "off_market":
                self.assertEqual(x["market"]["corpus_id"], "contractnli-v1")

    def test_deal_lens_flags_deal_terms(self):
        payload, _ = rc.build_review(self.run_dir("nda"), nda_lens="m-and-a")
        f = self.by_field(payload)
        self.assertEqual((f["term.months"]["status"], f["term.months"]["section"]), ("outside-band", "off_market"))
        self.assertEqual(f["nda-8"]["market"]["position"], "edgar-nda-8")
        self.assertEqual(f["nda-8"]["market"]["stratum"], "mutual")

    def test_the_lens_follows_the_reading_unless_asked(self):
        run = self.run_dir("nda")
        payload, _ = rc.build_review(run)
        self.assertEqual(payload["nda_lens"]["lens"], "general")
        self.assertIn("--nda-lens m-and-a", payload["nda_lens"]["why"])
        # a verified standstill is a term of an NDA signed ahead of an acquisition
        still = ("For a period of twelve (12) months neither party shall acquire any securities of the "
                 "other party or propose any merger or tender offer without the other party's consent.")
        with open(os.path.join(run, "docs", "contract.txt"), "a") as fh:
            fh.write(still + "\n")
        self.edit(run, "nda", lambda r: r.update(standstill={"present": True, "quote": still, "months": 12}))
        payload, _ = rc.build_review(run)
        self.assertEqual(payload["nda_lens"]["lens"], "m-and-a")
        self.assertIn("standstill", payload["nda_lens"]["why"])
        self.assertEqual(self.by_field(payload)["term.months"]["section"], "off_market")
        code, out, _ = cli("review", "--run", run, "--md", "--brief")
        self.assertIn("the reading found a standstill", out)
        # asked for, the general lens wins; a standstill whose quote is not in the text decides nothing
        self.assertEqual(rc.build_review(run, nda_lens="general")[0]["nda_lens"]["lens"], "general")
        self.edit(run, "nda", lambda r: r["standstill"].update(quote="neither party shall bid for the other"))
        self.assertEqual(rc.build_review(run)[0]["nda_lens"]["lens"], "general")

    def test_the_report_is_in_plain_words_and_says_where(self):
        run = self.run_dir("nda")
        payload, _ = rc.build_review(run)
        f = self.by_field(payload)
        self.assertEqual(f["nda-11"]["contract"]["call"], "Entailment")          # the payload keeps the label
        self.assertEqual(f["nda-11"]["contract"]["clause"], "4 (No Reverse Engineering)")
        for flag in ((), ("--md",)):
            out = cli("review", "--run", run, *flag)[1]
            for raw in ("Entailment", "NotMentioned", "Contradiction", "deal-nda", "nda-11", "expert-annotated"):
                self.assertNotIn(raw, out.replace("ContractNLI: 607 NDAs, expert-annotated", ""))
            self.assertIn("says so", out)
            self.assertIn("[clause 4 (No Reverse Engineering), line 7]", out)
            self.assertIn("labelled by experts", out)
        msa = cli("review", "--run", self.run_dir("msa"))[1]
        self.assertIn("SCREEN    clause 6.1 (Source Code Escrow), line 24:", msa)
        self.assertIn("Liability cap basis: fees lookback", msa)
        self.assertIn("slice: technology; read by a model", msa)

    def test_nine_statements_are_low_confidence(self):
        payload, _ = rc.build_review(self.run_dir("nda"))
        low = {f["field"] for f in payload["findings"] if f.get("confidence") == "low"}
        with open(os.path.join(ROOT, "data", "nda-reader-audit.json")) as fh:
            self.assertEqual(low, set(json.load(fh)["failed"]))

    def test_an_individuals_nda_is_outside(self):
        run = self.run_dir("nda")
        self.edit(run, "nda", lambda r: r.update(document_type="employee-or-individual"))
        self.assertEqual(rc.build_review(run)[1], 3)


if __name__ == "__main__":
    unittest.main()
