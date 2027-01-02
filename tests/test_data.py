# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""Data audit: the shipped index must be arithmetically self-consistent and reproducible.

    python3 -m unittest discover tests

The first two classes need no network. `FromSource` rebuilds the expert-annotated corpora
from raw data and is skipped unless the raw files are supplied:

    MPL_CNLI_DIR=.../contract-nli MPL_CUAD_JSON=.../CUADv1.json MPL_MAUD_CSV=.../main.csv \\
        python3 -m unittest tests.test_data
"""
import collections
import contextlib
import datetime
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPTS = os.path.join(ROOT, "scripts")
with open(os.path.join(ROOT, "data", "market-index.yaml")) as f:
    IX = yaml.safe_load(f)
P, C = IX["positions"], IX["corpora"]


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def build(script, *args):
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args],
                       capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(f"{script} failed: {r.stderr[-400:] or r.stdout[-400:]}")


class IndexArithmetic(unittest.TestCase):
    def assertNear(self, a, b, tag):
        self.assertLessEqual(abs(a - b), 0.00011, tag)

    def test_prevalence_and_wilson_recompute(self):
        for pid, p in P.items():
            for sn, s in p["strata"].items():
                tag = f"{pid}/{sn}"
                if p["kind"] == "presence":
                    pairs = [(s["present"], s["prevalence"], s["wilson95"])]
                elif p["kind"] == "presence-nli":
                    pairs = [(s["entailed"], s["prevalence_entailed"], s["wilson95_entailed"]),
                             (s["entailed"] + s["contradicted"], s["prevalence_addressed"],
                              s["wilson95_addressed"])]
                else:
                    continue
                for k, prev, ci in pairs:
                    if not s["n"]:
                        continue
                    lo, hi = wilson(k, s["n"])
                    self.assertNear(prev, k / s["n"], tag)
                    self.assertNear(ci[0], lo, tag)
                    self.assertNear(ci[1], hi, tag)

    def test_denominators_account_for_every_document(self):
        """n plus every reported exclusion equals the corpus size on the 'all' stratum."""
        excl = ("unclear_excluded", "not_applicable", "not_assessed", "no_provision",
                "multiple_excluded", "unparsed_excluded")
        for pid, p in P.items():
            if p["kind"] == "distribution" or pid in ("vendor-cap-basis", "vendor-governing-law"):
                continue  # vendor categoricals are conditional and do not itemise exclusions
            a = p["strata"]["all"]
            self.assertEqual(a["n"] + sum(a.get(k, 0) for k in excl),
                             C[p["corpus"]]["n_documents"], pid)

    def test_strata(self):
        for pid, p in P.items():
            a = p["strata"]["all"]
            for sn, s in p["strata"].items():
                self.assertIn(sn, C[p["corpus"]]["strata_definitions"], f"{pid}/{sn}")
                for key in ("n", "present", "entailed", "n_present", "n_parsed"):
                    if key in s and key in a:
                        self.assertLessEqual(s[key], a[key], f"{pid}/{sn}/{key}")
            if p["corpus"] == "contractnli-v1":  # web-form + sec-filed partition the corpus
                w, e = p["strata"]["web-form"], p["strata"]["sec-filed"]
                for key in ("n", "entailed", "contradicted", "silent"):
                    self.assertEqual(w[key] + e[key], a[key], f"{pid}/{key}")

    def test_distributions(self):
        for pid, p in P.items():
            if p["kind"] != "distribution":
                continue
            src = p.get("source_presence_position")
            for sn, s in p["strata"].items():
                tag = f"{pid}/{sn}"
                if src and sn in P[src]["strata"]:
                    self.assertEqual(s["n_present"], P[src]["strata"][sn]["present"], tag)
                if not s["n_parsed"]:
                    continue
                self.assertTrue(s["min"] <= s["p25"] <= s["p50"] <= s["p75"] <= s["max"], tag)
                self.assertNear(s["coverage"], s["n_parsed"] / s["n_present"], tag)
                tv = s.get("top_values") or []
                self.assertLessEqual(sum(k for _, k in tv), s["n_parsed"], tag)
                for v, k in tv:
                    self.assertTrue(s["min"] <= v <= s["max"] and k >= 2, tag)
                # the focal table cannot contradict the quartiles it sits beside
                n = s["n_parsed"]
                self.assertLessEqual(sum(k for v, k in tv if v < s["p25"]), 0.25 * n + 1, tag)
                self.assertLessEqual(sum(k for v, k in tv if v > s["p75"]), 0.25 * n + 1, tag)
                self.assertLessEqual(sum(k for v, k in tv if v < s["p50"]), 0.5 * n + 1, tag)
                self.assertLessEqual(sum(k for v, k in tv if v > s["p50"]), 0.5 * n + 1, tag)

    def test_links_resolve(self):
        for pid, p in P.items():
            for k in ("see_also", "source_presence_position"):
                if p.get(k):
                    self.assertIn(p[k], P, f"{pid}.{k}")
        for name in ("aliases", "concepts"):
            with open(os.path.join(ROOT, "data", f"{name}.yaml")) as f:
                d = yaml.safe_load(f)[name]
            ids = d if name == "aliases" else [x for v in d.values() for x in v]
            for pid in ids:
                self.assertIn(pid, P, f"{name}: {pid}")


class VendorCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "data", "vendor-corpus.yaml")) as f:
            cls.recs = yaml.safe_load(f)["vendors"]

    def test_read_supplement_is_not_scored_absent(self):
        """A DPA or SLA that was read as a supplement exists, so the field that asks whether
        the terms link or contain one cannot be `absent` (2026-11-29 audit: two records were)."""
        for v in self.recs:
            names = {s["name"] for s in v.get("supplements", [])}
            f = v["fields"]
            for sup, field in (("dpa", "dpa_available"), ("sla", "sla_commitment")):
                if sup in names:
                    self.assertNotEqual((f.get(field) or {}).get("status"), "absent",
                                        f"{v['vendor']}: {sup} supplement read but {field} absent")
            if (f.get("liability_cap") or {}).get("status") != "present":
                self.assertIsNone(f.get("cap_basis"), v["vendor"])

    def test_record_integrity(self):
        names = collections.Counter(v["vendor"].lower() for v in self.recs)
        urls = collections.Counter(v["url"] for v in self.recs)
        self.assertEqual([k for k, c in names.items() if c > 1], [])
        self.assertEqual([k for k, c in urls.items() if c > 1], [])
        for v in self.recs:
            n = v["vendor"]
            self.assertTrue(str(v["url"]).startswith("https://"), n)
            self.assertLessEqual(datetime.date.fromisoformat(str(v["harvested"])),
                                 datetime.date.today(), n)
            f = v["fields"]
            for k, x in f.items():
                if not (isinstance(x, dict) and "status" in x):
                    continue
                self.assertIn(x["status"], ("present", "absent", "unclear", "not-applicable"),
                              f"{n}.{k}")
                if x["status"] == "present":  # every 'present' carries its evidentiary quote
                    self.assertGreaterEqual(len(str(x.get("quote", "")).strip()), 15, f"{n}.{k}")
                if x["status"] == "absent":   # truncation rule: 'absent' requires a full read
                    self.assertFalse(v.get("truncated"), f"{n}.{k} absent in a truncated read")
            cap = f.get("liability_cap", {}).get("status")
            self.assertEqual(f.get("cap_basis") is not None, cap == "present", n)
            self.assertIn(v["segment"], ("enterprise", "self-serve", "prosumer"), n)
            self.assertIsInstance(v["ai_product"], bool, n)
            # field set v2 is all-or-nothing per record; AI-only fields follow ai_product
            v2 = ("customer_data_training", "output_ownership", "output_ip_indemnity",
                  "liability_supercap", "sla_commitment", "sla_credits_sole_remedy",
                  "breach_notification", "suspension_right", "renewal_price_increase_cap",
                  "model_deprecation_notice", "beta_carveout", "subprocessor_notice",
                  "subprocessor_objection", "data_deletion_at_exit", "customer_audit_right",
                  "audit_reports")
            self.assertEqual({k in f for k in v2}, {bool(v.get("v2_assessed"))}, n)
            if v.get("v2_assessed"):
                for k in ("output_ownership", "output_ip_indemnity", "model_deprecation_notice"):
                    self.assertEqual(f[k]["status"] == "not-applicable", not v["ai_product"],
                                     f"{n}.{k}")
                t = f["customer_data_training"]
                if t["value"] not in ("not-addressed", "unclear"):
                    self.assertGreaterEqual(len(str(t.get("quote", "")).strip()), 15, n)

    def test_termination_group_is_staged(self):
        """The termination terms (rules of 2026-12-06) are read from the main terms alone: no
        record carries them until the reading is collected, then every v2-assessed record does,
        and the index carries their positions exactly when the corpus carries the fields."""
        sys.path.insert(0, SCRIPTS)
        import build_index_vendor as biv
        group = biv.staged_fields("term")
        self.assertEqual(group, ["customer_termination_for_cause", "cure_period",
                                 "refund_on_termination_for_cause", "vendor_termination_for_convenience"])
        pids = [biv.pid_of(k) for k in group] + [s[0] for s in biv.TERM_NUMERIC.values()]
        carried = [v for v in self.recs if "customer_termination_for_cause" in v["fields"]]
        self.assertIn(len(carried), (0, sum(1 for v in self.recs if v.get("v2_assessed"))))
        self.assertEqual({p in P for p in pids}, {bool(carried)})
        for v in self.recs:
            n, f = v["vendor"], v["fields"]
            self.assertEqual({k in f for k in group}, {bool(carried)}, n)
            if not carried:
                self.assertNotIn("termination_terms", v, n)
                self.assertNotIn("cure_period_days", f, n)
                continue
            cause = f["customer_termination_for_cause"]["status"]
            self.assertEqual(f["refund_on_termination_for_cause"]["status"] == "not-applicable",
                             cause != "present", n)
            if not v.get("termination_terms"):        # not read: unclear, the refund by its rule
                self.assertEqual({f[k]["status"] for k in group if k != "refund_on_termination_for_cause"},
                                 {"unclear"}, n)
            for k in group:
                if f[k]["status"] == "present":
                    self.assertEqual(f[k].get("quote_source"), "main", f"{n}.{k}")
            if "cure_period_days" in f:
                self.assertEqual(f["cure_period"]["status"], "present", n)
                self.assertTrue(0 <= f["cure_period_days"] <= 365, n)

    def test_data_use_group_is_staged(self):
        """The data, feedback and usage terms (rules of 2027-01-01) are read from the main terms
        alone, as fetched that day: every v2-assessed record carries the six fields or none does,
        a record whose terms were not read is unclear throughout, the period stands only beside
        a present export right, and the positions are in the index exactly when the fields are."""
        sys.path.insert(0, SCRIPTS)
        import build_index_vendor as biv
        group = biv.staged_fields("data")
        self.assertEqual(group, ["customer_data_ownership", "usage_data_rights", "feedback_licence",
                                 "overage_fees", "acceptable_use_policy", "data_export_at_exit"])
        with open(os.path.join(ROOT, "data", "vendor-reader-audit.json")) as f:
            failed = set(json.load(f)["failed"])
        carried = [v for v in self.recs if group[0] in v["fields"]]
        self.assertIn(len(carried), (0, sum(1 for v in self.recs if v.get("v2_assessed"))))
        for k in group:
            self.assertEqual(biv.pid_of(k) in P, bool(carried) and k not in failed, k)
        for num, spec in biv.DATA_NUMERIC.items():
            self.assertEqual(spec[0] in P, bool(carried) and not {num, spec[3]} & failed, num)
        for v in self.recs:
            n, f = v["vendor"], v["fields"]
            self.assertEqual({k in f for k in group}, {bool(carried)}, n)
            block = v.get("data_use_terms")
            if not carried:
                self.assertIsNone(block, n)
                self.assertNotIn("data_retrieval_days", f, n)
                continue
            if not block:                      # not read: unclear throughout, and no period
                self.assertEqual({f[k]["status"] for k in group}, {"unclear"}, n)
                self.assertNotIn("data_retrieval_days", f, n)
                continue
            self.assertRegex(block["sha256"], r"^[0-9a-f]{64}$", n)
            self.assertTrue(block["read"] and block["reader"] and block["source"], n)
            for k in group:
                self.assertIn(f[k]["status"], ("present", "absent", "unclear"), f"{n}.{k}")
                if f[k]["status"] == "present":
                    self.assertEqual(f[k].get("quote_source"), "main", f"{n}.{k}")
                    self.assertGreaterEqual(len(f[k]["quote"]), 40, f"{n}.{k}")
            if "data_retrieval_days" in f:
                self.assertEqual(f["data_export_at_exit"]["status"], "present", n)
                self.assertTrue(0 <= f["data_retrieval_days"] <= 365, n)
        if carried:
            read = sum(1 for v in self.recs if v.get("data_use_terms"))
            for k in group:
                if biv.pid_of(k) in P:
                    p = P[biv.pid_of(k)]
                    self.assertIn(f"of the {read} read", p["caveat"], k)
                    self.assertNotIn("added after the second reading was drawn", p["caveat"], k)
                    a = p["strata"]["all"]
                    self.assertEqual(a["n"] + a["unclear_excluded"], len(carried), k)

    def test_a_failed_data_use_field_builds_no_position(self):
        """A data, feedback or usage field that fails its second reading is withheld with the
        period that hangs on it; every other figure stays; a failure anywhere else stops the build."""
        import shutil
        sys.path.insert(0, SCRIPTS)
        import build_index_vendor as biv
        if "data_export_at_exit" not in self.recs[0]["fields"]:
            self.skipTest("the corpus does not carry the data-use fields")
        with tempfile.TemporaryDirectory() as tmp:
            for name in os.listdir(os.path.join(ROOT, "data")):
                if name.startswith("vendor-"):
                    shutil.copy(os.path.join(ROOT, "data", name), tmp)
            apath = os.path.join(tmp, "vendor-reader-audit.json")
            with open(apath) as f:
                audit = json.load(f)
            shipped = set(audit["failed"])

            def built(failed):
                audit["failed"] = sorted(failed)
                with open(apath, "w") as f:
                    json.dump(audit, f)
                out = os.path.join(tmp, "v.yaml")
                with contextlib.redirect_stdout(io.StringIO()):
                    biv.build(os.path.join(tmp, "vendor-corpus.yaml"), out)
                with open(out) as f:
                    return yaml.safe_load(f)["positions"]
            whole = built(shipped)
            less = built(shipped | {"data_export_at_exit"})
            self.assertEqual(set(whole) - set(less),
                             {"vendor-data-export-at-exit", "vendor-data-retrieval-magnitude"} & set(whole))
            self.assertTrue(set(whole) - set(less))
            for pid, p in less.items():
                self.assertEqual(p["strata"], whole[pid]["strata"], pid)
            with self.assertRaises(SystemExit):
                built(shipped | {"liability_cap"})

    def test_termination_positions_appear_with_the_fields(self):
        """On a copy of the corpus given the termination fields (invented answers), the builder
        adds the five positions and leaves every other figure as it was; a partial group, a
        refund that ignores the cause right, or a period beside no cure right fails."""
        import copy
        sys.path.insert(0, SCRIPTS)
        import build_index_vendor as biv
        recs = copy.deepcopy(self.recs)
        if "customer_termination_for_cause" in recs[0]["fields"]:
            self.skipTest("the corpus carries the termination fields: test_termination_group_is_staged covers it")
        q = "Either party may terminate this Agreement if the other party materially breaches it"
        for i, r in enumerate(recs):
            cause = i % 3 != 0
            r["fields"].update({
                "customer_termination_for_cause": {"status": "present", "quote": q, "quote_source": "main"}
                if cause else {"status": "absent"},
                "cure_period": {"status": "present", "quote": "uncured thirty (30) days after written notice",
                                "quote_source": "main"} if i % 2 else {"status": "unclear"},
                "refund_on_termination_for_cause": {"status": "absent" if cause else "not-applicable"},
                "vendor_termination_for_convenience": {"status": "absent"}})
            if i % 2:
                r["fields"]["cure_period_days"] = 30
            r["termination_terms"] = {"read": "2026-12-06"}
        biv.validate(recs)
        for breakage in (lambda r: r["fields"].pop("cure_period"),
                         lambda r: r["fields"].update(refund_on_termination_for_cause={"status": "absent"},
                                                      customer_termination_for_cause={"status": "unclear"}),
                         lambda r: r["fields"].update(cure_period={"status": "absent"}, cure_period_days=30)):
            bad = copy.deepcopy(recs)
            breakage(bad[1])
            with self.assertRaises(SystemExit):
                biv.validate(bad)
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, "vendor-corpus.yaml"), os.path.join(d, "out.yaml")
            for name in ("reference-forms.yaml", "signed-agreements.yaml", "vendor-reader-audit.json"):
                with open(os.path.join(ROOT, "data", name), "rb") as a, open(os.path.join(d, name), "wb") as b:
                    b.write(a.read())
            with open(src, "w") as fh:
                yaml.safe_dump({"vendors": recs}, fh, sort_keys=False)
            with contextlib.redirect_stdout(io.StringIO()):
                biv.build(src, out)
            with open(out) as fh:
                got = yaml.safe_load(fh)["positions"]
        shipped = {pid: p for pid, p in P.items() if p["corpus"] == "vendor-terms-v1"}
        new = sorted(set(got) - set(shipped))
        self.assertEqual(new, sorted([biv.pid_of(k) for k in biv.staged_fields("term")]
                                     + [s[0] for s in biv.TERM_NUMERIC.values()]))
        self.assertEqual(set(shipped) - set(got), set())
        for pid in shipped:
            self.assertEqual(got[pid]["strata"], shipped[pid]["strata"], pid)
        cp = got["vendor-cure-period"]["strata"]["all"]
        self.assertEqual((cp["present"], cp["unclear_excluded"]), (len(recs) // 2, len(recs) - len(recs) // 2))
        refund = got["vendor-breach-termination-refund"]["strata"]["all"]
        self.assertEqual(refund["n"] + refund["not_applicable"], len(recs))
        mag = got["vendor-cure-period-magnitude"]
        self.assertEqual((mag["source_presence_position"], mag["strata"]["all"]["p50"]), ("vendor-cure-period", 30))
        self.assertIn("not part of the second reading", got["vendor-vendor-tfc"]["caveat"])

    def test_named_vendors_match_the_counts(self):
        """Every vendor figure opens into the vendors behind it: the name lists are the same
        records the statistics count, each vendor once, and quotes belong to named vendors."""
        with open(os.path.join(ROOT, "data", "vendor-corpus.yaml")) as f:
            known = {v["vendor"] for v in yaml.safe_load(f)["vendors"]}
        seen = 0
        for pid, p in P.items():
            if p["corpus"] != "vendor-terms-v1":
                self.assertNotIn("vendor_quotes", p, pid)
                continue
            for name, s in p["strata"].items():
                v = s.get("vendors", {})
                flat = [n for ns in v.values() for n in ns]
                self.assertEqual(len(flat), len(set(flat)), f"{pid}/{name}")
                self.assertLessEqual(set(flat), known, f"{pid}/{name}")
                if p["kind"] == "presence":
                    self.assertEqual([len(v.get(k, [])) for k in ("present", "absent", "unclear")],
                                     [s["present"], s["absent"], s["unclear_excluded"]],
                                     f"{pid}/{name}")
                    self.assertEqual(len(v.get("not-applicable", [])), s.get("not_applicable", 0))
                    self.assertEqual(len(v.get("not-assessed", [])), s.get("not_assessed", 0))
                elif p["kind"] == "categorical":
                    self.assertEqual({k: len(ns) for k, ns in v.items()
                                      if k not in ("unclear", "not-assessed")},
                                     s.get("counts", {}), f"{pid}/{name}")
                else:
                    self.assertEqual(len(flat), s["n_parsed"], f"{pid}/{name}")
                seen += bool(flat)
            self.assertLessEqual(set(p.get("vendor_quotes", {})), known, pid)
        self.assertGreater(seen, 0)

    def test_strata_partition_and_reference_forms_stay_out(self):
        """Segments partition the corpus, and no standard form is ever counted as a vendor."""
        n_docs = C["vendor-terms-v1"]["n_documents"]
        self.assertEqual(n_docs, len(self.recs))
        with open(os.path.join(ROOT, "data", "reference-forms.yaml")) as fh:
            forms = yaml.safe_load(fh)["forms"]
        names = {v["vendor"].lower() for v in self.recs}
        for fm in forms:
            self.assertNotIn(fm["form"].lower(), names)
            self.assertEqual(fm["license"], "CC BY 4.0", fm["form"])
            self.assertRegex(fm["commit"], r"^[0-9a-f]{40}$", fm["form"])
        for pid, p in P.items():
            if p["corpus"] != "vendor-terms-v1":
                self.assertNotIn("reference_forms", p, pid)
                continue
            for r in p.get("reference_forms", []):
                self.assertIn(r["form"], [fm["form"] for fm in forms], pid)
            if p["kind"] != "presence":
                continue
            seg = [p["strata"][s] for s in ("segment-enterprise", "segment-self-serve",
                                             "segment-prosumer")]
            for key in ("n", "present", "absent"):
                self.assertEqual(sum(s[key] for s in seg), p["strata"]["all"][key], f"{pid}/{key}")

    def test_index_fragment_reproduces_from_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "v.yaml")
            build("build_index_vendor.py", "--corpus",
                  os.path.join(ROOT, "data", "vendor-corpus.yaml"), "--out", out)
            with open(out) as f:
                built = yaml.safe_load(f)
        frag = built["positions"]
        shipped = {k: v for k, v in P.items() if v["corpus"] == "vendor-terms-v1"}
        self.assertEqual(frag, shipped)
        # the corpus entry too: it lists the signed agreements and reference forms attached
        self.assertEqual(built["corpora"]["vendor-terms-v1"], IX["corpora"]["vendor-terms-v1"])


RAW = {k: os.environ.get(k) for k in ("MPL_CNLI_DIR", "MPL_CUAD_JSON", "MPL_MAUD_CSV")}


@unittest.skipUnless(all(RAW.values()), "raw corpora not supplied (see module docstring)")
class FromSource(unittest.TestCase):
    def test_expert_corpora_rebuild_identically(self):
        with tempfile.TemporaryDirectory() as tmp:
            o = lambda n: os.path.join(tmp, n + ".yaml")  # noqa: E731
            build("build_index_contractnli.py", "--data-dir", RAW["MPL_CNLI_DIR"], "--out", o("a"))
            build("build_index_cuad.py", "--cuad-json", RAW["MPL_CUAD_JSON"], "--out", o("b"))
            build("build_index_cap_classes.py", "--cuad-json", RAW["MPL_CUAD_JSON"], "--out", o("c"))
            build("build_index_maud.py", "--maud-csv", RAW["MPL_MAUD_CSV"], "--out", o("d"))
            rebuilt = {}
            for n in "abcd":
                with open(o(n)) as f:
                    rebuilt.update(yaml.safe_load(f)["positions"])
        # only the four expert-annotated corpora are rebuilt here; the vendor, LEDGAR and
        # 2022-onward EDGAR corpora have their own reproduction tests below
        expert = ("contractnli-v1", "cuad-v1", "cuad-v1-caps", "maud-v1")
        shipped = {k: v for k, v in P.items() if v["corpus"] in expert}
        self.assertEqual(rebuilt, shipped)


class FetchRetry(unittest.TestCase):
    """The corpus download tries a busy host again and gives up at once on anything else."""

    def _run(self, outcomes):
        import importlib.util
        import urllib.error
        from unittest import mock
        spec = importlib.util.spec_from_file_location("fetch_raw_corpora",
                                                      os.path.join(SCRIPTS, "fetch_raw_corpora.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        calls, waits = [], []

        def opener(req, timeout=None):
            o = outcomes[len(calls)]
            calls.append(o)
            if isinstance(o, int):
                raise urllib.error.HTTPError(req.full_url, o, "x", None, None)
            return contextlib.closing(io.BytesIO(o))

        with mock.patch.object(mod.urllib.request, "urlopen", opener), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                return mod.get("https://example.invalid/a", sleep=waits.append), len(calls), waits
            except urllib.error.HTTPError as e:
                return e.code, len(calls), waits

    def test_busy_host_is_tried_again(self):
        self.assertEqual(self._run([503, 503, b"ok"]), (b"ok", 3, [5, 20]))

    def test_gives_up_after_the_last_wait(self):
        self.assertEqual(self._run([503] * 4), (503, 4, [5, 20, 60]))

    def test_not_found_is_not_retried(self):
        self.assertEqual(self._run([404, b"ok"]), (404, 1, []))


class SideLayers(unittest.TestCase):
    """Layers that sit BESIDE the statistics — signed agreements, drafting precedents — must
    never leak into them, and the declared (floor) corpus must never read as an estimate."""

    def test_signed_agreements_are_cases_not_records(self):
        with open(os.path.join(ROOT, "data", "signed-agreements.yaml")) as f:
            ags = yaml.safe_load(f)["agreements"]
        with open(os.path.join(ROOT, "data", "vendor-corpus.yaml")) as f:
            vendors = {v["vendor"] for v in yaml.safe_load(f)["vendors"]}
        names = [a["agreement"] for a in ags]
        self.assertEqual(len(names), len(set(names)))
        for a in ags:
            self.assertNotIn(a["agreement"], vendors)
            self.assertIn(a["kind"], ("vendor-negotiated", "buyer-master", "buyer-paper"))
            if "filing" in a:          # an SEC exhibit must be traceable to its filing
                self.assertTrue(a["filing"]["url"].startswith("https://www.sec.gov/Archives/edgar/data/"))
                self.assertRegex(a["filing"]["accession"], r"^\d{10}-\d{2}-\d{6}$")
            if a.get("corpus_vendor"):     # the opening-vs-signed link must point at a record
                self.assertIn(a["corpus_vendor"], vendors, a["agreement"])
            for k, fv in a["fields"].items():
                if isinstance(fv, dict) and fv.get("status") == "present":
                    self.assertGreaterEqual(len(str(fv.get("quote", ""))), 15, f"{a['agreement']}.{k}")
                if isinstance(fv, dict) and "adopted_in" in fv:
                    self.assertTrue(0 <= fv["adopted_in"] <= a["signed_copies"], k)
        for pid, p in P.items():
            for r in p.get("signed_agreements", []):
                self.assertEqual(p["corpus"], "vendor-terms-v1", pid)
                self.assertIn(r["agreement"], names, pid)

    def test_acord_precedents_point_at_positions(self):
        with open(os.path.join(ROOT, "data", "acord-exemplars.yaml")) as f:
            d = yaml.safe_load(f)
        self.assertEqual(d["source"]["license"], "CC BY 4.0")
        self.assertEqual((d["source"]["n_queries"], d["source"]["n_clauses"]), (114, 3931))
        with open(os.path.join(ROOT, "data", "acord-query-map.yaml")) as f:
            qmap = yaml.safe_load(f)["positions"]
        for pid, precs in d["precedents"].items():
            self.assertIn(pid, P, pid)
            for e in precs:
                self.assertIn(e["query"], qmap[pid], pid)
                self.assertIn(e["stars"], (4, 5), pid)      # only attorney-rated 4-5 star clauses
                self.assertGreater(len(e["text"]), 40, pid)

    def test_declared_corpus_is_a_floor_everywhere(self):
        sys.path.insert(0, SCRIPTS)
        import query_market as qm
        declared = [pid for pid, p in P.items() if C[p["corpus"]]["measurement"] == "declared"]
        self.assertTrue(declared)
        for pid in declared:
            p = P[pid]
            self.assertIn("FLOOR", p["caveat"], pid)
            for sn, s in p["strata"].items():
                self.assertEqual(s["n"], s["present"] + s["absent"], f"{pid}/{sn}")
                q, _ = qm.build_query_payload(IX, pid, p, sn)
                if q["gate"] != "OK":
                    continue
                self.assertTrue(q["floor"], pid)
                # a floor may support 'standard'; below that it supports no minority claim
                self.assertIn(q["negotiation_band"], ("standard-ask", "floor-common", "floor-only"))
                self.assertNotIn(q["postures"]["resist"]["leverage"], ("strong",), f"{pid}/{sn}")
                self.assertNotIn("minority position", q["negotiation_read"], f"{pid}/{sn}")
                if s["prevalence"] < 0.25:
                    self.assertEqual(q["postures"]["ask"]["leverage"], "none", f"{pid}/{sn}")
        # every concept CUAD also labels is withheld unless its measured gap is small
        with open(os.path.join(ROOT, "data", "ledgar-audit.json")) as f:
            audit = json.load(f)
        for pid in audit["withheld_cuad_twins"]:
            self.assertNotIn(pid, P, pid)
        for pid in declared:
            cal = audit["positions"][pid]["cuad_calibration"]
            if cal:
                self.assertLessEqual(cal["false_negative_share"], 0.15, pid)

    def test_ledgar_label_roll_up(self):
        sys.path.insert(0, SCRIPTS)
        import build_index_ledgar as bl
        lm = bl.LabelMap(os.path.join(ROOT, "data", "ledgar-label-map.yaml"))
        con = lambda s: set(lm.concepts_of(bl.lemmas(s)))  # noqa: E731
        self.assertEqual(con("Governing Laws"), {"ledgar-governing-law"})
        self.assertEqual(con("governing law and venue"),
                         {"ledgar-governing-law", "ledgar-jurisdiction-venue"})
        self.assertEqual(con("notices"), {"ledgar-notices"})
        self.assertEqual(con("notice of termination"), set())          # exact-only head
        self.assertEqual(con("tax indemnification"), set())            # excluded run
        self.assertEqual(con("no general solicitation"), set())
        self.assertEqual(con("limited liability company"), set())
        fam = lambda *labs: lm.family_of({bl.lemmas(x) for x in labs})  # noqa: E731
        self.assertEqual(fam("base salary", "vacation", "governing law"), "employment")
        self.assertEqual(fam("grant of option", "vesting", "exercise price"), "equity-award")
        self.assertEqual(fam("governing law", "counterparts"), "other")
        # commercial needs four signals AND the strictly highest score
        self.assertEqual(fam("license grant", "royalty", "territory", "force majeure"), "commercial")
        self.assertEqual(fam("delivery", "order", "exercise price", "warrant", "conversion",
                             "common stock"), "securities-transaction")


class Parsers(unittest.TestCase):
    """Regressions from the 2026-12 data audit: each case is a span the builders once misread."""

    def test_cap_structure_classifier(self):
        sys.path.insert(0, SCRIPTS)
        import build_index_cap_classes as cc
        cls = lambda t: cc.classify_span(t)[0]  # noqa: E731
        # a ceiling beside a consequential-damages waiver is a ceiling
        self.assertEqual(cls("NEITHER PARTY SHALL BE LIABLE FOR CONSEQUENTIAL DAMAGES. EACH PARTY'S "
                             "TOTAL CUMULATIVE LIABILITY WILL NOT EXCEED THE AGGREGATE AMOUNT OF FEES "
                             "AND EXPENSES OWED UNDER THIS AGREEMENT."), "fees-paid-total")
        self.assertEqual(cls("Chase's aggregate liability shall in no event exceed the total "
                             "Commissions paid or payable by Chase to Affiliate."), "fees-paid-total")
        self.assertEqual(cls("total liability in respect of all claims shall not (except in the case of "
                             "claims for personal injury or death) exceed the sum of (pounds)500,000."),
                         "ceiling-unclassified")
        self.assertEqual(cls("Any liability of Agent will be limited in the aggregate to an amount equal "
                             "to twenty four (24) times the monthly administrative fee to be paid by "
                             "Client."), "multiple-of-fees")
        self.assertEqual(cls("each party's total liability is limited to the greater of: (a) [ * ] Euros; "
                             "and (b) [ * ]% of the total payment due"), "redacted-amount")
        # not ceilings: an illustration, a limit on the kind of recovery, a cap on something else
        self.assertEqual(cls("neither party shall be liable for indirect damages, including but not "
                             "limited to loss of profits"), "damages-exclusion-only")
        self.assertEqual(cls("THE LIABILITY OF DELTATHREE FOR DAMAGES IS LIMITED TO, AND WILL NOT EXCEED, "
                             "PRIMECALL'S DIRECT DAMAGES."), "direct-damages-only")
        self.assertEqual(cls("provided further that such fee shall in no event exceed RUB 50 000 000"),
                         "unclassified")
        self.assertEqual(cls("Cremer's liability arising from this Agreement is limited to intentional "
                             "misconduct or gross negligence."), "unclassified")
        c = P["cuad-cap-structure"]["strata"]["all"]["counts"]
        self.assertEqual(sum(c.values()), P["cuad-cap-structure"]["strata"]["all"]["n"])

    def test_duration_parser(self):
        sys.path.insert(0, SCRIPTS)
        import build_index_cuad as bc
        ren = lambda t: bc.parse_duration(t, "months", context_kw=bc.RE_RENEW_KW, bounds=(1, 240))  # noqa: E731
        war = lambda t: bc.parse_duration(t, "months", bounds=(1, 120), day_conv_kw=bc.RE_WARRANT_KW)  # noqa: E731
        self.assertEqual(ren("If the parties are unable to agree upon the terms for renewal at least six "
                             "(6) months prior to the expiration of the Term, Customer may renew this "
                             "Agreement for one (1) twelve month period."), 12)
        self.assertEqual(ren("the agreement shall automatically renew for successive five (5)-year terms, "
                             "unless either Party gives notice at least six (6) months prior to the "
                             "expiration of the then-current Term."), 60)
        self.assertEqual(ren("this Agreement shall be renewed automatically on a five (5) year basis"), 60)
        self.assertEqual(ren("subject to any automatic renewal or extension for one year as required by "
                             "law"), 12)
        self.assertIsNone(ren("this Agreement shall automatically continue in effect until either party "
                              "gives the other at least six (6) months prior written notice of "
                              "termination."))
        self.assertEqual(war("STAAR warrants that, for the period of twelve (12) months from the date of "
                             "delivery, the Products will meet specifications."), 12)
        self.assertEqual(war("Company warrants all Products to be free from defects for a period of "
                             "ninety (90) days from the date of delivery."), 3.0)
        self.assertIsNone(war("The Company warrants that all Products will have a then remaining shelf "
                              "life of at least twelve (12) months."))
        self.assertIsNone(war("APOLLO has the right to reject, via written notification within this "
                              "thirty (30) day period, any shipment that fails to satisfy any warranty."))

    def test_ledgar_overlap_is_same_document(self):
        """A CUAD-LEDGAR pair is one document only at >= 90% provision coverage, one pair per
        LEDGAR contract; and no shipped position rests on a gap measured from too few pairs."""
        with open(os.path.join(ROOT, "data", "ledgar-audit.json")) as f:
            audit = json.load(f)
        m = audit["cuad_overlap_matches"]
        self.assertTrue(m)
        self.assertTrue(all(x["coverage"] >= 0.9 and x["provision_hits"] >= 3 for x in m))
        self.assertEqual(len({x["ledgar_source"] for x in m}), len(m))
        for pid, why in audit["withheld_cuad_twins"].items():
            cal = audit["positions"][pid]["cuad_calibration"]
            self.assertEqual(cal["overlap_documents"], len(m), pid)
            if cal["gold_present"] < 30:
                self.assertIn("not measurable", why, pid)


LEDGAR_RAW = {k: os.environ.get(k) for k in ("MPL_LEDGAR_JSONL", "MPL_CUAD_JSON")}


@unittest.skipUnless(all(LEDGAR_RAW.values()), "LEDGAR raw file not supplied (MPL_LEDGAR_JSONL)")
class LedgarFromSource(unittest.TestCase):
    def test_ledgar_rebuilds_identically(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "l.yaml")
            audit = os.path.join(tmp, "a.json")
            import shutil
            shutil.copy(os.path.join(ROOT, "data", "ledgar-audit.json"), audit)
            build("build_index_ledgar.py", "--jsonl", LEDGAR_RAW["MPL_LEDGAR_JSONL"], "--out", out,
                  "--audit", audit, "--cuad-json", LEDGAR_RAW["MPL_CUAD_JSON"])
            with open(out) as f:
                rebuilt = yaml.safe_load(f)["positions"]
        self.assertEqual(rebuilt, {k: v for k, v in P.items() if v["corpus"] == "ledgar-2016-2019"})


class EdgarCorpora(unittest.TestCase):
    """The pattern-read merger corpus and the two EDGAR manifests. No network: the figures
    must follow from the committed readings, and the readings from the committed manifest."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        d = os.path.join(ROOT, "data")
        with open(os.path.join(d, "edgar-merger-manifest.yaml")) as f:
            cls.merger = yaml.safe_load(f)
        with open(os.path.join(d, "edgar-dpa-manifest.yaml")) as f:
            cls.dpa = yaml.safe_load(f)
        with open(os.path.join(d, "edgar-merger-readings.yaml")) as f:
            cls.readings = yaml.safe_load(f)
        with open(os.path.join(d, "merger-reader-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == "edgar-mergers-2022"}

    def test_unread_frames_are_lists_and_nothing_more(self):
        """The three frames harvested on 2026-12-24 are manifests only: every exhibit is of the
        frame's own exhibit type and form, the counts follow from the rows, and no corpus,
        reading or position is built on them."""
        import harvest_edgar as h
        self.assertFalse(os.path.exists(os.path.join(ROOT, "data", "edgar-fpi-manifest.yaml")))   # stopped at a 429
        for frame, forms in (("rega", ("1-A",)), ("baa", None), ("aup", None)):
            with open(os.path.join(ROOT, "data", f"edgar-{frame}-manifest.yaml")) as f:
                m = yaml.safe_load(f)
            prof, rows = h.PROFILES[frame], m["exhibits"]
            self.assertEqual(m["queries"], prof["queries"])
            self.assertEqual(m["exhibits_listed"], len(rows) + m["exhibits_unreadable"])
            unique = [r for r in rows if "duplicate_of" not in r and "in_manifest" not in r]
            self.assertEqual(m["exhibits_unique"], len(unique))
            self.assertEqual(m["exhibits_counted"], sum(1 for r in unique if "same_form_as" not in r))
            self.assertEqual(sum(m["families"].values()), m["exhibits_counted"])
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
            for r in rows:
                self.assertTrue(r["exhibit"].startswith(prof["exhibit"]), r["id"])
                self.assertGreaterEqual(r["filed"], "2022-01-01")
                if forms:
                    self.assertTrue(r["form"].startswith(forms), r["id"])
            # rega was read twice on 2026-12-24 (services and technology titles only) and is a corpus;
            # the others are not read
            self.assertEqual(bool([c for c in IX["corpora"] if frame in c.split("-")]), frame == "rega")
            self.assertEqual(os.path.exists(os.path.join(ROOT, "data", f"edgar-{frame}-readings.yaml")),
                             frame == "rega")

    def test_rega_readings_and_the_two_checks_behind_its_positions(self):
        """The Regulation A reading: every exhibit read is a counted manifest row of a family the script
        reads, every 'present' carries a quote, the committed audit is what the script computes from the
        committed readings, the pass rule is the EX-10 lens's own, and a field is a position only if it
        passed the CUAD check and the second reading, counted from the first reader's answers."""
        import build_index_ex10_edgar as ex10
        import build_index_rega_edgar as b
        self.addCleanup(b.use, "services")
        for which in ("services", "licence"):
            b.use(which)
            prefix = b.CORPUS_ID[:-len("-2022")]
            with open(b.MANIFEST) as f:
                rows = {r["id"]: r for r in yaml.safe_load(f)["exhibits"]}
            with open(b.READINGS) as f:
                doc = yaml.safe_load(f)
            readings = doc["readings"]
            self.assertEqual(doc["agreements"], len(readings))
            self.assertEqual(len({r["id"] for r in readings}), len(readings))
            for r in readings:
                row = rows[r["id"]]
                self.assertNotIn("duplicate_of", row)
                self.assertNotIn("same_form_as", row)
                self.assertIn(row["family"], b.FAMILIES, r["id"])
                self.assertEqual(set(r["answers"]), set(b.FIELDS), r["id"])
                for key, v in r["answers"].items():
                    if v is True:
                        self.assertTrue(r["quotes"].get(key), (r["id"], key))
            with open(b.AUDIT) as f:
                committed = json.load(f)
            with open(b.CALIBRATION) as f:
                calib = yaml.safe_load(f)["readings"]
            fresh = ex10.audit_of(calib)
            self.assertEqual(committed["fields"], json.loads(json.dumps(fresh["fields"])))
            self.assertEqual(committed["read"]["fields"], json.loads(json.dumps(b.summary()["fields"])))
            self.assertEqual(committed["contracts"], len(calib))
            for key, a in committed["fields"].items():
                self.assertEqual(a["passed"], a["agreement"] >= ex10.PASS_AGREEMENT
                                 and a["expert_yes_total"] >= ex10.MIN_EXPERT_YES, key)
            self.assertEqual(committed["quotes"]["present_answers_quote_not_found"], 0)
            # the second reading: every exhibit and calibration contract again, by another model
            with open(b.SECOND) as f:
                second = yaml.safe_load(f)["readings"]
            with open(b.SECOND_CALIBRATION) as f:
                calib2 = yaml.safe_load(f)["readings"]
            self.assertEqual({r["id"] for r in second}, {r["id"] for r in readings})
            self.assertEqual({r["title"] for r in calib2}, {r["title"] for r in calib})
            self.assertFalse({r["reader_model"] for r in second} & {r["reader_model"] for r in readings})
            for r in second:
                for key, v in r["answers"].items():
                    if v is True:
                        self.assertTrue(r["quotes"].get(key), (r["id"], key))
            sr = committed["second_reading"]
            self.assertEqual(sr, json.loads(json.dumps(b.second_check(committed["passed"]))))
            cuad2 = ex10.audit_of(calib2)["fields"]
            by2 = {r["id"]: r for r in second}
            for key, f2 in sr["fields"].items():
                pairs = [(r["answers"][key], by2[r["id"]]["answers"][key]) for r in readings]
                pairs = [(x, y) for x, y in pairs if x in (True, False) and y in (True, False)]
                self.assertEqual(f2["compared"], len(pairs), key)
                self.assertEqual(f2["pair_agreement"], round(sum(x == y for x, y in pairs) / len(pairs), 4), key)
                self.assertEqual(f2["second_reader_agreement_with_cuad"], cuad2[key]["agreement"], key)
                ok = (f2["pair_agreement"] >= b.PAIR_AGREEMENT
                      and (max(f2["first_yes"], f2["second_yes"]) < b.MIN_FOUND
                           or f2["positive_agreement"] >= b.POSITIVE_AGREEMENT)
                      and cuad2[key]["agreement"] >= b.SECOND_FLOOR)
                self.assertEqual(f2["indexable"], ok and committed["fields"][key]["passed"], key)
            indexable = sorted(k for k, f2 in sr["fields"].items() if f2["indexable"])
            self.assertEqual(sorted(sr["indexable"]), indexable)
            # the corpus is exactly those fields, counted from the first reader over the relationships
            mine = {k: p for k, p in IX["positions"].items() if p["corpus"] == b.CORPUS_ID}
            self.assertEqual(sorted(mine), sorted(f"{prefix}-{k.replace('_', '-')}" for k in indexable))
            units = b.units_of(readings)
            self.assertEqual(C[b.CORPUS_ID]["n_documents"], len(units))
            self.assertGreaterEqual(len(units), ex10.MIN_STRATUM)
            for key in indexable:
                p = mine[f"{prefix}-{key.replace('_', '-')}"]
                self.assertEqual(p["strata"]["all"]["present"], sum(1 for u in units if u["answers"][key] is True))
                self.assertEqual(p["strata"]["all"]["absent"], sum(1 for u in units if u["answers"][key] is False))
                self.assertIn("MODEL-READ", p["caveat"])
                for s, v in p["strata"].items():
                    self.assertTrue(s == "all" or v["n"] + v["unclear_excluded"] >= ex10.MIN_STRATUM, (key, s))
                for e in p.get("exemplars", []):
                    self.assertIn(e["doc_id"], rows)

    def test_only_questions_that_passed_the_expert_check_are_indexed(self):
        import build_index_merger_edgar as b
        self.assertEqual(C["edgar-mergers-2022"]["measurement"], "pattern-read")
        passed = {b.QUESTIONS[q][1] for q in self.audit["passed"]} | {
            b.CATEGORICAL[q][1] for q in self.audit["categorical_passed"]}
        for q, a in self.audit["categorical_questions"].items():
            ok = (a["agreement"] >= 0.95 and a["held_out_agreement"] >= 0.95 and a["located"] >= 0.95)
            self.assertEqual(a["passed"], ok, q)
        self.assertEqual(set(self.pos), passed)
        self.assertTrue(self.audit["failed"])      # the rule withheld something
        for q, a in self.audit["questions"].items():
            ok = (a["agreement"] >= 0.95 and a["held_out_agreement"] >= 0.95 and a["located"] >= 0.95)
            self.assertEqual(a["passed"], ok, q)
            self.assertEqual(a["compared"], a["reader_yes_expert_yes"] + a["reader_no_expert_no"]
                             + a["reader_yes_expert_no"] + a["reader_no_expert_yes"], q)
        for pid, p in self.pos.items():
            self.assertGreaterEqual(p["reader_check"]["agreement"], 0.95, pid)
            self.assertGreaterEqual(p["reader_check"]["held_out_agreement"], 0.95, pid)
            self.assertIn("PATTERN-READ", p["caveat"], pid)
            self.assertEqual(P[p["see_also"]]["corpus"], "maud-v1", pid)

    def test_figures_follow_from_the_readings(self):
        import build_index_merger_edgar as b
        positions, _ = b.build_positions(self.readings["readings"], self.audit)
        self.assertEqual(positions, self.pos)
        self.assertEqual(len(self.readings["readings"]), C["edgar-mergers-2022"]["n_documents"])

    def test_a_re_merge_gets_both_edgar_corpora_back_offline(self):
        """merge_indexes.py writes only its fragments, so a full re-merge drops the two EDGAR
        corpora; the rebuild recipe (references/rebuild-recipe.md) splices them back from committed files."""
        import tempfile
        drop = ("edgar-mergers-2022", "edgar-ex10-2022", "edgar-ex10-tech-terms-2022")
        with open(os.path.join(ROOT, "data", "market-index.yaml")) as f:
            shipped = yaml.safe_load(f)
        cut = dict(shipped, corpora={k: v for k, v in shipped["corpora"].items() if k not in drop},
                   positions={k: v for k, v in shipped["positions"].items() if v["corpus"] not in drop})
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "index.yaml")
            with open(path, "w") as f:
                yaml.safe_dump(cut, f, sort_keys=False, allow_unicode=True)
            readings = os.path.join(ROOT, "data", "edgar-merger-readings.yaml")
            with open(readings, "rb") as f:
                before = f.read()
            build("build_index_merger_edgar.py", "build", "--from-readings", "--into", path,
                       "--cache", os.path.join(tmp, "no-cache"))
            build("build_index_ex10_edgar.py", "build", "--into", path)
            build("build_index_ex10_terms.py", "build", "--into", path)
            with open(readings, "rb") as f:
                self.assertEqual(f.read(), before)
            self.assertFalse(os.path.exists(os.path.join(tmp, "no-cache")))
            with open(path) as f:
                rebuilt = yaml.safe_load(f)
        self.assertEqual(rebuilt["positions"], shipped["positions"])
        self.assertEqual(rebuilt["corpora"], shipped["corpora"])

    def test_readings_follow_from_the_manifest(self):
        rows = {r["id"]: r for r in self.merger["exhibits"]}
        want = {i for i, r in rows.items()
                if r["family"] == "merger-agreement" and "duplicate_of" not in r
                and "restated_by" not in r}
        self.assertEqual({r["id"] for r in self.readings["readings"]}, want)
        for r in self.readings["readings"]:
            self.assertEqual(r["sha1"], rows[r["id"]]["sha1"], r["id"])
            for q, v in r.get("evidence", {}).items():
                self.assertIs(r["answers"][q], True, r["id"])   # evidence only behind a yes

    def test_manifests_count_each_agreement_once(self):
        for m in (self.merger, self.dpa):
            rows = m["exhibits"]
            ids = {r["id"] for r in rows}
            self.assertEqual(len(ids), len(rows))
            self.assertEqual(len(rows), m["exhibits_listed"])
            unique = [r for r in rows if "duplicate_of" not in r]
            self.assertEqual(len(unique), m["exhibits_unique"])
            for r in rows:
                for k in ("duplicate_of", "same_form_as"):
                    if k in r:   # points at a kept exhibit filed no later
                        self.assertIn(r[k], ids, r["id"])
                        self.assertNotIn("duplicate_of", next(x for x in rows if x["id"] == r[k]))
                self.assertTrue(r["url"].startswith("https://www.sec.gov/Archives/edgar/data/"))
                self.assertTrue(m["filed_from"] <= r["filed"] <= m["filed_to"], r["id"])
            self.assertEqual(sum(m["families"].values()), m["exhibits_counted"])
        # a form many filers sign is one drafting in the DPA manifest; every deal counts in the merger one
        self.assertEqual(self.dpa["exhibits_counted"],
                         self.dpa["exhibits_unique"] - self.dpa["same_form_as_an_earlier_exhibit"])
        self.assertEqual(self.merger["exhibits_counted"],
                         self.merger["exhibits_unique"] - self.merger["restated_by_a_later_exhibit"])

    def test_a_restated_merger_agreement_replaces_the_one_it_restates(self):
        rows = {r["id"]: r for r in self.merger["exhibits"]}
        restated = [r for r in rows.values() if "restates" in r]
        self.assertEqual(len(restated), self.merger["restated_by_a_later_exhibit"])
        self.assertTrue(restated)
        for later in restated:
            earlier = rows[later["restates"]]
            self.assertEqual(earlier["restated_by"], later["id"])
            self.assertEqual(earlier["cik"], later["cik"])              # the same filer's deal
            self.assertLess(earlier["filed"], later["filed"])
            self.assertEqual(later["same_form_as"], earlier["id"])
            self.assertNotIn("duplicate_of", later)
            self.assertNotIn("restated_by", later)                      # the last version counts
        read = {r["id"] for r in self.readings["readings"]}
        for r in rows.values():
            if "restated_by" in r:
                self.assertNotIn(r["id"], read)
                self.assertIn(r["restated_by"], read)
        import harvest_edgar
        self.assertTrue(harvest_edgar.RESTATED.search("AMENDED AND RESTATED\nAGREEMENT AND PLAN OF MERGER"))
        self.assertFalse(harvest_edgar.RESTATED.search("AGREEMENT AND PLAN OF MERGER"))

    def test_reader_on_written_examples(self):
        import merger_reader as r
        base = ("Section 1.1 Definitions. \u201cCompany Material Adverse Effect\u201d means any change that has a "
                "material adverse effect on the business of the Company and its Subsidiaries, taken as a whole; "
                "provided, however, that none of the following shall be taken into account: (i) changes in "
                "general economic conditions; (ii) changes in the industries in which the Company operates; "
                "(iii) changes in Law or GAAP; (iv) acts of war or terrorism, natural disasters{limb}; "
                "(v) the announcement or pendency of the Merger; or (vi) any failure to meet projections. "
                "\u201cCompany Option\u201d means an option to purchase Company Common Stock. {defs}")
        plain = r.read(base.format(limb="", defs=""))
        self.assertIs(plain["pandemic-carveout"], False)
        self.assertIs(plain["carveout-gaap"], True)
        named = r.read(base.format(limb=", epidemics or pandemics (including COVID-19)", defs=""))
        self.assertIs(named["pandemic-carveout"], True)
        self.assertIs(named["covid-reference"], True)
        generic = r.read(base.format(limb=" or any Emergency", defs=(
            "\u201cEmergency\u201d means any natural disaster, including any epidemic, pandemic or disease outbreak.")))
        self.assertIs(generic["pandemic-carveout"], True)     # followed through the defined term
        self.assertIs(generic["covid-reference"], False)
        self.assertIsNone(r.read("This agreement defines nothing.")["pandemic-carveout"])

    def test_title_screen(self):
        import harvest_edgar as h
        self.assertEqual(h.merger_family("AGREEMENT AND PLAN OF MERGER"), "merger-agreement")
        self.assertEqual(h.merger_family("SECOND AMENDMENT TO THE AGREEMENT AND PLAN OF MERGER"), "amendment-only")
        self.assertEqual(h.merger_family("TETON MERGER SUB, INC", "x AGREEMENT AND PLAN OF MERGER by and among"),
                         "merger-agreement")
        for title, fam in (("MASTER SERVICES AGREEMENT", "services-and-software"),
                           ("SOFTWARE-AS-A-SERVICE SUBSCRIPTION AGREEMENT", "services-and-software"),
                           ("SUBSCRIPTION AGREEMENT", "out-of-scope"),
                           ("TRANSITION SERVICES AGREEMENT", "transition-services"),
                           ("EXCLUSIVE LICENSE AGREEMENT", "licence-collaboration-supply"),
                           ("MASTER CUSTODY SERVICE AGREEMENT", "custody-payments"),
                           ("CREDIT AGREEMENT", "out-of-scope")):
            self.assertEqual(h.dpa_family(title), fam, title)
        self.assertEqual(h.baa_family("BUSINESS ASSOCIATE AGREEMENT"), "business-associate-agreement")
        self.assertEqual(h.baa_family("FIRST AMENDMENT TO BUSINESS ASSOCIATE AGREEMENT"), "amendment-only")
        self.assertEqual(h.baa_family("MASTER SERVICES AGREEMENT"), "services-and-software")
        a = h.sketch("the quick brown fox jumps over the lazy dog " * 40 + "and then some more words follow here")
        self.assertEqual(h.overlap(a, a), 1.0)
        self.assertEqual(h.overlap(a, h.sketch("entirely different words in another order altogether " * 40)), 0.0)


class LicDistCorpus(unittest.TestCase):
    """The model-read licence and distribution lens: audit and figures follow from the committed
    readings, and every exhibit read comes from the frame's own title screen."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_licdist_edgar as b
        cls.b = b
        cls.readings = b._load(b.READINGS)["readings"]
        cls.calib = b._load(b.CALIB)["readings"]
        cls.manifest = b._load("edgar-licdist-manifest.yaml")
        with open(os.path.join(ROOT, "data", b.AUDIT)) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_follows_from_the_calibration_readings(self):
        again = json.loads(json.dumps(self.b.first.audit_of(self.calib)))
        for k in ("contracts", "fields", "passed", "failed", "quotes", "governing_law"):
            self.assertEqual(again[k], self.audit[k], k)
        self.assertEqual(len({r["title"] for r in self.calib if r["draw"] == 1}), self.b.CALIBRATION)
        self.assertEqual(len({r["title"] for r in self.calib}), len(self.calib))   # no title twice
        with open(os.path.join(ROOT, "data", "ex10-calibration-readings.yaml")) as f:
            used = {r["title"] for r in yaml.safe_load(f)["readings"]}
        for r in self.calib:    # a fresh draw, from the two title families only
            self.assertNotIn(r["title"], used)
            self.assertRegex(r["title"].lower(), self.b.CUAD_TITLES)
        for k, f in self.audit["fields"].items():
            later = all(d["agreement"] >= 0.85 for n, d in f["by_draw"].items() if n != "1")
            self.assertEqual(f["passed"], f["agreement"] >= 0.90 and f["expert_yes_total"] >= 5 and later, k)
        self.assertTrue(self.audit["failed"])
        for k in self.audit["failed"]:
            self.assertNotIn("edgar-ld-" + k.replace("_", "-"), P)

    def test_figures_follow_from_the_readings(self):
        b, corpus = self.b, C[self.b.CORPUS_ID]
        units = b.relationships(self.readings)
        pop = self.audit["corpus"]["estimated_such_exhibits_in_the_listing"]
        positions, strata = b.build_positions(units, self.audit, pop)
        self.assertEqual(positions, self.pos)
        self.assertEqual(len(units), corpus["n_documents"])
        self.assertEqual(corpus["measurement"], "model-extracted")
        self.assertEqual({k.replace("edgar-ld-", "").replace("-", "_") for k in self.pos},
                         set(self.audit["passed"]))
        for name in ("licensing", "distribution-reseller"):
            self.assertGreaterEqual(len(strata[name]), b.MIN_STRATUM, name)
        self.assertEqual(self.audit["corpus"]["present_answers_quote_not_found"], 0)

    def test_every_exhibit_read_passed_the_title_screen(self):
        eligible = {r["id"] for r in self.b.eligible(self.manifest)}
        elsewhere = set()
        for frame in ("dpa", "tech", "tech2"):
            with open(os.path.join(ROOT, "data", f"edgar-{frame}-manifest.yaml")) as f:
                elsewhere |= {r["id"] for r in yaml.safe_load(f)["exhibits"]}
        for r in self.readings:
            self.assertIn(r["id"], eligible)
            self.assertNotIn(r["id"], elsewhere)
            self.assertGreaterEqual(r["filed"], "2022-01-01")
            for field, said in r["answers"].items():   # a 'present' carries its quote
                if said:
                    self.assertGreaterEqual(len(r["quotes"][field]), 20, (r["id"], field))
        sm = self.manifest["sampled"]
        self.assertEqual(sm["downloaded"]["distribution"], sm["listed"]["distribution"])
        self.assertLess(sm["downloaded"]["licence"], sm["listed"]["licence"])

    def test_one_sided_fields_say_which_way_and_the_recheck_covers_every_yes(self):
        b = self.b
        for k in self.audit["passed"]:
            a, pos = self.audit["fields"][k], self.pos["edgar-ld-" + k.replace("_", "-")]
            side = b.lean(a)
            self.assertEqual(pos["reader_check"].get("leans"), {"over": "high", "under": "low", None: None}[side], k)
            self.assertEqual(("LEANS HIGH" in pos["caveat"], "LEANS LOW" in pos["caveat"]),
                             (side == "over", side == "under"), k)
        self.assertEqual(b.lean(self.audit["fields"]["liquidated_damages"]), "over")
        checked = b._load(b.YES_CHECK)["fields"]
        units = b.relationships(self.readings)
        for k, rows in checked.items():
            yes = {u["lead"] for u in units if u["answers"][k] is True}
            self.assertEqual({r["lead"] for r in rows}, yes, k)      # every yes, and only those
            self.assertEqual(len(rows), len(yes), k)
            for r in rows:
                self.assertIn(r["verdict"], ("clear", "arguable", "not"))
                self.assertEqual(r["verdict"] != "clear", bool(r.get("why")), r["lead"])
            pos = self.pos["edgar-ld-" + k.replace("_", "-")]
            self.assertIn("RECHECKED", pos["caveat"])
            clear = {r["lead"] for r in rows if r["verdict"] == "clear"}
            for ex in pos["exemplars"]:     # exemplars come from the clear answers only
                self.assertTrue(any(u["lead"] in clear and u["quotes"][k]["doc_id"] == ex["doc_id"]
                                    for u in units), (k, ex["doc_id"]))


class Ex10Corpus(unittest.TestCase):
    """The model-read EX-10 corpus: audit and figures must follow from the committed readings."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        d = os.path.join(ROOT, "data")
        with open(os.path.join(d, "edgar-ex10-readings.yaml")) as f:
            cls.readings = yaml.safe_load(f)["readings"]
        with open(os.path.join(d, "ex10-calibration-readings.yaml")) as f:
            cls.calib = yaml.safe_load(f)["readings"]
        with open(os.path.join(d, "ex10-reader-audit.json")) as f:
            cls.audit = json.load(f)
        cls.manifest = {}
        for frame in ("dpa", "tech", "tech2"):
            with open(os.path.join(d, f"edgar-{frame}-manifest.yaml")) as f:
                cls.manifest[frame] = {r["id"]: r for r in yaml.safe_load(f)["exhibits"]}
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == "edgar-ex10-2022"}

    def test_audit_follows_from_the_calibration_readings(self):
        import build_index_ex10_edgar as b
        import adjudicate_readers
        again = b.audit_of(self.calib, adjudicate_readers.verdicts("ex10"))
        self.assertEqual(json.loads(json.dumps(again)), {k: v for k, v in self.audit.items() if k != "corpus"})
        # adjudication can only withhold: every field that passed before still needs the old rule
        for k in self.audit["passed"]:
            self.assertTrue(self.audit["fields"][k]["passed_agreement_rule"], k)
        # two draws of fifty, no contract in both
        self.assertEqual(self.audit["draws"], {"1": 50, "2": 50})
        self.assertEqual(len({r["title"] for r in self.calib}), 100)
        for k, f in self.audit["fields"].items():
            self.assertEqual(f["passed"], f["agreement"] >= 0.90 and f["expert_yes_total"] >= 5
                             and f["by_draw"]["2"]["agreement"] >= 0.85, k)
        self.assertTrue(self.audit["failed"])
        # the pooled rule withdrew a field the first draw alone had passed
        self.assertIn("termination_for_convenience", self.audit["failed"])
        self.assertNotIn("edgar-ex10-termination-for-convenience", P)

    def test_figures_follow_from_the_readings(self):
        import build_index_ex10_edgar as b
        units = b.relationships(self.readings)
        positions, _ = b.build_positions(units, self.audit)
        self.assertEqual(positions, self.pos)
        self.assertEqual(len(units), C["edgar-ex10-2022"]["n_documents"])
        self.assertEqual(C["edgar-ex10-2022"]["measurement"], "model-extracted")
        self.assertEqual({k.replace("edgar-ex10-", "").replace("-", "_") for k in self.pos},
                         set(self.audit["passed"]))
        for u in units:    # only services and technology agreements with governing terms
            self.assertIn(u["type"], ("technology", "other-services"))
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            for a, b_ in (("technology", "other-services"), ("found-by-dpa", "found-by-title")):
                t, o = p["strata"][a], p["strata"][b_]
                for key in ("n", "present", "absent"):
                    self.assertEqual(t[key] + o[key], p["strata"]["all"][key], f"{pid}/{key}")

    def test_every_present_has_a_quote_and_every_exhibit_is_in_the_manifest(self):
        self.assertEqual(len({r["id"] for r in self.readings}), len(self.readings))
        for r in self.readings:
            m = self.manifest[r.get("frame", "dpa")][r["id"]]
            self.assertNotIn("duplicate_of", m)
            self.assertNotIn("same_form_as", m)
            self.assertNotIn("in_manifest", m)     # an exhibit is read in one frame only
            for k, v in r["answers"].items():
                self.assertEqual(v is True, k in r["quotes"], f"{r['id']}/{k}")
        for r in self.calib:
            self.assertEqual(set(r["answers"]), set(r["expert"]))


class Ex10TermsCorpus(unittest.TestCase):
    """The technology relationships read a second time for negotiated terms: the audit and
    every figure must follow from the committed readings under the rules fixed before reading."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_terms as b
        cls.b = b
        with open(b.READINGS) as f:
            cls.rd = yaml.safe_load(f)
        with open(b.CALIB) as f:
            cls.calib = yaml.safe_load(f)["readings"]
        with open(b.AUDIT) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_follows_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.calib, {}))), self.audit["cuad_cap_check"])
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd["readings"], self.rd["second_readings"]))),
                         self.audit["second_reader"])
        cu = self.audit["cuad_cap_check"]
        self.assertEqual(len(self.calib), b.CALIBRATION)
        self.assertEqual(cu["compared"] + cu["quote_not_found"], b.CALIBRATION)
        self.assertEqual(cu["passed"], cu["agreement"] >= b.PASS_AGREEMENT)      # passed on raw agreement
        self.assertEqual(self.audit["second_reader"]["exhibits_read_twice"], b.SECOND_READS)
        for k, f in self.audit["second_reader"]["fields"].items():
            if k in b.MAGNITUDES and f["compared"] < b.MIN_PAIRS:
                self.assertIsNone(f["passed"], k)
            else:
                self.assertEqual(f["passed"], f["compared"] > 0 and f["agreement"] >= b.PASS_AGREEMENT, k)

    def test_figures_follow_from_the_readings(self):
        b = self.b
        units, _ = b.tech_exhibits()
        recs = b.units_of(units, {r["id"]: r for r in self.rd["readings"]})
        import build_index_ex10_data_terms as data_terms            # the third reading: four data terms
        drd = data_terms.load()
        data_terms.attach(recs, drd)
        self.assertEqual(json.loads(json.dumps(data_terms.second_reader_check(drd))),
                         self.audit["data_terms"]["second_reader"])
        models = {r["id"]: r["reader_model"] for r in drd["readings"]}
        for r in drd["second_readings"]:                            # never the first reader's model
            self.assertNotEqual(r["reader_model"], models[r["id"]], r["id"])
        rr = drd["reread"]                                          # the reread, likewise
        models = {r["id"]: r["reader_model"] for r in rr["readings"]}
        self.assertEqual(len(models), len(drd["readings"]))
        for r in rr["second_readings"]:
            self.assertNotEqual(r["reader_model"], models[r["id"]], r["id"])
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), self.pos)
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(sorted(positions), self.audit["indexed"])
        corpus = C[b.CORPUS_ID]
        self.assertEqual(len(recs), corpus["n_documents"])
        self.assertEqual(corpus["measurement"], "model-extracted")
        # the same relationships the first lens counts as technology
        self.assertEqual(len(recs), P["edgar-ex10-cap-on-liability"]["strata"]["technology"]["n"]
                         + P["edgar-ex10-cap-on-liability"]["strata"]["technology"].get("unclear_excluded", 0))
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            if p["reader_check"]["kind"] == "second-reader":
                self.assertIn("NO EXPERT LABEL", p["caveat"], pid)
            if "see_also" in p:
                self.assertIn(p["see_also"], P, pid)
            if p["kind"] == "presence":
                a, d, t = (p["strata"][s] for s in ("all", "found-by-dpa", "found-by-title"))
                for key in ("n", "present", "absent"):
                    self.assertEqual(d[key] + t[key], a[key], f"{pid}/{key}")
        # conditional positions are shares of the agreements they apply to
        general = P["edgar-tech-cap-structure"]["strata"]["all"]["counts"]["ceiling"]
        for pid in ("edgar-tech-cap-carveouts", "edgar-tech-supercap"):
            a = self.pos[pid]["strata"]["all"]
            self.assertEqual(a["n"] + a["unclear_excluded"], general, pid)
            self.assertEqual(a["not_applicable"], len(recs) - general, pid)
        self.assertEqual(self.pos["edgar-tech-cap-basis"]["strata"]["all"]["n"], general)
        # whose liability the ceiling limits is told of every general ceiling, in three words only
        who = self.pos["edgar-tech-cap-protects"]["strata"]["all"]
        self.assertEqual(who["n"], general)
        self.assertLessEqual(set(who["counts"]), {"mutual", "supplier-only", "customer-only"})
        # the direction of the indemnities follows from the four indemnity calls and nothing else
        way = self.pos["edgar-tech-indemnity-direction"]["strata"]["all"]
        self.assertLessEqual(set(way["counts"]), {"mutual", "supplier-only", "customer-only", "none"})
        cus = self.pos["edgar-tech-customer-indemnity"]["strata"]["all"]
        self.assertLessEqual(way["counts"]["mutual"] + way["counts"]["customer-only"], cus["present"])
        self.assertLessEqual(way["n"], cus["n"])

    def test_every_call_rests_on_text_in_the_filing(self):
        b = self.b
        firsts = self.rd["readings"]
        self.assertEqual(len({r["id"] for r in firsts}), len(firsts))
        self.assertLessEqual({r["id"] for r in self.rd["second_readings"]}, {r["id"] for r in firsts})
        for r in firsts + self.rd["second_readings"] + self.calib:
            who = r.get("id") or r["title"]
            cap = r["cap"]
            self.assertEqual(cap["type"] in ("ceiling", "exclusion-only"), bool(cap.get("quote")), who)
            if cap["type"] == "ceiling":
                self.assertIn(cap["basis"], b.BASES, who)
                for n, found in ((cap.get("period_months"), b.period_in), (cap.get("multiple"), b.multiple_in),
                                 (cap.get("fixed_amount_usd"), b.amount_in)):
                    if n is not None:
                        self.assertTrue(found(n, cap["quote"]), f"{who}: {n}")
            for key in ("carveouts", "supercap"):
                if r[key]["present"] is True:
                    self.assertEqual(cap["type"], "ceiling", who)
                    for c in r[key].get("categories") or []:
                        if c in b.CATEGORIES:
                            self.assertTrue(re.search(b.CATEGORIES[c], r[key]["quote"], re.I), f"{who}/{key}/{c}")
            for key in b.PRESENCE + b.THREE_VALUED:
                self.assertEqual(r[key]["present"] in (True, "elsewhere"), bool(r[key].get("quote")), f"{who}/{key}")


class NdaCorpus(unittest.TestCase):
    """Tender-offer confidentiality agreements: model-read, checked against ContractNLI."""

    @classmethod
    def setUpClass(cls):
        d = os.path.join(ROOT, "data")
        with open(os.path.join(d, "edgar-nda-readings.yaml")) as f:
            cls.readings = yaml.safe_load(f)["readings"]
        with open(os.path.join(d, "nda-calibration-readings.yaml")) as f:
            cls.calib = yaml.safe_load(f)["readings"]
        with open(os.path.join(d, "nda-reader-audit.json")) as f:
            cls.audit = json.load(f)
        with open(os.path.join(d, "edgar-nda-manifest.yaml")) as f:
            cls.manifest = yaml.safe_load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == "edgar-nda-tender-2022"}

    def test_audit_follows_from_the_calibration_readings(self):
        import build_index_nda_edgar as b
        import adjudicate_readers
        again = b.audit_of(self.calib, adjudicate_readers.verdicts("nda"))
        self.assertEqual(json.loads(json.dumps(again)),
                         {k: v for k, v in self.audit.items() if k not in ("corpus", "residuals")})
        self.assertEqual(len(self.calib), 50)
        for k, h in self.audit["hypotheses"].items():
            self.assertEqual(h["passed"], h["agreement"] >= 0.90 and h["expert_addressed_total"] >= 5, k)
            self.assertEqual(h["hypothesis"], P[k]["hypothesis"], k)    # ContractNLI's wording, verbatim
        self.assertTrue(self.audit["failed"])                       # the rule withheld something

    def test_gcloud_named_cases_follow_from_their_readings(self):
        sys.path.insert(0, SCRIPTS)
        import vendor_gcloud as g
        import vendor_second_reading as vsr
        man = {e["vendor"]: e for e in g.load(g.MANIFEST)["vendors"]}
        recs = {r["vendor"]: r for r in g.load(vsr.CORPUS)["vendors"]}
        doc = g.load(g.READINGS)
        self.assertEqual({r["vendor"] for r in doc["readings"]}, set(man))
        for r in doc["readings"]:
            e = man[r["vendor"]]
            self.assertEqual((r["sha256"], r["url"]), (e["sha256"], e["url"]))
            self.assertTrue(e["url"].startswith(g.HOST))
            self.assertEqual(r["quotes_not_found"], [])
            for k, v in r["fields"].items():
                if isinstance(v, dict) and v.get("status") == "present":
                    self.assertTrue(v.get("quote"), (r["vendor"], k))
            self.assertEqual(r["corpus_record"], e["corpus_record"])
            if not r["corpus_record"]:          # outside the corpus: nothing to stand beside, and it says why
                self.assertNotIn(r["vendor"], recs)
                self.assertNotIn("against_corpus_record", r)
                self.assertTrue(r["outside_corpus"] and r["outside_corpus"] == e["outside_corpus"])
                continue
            self.assertEqual(g.compare(recs[r["corpus_record"]], r["fields"], e.get("not_comparable", ())),
                             r["against_corpus_record"])
            # an overlay's silence is never a move away from the record
            self.assertFalse([v for v in r["against_corpus_record"].values() if v.endswith("-> absent")])
        # named cases: in no corpus and no figure. The counted sample (gcloud15-saas-2026) is drawn
        # by seed from the whole lot and reads its own documents, never these readings
        self.assertEqual([c for c in IX["corpora"] if "gcloud" in c], ["gcloud15-saas-2026"])

    def test_uk_candidates_list_is_consistent(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "data", "vendor-uk-candidates.yaml"),
                  encoding="utf-8") as fh:
            d = yaml.safe_load(fh)
        vs, t = d["vendors"], d["totals"]
        self.assertEqual(t["vendors"], len(vs))
        self.assertEqual(t["awards"], sum(v["awards"] for v in vs))
        self.assertEqual(t["notices_with_attachments"], sum(v["with_attachments"] for v in vs))
        for v in vs:
            self.assertLessEqual(v["with_attachments"], v["awards"])
            for n in v.get("most_recent_with_attachments", []):
                self.assertTrue(n["notice"].startswith("https://www.contractsfinder.service.gov.uk/Notice/"))
                for a in n["attachments"]:
                    self.assertTrue(a["url"].startswith("https://www.contractsfinder.service.gov.uk/Notice/Attachment/"))

    def test_gsa_candidates_list_is_consistent(self):
        sys.path.insert(0, SCRIPTS)
        import vendor_gsa as g
        d = g.load(g.CANDIDATES)
        rows = d["manufacturers"]
        held = {e["url"] for e in g.load(g.MANIFEST)["vendors"]}
        self.assertEqual(d["candidates"], len(rows))
        self.assertEqual(d["listed"], d["in_manifest"] + len(rows) + len(d["not_downloaded"]))
        self.assertEqual(d["with_text_layer"], sum(1 for r in rows if r.get("text_layer")))
        self.assertEqual(d["without_text_layer"], sum(1 for r in rows if r.get("text_layer") is False))
        self.assertEqual(len({r["url"] for r in rows}), len(rows))
        for r in rows:
            self.assertTrue(r["url"].startswith(g.HOST), r["manufacturer"])
            self.assertNotIn(r["url"], held)                 # a frame of what has not been read
            self.assertRegex(r["sha256"], r"^[0-9a-f]{64}$")
            self.assertFalse(set(r) - {"manufacturer", "url", "sha256", "bytes", "pages", "words",
                                       "text_layer", "not_a_pdf"})      # measured, never read
        page = ('<a href="%s286450/c2f1c14f-4e0c-4ef0-bfa5-c0df96009662">Acme &amp; Co</a> '
                '<a href="%s286450/c2f1c14f-4e0c-4ef0-bfa5-c0df96009662">again</a>') % (g.HOST, g.HOST)
        self.assertEqual(g.listed(page), [("Acme & Co", g.HOST + "286450/c2f1c14f-4e0c-4ef0-bfa5-c0df96009662")])

    def test_uk_order_form_rows_follow_from_their_rules(self):
        """Every limb figure can be re-derived from the verbatim row; counts add up."""
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
        import vendor_uk_orderforms as uo
        with open(uo.OUT, encoding="utf-8") as fh:
            d = yaml.safe_load(fh)
        es = d["entries"]
        self.assertEqual(d["contracts"], len(es))
        self.assertEqual(len({e["sha256"] for e in es}), len(es))
        for e in es:
            self.assertEqual(uo.entry(e["row"]), {k: e[k] for k in ("limbs", "default_other", "redacted", "row")})
            self.assertTrue(e["url"].startswith(uo.HOST) and e["notice"].startswith(uo.NOTICE))
        self.assertEqual(d["rows_marked_redacted"], sum(e["redacted"] for e in es))

    def test_uk_signed_contracts_follow_from_their_readings(self):
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
        import vendor_uk as u
        import vendor_gsa as g
        import vendor_second_reading as vsr
        man = {e["vendor"]: e for e in u.load(u.MANIFEST)["vendors"]}
        d = u.load(u.READINGS)
        recs = {r["vendor"]: r for r in u.load(vsr.CORPUS)["vendors"]}
        self.assertEqual([r["vendor"] for r in d["readings"]], list(man))
        for r in d["readings"]:
            e = man[r["vendor"]]
            for k in u.KEEP:
                self.assertEqual(r[k], e[k], (r["vendor"], k))
            self.assertTrue(e["url"].startswith(u.HOST) and e["notice"].startswith(u.NOTICE))
            self.assertIn(e["paper"], u.PAPERS)
            self.assertIn(e["form"], u.FORMS)
            self.assertEqual(r["quotes_not_found"], [], r["vendor"])
            for k, x in r["fields"].items():
                if isinstance(x, dict) and x.get("status") == "present":
                    self.assertTrue(x.get("quote"), (r["vendor"], k))
            if e["corpus_record"]:
                self.assertEqual(r["against_corpus_record"], g.compare(recs[e["corpus_record"]], r["fields"], e["form"]))
                if e["form"] == "overlay":
                    self.assertFalse([v for v in r["against_corpus_record"].values() if v.endswith("-> absent")])
            else:
                self.assertNotIn("against_corpus_record", r)
                self.assertTrue(r["outside_corpus"])

    def test_gsa_frame_is_read_whole_and_its_positions_follow_from_the_readings(self):
        """The counted GSA agreements: the readings are the whole surveyed frame (the seeded sample
        and then the rest), the second reading is the head of each, the audit follows from the two
        readings, and the corpus holds exactly the fields that pass, counted from the first reader."""
        sys.path.insert(0, SCRIPTS)
        import build_index_gsa as g
        import gsa_links as gl
        with open(g.READINGS) as f:
            on_file = yaml.safe_load(f)
        first = g.counted()             # the file readings with the calls a linked page resolved put in
        with open(g.SECOND) as f:
            second = yaml.safe_load(f)
        with open(g.AUDIT) as f:
            a = json.load(f)
        # linked pages: a call changes only from 'unclear', only for a document that was fetched, and
        # only to what the first reader found; both readers of the linked documents agree on each
        before = {r["sha256"]: r for r in on_file["readings"]}
        with open(gl.LINKS) as f:
            listed = {r["sha256"]: r for r in yaml.safe_load(f)["rows"]}
        with open(gl.READ) as f:
            linked = {r["sha256"]: r for r in yaml.safe_load(f)["readings"]}
        changed = 0
        for r in first["readings"]:
            for k, v in r["fields"].items():
                if v != before[r["sha256"]]["fields"].get(k):
                    changed += 1
                    need = "sla_commitment" if k.startswith("sla_") else "breach_notification"
                    self.assertEqual(before[r["sha256"]]["fields"][need]["status"], "unclear", (r["manufacturer"], k))
                    self.assertIn(need, [x["for"] for x in listed[r["sha256"]]["links"] if x["result"] == "document"])
                    lr = linked[r["sha256"]]
                    one_, two_ = (lr[w]["fields"][k] for w in ("first", "second"))
                    call = lambda x: x.get("status") if isinstance(x, dict) else x  # noqa: E731
                    self.assertEqual(call(one_), call(two_), (r["manufacturer"], k))
        self.assertTrue(changed)
        self.assertFalse(set(linked) - set(listed))
        drawn = g.drawn()
        self.assertEqual(drawn[:g.SAMPLE], g.sample())
        self.assertEqual(len(drawn), len(g.frame()))
        import gsa_frame as gf
        self.assertEqual(sorted(r["sha256"] for r in on_file["readings"]), sorted(m["sha256"] for m in drawn))
        # out of the frame: fragments by the fixed screen on the file's own reading, and the one named file
        out = gf.exclusions(on_file["readings"])
        self.assertEqual(first["excluded"], out)
        with open(gf.EXCLUDED) as f:
            self.assertEqual({x["sha256"] for x in yaml.safe_load(f)["files"]}, set(out))
        for r in on_file["readings"]:
            n_und = sum((r["fields"].get(k) or {}).get("status") == "unclear" for k in gf.SCREEN_FIELDS)
            self.assertEqual(r["sha256"] in out, n_und >= gf.FRAGMENT_AT or r["sha256"] in gf.NOT_CUSTOMER_TERMS)
        self.assertEqual(sorted(r["sha256"] for r in first["readings"]),
                         sorted(m["sha256"] for m in drawn if m["sha256"] not in out))
        self.assertEqual((a["excluded"], a["frame"]), (len(out), len(drawn)))
        # the paired vendors: recomputed from the named cases and the corpus records; counts, never a rate
        with open(gf.PAIRS) as f:
            pd = yaml.safe_load(f)
        self.assertEqual({k: pd[k] for k in ("vendors", "fields")}, gf.pairs())
        self.assertFalse(set(pd["vendors"]) & {r["manufacturer"] for r in on_file["readings"]})
        for v in pd["fields"].values():
            self.assertEqual(sum(v["counts"].values()), pd["pairs"])
        self.assertEqual(len(g.twice()), g.SECOND_SAMPLE + g.SECOND_REST)
        self.assertEqual(sorted(r["sha256"] for r in second["readings"]),
                         sorted(m["sha256"] for m in g.twice()))
        second = g.second_counted(first)
        self.assertFalse(set(first["reader_models"]) & set(second["reader_models"]))
        for r in first["readings"] + second["readings"]:
            self.assertEqual(r["quotes_not_found"], [], r["manufacturer"])
            for k, v in r["fields"].items():
                if isinstance(v, dict) and v.get("status") == "present":
                    self.assertTrue(v.get("quote"), (r["manufacturer"], k))
        one = {r["sha256"]: r for r in first["readings"]}
        for key, f in a["fields"].items():
            calls = [(r["fields"].get(key) or {}).get("status") for r in first["readings"]]
            self.assertEqual((f["present"], f["absent"]), (calls.count("present"), calls.count("absent")), key)
            both = [(x, y) for x, y in (((one[r["sha256"]]["fields"].get(key) or {}).get("status"),
                                         (r["fields"].get(key) or {}).get("status")) for r in second["readings"])
                    if x in g.DECIDED and y in g.DECIDED]
            self.assertEqual((f["compared"], f["same"]), (len(both), sum(x == y for x, y in both)), key)
            if f["indexable"]:
                self.assertGreaterEqual(f["pair_agreement"], g.PAIR_AGREEMENT, key)
                self.assertGreaterEqual(f["compared"], g.MIN_COMPARED, key)
                self.assertGreaterEqual(f["present"] + f["absent"], g.MIN_DECIDED, key)
        mine = {k: p for k, p in IX["positions"].items() if p["corpus"] == g.CORPUS_ID}
        import gsa_detail as gd
        want = [f"gsa-csa-{k.replace('_', '-')}" for k in a["indexable"]]
        want += [f"gsa-csa-{gd.VALUES[k][0]}" for k, f in a["values"].items() if f["indexable"]]
        self.assertEqual(sorted(mine), sorted(want))
        self.assertTrue(mine)
        # the value fields and the kinds of paper: recomputed from the readings and the committed tags
        self.assertEqual(a["values"], gd.audit_values(first["readings"], second["readings"]))
        tg = gd.tags()
        self.assertEqual(set(tg), {m["sha256"] for m in drawn})
        self.assertEqual({t["paper"] for t in tg.values()}, set(gd.KINDS))
        for k, f in a["values"].items():
            if f["indexable"]:
                self.assertGreaterEqual(f["given"], gd.MIN_VALUES, k)
                self.assertGreaterEqual(f["compared"], gd.MIN_COMPARED, k)
                self.assertGreaterEqual(f["pair_agreement"], gd.PAIR_AGREEMENT, k)
        src = mine["gsa-csa-customer-tfc-source"]["strata"]["all"]
        calls = [gd.tfc_source(r, tg) for r in first["readings"]]
        self.assertEqual(src["counts"], {c: calls.count(c) for c in src["counts"]})
        self.assertEqual(src["n"] + src["unclear_excluded"], len(first["readings"]))
        for key in a["indexable"]:
            st = mine[f"gsa-csa-{key.replace('_', '-')}"]["strata"]
            parts = [st[f"paper-{k}"] for k in gd.KINDS]
            self.assertEqual(sum(p["present"] for p in parts), st["all"]["present"], key)
            self.assertEqual(sum(p["absent"] for p in parts), st["all"]["absent"], key)
        for key in a["indexable"]:
            st = mine[f"gsa-csa-{key.replace('_', '-')}"]["strata"]["all"]
            self.assertEqual((st["present"], st["absent"]), (a["fields"][key]["present"], a["fields"][key]["absent"]))
        self.assertEqual(IX["corpora"][g.CORPUS_ID]["n_documents"], len(first["readings"]))

    def test_federal_positions_answer_only_when_asked_for_by_name(self):
        """A plain term never lists a GSA position among its candidates; the corpus's own word
        or its context reaches it."""
        sys.path.insert(0, SCRIPTS)
        import query_market as qm
        gsa = lambda hits: [h for h in hits if IX["positions"][h]["corpus"] == "gsa-csa-2026"]  # noqa: E731
        for term in ("liability cap", "arbitration", "price increase cap", "auto-renewal", "suspension"):
            self.assertEqual(gsa(qm.resolve(IX, term)), [], term)
        self.assertEqual(qm.resolve(IX, "gsa liability cap"), ["gsa-csa-liability-cap"])
        self.assertEqual(qm.resolve(IX, "federal arbitration"), ["gsa-csa-arbitration"])
        self.assertIn("gsa-csa-arbitration", qm.resolve(IX, "arbitration", "federal"))

    def test_gcloud_sample_is_the_head_of_the_seeded_order_and_its_positions_follow_from_the_readings(self):
        """The G-Cloud 15 suppliers' terms: the catalogue is consistent, the suppliers walked are the
        head of the seeded order, the documents read are exactly those that qualified, the second
        reading is their head, the audit follows from the two readings, and the corpus holds exactly
        the fields that pass, counted from the first reader."""
        sys.path.insert(0, SCRIPTS)
        import build_index_gcloud as g
        import gcloud_catalogue as gc
        with open(gc.CATALOGUE) as f:
            c = yaml.safe_load(f)
        ids = [s["id"] for sup in c["by_supplier"] for s in sup["services"]]
        self.assertEqual((len(ids), len(set(ids))), (c["services"], c["services"]))
        self.assertEqual(len({sup["supplier"] for sup in c["by_supplier"]}), c["suppliers"])
        self.assertEqual(len(c["by_supplier"]), c["suppliers"])
        self.assertEqual(c["pages_not_obtained"], [])
        with open(g.SAMPLED) as f:
            s = yaml.safe_load(f)
        rows, drawn = s["suppliers"], g.drawn()
        self.assertEqual(len(drawn), c["suppliers"])
        self.assertEqual((s["frame_suppliers"], s["walked"], s["seed"]), (c["suppliers"], len(rows), g.SEED))
        self.assertEqual([(r["order"], r["supplier"], r["service_id"]) for r in rows],
                         [(i + 1, d["supplier"], d["service"]["id"]) for i, d in enumerate(drawn[:len(rows)])])
        ok = [r for r in rows if r["outcome"] == g.QUALIFIES]
        self.assertEqual(len(ok), g.SAMPLE)
        self.assertEqual(rows[-1]["outcome"], g.QUALIFIES)      # the walk stopped at the last one needed
        self.assertEqual(s["outcomes"], {o: [r["outcome"] for r in rows].count(o) for o in s["outcomes"]})
        self.assertEqual(sum(s["outcomes"].values()), len(rows))
        for r in ok:
            self.assertTrue(g.MIN_WORDS <= r["words"] <= g.MAX_WORDS and r["bytes"] <= g.MAX_BYTES, r["supplier"])
            self.assertEqual(g._terms_url(r["url"], r["service_id"]), r["url"], r["supplier"])
        for r in rows:
            if r["outcome"] == "no-text-layer":
                self.assertLess(r["words"], g.MIN_WORDS)
            if r["outcome"] == "over-word-limit":
                self.assertGreater(r["words"], g.MAX_WORDS)
        with open(g.READINGS) as f:
            first = yaml.safe_load(f)
        with open(g.SECOND) as f:
            second = yaml.safe_load(f)
        with open(g.AUDIT) as f:
            a = json.load(f)
        self.assertEqual([(r["service_id"], r["sha256"]) for r in first["readings"]],
                         [(r["service_id"], r["sha256"]) for r in ok])
        self.assertEqual([r["service_id"] for r in second["readings"]],
                         [r["service_id"] for r in ok[:g.SECOND_SAMPLE]])
        self.assertTrue(first["reader_models"] and second["reader_models"])
        self.assertFalse(set(first["reader_models"]) & set(second["reader_models"]))
        for r in first["readings"] + second["readings"]:
            for k, v in r["fields"].items():
                if isinstance(v, dict) and v.get("status") == "present":
                    self.assertTrue(v.get("quote"), (r["supplier"], k))
            for k in r["quotes_not_found"]:        # a quote the text does not hold is counted neither way
                self.assertIsNone(r["fields"][k]["status"], (r["supplier"], k))
        one = {r["service_id"]: r for r in first["readings"]}
        self.assertEqual(sorted(a["fields"]), sorted(g.FIELDS))
        for key, f in a["fields"].items():
            calls = [(r["fields"].get(key) or {}).get("status") for r in first["readings"]]
            self.assertEqual((f["present"], f["absent"]), (calls.count("present"), calls.count("absent")), key)
            both = [(x, y) for x, y in (((one[r["service_id"]]["fields"].get(key) or {}).get("status"),
                                         (r["fields"].get(key) or {}).get("status")) for r in second["readings"])
                    if x in g.DECIDED and y in g.DECIDED]
            self.assertEqual((f["compared"], f["same"]), (len(both), sum(x == y for x, y in both)), key)
            self.assertEqual(key in a["indexable"], f["indexable"], key)
            if f["indexable"]:
                self.assertGreaterEqual(f["pair_agreement"], g.PAIR_AGREEMENT, key)
                self.assertGreaterEqual(f["compared"], g.MIN_COMPARED, key)
                self.assertGreaterEqual(f["present"] + f["absent"], g.MIN_DECIDED, key)
                if max(f["first_yes"], f["second_yes"]) >= g.MIN_FOUND:
                    self.assertGreaterEqual(f["positive_agreement"], g.POSITIVE_AGREEMENT, key)
        mine = {k: p for k, p in IX["positions"].items() if p["corpus"] == g.CORPUS_ID}
        self.assertEqual(sorted(mine), sorted(f"{g.PREFIX}-{k.replace('_', '-')}" for k in a["indexable"]))
        self.assertTrue(mine)
        for key in a["indexable"]:
            st = mine[f"{g.PREFIX}-{key.replace('_', '-')}"]["strata"]["all"]
            self.assertEqual((st["present"], st["absent"]), (a["fields"][key]["present"], a["fields"][key]["absent"]))
            self.assertEqual(st["n"] + st["unclear_excluded"], len(first["readings"]))
        self.assertEqual(IX["corpora"][g.CORPUS_ID]["n_documents"], len(first["readings"]))

    def test_gcloud_positions_answer_only_when_asked_for_by_name(self):
        """A plain term never lists a G-Cloud position among its candidates: framework paper for UK
        public bodies is not a commercial answer. The corpus's own word or its context reaches it."""
        sys.path.insert(0, SCRIPTS)
        import query_market as qm
        mine = lambda hits: [h for h in hits if IX["positions"][h]["corpus"] == "gcloud15-saas-2026"]  # noqa: E731
        for term in ("liability cap", "arbitration", "auto-renewal", "suspension", "warranty disclaimer"):
            self.assertEqual(mine(qm.resolve(IX, term)), [], term)
        self.assertEqual(qm.resolve(IX, "g-cloud liability cap"), ["gcloud15-liability-cap"])
        self.assertEqual(qm.resolve(IX, "gcloud liability cap"), ["gcloud15-liability-cap"])
        self.assertIn("gcloud15-liability-cap", qm.resolve(IX, "liability cap", "uk-public"))

    def test_closed_frames_are_screened_and_nothing_is_built_on_them(self):
        """The business associate and acceptable use frames: the screen's counts follow from its
        rows, both fall under the floor, and no reading, rubric or corpus exists for either."""
        sys.path.insert(0, SCRIPTS)
        import screen_edgar_frames as sc
        with open(sc.OUT) as f:
            d = yaml.safe_load(f)
        self.assertEqual(sorted(d["frames"]), ["aup", "baa"])
        for name, fr in d["frames"].items():
            ex = fr["exhibits"]
            with open(os.path.join(ROOT, "data", f"edgar-{name}-manifest.yaml")) as f:
                rows = [r for r in yaml.safe_load(f)["exhibits"] if "duplicate_of" not in r and "same_form_as" not in r]
            self.assertEqual([e["id"] for e in ex], [r["id"] for r in rows])
            self.assertEqual(fr["own_heading"], sum(e["own_heading"] for e in ex))
            self.assertEqual(fr["carried"], sum(e["own_heading"] and e["mentions"] >= sc.MIN_MENTIONS for e in ex))
            self.assertLess(fr["carried"], sc.MIN_CARRIED)
            self.assertTrue(fr["disposition"].startswith("closed"))
            self.assertFalse(os.path.exists(os.path.join(ROOT, "data", f"edgar-{name}-readings.yaml")))
            self.assertFalse([c for c in IX["corpora"] if name in c.split("-")])

    def test_gsa_named_cases_follow_from_their_readings(self):
        sys.path.insert(0, SCRIPTS)
        import vendor_gsa as g
        import vendor_second_reading as vsr
        man = {e["vendor"]: e for e in g.load(g.MANIFEST)["vendors"]}
        recs = {r["vendor"]: r for r in g.load(vsr.CORPUS)["vendors"]}
        doc = g.load(g.READINGS)
        self.assertEqual({r["vendor"] for r in doc["readings"]}, set(man))
        for r in doc["readings"]:
            e = man[r["vendor"]]
            self.assertEqual((r["sha256"], r["url"], r["form"]), (e["sha256"], e["url"], e["form"]))
            self.assertTrue(e["url"].startswith(g.HOST))
            self.assertIn(e["form"], g.FORMS)
            self.assertEqual(r["quotes_not_found"], [])
            for k, v in r["fields"].items():
                if isinstance(v, dict) and v.get("status") == "present":
                    self.assertTrue(v.get("quote"), (r["vendor"], k))
            self.assertEqual(r["corpus_record"], e["corpus_record"])
            if not r["corpus_record"]:          # outside the corpus: nothing to stand beside, and it says why
                self.assertNotIn(r["vendor"], recs)
                self.assertNotIn("against_corpus_record", r)
                self.assertTrue(r["outside_corpus"] and r["outside_corpus"] == e["outside_corpus"])
                continue
            against = g.compare(recs[r["corpus_record"]], r["fields"], e["form"], e.get("not_comparable", ()))
            self.assertEqual(against, r["against_corpus_record"])
            # a move the regulation makes for every supplier is always labelled as one
            self.assertEqual(r["federal_rule"], [k for k in g.FEDERAL_RULE if against.get(k, "").endswith("-> absent")])
            self.assertEqual(r.get("different_agreement"), e.get("different_agreement"))
            if e["form"] == "overlay":          # an overlay's silence is never a move away from the record
                self.assertFalse([v for v in against.values() if v.endswith("-> absent")])
        # named cases: in no corpus. The counted GSA frame (gsa-csa-2026) holds none of these vendors
        with open(os.path.join(ROOT, "data", "gsa-csa-readings.yaml")) as f:
            counted = {r["sha256"] for r in yaml.safe_load(f)["readings"]}
        self.assertFalse(counted & {r["sha256"] for r in doc["readings"]})

    def test_dpa_recheck_records_follow_from_its_readings(self):
        sys.path.insert(0, SCRIPTS)
        import vendor_dpa_recheck as r
        import vendor_dpa_terms as dpa
        import vendor_second_reading as vsr
        rc = r.load(r.RECHECK)
        recs = {v["vendor"]: v for v in r.load(r.CORPUS)["vendors"]}
        self.assertEqual(len(rc["vendors"]), 18)
        for e in rc["vendors"]:
            rec, f = recs[e["vendor"]], recs[e["vendor"]]["fields"]
            self.assertTrue(e["finding"], e["vendor"])
            if e["outcome"] != "read":          # nothing is written without two readings of the record's own DPA
                self.assertNotIn("dpa_terms", rec, e["vendor"])
                self.assertEqual({k: r.status(f, k) for k in e["was"] if k != r.HOURS},
                                 {k: v for k, v in e["was"].items() if k != r.HOURS}, e["vendor"])
                continue
            self.assertEqual(rec["dpa_terms"]["sha256"], e["dpa_read"]["sha256"])
            self.assertFalse(vsr.in_draw_pool(rec, "dpa_terms"))        # the seeded draw of 2026-12-05 is unchanged
            for rd in e["readings"].values():
                self.assertNotIn("quotes_not_found", rd)
            a, b = (e["readings"][x]["fields"] for x in "ab")
            for k in dpa.PRESENCE:              # a call stands only where both readers gave it
                if r.status(f, k) != "unclear":
                    self.assertEqual((r.status(a, k), r.status(b, k)), (r.status(f, k),) * 2, (e["vendor"], k))
            for k in list(dpa.NUMBERS) + [r.HOURS]:
                if k in f and k not in e["was"]:
                    self.assertEqual((a.get(k), b.get(k)), (f[k], f[k]), (e["vendor"], k))
            marks = {(m["field"], m["was"], m["now"]) for m in rec["refreshed"] if m["basis"] == r.BASIS}
            self.assertEqual(marks, {(m["field"], m["was"], m["now"]) for m in e["moved"]})
            if e["was"][r.BREACH] != "unclear":                         # a present call is never rewritten
                self.assertEqual(r.status(f, r.BREACH), e["was"][r.BREACH])
                self.assertEqual(f.get(r.HOURS), e["was"].get(r.HOURS))

    def test_sla_recheck_records_follow_from_its_readings(self):
        sys.path.insert(0, SCRIPTS)
        import vendor_sla_recheck as r
        rc = r.load(r.RECHECK)
        recs = {v["vendor"]: v for v in r.load(r.CORPUS)["vendors"]}
        self.assertEqual(len(rc["vendors"]), 23)
        for e in rc["vendors"]:
            rec, f = recs[e["vendor"]], recs[e["vendor"]]["fields"]
            self.assertTrue(e["finding"])
            if e.get("later"):                  # moved afterwards, by the re-score under the amended rule
                self.assertIn(e["outcome"], ("split", "convention"))
                self.assertEqual(f["sla_commitment"]["status"], "present")
                continue
            self.assertEqual(f["sla_commitment"]["status"], e["now"], e["vendor"])
            if e["outcome"] == "present":       # only where two readings agree on a number
                fields, _ = r.settle(e)
                self.assertEqual({k: f.get(k) for k in ("sla_commitment", "sla_uptime_pct", "sla_plan_scope")},
                                 {k: fields[k] for k in ("sla_commitment", "sla_uptime_pct", "sla_plan_scope")})
                self.assertEqual(rec["sla_document"], e["sla_read"]["document"])
                for rd in e["readings"].values():
                    self.assertNotIn("quotes_not_found", rd)
            else:                               # nothing else gains an SLA, and none is lost
                self.assertNotEqual(e["now"], "present", e["vendor"])
                self.assertEqual(e["now"], "unclear" if e["was"] == "unclear" or e["outcome"] == "unclear"
                                 else "absent", e["vendor"])
                if e.get("readings"):
                    self.assertIsNone(r.settle(e)[0])

    def test_sla_rescore_records_follow_from_its_readings(self):
        """Rule of 2026-12-19: any undertaken uptime number is an SLA; framing and remedy apart."""
        sys.path.insert(0, SCRIPTS)
        import vendor_sla_rescore as r
        doc = r.load(r.RESCORE)
        recs = {v["vendor"]: v for v in r.load(r.CORPUS)["vendors"]}
        # the re-score read the corpus as it stood on 2026-12-19; a vendor added later was read under the amended rule
        self.assertEqual({e["vendor"] for e in doc["vendors"]}, {n for n, v in recs.items() if not v.get("tranche")})
        moved = []
        for e in doc["vendors"]:
            f = recs[e["vendor"]]["fields"]
            self.assertEqual(f["sla_commitment"]["status"], e["now"], e["vendor"])
            if e["now"] != "present":
                self.assertNotIn("sla_obligation", f)
                self.assertNotIn("sla_remedy", f)
                self.assertEqual(e["now"], e["was"])        # the re-score takes no SLA away
                continue
            for rd in (e.get("readings") or {}).values():
                self.assertNotIn("quotes_not_found", rd)
            if not e.get("readings"):                       # text not fetched: kept, details unclear
                self.assertEqual((f["sla_obligation"], f["sla_remedy"]), ("unclear", "unclear"))
                continue
            s = r.settle(e)
            if s["sla_number"][0] != "present":             # the readers found no number: listed, unchanged
                self.assertTrue(e["differs_from_record"])
                self.assertEqual(f["sla_obligation"], "unclear")
                continue
            self.assertEqual(f["sla_obligation"], s["sla_obligation"][0] if s["sla_obligation"][0]
                             in ("firm", "efforts") else "unclear", e["vendor"])
            self.assertEqual(f["sla_remedy"], r.REMEDY.get((s["sla_credit"][0],
                             f["sla_termination_right"]["status"]), "unclear"), e["vendor"])
            if e["was"] != "present":
                moved.append(e["vendor"])
                self.assertEqual(f["sla_uptime_pct"], s["sla_uptime_pct"][0])
                self.assertTrue(f["sla_commitment"]["quote"])
        self.assertEqual(sorted(moved), ["Brevo", "DeepL", "New Relic"])
        for pid in ("vendor-sla-obligation", "vendor-sla-remedy"):
            self.assertIn("no accuracy check", P[pid]["caveat"])
            self.assertNotIn("reader_check", P[pid])
        self.assertIn("RULE CHANGED 2026-12-19", P["vendor-sla-commitment"]["caveat"])

    def test_kleister_check_follows_from_its_readings(self):
        sys.path.insert(0, SCRIPTS)
        import check_nda_reader_kleister as k
        d = os.path.join(ROOT, "data")
        with open(os.path.join(d, "nda-kleister-audit.json")) as f:
            audit = json.load(f)
        self.assertEqual(json.loads(json.dumps(k.score(write=False))), audit)
        with open(os.path.join(d, "nda-kleister-readings.yaml")) as f:
            text = f.read()
        self.assertEqual(len(yaml.safe_load(text)["readings"]), 60)
        self.assertNotIn("quote", text)                 # nothing of Kleister-NDA's text is bundled
        self.assertFalse(audit["fields"]["term_months"]["passes"])   # so the term stays unchecked
        law = P["edgar-nda-governing-law"]
        self.assertTrue(audit["fields"]["governing_law"]["passes"])
        self.assertEqual(law["reader_check"]["agreement"], audit["fields"]["governing_law"]["agreement"])
        s = law["strata"]["all"]
        self.assertEqual(s["n"] + s["multiple_excluded"] + s["none_or_quote_not_found"], 143)
        for slug in ("edgar-nda-term-stated", "edgar-nda-term-magnitude"):
            self.assertIn("NOT checked against expert labels", P[slug]["caveat"])

    def test_figures_follow_from_the_readings(self):
        import build_index_nda_edgar as b
        deals = [r for r in self.readings if r["document_type"] == "deal-nda"]
        positions, strata = b.build_positions(deals, self.audit)
        import build_index_nda_residuals as residuals      # the second reading, for residuals alone
        pos, check = residuals.position(residuals.load(), strata, b.CORPUS_ID, b.POPULATION,
                                        b.wilson_ci, b.names_a_person)
        self.assertEqual(json.loads(json.dumps(check)), self.audit["residuals"]["second_reader"])
        self.assertEqual(pos is not None, self.audit["residuals"]["indexed"])
        if pos:
            positions["edgar-nda-residuals"] = pos
            self.assertGreaterEqual(pos["reader_check"]["agreement"], 0.90)
            self.assertIn("NOT LABELLED BY CONTRACTNLI", pos["caveat"])
        self.assertEqual(positions, self.pos)
        self.assertEqual(len(deals), C["edgar-nda-tender-2022"]["n_documents"])
        self.assertEqual(C["edgar-nda-tender-2022"]["measurement"], "model-extracted")
        nli = {k for k, p in self.pos.items() if p["kind"] == "presence-nli"} - {"edgar-nda-residuals"}
        self.assertEqual(nli, {"edgar-" + k for k in self.audit["passed"]})
        for pid, p in self.pos.items():
            if pid == "edgar-nda-residuals":
                pass
            elif pid == "edgar-nda-governing-law":   # checked against Kleister-NDA, not ContractNLI
                self.assertEqual(p["reader_check"]["kind"], "kleister-nda")
                self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90)
                continue
            elif pid in nli:      # a checked hypothesis prints its agreement rate and its twin
                self.assertIn("MODEL-READ", p["caveat"], pid)
                self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90, pid)
                self.assertEqual(P[p["see_also"]]["corpus"], "contractnli-v1", pid)
            else:               # a term ContractNLI does not label says it has no expert check
                self.assertIn("NOT checked against expert labels", p["caveat"], pid)
                self.assertNotIn("reader_check", p, pid)
            m, o, a = (p["strata"][s] for s in ("mutual", "one-way", "all"))
            for key in ("n", "n_present"):
                if key in a:
                    self.assertEqual(m[key] + o[key], a[key], f"{pid}/{key}")

    def test_every_answer_has_a_quote_and_every_exhibit_is_in_the_manifest(self):
        rows = {r["id"]: r for r in self.manifest["exhibits"]}
        want = {i for i, r in rows.items()
                if r["family"] == "confidentiality-agreement" and "duplicate_of" not in r}
        self.assertEqual({r["id"] for r in self.readings}, want)
        for r in self.readings:
            for k, v in r["labels"].items():
                self.assertEqual(v in ("Entailment", "Contradiction"), k in r["quotes"], f"{r['id']}/{k}")
            for k, t in r["terms"].items():
                self.assertEqual(t["present"] is True, "quote" in t, f"{r['id']}/{k}")
        for r in self.calib:
            self.assertEqual(set(r["labels"]), set(r["expert"]))

    def test_title_screen(self):
        import harvest_edgar as h
        self.assertEqual(h.nda_family("MUTUAL CONFIDENTIALITY AGREEMENT"), "confidentiality-agreement")
        self.assertEqual(h.nda_family("FIRST AMENDMENT TO CONFIDENTIALITY AGREEMENT"), "amendment-only")
        self.assertEqual(h.nda_family("CLEAN TEAM CONFIDENTIALITY AGREEMENT"), "clean-team-or-common-interest")
        self.assertEqual(h.nda_family("Re: Exclusivity Agreement"), "other-deal-document")
        letter = ("Dear Sirs: In connection with your consideration of a possible negotiated transaction "
                  "with the Company, you have requested confidential information. As a condition, you agree "
                  "to treat the Evaluation Material as confidential.")
        self.assertEqual(h.nda_family(None, letter), "confidentiality-agreement")


class Ex10ClausesCorpus(unittest.TestCase):
    """The EX-10 relationships read a third time: termination, assignment, disputes, insurance,
    personnel and residuals. No expert labels: a blind second reader is the only check."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_clauses as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-clauses-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        again = b.second_reader_check(self.rd)
        self.assertEqual(json.loads(json.dumps(again)), self.audit["second_reader"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_gate_and_the_caveats(self):
        fields = self.audit["second_reader"]["fields"]
        for k, f in fields.items():
            if f["passed"] is not None:
                self.assertEqual(f["passed"], f["agreement"] >= 0.90, k)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90, pid)
            if p["kind"] == "presence":
                a = p["strata"]["all"]
                for t, o in (("technology", "other-services"),):
                    for key in ("n", "present", "absent"):
                        self.assertEqual(p["strata"][t][key] + p["strata"][o][key], a[key], f"{pid}/{key}")
        for pid in ("edgar-ex10-assignment-to-affiliate", "edgar-ex10-assignment-on-merger",
                    "edgar-ex10-mediation"):
            self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)



class Ex10Payment(unittest.TestCase):
    """The EX-10 relationships read for payment terms, taxes and fee increases. No expert labels:
    a blind second reader is the only check."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_payment as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-payment-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        again = b.second_reader_check(self.rd)
        self.assertEqual(json.loads(json.dumps(again)), self.audit["second_reader"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_gate_and_the_caveats(self):
        fields = self.audit["second_reader"]["fields"]
        for k, f in fields.items():
            if f["passed"] is not None:
                self.assertEqual(f["passed"], f["agreement"] >= 0.90, k)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90, pid)
            if p["kind"] == "presence":
                a = p["strata"]["all"]
                for t, o in (("technology", "other-services"),):
                    for key in ("n", "present", "absent"):
                        self.assertEqual(p["strata"][t][key] + p["strata"][o][key], a[key], f"{pid}/{key}")
        for pid in ("edgar-ex10-fee-increase-index-linked",):
            self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10LeanAndScope(unittest.TestCase):
    """The screened EX-10 readings checked against CUAD's experts say which way they err, by the licence
    and distribution lens's rule, and the two positions wider than their everyday name say so."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        cls.pos = P

    def test_one_sided_expert_checks_say_which_way(self):
        import build_index_ex10_clauses as clauses
        import build_index_licdist_edgar as licdist
        factor, least = licdist.LEAN
        screened = ("edgar-ex10-coc-tfc-mfn-2022", "edgar-ex10-excl-uncap-transition-2022",
                    "edgar-ex10-rare-clauses-2022", "edgar-ex10-licences-2022", "edgar-ex10-renewal-notice-2022")
        high = set()
        for k, p in self.pos.items():
            rc = p.get("reader_check", {})
            if p["corpus"] not in screened or rc.get("kind") != "expert":
                continue
            fy, fn = rc["false_yes"], rc["false_no"]
            over = fy >= least and fy >= factor * fn
            self.assertEqual(rc.get("leans") == "high", over, k)
            self.assertEqual("LEANS HIGH" in p["caveat"], over, k)
            if over:
                high.add(k)
        self.assertEqual(high, {"edgar-ex10-no-solicit-of-customers", "edgar-ex10-covenant-not-to-sue",
                                "edgar-ex10-license-grant", "edgar-ex10-perpetual-or-irrevocable-license",
                                "edgar-ex10-affiliate-license-licensee", "edgar-ex10-renewal-notice"})
        # narrower than CUAD's label by design: its misses against that label are not a lean
        ta = self.pos["edgar-ex10-transition-assistance"]
        self.assertNotIn("leans", ta["reader_check"])
        self.assertNotIn("LEANS", ta["caveat"])
        c = {"false_positive": 1, "false_negative": 9}
        self.assertEqual((clauses.lean(c), clauses.lean(c, narrower=True)), ("low", None))

    def test_wide_positions_say_so_with_the_narrow_share(self):
        for parent, child, flag in (
                ("edgar-ex10-data-residency", "edgar-ex10-data-residency-fixed-location", "WIDER THAN DATA RESIDENCY"),
                ("edgar-ex10-covenant-not-to-sue", "edgar-ex10-covenant-not-to-sue-ip-challenge",
                 "WIDER THAN A COVENANT NOT TO SUE")):
            p, c = self.pos[parent], self.pos[child]["strata"]["all"]
            self.assertTrue(p["caveat"].startswith(flag) or flag in p["caveat"], parent)
            self.assertIn(child, p["caveat"])
            self.assertIn(f"{c['present']} of the {p['strata']['all']['present']}", p["caveat"], parent)


class Ex10CocTfcMfn(unittest.TestCase):
    """The EX-10 relationships screened and read for early termination for convenience, change of
    control and MFN. Each term is scored against CUAD's experts (a random 150 for the first two,
    all 510 for MFN) and a random 60 screened exhibits are read again blind by another model."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_coc_tfc_mfn as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-coc-tfc-mfn-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        cal = self.rd["cuad_calibration"]
        self.assertEqual(len(cal), 510)
        self.assertEqual(sum(1 for c in cal if c["sample"]), b.CUAD_SAMPLE)
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for f in b.FIELDS:
            c = self.audit["cuad_check"][f]
            self.assertEqual(c["passed"], c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80
                             and c["specificity"] >= 0.80, f)
        if not self.audit["cuad_check"][b.MFN]["passed"]:
            self.assertNotIn("edgar-ex10-most-favored-nation-clause", self.pos)
        if self.audit["second_reader"]["fields"]["scope"]["passed"] is False:
            self.assertNotIn("edgar-ex10-early-termination-for-convenience-whole-agreement", self.pos)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        for pid in ("edgar-ex10-early-termination-for-convenience-customer",
                    "edgar-ex10-early-termination-for-convenience-fee",
                    "edgar-ex10-change-of-control-termination-right"):
            self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10ExclUncapTransition(unittest.TestCase):
    """The EX-10 relationships screened and read for exclusive dealing, uncapped liability and
    transition assistance. Each term is scored against CUAD's experts on a random 150 contracts
    (transition assistance, narrower than CUAD's label by design, on specificity only) and a random
    60 screened exhibits are read again blind by another model."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_excl_uncap_transition as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-excl-uncap-transition-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        cal = self.rd["cuad_calibration"]
        self.assertEqual(len(cal), 510)
        self.assertEqual(sum(1 for c in cal if c["sample"]), b.CUAD_SAMPLE)
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for f in b.FIELDS:
            c = self.audit["cuad_check"][f]
            want = (c["specificity"] >= 0.80 if f in b.NARROWER else
                    c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80 and c["specificity"] >= 0.80)
            self.assertEqual(c["passed"], want, f)
        if not self.audit["cuad_check"][b.EXCL]["passed"]:
            self.assertFalse([p for p in self.pos if p.startswith("edgar-ex10-exclusive-dealing")])
        if not self.audit["cuad_check"][b.UNCAP]["passed"]:
            self.assertFalse([p for p in self.pos if p.startswith("edgar-ex10-uncapped-liability")])
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        if "edgar-ex10-transition-assistance-paid" in self.pos:
            self.assertIn("CONDITIONAL", self.pos["edgar-ex10-transition-assistance-paid"]["caveat"])


class Ex10TechGaps2(unittest.TestCase):
    """The EX-10 relationships screened and read for step-in, price benchmarking, a ban on
    publishing benchmarks, change control and an IP non-infringement warranty. No expert label exists: a random 60
    screened exhibits are read again blind by another model, and a random 20 read whole without
    the screen to measure what the screen and the passage reading miss."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_tech_gaps_2 as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-tech-gaps-2-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.full_read_check(self.rd))), self.audit["full_read_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["full_readings"]}), b.FULL_READS)
        self.assertLessEqual({s["id"] for s in self.rd["full_readings"]}, set(scr))
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        sr, fr = self.audit["second_reader"]["fields"], self.audit["full_read_check"]
        for f in b.FIELDS:
            pid = b.SHORT[f][0]
            ok = sr[f]["passed"] and fr[f]["passed"] is not False
            self.assertEqual(pid in self.pos, ok, f)
            if fr[f]["full_read_present"] >= b.FULL_MIN:
                self.assertEqual(fr[f]["passed"], fr[f]["recall"] >= b.FULL_FLOOR, f)
            if not ok:
                self.assertFalse([p for p in self.pos if p.startswith(pid)], f)
        for pid, p in self.pos.items():
            self.assertIn("NO EXPERT LABEL", p["caveat"], pid)
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        for pid in b.CONDITIONAL:
            self.assertEqual(pid in self.pos, pid not in self.audit["withheld"], pid)
            if pid in self.pos:
                self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10TechGaps(unittest.TestCase):
    """The EX-10 relationships screened and read for data residency, a named security standard,
    concrete security safeguards and business continuity. No expert label exists: a random 60
    screened exhibits are read again blind by another model, and a random 20 read whole without
    the screen to measure what the screen and the passage reading miss."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_tech_gaps as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-tech-gaps-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.full_read_check(self.rd))), self.audit["full_read_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["full_readings"]}), b.FULL_READS)
        self.assertLessEqual({s["id"] for s in self.rd["full_readings"]}, set(scr))
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        sr, fr = self.audit["second_reader"]["fields"], self.audit["full_read_check"]
        for f in b.FIELDS:
            pid = b.SHORT[f][0]
            ok = sr[f]["passed"] and fr[f]["passed"] is not False
            self.assertEqual(pid in self.pos, ok, f)
            if fr[f]["full_read_present"] >= b.FULL_MIN:
                self.assertEqual(fr[f]["passed"], fr[f]["recall"] >= b.FULL_FLOOR, f)
            if not ok:
                self.assertFalse([p for p in self.pos if p.startswith(pid)], f)
        for pid, p in self.pos.items():
            self.assertIn("NO EXPERT LABEL", p["caveat"], pid)
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        self.assertEqual(b.RTO[0] in self.pos, b.RTO[0] not in self.audit["withheld"])
        for pid in b.CONDITIONAL:
            self.assertEqual(pid in self.pos, pid not in self.audit["withheld"], pid)
            if pid in self.pos:
                self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10RenewalNotice(unittest.TestCase):
    """The EX-10 relationships screened and read for a notice period to stop (or exercise) a
    renewal and its days, checked against CUAD's experts on all 510 contracts (the days against
    the days parsed from CUAD's spans) and by a blind second reader of another model."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_renewal_notice as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-renewal-notice-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        cal = self.rd["cuad_calibration"]
        self.assertEqual(len(cal), 510)
        self.assertEqual(sum(1 for c in cal if c["sample"]), b.CUAD_SAMPLE)
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for f in b.FIELDS:
            c = self.audit["cuad_check"][f]
            want = (c["specificity"] >= 0.80 if f in b.NARROWER else
                    c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80 and c["specificity"] >= 0.80)
            self.assertEqual(c["passed"], want, f)
        for f in b.FIELDS:
            pid = b.SHORT[f][0]
            if not self.audit["cuad_check"][f]["passed"]:
                self.assertFalse([p for p in self.pos if p.startswith(pid)], f)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        d = self.audit["cuad_check"]["notice_days"]
        if d["compared"] >= b.DAYS_MIN:
            self.assertEqual(d["passed"], d["agreement"] >= b.DAYS_AGREEMENT)
        self.assertEqual(b.NOTICE[0] in self.pos, b.NOTICE[0] not in self.audit["withheld"])
        for pid in b.CONDITIONAL:
            if pid in self.pos:
                self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10Licences(unittest.TestCase):
    """The EX-10 relationships screened and read for a licence grant and whether a licence is
    non-transferable, perpetual or irrevocable, or extends to the licensee's affiliates. Each term
    is scored against CUAD's experts on a random sample of contracts and a random 60 screened
    exhibits are read again blind by another model."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_licences as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-licences-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        cal = self.rd["cuad_calibration"]
        self.assertEqual(len(cal), 510)
        self.assertEqual(sum(1 for c in cal if c["sample"]), b.CUAD_SAMPLE)
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for f in b.FIELDS:
            c = self.audit["cuad_check"][f]
            want = (c["specificity"] >= 0.80 if f in b.NARROWER else
                    c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80 and c["specificity"] >= 0.80)
            self.assertEqual(c["passed"], want, f)
        for f in b.FIELDS:
            pid = b.SHORT[f][0]
            if not self.audit["cuad_check"][f]["passed"]:
                self.assertFalse([p for p in self.pos if p.startswith(pid)], f)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        for pid in b.CONDITIONAL:
            if pid in self.pos:
                self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10RareClauses(unittest.TestCase):
    """The EX-10 relationships screened and read for a customer no-solicit, a third-party
    beneficiary, a covenant not to sue and a right of first refusal, offer or negotiation. Each
    term is scored against CUAD's experts on all 510 contracts and a random 60 screened exhibits
    are read again blind by another model."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_rare_clauses as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-rare-clauses-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["matched"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual(len({s["id"] for s in self.rd["second_readings"]}), b.SECOND_READS)
        self.assertLessEqual({s["id"] for s in self.rd["second_readings"]}, screened)
        cal = self.rd["cuad_calibration"]
        self.assertEqual(len(cal), 510)
        self.assertEqual(sum(1 for c in cal if c["sample"]), b.CUAD_SAMPLE)
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        for f, (pat, pad) in b.SCREENS.items():
            self.assertEqual(self.rd["screen"]["patterns"][f], {"pattern": pat, "pad_characters": pad})

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for f in b.FIELDS:
            c = self.audit["cuad_check"][f]
            want = (c["specificity"] >= 0.80 if f in b.NARROWER else
                    c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80 and c["specificity"] >= 0.80)
            self.assertEqual(c["passed"], want, f)
        for f in b.FIELDS:
            pid = b.SHORT[f][0]
            if not self.audit["cuad_check"][f]["passed"]:
                self.assertFalse([p for p in self.pos if p.startswith(pid)], f)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                if key in a:
                    self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                     f"{pid}/{key}")
        for pid in b.CONDITIONAL:
            if pid in self.pos:
                self.assertIn("CONDITIONAL", self.pos[pid]["caveat"], pid)


class Ex10NonDisparagement(unittest.TestCase):
    """The EX-10 relationships screened and read for non-disparagement. The narrow covenant has no
    expert label (a blind second reader of every screened exhibit is its check); the CUAD-scope
    term is scored against CUAD's experts on all 510 contracts."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_nondisparagement as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-nondisparagement-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        self.assertEqual(json.loads(json.dumps(b.second_reader_check(self.rd))), self.audit["second_reader"])
        self.assertEqual(json.loads(json.dumps(b.cuad_check(self.rd))), self.audit["cuad_check"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_screen_and_the_readings_cover_everything(self):
        b = self.b
        scr = self.rd["edgar_screen"]
        screened = {k for k, v in scr.items() if v["windows"]}
        self.assertEqual({r["id"] for r in self.rd["readings"]}, screened)
        self.assertEqual({r["id"] for r in self.rd["second_readings"]}, screened)
        self.assertEqual(len(self.rd["cuad_calibration"]), 510)
        for c in self.rd["cuad_calibration"]:
            self.assertEqual("reading" in c, bool(c["windows"]), c["title"])
        firsts = {r["id"]: r["reader_model"] for r in self.rd["readings"]}
        for s in self.rd["second_readings"]:
            self.assertNotEqual(s["reader_model"], firsts[s["id"]], s["id"])
        self.assertEqual(self.rd["screen"]["pattern"], b.SCREEN)

    def test_the_gates_and_the_caveats(self):
        b = self.b
        for k in b.FIELDS:
            f = self.audit["second_reader"]["fields"][k]
            self.assertEqual(f["passed"], f["agreement"] >= 0.90 and (f["positive_agreement"] or 0) >= 0.80, k)
        c = self.audit["cuad_check"]["cuad_scope"]
        self.assertEqual(c["passed"], c["agreement"] >= 0.90 and c["sensitivity"] >= 0.80 and c["specificity"] >= 0.80)
        if not c["passed"]:
            self.assertNotIn("edgar-ex10-non-disparagement-cuad-scope", self.pos)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90, pid)
            self.assertIn(p.get("see_also"), set(P) | {None}, pid)
            a = p["strata"]["all"]
            for key in ("n", "present", "absent"):
                self.assertEqual(p["strata"]["technology"][key] + p["strata"]["other-services"][key], a[key],
                                 f"{pid}/{key}")
        self.assertIn("CONDITIONAL", self.pos["edgar-ex10-non-disparagement-mutual"]["caveat"])


class Ex10Indemnity(unittest.TestCase):
    """The EX-10 relationships read for the terms of an indemnity and for acceptance. No expert labels:
    a blind second reader is the only check."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, SCRIPTS)
        import build_index_ex10_indemnity as b
        cls.b = b
        cls.rd = b.load()
        with open(os.path.join(ROOT, "data", "ex10-indemnity-audit.json")) as f:
            cls.audit = json.load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == b.CORPUS_ID}

    def test_audit_and_figures_follow_from_the_readings(self):
        b = self.b
        again = b.second_reader_check(self.rd)
        self.assertEqual(json.loads(json.dumps(again)), self.audit["second_reader"])
        recs = b.records(self.rd)
        positions, withheld = b.build_positions(recs, self.audit)
        self.assertEqual(json.loads(json.dumps(positions)), json.loads(json.dumps(self.pos)))
        self.assertEqual(sorted(positions), self.audit["indexed"])
        self.assertEqual(withheld, self.audit["withheld"])
        self.assertEqual(len(recs), C[b.CORPUS_ID]["n_documents"])

    def test_the_targeted_re_read_follows_from_the_readings_and_keeps_its_floor(self):
        b = self.b
        t = b.targeted_check(self.rd)
        self.assertEqual(json.loads(json.dumps(t)), self.audit["targeted_re_read"])
        firsts = {r["id"]: r for r in self.rd["readings"]}
        chosen = {r["id"] for r in self.rd["targeted_second_readings"]}
        randomly = {r["id"] for r in self.rd["second_readings"]}
        self.assertFalse(chosen & randomly)
        # every exhibit where the first reader found a targeted term was read a second time
        for i, r in firsts.items():
            if any(r[k]["present"] is True for k in b.TARGETED):
                self.assertIn(i, chosen | randomly, i)
        models = {r["reader_model"] for r in self.rd["targeted_second_readings"]}
        self.assertFalse(models & {r["reader_model"] for r in self.rd["readings"]})
        for k in b.TARGETED_REPORT:
            f = t["fields"][k]
            self.assertEqual(f["read_again"], f["first_reader_found"], k)
            self.assertEqual(f["passed"], f["share"] >= b.CONFIRM_FLOOR, k)
            self.assertTrue(f["passed"], k)

    def test_the_gate_and_the_caveats(self):
        fields = self.audit["second_reader"]["fields"]
        for k, f in fields.items():
            if f["passed"] is not None:
                self.assertEqual(f["passed"], f["agreement"] >= 0.90, k)
        for pid, p in self.pos.items():
            self.assertIn("MODEL-READ", p["caveat"], pid)
            self.assertGreaterEqual(p["reader_check"]["agreement"], 0.90, pid)
            if p["kind"] == "presence":
                a = p["strata"]["all"]
                for t, o in (("technology", "other-services"),):
                    for key in ("n", "present", "absent"):
                        self.assertEqual(p["strata"][t][key] + p["strata"][o][key], a[key], f"{pid}/{key}")
        for pid, p in self.pos.items():
            if "source_presence_position" in p:
                self.assertIn("CONDITIONAL", p["caveat"], pid)
                self.assertIn(p["source_presence_position"], self.pos, pid)

    def test_a_dependent_question_is_tested_only_where_both_readers_found_its_parent(self):
        b, fields = self.b, self.audit["second_reader"]["fields"]
        firsts = {r["id"]: r for r in self.rd["readings"]}
        for f, parent in b.PARENT.items():
            if not parent:
                continue
            n = sum(1 for s in self.rd["second_readings"]
                    if s[parent]["present"] is True and firsts[s["id"]][parent]["present"] is True)
            self.assertLessEqual(fields[f]["compared"], n, f)
            pid = b.PRESENCE[f][0]
            if fields[f]["compared"] < 5:
                self.assertNotIn(pid, self.pos)
                self.assertIn(pid, self.audit["withheld"])


class PrivateDealCorpus(unittest.TestCase):
    """Private-target purchase agreements: a random sample, model-read and quote-audited."""

    @classmethod
    def setUpClass(cls):
        d = os.path.join(ROOT, "data")
        with open(os.path.join(d, "edgar-private-readings.yaml")) as f:
            cls.doc = yaml.safe_load(f)
        cls.readings = cls.doc["readings"]
        with open(os.path.join(d, "edgar-private-manifest.yaml")) as f:
            cls.manifest = yaml.safe_load(f)
        with open(os.path.join(d, "private-deal-calibration-readings.yaml")) as f:
            cls.calib = yaml.safe_load(f)
        cls.pos = {k: v for k, v in P.items() if v["corpus"] == "edgar-private-deals-2022"}
        cls.corpus = C["edgar-private-deals-2022"]

    def test_figures_follow_from_the_readings(self):
        import build_index_private_edgar as b
        positions, strata, second = b.build_positions(self.readings, self.doc["population"])
        self.assertEqual(json.loads(json.dumps(positions)), self.pos)
        self.assertEqual(len(strata["all"]), self.corpus["n_documents"])
        self.assertEqual(self.corpus["measurement"], "model-extracted")
        self.assertEqual(self.corpus["second_reader"], json.loads(json.dumps(second)))
        self.assertEqual(len(self.pos), len(b.FIELDS) + 2)
        for pid, p in self.pos.items():     # no expert check exists, and every figure says so
            self.assertIn("NOT checked against expert labels", p["caveat"], pid)
            self.assertIn("random sample", p["caveat"], pid)
            self.assertNotIn("reader_check", p, pid)
            a = p["strata"]["all"]
            parts = [p["strata"][t] for t in b.TYPES if t in p["strata"]]
            if len(parts) == 2:
                for key in ("n", "present", "n_present", "n_parsed"):
                    if key in a:
                        self.assertEqual(sum(x[key] for x in parts), a[key], f"{pid}/{key}")
            if "prevalence" in a:
                lo, hi = wilson(a["present"], a["n"])
                self.assertEqual(a["wilson95"], [round(lo, 4), round(hi, 4)], pid)

    def test_the_sample_is_drawn_from_the_listed_population(self):
        rows = {r["id"]: r for r in self.manifest["exhibits"]}
        listed = {i for i, r in rows.items() if r["family"] in ("equity-purchase", "asset-purchase")
                  and "duplicate_of" not in r and "restated_by" not in r}
        self.assertEqual(len(listed), self.doc["population"])
        ids = [r["id"] for r in self.readings]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(set(ids), listed)
        self.assertEqual(len(ids), self.doc["agreements_read"])
        self.assertEqual(self.corpus["exhibits_read"], len(ids))
        for r in self.readings:
            self.assertEqual(r["sha1"], rows[r["id"]]["sha1"], r["id"])
            self.assertTrue(r["reader_model"], r["id"])
        self.assertEqual(dict(collections.Counter(r["reader_model"] for r in self.readings)),
                         self.doc["reader_models"])
        self.assertEqual(self.corpus["reader_models"], self.doc["reader_models"])

    def test_every_yes_has_a_quote(self):
        import build_index_private_edgar as b
        for r in self.readings:
            for reading in (r, r.get("second_reading")):
                if not reading:
                    continue
                for f in b.FIELDS:
                    if reading["answers"][f] is True:
                        self.assertIn(f, reading["quotes"], f"{r['id']}/{f}")
                    self.assertIn(reading["answers"][f], (True, False, None))
                if reading["survival_months"] is not None:
                    self.assertEqual(reading["survival"], "period", r["id"])
        self.assertEqual(sum(1 for r in self.readings if "second_reading" in r), self.doc["second_readings"])

    def test_the_pattern_reader_is_recorded_as_failed_and_feeds_nothing(self):
        check = self.calib["pattern_reader_check"]
        self.assertEqual(len(self.calib["readings"]), 36)
        for q, t in check.items():
            self.assertEqual(t["passed"], t["agree"] / t["compared"] >= 0.95, q)
        self.assertEqual([q for q, t in check.items() if t["passed"]], ["rw-insurance"])
        with open(os.path.join(SCRIPTS, "build_index_private_edgar.py")) as f:
            self.assertNotIn("import private_deal_reader", f.read())

    def test_title_screen(self):
        import harvest_edgar as h
        self.assertEqual(h.private_family("STOCK PURCHASE AGREEMENT"), "equity-purchase")
        self.assertEqual(h.private_family("MEMBERSHIP INTEREST PURCHASE AGREEMENT"), "equity-purchase")
        self.assertEqual(h.private_family("ASSET PURCHASE AGREEMENT"), "asset-purchase")
        self.assertEqual(h.private_family("FIRST AMENDMENT TO ASSET PURCHASE AGREEMENT"), "amendment-only")
        self.assertEqual(h.private_family("AMENDED AND RESTATED EQUITY PURCHASE AGREEMENT"), "equity-purchase")
        self.assertEqual(h.private_family("SECURITIES PURCHASE AGREEMENT"), "securities-purchase")
        self.assertEqual(h.private_family("AGREEMENT AND PLAN OF MERGER"), "merger-agreement")


class MergerCategories(unittest.TestCase):
    def test_reader_on_written_examples(self):
        import merger_reader as r
        t = ("\u201cKnowledge of the Company\u201d means the actual knowledge, after reasonable inquiry, of the "
             "persons listed. The parties agree that irreparable damage would occur and that the parties shall "
             "be entitled to seek an injunction. If within nine (9) months after such termination the Company "
             "enters into an Acquisition Proposal, it shall pay the Termination Fee.")
        self.assertEqual(r.knowledge_definition(t), "Constructive knowledge")
        self.assertEqual(r.specific_performance(t), '"entitled to seek" specific performance')
        self.assertEqual(r.tail_period(t), "within 9 months")
        self.assertEqual(r.knowledge_definition(t.replace(", after reasonable inquiry,", "")), "Actual knowledge")
        self.assertEqual(r.specific_performance(t.replace("to seek an", "to an")),
                         '"entitled to" specific performance')
        self.assertEqual(r.tail_period(t.replace("within nine (9) months after",
                                                 "on or prior to the first (1st) anniversary of")), "within 12 months")
        # a look-back in the no-shop is not a tail
        self.assertIsNone(r.tail_period("any confidentiality agreement for an Acquisition Proposal entered into "
                                        "within the three (3) month period immediately preceding the date hereof, "
                                        "and terminate all access."))


class PersonalData(unittest.TestCase):
    """Individuals stay out of shipped language: no exemplar names one, and no exhibit title
    carries a signature block. Company names identify the documents read and are not covered."""

    def test_no_exemplar_names_a_person(self):
        sys.path.insert(0, SCRIPTS)
        from personal_data import names_a_person
        bad = [(pid, e.get("text", "")[:80]) for pid, p in P.items()
               for e in (p.get("exemplars") or []) if names_a_person(e.get("text", ""))]
        with open(os.path.join(ROOT, "data", "acord-exemplars.yaml")) as f:
            for pid, rows in yaml.safe_load(f)["precedents"].items():
                bad += [(pid, r["text"][:80]) for r in rows if names_a_person(r["text"])]
        self.assertEqual(bad, [])

    def test_no_title_carries_a_signature_block(self):
        sys.path.insert(0, SCRIPTS)
        from personal_data import strip_signature
        bad = []

        def walk(node, name):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k == "title" and isinstance(v, str) and strip_signature(v) != v:
                        bad.append((name, v[-80:]))
                    else:
                        walk(v, name)
            elif isinstance(node, list):
                for v in node:
                    walk(v, name)

        data = os.path.join(ROOT, "data")
        for name in sorted(os.listdir(data)):
            if name.endswith(".yaml"):
                with open(os.path.join(data, name)) as f:
                    walk(yaml.safe_load(f), name)
        self.assertEqual(bad, [])

    def test_the_check_itself(self):
        sys.path.insert(0, SCRIPTS)
        from personal_data import names_a_person, strip_signature
        self.assertTrue(names_a_person("Mr. Example agrees to keep the terms confidential."))
        self.assertTrue(names_a_person("ACME LLC By: /s/ A Person"))
        self.assertFalse(names_a_person("The Receiving Party shall hold the information in confidence."))
        self.assertEqual(strip_signature("[Signature Page to Agreement] ACME LLC By: Name: Title"),
                         "[Signature Page to Agreement] ACME LLC")
        self.assertEqual(strip_signature("[FORM OF] SERVICES AGREEMENT"), "[FORM OF] SERVICES AGREEMENT")


if __name__ == "__main__":
    unittest.main()
