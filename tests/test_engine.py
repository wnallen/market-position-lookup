# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Invariants the skill's hard rules depend on. Run: python3 -m unittest discover tests"""
import copy
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_workbench as bw  # noqa: E402
import query_market as qm  # noqa: E402

Q = [sys.executable, os.path.join(ROOT, "scripts", "query_market.py")]
IX = qm.load_index(qm.DEFAULT_INDEX)
FIGURE_KEYS = {"stats", "prevalence", "wilson95", "p25", "p50", "p75", "counts", "modal",
               "negotiation_band", "postures", "base_rate"}


def run(*args):
    r = subprocess.run(Q + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


def with_driver(page, driver):
    """A copy of the shipped page with a test driver appended. The page's policy runs the page's
    own script only, so the copy's policy is told of the driver's too; the page's script still
    runs under its own hash, as shipped."""
    body = re.search(r"<script>(.*?)</script>", driver, re.S).group(1)
    allowed = page.replace("script-src ", "script-src " + bw.script_hash(body) + " ", 1)
    assert allowed != page, "the shipped page carries no script-src to add the driver to"
    return allowed + driver


# Appended to a copy of the shipped page. The page script is a closure, so the driver works the
# page as a reader would: by the address fragment and by pressing its controls. Chrome ignores
# fragment changes past about 200 in ten seconds, so the steps are split across several runs
# (PART of PARTS) and every step confirms that its navigation took.
SMOKE_STEPS_PER_RUN = 120
SMOKE_DRIVER = """
<script>
(function () {
  var PART = __PART__, PARTS = __PARTS__;
  var errs = [], fails = [], presses = 0, added = 0;
  window.addEventListener("error", function (e) { errs.push(e.message); });
  var pane = document.getElementById("pane");
  var data = JSON.parse(document.getElementById("mpl-data").textContent);
  function go(hash) {
    location.hash = hash;
    if (decodeURIComponent(location.hash) !== "#" + hash) fails.push(hash + ": navigation ignored by the browser");
    window.dispatchEvent(new Event("hashchange"));
  }
  function check(what) {
    if (errs.length || pane.textContent.length < 40) fails.push(what + ": " + (errs[0] || "empty pane"));
    errs = [];
  }
  function pressAll(what) {
    var n = pane.querySelectorAll(".seg button").length, i, b;
    for (i = 0; i < n; i++) {
      b = pane.querySelectorAll(".seg button")[i];
      if (b) { b.click(); presses++; check(what + " / " + b.textContent); }
    }
  }
  var agr = data.agreements || [], steps = [];
  data.positions.forEach(function (p) { steps.push(["pos", p.id]); });
  (data.topics || []).forEach(function (t) { steps.push(["view", "t/" + t.id]); });
  agr.forEach(function (a) { steps.push(["view", "a/" + a.id]); });
  (data.vendors || []).forEach(function (v) { steps.push(["view", "v/" + v.id]); });
  steps.push(["press", "vendors"]);
  steps.push(["press", "vs/" + (data.vendors || []).slice(0, 3).map(function (v) { return v.id; }).join(",")]);
  steps.push(["view", "vs/nothing"]);
  steps.push(["press", "moves"]);
  steps.push(["press", "intake"]);
  steps.push(["view", "browse"]);
  if ((data.topics || []).length) steps.push(["view", "topics"]);
  steps.push(["press", "agreements"]);
  steps.push(["press", "compare/" + agr.slice(0, 3).map(function (a) { return a.id; }).join(",")]);
  steps.push(["view", "compare/nothing"]);
  steps.forEach(function (st, i) {
    if (i % PARTS !== PART) return;
    go(st[1]); check(st[1]);
    if (st[0] !== "view") pressAll(st[1]);
    if (st[0] !== "pos") return;
    var r = pane.querySelector(".rung"), b = pane.querySelector(".actions .btn");
    if (r) { r.click(); check(st[1] + " / ladder rung"); }
    if (b) { b.click(); added++; check(st[1] + " / add to sheet"); }
  });
  go("deal-sheet"); check("deal-sheet");
  var out = document.createElement("pre"); out.id = "smoke";
  out.textContent = JSON.stringify({ steps: steps.length, positions: data.positions.length, presses: presses,
    failures: fails, topics: (data.topics || []).length, agreements: agr.length, added: added,
    sheet_items: pane.querySelectorAll(".item").length, notes: pane.querySelectorAll(".item textarea").length });
  document.body.appendChild(out);
})();
</script>
"""

INTERACT_DRIVER = """
<script>
(function () {
  var errs = [], fails = [];
  window.addEventListener("error", function (e) { errs.push(e.message); });
  var data = JSON.parse(document.getElementById("mpl-data").textContent);
  var $ = function (q) { return document.querySelector(q); }, $$ = function (q) { return document.querySelectorAll(q); };
  function ok(what, cond) { if (!cond) fails.push(what); }
  function hop() { window.dispatchEvent(new Event("hashchange")); }
  function go(hash) { location.hash = hash; hop(); }
  function key(k, el) { (el || document).dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true })); hop(); }
  function type(el, text) { el.value = text; el.dispatchEvent(new Event("input", { bubbles: true })); }
  var q = $("#q");

  /* the ask-bar: results with a figure, and Enter opens the first */
  go(""); q.focus(); type(q, "non-solicit");
  ok("search lists provisions", $$("#pal .pal-i").length > 2 && !$("#pal").hidden);
  ok("a result carries its figure", !!$("#pal .pal-i .r b"));
  key("Enter", q);
  var first = location.hash.slice(1);
  ok("Enter opens a provision", data.positions.some(function (p) { return p.id === first; }) && !!$("#pane h1.title"));
  ok("the results close and the box clears", $("#pal").hidden && !q.value);
  type(q, "zzzz no such clause"); ok("no match says so", /Nothing in the index matches/.test($("#pal").textContent));
  type(q, ""); key("Escape", q);

  /* J walks every provision once, through folded groups; K comes back */
  go("browse"); document.activeElement.blur();
  var seen = {}, n = 0, last = null, i;
  for (i = 0; i < data.positions.length + 5; i++) { key("j"); var h = location.hash.slice(1); if (h === last) break; if (seen[h]) { fails.push("J revisits " + h); break; } seen[h] = 1; last = h; n++; }
  ok("J reaches every provision once (" + n + " of " + data.positions.length + ")", n === data.positions.length);
  var end = location.hash; key("k"); ok("K steps back", location.hash !== end);
  ok("the open row is shown in the map", !!$('#list .row[aria-current="true"]'));

  /* the deal sheet: A, the row mark, and one vendor's paper */
  var before = Number($("#sheet-n").textContent); key("a");
  ok("A adds the open provision", Number($("#sheet-n").textContent) === before + 1);
  ok("its row is marked", !!$('#list .qa[aria-pressed="true"]'));
  key("a"); ok("A again takes it off", Number($("#sheet-n").textContent) === before);
  var qa = $('#list .qa[aria-pressed="false"]'); qa.click();
  ok("a row's + adds it", Number($("#sheet-n").textContent) === before + 1 && qa.getAttribute("aria-pressed") === "true");
  var v = (data.vendors || []).filter(function (x) { return (x.push || []).length; })[0];
  if (v) { go("v/" + v.id); $("#pane .actions .btn.primary").click(); hop();
    ok("a vendor's paper becomes a deal sheet", location.hash === "#deal-sheet" && $$("#pane .item").length === v.push.length && $(".deal input").value === v.name); }

  /* the issues list: a named provision is ticked, a loose match is offered and left off, and a line the
     index cannot answer goes on the sheet in the user's words with no figure */
  go("intake"); type($("#intake-list"), "Limitation of liability\\nAssignment\\nzzzz no such clause\\nGoverning law: New York\\nRenewal notice period / 45 days\\nPerformance warranty");
  var hits = $$("#pane .hit");
  ok("one row per line", hits.length === 6);
  ok("a named provision is ticked", hits[0] && hits[0].querySelector("input").checked);
  ok("a loose match is left off", hits[1] && !!hits[1].querySelector("a") && !hits[1].querySelector("input").checked);
  ok("no match is kept as a point with no figure", hits[2] && !hits[2].querySelector("a") && hits[2].querySelector("input").checked && !hits[2].querySelector("input").disabled);
  ok("the sources are offered", hits[0] && hits[0].querySelectorAll(".seg button").length > 1);
  ok("a line with a formulation after a colon is read", hits[3] && hits[3].querySelector("input").checked && /New York/.test(hits[3].textContent.replace("Governing law: New York", "")));
  ok("a line with a number is read", hits[4] && hits[4].querySelector("input").checked && /45 days/.test(hits[4].textContent.replace("Renewal notice period / 45 days", "")));
  ok("a known gap is kept as a point with no figure", hits[5] && /Known gap/.test(hits[5].textContent) && hits[5].querySelector("input").checked);
  $("#pane .intake .btn.primary").nextSibling.click(); hop();   /* onto a new deal sheet */
  var cards = $$("#pane .item"), holes = $$("#pane .item .hole-t");
  ok("the sheet holds the ticked lines and the two with no figure", cards.length === 5 && holes.length === 2);
  ok("no figure is shown beside a point the index cannot answer", Array.prototype.every.call(holes, function (e) { return !/[0-9]%/.test(e.closest(".item").textContent); }));
  ok("the number went with its line", Array.prototype.some.call($$("#pane input.v"), function (i) { return i.value === "45 days"; }));
  /* clearing a sheet can be undone */
  var clear = Array.prototype.filter.call($$("#pane .actions .btn"), function (x) { return x.textContent === "Clear sheet"; })[0];
  clear.click(); ok("the sheet clears", $$("#pane .item").length === 0);
  $(".toast button").click(); ok("and comes back with Undo", $$("#pane .item").length === 5);

  /* the issues list reads sentences, takes a figure to the magnitude it belongs to, splits a line that holds several
     points, and starts each row on the side the user's seat ordinarily takes */
  var seat = function (t) { Array.prototype.filter.call($$("#pane .controls button"), function (x) { return x.textContent === t; })[0].click(); };
  var pressed = function (row, label) { var g = Array.prototype.filter.call(row.querySelectorAll(".rowpick"), function (x) { return x.getAttribute("aria-label") === label; })[0];
    return g && g.querySelector("[aria-pressed=true]") ? g.querySelector("[aria-pressed=true]").textContent : ""; };
  go("intake"); seat("I'm the customer");
  type($("#intake-list"), "Vendor can suspend service without notice\\nNo termination for convenience for customer\\nAuto-renewal / 90 days notice\\nVendor caps liability at fees paid in prior 6 months\\nSLA 99.5% uptime, credits sole remedy\\nBreach notification 72 hours - we want 48 hours");
  hits = $$("#pane .hit");
  ok("a line holding two points is two rows", hits.length === 7);
  ok("a sentence names its provision", hits[0] && hits[0].querySelector("input").checked && /suspend/i.test(hits[0].querySelector("a").textContent));
  ok("a vendor-side term starts as resisted from the customer's seat", hits[0] && pressed(hits[0], "Your side") === "Resisting");
  ok("a customer-side term starts as proposed from the customer's seat", hits[1] && hits[1].querySelector("input").checked && pressed(hits[1], "Your side") === "Proposing");
  ok("a figure takes the line to the magnitude", hits[2] && /notice/i.test(hits[2].querySelector("a").textContent) && /Ours, 90 days/.test(hits[2].textContent));
  ok("a line that opens with the other side gives their figure", hits[3] && /lookback|fee period/i.test(hits[3].querySelector("a").textContent) && /Theirs, 6 months/.test(hits[3].textContent) && pressed(hits[3], "The number is") === "Theirs");
  ok("a percentage is read", hits[4] && /Ours, 99\\.5/.test(hits[4].textContent));
  ok("our ask and their figure are told apart", hits[6] && /Ours, 48 hours; Theirs, 72 hours/.test(hits[6].textContent));
  seat("I'm the supplier"); hits = $$("#pane .hit");
  ok("the supplier's seat turns the sides round", hits[0] && pressed(hits[0], "Your side") === "Proposing" && pressed(hits[1], "Your side") === "Resisting");
  Array.prototype.filter.call(hits[0].querySelectorAll(".rowpick button"), function (x) { return x.textContent === "Resisting"; })[0].click(); hits = $$("#pane .hit");
  ok("a row's side can be set by hand", pressed(hits[0], "Your side") === "Resisting");
  Array.prototype.filter.call($$("#pane .controls .ctl"), function (c) { return /seat/.test(c.textContent); })[0].querySelector("button").click();   /* seat: not set */

  /* a formulation is matched by whole words: "NY" is New York, not the end of Germany */
  if (data.positions.some(function (p) { return p.id === "vendor-governing-law"; })) {
    go("vendor-governing-law"); type($("#pane .tester input"), "NY");
    ok("NY reads as New York", /New York/.test($("#pane .tester .out").textContent) && !/Germany/.test($("#pane .tester .out").textContent));
  }
  /* an address that names nothing, or a property every object has, opens the overview and says so */
  ["constructor", "a/constructor", "t/toString", "v/__proto__"].forEach(function (bad) {
    go(bad); ok("#" + bad + " opens the overview", !!$("#pane h1") && /No page at/.test(($(".toast") || {}).textContent || "")); });
  ok("a bad address is not remembered", !/constructor|toString|__proto__/.test(localStorage.getItem("mpl-prefs-v1") || ""));
  go("deal-sheet"); ok("each page has its own title", /^Deal sheet/.test(document.title));
  /* a misspelt search is put right, and says so */
  type($("#q"), "indemnifcation"); ok("a misspelling still finds the provision", /Showing/.test($("#pal").textContent) && $$("#pal .pal-i").length > 0);
  type($("#q"), ""); go("");

  /* what is remembered can be forgotten */
  ok("opened pages are remembered", /recent":\\["/.test(localStorage.getItem("mpl-prefs-v1") || ""));
  $("#forget").click(); ok("and forgotten", /recent":\\[\\]/.test(localStorage.getItem("mpl-prefs-v1") || ""));
  key("?"); ok("? lists the keys", !!$("#help")); key("Escape"); ok("Escape closes it", !$("#help"));
  $("#theme-btn").click(); ok("the theme switches", !!document.documentElement.getAttribute("data-theme"));

  var out = document.createElement("pre"); out.id = "interact";
  out.textContent = JSON.stringify({ failures: fails, errors: errs, walked: n });
  document.body.appendChild(out);
})();
</script>
"""



class Gates(unittest.TestCase):
    def test_gated_payloads_carry_no_figures(self):
        gated = 0
        for pid, p in IX["positions"].items():
            for stratum in p["strata"]:
                d, rc = qm.build_query_payload(IX, pid, p, stratum)
                if d["gate"] != "OK":
                    gated += 1
                    self.assertEqual(rc, 4)
                    self.assertFalse(FIGURE_KEYS & set(d), f"{pid}/{stratum} leaks a figure")
                    # a gated payload may name the vendors that carry the term, as anecdote,
                    # but never the absent or unclear ones: no denominator, so no share
                    self.assertNotIn("vendor_quotes", d, f"{pid}/{stratum}")
                    self.assertNotIn("stats", d, f"{pid}/{stratum}")
                    for g in (d.get("named_cases") or {}).get("groups", []):
                        self.assertNotIn(g["label"], qm.VENDOR_NO_QUOTE, f"{pid}/{stratum}")
        self.assertGreater(gated, 0)

    def test_workbench_gated_strata_carry_no_figures(self):
        with open(qm.DEFAULT_INDEX, "rb") as f:
            data = bw.build_data(IX, f.read())
        for p in data["positions"]:
            for name, s in p["strata"].items():
                if s["gate"] != "OK":
                    self.assertLessEqual(set(s), {"gate", "note", "n", "n_parsed", "named_cases"},
                                         f"{p['id']}/{name}")
            if not any(s["gate"] == "OK" for s in p["strata"].values()):
                self.assertNotIn("exemplars", p)

    def test_band_edge_and_conservative_framing(self):
        self.assertIsNone(qm.band_edge_of([0.30, 0.50]))
        self.assertEqual(qm.band_edge_of([0.55, 0.65])["lower_band"], "common-not-universal")
        # point estimate says 'standard', interval reaches below 60%: the asker frames down,
        # the resister frames up
        self.assertEqual(qm.conservative_band(0.62, [0.55, 0.69], "ask"), "common-not-universal")
        self.assertEqual(qm.conservative_band(0.58, [0.52, 0.64], "resist"), "standard-ask")
        self.assertEqual(qm.posture_block(0.62, [0.55, 0.69], 0, "ask")["leverage"], "contested")

    def test_read_agrees_with_the_wording(self):
        """The read never licenses a word that the AVOID line of the same output forbids."""
        steps = 0
        for pid, p in IX["positions"].items():
            if p["kind"] not in ("presence", "presence-nli"):
                continue
            for sn in p["strata"]:
                q, _ = qm.build_query_payload(IX, pid, p, sn)
                if "postures" not in q:
                    continue
                self.assertEqual(q["negotiation_read"], q["postures"]["ask"]["read"], f"{pid}/{sn}")
                for posture, pb in q["postures"].items():
                    where = f"{pid}/{sn}/{posture}"
                    steps += pb["framing_band"] != q["negotiation_band"]
                    if posture == "ask":
                        self.assertEqual("May honestly be described" in pb["read"],
                                         pb["framing_band"] == "standard-ask", where)
                    else:
                        self.assertEqual("STRONG GROUND" in pb["read"],
                                         pb["framing_band"] == "genuine-ask", where)
                        if pb["framing_band"] == "standard-ask":   # SAY concedes it is commonly included
                            self.assertNotIn("is not supported", pb["read"], where)
                        else:
                            self.assertNotIn("may honestly call it", pb["read"], where)
        self.assertGreater(steps, 0)       # the index holds figures at a band edge
        # the contradiction clause survives the step
        self.assertIn("OPPOSITE", qm.framed_read(0.62, [0.55, 0.69], 0.2, "ask"))
        self.assertNotIn("OPPOSITE", qm.framed_read(0.62, [0.55, 0.69], 0, "ask"))

    def test_counterparty_framing_has_no_figures(self):
        for f in qm.FRAMING.values():
            self.assertIsNone(re.search(r"\d|%|CUAD|MAUD|ContractNLI|corpus|Wilson", f["say"]), f["say"])


class Cli(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(run("query", "nda-18")[0], 0)
        self.assertEqual(run("query", "zzz unindexed widget")[0], 2)
        self.assertEqual(run("query", "non-solicit")[0], 3)
        # every vendor position clears the gate on the whole corpus since v0.27.0; a thin slice still gates
        self.assertEqual(run("query", "vendor-sla-credits-sole-remedy")[0], 0)
        self.assertEqual(run("query", "vendor-sla-credits-sole-remedy", "--stratum", "segment-prosumer")[0], 4)

    def _edited(self, tmp, edit):
        import copy
        import yaml
        ix = copy.deepcopy(IX)
        edit(ix["positions"])
        path = os.path.join(tmp, "edited.yaml")
        with open(path, "w") as f:
            yaml.safe_dump(ix, f, sort_keys=False)
        return path

    def test_validate_rejects_a_figure_its_counts_do_not_give(self):
        """The engine prints the stored figure beside the counts, so validate must not pass
        an index where the two disagree: 28 of 510 stored as 91% read STANDARD ASK."""
        def prevalence(P):
            P["cuad-most-favored-nation"]["strata"]["all"]["prevalence"] = 0.91

        def interval(P):
            P["cuad-most-favored-nation"]["strata"]["all"]["wilson95"] = [0.88, 0.93]

        def addressed(P):
            P["nda-18"]["strata"]["sec-filed"]["prevalence_addressed"] = 0.9

        def text_figure(P):
            P["cuad-cap-on-liability"]["strata"]["all"]["prevalence"] = "0.5392"
        self.assertEqual(run("validate")[0], 0)
        with tempfile.TemporaryDirectory() as tmp:
            for edit, where in ((prevalence, "cuad-most-favored-nation/all"),
                                (interval, "cuad-most-favored-nation/all"),
                                (addressed, "nda-18/sec-filed"),
                                (text_figure, "cuad-cap-on-liability/all")):
                rc, out = run("validate", "--index", self._edited(tmp, edit))
                self.assertEqual(rc, 1, edit.__name__)
                self.assertIn("VALIDATION FAILED", out)
                self.assertIn(where, out)

    def test_malformed_index_is_named_not_a_traceback(self):
        def no_strata(P):
            del P["nda-18"]["strata"]

        def odd_kind(P):
            P["nda-18"]["kind"] = "weird"

        def not_a_mapping(P):
            P["nda-18"] = "hello"

        def text_figure(P):
            P["nda-18"]["strata"]["all"]["prevalence_entailed"] = "0.2"
        with tempfile.TemporaryDirectory() as tmp:
            for edit in (no_strata, odd_kind, not_a_mapping, text_figure):
                path = self._edited(tmp, edit)
                for cmd in (["validate"], ["query", "nda-18"], ["list"]):
                    r = subprocess.run(Q + cmd + ["--index", path], capture_output=True, text=True)
                    tag = f"{edit.__name__} {cmd[0]}"
                    self.assertNotIn("Traceback", r.stderr, tag)
                    if cmd[0] == "validate":
                        self.assertEqual(r.returncode, 1, tag)
                    if r.returncode == 1 and cmd[0] != "validate":
                        self.assertIn("MALFORMED INDEX", r.stderr, tag)

    def test_a_closed_pipe_ends_quietly(self):
        p = subprocess.Popen(Q + ["query", "a"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        p.stdout.readline()
        p.stdout.close()
        err = p.stderr.read()
        p.stderr.close()
        p.wait()
        self.assertNotIn("Traceback", err)
        self.assertNotIn("BrokenPipe", err)

    def test_skill_description_fits_the_limit(self):
        import yaml
        with open(os.path.join(ROOT, "SKILL.md")) as f:
            front = yaml.safe_load(f.read().split("---")[1])
        self.assertLessEqual(len(front["description"]), 1024)

    def test_exact_description_and_word_order(self):
        # the exact description is CUAD's title, but the signed-agreement lens measures the same
        # provision and is listed with it (LENSES, exit 0): one corpus's label does not hide
        # the others. A deal-sheet row still starts from the named position.
        for term, pids in (("non-compete", ("cuad-non-compete", "edgar-ex10-non-compete")),
                           ("audit rights", ("cuad-audit-rights", "edgar-ex10-audit-rights"))):
            rc, out = run("query", term)
            self.assertEqual(rc, 0, term)
            self.assertTrue(out.startswith("LENSES"), term)
            for pid in pids:
                self.assertIn(pid, out, term)
        self.assertEqual(qm.resolve(IX, "audit rights", lenses=False), ["cuad-audit-rights"])
        # reordered words fall back to a search that lists every lens on the concept for a choice
        rc, out = run("query", "rights audit")
        self.assertEqual(rc, 3)
        self.assertIn("cuad-audit-rights", out)
        self.assertIn("edgar-ex10-audit-rights", out)

    def test_a_lens_that_makes_a_different_call_is_named_up_front(self):
        """A sibling lens in another framing band is named beside the figure, in the payload,
        in the brief and in the page's data, and only where both sides clear the gate."""
        rc, out = run("query", "cuad-audit-rights")
        self.assertEqual(rc, 0)
        lines = out.splitlines()
        div = [i for i, ln in enumerate(lines) if ln.startswith("LENS DIVERGENCE")]
        self.assertEqual(len(div), 1)
        self.assertIn("edgar-ex10-audit-rights", lines[div[0]])
        self.assertLess(div[0], next(i for i, ln in enumerate(lines)
                                     if ln.startswith("NEGOTIATION READ")))
        # the same band on both lenses is not a divergence
        self.assertNotIn("LENS DIVERGENCE", run("query", "cuad-non-compete")[1])
        self.assertIn("another lens makes a different call",
                      run("brief", "--ask", "termination for convenience")[1])
        # a figure that defers to one closer-fit lens is read from that lens, and the row says so
        brief = run("brief", "--ask", "audit rights")[1]
        self.assertIn("(edgar-ex10-audit-rights,", brief)
        self.assertIn("read from the closer-fit lens", brief)
        floor = {pid for pid, p in IX["positions"].items() if qm.is_floor(IX, p)}
        fired = 0
        for pid, p in IX["positions"].items():
            for stratum, s in p["strata"].items():
                d, _rc = qm.build_query_payload(IX, pid, p, stratum)
                ld = d.get("lens_divergence", [])
                if d["gate"] != "OK" or pid in floor:
                    self.assertEqual(ld, [], f"{pid}/{stratum}")
                for x in ld:
                    fired += 1
                    self.assertIn(x["position"], qm.concept_siblings(IX, pid))
                    self.assertNotIn(x["position"], floor)
                    self.assertEqual(qm.sibling_summary(IX, x["position"])["gate"], "OK")
                    self.assertNotEqual(x["this_lens"], x["other_lens"])
        self.assertGreater(fired, 0)
        with open(qm.DEFAULT_INDEX, "rb") as f:
            data = bw.build_data(IX, f.read())
        page = {p["id"]: p for p in data["positions"]}
        self.assertEqual(page["cuad-audit-rights"]["strata"]["all"]["lens_divergence"][0]["position"],
                         "edgar-ex10-audit-rights")

    def test_the_2022_lenses_are_reachable_by_their_twins_vocabulary(self):
        """Every 2022-onward EDGAR position has retrieval vocabulary, and a phrasing that
        finds the older twin lists the newer lens beside it."""
        al = qm.load_aliases()
        for pid in IX["positions"]:
            if pid.startswith("edgar-"):
                self.assertTrue(al.get(pid), f"{pid} has no alias")
        # exit 3 where the candidates are different positions, 0 where they are all lenses on
        # one provision (gate LENSES)
        for term, want, code in (("limitation of liability", "edgar-ex10-cap-on-liability", 3),
                                 ("right to audit", "edgar-ex10-audit-rights", 3),
                                 ("reverse engineering", "edgar-nda-11", 0),
                                 ("pandemic carveout", "edgar-ma-mae-pandemic-carveout", 3)):
            rc, out = run("query", term)
            self.assertEqual(rc, code, term)
            self.assertIn(want, out, term)
        # the British spelling reaches CUAD's position, now beside its 2022-onward twin
        mfn = run("query", "most favoured nation")[1]
        self.assertIn("cuad-most-favored-nation", mfn)
        self.assertIn("edgar-ld-most-favored-nation", mfn)
        self.assertIn("POSITION  cuad-most-favored-nation", run("query", "cuad-most-favored-nation")[1])
        # the page files the negotiated agreements with the other commercial paper, under a
        # tab label short enough to leave the Signed agreements tab on screen
        with open(qm.DEFAULT_INDEX, "rb") as f:
            data = bw.build_data(IX, f.read())
        self.assertEqual(data["corpora"]["edgar-ex10-2022"]["lens"], "Commercial contracts")
        self.assertLessEqual(max(len(c["lens"]) for c in data["corpora"].values()), 24)

    def test_posture(self):
        out = run("query", "cuad-most-favored-nation", "--posture", "resist")[1]
        self.assertIn("LEVERAGE  STRONG", out)
        out = run("query", "cuad-most-favored-nation")[1]
        self.assertIn("LEVERAGE  WEAK", out)

    def test_check(self):
        rc, out = run("check", "cuad-renewal-notice-magnitude", "3 months", "--json")
        d = json.loads(out)
        self.assertEqual((rc, d["value_in_unit"], d["placement"]["zone"]), (0, 90.0, "in-band"))
        self.assertIn("focal", d["placement"])
        d = json.loads(run("check", "cuad-renewal-notice-magnitude", "400", "--json")[1])
        self.assertEqual(d["placement"]["zone"], "above-range")
        rc, out = run("check", "vendor-renewal-notice-magnitude", "30", "--stratum", "segment-prosumer", "--json")
        d = json.loads(out)
        self.assertEqual((rc, d["gate"]), (4, "INSUFFICIENT"))
        self.assertNotIn("placement", d)
        self.assertNotIn("market", d)
        d = json.loads(run("check", "cuad-governing-law", "delaware", "--json")[1])
        self.assertEqual((d["matched_value"], d["rank"]), ("Delaware", 3))

    def test_brief_keeps_holes(self):
        rc, out = run("brief", "--ask", "cuad-anti-assignment", "--resist",
                      "cuad-most-favored-nation", "--ask", "vendor-sla-credits-sole-remedy@segment-prosumer",
                      "--ask", "zzz widget", "--json")
        d = json.loads(out)
        self.assertEqual(rc, 5)
        self.assertEqual(len(d["rows"]), 4)
        self.assertEqual(d["summary"], {"strong": 2, "contested": 0, "weak": 0, "unsupported": 2})
        for r in d["rows"]:
            if r["gate"] != "OK":
                self.assertFalse(FIGURE_KEYS & set(r))
        self.assertEqual(run("brief", "--ask", "cuad-anti-assignment")[0], 0)


class DeferredRead(unittest.TestCase):
    """A position whose label is broader than the question (CUAD's "Cap On Liability" counts
    pure damages exclusions, across every contract type) makes no call while a closer-fit
    lens it names lands in another band: the figure is reported, the wording is not."""
    PID = "cuad-cap-on-liability"

    def payload(self, ix=IX, stratum="all"):
        return qm.build_query_payload(ix, self.PID, ix["positions"][self.PID], stratum)[0]

    def test_no_call_while_the_closer_lenses_disagree(self):
        q = self.payload()
        self.assertEqual(q["read_deferred_to"], ["edgar-ex10-cap-on-liability", "vendor-liability-cap"])
        self.assertEqual(q["negotiation_band"], qm.DEFERRED_BAND)
        self.assertNotIn("band_edge", q)
        self.assertAlmostEqual(q["stats"]["prevalence"], 0.5392)   # the figure itself is untouched
        for posture in ("ask", "resist"):
            pb = q["postures"][posture]
            self.assertEqual((pb["leverage"], pb["framing_band"]), ("none", qm.DEFERRED_BAND))
            self.assertIn("NO CALL FROM THIS LENS", pb["read"])
            self.assertNotRegex(pb["framing"]["say"], r"standard|customary|commonly|unusual")
        rc, out = run("query", self.PID)
        self.assertEqual(rc, 0)
        self.assertIn("READ INSTEAD  edgar-ex10-cap-on-liability", out)
        self.assertIn("LEVERAGE  NO CALL", out)
        self.assertNotIn("do NOT claim it is 'market'", out)
        self.assertNotIn("Common, not universal", out)
        self.assertIn("53.9% (275/510)", out)

    def test_the_label_says_what_is_counted(self):
        self.assertIn("Addresses liability limits", IX["positions"][self.PID]["short_description"])

    def test_a_stratum_in_the_same_band_makes_its_own_call(self):
        q = self.payload(stratum="vintage-pre-2010")
        self.assertNotIn("read_deferred_to", q)
        self.assertEqual(q["negotiation_band"], "standard-ask")

    def test_the_read_returns_when_the_lenses_agree(self):
        ix = copy.deepcopy(IX)
        s = ix["positions"][self.PID]["strata"]["all"]
        s.update(present=459, absent=51, prevalence=0.9, wilson95=[0.871, 0.923])
        q = self.payload(ix)
        self.assertNotIn("read_deferred_to", q)
        self.assertEqual(q["postures"]["ask"]["leverage"], "strong")

    DEFERRING = {
        "cuad-cap-on-liability": ["edgar-ex10-cap-on-liability", "vendor-liability-cap"],
        "cuad-uncapped-liability": ["edgar-tech-cap-carveouts"],
        "cuad-audit-rights": ["edgar-ex10-audit-rights"],
        "cuad-ip-ownership-assignment": ["edgar-ex10-ip-ownership-assignment"],
        "cuad-liquidated-damages": ["edgar-ex10-liquidated-damages"],
        "cuad-no-solicit-of-employees": ["edgar-ex10-no-solicit-of-employees"],
        "cuad-renewal-term": ["edgar-ex10-renewal-term", "vendor-auto-renewal"],
        "maud-mae-covid-reference": ["edgar-ma-mae-covid-reference"],
    }

    def test_which_positions_defer_and_to_what(self):
        """The list is short and curated: a position joins it by naming its closer lenses,
        each on the same concept, and every one named is shown once any of them disagrees."""
        named = {pid: p["read_defers_to"] for pid, p in IX["positions"].items()
                 if p.get("read_defers_to")}
        self.assertEqual(named, self.DEFERRING)
        for pid, closer in named.items():
            p = IX["positions"][pid]
            self.assertEqual(qm.read_deferred_to(IX, pid, p, p["strata"]["all"]), closer, pid)
            self.assertLessEqual(set(closer), set(qm.concept_siblings(IX, pid)), pid)
            for o in closer:
                self.assertIn(o, p["caveat"], pid)
            q = qm.build_query_payload(IX, pid, p, "all")[0]
            self.assertEqual(q["negotiation_band"], qm.DEFERRED_BAND, pid)
            self.assertEqual({v["leverage"] for v in q["postures"].values()}, {"none"}, pid)

    def test_a_conditional_closer_lens_says_so(self):
        out = run("query", "cuad-uncapped-liability")[1]
        self.assertRegex(out, r"READ INSTEAD  edgar-tech-cap-carveouts .*of documents with the "
                              r"underlying provision")

    def test_a_deferring_lens_is_not_the_other_call(self):
        for pid, closer in self.DEFERRING.items():
            for o in closer:
                p = IX["positions"][o]
                got = [d["position"] for d in qm.lens_divergence(IX, o, p, p["strata"]["all"])]
                self.assertNotIn(pid, got, o)
                self.assertIn(pid, qm.concept_siblings(IX, o))   # still listed, as a figure

    def test_the_deal_sheet_flags_it(self):
        rc, out = run("brief", "--ask", self.PID)
        self.assertIn("no call from this lens", out)
        self.assertIn("edgar-ex10-cap-on-liability", out)

    def test_validate_refuses_a_dangling_or_mixed_link(self):
        import yaml
        with tempfile.TemporaryDirectory() as tmp:
            for target in ("no-such-position", "cuad-cap-structure", self.PID):
                ix = copy.deepcopy(IX)
                ix["positions"][self.PID]["read_defers_to"] = [target]
                path = os.path.join(tmp, "edited.yaml")
                with open(path, "w") as f:
                    yaml.safe_dump(ix, f, sort_keys=False)
                rc, out = run("validate", "--index", path)
                self.assertEqual(rc, 1, target)
                self.assertIn("read_defers_to", out, target)

    def test_the_page_has_the_words_for_it(self):
        import build_workbench as bw
        t = bw.shared_texts()
        for posture in ("ask", "resist"):
            self.assertEqual(t["reads"][posture][qm.DEFERRED_BAND], qm.DEFERRED_READS[posture])
            self.assertIn(f"{posture}|{qm.DEFERRED_BAND}", t["framing"])
        self.assertIn(qm.DEFERRED_BAND, t["band_labels"])


class Disclaimer(unittest.TestCase):
    """The not-legal-advice line travels with every market read, in every output format."""
    CALLS = [("query", "nda-18"), ("query", "zzz unindexed widget"), ("query", "non-solicit"),
             ("check", "cuad-renewal-notice-magnitude", "3 months"), ("gaps",), ("moves",),
             ("vendor", "Salesforce"), ("brief", "--ask", "cuad-anti-assignment")]

    def test_text_output_ends_with_it(self):
        for c in self.CALLS:
            self.assertIn(qm.DISCLAIMER, run(*c)[1], c)

    def test_json_payloads_carry_it(self):
        for c in self.CALLS:
            self.assertEqual(json.loads(run(*c, "--json")[1])["disclaimer"], qm.DISCLAIMER, c)

    def test_markdown_carries_it(self):
        self.assertIn(f"*{qm.DISCLAIMER}*", run("brief", "--ask", "cuad-anti-assignment", "--md")[1])
        # --md is honoured by brief only: another command prints text, with the text line
        self.assertIn(qm.DISCLAIMER, run("query", "nda-18", "--md")[1])

    def test_playbook_market_blocks_carry_it(self):
        import annotate_playbook as ap
        import yaml
        block, err = ap.build_block(IX, "nda-18", "all")
        self.assertIsNone(err)
        self.assertEqual(block["disclaimer"], qm.DISCLAIMER)
        # the same through `apply`: the written playbook and the report, for an ok and a gated block
        with tempfile.TemporaryDirectory() as tmp:
            suite, out = os.path.join(tmp, "suite"), os.path.join(tmp, "out")
            os.mkdir(suite)
            pb = os.path.join(suite, "pb.yaml")
            with open(pb, "w") as fh:
                fh.write("positions:\n  - id: a\n    preferred: x\n  - id: b\n    preferred: y\n")
            mp = os.path.join(tmp, "mapping.yaml")
            with open(mp, "w") as fh:
                yaml.safe_dump({"mappings": [
                    {"playbook_file": pb, "yaml_path": "positions[0]", "market_position": "nda-18"},
                    {"playbook_file": pb, "yaml_path": "positions[1]",
                     "market_position": "vendor-sla-credits-sole-remedy", "stratum": "segment-prosumer"}]}, fh)
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "annotate_playbook.py"), "apply",
                                "--suite", suite, "--index", qm.DEFAULT_INDEX, "--mapping", mp, "--out-dir", out],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(out, "pb.yaml")) as fh:
                written = yaml.safe_load(fh)["positions"]
            self.assertEqual([p["market"]["status"] for p in written], ["ok", "insufficient"])
            for p in written:
                self.assertEqual(p["market"]["disclaimer"], qm.DISCLAIMER)
            with open(os.path.join(out, "market-writeback-report.json")) as fh:
                self.assertEqual(json.load(fh)["disclaimer"], qm.DISCLAIMER)


class Workbench(unittest.TestCase):
    def test_shipped_workbench_matches_index(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_workbench.py"),
                            "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_an_index_that_does_not_validate_is_refused_before_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.yaml")
            with open(bad, "w") as fh:
                fh.write("schema_version: '1.2'\nbuilt: 2026-12-07\n"
                         "corpora: {c: {name: [a, b]}}\npositions: {}\n")
            out = os.path.join(tmp, "w.html")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_workbench.py"),
                                "--index", bad, "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("FATAL: the index does not validate", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertFalse(os.path.exists(out))

    def test_a_malformed_address_is_read_as_no_address(self):
        with open(os.path.join(ROOT, "scripts", "workbench_template.html"), encoding="utf-8") as fh:
            tpl = fh.read()
        # one guarded decoder, and no other call that could throw on a stray "%"
        self.assertEqual(tpl.count("decodeURIComponent("), 1)
        self.assertIn("function hashText() { try {", tpl)

    def test_untrusted_text_cannot_leave_the_data_block(self):
        page = bw.render({"x": "</script><img src=x onerror=alert(1)>& "})
        blob = page.split('id="mpl-data">', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("<", blob)
        self.assertEqual(json.loads(blob)["x"], "</script><img src=x onerror=alert(1)>& ")

    def test_page_makes_no_network_references(self):
        with open(bw.TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        self.assertIsNone(re.search(r"""(src|href)\s*=\s*["']https?:|@import|url\(|fetch\(|XMLHttpRequest""", tpl))
        self.assertNotIn("innerHTML", tpl)

    def test_the_standalone_page_carries_a_policy_that_forbids_network_access(self):
        """The no-network promise is enforced by the browser, not only by the template check."""
        page = bw.render({"positions": {}})
        m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page)
        self.assertIsNotNone(m)
        self.assertIn("default-src 'none'", m.group(1))
        self.assertNotRegex(m.group(1), r"https?:|\*|connect-src|img-src")
        self.assertNotIn("Content-Security-Policy", bw.render({"positions": {}}, fragment=True))

    def test_the_policy_names_the_pages_one_script_and_runs_no_other(self):
        """A script that is not the page's own does not run, whoever wrote it into the file: the
        policy allows one script, by its SHA-256, and no inline script at large."""
        page = bw.render({"positions": {}})
        csp = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', page).group(1)
        scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
        self.assertEqual(len(scripts), 1)
        self.assertEqual(re.search(r"script-src ([^;]+)", csp).group(1), bw.script_hash(scripts[0]))
        self.assertNotRegex(csp, r"script-src[^;]*unsafe")
        # nothing in the markup runs outside that script: no handler attribute, no javascript: address
        self.assertIsNone(re.search(r"""<[a-z][^>]*\son[a-z]+\s*=|javascript:""", page.replace(scripts[0], "")))

    def test_a_framed_page_copies_what_it_cannot_save(self):
        """Inside a frame a refused download is silent, so the page must not reach for one there."""
        with open(bw.TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        body = tpl.split("function download(name, mime, text) {", 1)[1]
        self.assertTrue(body.lstrip().startswith("if (!CAN_SAVE) { copy(text); return; }"))
        self.assertEqual(len(re.findall(r'!CAN_SAVE \? null : h\("button"', tpl)), 2)

    def test_the_shipped_page_has_its_published_checksum(self):
        """A copy that reached someone by another road is checked against this file."""
        with open(bw.DEFAULT_OUT, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        with open(bw.checksum_path(bw.DEFAULT_OUT), encoding="utf-8") as f:
            self.assertEqual(f.read(), f"{digest}  {os.path.basename(bw.DEFAULT_OUT)}\n")

    def test_every_position_renders_in_a_browser(self):
        """Load the shipped page in headless Chrome, open every position, press every slice and
        side control, add each to the deal sheet, then open every topic, the agreement grid, every
        agreement, a comparison, every vendor, the vendor table and a vendor comparison, the
        moves view, the issues-list intake, the map and the deal sheet. A script error or empty pane fails."""
        chrome = os.environ.get("CHROME_BIN") or next(
            (p for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))
             if p), None)
        if not chrome:
            if os.environ.get("CI"):
                self.fail("no Chrome found; the workbench smoke test must run in CI")
            self.skipTest("no Chrome found (set CHROME_BIN)")
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            page = f.read()
        data = json.loads(page.split('id="mpl-data">', 1)[1].split("</script>", 1)[0])
        steps = (len(data["positions"]) + len(data["topics"]) + len(data["agreements"])
                 + len(data["vendors"]) + 9 + bool(data["topics"]))   # + the topics index
        parts = -(-steps // SMOKE_STEPS_PER_RUN)
        seen = {"added": 0, "sheet_items": 0, "notes": 0, "presses": 0}
        for part in range(parts):
            driver = SMOKE_DRIVER.replace("__PARTS__", str(parts)).replace("__PART__", str(part))
            allowed = with_driver(page, driver)
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "smoke.html")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(allowed)
                r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                                    "--user-data-dir=" + os.path.join(tmp, "profile"),
                                    "--virtual-time-budget=20000", "--dump-dom", "file://" + path],
                                   capture_output=True, text=True, timeout=300)
            m = re.search(r'<pre id="smoke">(.*?)</pre>', r.stdout, re.S)
            self.assertIsNotNone(m, "smoke driver did not finish: " + r.stderr[-500:])
            res = json.loads(html.unescape(m.group(1)))
            self.assertEqual(res["steps"], steps)
            self.assertEqual(res["failures"], [], f"run {part}: {len(res['failures'])} failures")
            for k in seen:
                seen[k] += res[k]
        self.assertEqual(res["positions"], len(IX["positions"]))
        self.assertGreater(res["topics"], 0)
        self.assertGreater(res["agreements"], 0)
        self.assertGreater(seen["presses"], res["positions"])
        self.assertEqual(seen["added"], res["positions"])
        self.assertEqual(seen["sheet_items"], res["positions"])
        self.assertEqual(seen["notes"], res["positions"])

    def test_the_page_reads_as_the_engine_does(self):
        """The page's own readText, run in headless Chrome over every slice and side of the
        shipped page's data, gives the engine's read word for word; and a band's name is
        marked wherever the interval spans a framing line."""
        chrome = os.environ.get("CHROME_BIN") or next(
            (p for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))
             if p), None)
        if not chrome:
            if os.environ.get("CI"):
                self.fail("no Chrome found; the workbench read test must run in CI")
            self.skipTest("no Chrome found (set CHROME_BIN)")
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            page = f.read()
        data = json.loads(page.split('id="mpl-data">', 1)[1].split("</script>", 1)[0])
        script = page.split('id="mpl-data">', 1)[1]
        fns = [re.search(r"^function %s\(.*?^}$" % name, script, re.S | re.M) for name in ("bandLabel", "readText")]
        self.assertTrue(all(fns), "the page no longer defines bandLabel and readText as plain functions")
        keep = ("band", "band_edge", "floor_kind", "contra", "postures")
        slices = {f"{p['id']}/{sn}": {k: s[k] for k in keep if k in s}
                  for p in data["positions"] for sn, s in p["strata"].items() if "postures" in s}
        doc = ("<!doctype html><meta charset=utf-8><pre id=out></pre><script>var T = %s, S = %s, out = {};\n%s\n"
               "Object.keys(S).forEach(function (k) { out[k] = [readText(S[k], 'ask'), readText(S[k], 'resist'), "
               "bandLabel(S[k])]; });\ndocument.getElementById('out').textContent = JSON.stringify(out);</script>"
               ) % (json.dumps(data["texts"]).replace("</", "<\\/"), json.dumps(slices).replace("</", "<\\/"),
                    "\n".join(m.group(0) for m in fns))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "reads.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(doc)
            r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                                "--user-data-dir=" + os.path.join(tmp, "profile"),
                                "--virtual-time-budget=20000", "--dump-dom", "file://" + path],
                               capture_output=True, text=True, timeout=300)
        m = re.search(r'<pre id="out">(.+?)</pre>', r.stdout, re.S)
        self.assertIsNotNone(m, "the read page did not finish: " + r.stderr[-500:])
        got = json.loads(html.unescape(m.group(1)))
        self.assertEqual(set(got), set(slices))
        edges = 0
        for key, (ask, resist, label) in got.items():
            pid, sn = key.split("/", 1)
            q, _ = qm.build_query_payload(IX, pid, IX["positions"][pid], sn)
            self.assertEqual(ask, q["postures"]["ask"]["read"], key)
            self.assertEqual(resist, q["postures"]["resist"]["read"], key)
            self.assertEqual(label, qm.BAND_LABELS[q["negotiation_band"]]
                             + (" (band edge)" if q.get("band_edge") else ""), key)
            edges += bool(q.get("band_edge"))
        self.assertGreater(edges, 0)

    def test_search_keys_and_the_deal_sheet_work_in_a_browser(self):
        """Drive the shipped page: the ask-bar, J and K across the whole map, adding to the deal
        sheet three ways, the issues list's defaults, and forgetting what was opened."""
        chrome = os.environ.get("CHROME_BIN") or next(
            (p for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome"))
             if p), None)
        if not chrome:
            if os.environ.get("CI"):
                self.fail("no Chrome found; the workbench interaction test must run in CI")
            self.skipTest("no Chrome found (set CHROME_BIN)")
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            page = f.read()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "interact.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(with_driver(page, INTERACT_DRIVER))
            # the J walk makes one same-page navigation per position; Chrome would throttle them
            r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                                "--disable-ipc-flooding-protection",
                                "--user-data-dir=" + os.path.join(tmp, "profile"),
                                "--virtual-time-budget=20000", "--dump-dom", "file://" + path],
                               capture_output=True, text=True, timeout=300)
        m = re.search(r'<pre id="interact">(.*?)</pre>', r.stdout, re.S)
        self.assertIsNotNone(m, "interaction driver did not finish: " + r.stderr[-500:])
        res = json.loads(html.unescape(m.group(1)))
        self.assertEqual(res["errors"], [])
        self.assertEqual(res["failures"], [])
        self.assertEqual(res["walked"], len(IX["positions"]))

    def test_layout_layers_are_navigation_not_figures(self):
        """Topics, agreement records and vintage labels lay the page out. They must point at
        real positions, cover the index, and carry no statistic of their own."""
        with open(qm.DEFAULT_INDEX, "rb") as f:
            data = bw.build_data(IX, f.read())
        layout = bw.load_yaml(bw.LAYOUT)
        listed = [p for t in layout["topics"] for p in t.get("positions", [])]
        self.assertEqual([p for p in listed if p not in IX["positions"]], [], "unknown topic ids")
        covered = {p for t in data["topics"] for p in t["positions"]}
        self.assertEqual(set(IX["positions"]) - covered, set(), "positions in no topic")
        cited = {r["agreement"] for p in IX["positions"].values()
                 for r in p.get("signed_agreements") or []}
        # beside the cited agreements stand the public-buyer readings, each marked by source
        public = [a for a in data["agreements"] if a["source"] in ("gsa", "uk")]
        self.assertEqual({a["name"] for a in data["agreements"] if a not in public}, cited)
        self.assertEqual(len({a["id"] for a in data["agreements"]}), len(cited) + len(public))
        readings = sum(len(bw.load_yaml(bw.PUBLIC[k + "-readings"])["readings"]) for k in ("gsa", "uk"))
        self.assertEqual(len(public), readings)
        for a in public:   # a term the federal rule removes is never shown as a concession
            self.assertIn(a["kind"], ("gsa-approved", "framework-paper", "vendor-negotiated", "buyer-paper"))
        for v in data["vendors"]:
            for g in (v.get("public") or {}).values():
                for m in (g.get("moved") or []) if isinstance(g, dict) else []:
                    self.assertFalse(m.get("rule") and m.get("d"), v["name"])

        def keys(o):
            if isinstance(o, dict):
                return set(o) | {k for v in o.values() for k in keys(v)}
            return {k for v in o for k in keys(v)} if isinstance(o, list) else set()
        for layer in ("agreements", "topics", "field_groups"):
            self.assertFalse(FIGURE_KEYS & keys(data[layer]), layer)
        for a in data["agreements"]:
            url = (a.get("filing") or {}).get("url") or a.get("page")
            self.assertTrue(str(url).startswith("https://"), a["name"])
            for f_, cell in a["fields"].items():
                self.assertIn(f_, data["field_labels"], f_)
                if "pid" in cell:
                    self.assertIn(cell["pid"], IX["positions"])
        for cid, c in data["corpora"].items():
            self.assertIn("vintage", c, cid)

    def test_estate_build_refuses_the_shipped_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            est, joined = os.path.join(tmp, "e.yaml"), os.path.join(tmp, "j.yaml")
            py = sys.executable
            subprocess.run([py, os.path.join(ROOT, "scripts", "build_index_estate.py"), "--estate",
                            os.path.join(ROOT, "references", "example-estate-index.yaml"),
                            "--out", est], check=True, capture_output=True)
            subprocess.run([py, os.path.join(ROOT, "scripts", "merge_indexes.py"),
                            qm.DEFAULT_INDEX, est, "--out", joined], check=True, capture_output=True)
            wb = os.path.join(ROOT, "scripts", "build_workbench.py")
            r = subprocess.run([py, wb, "--index", joined], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            r = subprocess.run([py, wb, "--index", joined, "--out", os.path.join(tmp, "w.html")],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("YOUR BOOK", r.stdout)


class Fetchers(unittest.TestCase):
    def test_an_archive_that_unpacks_too_large_or_outside_is_refused(self):
        import zipfile
        import fetch_raw_corpora as frc
        with tempfile.TemporaryDirectory() as tmp:
            big = os.path.join(tmp, "big.zip")
            with zipfile.ZipFile(big, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("a.txt", "x" * 4096)
            old, frc.MAX_UNPACKED = frc.MAX_UNPACKED, 1024
            try:
                with self.assertRaises(SystemExit):
                    frc.unpack(big, os.path.join(tmp, "big"))
            finally:
                frc.MAX_UNPACKED = old
            self.assertFalse(os.path.exists(os.path.join(tmp, "big", "a.txt")))
            frc.unpack(big, os.path.join(tmp, "ok"))
            self.assertTrue(os.path.exists(os.path.join(tmp, "ok", "a.txt")))
            out = os.path.join(tmp, "out.zip")
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("../escaped.txt", "x")
            with self.assertRaises(SystemExit):
                frc.unpack(out, os.path.join(tmp, "dest"))
            self.assertFalse(os.path.exists(os.path.join(tmp, "escaped.txt")))

    def test_vendor_pages_are_fetched_over_https_only_and_capped(self):
        import vendor_second_reading as vsr
        for flag, value in (("--proto", "=https"), ("--proto-redir", "=https")):
            self.assertEqual(vsr.CURL[vsr.CURL.index(flag) + 1], value)
        self.assertIn("--max-filesize", vsr.CURL)
        self.assertEqual(vsr.fetch("http://example.com/terms"), ("", "not an https url"))
        # curl follows nothing itself: each hop is asked about first
        self.assertEqual(vsr.CURL[vsr.CURL.index("--max-redirs") + 1], "0")
        self.assertFalse(any(a.startswith("-") and not a.startswith("--") and "L" in a for a in vsr.CURL))

    def test_a_market_kept_behind_its_own_words_is_pointed_to(self):
        # the GSA and G-Cloud lenses answer only a question that names them; one that does not is told they exist
        self.assertEqual([c for c, _ in qm.held_contexts(IX, "auto renewal")], ["federal", "uk-public"])
        self.assertEqual(qm.held_contexts(IX, "auto renewal", "federal"), [])
        self.assertEqual(qm.held_contexts(IX, "gsa auto renewal"), [])      # it named its market
        self.assertEqual(qm.held_contexts(IX, "matching rights"), [])
        _rc, out = run("query", "auto renewal")
        self.assertIn("ALSO MEASURED  --context federal (1 position); --context uk-public (1 position)", out)
        _rc, out = run("query", "auto renewal", "--json")
        self.assertEqual(json.loads(out)["also_measured_with_context"],
                         {"federal": ["gsa-csa-auto-renewal"], "uk-public": ["gcloud15-auto-renewal"]})
        _rc, out = run("query", "auto renewal", "--context", "federal")
        self.assertNotIn("ALSO MEASURED", out)

    def test_a_vendor_page_and_each_redirect_is_fetched_only_from_the_public_web(self):
        import vendor_second_reading as vsr
        asked = []

        def hop_to(*chain):
            left = list(chain)

            def hop(*args):
                asked.append(args[-1])
                return (b"", left.pop(0)) if left else (b"body", "")
            return hop
        for url in ("https://127.0.0.1/terms", "https://169.254.169.254/latest/meta-data/", "https://localhost/terms",
                    "https://db.internal/terms", "https://intranet/terms", "https://example.com:8443/terms"):
            text, how = vsr.fetch(url)
            self.assertEqual(text, "", url)
            self.assertTrue(how.startswith("not "), (url, how))
        with mock.patch.dict(os.environ, {"https_proxy": "http://proxy.invalid:1", "no_proxy": ""}):
            start = "https://vendor.example.com/terms"
            self.assertEqual(vsr.curl_follow((), start, hop_to("https://www.example.com/legal")), (b"body", None))
            self.assertEqual(asked, [start, "https://www.example.com/legal"])
            for bad in ("https://169.254.169.254/latest", "http://vendor.example.com/terms", "https://[::1]/x",
                        "https://printer.local/x", "file:///etc/passwd"):
                del asked[:]
                body, why = vsr.curl_follow((), start, hop_to(bad))
                self.assertEqual(body, b"", bad)
                self.assertTrue(why, bad)
                self.assertEqual(asked, [start], bad)            # the bad hop was never asked for
            loop = hop_to(*["https://vendor.example.com/again"] * 50)
            self.assertEqual(vsr.curl_follow((), start, loop), (b"", "too many redirects"))


class KnownGaps(unittest.TestCase):
    """data/coverage-gaps.yaml: provisions the index knows it does not measure. A gap must be
    named as one, must never carry a figure, and must never be answered by a neighbour."""

    def test_registry_is_well_formed(self):
        gaps = qm.load_gaps()
        self.assertGreaterEqual(len(gaps), 14)     # data ownership and usage data closed on 2027-01-01
        ids = [g["id"] for g in gaps]
        self.assertEqual(len(ids), len(set(ids)))
        phrases = [qm._norm(ph) for g in gaps for ph in g["phrases"]]
        self.assertEqual(len(phrases), len(set(phrases)), "a phrase belongs to one gap")
        for g in gaps:
            self.assertTrue(g.get("title") and g.get("why") and g.get("phrases"), g["id"])
            for r in g.get("related") or []:
                self.assertIn(r, IX["positions"], f"{g['id']}: related position not in the index")
            if g.get("related"):
                self.assertTrue(g.get("related_note"),
                                f"{g['id']}: a pointer must say how it differs from the gap")

    def test_every_gap_phrase_reaches_its_gap_and_no_position(self):
        # a phrase that also resolves to a position is an alias, not a gap: the curator must
        # pick one, or a figure would be withheld (or shown) by accident
        for g in qm.load_gaps():
            for ph in g["phrases"]:
                self.assertEqual(qm.resolve(IX, ph), [], f"{ph!r} ({g['id']}) reaches a position")
                self.assertEqual(qm.known_gap(IX, ph)["id"], g["id"], ph)

    def test_a_gap_is_named_and_carries_no_figure(self):
        rc, out = run("query", "performance warranty")
        self.assertEqual(rc, 2)
        self.assertIn("KNOWN GAP", out)
        self.assertIn("vendor-warranty-disclaimer", out)   # named as a neighbour only
        self.assertNotIn("%", out)
        self.assertNotIn("POSITION", out)
        # whether overage is charged is read in vendor terms since 2027-01-01; the limit is still a gap
        rc, out = run("query", "usage limits", "--json")
        d = json.loads(out)
        self.assertEqual((rc, d["gate"], d["known_gap"]["id"]), (2, "NO_MATCH", "usage-commercials"))
        self.assertFalse(FIGURE_KEYS & set(d))
        rc, out = run("check", "true-up", "45 days")
        self.assertEqual(rc, 2)
        self.assertIn("KNOWN GAP", out)
        # an unknown phrase is still a plain NO MATCH
        rc, out = run("query", "zzz widget")
        self.assertEqual(rc, 2)
        self.assertIn("NO MATCH", out)
        self.assertNotIn("KNOWN GAP", out)

    def test_a_gap_outranks_a_weaker_match_and_yields_to_a_stronger_one(self):
        # 'indemnity cap' is an alias since the signed agreements were read for it (2026-12-19);
        # 'indemnity cap amount' names a gap and must not be answered by those positions.
        # An alias that explains the whole term drops positions reached only through the
        # shorter alias 'indemnity' inside it
        self.assertEqual(set(qm.resolve(IX, "indemnity cap")),
                         {"edgar-ex10-indemnity-own-limit",
                          "edgar-ex10-indemnity-within-general-cap"})
        self.assertEqual(qm.resolve(IX, "indemnity basket"), ["edgar-ex10-indemnity-basket"])
        self.assertGreater(len(qm.resolve(IX, "indemnity")), 2)
        self.assertEqual(qm.resolve(IX, "indemnity cap amount"), [])
        self.assertEqual(qm.resolve(IX, "penetration test rights"), [])
        # overage fees, data ownership and the feedback licence are read in vendor terms since 2027-01-01
        self.assertEqual(qm.resolve(IX, "overage fees"), ["vendor-overage-fees"])
        self.assertEqual(qm.resolve(IX, "data ownership"), ["vendor-customer-data-ownership"])
        self.assertEqual(qm.resolve(IX, "feedback licence"), ["vendor-feedback-licence"])
        self.assertEqual(qm.resolve(IX, "data retention"), [])
        # a customer's security audit right is read in vendor DPAs since 2026-12-05: no longer a gap
        self.assertEqual(qm.resolve(IX, "security audit rights"),
                         ["vendor-customer-audit-right", "edgar-tech-security-audit-right"])
        # the longer alias explains more of the term than the gap phrase 'personal data'
        # (both lenses carry that alias: opening paper and signed technology agreements)
        self.assertEqual(qm.resolve(IX, "personal data breach notification"),
                         ["vendor-breach-notification", "edgar-tech-breach-notification"])

    def test_matching_is_by_whole_words(self):
        self.assertNotIn("cuad-revenue-profit-sharing", qm.resolve(IX, "venue"))
        self.assertNotIn("vendor-sla-plan-scope", qm.resolve(IX, "overage"))
        self.assertLess(len(qm.resolve(IX, "as is")), 5)
        self.assertNotIn("cuad-change-of-control", qm.resolve(IX, "change control"))
        self.assertEqual(qm.resolve(IX, "merger clause"), ["ledgar-entire-agreement"])
        # hyphens read as spaces, and a pid fragment still resolves
        self.assertIn("vendor-warranty-disclaimer", qm.resolve(IX, "as-is"))
        self.assertIn("cuad-cap-on-liability", qm.resolve(IX, "cap-on-liability"))

    def test_new_vocabulary_reaches_its_positions(self):
        for term, pid in (("consequential damages", "cuad-cap-on-liability"),
                          ("consequential damages", "edgar-ex10-cap-on-liability"),
                          ("take or pay", "cuad-minimum-commitment"),
                          ("service levels", "vendor-sla-commitment"),
                          ("logo use", "vendor-publicity-rights"),
                          ("unilateral changes", "vendor-unilateral-amendment"),
                          ("dispute resolution", "vendor-arbitration"),
                          ("generative ai", "vendor-customer-data-training"),
                          ("material adverse effect", "edgar-ma-mae-forward-looking"),
                          ("mac", "maud-mae-taken-as-whole")):
            self.assertIn(pid, qm.resolve(IX, term), term)
        self.assertNotIn("maud-mae-carveout-economic", qm.resolve(IX, "mac"))

    def test_alias_file_has_no_repeated_key(self):
        # YAML keeps the LAST of two equal keys without complaint, silently dropping a
        # position's earlier vocabulary
        with open(qm.DEFAULT_ALIASES, encoding="utf-8") as f:
            keys = re.findall(r"^  ([a-z0-9-]+):", f.read(), re.M)
        self.assertEqual(sorted(k for k in set(keys) if keys.count(k) > 1), [])

    def test_brief_and_workbench_carry_the_gap(self):
        rc, out = run("brief", "--ask", "penetration test", "--resist", "cuad-most-favored-nation",
                      "--json")
        d = json.loads(out)
        self.assertEqual(rc, 5)
        row = next(r for r in d["rows"] if r["input"] == "penetration test")
        self.assertEqual(row["known_gap"]["id"], "security-audit")
        self.assertFalse(FIGURE_KEYS & set(row))
        self.assertIn("KNOWN GAP", run("brief", "--ask", "penetration test")[1])
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            page = f.read()
        data = json.loads(page.split('id="mpl-data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(len(data["gaps"]), len(qm.load_gaps()))
        for g in data["gaps"]:
            self.assertFalse(FIGURE_KEYS & set(g))
        self.assertEqual(run("gaps")[0], 0)


class VendorView(unittest.TestCase):
    """`vendor NAME` and `moves`: one counterparty's public terms against the market, and the
    same vendor's opening paper beside what it signed. A vendor's own record is a named
    case; every market figure beside it must have come through the gate."""

    @classmethod
    def setUpClass(cls):
        cls.names = qm.vendor_names(IX)
        cls.favours = qm.load_favours()
        cls.payloads = {n: qm.build_vendor_payload(IX, n) for n in cls.names}

    def test_every_corpus_vendor_has_a_view(self):
        self.assertEqual(len(self.names), IX["corpora"]["vendor-terms-v1"]["n_documents"])
        for n, v in self.payloads.items():
            self.assertTrue(v["push"] or v["holds"] or v["terms"], n)
            self.assertTrue(any(s.startswith("segment-") for s in v["strata"]), n)

    def test_sides_are_curated_for_every_presence_position(self):
        vp = qm.vendor_positions(IX)
        for pid, side in self.favours.items():
            self.assertIn(pid, vp)
            self.assertIn(side, ("vendor", "customer"))
        for pid, p in vp.items():
            if p["kind"] in ("presence", "presence-nli"):
                self.assertIn(pid, self.favours, f"{pid}: no side in vendor-view.yaml")

    def test_rows_are_sorted_to_the_right_side_and_gated(self):
        for n, v in self.payloads.items():
            for r in v["holds"]:
                self.assertEqual(r["theirs"] == "present", self.favours[r["position"]] == "customer", n)
            for r in v["push"]:
                self.assertEqual(r["stance"], "resist" if r["theirs"] == "present" else "ask")
                self.assertEqual(r["theirs"] == "present", self.favours[r["position"]] == "vendor", n)
            for r in v["push"] + v["holds"] + v["terms"]:
                # the vendor's own value must be what the index lists for it
                s = IX["positions"][r["position"]]["strata"]["all"]
                self.assertIn(n, s["vendors"][r["theirs"]])
                q, _ = qm.build_query_payload(IX, r["position"], IX["positions"][r["position"]],
                                              r["stratum"])
                self.assertEqual(r["gate"], q["gate"])
                if r["gate"] != "OK":
                    self.assertFalse({"prevalence", "wilson95", "n", "leverage", "say", "share",
                                      "market", "placement", "modal"} & set(r), (n, r["position"]))

    def test_opening_beside_signed_agrees_with_the_index(self):
        # the index already records `opening` beside each signed case; the view must agree
        want = {(r["agreement"], pid): r["opening"] for pid, p in IX["positions"].items()
                for r in p.get("signed_agreements") or [] if r.get("opening")}
        got = {}
        for v in self.payloads.values():
            for g in v["signed"]:
                for r in g["moved"] + g["same"] + g["not_comparable"]:
                    if r["opening"]:
                        got[(g["agreement"], r["position"])] = r["opening"]
                for r in g["moved"]:
                    self.assertNotEqual(r["opening"], r["signed"])
                    if "direction" in r:
                        gained = r["direction"].split("-")[1]
                        self.assertEqual((r["signed"] == "present") == (self.favours[r["position"]] == "customer"),
                                         gained == "customer")
        self.assertGreater(len(want), 50)
        for k, o in want.items():
            self.assertEqual(got.get(k), o, k)

    def test_moves_are_named_cases_with_no_rate(self):
        rc, out = run("moves", "--json")
        d = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertGreater(len(d["fields"]), 5)
        for f in d["fields"]:
            self.assertFalse(FIGURE_KEYS & set(f))
            self.assertFalse({"share", "rate", "count", "n"} & set(f))
            for c in f["cases"]:
                self.assertIn(c["agreement"], d["agreements_read"])
        # no rate anywhere in the command's own words; a quoted clause may carry one of its own
        # ("5% Innovation Index" in a public buyer's copy), and that is the vendor's text
        said = [ln for ln in run("moves")[1].splitlines() if not ln.lstrip().startswith('"')]
        self.assertNotIn("%", "\n".join(said))
        for f in d["fields"]:
            for c in f.get("public_buyer_cases", []):
                self.assertFalse({"share", "rate", "count", "n"} & set(c))

    def test_cli_resolution(self):
        rc, out = run("vendor", "salesforce")
        self.assertEqual(rc, 0)
        for mark in ("VENDOR  Salesforce", "INTERNAL CALIBRATION ONLY", "PUSH", "ALREADY ON YOUR SIDE",
                     "WHAT THEY SIGNED", "MOVED"):
            self.assertIn(mark, out)
        self.assertIn("VENDOR  Amazon Web Services", run("vendor", "aws")[1])
        rc, out = run("vendor", "google")
        self.assertEqual(rc, 3)
        self.assertIn("Google Cloud Platform", out)
        self.assertEqual(run("vendor", "no such vendor")[0], 2)
        # a counterparty with no public terms in the corpus: signed cases only, no market read
        rc, out = run("vendor", "palantir")
        self.assertEqual(rc, 0)
        self.assertIn("not in the vendor corpus", out)
        self.assertNotIn("%", out)
        d = json.loads(run("vendor", "salesforce", "--json")[1])
        self.assertEqual(d["vendor"], "Salesforce")

    def test_workbench_vendor_records_carry_no_ungated_figure(self):
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            page = f.read()
        data = json.loads(page.split('id="mpl-data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(len(data["vendors"]), len(self.names))
        strata = {p["id"]: p["strata"] for p in data["positions"]}
        for v in data["vendors"]:
            for r in v.get("push", []) + v.get("holds", []):
                self.assertLessEqual(set(r), {"p", "t", "s", "st", "lev"})   # no figure travels in the row
                if strata[r["p"]][r["s"]]["gate"] != "OK":
                    self.assertNotIn("lev", r)
            for r in v.get("terms", []):
                if strata[r["p"]][r["s"]]["gate"] != "OK":
                    self.assertIn("INSUFFICIENT", r["f"])


class SupplierView(unittest.TestCase):
    """`supplier NAME`: what one supplier signed across buyers' master agreements. Everything
    is a named case read from signed-agreements.yaml; nothing is counted or offered as a share."""

    @classmethod
    def setUpClass(cls):
        cls.signed = qm.load_signed()
        cls.masters = [a for a in cls.signed if a["kind"] == "buyer-master"]
        cls.dir = qm.supplier_directory()

    def test_rosters_and_per_copy_checks_are_consistent(self):
        corpus = set(qm.vendor_names(IX))
        seen_partial = 0
        for a in self.masters:
            roster = [n for n, _, _ in qm._roster(a)]
            self.assertTrue(roster, a["agreement"])
            self.assertEqual(len(roster), len(set(roster)), a["agreement"])
            if a.get("suppliers"):
                self.assertEqual(len(a["suppliers"]), int(a["signed_copies"]), a["agreement"])
            else:
                # a published form: no copy was read, so nothing may be counted across copies
                self.assertEqual(len(a["contractors"]), a["contractors_listed"])
                self.assertNotIn("signed_copies", a)
            for name, cv in (a.get("supplier_corpus_vendors") or {}).items():
                self.assertIn(name, roster, a["agreement"])
                self.assertIn(cv, corpus, a["agreement"])
            items = [v for v in a["fields"].values() if isinstance(v, dict)] + list(a.get("notable_terms") or [])
            for it in items:
                if "not_found_in" in it:
                    seen_partial += 1
                    self.assertTrue(set(it["not_found_in"]) <= set(roster), a["agreement"])
                    self.assertEqual(len(it["not_found_in"]), int(a["signed_copies"]) - int(it["adopted_in"]),
                                     (a["agreement"], it.get("quote")))
            for name, cov in (a.get("section_coverage") or {}).items():
                # every section a copy's header lists has exactly one outcome, and a section
                # marked recorded is named by a variation of that supplier
                self.assertIn(name, roster, a["agreement"])
                self.assertIn(name, a["copy_headers"], a["agreement"])
                buckets = [list(cov.get("recorded") or [])] + [list(cov.get(k) or {}) for k in
                           ("minor", "no_change_found", "changed_not_quotable", "not_located")]
                flat = [x for bkt in buckets for x in bkt]
                self.assertEqual(len(flat), len(set(flat)), (a["agreement"], name))
                named = {str(x) for r in a["supplier_variations"] if r["supplier"] == name
                         for x in r.get("sections") or []}
                self.assertTrue(named, (a["agreement"], name))
            for name in a.get("copy_headers") or {}:
                self.assertIn(name, roster, a["agreement"])
            for v in (a.get("fields") or {}).values():
                if isinstance(v, dict) and v.get("reads_in"):
                    # a copy's own reading is only given where the quoted wording was not found in it
                    self.assertLessEqual(set(v["reads_in"]), set(v.get("not_found_in") or []), a["agreement"])
            for r in list(a.get("supplier_variations") or []) + list(a.get("supplier_proposals") or []):
                named = list(r.get("suppliers") or []) or [r["supplier"]]
                self.assertTrue(set(named) <= set(roster), (a["agreement"], named))
        self.assertGreater(seen_partial, 5)

    def test_every_roster_name_resolves_to_one_party(self):
        for a in self.masters:
            for name, _, _ in qm._roster(a):
                _, keys = qm.resolve_supplier(name)
                self.assertEqual(len(keys), 1, name)

    def test_a_supplier_view_reports_its_own_copy(self):
        d, keys = qm.resolve_supplier("CDW-G")
        v = qm.build_supplier_payload(IX, keys[0], d[keys[0]])
        wa = next(g for g in v["masters"] if g["agreement"].startswith("Washington DES"))
        self.assertEqual(wa["basis"], "signed copy read")
        wording = {r["field"]: r.get("wording") for r in wa["terms"]}
        self.assertEqual(wording["customer_tfc"], "not found in this copy")
        self.assertEqual(wording["breach_notification"], "in this copy")
        self.assertTrue(any("pass" in r["topic"].lower() for r in wa["variations"]))
        # a contractor on a published form: the buyer's wording, with no claim about its copy
        d, keys = qm.resolve_supplier("Adobe")
        v = qm.build_supplier_payload(IX, keys[0], d[keys[0]])
        self.assertEqual(v["corpus_vendor"], "Adobe")
        ogs = v["masters"][0]
        self.assertTrue(ogs["basis"].startswith("listed contractor"))
        self.assertFalse(any("wording" in r for r in ogs["terms"]))
        self.assertTrue(any(g["agreement"] == ogs["agreement"]
                            for g in qm.build_vendor_payload(IX, "Adobe")["as_supplier"]))

    def test_cli(self):
        rc, out = run("supplier", "tyler")
        self.assertEqual(rc, 0)
        for mark in ("SUPPLIER  Tyler Technologies", "Named cases, never a rate", "THIS SUPPLIER'S WORDING"):
            self.assertIn(mark, out)
        # one party under several spellings is joined through its vendor-corpus link
        rc, out = run("supplier", "oracle")
        self.assertEqual(rc, 0)
        for mark in ("OPENING PAPER", "SIGNED  Texas DIR", "ON  NASPO ValuePoint", "ON  New York OGS"):
            self.assertIn(mark, out)
        self.assertEqual(run("supplier", "solutions")[0], 3)
        self.assertEqual(run("supplier", "no such supplier")[0], 2)
        rc, out = run("supplier", "--json")
        d = json.loads(out)
        self.assertEqual(rc, 0)
        self.assertGreater(len(d["suppliers"]), 20)
        for r in d["suppliers"]:
            self.assertFalse(FIGURE_KEYS & set(r))
            self.assertFalse({"share", "rate", "count", "n"} & set(r))
            self.assertGreater(len(r["agreements"]), 1)
        self.assertNotIn("%", run("supplier")[1])


class SupplierOwnCap(unittest.TestCase):
    """A buyer's template with no liability cap is not the last word on a supplier whose own
    signed copy adds one."""

    def test_a_copy_with_its_own_cap_is_not_reported_as_silent(self):
        ix = qm.load_index(qm.DEFAULT_INDEX)
        d, keys = qm.resolve_supplier("Kyndryl")
        self.assertEqual(len(keys), 1)
        p = qm.build_supplier_payload(ix, keys[0], d[keys[0]])
        naspo = [g for g in p["masters"] if g["agreement"].startswith("NASPO")]
        self.assertTrue(naspo)
        for g in naspo:
            self.assertFalse([x for x in g["silent"] if x.startswith("Liability cap")], g["agreement"])
            row = [r for r in g["terms"] if r["field"] == "liability_cap"]
            self.assertEqual(len(row), 1)
            self.assertTrue(row[0]["quote"])

    def test_an_unnegotiated_copy_still_reports_the_template(self):
        ix = qm.load_index(qm.DEFAULT_INDEX)
        d, keys = qm.resolve_supplier("Armedia")
        p = qm.build_supplier_payload(ix, keys[0], d[keys[0]])
        naspo = [g for g in p["masters"] if g["agreement"].startswith("NASPO")]
        self.assertTrue(naspo)
        for g in naspo:
            self.assertTrue([x for x in g["silent"] if x.startswith("Liability cap")], g["agreement"])
            self.assertFalse(g.get("variations"))


class EvidenceGrade(unittest.TestCase):
    """A large sample narrows the interval; it does not make the reading right. Confidence is
    held to MODERATE without an expert anchor, a screened reading with untested recall is a
    floor, and '2022 onward' is split by the year the agreement was signed."""

    def test_every_position_has_a_known_validation_grade(self):
        seen = set()
        for pid, p in IX["positions"].items():
            v = qm.validation_of(IX, p)
            self.assertIn(v, qm.VALIDATION_LABELS, pid)
            seen.add(v)
            m = qm.measurement_of(IX, p)
            if m == "expert-annotated":
                self.assertEqual(v, "expert-annotated", pid)
            elif m in ("model-extracted", "pattern-read"):
                # a model's or a pattern's reading is never graded as the experts' own
                self.assertIn(v, ("expert-benchmarked", "model-agreement", "unchecked"), pid)
                if (p.get("reader_check") or {}).get("kind") == "second-reader" or not p.get("reader_check"):
                    self.assertIn(v, qm.UNANCHORED, pid)
        self.assertLessEqual({"expert-annotated", "expert-benchmarked", "model-agreement", "unchecked"}, seen)

    def test_confidence_is_never_high_without_an_expert_anchor(self):
        capped = 0
        for pid, p in IX["positions"].items():
            for stratum in p["strata"]:
                d, _rc = qm.build_query_payload(IX, pid, p, stratum)
                if d["gate"] != "OK" or "confidence" not in d:
                    continue
                if d["validation"] in qm.UNANCHORED:
                    self.assertEqual(d["confidence"], "MODERATE", f"{pid}/{stratum}")
                capped += "confidence_capped" in d
                if "confidence_capped" in d:
                    # held down for want of an expert anchor, or because the reader fell short of one
                    self.assertTrue(d["validation"] in qm.UNANCHORED or d.get("validation_fell_short"), pid)
                if d.get("validation_fell_short"):
                    self.assertNotEqual(d["confidence"], "HIGH", f"{pid}/{stratum}")
        self.assertGreater(capped, 0)
        # an expert-benchmarked reading keeps the tier its sample earns
        d, _rc = qm.build_query_payload(IX, "edgar-ex10-cap-on-liability",
                                        IX["positions"]["edgar-ex10-cap-on-liability"], "all")
        self.assertEqual((d["confidence"], d["validation"]), ("HIGH", "expert-benchmarked"))
        # ... unless the reader fell short of the benchmark: the check exists and was not met
        p = IX["positions"]["edgar-ex10-transition-assistance"]
        self.assertLess(p["reader_check"]["sensitivity"], qm.MIN_RECALL)
        d, _rc = qm.build_query_payload(IX, "edgar-ex10-transition-assistance", p, "all")
        self.assertEqual((d["confidence"], d["validation"]), ("MODERATE", "expert-benchmarked"))
        self.assertIn("sensitivity 25%", d["confidence_capped"])
        _rc, out = run("query", "edgar-ex10-transition-assistance")
        self.assertIn("THE READER FELL SHORT OF THAT CHECK", out)
        self.assertNotIn("CONFIDENCE  HIGH", out)
        made = {"corpora": {"c": {"measurement": "model-extracted"}}}
        for rc, short in (({"agreement": 0.95, "false_yes": 1, "false_no": 1}, None),
                          ({"agreement": 0.89, "false_yes": 1, "false_no": 1}, "agreement 89%"),
                          ({"agreement": 0.95, "false_yes": 1, "false_no": 1, "specificity": 0.7}, "specificity 70%"),
                          ({"kind": "second-reader", "agreement": 0.5}, None)):
            q = {"corpus": "c", "reader_check": rc}
            self.assertEqual(qm.failed_benchmark(made, q), short, rc)
            self.assertEqual(qm.confidence_of(made, q, 500)[0], "HIGH" if rc["agreement"] == 0.95 and not short else "MODERATE")
            self.assertEqual(qm.confidence_of(made, q, 20)[0], "INSUFFICIENT")
        _rc, out = run("query", "edgar-ex10-security-standard")
        self.assertIn("CONFIDENCE  MODERATE (n=275; HIGH by sample size, held to MODERATE", out)
        self.assertIn("VALIDATION  MODEL AGREEMENT ONLY", out)
        self.assertNotIn("CONFIDENCE  HIGH", out)

    def test_a_screened_reading_with_untested_recall_is_a_floor(self):
        screened = {pid for pid, p in IX["positions"].items() if qm.floor_kind(IX, p) == "screened"}
        # every exhibit was read whole on 2026-12-24: four screens kept 80% or more of what the
        # whole reading found and are estimates again; step-in kept 37%, and benchmarking is too rare
        self.assertEqual(screened, {"edgar-ex10-step-in", "edgar-ex10-price-benchmarking",
                                    "edgar-ex10-benchmark-publication"})
        for pid in ("edgar-ex10-data-residency", "edgar-ex10-security-standard",
                    "edgar-ex10-business-continuity", "edgar-ex10-ip-noninfringement-warranty"):
            rc = IX["positions"][pid]["reader_check"]
            self.assertGreaterEqual(rc["full_read_present"], qm.MIN_RECALL_POSITIVES, pid)
            self.assertGreaterEqual(rc["full_read_recall"], qm.MIN_RECALL, pid)
            self.assertIn("read whole without the screen", IX["positions"][pid]["caveat"], pid)
        for pid in screened:
            p = IX["positions"][pid]
            rc = p["reader_check"]
            self.assertTrue((rc["full_read_present"] or 0) < qm.MIN_RECALL_POSITIVES
                            or rc["full_read_recall"] < qm.MIN_RECALL, pid)
            for stratum in p["strata"]:
                d, _rc = qm.build_query_payload(IX, pid, p, stratum)
                if d["gate"] != "OK":
                    continue
                self.assertEqual((d["floor"], d["floor_kind"]), (True, "screened"))
                # below 'standard' a floor supports no minority claim and hands no one leverage on it
                self.assertIn(d["negotiation_band"], ("standard-ask", "floor-common", "floor-only"))
                self.assertNotIn("minority position", d["negotiation_read"])
                for posture in ("ask", "resist"):
                    pb = d["postures"][posture]
                    self.assertNotIn("minority position", pb["read"])
                    self.assertNotIn(pb["leverage"], ("weak", "strong") if d["negotiation_band"] != "standard-ask" else ())
        _rc, out = run("query", "edgar-ex10-step-in")
        self.assertIn("SCREENED PREVALENCE (a FLOOR)", out)
        self.assertIn("had found only 37%", out)
        self.assertIn("LEVERAGE  NO CALL", out)
        self.assertNotIn("GENUINE ASK", out)
        self.assertNotIn("STRONG GROUND", run("query", "edgar-ex10-step-in", "--posture", "resist")[1])
        self.assertIn("tested on only 6 exhibit(s)", run("query", "edgar-ex10-price-benchmarking")[1])
        # a reading whose recall was measured on enough positives, and is high enough, is an estimate again
        self.assertIsNone(qm.floor_kind(IX, IX["positions"]["edgar-ex10-business-continuity"]))
        p = copy.deepcopy(IX["positions"]["edgar-ex10-business-continuity"])
        p["reader_check"]["full_read_recall"] = 0.5
        self.assertEqual(qm.floor_kind(IX, p), "screened")
        # the declared corpus is still the other sort of floor, with its own words
        self.assertEqual({qm.floor_kind(IX, p) for p in IX["positions"].values()
                          if qm.measurement_of(IX, p) == "declared"}, {"declared"})
        self.assertIn("declared", qm.floor_figure(IX, next(p for p in IX["positions"].values()
                                                           if qm.measurement_of(IX, p) == "declared"), 0.1, 100))

    def test_filed_2022_onward_is_split_by_the_year_signed(self):
        split = [cid for cid, c in IX["corpora"].items() if "signed-pre-2022" in c["strata_definitions"]]
        self.assertEqual(len(split), 15)
        for cid in split:
            c = IX["corpora"][cid]
            self.assertIn("filed 2022 onward", c["name"], cid)
            self.assertTrue(any("FILED, not when the agreement was signed" in n for n in c["calibration_notes"]), cid)
        for pid, p in IX["positions"].items():
            if p["corpus"] not in split:
                continue
            self.assertIn("filed 2022 onward", p["short_description"], pid)
            self.assertLessEqual({"signed-2022-plus", "signed-pre-2022"}, set(p["strata"]), pid)
            if p["kind"] == "presence":
                a, post, pre = (p["strata"][k] for k in ("all", "signed-2022-plus", "signed-pre-2022"))
                # the two halves never hold more than the whole: undated agreements are in neither
                self.assertLessEqual(post["n"] + pre["n"], a["n"], pid)
                self.assertLessEqual(post["present"] + pre["present"], a["present"], pid)
        base = IX["positions"]["edgar-ex10-cap-on-liability"]["strata"]
        self.assertEqual((base["signed-2022-plus"]["n"], base["signed-pre-2022"]["n"]), (196, 63))
        _rc, out = run("query", "edgar-ex10-early-termination-for-convenience")
        self.assertIn("DIVERGENCE  stratum 'signed-pre-2022' differs materially", out)


class Retrieval(unittest.TestCase):
    """tests/fixtures/retrieval-cases.yaml: what a phrasing must resolve to, with and without a
    deal context. Retrieval changes no figure, so a row names positions and gates only."""

    @classmethod
    def setUpClass(cls):
        import yaml
        with open(os.path.join(ROOT, "tests", "fixtures", "retrieval-cases.yaml")) as f:
            cls.cases = yaml.safe_load(f)["cases"]

    def test_every_case_resolves_as_recorded(self):
        self.assertGreaterEqual(len(self.cases), 30)
        codes = {"OK": 0, "LENSES": 0, "AMBIGUOUS": 3, "KNOWN_GAP": 2, "NO_MATCH": 2}
        for c in self.cases:
            tag = f"{c['term']!r} context={c.get('context')}"
            args = ["query", c["term"], "--json"] + (["--context", c["context"]] if c.get("context") else [])
            rc, out = run(*args)
            d = json.loads(out)
            self.assertEqual(rc, codes[c["gate"]], tag)
            if c["gate"] in ("KNOWN_GAP", "NO_MATCH"):
                self.assertEqual(d["gate"], "NO_MATCH", tag)
                self.assertEqual((d.get("known_gap") or {}).get("id"), c.get("gap"), tag)
                continue
            got = [d["position"]] if "position" in d else [m["position"] for m in d["matches"]]
            if c["gate"] == "OK":
                self.assertEqual(len(got), 1, tag)
            else:
                self.assertEqual(d["gate"], c["gate"], tag)
            if "is" in c:
                self.assertEqual(sorted(got), sorted(c["is"]), tag)
            for pid in c.get("has", []):
                self.assertIn(pid, got, tag)
            for pid in c.get("not", []):
                self.assertNotIn(pid, got, tag)
            for pid in got + c.get("not", []):
                self.assertIn(pid, IX["positions"], tag)

    def test_lenses_gate_lists_gated_figures_and_says_they_do_not_compare(self):
        rc, out = run("query", "governing law")
        self.assertEqual(rc, 0)
        self.assertTrue(out.startswith("LENSES: "))
        self.assertIn("NOT directly comparable", out)
        d = json.loads(run("query", "SLA uptime", "--json")[1])
        self.assertEqual((d["gate"], d["concept"]), ("LENSES", "uptime-percentage"))
        # a lens below its gate stays gated inside the list
        self.assertTrue(any(m["summary"].startswith("INSUFFICIENT") for m in d["matches"]))
        self.assertTrue(set(d) & FIGURE_KEYS == set())

    def test_context_never_changes_a_figure(self):
        # a phrase only CUAD's lens carries: the context finds the signed lens on the same provision
        plain = json.loads(run("query", "edgar-ex10-early-termination-for-convenience", "--json")[1])
        ctx = json.loads(run("query", "convenience termination", "--json", "--context", "signed")[1])
        self.assertIn("edgar-ex10-early-termination-for-convenience", ctx.pop("context_note"))
        self.assertEqual(ctx.pop("context"), "signed")
        self.assertEqual(ctx, plain)
        # every corpus of the bundled index sits in a context, and every context holds a corpus
        for cid in IX["corpora"]:
            pid = next(p for p, v in IX["positions"].items() if v["corpus"] == cid)
            self.assertTrue(any(qm.in_context(IX, pid, c) for c in qm.CONTEXTS), cid)
        for c in qm.CONTEXTS:
            self.assertTrue(any(qm.in_context(IX, p, c) for p in IX["positions"]), c)

    def test_an_ambiguous_term_names_how_to_narrow_it_and_a_gap_beside_it(self):
        rc, out = run("query", "escrow")
        self.assertEqual(rc, 3)
        self.assertIn("NARROW  --context", out)
        self.assertIn("KNOWN GAP NEARBY  ma-private-deal-sizes", out)
        d = json.loads(run("query", "escrow", "--json")[1])
        self.assertIn("ma", d["narrow_with_context"])
        self.assertEqual(d["known_gaps_nearby"][0]["id"], "ma-private-deal-sizes")

    def test_a_provision_is_not_crowded_out_by_its_details_or_by_mentions(self):
        # the six details of the clause, and a position whose definition only excludes it, stay out
        hits = qm.resolve(IX, "force majeure")
        self.assertEqual(set(hits), {"maud-mae-carveout-war-fm", "ledgar-force-majeure", "edgar-ex10-force-majeure"})
        # a detail is reached by its own words
        self.assertEqual(qm.resolve(IX, "force majeure notice"), ["edgar-ex10-force-majeure-notice-required"])
        self.assertEqual(run("query", "force majeure", "--context", "signed")[0], 0)


class LensAwareBrief(unittest.TestCase):
    """`brief --context`, the closer-fit lens, and a lens the gate withholds (v0.34.0)."""

    def rows(self, *args):
        rc, out = run("brief", *args, "--json")
        d = json.loads(out)
        return rc, d, {r["input"]: r for r in d["rows"]}

    def test_a_context_narrows_a_row_as_it_narrows_a_query_and_changes_no_figure(self):
        rc, d, r = self.rows("--ask", "audit rights", "--ask", "termination for convenience",
                             "--ask", "renewal notice=90 days", "--context", "signed")
        self.assertEqual((rc, d["context"]), (0, "signed"))
        self.assertEqual(r["audit rights"]["position"], "edgar-ex10-audit-rights")
        self.assertEqual(r["termination for convenience"]["position"],
                         "edgar-ex10-early-termination-for-convenience")
        self.assertIn("in context 'signed'", r["termination for convenience"]["context_note"])
        self.assertEqual(r["renewal notice=90 days"]["position"], "edgar-ex10-renewal-notice-magnitude")
        # the figure is the one the position gives by its id, with no context
        _, _, plain = self.rows("--ask", "edgar-ex10-audit-rights")
        for k in ("prevalence", "wilson95", "n", "leverage"):
            self.assertEqual(r["audit rights"][k], plain["edgar-ex10-audit-rights"][k])
        self.assertIn("CONTEXT  signed", run("brief", "--ask", "audit rights", "--context", "signed")[1])

    def test_lenses_that_each_state_a_figure_stay_the_users_choice(self):
        rc, _d, r = self.rows("--ask", "renewal notice=90 days")
        row = r["renewal notice=90 days"]
        self.assertEqual((rc, row["gate"], row["concept"]), (5, "AMBIGUOUS", "renewal-notice-period"))
        self.assertIn("signed", row["narrow_with_context"])
        self.assertIn("--context", run("brief", "--ask", "renewal notice=90 days")[1])

    def test_one_closer_fit_lens_is_followed_and_named(self):
        _, _, r = self.rows("--ask", "audit rights")
        row = r["audit rights"]
        self.assertEqual(row["position"], "edgar-ex10-audit-rights")
        self.assertEqual(row["followed_from"]["position"], "cuad-audit-rights")
        # several closer lenses and no context: nothing is chosen, the row keeps its no-call
        _, _, r = self.rows("--ask", "cuad-cap-on-liability")
        self.assertEqual(r["cuad-cap-on-liability"]["position"], "cuad-cap-on-liability")
        self.assertNotIn("followed_from", r["cuad-cap-on-liability"])
        _, _, r = self.rows("--ask", "cuad-cap-on-liability", "--context", "vendor")
        self.assertEqual(r["cuad-cap-on-liability"]["position"], "vendor-liability-cap")

    def test_a_withheld_lens_is_never_a_choice_and_never_a_silent_swap(self):
        gated = "edgar-tech-breach-notification-magnitude"
        self.assertFalse(qm._states_a_figure(IX, gated, "all"), "fixture: this lens now clears the gate")
        # by name: the one lens that can state a figure answers, and the row names the other
        _, _, r = self.rows("--ask", "data breach notification=72 hours")
        row = r["data breach notification=72 hours"]
        self.assertEqual(row["position"], "vendor-breach-notification-magnitude")
        self.assertEqual(row["lens_fallback"]["no_figure"], [gated])
        self.assertIn("the only lens on this provision that can state a figure",
                      run("brief", "--ask", "data breach notification=72 hours")[1])
        # asked of the withheld lens itself: no figure, exit 5, and a pointer that is not a figure of its own
        rc, _d, r = self.rows("--ask", gated + "=72 hours")
        self.assertEqual((rc, r[gated + "=72 hours"]["gate"]), (5, "INSUFFICIENT"))
        self.assertNotIn("p50", r[gated + "=72 hours"])
        self.assertEqual(r[gated + "=72 hours"]["other_lenses"][0]["position"],
                         "vendor-breach-notification-magnitude")

    def test_a_bare_term_reads_the_provision_not_its_details(self):
        _, _, r = self.rows("--ask", "SLA credits", "--context", "signed")
        self.assertEqual(r["SLA credits"]["position"], "edgar-tech-sla-credits")
        self.assertEqual(r["SLA credits"]["details_not_shown"], ["edgar-tech-sla-credits-sole-remedy"])


class PartyDirection(unittest.TestCase):
    def test_direction_positions_resolve_and_check(self):
        self.assertEqual(qm.resolve(IX, "mutual cap"), ["edgar-tech-cap-protects"])
        self.assertEqual(qm.resolve(IX, "one-way indemnity"), ["edgar-tech-indemnity-direction"])
        # the plain question about a cap is not rerouted to its direction
        self.assertNotIn("edgar-tech-cap-protects", qm.resolve(IX, "limitation of liability"))
        rc, out = run("check", "edgar-tech-cap-protects", "supplier only")
        self.assertEqual(rc, 0)
        self.assertIn("'supplier-only'", out)


class IssuesListInWords(unittest.TestCase):
    """The seat, the magnitude links and the one-provision answer (v0.35.0). None of them is a
    figure: each only decides what a search finds or which side a row starts on."""

    def test_party_direction_names_real_positions_and_two_sides_only(self):
        with open(os.path.join(ROOT, "data", "party-direction.yaml"), encoding="utf-8") as f:
            doc = qm.yaml.safe_load(f)
        for key in ("favours", "higher_favours"):
            self.assertTrue(doc[key])
            for pid, side in doc[key].items():
                self.assertIn(pid, IX["positions"], f"{key}: {pid} is not in the index")
                self.assertIn(side, ("supplier", "customer"), f"{key}: {pid}")
        for pid in doc["higher_favours"]:
            self.assertEqual(IX["positions"][pid]["kind"], "distribution", pid)
        for pid in doc["favours"]:
            self.assertNotEqual(IX["positions"][pid]["kind"], "distribution", pid)

    def test_the_seat_reads_the_vendor_view_as_the_supplier(self):
        favours, higher = qm.load_party_direction()
        self.assertEqual(favours["vendor-liability-cap"], "supplier")
        self.assertEqual(favours["vendor-customer-tfc"], "customer")
        self.assertEqual(favours["edgar-tech-supercap"], "customer")
        self.assertEqual(higher["vendor-sla-uptime-magnitude"], "customer")
        self.assertEqual(set(favours.values()) | set(higher.values()), {"supplier", "customer"})

    def test_the_page_carries_the_side_and_never_a_figure_from_it(self):
        with open(bw.DEFAULT_OUT, encoding="utf-8") as f:
            data = json.loads(f.read().split('id="mpl-data">', 1)[1].split("</script>", 1)[0])
        by_id = {p["id"]: p for p in data["positions"]}
        self.assertEqual(by_id["vendor-suspension-right"]["side"], "supplier")
        self.assertEqual(by_id["edgar-ex10-early-termination-for-convenience-customer"]["side"], "customer")
        self.assertEqual(by_id["edgar-ex10-renewal-notice-magnitude"]["higher"], "supplier")
        self.assertNotIn("side", by_id["cuad-anti-assignment"])
        # a curated link takes a provision to the magnitude that puts a number on it
        self.assertIn("vendor-cap-lookback-magnitude", by_id["vendor-liability-cap"]["related"])
        self.assertIn("vendor-renewal-notice-magnitude", by_id["vendor-auto-renewal"]["related"])

    def test_a_term_that_names_one_provision_lists_it_first_and_stays_a_question(self):
        for extra in ([], ["--context", "services"]):
            rc, out = run("query", "liability cap", "--json", *extra)
            d = json.loads(out)
            self.assertEqual((rc, d["gate"]), (3, "AMBIGUOUS"))
            self.assertEqual(set(d["named_outright"]),
                             {"cuad-cap-on-liability", "vendor-liability-cap", "edgar-ex10-cap-on-liability"})
            self.assertIn("vendor-cap-lookback-magnitude", {m["position"] for m in d["matches"]})
        rc, out = run("query", "liability cap", "--context", "services")
        self.assertEqual(rc, 3)
        self.assertLess(out.index("THE PROVISION ITSELF"), out.index("vendor-liability-cap:"))
        self.assertLess(out.index("ITS DETAILS AND NEIGHBOURS"), out.index("vendor-cap-basis:"))
        # nothing is grouped where no candidate is named outright
        rc, out = run("query", "sla", "--json")
        self.assertEqual((rc, json.loads(out)["gate"]), (3, "AMBIGUOUS"))
        self.assertNotIn("named_outright", json.loads(out))

    def test_plain_words_reach_a_position(self):
        self.assertIn("cuad-cap-on-liability", qm.resolve(IX, "lost profits"))
        self.assertEqual(qm.resolve(IX, "price lock"), ["vendor-renewal-price-increase-cap"])

    def test_an_award_date_after_the_build_is_marked_and_gives_no_year(self):
        ix = {"built": "2026-12-24"}
        self.assertEqual(bw.award_date("2025-03-01", ix), ("2025-03-01", 2025))
        text, year = bw.award_date("2028-08-10", ix)
        self.assertIsNone(year)
        self.assertIn("as published", text)
        self.assertEqual(bw.award_date(None, ix), ("", None))


if __name__ == "__main__":
    unittest.main()
