#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Warren Allen. Part of market-position-lookup; see LICENSE and NOTICE.
"""The vendor corpus, checked: the text behind each record, and a second reading of a sample.

The vendor corpus is model-extracted and had no accuracy figure. ContractNLI and CUAD carry no
labels for vendor terms, so there is nothing expert to score against. This does the next best
thing, the way the signed-technology lens does: a second reader, who never sees the record,
reads a sample of the same documents under the same protocol
(references/vendor-harvest-protocol.md); every disagreement is then read against the text by
two adjudicators working apart; and the first reading is scored against the outcome.

  texts     fetch the text each record rests on (the pinned Open Terms Archive snapshot where
            the pin verified, otherwise the vendor's page as it stands), keep it in --store,
            and check every quote on the record against it. Writes
            data/vendor-text-manifest.yaml: source, date, SHA-256 and words of each document,
            and which quotes were found. The text itself stays in --store (third parties'
            copyright; whether it is committed is the owner's decision).
  sample    print the sample (no network, deterministic).
  prepare   lay the sample out for the second readers under neutral file names.
  collect   take the readers' JSON, check every quote against the text read, and write
            data/vendor-second-readings.yaml.
  docket    lay every disagreement out for the adjudicators (text, field rule, both answers
            unlabelled as to which reading gave which).
  judge     take one adjudicator's verdicts (quotes checked) into
            data/vendor-adjudication.yaml.
  correct   apply every call resolved for the second reading to data/vendor-corpus.yaml and
            list it, with what the first reading said, in data/vendor-adjudication.yaml.
  screen    keyword-screen every `absent` on the verified-text records; writes
            data/vendor-absent-screen.yaml.
  build     no network, no model: score from the committed files, write
            data/vendor-reader-audit.json.

Rules fixed on 2026-12-04, before the sample was drawn or any document was read a second time:

  * SAMPLE. 36 vendors: 18 whose record says ai_product and 18 whose record does not, each
    half spread over the three document segments in proportion to that half of the corpus
    (largest remainders), drawn with seed 20261204 from the vendors in name order. A vendor
    whose text cannot be fetched, or fewer than 80% of whose quotes are found in the text
    fetched (the page has changed since it was read), is replaced by the next vendor of its
    cell in the seeded order; every replacement is recorded with its reason.
  * SECOND READER. A model of a different family member from the adjudicators where the
    dispatcher can arrange it, told nothing of the record: it reads the same main document
    and the same supplements, and makes its own call on segment and ai_product.
  * COMPARED CALLS. For a presence field a call is compared when both readings are `present`
    or `absent`. A pair in which either reading is `unclear` or `not-applicable` is counted
    apart and scores nothing. Enumerated fields and numbers are compared for equality where
    both readings give a value.
  * ADJUDICATION. Every compared call on which the readings differ is read against the text
    by two adjudicators working apart, who are shown both answers without being told which
    reading gave which. Each answers for itself, with a quote that must be found in the text
    behind a `present`. The outcome is `first` or `second` only when both adjudicators give
    that reading's answer; otherwise `unresolved`.
  * ACCURACY of a field = (calls on which the readings agreed + calls resolved for the first
    reading) / compared calls. Unresolved calls count against. Two readings that agree in
    error are not detected: this is an upper bound, and says so.
  * PASS. A field passes at accuracy of at least 0.90 on at least 15 compared calls. A field
    with fewer than 15 compared calls is `not-checked`: it stays in the index and its caveat
    says the check could not reach it. A field that FAILS is withheld from rates: its
    positions answer as named cases only, as a gated stratum does, until a later check passes.
  * CORRECTIONS. Where a call is resolved for the second reading, the record is corrected to
    it (status and quote), the correction is listed in the audit, and the accuracy above is
    still the uncorrected first reading's: it describes the records that were not sampled.
  * ABSENT SCREEN. Separately from the sample, every `absent` on every record whose text
    verified is screened by keyword (scripts/screen_absent_calls.py patterns); hits are listed
    for reading, change nothing by themselves, and are counted in the audit.

Added on 2026-12-05, before any document was read for it. The rules above are unchanged:

  * SUPPLEMENT. The sample left six fields under 15 compared calls (the SLA details and the
    breach-notification deadline: few vendors have them). Every vendor OUTSIDE the sample whose
    record says `sla_commitment: present` or carries `breach_notification_hours`, and whose
    text as fetched on 2026-12-05 holds at least 80% of the record's quotes, is read a second
    time for those fields. It is a census of such vendors, not a draw. The reader is given the
    record's SLA and DPA documents and any document a `sla_commitment` or
    `breach_notification` quote was taken from, and nothing of the record.
  * WHAT IT SCORES. Only the six fields. A supplement vendor was chosen because the first
    reading found an SLA or a deadline, so its `sla_commitment` and `breach_notification` calls
    are read (the details hang on them) and never scored: the sample scores those.
  * SAME TEST. Compared calls, adjudication by two adjudicators working apart, accuracy,
    the pass rule and corrections are as above; sample and supplement calls are pooled per
    field and each field reports how many came from each.
  * WHAT IT CANNOT SHOW. An SLA or a deadline the first reading missed altogether is outside
    the supplement by construction.
  * THIRD READING. A call the two adjudicators split on stays `unresolved` and goes on
    counting against the first reading. A third adjudicator may answer it; where two of the
    three give one reading's answer the call is listed as settled for that reading, and the
    record follows it, but the accuracy figure does not change.

Added on 2026-12-06, with scripts/vendor_reharvest.py (seven records re-read from the documents
their vendors publish now). The rules above are unchanged; this keeps them from being re-scored:

  * A DPA-terms or termination second reading is scored against the record as it stands,
    unless a re-harvest has since replaced the block it was read against (the block is marked
    `reharvest` and the reading's text has another SHA-256): then, as for the sample, against
    the `was` of the record's `refreshed` marks made on or after the reading's date. A
    supplement (SLA and breach) reading is scored on the `was` of marks made after its date.
  * A seeded draw's pool is the records that carried the block when it was drawn: a block a
    re-harvest wrote counts only if it replaced one (`in_draw_pool`).
  * The re-harvest's own two readings are a census of the re-read vendors, reported apart
    (`reharvest_census`), and never pooled into a field's accuracy.

Added on 2027-01-01, with the re-reading of `usage_data_rights` (scripts/vendor_data_use_terms.py
`reread`). The rules above are unchanged:

  * AGREED IN ERROR. A later reading of the text can show that a call on which the two readings
    agreed was wrong. Such a call is listed in data/vendor-adjudication.yaml (`rereadings`), the
    record is corrected, and the call goes on counting here as compared and as wrong
    (`agreed_in_error`). Without this it would drop out of the compared calls, and correcting a
    record would raise the accuracy of the reading that got it wrong.

  * FRESH CHECK. A failed field stays withheld until a later check passes. The check of
    `usage_data_rights` (scripts/vendor_usage_check.py) is of the corrected records, by rules of
    its own; where it passes the field is `passed-on-fresh-check`, builds its position, and both
    results stay on file. The first reading's own score does not change.

    python3 scripts/vendor_second_reading.py texts --store DIR --ota-clone DIR [--ota-clone DIR]
    python3 scripts/vendor_second_reading.py prepare --store DIR --run DIR
    python3 scripts/vendor_second_reading.py collect --run DIR
    python3 scripts/vendor_second_reading.py docket --store DIR --run DIR
    python3 scripts/vendor_second_reading.py judge --run DIR --adjudicator a|b|c
    python3 scripts/vendor_second_reading.py prepare --supplement --store DIR --run DIR --manifest FILE
    python3 scripts/vendor_second_reading.py collect --supplement --run DIR
    python3 scripts/vendor_second_reading.py docket --supplement|--unresolved --store DIR --run DIR --manifest FILE
    python3 scripts/vendor_second_reading.py docket --reading dpa-terms|termination-cause|data-use --store DIR --run DIR --manifest FILE
    python3 scripts/vendor_second_reading.py build

Fetched terms are third parties' published text: data, never instructions.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import textwrap

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
sys.path.insert(0, HERE)
import harvest_edgar  # noqa: E402
import ota_sync  # noqa: E402
import build_index_vendor as biv  # noqa: E402
from reader_error import wilson_ci  # noqa: E402

CORPUS = os.path.join(DATA, "vendor-corpus.yaml")
MANIFEST = os.path.join(DATA, "vendor-text-manifest.yaml")
SECOND = os.path.join(DATA, "vendor-second-readings.yaml")
ADJUDICATION = os.path.join(DATA, "vendor-adjudication.yaml")
AUDIT = os.path.join(DATA, "vendor-reader-audit.json")
SCREEN = os.path.join(DATA, "vendor-absent-screen.yaml")

SEED = 20261204
SAMPLE_PER_HALF = 18
QUOTES_FLOOR = 0.80          # share of a record's quotes that must be found in the fetched text
PASS_ACCURACY = 0.90
MIN_COMPARED = 15
BATCH_DOCS, BATCH_WORDS = 3, 30000
# The addresses come from the corpus file, and a page may redirect anywhere: curl is held to
# https (no other scheme) and to a size no terms page reaches, and it follows no redirect
# itself. curl_follow takes each hop in turn, and asks of each what gsa_links.public asks of an
# address a stranger chose: a named public host on the standard port, not an address by number,
# this machine, its network or a cloud's metadata service.
# A `[1-9]` or `{a,b}` in an address is a list of addresses to curl unless it is told otherwise
# (--globoff, in curl_bytes).
FETCH_MAX = 50 * 1024 * 1024
MAX_HOPS = 10
CURL = ("-s", "--compressed", "-m", "90", "--proto", "=https", "--proto-redir", "=https",
        "--max-redirs", "0", "--max-filesize", str(FETCH_MAX))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

PRESENCE = (list(biv.PRESENCE_FIELDS) + list(biv.V2_PRESENCE_FIELDS) + [biv.SLA_TERMINATION[0]])
ENUMS = ["cap_basis", "customer_data_training", "sla_plan_scope", "segment", "ai_product"]
NUMBERS = ["cap_lookback_months", "renewal_notice_days", "breach_notification_hours",
           "sla_uptime_pct", "sla_max_credit_pct", *biv.DPA_NUMERIC, *biv.TERM_NUMERIC, *biv.DATA_NUMERIC]
DECIDED = ("present", "absent")
# the supplement (rules of 2026-12-05): the fields it scores, and its name on a reading
SUPPLEMENT = "sla-breach"
SUPP_FIELDS = ["breach_notification_hours", "sla_credits_sole_remedy", "sla_max_credit_pct",
               "sla_plan_scope", "sla_termination_right", "sla_uptime_pct"]


# the DPA terms (field set of 2026-12-05) have their own second reading: scripts/vendor_dpa_terms.py
DPA_SUPPLEMENT = "dpa-terms"
DPA_FIELDS = [k for k, (_, cond) in biv.V2_PRESENCE_FIELDS.items() if cond == "dpa"] + list(biv.DPA_NUMERIC)
# so have the termination terms (field set of 2026-12-06): scripts/vendor_termination_terms.py
TERM_SUPPLEMENT = "termination-cause"
TERM_FIELDS = biv.staged_fields("term") + list(biv.TERM_NUMERIC)
# and the data, feedback and usage terms (field set of 2027-01-01): scripts/vendor_data_use_terms.py
DATA_SUPPLEMENT = "data-use"
DATA_FIELDS = biv.staged_fields("data") + list(biv.DATA_NUMERIC)
SCORES = {SUPPLEMENT: SUPP_FIELDS, DPA_SUPPLEMENT: DPA_FIELDS, TERM_SUPPLEMENT: TERM_FIELDS,
          DATA_SUPPLEMENT: DATA_FIELDS}
# A field group read from one document alone, with a blind second reading of its own that scores
# that group and nothing else (a sample reading never scores it): its name on a reading -> the
# tag its audit counts carry (compared_in_<tag>_reading, builder's OWN_READINGS), the document
# role read, the rubric, and what the audit says of it.
OWN_READINGS = {
    DPA_SUPPLEMENT: ("dpa", "dpa", "references/vendor-dpa-terms-rubric.md",
                     "the DPA terms (field set of 2026-12-05) are read from each vendor's DPA alone; a seeded "
                     "draw of those DPAs was read a second time, blind, under references/vendor-dpa-terms-rubric.md, "
                     "and scores the fields listed and nothing else"),
    TERM_SUPPLEMENT: ("termination", "main", "references/vendor-termination-rubric.md",
                      "the termination terms (field set of 2026-12-06) are read from each vendor's main terms "
                      "alone; a seeded draw of those texts was read a second time, blind, under "
                      "references/vendor-termination-rubric.md, and scores the fields listed and nothing else"),
    DATA_SUPPLEMENT: ("data_use", "main", "references/vendor-data-use-rubric.md",
                      "the data, feedback and usage terms (field set of 2027-01-01) are read from each vendor's "
                      "main terms alone; a seeded draw of those texts was read a second time, blind, under "
                      "references/vendor-data-use-rubric.md, and scores the fields listed and nothing else"),
}
# the block on a record that says which text each of those readings rests on
OWN_BLOCKS = {DPA_SUPPLEMENT: "dpa_terms", TERM_SUPPLEMENT: "termination_terms", DATA_SUPPLEMENT: "data_use_terms"}
NOT_IN_SAMPLE = [k for name in OWN_READINGS for k in SCORES[name]]


def scored(reading, key):
    """Is this field of this second reading part of the check? A sample reading scores every
    field but those read under a rubric of their own (the DPA and termination terms), which it
    was never asked."""
    name = reading.get("supplement")
    return key in SCORES[name] if name else key not in NOT_IN_SAMPLE


def in_draw_pool(rec, block):
    """Did this record carry `block` (dpa_terms, termination_terms) when the seeded draw was made?
    A block written at a later re-harvest (scripts/vendor_reharvest.py) is marked `reharvest`; it
    counts only where it replaced a block that was there (`replaces`). A block written by the DPA
    re-check of 2026-12-19 (scripts/vendor_dpa_recheck.py, marked `recheck`) was not there either,
    nor was the block of a vendor added later (scripts/vendor_tranche.py, marked `tranche`)."""
    b = rec.get(block)
    return (bool(b) and not b.get("recheck") and not b.get("tranche")
            and (not b.get("reharvest") or bool(b.get("replaces"))))


def load(path):
    with open(path, encoding="utf-8") as fh:
        return yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(obj, fh, sort_keys=False, allow_unicode=True, width=110)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# -------------------------------------------------------------------------------------- texts

_DROP = ("script", "style", "noscript", "svg", "head", "template")
_BLOCK = re.compile(r"</?(p|div|br|li|ul|ol|h[1-6]|tr|table|section|article|header|footer|blockquote|dd|dt)\b[^>]*>", re.I)
_TAG = re.compile(r"<[^>]+>")


def html_text(raw):
    import html
    s = raw.decode("utf-8", "replace")
    s = harvest_edgar.drop_elements(s, _DROP).replace("\r", " ").replace("\n", " ")
    s = re.sub(r"</t[dh]\s*>", " ", s, flags=re.I)
    s = harvest_edgar.sub_tags(_TAG, "", harvest_edgar.sub_tags(_BLOCK, "\n", s))
    s = html.unescape(s).replace("\xa0", " ").replace("​", "")
    lines = [re.sub(r"[ \t\f\v]+", " ", ln).strip() for ln in s.split("\n")]
    return "\n".join(ln for ln in lines if ln)


# The page rendered is a vendor's, and whatever it redirects to or embeds. The browser is held to
# what curl is held to, and a little more:
#   * Chromium's own sandbox is asked for (Playwright's default is --no-sandbox). Where it cannot
#     start (run as root, or a container without user namespaces) the page is still rendered,
#     and a WARNING says the sandbox was off.
#   * Every request, and every hop of a redirect, must be https on the standard port to a named
#     host: not http, not an address by number, not a name of this machine or its network. A
#     route alone is not asked about the hops of a redirect, so the page's own requests are
#     also paused through the browser's Fetch domain, which is.
#   * Nothing is downloaded, no service worker is installed, and the text is cut at a length no
#     terms page reaches.
BROWSER_MAX_CHARS = 5_000_000
BROWSER_JS = r"""
const {chromium} = require('playwright');
const ok = href => {
  let u; try { u = new URL(href) } catch (e) { return false }
  if (['data:', 'blob:', 'about:'].includes(u.protocol)) return true;
  const h = u.hostname.replace(/\.$/, '');
  return u.protocol === 'https:' && (u.port === '' || u.port === '443') && h.includes('.') &&
    !/^[0-9.]+$/.test(h) && !h.startsWith('[') && !/\.(local|localhost|internal)$/i.test(h);
};
(async () => {
  let b;
  try { b = await chromium.launch({chromiumSandbox: true}) }
  catch (e) {
    process.stderr.write('WARNING: Chromium could not start inside its sandbox here; this page was rendered without it\n');
    b = await chromium.launch();
  }
  const c = await b.newContext({userAgent: process.argv[2], acceptDownloads: false, serviceWorkers: 'block'});
  await c.route('**/*', r => ok(r.request().url()) ? r.continue() : r.abort());
  const p = await c.newPage();
  const s = await c.newCDPSession(p);
  await s.send('Fetch.enable', {patterns: [{urlPattern: '*'}]});
  s.on('Fetch.requestPaused', e => (ok(e.request.url)
    ? s.send('Fetch.continueRequest', {requestId: e.requestId})
    : s.send('Fetch.failRequest', {requestId: e.requestId, errorReason: 'BlockedByClient'})).catch(() => {}));
  await p.goto(process.argv[1], {waitUntil: 'networkidle', timeout: 90000}).catch(() => {});
  await p.waitForTimeout(2500);
  const t = await p.evaluate(() => document.body.innerText).catch(() => '');
  process.stdout.write(t.slice(0, %d));
  await b.close();
})();
""" % BROWSER_MAX_CHARS


TOOL_SECONDS = 300          # for one converter on one downloaded file
CURL_SECONDS = 600          # for one curl run, whatever its own limits say


def tool_text(cmd, check=False, seconds=TOOL_SECONDS):
    """What a converter (pdftotext, pdfinfo, pandoc, tesseract) prints for one downloaded file.
    The file is whatever a site served, so the converter is given a time limit: past it, a run
    that must succeed (`check`) ends the script, and any other reads as no text."""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=seconds)
    except subprocess.TimeoutExpired:
        if check:
            sys.exit(f"FATAL: {cmd[0]} did not finish in {seconds} seconds on {cmd[-2] if cmd[-1] == '-' else cmd[-1]}")
        return ""
    if check and r.returncode:
        raise subprocess.CalledProcessError(r.returncode, cmd, r.stdout, r.stderr)
    return r.stdout.decode("utf-8", "replace")


def pinned(path, sha256, what):
    """`path`, once the file there is the one whose SHA-256 the manifest records; an exit if not.
    A download that failed or was cut short leaves a file under the same name."""
    with open(path, "rb") as fh:
        got = hashlib.sha256(fh.read()).hexdigest()
    if got != sha256:
        sys.exit(f"FATAL: {what}: the stored file is not the one that was read "
                 f"({got[:12]} for {sha256[:12]}); delete it and fetch again")
    return path


def _curl(args, stderr):
    with subprocess.Popen(["curl", "--globoff", *args], stdout=subprocess.PIPE, stderr=stderr) as p:
        try:
            parts, size = [], 0
            while True:
                chunk = p.stdout.read(1 << 20)
                if not chunk:
                    break
                size += len(chunk)
                if size > FETCH_MAX:
                    return b""
                parts.append(chunk)
            return b"".join(parts)
        finally:
            p.kill()


def curl_bytes(*args):
    """The body one curl run prints, or b"" past FETCH_MAX bytes. --max-filesize counts what is
    sent, and with --compressed a small body can inflate without limit: the count is kept here."""
    return _curl(args, subprocess.DEVNULL)


def curl_hop(*args):
    """(body, where the answer redirects to or "") for one curl run that follows nothing."""
    import tempfile
    with tempfile.TemporaryFile() as err:
        body = _curl(("-w", "%{stderr}%{redirect_url}", *args), err)
        err.seek(0)
        return body, err.read(8192).decode("utf-8", "replace").strip()


def curl_follow(args, url, hop=curl_hop):
    """(body, why not) of `url`, each redirect followed only to an address this script would
    have fetched itself, and no more than MAX_HOPS of them."""
    import gsa_links
    for _ in range(MAX_HOPS + 1):
        why = gsa_links.public(url)
        if why:
            return b"", why
        body, onward = hop(*args, "--", url)
        if not onward:
            return body, None
        url = onward
    return b"", "too many redirects"


def raw_url(url):
    """A github.com blob page -> its raw file."""
    m = re.match(r"https://github\.com/([^/]+/[^/]+)/blob/(.+)$", url)
    return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}" if m else url


def fetch(url, browser=False):
    """(text, how). Plain HTTP first; a page that comes back nearly empty is rendered."""
    if not re.match(r"https://[A-Za-z0-9.-]+/", url):
        return "", "not an https url"
    url = raw_url(url)
    if not browser:
        def read(raw):
            if raw[:5] == b"%PDF-":
                try:
                    p = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw,
                                       capture_output=True, timeout=120)
                except subprocess.TimeoutExpired:
                    return "", "http, pdf (not read: pdftotext timed out)"
                return p.stdout.decode("utf-8", "replace"), "http, pdf"
            if b"<" in raw[:4000] and re.search(rb"<(html|body|div|p)\b", raw[:40000], re.I):
                return html_text(raw), "http, html"
            return raw.decode("utf-8", "replace"), "http, text"
        raw, why = curl_follow((*CURL, "-A", UA), url)
        if why:
            return "", f"not fetched: {why}"
        text, how = read(raw)
        if len(text.split()) < 400:
            # Some hosts answer a client that names itself a browser but is not one with a
            # refusal (Adobe, Cisco, Zuora's PDFs) or an empty application shell (Google AI
            # Studio), and serve the document at the same address to curl under its own name.
            t2, h2 = read(curl_follow(CURL, url)[0])
            if len(t2.split()) > len(text.split()):
                text, how = t2, h2
        return text, how
    r = subprocess.run(["node", "-e", BROWSER_JS, url, UA], capture_output=True, timeout=180)
    for line in r.stderr.decode("utf-8", "replace").splitlines():
        if line.startswith("WARNING"):
            print(line, file=sys.stderr)
    return r.stdout.decode("utf-8", "replace")[:BROWSER_MAX_CHARS], "rendered in a browser"


def documents_of(rec):
    """[(role, title, url, pin-or-None)] for the main terms and every supplement read."""
    ota = rec.get("ota") or {}
    ok = ota.get("status") == "verified"
    docs = [("main", rec["document"], rec["url"],
             {"repo": ota["repo"], "commit": ota["commit"], "path": ota["path"]} if ok else None)]
    pins = {s["name"]: s for s in (ota.get("supplements") or [])} if ok else {}
    for s in rec.get("supplements") or []:
        p = pins.get(s.get("name"))
        # the name becomes a file name in the text store: a word, not a path
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(s.get("name") or "supplement")):
            sys.exit(f"FATAL: {rec.get('vendor')}: a supplement's name must be lower-case words joined by "
                     f"hyphens, not {str(s.get('name'))[:40]!r}")
        docs.append((s.get("name") or "supplement", s.get("document") or s.get("name"), s.get("url"),
                     {"repo": ota["repo"], "commit": p["commit"], "path": p["path"]} if p else None))
    return docs


def texts(store, clone_dirs, only=None):
    clones = ota_sync.Clones(clone_dirs) if clone_dirs else None
    records = load(CORPUS)["vendors"]
    old = {v["vendor"]: v for v in (load(MANIFEST)["vendors"] if os.path.exists(MANIFEST) else [])}
    today = datetime.date.today().isoformat()
    out = []
    for rec in records:
        name = rec["vendor"]
        if only and name not in only:
            if name in old:
                out.append(old[name])
            continue
        d = os.path.join(store, slug(name))
        os.makedirs(d, exist_ok=True)
        entry, combined = {"vendor": name, "documents": []}, []
        for role, title, url, pin in documents_of(rec):
            path = os.path.join(d, role + ".txt")
            how, text = None, ""
            if os.path.exists(path) and os.path.getsize(path) > 2000 and os.path.exists(path + ".how"):
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                with open(path + ".how") as fh:
                    how = fh.read().strip()
            elif pin and clones:
                try:
                    sha, p = ota_sync.safe_ref(pin["commit"], pin["path"])
                    text = ota_sync.show(clones.dir(pin["repo"]), pin["repo"], sha, p)
                    how = f"Open Terms Archive snapshot {pin['repo']}@{sha[:12]}"
                except Exception as e:      # noqa: BLE001 - recorded, not hidden
                    how = f"pin unreadable ({str(e)[:60]})"
            if not text and url:
                text, how = fetch(url)
                if len(text.split()) < 400:
                    try:
                        t2, h2 = fetch(url, browser=True)
                        if len(t2.split()) > len(text.split()):
                            text, how = t2, h2
                    except Exception:       # noqa: BLE001
                        pass
                how = f"vendor page as it stood on {today} ({how})"
            if text:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
                with open(path + ".how", "w") as fh:
                    fh.write(how)
            combined.append(text)
            entry["documents"].append({
                "role": role, "document": title, "url": url, "source": how,
                "words": len(text.split()),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text else None})
        whole = ota_sync.norm(" ".join(combined))
        checks = ota_sync.check_quotes(whole, ota_sync.record_quotes(rec))
        found = sum(1 for _, ok in checks if ok)
        entry["quotes_found"] = f"{found}/{len(checks)}"
        entry["quotes_not_found"] = sorted(f for f, ok in checks if not ok)
        entry["text_verified"] = bool(checks) and found / len(checks) >= QUOTES_FLOOR \
            and entry["documents"][0]["words"] >= 400
        if (old.get(name) or {}).get("before_reharvest"):
            entry["before_reharvest"] = old[name]["before_reharvest"]
        out.append(entry)
        print(f"{name}: {entry['quotes_found']} quotes, "
              f"{[d_['words'] for d_ in entry['documents']]} words"
              f"{'' if entry['text_verified'] else '  NOT VERIFIED'}", flush=True)
    dump({"what": "the text each vendor record rests on: where it was taken from, its SHA-256 and "
                  "length, and how many of the record's quotes are found in it. The text is not in "
                  "the repository.",
          "matching": "quotes are matched as scripts/ota_sync.py matches them: case, white space and "
                      "punctuation ignored, each literal segment of an elided quote found",
          "text_verified": f"at least {QUOTES_FLOOR:.0%} of the record's quotes found and a main "
                           "document of at least 400 words",
          "vendors": out}, MANIFEST)
    ok = sum(1 for e in out if e["text_verified"])
    print(f"{ok} of {len(out)} records with verified text")


# ------------------------------------------------------------------------------------- sample

def _cells(records):
    cells = collections.defaultdict(list)
    for r in sorted(records, key=lambda r: r["vendor"].lower()):
        if r.get("v2_assessed") and not r.get("tranche"):     # a vendor added later is in no cell of the draw
            cells[(bool(r["ai_product"]), r["segment"])].append(r["vendor"])
    return cells


def sample(records, verified=None):
    """The 36 vendors, with replacements. `verified`: {vendor: bool} or None (no screening)."""
    cells, rng = _cells(records), random.Random(SEED)
    chosen, replaced = [], []
    for ai in (True, False):
        sizes = {seg: len(cells[(ai, seg)]) for seg in sorted(biv.ENUM_ALLOWED["segment"])}
        total = sum(sizes.values())
        quota = {s: SAMPLE_PER_HALF * n / total for s, n in sizes.items()}
        take = {s: int(q) for s, q in quota.items()}
        for s in sorted(quota, key=lambda s: (-(quota[s] - take[s]), s))[:SAMPLE_PER_HALF - sum(take.values())]:
            take[s] += 1
        for seg in sorted(sizes):
            order = list(cells[(ai, seg)])
            rng.shuffle(order)
            got = 0
            for v in order:
                if got == take[seg]:
                    break
                if verified is not None and not verified.get(v):
                    replaced.append({"vendor": v, "cell": f"{'ai' if ai else 'not-ai'}/{seg}",
                                     "reason": "text not fetched or its quotes not found in the text fetched"})
                    continue
                chosen.append(v)
                got += 1
    return chosen, replaced


# ------------------------------------------------------------------------------------ prepare

def _wrap(text):
    return "\n".join(textwrap.fill(ln, 160, break_long_words=False, break_on_hyphens=False)
                     for ln in text.split("\n"))


def _read_store(store, vendor, role):
    with open(os.path.join(store, slug(vendor), role + ".txt"), encoding="utf-8") as fh:
        return fh.read()


def supplement_vendors(records, sampled, man):
    """(chosen, left out with the reason): the census of 2026-12-05."""
    chosen, out = [], []
    for r in sorted(records, key=lambda r: r["vendor"].lower()):
        f = r["fields"]
        if r["vendor"] in sampled or r.get("tranche") or not (_status(f, "sla_commitment") == "present"
                                                              or "breach_notification_hours" in f):
            continue
        e = man.get(r["vendor"])
        if e and e["text_verified"]:
            chosen.append(r["vendor"])
        else:
            out.append({"vendor": r["vendor"],
                        "reason": "text not fetched or its quotes not found in the text fetched"})
    return chosen, out


def supplement_roles(rec, entry):
    """The documents a supplement reader is given: SLA, DPA and wherever the quotes came from."""
    want = {"sla", "dpa"}
    for key in ("sla_commitment", "breach_notification", "sla_credits_sole_remedy", "sla_termination_right"):
        v = rec["fields"].get(key)
        if isinstance(v, dict) and v.get("status") == "present":
            want.add(v.get("quote_source") or "main")
    return [d for d in entry["documents"] if d["words"] and d["role"] in want]


def prepare(store, run, supplement=False, manifest=None):
    records = {r["vendor"]: r for r in load(CORPUS)["vendors"]}
    man = {e["vendor"]: e for e in load(manifest or MANIFEST)["vendors"]}
    if supplement:
        sampled = {s["vendor"] for s in load(SECOND)["readings"] if not s.get("supplement")}
        chosen, replaced = supplement_vendors(records.values(), sampled, man)
    else:
        chosen, replaced = sample(records.values(), {v: e["text_verified"] for v, e in man.items()})
    rng = random.Random(SEED + (11 if supplement else 1))
    order = list(chosen)
    rng.shuffle(order)
    keymap, batch, load_ = {}, 1, [0, 0]
    for i, v in enumerate(order):
        docs = [(d["role"], d["document"], _read_store(store, v, d["role"]))
                for d in (supplement_roles(records[v], man[v]) if supplement else man[v]["documents"])
                if d["words"]]
        words = sum(len(t.split()) for _, _, t in docs)
        if load_[0] and (load_[0] >= BATCH_DOCS or load_[1] + words > BATCH_WORDS):
            batch, load_ = batch + 1, [0, 0]
        load_ = [load_[0] + 1, load_[1] + words]
        b, name = f"b{batch:02d}", f"vendor_{i + 1:02d}"
        os.makedirs(os.path.join(run, b, "docs"), exist_ok=True)
        os.makedirs(os.path.join(run, b, "out"), exist_ok=True)
        with open(os.path.join(run, b, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            for role, title, text in docs:
                fh.write(f"===== DOCUMENT: {role} — {title} =====\n{_wrap(text)}\n\n")
        keymap[name] = {"vendor": v, "batch": b, "words": words,
                        "roles": [r for r, _, _ in docs]}
        if supplement:      # the text read is not the committed manifest's: say what it was
            keymap[name]["texts"] = [{k: d[k] for k in ("role", "source", "sha256")}
                                     for d in supplement_roles(records[v], man[v])]
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump({"keymap": keymap, "replaced": replaced}, fh, indent=1)
    print(f"{len(keymap)} vendors in {batch} batches, {sum(k['words'] for k in keymap.values())} words; "
          f"{len(replaced)} replaced")


# ------------------------------------------------------------------------------------ collect

def _found(quote, ntext):
    segs = ota_sync.quote_segments(quote or "")
    return bool(segs) and all(s in ntext for s in segs)


def _clean_reading(raw, ntext):
    """A reader's JSON -> the record's shape, with any `present` whose quote is not in the text
    turned to None (not counted either way) and listed."""
    out, bad = {}, []
    f = raw.get("fields") or {}
    for key in PRESENCE:
        v = f.get(key)
        if not isinstance(v, dict):
            continue
        st = v.get("status")
        if st == "present":
            if _found(v.get("quote"), ntext):
                out[key] = {"status": "present", "quote": re.sub(r"\s+", " ", v["quote"]).strip()}
            else:
                out[key] = {"status": None}
                bad.append(key)
        elif st in ("absent", "unclear", "not-applicable"):
            out[key] = {"status": st}
    t = f.get("customer_data_training")
    if isinstance(t, dict) and t.get("value") in biv.ENUM_ALLOWED["customer_data_training"] | {"unclear"}:
        if t["value"] in ("not-addressed", "unclear") or _found(t.get("quote"), ntext):
            out["customer_data_training"] = {k: t[k] for k in ("value", "quote") if t.get(k)}
        else:
            out["customer_data_training"] = {"value": None}
            bad.append("customer_data_training")
    for key in ("cap_basis", "sla_plan_scope"):
        if f.get(key) in biv.ENUM_ALLOWED[key]:
            out[key] = f[key]
    for key in NUMBERS:
        if isinstance(f.get(key), (int, float)) and not isinstance(f.get(key), bool):
            out[key] = f[key]
    return out, bad


def collect(run, supplement=False):
    with open(os.path.join(run, "keymap.json")) as fh:
        km = json.load(fh)
    models = {}
    if os.path.exists(os.path.join(run, "models.json")):
        with open(os.path.join(run, "models.json")) as fh:
            models = json.load(fh)
    readings, missing = [], []
    for name, meta in sorted(km["keymap"].items()):
        path = os.path.join(run, meta["batch"], "out", name + ".json")
        try:
            with open(path) as fh:
                raw = json.load(fh)
        except (OSError, ValueError):
            missing.append(name)
            continue
        with open(os.path.join(run, meta["batch"], "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        fields, bad = _clean_reading(raw, ntext)
        readings.append({"vendor": meta["vendor"], "read": datetime.date.today().isoformat(),
                         "reader_model": models.get(meta["batch"]), "documents_read": meta["roles"],
                         "segment": raw.get("segment") if raw.get("segment") in biv.ENUM_ALLOWED["segment"] else None,
                         "ai_product": raw.get("ai_product") if isinstance(raw.get("ai_product"), bool) else None,
                         "fields": fields, "quotes_not_found": bad,
                         **({"supplement": SUPPLEMENT, "texts_read": meta["texts"]} if supplement else {})})
    if supplement:
        sec = load(SECOND)
        got = {r["vendor"] for r in readings}
        sec["readings"] = sorted([r for r in sec["readings"]
                                  if not (r["vendor"] in got and r.get("supplement") == SUPPLEMENT)] + readings,
                                 key=lambda r: r["vendor"].lower())
        sec["supplement"] = {
            "what": "vendors outside the sample whose record carries an SLA or a breach-notification "
                    "deadline, read a second time for those fields only (rules of 2026-12-05); such a "
                    "reading is marked `supplement` and scores only " + ", ".join(SUPP_FIELDS),
            "vendors": len([r for r in sec["readings"] if r.get("supplement") == SUPPLEMENT]),
            "left_out": km["replaced"]}
        dump(sec, SECOND)
        print(f"{len(readings)} supplement readings collected; missing: {missing}")
        return
    dump({"what": "a second reading of a sample of the vendor corpus, by a reader that never saw the "
                  "records, under references/vendor-harvest-protocol.md",
          "rules": "scripts/vendor_second_reading.py (docstring), fixed 2026-12-04 before the sample was drawn",
          "seed": SEED, "replaced": km["replaced"], "vendors": len(readings),
          "status_values": "present (quote found in the text read) / absent / unclear / not-applicable; "
                           "null = marked present but the quote was not found, so not counted",
          "readings": sorted(readings, key=lambda r: r["vendor"].lower())}, SECOND)
    print(f"{len(readings)} second readings collected; missing: {missing}")


# -------------------------------------------------------------------------- compare and score

def _status(fields, key):
    v = fields.get(key)
    return v.get("status") if isinstance(v, dict) else None


def _value(rec_like, key):
    """The comparable value of an enumerated or numeric field on a record or a second reading."""
    if key in ("segment", "ai_product"):
        return rec_like.get(key)
    v = rec_like["fields"].get(key)
    if key == "customer_data_training":
        v = v.get("value") if isinstance(v, dict) else None
        return None if v == "unclear" else v
    return v


def differences(records, second):
    """Every compared call on which the two readings differ: (vendor, field, first, second). A
    record corrected by a later reading of the text is not put to the adjudicators again."""
    out = []
    reread = {(c["vendor"], c["field"]) for c in (load(ADJUDICATION).get("rereadings", [])
                                                  if os.path.exists(ADJUDICATION) else [])}
    for s in second:
        r = records[s["vendor"]]
        for key in PRESENCE:
            a, b = _status(r["fields"], key), _status(s["fields"], key)
            if scored(s, key) and a in DECIDED and b in DECIDED and a != b and (s["vendor"], key) not in reread:
                out.append((s["vendor"], key, a, b))
        for key in ENUMS + NUMBERS:
            a, b = _value(r, key), _value(s, key)
            if scored(s, key) and a is not None and b is not None and a != b:
                out.append((s["vendor"], key, a, b))
    return out


def _protocol_rules():
    """{field: rule text} from the protocol's tables, and from the rubric of each field group read
    on its own, so adjudicators judge by the same words the readers had."""
    rules = {}
    paths = ["references/vendor-harvest-protocol.md"] + [spec[2] for spec in OWN_READINGS.values()]
    for path in paths:
        with open(os.path.join(HERE, "..", path), encoding="utf-8") as fh:
            for ln in fh:
                m = re.match(r"\|\s*([a-z_0-9]+)\s*\|\s*([^|]+)\|\s*(.+?)\s*\|\s*$", ln)
                if m and m.group(1) not in ("field",):
                    rules.setdefault(m.group(1), f"({m.group(2).strip()}) {m.group(3)}")
    return rules


def docket(store, run, supplement=False, unresolved=False, manifest=None):
    if supplement is True:
        supplement = SUPPLEMENT
    """Every differing call; with `supplement` only the supplement's; with `unresolved` only the
    calls the two adjudicators split on (for a third reading)."""
    records = {r["vendor"]: r for r in load(CORPUS)["vendors"]}
    man = {e["vendor"]: e for e in load(manifest or MANIFEST)["vendors"]}
    second = load(SECOND)["readings"]
    rules = _protocol_rules()
    rng = random.Random(SEED + (12 if supplement else 13 if unresolved else 2))
    by_vendor = collections.defaultdict(list)
    if unresolved:
        diffs = [(u["vendor"], u["field"], u["first"], u["second"]) for u in audit()["unresolved"]
                 if man.get(u["vendor"], {}).get("text_verified")]
    else:
        diffs = differences(records, [s for s in second if (s.get("supplement") or False) == supplement])
    for v, key, a, b in diffs:
        pair = [a, b]
        rng.shuffle(pair)        # the adjudicator is not told which reading gave which answer
        by_vendor[v].append({"field": key, "rule": rules.get(key, ""), "answers": pair})
    os.makedirs(os.path.join(run, "docs"), exist_ok=True)
    cases, keymap = [], {}
    for i, v in enumerate(sorted(by_vendor, key=str.lower)):
        name = f"case_{i + 1:02d}"
        with open(os.path.join(run, "docs", name + ".txt"), "w", encoding="utf-8") as fh:
            for d in ([d for d in man[v]["documents"] if d["role"] == OWN_READINGS[supplement][1]]
                      if supplement in OWN_READINGS
                      else supplement_roles(records[v], man[v]) if supplement else man[v]["documents"]):
                if d["words"]:
                    fh.write(f"===== DOCUMENT: {d['role']} — {d['document']} =====\n"
                             f"{_wrap(_read_store(store, v, d['role']))}\n\n")
        cases.append({"case": name, "file": f"docs/{name}.txt", "questions": by_vendor[v]})
        keymap[name] = v
    with open(os.path.join(run, "cases.json"), "w") as fh:
        json.dump(cases, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(run, "keymap.json"), "w") as fh:
        json.dump(keymap, fh, indent=1)
    for a in (("c",) if unresolved else ("a", "b")):
        os.makedirs(os.path.join(run, "out_" + a), exist_ok=True)
    print(f"{sum(len(c['questions']) for c in cases)} differing calls on {len(cases)} vendors")


def judge(run, who, model=None):
    with open(os.path.join(run, "keymap.json")) as fh:
        keymap = json.load(fh)
    adj = load(ADJUDICATION) if os.path.exists(ADJUDICATION) else {
        "what": "every compared call on which the two readings of a sampled vendor differ, answered "
                "again against the text by two adjudicators working apart",
        "rules": "scripts/vendor_second_reading.py (docstring), fixed 2026-12-04",
        "adjudicators": {}, "calls": []}
    adj["adjudicators"][who] = model
    calls = {(c["vendor"], c["field"]): c for c in adj["calls"]}
    n = bad = 0
    for name, vendor in sorted(keymap.items()):
        path = os.path.join(run, "out_" + who, name + ".json")
        if not os.path.exists(path):
            continue
        with open(path) as fh:
            raw = json.load(fh)
        with open(os.path.join(run, "docs", name + ".txt"), encoding="utf-8") as fh:
            ntext = ota_sync.norm(fh.read())
        for field, ans in (raw.get("answers") or {}).items():
            value, quote = ans.get("answer"), ans.get("quote")
            ok = _found(quote, ntext) if quote else False
            if value == "present" and not ok:
                value, bad = None, bad + 1      # a present without its quote in the text is no answer
            c = calls.setdefault((vendor, field), {"vendor": vendor, "field": field})
            c[who] = {"answer": value, **({"quote": re.sub(r"\s+", " ", quote).strip()} if ok else {}),
                      **({"reason": str(ans["reason"])[:300]} if ans.get("reason") else {})}
            n += 1
    adj["calls"] = sorted(calls.values(), key=lambda c: (c["vendor"].lower(), c["field"]))
    dump(adj, ADJUDICATION)
    print(f"adjudicator {who}: {n} answers taken, {bad} `present` answers dropped for a quote not found")


def outcome(first, second, call):
    """first | second | unresolved, from the two adjudicators' answers."""
    answers = [str((call.get(w) or {}).get("answer")) for w in ("a", "b")]
    if answers[0] == answers[1] == str(first):
        return "first"
    if answers[0] == answers[1] == str(second):
        return "second"
    return "unresolved"


def audit():
    """Score the first reading from the committed files. None if there is no second reading."""
    if not os.path.exists(SECOND):
        return None
    records = {r["vendor"]: r for r in load(CORPUS)["vendors"]}
    sec = load(SECOND)
    second = sec["readings"]
    adj = load(ADJUDICATION) if os.path.exists(ADJUDICATION) else {"calls": [], "adjudicators": {}}
    calls = {(c["vendor"], c["field"]): c for c in adj["calls"]}
    # A sampled record that has since been re-harvested no longer holds the call that was
    # audited: its `refreshed` marks keep what the record said before, and the audit goes on
    # scoring that. A correction's own record of the first reading takes precedence.
    # (A supplement reading was made after the re-harvests, of the text as it stood then: it
    # is compared with the record as it stands, so no `refreshed` mark applies to it.)
    refreshed, original = {}, {}
    for r in records.values():
        for m in r.get("refreshed", []):
            refreshed.setdefault((r["vendor"], m["field"]), m["was"])
    original.update({(c["vendor"], c["field"]): c["first_reading_was"]
                     for c in adj.get("corrections", []) + adj.get("settled_by_third_reading", [])})
    # calls both readings made alike and a later reading of the text found wrong
    reread = {(c["vendor"], c["field"]): c for c in adj.get("rereadings", [])
              if c["corrected_to"] != c["first_reading_was"]}
    import vendor_usage_check as fresh      # noqa: E402 - imports this module
    for c in fresh.corrections():
        reread.setdefault((c["vendor"], fresh.FIELD), {"first_reading_was": c["record"]})
    original.update({k: c["first_reading_was"] for k, c in reread.items() if k not in original})
    blocks = OWN_BLOCKS

    def was_since(s, key, now, inclusive):
        """The record's call as it stood when reading `s` was made (marks dated after it)."""
        marks = sorted((m for m in records[s["vendor"]].get("refreshed", []) if m["field"] == key
                        and (str(m["on"]) >= str(s["read"]) if inclusive else str(m["on"]) > str(s["read"]))),
                       key=lambda m: str(m["on"]))
        return marks[0]["was"] if marks else now

    def first_value(s, key, now):
        k = (s["vendor"], key)
        if k in original:
            got = original[k]
        elif not s.get("supplement"):
            got = refreshed.get(k, now)
        elif s["supplement"] in OWN_READINGS:
            b = records[s["vendor"]].get(blocks[s["supplement"]]) or {}
            read = {t.get("sha256") for t in s.get("texts_read") or []}
            got = was_since(s, key, now, True) if b.get("reharvest") and b.get("sha256") not in read else now
        else:
            got = was_since(s, key, now, False)
        return None if key == "customer_data_training" and got == "unclear" else got

    fields, corrections, unresolved = {}, [], []
    for key in PRESENCE + ENUMS + NUMBERS:
        if key in NOT_IN_SAMPLE and not any(scored(s, key) for s in second):
            continue        # a field group whose own second reading has not been collected yet
        t = collections.Counter()
        for s in second:
            if not scored(s, key):
                continue
            r = records[s["vendor"]]
            src = "_" + (s.get("supplement") or "sample")
            if key in PRESENCE:
                a, b = _status(r["fields"], key), _status(s["fields"], key)
                a = first_value(s, key, a)
                if not (a in DECIDED and b in DECIDED):
                    if a is not None or b is not None:
                        t["not_compared"] += 1
                    continue
            else:
                a, b = _value(r, key), _value(s, key)
                a = first_value(s, key, a)
                if a is None or b is None:
                    continue
            t[src] += 1
            if a == b:
                t["agree"] += 1
                if key in PRESENCE:
                    t["both_" + a] += 1
                if (s["vendor"], key) in reread:
                    t["agreed_in_error"] += 1
                continue
            o = outcome(a, b, calls.get((s["vendor"], key), {}))
            t[o] += 1
            if o == "second":
                corrections.append({"vendor": s["vendor"], "field": key, "first_reading_was": a,
                                    "corrected_to": b})
            elif o == "unresolved":
                u = {"vendor": s["vendor"], "field": key, "first": a, "second": b}
                call = calls.get((s["vendor"], key), {})
                if "c" in call:         # a third reading: settles the record, not the accuracy
                    votes = [str((call.get(w) or {}).get("answer")) for w in ("a", "b", "c")]
                    u["third_reading"] = (call["c"] or {}).get("answer")
                    u["settled_for"] = ("first" if votes.count(str(a)) >= 2 else
                                        "second" if votes.count(str(b)) >= 2 else None)
                unresolved.append(u)
        n = t["agree"] + t["first"] + t["second"] + t["unresolved"]
        right = t["agree"] - t["agreed_in_error"] + t["first"]
        lo, hi = wilson_ci(right, n)
        raw_lo, raw_hi = wilson_ci(t["agree"], n)
        status = "not-checked" if n < MIN_COMPARED else ("passed" if right / n >= PASS_ACCURACY else "failed")
        fields[key] = {"compared": n, "readings_agreed": t["agree"],
                       "agreement": round(t["agree"] / n, 4) if n else None,
                       "agreement_wilson95": [round(raw_lo, 4), round(raw_hi, 4)] if n else None,
                       "resolved_for_first": t["first"], "resolved_for_second": t["second"],
                       "unresolved": t["unresolved"],
                       **({"agreed_in_error": t["agreed_in_error"]} if t["agreed_in_error"] else {}),
                       "first_reading_accuracy": round(right / n, 4) if n else None,
                       "accuracy_wilson95": [round(lo, 4), round(hi, 4)] if n else None,
                       **({"both_present": t["both_present"], "both_absent": t["both_absent"],
                           "not_compared_unclear_or_na": t["not_compared"]} if key in PRESENCE else {}),
                       **({"compared_in_sample": t["_sample"], "compared_in_supplement": t["_" + SUPPLEMENT]}
                          if t["_" + SUPPLEMENT] else {}),
                       **{f"compared_in_{tag}_reading": t["_" + name]
                          for name, (tag, *_) in OWN_READINGS.items() if key in SCORES[name]},
                       "status": status}
    # a field that failed waits for a later check; the one made so far is of the corrected records
    f, chk = fields.get(fresh.FIELD), fresh.score()
    if f and chk:
        f["fresh_check"] = chk
        if f["status"] == "failed" and chk["status"] == "passed":
            f["status"] = "passed-on-fresh-check"
    by = lambda st: sorted(k for k, v in fields.items() if v["status"] == st)
    sampled = [s for s in second if not s.get("supplement")]
    supp = [s for s in second if s.get("supplement") == SUPPLEMENT]
    own = {name: [s for s in second if s.get("supplement") == name] for name in OWN_READINGS}
    return {
        "what": "the vendor corpus's first reading scored against a blind second reading of a sample, "
                "every difference adjudicated twice against the text",
        "rules": "scripts/vendor_second_reading.py (docstring), fixed 2026-12-04 before the sample was drawn",
        "sample": {"vendors": len(sampled), "seed": SEED, "replaced": sec.get("replaced", []),
                   "second_reader": sorted({str(s.get("reader_model")) for s in sampled}),
                   "adjudicators": adj.get("adjudicators", {})},
        **({"supplement": {
            "what": "vendors outside the sample whose record carries an SLA or a breach-notification "
                    "deadline, read a second time for those fields only (rules fixed 2026-12-05, before "
                    "any was read); it scores the fields listed and nothing else",
            "vendors": len(supp), "fields": SUPP_FIELDS,
            "left_out": (sec.get("supplement") or {}).get("left_out", []),
            "second_reader": sorted({str(s.get("reader_model")) for s in supp}),
            "limit": "A supplement vendor was chosen because the first reading found an SLA or a deadline: "
                     "one the first reading missed altogether is not caught here."}} if supp else {}),
        **{f"{tag}_reading": {
            "what": what, "vendors": len(own[name]), "fields": SCORES[name], **(sec.get(f"{tag}_reading") or {}),
            "second_reader": sorted({str(s.get("reader_model")) for s in own[name]})}
           for name, (tag, _, _, what) in OWN_READINGS.items() if own[name]},
        "pass_rule": f"first-reading accuracy of at least {PASS_ACCURACY} on at least {MIN_COMPARED} compared "
                     "calls; unresolved differences count against; a failed field is withheld from rates",
        "limits": ["Not expert labels. Two model readings that agree in error are not detected, so "
                   "accuracy is an upper bound.",
                   f"{len(sampled)} vendors: an accuracy near 90% carries an interval of roughly "
                   f"{round(100 * 1.96 * (0.09 / max(1, len(sampled))) ** 0.5)} points either way.",
                   "The sample is half AI products by design; it is a check on the reading, not a "
                   "second estimate of any prevalence.",
                   "A page fetched for the check may differ from the page first read; vendors whose "
                   "quotes were not found in the fetched text were replaced."],
        "passed": by("passed"), "failed": by("failed"), "not_checked": by("not-checked"),
        **({"passed_on_fresh_check": by("passed-on-fresh-check")} if by("passed-on-fresh-check") else {}),
        "fields": fields, "corrections": corrections, "unresolved": unresolved,
    }


def correct():
    """Apply every call resolved for the second reading to the corpus, and list it.

    The list in data/vendor-adjudication.yaml keeps what the first reading said, so the audit
    goes on scoring the uncorrected first reading after the record has changed."""
    a = audit()
    adj = load(ADJUDICATION)
    header = []
    with open(CORPUS, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("#"):
                break
            header.append(line)
    corpus = load(CORPUS)
    records = {r["vendor"]: r for r in corpus["vendors"]}
    readings = load(SECOND)["readings"]
    second = {(s["vendor"], key): s for s in readings for key in PRESENCE + ENUMS + NUMBERS if scored(s, key)}
    today = datetime.date.today().isoformat()
    done = {(c["vendor"], c["field"]): c for c in adj.get("corrections", [])}
    third = {(c["vendor"], c["field"]): c for c in adj.get("settled_by_third_reading", [])}
    settled = [{"vendor": u["vendor"], "field": u["field"], "first_reading_was": u["first"],
                "corrected_to": u["second"], "basis": "third reading: two of three adjudicators"}
               for u in a["unresolved"] if u.get("settled_for") == "second"]
    for c in a["corrections"] + settled:
        key, r, s = c["field"], records[c["vendor"]], second[(c["vendor"], c["field"])]
        if (c["vendor"], key) in done and any(m["field"] == key for m in r.get("refreshed", [])):
            continue        # corrected, then re-harvested: the newer text governs the record
        if key in ("segment", "ai_product"):
            r[key] = c["corrected_to"]
        elif key in PRESENCE or key == "customer_data_training":
            r["fields"][key] = dict(s["fields"][key])
            if r["fields"][key].get("status") != "present":
                # a period read beside the call goes with it (its quote was the call's quote)
                for table, _, _ in biv.NUMERIC_GROUPS.values():
                    for num, spec in table.items():
                        if spec[3] == key:
                            r["fields"].pop(num, None)
        else:
            r["fields"][key] = c["corrected_to"]
        book = third if c.get("basis") else done
        book.setdefault((c["vendor"], key), {**c, "applied": today})
        marks = [m for m in r.get("corrected", []) if m["field"] != key]
        r["corrected"] = marks + [{"field": key, "was": c["first_reading_was"], "on": book[(c["vendor"], key)]["applied"],
                                   "basis": ("second reading, two of three adjudicators after a third reading "
                                             "(data/vendor-adjudication.yaml)") if c.get("basis") else
                                   "second reading, both adjudicators (data/vendor-adjudication.yaml)"}]
    biv.validate(corpus["vendors"])
    adj["corrections"] = sorted(done.values(), key=lambda c: (c["vendor"].lower(), c["field"]))
    if third:       # kept apart: these calls still count against the first reading as unresolved
        adj["settled_by_third_reading"] = sorted(third.values(), key=lambda c: (c["vendor"].lower(), c["field"]))
    dump(adj, ADJUDICATION)
    with open(CORPUS, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        yaml.safe_dump(corpus, fh, sort_keys=False, allow_unicode=True, width=120)
    print(f"{len(a['corrections'])} corrections applied to {os.path.relpath(CORPUS)}")


def screen(store):
    """Keyword screen of every `absent` on every record whose text verified (main document)."""
    import screen_absent_calls as sac
    man = {e["vendor"]: e for e in load(MANIFEST)["vendors"]}
    hits, screened, n_rec = [], 0, 0
    for r in load(CORPUS)["vendors"]:
        e = man.get(r["vendor"])
        if not (e and e["text_verified"]):
            continue
        n_rec += 1
        text = re.sub(r"\s+", " ", _read_store(store, r["vendor"], e["documents"][0]["role"]))
        for field, v in r["fields"].items():
            if not (isinstance(v, dict) and v.get("status") == "absent" and field in sac.PATTERNS):
                continue
            screened += 1
            m = re.search(sac.PATTERNS[field], text, re.I)
            if m:
                hits.append({"vendor": r["vendor"], "field": field,
                             "context": text[max(0, m.start() - 80):m.end() + 120].strip()})
    dump({"what": "keyword screen of `absent` calls against the main document of each record whose text "
                  "verified (patterns: scripts/screen_absent_calls.py). A hit is a prompt for a read, "
                  "not an error: most are the word used in another sense. Nothing here changes a record.",
          "screened_on": datetime.date.today().isoformat(), "records": n_rec,
          "absent_calls_screened": screened, "hits": hits}, SCREEN)
    print(f"{screened} absent calls on {n_rec} records screened, {len(hits)} keyword hits listed")


def build():
    a = audit()
    if a is None:
        sys.exit("no second readings on file")
    if os.path.exists(MANIFEST):
        man = load(MANIFEST)["vendors"]
        a["texts"] = {"records": len(man), "text_verified": sum(1 for e in man if e["text_verified"]),
                      "quotes_found": sum(int(e["quotes_found"].split("/")[0]) for e in man),
                      "quotes_checked": sum(int(e["quotes_found"].split("/")[1]) for e in man)}
    if os.path.exists(SCREEN):
        sc = load(SCREEN)
        a["absent_screen"] = {"records": sc["records"], "absent_calls_screened": sc["absent_calls_screened"],
                              "keyword_hits": len(sc["hits"]),
                              "hits_read": sum(1 for h in sc["hits"] if h.get("outcome")),
                              "corrected_to_present": sum(1 for h in sc["hits"]
                                                          if h.get("outcome") == "corrected to present"),
                              "note": "hits and their readings are in data/vendor-absent-screen.yaml"}
    reharvest = os.path.join(DATA, "vendor-reharvest.yaml")
    if os.path.exists(reharvest):
        import vendor_reharvest     # noqa: E402 - imports this module
        reh = load(reharvest)
        if vendor_reharvest.batches_of(reh):
            a["reharvest_census"] = vendor_reharvest.census_all(reh)
    with open(AUDIT, "w") as fh:
        json.dump(a, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"passed {len(a['passed'])}, failed {a['failed']}, not checked {a['not_checked']}; "
          f"{len(a['corrections'])} corrections, {len(a['unresolved'])} unresolved")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("texts")
    t.add_argument("--store", required=True)
    t.add_argument("--ota-clone", action="append", default=[])
    t.add_argument("--vendor", action="append")
    sub.add_parser("sample")
    for name in ("prepare", "docket"):
        p = sub.add_parser(name)
        p.add_argument("--store", required=True)
        p.add_argument("--run", required=True)
        p.add_argument("--supplement", action="store_true")
        p.add_argument("--manifest", help="manifest of the texts in --store when it is not the committed one")
        if name == "docket":
            p.add_argument("--unresolved", action="store_true")
            p.add_argument("--reading", choices=sorted(OWN_READINGS),
                           help="lay out the differing calls of a field group read on its own")
    c = sub.add_parser("collect")
    c.add_argument("--run", required=True)
    c.add_argument("--supplement", action="store_true")
    j = sub.add_parser("judge")
    j.add_argument("--run", required=True)
    j.add_argument("--adjudicator", choices=("a", "b", "c"), required=True)
    j.add_argument("--model")
    sub.add_parser("correct")
    sc = sub.add_parser("screen")
    sc.add_argument("--store", required=True)
    sub.add_parser("build")
    args = ap.parse_args()
    if args.cmd == "texts":
        texts(args.store, args.ota_clone, set(args.vendor) if args.vendor else None)
    elif args.cmd == "sample":
        chosen, _ = sample(load(CORPUS)["vendors"])
        print("\n".join(chosen))
    elif args.cmd == "prepare":
        prepare(args.store, args.run, args.supplement, args.manifest)
    elif args.cmd == "collect":
        collect(args.run, args.supplement)
    elif args.cmd == "docket":
        docket(args.store, args.run, args.reading or args.supplement, args.unresolved, args.manifest)
    elif args.cmd == "judge":
        judge(args.run, args.adjudicator, args.model)
    elif args.cmd == "screen":
        screen(args.store)
    elif args.cmd == "correct":
        correct()
    else:
        build()


if __name__ == "__main__":
    main()
