# Changelog

Every release of market-position-lookup (the repository and the skill share the name): what changed, and the
figures that moved. The canonical current version is the one named in `SKILL.md`. Older entries
name two working files, `references/corpus-roadmap.md` and `references/corpus-candidates.md`,
that were not published; `docs/corpus-candidates.md` carries their conclusions.

- **v0.51.0** (2027-01-02) — Michigan's and Indiana's largest software and systems contracts. 426
  positions, unchanged; no count or interval moved; signed-agreement cases 49 -> 76.

  - Rule, fixed before any was opened for its terms: every in-scope contract that states its own
    value as $25M or more. `scripts/state_contract_values.py` takes the values mechanically
    (`data/state-contract-values.yaml`; 250 of 312 contracts state one).
  - Records. 27 of the 30 chosen: 26 Michigan, one Indiana, all on the State's paper. 21 cap the
    contractor and 6 do not. Oracle, EMC and Accenture are not recorded: their published files
    hold no text of the governing terms (`docs/corpus-candidates.md`).
  - Scoring. Calls on which readers differed were settled one way and written into
    `references/state-contracts-protocol.md`. Two calls on Michigan × LexisNexis Coplogic change
    with them: `dpa_available` to present, `customer_data_training` to not-addressed.
  - Check. All 844 quotes in the state procurement records are in their files.

- **v0.50.0** (2027-01-02) — one way in for a public buyer's contracts. 426 positions, unchanged;
  no count or interval moved; signed-agreement cases 45 -> 49.

  - Protocol. `references/state-contracts-protocol.md`: list the catalogue, choose by a rule
    written before reading, read whole under the signed-agreement fields, pin each file and find
    every quote in it, record in `data/signed-agreements.yaml`. Texas, New York and Virginia were
    already done this way; Michigan and Indiana had only a one-question survey of the liability
    cap, which nothing in the engine or the workbench could show.
  - Records. Michigan DTMB × LexisNexis VitalChek (State's paper, contractor uncapped), ×
    LexisNexis Coplogic (State's paper, fixed cap) and × SurveyMonkey (vendor's paper, 12-month
    fees, doubled for security and confidentiality); Indiana Office of Technology × Microsoft
    (vendor's paper under a State addendum). 85 quotes, all found in the pinned files. They print
    on 18 vendor positions and in the workbench. Michigan × Oracle was selected and is not
    recorded: the published file lacks the master agreement (`docs/corpus-candidates.md`).
  - Check. `scripts/state_contracts.py fetch|check` is the first mechanical check the procurement
    records have had. Every quote in the six older Texas, New York and Virginia records is in its
    file. Five were first reported missing and were not: the check now also reads a PDF in reading
    order (New York's Appendix A is set in two columns) and takes a scanned nought for the letter
    o; two Virginia × Everlaw quotes were shortened by a word or two the scan misreads.
  - Tests: `tests/test_state_contracts.py`; the vendor fragment test now compares the corpus entry
    (which lists the signed agreements) as well as the positions.

- **v0.49.3** (2027-01-02) — three fixes from an audit. No position is added and no count or
  interval moved; one confidence tier changed.

  - Confidence. `CONFIDENCE HIGH` asked only that an expert check exist, not that the reader
    met it. An `expert-benchmarked` reading whose reader scored under 90% agreement with the
    experts, or under 80% sensitivity or specificity where those are measured, is now held to
    MODERATE, and its `VALIDATION` line says the reader fell short
    (`failed_benchmark` in `scripts/query_market.py`). One position moves:
    `edgar-ex10-transition-assistance` (agreement 67%, sensitivity 25% against CUAD), HIGH to
    MODERATE. The other 47 expert-benchmarked positions that print HIGH keep it.
  - Retrieval. Where a term names one lens of a provision outright and has other candidates,
    the provision's other lenses (`data/concepts.yaml`) now come with it: "LoL" reached two of
    the three liability-cap lenses and "limitation of liability" all three. Aliases added so
    "cap on liability" and "liability limit" name the same three. A query that did not name
    the federal (GSA) or UK public-sector (G-Cloud) market ends with `ALSO MEASURED` where
    those lenses measure the term too (`also_measured_with_context` in `--json`).
  - Fetching. `fetch` in `scripts/vendor_second_reading.py` let curl follow up to ten
    redirects to any https host, an address by number or an internal name included. curl now
    follows nothing; each hop is held to `gsa_links.public` before it is asked for.
  - The workbench is rebuilt (the confidence tier and the aliases are in it).

- **v0.49.2** (2027-01-02) — the State of Indiana's Office of Technology contracts, listed and
  read for the same term as Michigan's. No position is added and no count, interval, gate or
  call moved; the index and the workbench are untouched. The write-up is in
  `docs/corpus-candidates.md`: named cases and counts for one buying office at one date, not a
  rate for the market, and not added to Michigan's.

  - Listed. Indiana's Public Contract Search gives no description of what is bought, so the
    frame is a buying office: 137 active contracts of the Office of Technology, 106 vendors, 320
    documents (`scripts/indiana_catalogue.py`, `data/indiana-iot-contracts.yaml`).
  - Pilot of twenty originals (`data/indiana-pilot-sample.yaml`): Indiana's own form has no
    limitation of liability; a cap stands in the contractor's form contract behind the State's
    addendum, which does not delete it.
  - The cap and what stands outside it, under `references/indiana-cap-rubric.md`, fixed for
    both questions after the pilot and before any other document was opened. 54 contracts in
    scope, 83 out (grants, memoranda, governmental bodies). Of 37 read in scope: 20 capped, 2
    capped for a named service only, 15 uncapped by silence; 17 not read. The cap is on the
    contractor's paper in 13, a cooperative master agreement in 4 and the State's own terms in 3.
    11 of the 20 take a liability out of the cap, 7 take nothing out, 2 cannot be read through
    (`scripts/indiana_cap.py`, `data/indiana-cap-readings.yaml`, 34 quotations held to their
    files).
  - Limits. One reading, no second reader. In 4 of the 15 silent contracts a third or more of
    the pages have no text, so silence there is the text layer's; 10 are read whole and silent.
    Two departures from the rubric are recorded in the readings file.

- **v0.49.1** (2027-01-02) — the State of Michigan's contracts, listed and read for one term.
  No position is added and no count, interval, gate or call moved; the index and the workbench
  are untouched. The write-up is in `docs/corpus-candidates.md`: named cases and counts for one
  buyer at one date, not a rate for the market.

  - Listed. The State's Contract List (a published Power BI report): 3,266 contracts from 1,529
    vendors, 1,479 with a document's address (`data/michigan-contract-list.yaml`); 76 whose
    contractor reads as a person are counted and not listed. The MiDEAL contract search: 493
    documents, 441 vendors (`data/michigan-mideal-catalogue.yaml`). Both by
    `scripts/michigan_catalogue.py`.
  - Pilot. Thirty of the 302 software and systems contracts with a document, drawn in a seeded
    walk (`scripts/michigan_pilot.py`, `data/michigan-pilot-readings.yaml`): the contractor's
    cap on liability is the term that differs from one contract to the next.
  - The contractor's cap, read across the 302 under `references/michigan-cap-rubric.md`, fixed
    after the pilot and before any other document was opened. Of 258 in scope, 232 have a
    limitation of liability: the contractor is capped in 121, uncapped in 110 and capped for
    one head of loss in 1; 9 have no wording on a cap and 17 were not read. 75 of the caps are
    written into the current form's sentence, which caps only the State. Patterns classed 131
    contracts, a model reader the other 151; `scripts/michigan_cap.py check` holds the 272
    quotations to their files (`data/michigan-cap-readings.yaml`).
  - What stands outside the cap, read in the 129 capped contracts (121 in scope) under
    `references/michigan-carveout-rubric.md`: 16 caps take nothing out, 104 take at least one
    liability out and 1 clause is not legible. Data or the indemnities have no cap at all in 64
    (`data/michigan-carveout-readings.yaml`, 111 quotations held to their clauses).
  - Limits. One reading, no second reader. The wording standing first in a file is taken to
    govern. Exceptions are read only in the clause that holds the cap, so "not named" is a
    floor for what is outside it.

- **v0.49.0** (2027-01-01) — data, feedback and usage terms in vendor paper. 419 -> 426
  positions across 28 corpora; no existing count, interval, gate or call moved.

  - Seven vendor positions, read from each vendor's main terms alone under
    `references/vendor-data-use-rubric.md` (fixed before any text was read; rules in
    `scripts/vendor_data_use_terms.py`). Shares are of the terms that speak to the matter; a
    matter left to an order form, a pricing page or a DPA is `unclear` and outside the n.

    | Position | Present | Share (95% interval) | Unclear | Enterprise / self-serve |
    |---|---|---|---|---|
    | `vendor-customer-data-ownership` | 107 of 120 | 89.2% (82.3-93.6) | 4 | 88% / 90% |
    | `vendor-usage-data-rights` | 78 of 92 | 84.8% (76.1-90.7) | 32 | 83% / 84% |
    | `vendor-feedback-licence` | 109 of 120 | 90.8% (84.3-94.8) | 4 | 91% / 93% |
    | `vendor-overage-fees` | 49 of 103 | 47.6% (38.2-57.1) | 21 | 64% / 35% |
    | `vendor-acceptable-use-policy` | 76 of 121 | 62.8% (53.9-70.9) | 3 | 54% / 74% |
    | `vendor-data-export-at-exit` | 43 of 109 | 39.5% (30.8-48.8) | 15 | 59% / 22% |

    `vendor-data-retrieval-magnitude` (days to retrieve data after termination) is gated on
    every slice: 29 of the 43 export rights state a period, one short of the gate. The values
    are listed by vendor (22 at 30 days, 4 at 60, range 14 to 90).
  - Text. The main terms were fetched again on 2027-01-01 (the texts are not kept in the
    repository). 121 of the 124 vendors' terms were read; OVHcloud, WP Engine and Clio could not
    be fetched as the agreement and carry `unclear` on all six. For 74 of the 121 the text read
    is not the one the rest of the record rests on (the page had changed, or an archived copy
    was read): each record's `data_use_terms` block names its text by SHA-256, and each
    position's caveat gives the count. `data/vendor-text-manifest.yaml` is unchanged.
  - Second reading. 36 of the 121 (seed 20270101) were read again, blind, by a different
    model. The two readings differed on 2 compared calls; two adjudicators, apart, found both
    for the second reading, and both records are corrected (DeepSeek's acceptable use policy,
    Intercom's export right and the 30 days beside it). First-reading accuracy: ownership 35 of
    35, feedback 35 of 35, overage 26 of 26, acceptable use 35 of 36,
    export 30 of 31; these five pass the 90% rule. The period has 6 compared calls and is
    `not-checked`. Readers and adjudicators are models: agreement in error is not detected.
  - Usage data failed that reading and passed a later one. Both readings had agreed on all 28
    compared calls, and both took a licence over customer content as it is ("use Customer Data
    to improve the Services") for a right in usage data, which the rubric does not. The rule is
    now spelled out in the rubric, and the 20 records whose quote did not show the right were
    read again in full, blind: 7 stood (4 with a better quote), 2 became `absent` and 11
    `unclear`. Six of the 28 audited calls were wrong: 22 of 28, 79%, under the 90% rule. Each
    outcome, with its reason, is in `data/vendor-adjudication.yaml` (`rereadings`).
  - The fresh check (`scripts/vendor_usage_check.py`, rules fixed before the draw): 36 of the
    corrected records (seed 20270102; Fastly and Grafana Labs replaced, their pages had changed)
    read blind by a different model, `unclear` compared like any other answer. 34 of 36 agreed.
    Two adjudicators, apart, found for the reader on both others: Okta is `present`, Zendesk
    `absent`, and the records follow. Of the 24 calls the figure is made of, 23 stood: 96%
    (80-99), a pass. The position's caveat gives both results. `data/vendor-usage-check.yaml`.
  - The audit counts a call that both readings got wrong (`agreed_in_error`): without that, a
    correction would have dropped the call from the count and raised the score.
  - A data-use field that fails its second reading builds no position
    (`build_index_vendor.py`) until a later check passes. A correction that moves a call away from `present`
    takes the period beside it (`vendor_second_reading.py correct`).
  - Gaps. `data-ownership-usage` is closed. `usage-commercials` keeps usage limits and true-ups;
    `data-return-deletion` keeps retention during the term and export formats;
    `feedback-open-source` keeps open-source terms, moral rights and trade-mark licences.
    Aliases, sides (`vendor-view.yaml`) and workbench topics cover the new positions.
  - Later readings. A re-harvest carries the group and its block unchanged
    (`vendor_reharvest.py`, rule added 2027-01-01); a record a tranche adds carries the six
    fields `unclear` until this reading is run for it.
  - Not done. Subprocessor flow-down and liability (a DPA reading) and usage limits stay gaps.

- **v0.48.8** (2026-12-30) — the read agrees with the wording. No count, interval, gate, leverage
  call or SAY / AVOID line moved; the index is untouched. The workbench page is rebuilt.

  - Where an interval spans a framing line (BAND EDGE), the leverage call and the SAY / AVOID
    lines used the band that concedes more and the NEGOTIATION READ used the point estimate's.
    `query "audit rights" --context signed` (63.3%, interval 57.4%-68.8%) said the provision "may
    honestly be described" as standard and, three lines on, to avoid the word. The read now
    comes from the same band, with wording of its own for a figure at an edge (`EDGE_READS`).
    The same holds for a floor whose interval reaches below a line.
  - Reads that change, over every slice that states a figure: 388 of 2,473 for the party asking
    (174 of them had licensed 'standard') and 427 of 2,473 for the party resisting.
  - `--json`: `negotiation_read` and `postures.*.read` change with it; `negotiation_band` is
    still the point estimate's band and `postures.*.framing_band` the band the words use.
  - The workbench marks a band's name where the interval spans a framing line: "Standard (band
    edge)", on the position's page, in the lists and in the copied note. The name is still the
    point estimate's band, as `negotiation_band` is in `--json`, where `band_edge` says the same.
  - Tests hold the read to the wording for every position, slice and side, on both sides of the
    table, and run the page's own read in a browser against the engine's for every slice.

- **v0.48.7** (2026-12-29) — the audit's informational notes, which closes it. No count, gate or
  call moved; the index is untouched. The workbench page is rebuilt.

  - A private book is written nowhere in the repository. `build_workbench.py` refused an
    estate-joined index only at the shipped page's own path, and `--out workbench/other.html`
    wrote the user's book where `git add` would find it. Any `--out` inside the repository is
    now refused for such an index.
  - A .docx is counted before it is built. The pass that refuses XML entities now also counts
    elements and their depth and refuses a part with more than 3,000,000 elements or nested
    past 5,000, before a tree is made of it: 87 KB of .docx (sixty megabytes of empty
    paragraphs) took 945 MB and now takes 110 MB to refuse.
  - A quote's line is found against the text normalised once, not once for each quote (33
    seconds for 19 quotes on a 57 MB text).
  - `fetch_raw_corpora.py`: a download is read to 1 GB and no further, a redirect is followed
    only to https, a corpus's name and its `env` must be plain words, and a path from inside an
    archive that holds an unprintable character is not written to `$GITHUB_ENV` (a line break
    there would set a second variable). All of it sat behind the pinned SHA-256 already.
  - The workbench's issues box keeps at most 24,000 characters, which is the 60 lines of 400
    characters the page reads; a longer paste froze the page for seconds.
  - `SECURITY.md` said the page's policy "forbids every request". It forbids everything the
    page could load; it does not govern navigation or framing, and a policy in the file cannot
    say `frame-ancestors`. The text now says so, and what header to send if the page is hosted.
  - Not checked, for want of access: that the commit each GitHub Action is pinned to is the
    one its version comment names.

- **v0.48.6** (2026-12-29) — the audit's low findings. No count, gate or call moved; the index
  is untouched. The workbench page is rebuilt (its script changed, so its policy's hash and
  the published checksum did too).

  - The contract review.
    - Text a file marks as not shown is left out of `docs/contract.txt`, and `prepare` says how
      many pieces (`HIDDEN`): runs of a .docx with `w:vanish`; in a web page, comments and an
      element whose own tag hides it (`hidden`, or an inline `display:none`,
      `visibility:hidden` or a font size of nothing). A person never reads these and the
      reader model did. Not found: text hidden by a style sheet, a named Word style, colour or
      position.
    - An NDA's period (term, standstill, non-solicit) is now held to the rule every other number
      is: not found in its quote, it is dropped and listed, where `months: 999` beside "five
      years" was compared with the market.
    - A reading with a number no contract states (infinite, not a number, past 10^15), nested
      past reading, or not in its rubric's shape ends in one `FATAL` line, not a traceback.
      (`MPL_DEBUG=1` keeps the traceback.)
    - `pdftotext`'s output is read as it comes and stopped at the 60 MB limit: a 5.6 MB PDF
      that names one page forty thousand times was held whole (831 MB) before its size was
      looked at.
  - The workbench.
    - A source link is followed only over https. Nine source addresses in the index are
      `http://` (ContractNLI's web-collected NDAs); they are now shown without a link.
    - The Markdown sheet escapes `[`, `]` and `\` in every cell, line and flag: an issues list
      pasted from a counterparty could carry `![x](https://…)`, which a Markdown viewer would
      fetch.
    - A deal can be named `__proto__` (renaming one to it used to empty the sheet): deals are
      kept in a map with no prototype.
    - `build_workbench.py` fills the template's two slots in one pass: a string in the data that
      spelled a slot's name broke the page.
  - The maintainer's fetchers.
    - curl is told an address is one address (`--globoff`; `[1-40]` in a corpus address made
      forty requests), every curl run has a time limit, and what the vendor fetch downloads is
      counted as it arrives, since `--compressed` let a small body inflate past
      `--max-filesize`.
    - `pdfinfo`, `pdftotext`, `pandoc`, `pdftoppm` and `tesseract` each run under a time limit
      (`vendor_second_reading.tool_text`); OCR stops at 400 pages.
    - A stored file is checked against its pinned SHA-256 before it is read, in the four
      `prepare` paths that did not (`vendor_second_reading.pinned`).
    - A supplement's name becomes a file name in the text store and must be lower-case words
      joined by hyphens: `../../x` wrote outside the store.
    - git reads a clone and runs nothing its config names (no lazy fetch, no transport, no
      monitor, hooks or signature program). A blobless clone, the documented one, still
      reads: a snapshot it does not hold is asked for over https from GitHub's raw host and
      kept only if it hashes to the id the clone's own tree records (`ota_sync.show`). A
      clone is identified by its whole origin
      address, which `https://evil.example/mirror/github.com/Owner/name` used to pass.
      `screen_absent_calls.py` now keys clones by owner and name, as the other scripts do.
    - An EDGAR address with `..` (plain or percent-encoded), a port or a user name is not one
      this client fetches; an exhibit's file name from a search hit must be a file name. All
      11,961 EDGAR addresses in the data still pass.
  - CI installs from `requirements-ci.txt`: exact versions, every file held to its SHA-256
    (`pip --require-hashes`), ruff included. `requirements.txt` is unchanged. The checkout
    step no longer leaves its token in the work tree.
  - Not done: a keyword test for the word "standstill" in a standstill's quote (real clauses
    often do not use the word), and the audit's informational notes.

- **v0.48.5** (2026-12-29) — the rest of the audit's medium findings: files a user was sent, the
  run folder, and two of the maintainer's network clients. No count, gate or call moved; the
  index is untouched.

  - A file no larger than it looks. YAML lets one block be named many times, and twelve lines
    of such names stand for billions of values: `stats` grew by 125 MB a second on one, and
    `validate` called it valid. `query_market.bounded` counts a loaded file as it would be
    written out, each block once, and refuses one past 2,000,000 values (the shipped index
    holds 108,000), nested past 60 levels, or holding itself. Every index (`--index`), estate
    index, playbook, mapping and fragment to merge passes through it; the shipped index's own
    shared blocks are untouched.
  - What an index says, on one line. An index or estate a user was sent is printed to whoever,
    or whatever model, asked. `query_market.plain` makes every string in it one printable
    line before anything is printed (in `query_market.py`, the review, and where an estate is
    built into an index), so a counterparty's name cannot start a line of its own or carry
    an escape sequence. In the shipped index this removes invisible marks from four quotes
    as printed (zero-width spaces and direction marks their sources carry); the data file is
    unchanged.
  - The run folder is its user's alone. It and its parts are made mode 0700 and its files
    0600 (they were readable by every user of the machine); a run folder or part that is a
    link is refused and no file is written through one; and a folder that holds a
    `.gitignore` of its own is somebody's working folder and is refused, where its
    `.gitignore` used to be replaced.
  - `gsa_links.py` fetched any address a supplier's PDF printed. It now asks only over https,
    on the standard port, for a named host that resolves to public addresses, holds every
    redirect to the same rule, and stops at 20 MB or two minutes; an address printed as
    `http://` is asked for over https. Its page reader was the third copy of an expression
    that reads a page of unclosed tags once per tag (97 seconds on 540 KB) and now uses the
    one-pass reader the other two do.
  - The headless browser (`vendor_second_reading.fetch`) asked for no sandbox, which is
    Playwright's default, and followed a page wherever it redirected. It now asks for
    Chromium's sandbox, falling back with a WARNING where one cannot start (as root, or in a
    container without user namespaces); every request and every hop of a redirect must be
    https to a named host; nothing is downloaded; the text is cut at 5,000,000 characters.
    Not checked here: the sandboxed start itself, since this was run as root. Requests made
    from inside a cross-site frame are checked when made but not at each hop of a redirect.
  - A test of v0.48.4's own: in `--md`, the names under "numbers dropped" were escaped, which
    put a backslash in `clauses.limitation_period` and failed
    `test_markdown_carries_every_caveat_the_text_does`. A name that is a plain key is now
    printed as it is.
  - Still open from the audit: the branch ruleset on `main` is switched off (a repository
    setting), and the low-severity items.

- **v0.48.4** (2026-12-29) — the contract review: six hardening changes after a security audit
  of the whole repository. No count, gate or call moved; the index is untouched. (v0.48.3 is
  the workbench change below, merged from its own pull request.)

  - The audit. `review_contract.py` was given files built to break it. Three got through what
    `SECURITY.md` promises of a contract nobody vouches for, and three fields a reader or a
    sender writes could put a line of their own into the report. Each is now a test in
    `tests/test_hardening.py` that fails on the old reader.
  - A part that understates its size. The 60 MB limit trusted the size a .docx records for each
    part, and the part was then inflated whole: a 3 MB file that said 1,000 bytes took 4 GB of
    memory. A part is now inflated through a bounded read, so no more than the limit is held.
  - A numbering pattern that multiplies. A list's pattern may name a level any number of times,
    and the label is written on every paragraph: 904 bytes of .docx wrote 229 MB of text. A
    pattern or a label longer than 64 characters, or one that names more than nine levels, is
    given no label, and the text of a .docx is held to the same 60 MB as its parts.
  - Only what is shown as written. The text kept of a contract dropped two characters and kept
    the rest: a terminal's escape sequences, the marks that reorder text on screen, and the
    Unicode tag characters nobody sees and a model reads. `docs/contract.txt` now holds
    printable characters only (other kinds of space become a space), so a run folder prepared
    from a file that held any of them holds another text and must be prepared again.
  - A quote is a quote. A verified quote is printed on one line, printable, and no longer than
    400 characters, so a reading cannot carry the whole document into the report; the lines of
    an absence screen likewise. In `--md` a quote, a screen line, the file's name and what the
    reader wrote of the parties are escaped, so `![x](https://…)` is shown and not fetched.
  - Three fields that wrote their own lines. The type the first reading gives the document
    (`status` printed it as written, line breaks and all), a carve-out category the rubric does
    not have (listed under "numbers dropped" as written), and the contract's file name (in the
    heading of every report). Each is now one printable line of bounded length; a type that is
    not a word is no type.
  - Still open from the same audit, in the order found: YAML written to exhaust memory in a
    user's index, estate or playbook; a run folder readable by other users of the machine;
    `gsa_links.py` fetching any address a vendor's PDF prints; the headless browser's sandbox.
- **v0.48.3** (2026-12-28) — workbench: no false "Saved" inside a frame. No count, gate or
  call moved; the index is untouched.

  - Shown inside another page's frame (an artifact viewer), the page may not start a download
    and is not told when one is refused: "Save as Markdown", "Save as a Word file" and the
    documents' CSV said "Saved" with no file made. Framed, the page now leaves the two save
    buttons off the deal sheet (the copy of each stands beside it) and the CSV button reads
    "Copy all N (CSV)" and copies. Opened on its own, nothing changes. Checked both ways in
    Chromium: from disk both files download; in the viewer the copies report "Copied". A page
    framed by a host that does allow downloads loses the save buttons too, and keeps the copies.

- **v0.48.2** (2026-12-28) — workbench: four hardening changes after a security audit. No
  count, gate or call moved; the index is untouched.

  - The audit. The shipped page was driven in headless Chromium: no request left it in any
    view, and a hostile deal name, note, list of opened pages and ten hostile addresses all
    rendered as text. Nothing in it needed fixing; what follows closes the gaps around it.
  - One script, named by hash. The page's policy said `script-src 'unsafe-inline'`; it now
    names the page's one script by SHA-256 (`build_workbench.script_hash`), so an inline
    script that is not the page's own is refused by the browser. Checked in Chromium: the
    page runs as before with no policy violation, and a script appended to a copy does not
    run. The smoke test, which appends a driver script, adds that driver's hash to its copy.
  - A published checksum. `build_workbench.py` writes `workbench/market-workbench.html.sha256`
    beside the shipped page, `--check` fails when it is not the page's, and the README says
    how to check a copy that arrived by another road. `.gitattributes` holds both files to LF
    so a Windows checkout has the same bytes.
  - Said beside the sheet. The deal sheet now carries a line, "Kept in this browser only,
    unencrypted, until you erase it. On a shared computer, erase it when you finish.", with
    the erase button beside it; the footer says who else can read what is kept.
  - `SECURITY.md` and the README now cover a hosted page (every page of the same origin can
    read what is kept), a rewritten copy (the policy travels in the file; the checksum is the
    defence) and `--fragment` (no policy of its own).

- **v0.48.1** (2026-12-28) — workbench: "What moved in signing" on a phone. No count, gate or
  call moved; the index is untouched.

  - The page scrolled sideways (42px at 390px wide, 112px at 320px): a long direction label
    ("tied to the State's law (Texas Government Code Chapter 2260)", "federal rule, not
    negotiation") could not wrap and took its row's whole width, leaving the agreement's name
    none. The label now wraps and never takes more than 45% of a row; at 560px and under it
    sits on its own line below the agreement. The opening-to-signed line wraps where it must.
    Measured by rendering at 320, 390, 561, 640, 768 and 1280px: no row overflows.

- **v0.48.0** (2026-12-27) — the G-Cloud 15 software catalogue as its own corpus. 403 -> 419
  positions, 27 -> 28 corpora; no existing figure moved.

  - The catalogue. Every service of G-Cloud 15 Lot 2b (Software as a Service) is listed with
    its supplier from the UK Digital Marketplace's search pages (`scripts/gcloud_catalogue.py`,
    `data/gcloud15-catalogue.yaml`): 11,921 services of 2,108 suppliers on 2026-12-27; half the
    suppliers list one or two services and the largest lists 356. No document is fetched at
    this step. The site publishes no robots.txt; the 398 pages were fetched one at a time.
  - The sample. Rules committed before any service page or terms document was opened
    (`scripts/build_index_gcloud.py`): the unit is the supplier; the suppliers are put in a
    seeded order, one seeded service each, and walked until 120 terms documents qualify (a PDF
    with a text layer of 300 to 45,000 words). 131 suppliers were walked: eight terms PDFs
    have no text layer and three are .odt files (`data/gcloud15-sample.yaml`). The 120
    documents hold 800,874 words, median 6,162. None of the sixteen suppliers read earlier as
    named cases was drawn.
  - The reading. Under the fixed vendor rubric, by two readers of different models, each blind
    to the other: the first read all 120 and is the one counted, the second the first 40 of the
    seeded order. Every quote of both readers was found in its document. No expert labels
    exist. 16 of 21 fields pass the rule fixed beforehand (90% agreement on at least 15 calls
    both decided; 94% to 100% here) and have at least 30 decided calls: corpus
    `gcloud15-saas-2026`. Not indexed: the three AI-only fields (8 AI products in the sample)
    and the two service-level detail fields (13 compared calls each, under the 15 needed).
  - The figures, each over the documents that decide the term: liability cap 102 of 106 (96%),
    warranty disclaimer 95 of 115 (83%), suspension right 78 of 116 (67%), breach notification
    56 of 96 (58%), automatic renewal 60 of 106 (57%), IP indemnity 58 of 110 (53%), DPA 51 of
    112 (46%), termination for convenience 45 of 105 (43%), service level commitment 32 of 93
    (34%), unilateral amendment 37 of 115 (32%), publicity 30 of 115 (26%), cap on renewal
    price increases 21 of 112 (19%), super-cap 16 of 104 (15%), beta carve-out 9 of 114 (8%),
    binding arbitration 8 of 113 (7%), class action waiver 1 of 114 (1%).
  - What they are. A supplier's own terms as published for one framework, not a contract a
    buyer signed; the G-Cloud call-off contract overrides them where the two conflict. Most
    suppliers are small UK companies, some reselling another company's software: not the
    vendor corpus's population, and the caveat on each position says so.
  - Reaching them. Like the GSA figures, a plain term never lists a G-Cloud position: the
    word `g-cloud` or `gcloud` in the term, or `--context uk-public`, does. The workbench
    files them under their own lens, "UK framework paper", and opens the 120 documents
    beneath each figure.
  - Not done. The rubric's numbers (cap look-back, notice days, uptime) are kept in the
    readings and not indexed. The other 1,977 suppliers of the lot, and Lots 1a, 2a and 3,
    are unread.

- **v0.47.0** (2026-12-26) — the three things v0.46.0 left open. No count, gate or call moved;
  the index and the readings files are untouched.

  - A State's law. A recorded departure of a State's signed agreement is marked where the text
    recorded for it (the quoted clause, or the reader's note of what it does) itself names a
    constitution, a code, a public-records act, immunity, an appropriation, the Attorney
    General or the State Auditor, and the phrase found is printed. A scored term that moved is
    marked STATE'S LAW where a departure about that term carries such a phrase: today that is
    binding arbitration in the two Texas DIR agreements that drop it (Government Code chapter
    2260). Nothing decides what a State's law requires, and no mark means only that no such
    words were recorded. `vendor`, `moves` and `--json` (`state_law`, `law_cited`) carry it.
  - G-Cloud order forms. `vendor NAME` prints the cap each form states, limb by limb and newest
    first (eight, then the number left), with how many keep the framework's default and how
    many show no figure. Microsoft's 32 forms, for one: 22 state their own cap.
  - Workbench. "What moved in signing" marks a difference under a UK framework or on a public
    body's conditions as the buyer's or framework's paper, with no direction, and a term tied
    to a State's law as such, each with its own filter. A vendor's page says the same.
    92 differences carry the first mark and one the second.

- **v0.46.0** (2026-12-26) — public-buyer cases in the counterparty view, sorted by why they
  differ. No count, gate or call moved; the index and the readings files are untouched.

  - `vendor NAME` printed a count of its public-buyer cases and the command that shows them.
    It now prints each case (the GSA-approved agreement, G-Cloud 15 terms, a contract signed
    with a UK public body) with the terms that differ from the vendor's public paper, quoted.
    G-Cloud order forms stay a count, with how many keep the framework's default cap.
  - Every difference carries a basis, from what the readings files already record:
    `vendor-paper` (the vendor's own agreement reads differently for this buyer: the only kind
    worth citing, and a pointer to the quoted text), `rule` (GSAR 552.212-4(w), which binds
    every supplier), `buyer-paper` (a UK framework's or buyer's terms sit above the vendor's)
    and `not-in-file` (a customer protection absent with no quote behind it). The last three
    print under NOT A CONCESSION. The workbench already drew these lines; the command line
    did not.
  - `moves` lists the 61 public-buyer readings under each term, apart from the signed
    agreements: differences in the vendor's own paper in full, the rest as the vendors named
    under each reason. `--json` carries `public_buyer_cases` per field and on `vendor`.
  - Not done: a State's signed agreement (Texas DIR, Virginia VITA) is still listed as
    signed, with no mark for a term the State's own law requires. Nothing in the files
    records that, and it is not inferred.

- **v0.45.0** (2026-12-26) — retrieval and value checks: five places where a plain phrasing
  reached the wrong answer or none. No count, gate or call moved; the index is untouched.

  - A term that is one corpus's label word for word no longer returns that corpus alone. The
    other lenses on the same provision (`data/concepts.yaml`) that the term also names come
    with it, as LENSES: "termination for convenience" showed CUAD's 35.9% and now shows it
    beside the vendors' paper (46.7%) and the 2022-onward signed agreements (62.2%). 38 terms
    change this way (17 CUAD labels, 12 MAUD, 8 ContractNLI hypotheses, the vendor cap basis).
    `brief` and `check` need one position and are unchanged: a row still starts from the
    named position and follows its one closer-fit lens where the figure defers to it.
  - "audit of fees", "fee audit", "financial audit" reach the books-and-records audit
    (`cuad-audit-rights`, `edgar-ex10-audit-rights`). They reached the security audit right,
    whose definition names a fee audit only to exclude it.
  - "lock-in" and "vendor lock-in" list transition assistance, return of data at exit and the
    renewal price cap and ask which was meant. They reached the price cap alone, through the
    word "lock" in its alias "price lock".
  - `vendor NAME` matches a name from the start of one of its words, never from inside one:
    "Box" returned Dropbox's paper and is now NO MATCH; "Sales" still reaches Salesforce.
  - `check` and `brief` match a typed formulation to a hyphenated label ("12 months" is
    `12-months-fees`; a label that begins with the phrase wins over one that contains it),
    and a bare number goes to the magnitude where a term reaches a magnitude and a
    formulation ("uptime=99.9" is the percentage). The workbench's number box matches labels
    the same way.

- **v0.44.2** (2026-12-25) — workbench: seven fixes to the v0.44.0 pages, found by rendering
  them at phone and desktop widths. No count, gate or call moved; the index is untouched.

  - Phone: the section one is in is scrolled into view in the top bar (Sources sat off-screen,
    so its pages showed no marked tab).
  - A documents filter names only what its rows carry: a list with no governing law on it (the
    595 merger agreements, for one) no longer offers to filter by it.
  - Touch: a document's name, "Filed document" and "Copy with source" are 44px targets.
  - Overview: the five cards no longer leave one alone on a row (five abreast, three over two,
    or two pairs over one across, by width).
  - Search: a section's name ("sources", "counterparties", "deal sheet") opens the section,
    ahead of provisions spelt like it.
  - A document opened from a provision's list leads back to that provision; opened any other
    way, to its source as before.
  - Checked, not changed: the title "Tavus oroer form" is the filing's own spelling.

- **v0.44.1** (2026-12-25) — workbench corrections. No count, gate or call moved.

  - The Markdown deal sheet no longer carries markup typed into a note or a deal's name
    (`<` is written as an entity); the Word export already escaped it.
  - A pasted run of more than 40 letters is not searched for (it raised a pattern error), and
    an issues-list line is read to 400 characters.
  - Direction marks and zero-width characters in quoted wording (68, from vendors' web pages)
    are removed when the page is built; where a pair of marks stood for a space it becomes one.
    The index and the readings keep the wording as harvested.
  - Sources: a source whose agreements are filed as more than one exhibit says so ("275
    documents, filed as 291 exhibits, each listed") in place of "291 to open".
  - Corrected: v0.44.0 said only the filer is named. The other party is not listed, but a
    title or a quote can name it.

- **v0.44.0** (2026-12-25) — the workbench opens the data beneath the figures. 403 positions,
  unchanged; no count, percentage, gate or call moved. The index is untouched: this release
  changes what the page shows of it.

  - What never reached the page before: the per-document readings (`data/*-readings.yaml`),
    the corpus records of what was tried and withheld, and the slice definitions.
  - Sources: a section listing every corpus by deal type (documents, how read, what it
    answers, figures shown), and a page per source with what it measures, each slice's
    definition grouped by what it cuts on, its limits, and the questions it looked for and
    does not publish.
  - The documents behind a figure (`scripts/workbench_documents.py`): for a presence position
    the list of agreements counted each way, rebuilt from the readings under the builder's own
    unit rules, with the quoted wording and the link to the filing. A list ships only where it
    equals the published 'all' counts exactly and the gate shows the figure: 150 positions
    over 1,816 agreements. 33 EDGAR and GSA presence positions do not reconcile (mostly
    sub-questions) and ship no list; CUAD, MAUD, ContractNLI, LEDGAR and the vendor terms have
    no per-document readings in this layer. Filter, show more, CSV download.
  - A page per document: filer, date, governing law, the public record, and every provision
    it was read for beside the market figure. Quotes are cut at 420 characters; a quote or
    title that names a person is dropped. The filer is named; the other party is not
    listed, though a title or quoted wording can name it, as the filing does.
  - Reading a figure: slices named in words, grouped once there are more than six, with the
    chosen slice's definition printed; the reader's check (agreement with expert labels or a
    second reader, what a ceiling covers) in numbers above "Read before citing"; the source
    tag on a provision opens its source.
  - Search finds sources and filers. A phone-width overflow on provision pages is fixed.
  - The page grows from 5.6 MB to about 8.5 MB; the documents block is parsed only when a
    list or a document is opened. `tests/test_workbench_documents.py` holds the reconciliation,
    the gate and the personal-data checks.

- **v0.43.0** (2026-12-25) — signed agreements from four more public buyers, and what each
  supplier agreed to. 403 positions, unchanged; signed-agreement cases 40 -> 45, named cases
  and never a rate. No prevalence figure or gate moved.

  - New cases: the New York OGS manufacturer umbrella contract, two Virginia VITA contracts
    (Microsoft, Everlaw), the Sourcewell software contract (13 signed copies and their
    proposals) and Washington DES's addendum to the NASPO master (13 signed copies).
  - Both NASPO masters are now read copy by copy: 1,291 supplier variations with quotes,
    the copy's own list of changes, section coverage, and which document prevails in
    each of 44 copies. `query_market.py supplier <name>` prints one supplier's record
    across every source, and the workbench shows it.
  - Every variation was read at least twice and its quote matched mechanically to the
    copy. A random sample of 150 variations was then rated blind by two readers: both
    rated 148 accurate, one faulted 2 for leaving out a liability cap's exceptions (now
    added), and none was found to state something the copy does not say. A summary may
    still omit an exception or qualifier, so read the quote and the clause.
  - The current-term NASPO solicitation was not read. The items removed as "the State's
    wording from another edition" were tested instead against the copies: the wording
    of each is in four other copies whose own lists of negotiated sections do not name
    the section.
  - The "which document prevails" entries and the eleven added Washington variations
    were each read a second time: 14 of 44 and 4 of 11 corrected.
  - The from-source check's corpus download now tries a busy or unreachable host again
    (three more attempts, after 5, 20 and 60 seconds); one upstream 503 had failed the check.
  - The entries marked "v0.43.0, step" below are the working record, oldest last.

- **v0.43.0, step** (2026-12-25) — which document prevails recorded per copy; the 2016
  solicitation read; a second accuracy reading; the four other public sources re-read.
  45 cases as before; no prevalence figure or gate changed.

  - `copy_precedence` on both NASPO masters: for each of 44 signed copies, the order of
    documents as the copy lists it, the quoted sentence, where the supplier's or a
    third party's attached terms rank, and any overriding sentence. The supplier lookup
    prints it as WHICH DOCUMENT PREVAILS.
  - The 2016 solicitation (Utah CH16012) has no limitation of liability, and the Lead
    State answered that one could come in only as an offeror's exception. The shared
    two-times-charges cap and its right to retain monies against claims are therefore
    negotiated, not the State's wording from another edition as an earlier entry said;
    the retain-monies right is now stated in the cap item of the seven copies carrying
    it. "Follow the Sun" support is confirmed as the State's 2016 text. The current-term
    solicitation sits on a portal that does not serve automated requests and was not
    read, so its edition calls remain inferred.
  - 526 variations whose summary says something was removed, replaced or limited were
    read a second time: 33 more summaries corrected. The figure check on the 95
    corrected earlier raised only a figure quoted from the State's text.
  - New York OGS, Virginia VITA (two contracts), Sourcewell and Washington DES each
    re-read against their documents. Every quote and count held. Corrected: OGS (the
    contractor may suspend for non-payment; the protected-provisions list), Everlaw (a
    warranty disclaimer is present; the non-payment remedy), Sourcewell (eight entries,
    among them order termination for uncured default and Tyler's and Konica Minolta's
    changes), Washington DES (ten entries, and eleven supplier variations added, most
    in the CDW-G copy). The Microsoft contract needed no change.

- **v0.43.0, step** (2026-12-25) — every remaining NASPO variation checked for accuracy
  against the whole copy. 45 cases as before; no prevalence figure or gate changed.

  - 1,084 variations checked (the other 213 were re-read in the two passes below): 95
    summaries corrected, six removed. 1,291 quoted variations remain (587 and 704).
  - The usual correction: a summary said a right or protection was removed or replaced
    when another part of the same copy keeps it. SHI's and CDW-G's attached Microsoft and
    Citrix terms sit under main terms that prevail; Oracle's data processing agreement
    keeps audit, subpoena-notice and security commitments; AT&T's later sections keep
    price guarantees and withholding of disputed charges; Kyndryl's cap excepts
    indemnities. Others: a change recorded for all three exhibits that is in one only.
  - Removed: six CSRA items whose wording sister copies carry with no negotiated change
    listed (the State's text from another edition); their sections move to minor.
  - Kept against a reader's call: the two-times-charges liability cap in ten older-master
    copies. It is a shared form, but no unnegotiated copy carries it and the fallback
    amount differs by supplier ($1M, $2M, $5M).
  - One batch of 72 that came back with no findings was read again by a fresh reader, who
    found two. Each supplier's record carries `accuracy_check`.

- **v0.43.0, step** (2026-12-25) — the 187 uncovered clauses read a second time, both
  NASPO masters. 45 cases as before; no prevalence figure or gate changed.

  - A second reader read each clause before the first reviewer's note: 142 calls upheld,
    31 upheld in part (real and unrecorded, but of arguable weight or overstated), 14
    rejected. Eleven rejections are the State's own wording from another edition ("may
    retain monies", "Follow the Sun" support, NIST "current version"); three are not of
    substance (AT&T's order-number and "seek and obtain" wording, CGI's payment method).
  - Of the 189 variations the clause review added: six removed, 13 summaries corrected, the
    rest confirmed. Most corrections are the same slip: the summary said a protection was
    lost when another part of the copy keeps it (SHI and Unisys keep a step-in right and a
    click-through bar in their Microsoft terms; AT&T's Attachment A keeps its data-use
    limits; IBM's master terms keep a use bar its SaaS exhibit narrows).
  - Two earlier CSRA items carrying the same edition wording removed; their seven exhibit
    clauses move from recorded to minor in `section_coverage`.
  - 1,297 quoted variations (593 and 704). `clause_review` carries `second_reading` per
    supplier, and its uncovered counts are after this reading.

- **v0.43.0, step** (2026-12-25) — the 37 overturned PaaS and IaaS exhibit calls ruled on
  by a third reader. 45 cases as before; no prevalence figure or gate changed.

  - 32 upheld outright, 5 in part, none returned to the first reader. "In part" means the
    change is real and unrecorded but its weight is arguable (IBM's staff-awareness
    sentence, ESRI's test-results sentence) or the second reader overstated it (Oracle's
    termination clause, which still makes content available during a suspension).
  - 20 of the 21 added variations confirmed accurate; CDW-G's breach-cost item corrected:
    the excluded compliance costs are only those under laws "not generally applicable to
    information technology service providers".
  - One prose note added (AT&T's PaaS exhibit also drops the subcontractor disclosure
    duty); Oracle's two notes reworded. Each supplier's `paas_iaas_exhibits` carries
    `third_reading`.

- **v0.43.0, step** (2026-12-24) — every negotiated clause checked for unrecorded changes,
  both NASPO masters. 45 cases as before; no prevalence figure or gate changed.

  Earlier passes treated a clause as dealt with once one recorded item named it. A further
  reader listed each change in each clause and checked every one against the recorded items.

  - *2026-2036 master*: all 918 sections and exhibit clauses the copy headers list. 693
    fully covered, 161 no change of substance, 64 with a change no item stated (7%).
    58 quoted variations added (600).
  - *2016 master, main terms and SaaS exhibit*: the first clause-level check of these. 461
    clauses differ from the unnegotiated copies across 17 copies. 286 fully covered, 52 no
    change of substance, 123 with a change no item stated (27%). 131 quoted variations
    added (705). Kyndryl (22 of 38 clauses), Oracle (20 of 62), IBM (19 of 60) and AT&T
    (15 of 55) account for most.
  - 1,305 quoted variations across both masters. 21 further changes are deletions with
    nothing to quote and are stated in prose in the new `clause_review`, which also gives
    the counts per supplier; `supplier NAME` prints them.
  - Left out: additions that restate the State's own wording from another edition (seven
    "may retain monies against claims" items).
  - This pass was read once. Its quotes and figures were checked mechanically; its
    "covered" and "minor" verdicts were not re-read.

- **v0.43.0, step** (2026-12-24) — the PaaS and IaaS exhibit calls read a second time.
  45 cases as before; no prevalence figure or gate changed.

  - A second reader re-read all 215 clauses the first had classed as already recorded (168)
    or minor (47), reading each clause before the first reader's note. 178 calls stand; 37
    were overturned, mostly clauses holding more than one change where the recorded item
    stated only one. Almost all were in four copies: IBM 11, HPE 8, AT&T 8, CDW-G 2 with
    Kyndryl 3, ESRI 3 and Oracle 2.
  - 21 quoted variations added (574 under this master; 1,116 across both); seven further
    changes are deletions with nothing to quote and are stated in prose under
    `changed_not_quotable`. The counts in `paas_iaas_exhibits` are after this reading, and
    each supplier carries `second_reading` (checked, overturned).
  - Every "minor or extraction noise" call for Accenture, SHI, DLT, Insight, CSRA and
    CherryRoad was confirmed.

- **v0.43.0, step** (2026-12-24) — PaaS and IaaS exhibits compared under the 2016 NASPO
  master. 45 cases as before; no prevalence figure or gate changed.

  - The template copy has only the SaaS exhibit, so each copy's Exhibit 2 and Exhibit 3 was
    compared clause by clause with the unnegotiated copies that carry them. 274 clauses
    differ across 14 copies: 168 state a change already recorded, 59 are new, 47 are minor
    or extraction noise. `paas_iaas_exhibits` gives the counts per supplier.
  - 30 quoted variations added (553 under this master; 1,095 across both). Most also sit in
    the SaaS exhibit, where they had been missed: IBM's audit right limited to financial
    records, Oracle's encryption duties removed, AT&T's security-log duty replaced by a
    cross-reference, HPE's U.S. data location "unless otherwise stated" in the order.
  - Two changes have no distinctive words to quote and are stated in prose (CDW-G's
    termination periods, Oracle's usage-information sentences).
  - CGI and Unisys do not carry the State's exhibits; Presidio has only SaaS, Kyndryl only
    IaaS. Each clause was classed by one reader; quotes and figures were checked
    mechanically.

- **v0.43.0, step** (2026-12-24) — every differing NASPO copy read twice. 45 cases as
  before; no prevalence figure or gate changed.

  - The 13 copies that had one reading pass were read again in full beside the template by
    a second reader who checked each first-pass item: 43 confirmed, 6 corrected, 3 dropped,
    24 added. The two masters now carry 1,065 quoted variations (542 and 523).
  - *Corrections worth knowing*: Accenture's 2016 cap carves out only bodily injury or
    death and, where a purchase order applies it, data privacy; it does not carve out the
    indemnity. CSRA's per-record breach-cost quote came from a rationale note, not a clause;
    it now quotes the operative clause.
  - *Five more copy headers.* Computer Aid, Grant Street, Nava, Trace3 and World Wide
    Technology were recorded as having no header; each has a one-line one ("Change made to
    X.2"). All nine sections they name are recorded, so `section_coverage` now covers 26
    copies and 854 sections. Grant Street's copy also differs in three places its header
    does not name. This supersedes the "five differing copies with no header" statement in
    the entry below.
  - *Strategic Communications* (2016 master): master terms unchanged, but the signed
    contract attaches an AWS Access Policy as Attachment E; six items quote it, including
    AWS's exclusion of all liability to the user.
  - Deloitte and GuideSoft (2016 master) stay at zero variations after the second reading.
    The 30 unchanged 2026 copies were not re-read: the sentence comparison found no
    difference in them.

- **v0.43.0, step** (2026-12-24) — the NASPO copies compared one by one. 45 cases as before;
  no prevalence figure or gate changed. Eight "adopted in N of M copies" citations in the
  index move with the recount (55 to 56 copies; two wordings found in more copies once page
  headers and renumbering are ignored).

  - *All 80 published NASPO master agreements downloaded again* (11,225 pages with one
    amendment-only file; 380 image-only pages read by OCR) and compared sentence by sentence
    with an unnegotiated copy, ignoring page headers and section renumbering. The recorded
    adoption counts reproduced from the fresh copies before anything was changed.
  - *2026-2036 master*: 56 suppliers (RADcube is new). 30 copies carry the template unchanged;
    26 differ. Each recorded wording now names the copies that lack it and, where a sentence
    was paired, quotes what that copy says instead (`reads_in`): breach notice at 48 or 72
    hours in place of 24, uptime "as described in the applicable Transaction Document".
    `copy_headers` holds the State's own list of each copy's negotiated sections.
  - *2016 master*: 24 copies; 4 carry "No exceptions". The State used more than one edition
    of these terms, so a missing wording can be an edition difference: the record says so.
  - *1,041 quoted supplier variations* across the two masters (539 and 502). The first pass
    kept at most 14 a copy; that limit is lifted. The record's earlier statement that the
    master has no limitation of liability holds for the template only: negotiated copies add
    a cap, commonly the greater of twice the order or a dollar floor, or the greater of
    $5 million and 24 months' fees.
  - *Coverage section by section* (2026-2036 master). The State's header on 21 copies lists
    the sections negotiated with that supplier: 845 sections and exhibit clauses in all.
    Every one now has an outcome in `section_coverage`: 687 recorded in a quoted variation
    that names them, 124 a small change with what changed, 29 no change found, 5 changed
    with nothing to quote because the change is a deletion. None is left unlocated.
  - *`supplier NAME`* prints the copy's own header, what the copy reads in place of a
    recorded wording, each variation with its section numbers, and the sections the header
    lists that have no quoted change; the workbench shows the same.

  The variations were picked by model readers in two passes. Every quote was matched
  mechanically against its copy and against the unnegotiated copies; where a section could
  be located, the quote was checked to sit inside a section it names (511 of 513); every
  figure in a summary was checked against the copy near its quote. The second pass
  corrected four first-pass statements (Deloitte ×3, Insight ×1). "Small change" and "no
  change found" are the readers' judgement and were not re-read. The five differing copies
  with no header, and the 2016 master, have no section list to check against; PaaS and
  IaaS exhibit changes under the 2016 master were not compared.

- **v0.43.0, step** (2026-12-24) — a per-supplier view of the signed agreements, and the
  Sourcewell proposals read. 45 cases as before; no figure, gate or position changed.

  - *`supplier NAME`* (new command; also a Suppliers section on each master's workbench page,
    and supplier names in its search). One party across buyers: the masters it is on, whether
    each quoted wording was found in its own copy, its own wording, its proposal. One party
    under several spellings is joined only through its vendor-corpus link.
  - *New York OGS*: the 182 listed contractors are now in the record; 14 are corpus vendors
    (Adobe, AWS, Cisco, CrowdStrike, DocuSign, Google, Microsoft, Okta, Oracle, RingCentral,
    Splunk, Workday, Zoom, Zscaler) and `vendor NAME` points to the contract. Their copies were
    not read: the view shows the buyer's wording and says so.
  - *Sourcewell, all 13 contracts compared sentence by sentence* with one copy (the two scanned
    copies by close match). Eight match, two of them stating a 2% fee; five carry changes:
    Hyland, Konica Minolta, Precision Task Group, Tyler and GTY (Euna). 26 variations are now
    quoted, up from 7: four of the five replace the contract's defect and fitness warranties
    with their own, Tyler and GTY bring in their own agreement, GTY adds an exit for
    convenience at half the remaining fees, Konica Minolta adds a consequential-damages
    exclusion.
  - *Sourcewell proposals*: 191 quoted commitments from the 13 proposals (warranty, service
    levels, support, data protection, generative AI, payment, own agreement, discount, price
    changes, administrative fee). Six suppliers uploaded a redline; its content is not
    published, so only what reached the contract text is known.
  - *Washington DES*: each partial match now names the copies that lack the wording; one new
    variation (Unisys: recovery objectives open to change by purchase order).

  The proposal answers were extracted by three model readers working from OCR text, one pass
  each, then reviewed; every quote was matched mechanically against the OCR text. They are
  the suppliers' own statements, rank below the contract, and several describe a reseller's
  third-party product. Proposal sections outside line items 53-80 were not read.

- **v0.43.0, step** (2026-12-24) — signed agreements: four new public buyers, 40 to 45 cases.
  No figure, gate or position changed; 21 `vendor-*` positions gained cases under SIGNED
  AGREEMENTS and `vendor Microsoft` now has WHAT THEY SIGNED. Named cases, never a rate.

  - *New York OGS*, the manufacturer umbrella contract (Award 22802): a buyer-drafted master.
    OGS publishes the form with the contractor's name blank and lists 182 contractors on it;
    no executed copy was read, so nothing is counted across copies. Scored for the cloud lot,
    where the cap rises with the data's risk class.
  - *Virginia VITA × Microsoft* (Enterprise Agreement, VA-230825-MCS): the vendor's own
    agreement with a two-item amendment. Two departures quoted: public records carved out of
    confidentiality, and licence audits under the State's IT policies.
  - *Virginia VITA × Everlaw* (SaaS contract, VA-221206-EI): the State's own paper. Cap of
    twice the contract value per incident, 48-hour incident notice, exit on 30 days.
  - *Sourcewell* software contract (RFP 060624): 13 signed copies compared. The contract leaves
    software terms to the supplier's agreement with each buyer, so most fields are absent;
    seven variations are quoted from five suppliers' copies (Konica Minolta, Hyland, Precision
    Task Group, GTY, Tyler).
  - *Washington DES* addendum to the NASPO cloud master (contract 12425): 13 signed copies
    compared. It adds a generative AI section, 72-hour incident notice and a bar on training
    without written authorization; fields the master agreement governs are scored unclear.

  Read once, by one reader; every quote was matched mechanically against the text of its
  source and `adopted_in` counts are floors. The VITA contracts and two Sourcewell copies are
  scans read through OCR. New keys (`supplier_variations`, `published_as`, `contra_source`,
  `master_agreement`, `adopted_in` on a notable term) are described in the file's header.
  *Not done:* VITA's portal was listed only in part (112 contract pages); Sourcewell's other
  solicitations and OGS's other awards were not listed.
- **v0.42.0** (2026-12-25) — GSA agreements: fragments out of the frame, and the corpus vendors
  paired. 403 positions, unchanged. Only `gsa-csa-2026` moved, from 300 agreements to 287.

  - Rules committed before any figure was recomputed (`scripts/gsa_frame.py`). What had been seen:
    the number of undecided terms per file, which is 0 to 5 in 288 files and 9 to 17 in twelve.
  - Fragments: a file whose first reading leaves 9 or more of eighteen fixed terms undecided. Twelve
    files, 366 to 19,688 words: order forms, riders and product terms whose agreement sits
    elsewhere. Not customer terms: one file, named and not found by rule, the manufacturer's channel
    partnership agreement with the reseller. All 13 are listed in
    `data/gsa-csa-frame-exclusions.yaml` and keep their readings.
  - Effect: no rate moves by more than one point, since an undecided file was already out of
    each denominator. The undecided counts fall: liability cap 12 to 3, warranty disclaimer 9 to 0,
    quantified SLA 48 to 38, termination for convenience 78 to 69. Read twice: 77 of the 287. All
    eighteen fields and the same six value positions still pass. Kinds of paper: 44 rider, 224
    federalized, 19 commercial-form. Termination by source: not granted 162, by citation 64, own
    text 44 of 270. One of the four linked-page calls was on the excluded file; three remain.
  - Pairs (`data/gsa-paired-vendors.yaml`): 30 corpus vendors have a whole GSA-approved agreement
    beside a corpus record. Field by field, in both / in neither / public terms only / federal
    paper only: automatic renewal 0 / 11 / 13 / 0; binding arbitration 0 / 23 / 6 / 0; class action
    waiver 0 / 24 / 5 / 0; unilateral amendment 11 / 4 / 10 / 4; publicity 6 / 12 / 10 / 2; DPA 19 /
    1 / 8 / 1; IP indemnity 22 / 1 / 6 / 1; quantified SLA 5 / 11 / 7 / 1; liability cap and warranty
    disclaimer 30 / 0 / 0 / 0. Each federal position carries its line. Named cases read once: counts
    and names, never a rate. A term 'dropped' where the federal file is thinner (DPA, SLA, breach
    notice) often sits at an address outside the file.

- **v0.41.0** (2026-12-24) — GSA agreements: the linked service level and data processing pages. 403
  positions, unchanged. Four calls in `gsa-csa-2026` resolved; nothing else moved.

  - Rules committed before any address was fetched (`scripts/gsa_links.py`): only files whose
    service level or breach notice is undecided; only an address printed in the file whose path
    names the document; no search, no guessed or repaired address; a call changes only from
    'unclear'.
  - 65 files are undecided on one or both. Seven print such an address (nine addresses). Four
    documents came back for three manufacturers; two pages are script-rendered shells, one is an
    index page, one site refused the request and one address is broken across a line in the PDF.
  - Read with the linked document beside the file by two blind readers of different models, who
    agree on every field. Resolved: a quantified SLA in two files (63 of 252, was 61 of 250) and
    breach notification in two (86 of 264, was 84 of 262). Each position says how many of its calls
    rest on a page as the manufacturer publishes it today, which is not the version GSA approved.
  - What this shows: the undecided calls cannot be closed from the files. 58 of the 65 refer to an
    'attached' or 'applicable' document and print no address for it.

- **v0.40.0** (2026-12-24) — GSA agreements: kinds of paper, where termination comes from, and the
  values. 397 -> 403 positions, 27 corpora. Nothing was read again; only `gsa-csa-2026` moved, and
  none of its eighteen 'all' figures changed.

  - Rules committed before anything was counted (`scripts/gsa_detail.py`). What had been seen: how
    many files contain each marker phrase.
  - Kinds of paper, a pattern match on each file's text (`data/gsa-csa-file-tags.yaml`): 47 carry a
    government rider, 230 have no rider but are written for a federal buyer, 23 are commercial paper
    as it stands. Each presence position has a stratum for each. The riders explain much of what
    looked like federal drafting: automatic renewal 0 of 47 under a rider, 10 of 208 federalized, 6
    of 22 commercial-form; unilateral amendment 2 of 46, 77 of 225, 3 of 20; publicity 1 of 47, 77 of
    224, 5 of 20. The commercial-form stratum is under the floor and prints no rate.
  - `gsa-csa-customer-tfc-source`: of 277 files, the right is in the supplier's own words in 47,
    reached only by a citation to FAR 52.212-4 or its GSA counterpart in 67, and not granted in 163;
    23 fit none. Under a rider it is by citation in 42 of 46. The two readings give the same class in
    70 of 73. 'Not granted' describes the supplier's paper: every schedule order carries the clause.
  - Values the readers had already given, indexed where the first reader gave thirty and the two
    readers give the same value in 90% of at least fifteen: cap basis (fees over a lookback 162,
    fees paid 81, greater-of 14, other 13, fixed 2 of 272; readers identical in 67 of 72), lookback
    months (12 in 160 of 171), uptime percentage (median 99.9, 61 agreements), SLA plan scope (all
    paid plans in 60 of 61) and training on customer data (not addressed in 254 of 285, opt-in 16,
    permitted 8, no training 7).
  - Withheld: breach-notice hours (26 values), renewal-notice days (17), largest SLA credit (30
    values, but only 10 compared).

- **v0.39.0** (2026-12-24) — GSA-approved supplier agreements, read whole. 394 -> 397 positions, 27
  corpora. Only `gsa-csa-2026` moved.

  - Rules committed before any of the other files was opened (`scripts/build_index_gsa.py`): every
    file of the frame outside the sample is read by the same first reader; the first 40 of them in
    the seeded order are read twice; count and check are unchanged and recomputed over everything
    read; a field may gain or lose its place.
  - Read: 180 agreements, 40 of them twice. The corpus is all 300 readable agreements, 80 read twice.
    Every quote behind a 'present' was found in the text, in both readings.
  - Eighteen of 21 fields pass: warranty disclaimer 285 of 291 (98%), liability cap 272 of 288 (94%), vendor ip indemnity to customer 205 of 285 (72%), service credits as sole remedy for sla failure 34 of 61 (56%), vendor may suspend without prior notice 124 of 287 (43%), security-incident / data-breach notification commitment 84 of 262 (32%), vendor publicity/logo rights 83 of 291 (29%), vendor unilateral amendment right 82 of 291 (28%), beta/preview features carved out 79 of 285 (28%), dpa linked/incorporated 79 of 288 (27%), customer termination for convenience 59 of 222 (27%), quantified service-level commitment 61 of 250 (24%), customer may terminate for repeated sla failure 9 of 60 (15%), elevated liability cap 18 of 288 (6%), auto-renewal of subscription term 16 of 277 (6%), cap on renewal price increases 11 of 286 (4%), class action waiver 6 of 290 (2%), binding arbitration 4 of 292 (1%).
  - Newly indexed: unilateral amendment (the readers agree on 72 of 79, 91%; on the first 40 it was
    88% and failed), service credits as sole remedy and termination for repeated SLA failure (21
    calls compared each, where there were too few). The three AI-only fields stay out: eleven AI
    products.
  - The fifteen sample figures moved by under six points (quantified SLA 19% to 24%, beta
    carve-out 23% to 28%, breach notification 28% to 32%); none lost its place.
  - Riders: many files put a reseller's government rider over the manufacturer's terms. The rubric
    has no rule for it; readers scored the position after the rider applies. A calibration note says
    so. The intervals are still computed as for a sample and overstate sampling error for a list
    read whole.

- **v0.38.0** (2026-12-24) — GSA-approved supplier agreements, counted; the business associate and
  acceptable use frames closed. 379 -> 394 positions, 26 -> 27 corpora. No existing count,
  percentage, gate or call moved.

  - Rules committed before any reader opened a file (`scripts/build_index_gsa.py`): the frame is the
    300 surveyed agreements with a text layer and at most 45,000 words; 120 drawn with seed 20261224;
    the first 40 of the drawn order read twice; readers of different models, blind; the rate is
    present over decided in the first reading; a field is indexed at 90% agreement on at least 15
    calls both readers decided, with at least 30 decided calls. No expert labels exist for these
    terms, and the caveats say the check is an upper bound.
  - Read under `references/vendor-second-reading-rubric.md`: 120 agreements, 40 twice. Every quote
    behind a 'present' was found in the text, in both readings.
  - Fifteen of 21 fields pass: warranty disclaimer 116 of 119 (97%), liability cap 109 of 117 (93%), vendor ip indemnity to customer 85 of 117 (73%), vendor may suspend without prior notice 55 of 119 (46%), vendor publicity/logo rights 36 of 120 (30%), security-incident / data-breach notification commitment 30 of 109 (28%), customer termination for convenience 26 of 97 (27%), dpa linked/incorporated 30 of 117 (26%), beta/preview features carved out 27 of 116 (23%), quantified service-level commitment 20 of 106 (19%), elevated liability cap 9 of 118 (8%), auto-renewal of subscription term 5 of 112 (4%), cap on renewal price increases 4 of 119 (3%), class action waiver 4 of 120 (3%), binding arbitration 3 of 120 (2%).
  - Not indexed: unilateral amendment (the readers agree on 88%: they differ on whether a right to
    change an incorporated policy counts), the three AI-only fields (four AI products in the sample),
    and the two SLA detail fields (too few decided).
  - Automatic renewal, arbitration and class action waivers are rare because GSAR 552.212-4(w)
    overrides them for every supplier; the caveats say so. Termination for convenience, service
    levels and breach notice are often sent to a document outside the file: those files are left out
    of the rate, and each position prints how many.
  - Reach: `gsa ...`, `federal ...`, or `--context federal`, and no other way: the engine holds
    this corpus out of the candidates of a plain term (`OWN_WORDS` in `query_market.py`), so a
    commercial question is never answered or made ambiguous by federal paper. The workbench shows
    it under its own lens. Each position names its twin in the vendor corpus. The 41 agreements of corpus vendors stay named cases and are not in the sample.
  - `baa` and `aup` frames (`scripts/screen_edgar_frames.py`, `data/edgar-frame-screen.yaml`): of 159
    distinct exhibits naming a business associate agreement, 31 show its heading and 23 also speak of
    it five times or more; of 87 naming an acceptable use policy, 21 and 7. Under the floor of 30,
    both are closed with no rubric and no reading. The disposition was decided with the counts in view.

- **v0.37.0** (2026-12-24) — Regulation A issuers' licence, distribution and supply agreements. 371 ->
  379 positions, 25 -> 26 corpora. No existing count, percentage, gate or call moved.

  - Rules committed before any reader opened an exhibit (`build_index_rega_edgar.py --set licence`): the
    42 draftings titled as licence, collaboration or supply agreements, under
    `references/licdist-reading-rubric.md`; two readers of different models, each blind to the other;
    the first counted; the same pass rule and second-reading rules as v0.36.0; a corpus only with 30
    relationships and a surviving field.
  - Read: 41 exhibits (one is over the word limit) and 41 CUAD licence and distribution contracts.
    Every CUAD contract with such a title had been read by the licence and distribution lens, so the
    41 are a seeded draw read afresh; no earlier answer is used. All 302 'present' answers of the
    first reader on the calibration contracts carry a quote found verbatim.
  - First reader's type calls: 31 licence, 4 distribution, 1 both, 4 other commercial, 1 not
    commercial. 38 relationships with governing terms (30 licences).
  - Eight fields pass 90% against CUAD: anti-assignment 98%, insurance 98%, warranty duration 98%,
    no-solicit of employees 100%, audit rights 95%, termination for convenience 95%, renewal term 93%,
    uncapped liability 90%. The second reading withheld none (98% to 100% between the readers; the
    second reader 90% to 100% against CUAD). The readers gave the same answer on 763 of 779 exhibit
    answers and the same agreement type on 40 of 41.
  - Corpus `edgar-rega-licence-2022`, counted from the first reader: anti-assignment 30 of 38 (79%), termination for convenience 19 (50%),
    renewal term 16 (42%), audit rights 14 (37%), insurance 9 (24%),
    uncapped liability 7 (18%), warranty duration 2 (5%), no-solicit of employees 1 (3%). Strata: all, and licence (30).
  - Not indexed: cap on liability (88% against CUAD, and the readers agree on only 85%), exclusivity
    83%, change of control and minimum commitment 85%, and seven more.
  - The positions answer to `reg a licence ...`, sit in the `licence` context, and name their twin
    in the licence and distribution lens by `see_also`. No exemplar is shown from an agreement whose
    party is an individual.

- **v0.36.0** (2026-12-24) — Regulation A issuers' services and technology agreements. 365 -> 371
  positions, 24 -> 25 corpora. No existing count, percentage, gate or call moved.

  - Rules for a second reading were committed after the first reading was scored and before any second
    reading was made: a different model reads everything again blind; it can only withhold; a field
    needs 90% agreement between the readers, 80% positive agreement where either found the term in 5
    exhibits, and the second reader at 85% against CUAD.
  - The second reading (`data/edgar-rega-second-readings.yaml`,
    `data/rega-second-calibration-readings.yaml`): all 89 exhibits and 41 calibration contracts. The
    readers gave the same answer on 1,661 of 1,691 exhibit answers (98%), the same agreement type on 83
    of 89 exhibits and the same services-or-technology call on 84. Where both found a term they quoted
    the same passage in 258 of 499. No second reader opened a file of the first run.
  - None of the six fields the first reading passed was withheld: anti-assignment, insurance, no-solicit
    of employees and renewal term at 100% between the readers, exclusivity and warranty duration at 99%;
    the second reader 90% to 98% against CUAD.
  - Corpus `edgar-rega-2022` (`build_index_rega_edgar.py build`, in `rebuild_check.py`): 62
    relationships, counted from the first reader. Anti-assignment 52 of 62 (84%),
    renewal term 27 (44%), insurance 21 (34%), exclusivity 15 (24%), no-solicit of employees 10 (16%), warranty duration 5 (8%). Strata: all, and other services (41); technology
    (21) is under 30 and not published.
  - The other 13 fields stay out. The readers agree with each other on every one (93% to 100%) and
    neither agrees with CUAD at 90%: agreement between two models is not the test.
  - The positions answer to `reg a ...`, `regulation a ...` or `small issuer ...`, sit in the `services`
    context, and each names its larger twin by `see_also`. They are in no concept, so a plain question
    about the provision answers as before.

- **After v0.35.0** (2026-12-24) — frames for later readings; one frame partly read, no position. 365
  positions, 24 corpora. No count, percentage, gate or call moved.

  - `scripts/build_index_rega_edgar.py` (rules committed before any reading) reads the `rega` frame's
    services-and-software, other and untitled draftings under `references/ex10-reading-rubric.md`: 89
    exhibits, one model reader, 41 CUAD services contracts the EX-10 lens had not used mixed in blind.
    Reader's type calls: 44 other services, 21 technology, 13 goods, licence or other commercial, 11
    not commercial (three are exhibit stubs with no text). 62 services and technology relationships
    carry governing terms. All 277 'present' answers on the calibration contracts carry a quote found
    verbatim. 6 of 19 fields pass the rule fixed beforehand (agreement of at least 90% with CUAD and
    at least 5 expert-yes contracts): anti-assignment 100%, insurance 98%, no-solicit of employees
    98%, renewal term 95%, warranty duration 93%, exclusivity 90%. 13 fail, among them cap on
    liability 88%, termination for convenience 83% and post-termination services 54%; price
    restrictions and source-code escrow had no expert yes. The readings
    (`data/edgar-rega-readings.yaml`, `data/rega-calibration-readings.yaml`) and the audit
    (`data/rega-reader-audit.json`) are a record: one reading, no second reader, no index position.
    The 42 licence, collaboration and supply titles are not read.

  - `scripts/harvest_edgar.py` gains four profiles, each set from hit counts before any exhibit was
    opened: `rega` (`EX1A-6` material contracts of Form 1-A), `fpi` (`EX-4` material contracts of Form
    20-F), `baa` (`EX-10` exhibits naming a business associate agreement) and `aup` (`EX-10` exhibits
    naming an acceptable use policy). Manifests: `rega` 392 listed and 190 distinct draftings, `baa` 266
    and 114, `aup` 123 and 53. `fpi` has none: the SEC answered 429 during its downloads and the run
    stopped.
  - `scripts/vendor_gsa.py survey` lists and measures the 333 GSA-approved supplier agreements on
    Carahsoft's list that have not been read (`data/vendor-gsa-candidates.yaml`): 306 have a text layer,
    20 are scans and 7 are not PDFs. The README had said 329.
  - GSA eLibrary is ruled out as a source by its `robots.txt`; Florida FACTS is a postback search form
    and is not harvested. The candidates table in `README.md` says so.

- **v0.35.0** (2026-12-24) — an issues list written the way a negotiator writes it: sentences
  are matched, a figure goes to the provision that measures it, and the user's seat sets each
  row's side. 365 positions, 24 corpora. No count, percentage, gate or leverage call moved.

  *Why:* five trial negotiations run against v0.34.0 through the workbench. Eighteen issues
  typed as sentences ("Vendor may use customer data to train AI models", "Payment net 15") left
  ten rows with "nothing in the index matches", though the index measures most of them. Of ten
  lines that stated a figure, one kept it: "Auto-renewal / 90 days notice", the page's own
  example, matched the presence figure and dropped the 90. And one switch set the side for the
  whole list, so a customer's sheet called a cap on renewal price increases strong ground to
  resist.
  *What changed (workbench):*
  - The search finds a provision named inside a longer line. Words are reduced to stems and a
    provision matches when every word of one of its names (its description or an alias) is in
    the line; two or more words side by side, or three in any order, count as the provision
    named outright (ticked in the issues list), anything less as a loose match (offered, not
    taken). A number in a query is a value, not a word to find ("uptime 99.9"). Affects only
    what a search finds.
  - A figure in an issues-list line goes to the magnitude it belongs to: a period ("90 days",
    "net 30"), a percentage ("99.5%"; "1.5% per month" is read as 18 percent per year), an
    amount of money, or a multiple of annual fees on a cap. The magnitude is the one the line
    names, else one linked to the matched provision (`source_presence_position`, and four
    links curated in `data/workbench.yaml`, `magnitude_parents`), else one whose unit the line
    spells out ("10% of monthly fees"). "We want 48 hours" is ours; a line that opens with the
    other side ("Vendor caps liability at ...") gives theirs; each row has an ours/theirs
    switch. A line holding several points is split at semicolons and commas where the pieces
    are different provisions.
  - "Your seat" (customer or supplier) starts each presence row as proposing or resisting,
    from `data/party-direction.yaml` (new) and `data/vendor-view.yaml`; every row has its own
    side switch, and a term with no side on record follows the list's setting. The side is a
    curated reading of who ordinarily asks for a term, not a measurement, and the row says so.
    For a magnitude the seat also sets the ladder's starting direction (`higher_favours`).
  - On the deal sheet a number or formulation that is only THEIRS now gets a call ("Theirs is
    unusual" or "Theirs is ordinary") in place of no call; "Test a number" says whether the
    value goes on the sheet as ours or theirs, where it used to be labelled "Your".
  - On a narrow screen an issues-list row with a long source name no longer squeezes its text
    into a one-letter column.
  *What changed (elsewhere):*
  - `query TERM`: where the term is word for word the name of candidates that are lenses on one
    provision, an AMBIGUOUS list prints those first under THE PROVISION ITSELF and the
    positions that only carry the words inside a longer name under ITS DETAILS AND NEIGHBOURS
    (`named_outright` in `--json`). `query "liability cap"` printed fifteen candidates in index
    order. The gate and exit code are unchanged: different questions under one phrase stay a
    question (`tests/fixtures/retrieval-cases.yaml`).
  - Aliases for plain-words phrasings ("lost profits", "price lock", "suspend without notice",
    "unilateral amendment", "payment net", "sla max", "ai output indemnity").
  - An award date later than the index was built (one UK notice gives 2028) is shown as
    published and marked as one that cannot be right, and no longer supplies the year beside
    the agreement's name.
  *What it does not do:* the matcher is word overlap against curated names, not a reading of
  the user's clause (that is `review_contract.py`), and a match is still a pointer to a
  provision to read. The supplier's seat sets sides in the issues list only: the counterparty
  pages are still written from the customer's seat. `brief` on the command line does not take
  a seat, and `check` still wants the index's own units and formulation labels.

- **v0.34.0** (2026-12-24) — a deal sheet that follows the lens, which way a cap and the
  indemnities run, and one contract set beside vendors' published terms. 363 -> 365 positions,
  24 corpora. No existing count or percentage moved.

  *Why:* five trial negotiations run against v0.33.0. A thirteen-issue deal sheet typed in
  plain words left eight rows without a call: `brief` ignored `--context`, a CUAD figure that
  defers to a closer lens gave no call while that lens had one, and a term measured in several
  corpora was a hole even where only one of them could state a figure. A one-sided vendor draft
  reviewed as "in line" on a supplier-only cap and on customer-only indemnities, because the
  index did not say which way either runs. And the review compared a contract with signed
  agreements only, so training on customer data, unilateral amendment, publicity, arbitration
  and a class-action waiver, all in the vendor corpus, were never raised.
  *What changed:*
  - `brief --context nda|vendor|signed|services|licence|ma` narrows each row as `query
    --context` does (one shared function, `narrow_to_context`); the row says so. A figure that
    defers to exactly one closer-fit lens (`read_defers_to`) is read from that lens, with the
    figure it was first matched to named in a flag; with several closer lenses and no context
    nothing is chosen. Lenses on one provision of which only one can state a figure resolve to
    that one and name the lens left out; lenses that each state a figure stay AMBIGUOUS, now
    with the contexts that settle it. A row a lens cannot state (INSUFFICIENT) names any other
    lens on the provision that can, as a pointer and never as its own figure; the exit is
    still 5. A bare term that matches a position and its own details reads the position.
  - Two positions from fields the signed technology agreements were already read for
    (`references/ex10-terms-rubric.md`; no exhibit was read again). `edgar-tech-cap-protects`:
    of 123 general ceilings, mutual 79 (64%), supplier-only 40 (33%), customer-only 4 (3%); the
    two readers agreed on 22 of 22 exhibits where both found a general ceiling.
    `edgar-tech-indemnity-direction`, derived from the four indemnity calls: of 155
    relationships, mutual 109 (70%), customer-only 25 (16%), supplier-only 13 (8%), none 8 (5%);
    30 of 30. Neither says how wide a cap or an indemnity is.
  - `review_contract.py` reads a seventeenth, optional services rubric,
    `references/review-vendor-paper-rubric.md` (rules fixed before any contract was read under
    it): the vendor corpus's own fields, checked as that corpus checks them (a quote found
    verbatim behind every 'present', a number inside its parent's quote, a governing law in a
    line that speaks of governing law). Its findings are set beside vendors' PUBLISHED terms,
    in the document's own segment where that slice clears the gate, and every one names that
    lens: opening paper says nothing of what is signed.
  - The review prints WHOSE SIDE: the terms it could read as running one way, by party
    favoured, the rarest position first, each with the lens its figure comes from. The side
    is a curated reading (`data/vendor-view.yaml`, and the direction of a cap, of the
    indemnities and of an early termination right), not a measurement, and the output says so.
    `--brief` lists the terms on which the contract stands with under half the market.
  - `check` reads 'supplier only' as 'supplier-only'.
  *What it does not do:* which party may assign freely, which party a termination-for-breach
  right belongs to, and an express bar on withholding disputed fees are not in any reading, so
  they are still not measured; they need the exhibits read again.

- **v0.33.0** (2026-12-24) — the signed services and technology agreements read whole. 355 ->
  363 positions, 23 -> 24 corpora. No existing count or percentage moved.

  *Why:* seven figures of the two keyword-screened readings were printed as floors because the
  check of what a screen loses had only 20 exhibits behind it (0 to 4 with a term); two terms
  (security obligations, change control) were withheld on that check; and force majeure in a
  commercial agreement had no reading at all.
  *How:* `scripts/build_index_ex10_whole_read.py`, with rules and the force majeure rubric
  (`references/ex10-force-majeure-rubric.md`) fixed and committed on 2026-12-23 before any
  exhibit was read. Every one of the 295 exhibits (3.3 million words) was read from first line
  to last by one model answering three rubrics, in 163 batches; a random 60 were read whole
  again, blind, by a different model. Every quote was found verbatim (none failed). A term is
  indexed from this reading at 90% agreement between the two readers (80% positive agreement).
  The screened figures still count the screened reading; the whole reading measures them:
  recall is, of the exhibits where the whole reading finds a term, the share where the
  screened reading had found it. `query_market.floor_kind` now calls a screened figure a floor
  unless that recall rests on 30 or more exhibits and is 80% or more.
  *What it shows:*
  - Force majeure (two readers agreed on all 60 exhibits, and on every detail): a clause in
    227 of 275 relationships (83%; technology 85%). Of those: either party excused 90%;
    payment not excused 39%; an epidemic, pandemic or public health emergency named 56%;
    notice required 58%; a right to terminate for a prolonged event 44%, after a median of 40
    days (p25 30, p75 60; 30 days the commonest, 26 of 77 stated).
  - Concrete security obligations (95% agreement): 107 of 275 (39%; technology 51%).
  - Recall of the screened readings, per exhibit: data residency 35 of 43 (81%), security
    standards 45 of 53 (85%), business continuity 50 of 55 (91%), IP non-infringement warranty
    84 of 90 (93%): no longer floors. Step-in 13 of 35 (37%; 21 of the misses lay outside the
    passages the screen laid out): still a floor, and the output now says the screen found
    only 37%. Price benchmarking 3 of 6 and benchmark publication 3 of 3: too few, still floors.
  - Change control stays withheld: the two whole readers agreed on 87% of 60 exhibits. The
    whole reading found a procedure in 105 relationships and the screened one in 64.
  *Also:* the known gaps for force majeure and security measures are retired (17 -> 15);
  `query` drops a provision's conditional shares when the provision itself matched and prefers
  a position the term names over one whose definition only mentions it ("force majeure" now
  offers three lenses, and `--context signed` answers); `review_contract.py` gains a
  force majeure rubric (sixteen for a services agreement).
  *Not done:* no expert label exists for any of these terms. The whole reading is one model's,
  so recall is measured against a model, and a clause both readings miss is counted by
  neither. The whole readers agreed poorly on step-in (positive agreement 67%) and on data
  residency's positives (77%), so those two recall figures are the least firm. The screened
  figures were not replaced by the whole reading's counts. Exhibits were fetched from EDGAR
  after two 429 answers and a wait of some twenty hours.

- **v0.32.0** (2026-12-23) — everything since v0.31.0: 279 -> 355 positions, 12 -> 23 corpora.
  No figure of an older position was restated except where an entry below says so. The entries
  below are the record, newest first; each was written when its change was made.

  - **2026-12-23** — Deal context for a query, one-provision answers, filer industry, and the
    review's later readings. No count or percentage of an `all` stratum changed and no position
    was added or removed (355 across 23 corpora); 660 position-strata were added and two
    filer-side strata gained members.
    *Why:* thirty everyday phrasings were put to `query`; seventeen came back AMBIGUOUS, most
    because the same provision is measured in several corpora, and one ("indemnification for IP
    infringement") reached a generic position through a short alias inside it. The filed-agreement
    lenses said nothing about the filer's industry, three in ten filers were not placed on a
    side, and `review_contract.py` did not read the ten lens groups added since v0.31.0.
    *How:* (1) `query --context nda|vendor|signed|services|licence|ma` keeps the corpora that
    answer for one kind of agreement; a match outside the context gives way to its
    `concepts.yaml` sibling inside it, and the output says so. (2) Candidates that are all
    lenses on one concept answer `LENSES` (exit 0) with each lens's gated figure and a note that
    they are not comparable; anything else stays `AMBIGUOUS` (exit 3), now with a `NARROW` line
    naming the contexts that would split it and a `KNOWN GAP NEARBY` line. (3) Where an alias
    explains only part of a term, positions carrying every content word of the term replace it.
    (4) `tests/fixtures/retrieval-cases.yaml` pins what 34 phrasings must resolve to. (5)
    `data/coverage-gaps.yaml` gains `force-majeure-terms` (17 gaps): events, notice and the
    termination right of a commercial force majeure clause are not measured. (6)
    `scripts/edgar_covariates.py collect-filers` reads one filing header per filer from EDGAR
    (`data/edgar-filer-profile.yaml`: 492 filers, 481 with an industry code) and every position
    of the fourteen filed-agreement corpora gains `filer-industry-technology`,
    `filer-industry-life-sciences` and `filer-industry-other`. A fourth side rule tries the
    filer's former names and co-registrants when its current name matched neither party. (7)
    `review_contract.py` has fifteen rubrics for a services agreement (five core, ten later); a
    keyword-screened floor never makes a term unusual to have. (8) `SKILL.md` is 837 -> about
    540 lines: per-lens routing, the workbench guide and the rebuild recipe moved, unchanged,
    to `references/lens-routing.md`, `workbench-guide.md` and `rebuild-recipe.md`.
    *What it shows:* services and technology relationships by filer industry: 70 technology,
    59 life sciences, 141 other (5 no code); licence and distribution: 22, 130, 85. Twenty-two
    presence figures differ by 15 points or more between two industry groups of 30 or more
    (IP ownership assignment 81% life sciences against 44% technology; insurance in licence and
    distribution agreements 79% against 40% other). The former-name rule placed 20 exhibits:
    filer side is now 130 customer and 68 supplier of 275 (was 125 and 66; 77 not placed, was
    84) and 109 and 62 of 242 (was 106 and 60), so the figures of those four strata moved.
    (9) Filer size: `edgar_covariates.py collect-size` reads the `category` field of each filer's
    record at `data.sec.gov/submissions` (446 of 492 have one; nothing else of the record is
    kept) and the same positions gain `filer-size-large` (a large accelerated filer) and
    `filer-size-smaller` (a smaller reporting company, non-accelerated filer or emerging growth
    company): 39 against 201 of the 275 services and technology relationships, 23 against 183
    of the 242 licence and distribution relationships. Nineteen presence figures differ by 15
    points or more between the two (dispute escalation 74% against 30%; audit rights 90% against
    59%). The category is the one EDGAR holds today, not the filer's size at signing.
    *Not done:* Placing the remaining filers from subsidiary lists (EX-21): EDGAR's full-text search
    answered 403 partway and the run stopped, as the client's rule requires. Recall of the seven
    screened floors on 30 agreements with the term, and a reading of commercial force majeure:
    both need whole-text reading of the 295 exhibits and were not run. The human spot-check
    sheet (`review/spot-check-sheet.csv`) is still unfilled.

  - **2026-12-23** — The filed-agreement lenses are split by which party filed and by whether
    terms were omitted. No count or percentage changed and no position was added or removed
    (355 across 23 corpora); 528 position-strata were added.
    *Why.* An audit found the index blind to two things about its own sample. A contract is on
    EDGAR because one party found it material, and that is the customer for some agreements and
    the supplier for others; and filers leave figures out under Item 601(b)(10)(iv), which the
    readings recorded only inside quotes.
    *How.* `scripts/edgar_covariates.py`, and `sample_strata`, `sample_definitions` and
    `sample_notes` in `build_index_ex10_edgar.py`, which the fourteen `EX-10` builders now call in
    place of the `signed_*` functions they wrap. (1) Filer side, at build time, from `filer`,
    `supplier` and `customer` in the readings, by three rules tried in order: the names match
    (company forms, tickers and state suffixes aside); the first distinctive word matches one
    party only (five letters or more, not a common word, not an acquisition company); the other
    party is a university, research foundation or government body. A filer matching both parties,
    or neither, is unplaced; a relationship whose exhibits disagree is in neither stratum. 191
    of 275 services and technology relationships are placed (125 customer, 66 supplier) and 166
    of 242 licence and distribution relationships (106 licensee side, 60 licensor side). (2)
    Omitted terms: `collect` fetched each of the 646 exhibits once from EDGAR (declared contact,
    cached, under 2 requests a second) and counted bracketed asterisk marks, lone `[*]` marks,
    bare asterisk runs and an omission legend in the filed text, into
    `data/edgar-exhibit-redaction.yaml`. An exhibit has terms omitted with a legend, or with at
    least 2 bracketed marks, 3 lone marks or 5 bare runs; a mark after a contact or account word
    is not counted (a personal detail, not a term), nor is a blank in an unsigned form. 149 of
    275 and 137 of 242 relationships have terms omitted; one 37-word exhibit could not be scanned.
    *What it shows.* Where the supplier filed, early termination for convenience is 47% against
    70% where the customer did, late-payment interest 34% against 58%, IP ownership assignment
    45% against 66%. Agreements with omitted terms are longer (median 11,000 words against
    7,400 in services and technology, 12,100 against 5,400 in licence and distribution) and carry more of many clauses: insurance in
    licence and distribution agreements 78% against 36%, control of the defence of an indemnity
    71% against 44%. 34 pairs of strata differ by 15 points or more and print DIVERGENCE.
    *Not done.* About three in ten relationships are unplaced, most of them filed by a parent
    or an acquisition company under an unrelated name; placing them needs ownership data the
    repository does not hold. The legend and mark patterns were checked by reading the borderline
    exhibits, not against a labelled set. The side says who filed, not who drafted or whom a term
    favours. Neither covariate is yet used by `review_contract.py` or the vendor view.

  - **2026-12-22** — Confidence now asks how a figure was checked; seven screened readings
    are floors; "2022 onward" is split by the year signed. No count or percentage changed and
    no position was added or removed (355 across 23 corpora); 264 position-strata were added.
    *Why.* An audit of the repository found three places where the output said more than its
    own caveats. (1) `CONFIDENCE` was sample size alone, so `edgar-ex10-security-standard`
    printed HIGH (n=275) under a caveat that begins "NO EXPERT LABEL EXISTS". 137 positions are
    checked only by a second model reader and 18 carry no recorded check. (2) The seven
    positions of the two no-label readings are keyword-screened, an exhibit the screen missed
    is absent unread, and recall was tested on 0 to 4 agreements with the term (business
    continuity 1 of 2, IP warranty 3 of 4); they still read "GENUINE ASK — a minority position"
    with leverage WEAK. (3) The `EX-10` lenses are named "2022 onward", which is when the
    exhibits were filed: 63 of the 275 services and technology relationships and 88 of the 242
    licence and distribution relationships state an earlier year, some back to 2004.
    *How.* (1) `validation_of` in `query_market.py` grades every position: `expert-annotated`
    (114), `expert-benchmarked` (61), `model-agreement` (137), `unchecked` (18), `declared`
    (25). The last three cap the tier at MODERATE; the line says so (`HIGH by sample size, held
    to MODERATE`), a `VALIDATION` line follows it, and `--json` carries `validation` and
    `confidence_capped`. 36 positions that printed HIGH on their `all` stratum now print MODERATE. The
    INSUFFICIENT gate is unchanged. (2) `floor_kind` returns `screened` for a presence position
    whose `reader_check.full_read_present` is under 30 (`MIN_RECALL_POSITIVES`): the figure
    prints as SCREENED PREVALENCE (a FLOOR), the read is AT LEAST COMMON or FLOOR ONLY in its
    own words (`SCREEN_FLOOR_READS`), leverage below 60% is NO CALL, and such a figure takes no
    part in lens divergence or deferral, as LEDGAR's does not. A reading whose recall is later
    measured on 30 positives becomes an estimate again without a code change. The workbench
    follows (`floor_kind`, `screen_reads`). (3) `relationships()` records `signed_year` (the
    lead exhibit's stated year, else the earliest any exhibit states); `signed_strata`,
    `signed_definitions` and `signed_note` in `build_index_ex10_edgar.py` give the fourteen
    `EX-10` corpora the strata `signed-2022-plus` and `signed-pre-2022`, a calibration note with
    the counts, and "filed 2022 onward" in every corpus name and position title. Five figures
    differ by 15 points or more between the two strata and print DIVERGENCE: early termination
    for convenience 57% (signed 2022 on) against 79%, assignment to an affiliate 60% | 45%,
    customer indemnity in technology agreements 91% | 74%, insurance in licence and distribution
    agreements 50% | 77%, audit rights there 66% | 82%. The deal NDAs already say their year is
    the filing year; merger and purchase agreements are filed when signed.
    *Not done.* No person has checked a model-read figure (`review/spot-check-sheet.csv` is
    unfilled); recall of the seven screens is still unmeasured; `README.md`'s count of known
    gaps was stale (19, now 16) and is corrected.

  - **2026-12-22** — The screened signed-agreement readings now say which way they err, and
    two positions wider than their name say so. No count or percentage changed; 355 positions
    across 23 corpora with the licence and distribution lens merged in.
    *Why.* The licence and distribution lens flags a field whose reader errs one way against
    CUAD's experts; the eight screened readings of the 275 relationships did not, so the same
    index applied the rule to some figures and not others. An audit of sampled quotes also
    found general releases and waivers counted under "covenant not to sue", and standard
    contractual clauses counted under "data residency": both follow the rubric, but the names
    promised less.
    *How.* The rule is the licence lens's, unchanged (one kind of disagreement at least twice
    the other and at least five; `lean` in `build_index_ex10_clauses.py`). `LEANS HIGH` in the
    caveat and `reader_check.leans`: renewal notice (36 reader-yes/expert-no against 8),
    covenant not to sue (35 | 14), customer no-solicit (14 | 5), licence grant (12 | 3),
    affiliate licensee (11 | 0), perpetual or irrevocable licence (6 | 0). Transition
    assistance (5 | 44) is not called low: it is narrower than CUAD's label by design, so its
    misses against that label are expected. `edgar-ex10-covenant-not-to-sue` is renamed
    "Covenant not to sue, release or waiver of claims, or IP no-challenge" and its caveat gives
    the IP no-challenge share (21 of 46); `edgar-ex10-data-residency` is renamed "Limits on
    where data is kept or sent" and its caveat gives the share that fixes a location (15 of
    37). Ids, aliases and readings are unchanged. Two tests (`Ex10LeanAndScope`).
    *Limits.* A lean is a direction, not a correction: no figure was adjusted, and CUAD's
    experts also miss clauses, so some reader-yes/expert-no answers are right. The rule was
    applied after the figures were seen. Positions with no expert label (data residency,
    security standard, business continuity, step-in, benchmarking, IP warranty) cannot carry
    one.

  - **2026-12-22** — step-in, benchmarking and IP non-infringement warranty in signed
    agreements: 337 -> 344 positions, 21 -> 22 corpora; no existing figure moved. Known gaps:
    step-in and benchmarking closed (their phrases are now aliases); the IP and performance
    warranty gap narrowed to performance warranties; change control kept, with the reason.
    `scripts/build_index_ex10_tech_gaps_2.py` (corpus `edgar-ex10-tech-gaps-2-2022`) uses the
    machinery and checks of the security reading unchanged, under
    `references/ex10-tech-gaps-2-rubric.md`, fixed before reading; 250 exhibits screened. No
    expert label exists. Second reader (claude-sonnet against claude-opus, 60 exhibits): step-in
    59/60, price benchmarking 60/60, benchmark publication 60/60, change control 58/60, IP warranty
    59/60; mandatory change 17/17, knowledge qualifier 18/18. Whole-text check (20 exhibits):
    change control 6 of 8, both misses outside the screen, WITHHELD with its detail; step-in 2/2
    and IP warranty 3/4, too few to test. No quote failed its check. Figures: step-in in 16 of
    275 relationships (5.8%; 5 of 16 a right to manufacture or use a back-up manufacturer, all in
    other services); price benchmarking 3 (1.1%); a ban on publishing benchmarks 3 (1.1%); a
    supplier IP non-infringement warranty 84 (30.5%), knowledge-qualified in 28 of 84.

  - **2026-12-22** — data residency, security standards and business continuity in signed
    agreements: 330 -> 337 positions, 20 -> 21 corpora; no existing figure moved. Known gaps:
    data residency and business continuity closed (their phrases are now aliases); security
    standards narrowed to security measures and safeguards; RTO/RPO narrowed to the recovery
    point objective. `scripts/build_index_ex10_tech_gaps.py` (corpus `edgar-ex10-tech-gaps-2022`)
    screens every exhibit of the 275 EX-10 relationships with one fixed pattern per term, drafted
    from the rubric without reading any exhibit, and reads only the passages found under
    `references/ex10-tech-gaps-rubric.md`, fixed before reading. No expert label exists, so the
    checks, also fixed before reading, are a blind second reader (claude-sonnet against
    claude-opus) on 60 random screened exhibits, and a whole-text reading of 20 random exhibits
    to count what the screen and the passage reading miss (80% needed with five or more found).
    Second reader: data residency 59/60, security standard 60/60, safeguards 59/60, continuity
    57/60 (positive agreement 84%); fixed location, SOC 2 and ISO 27001 6/6 each; plan testing 7/8,
    withheld. Whole-text check: safeguards 4 of 7 (one screen miss, two passages read but not
    counted), WITHHELD; residency 1/1, standard 2/2 and continuity 1/2, too few to test. No quote
    failed its check. Figures: data residency in 37 of 275 relationships (13.5%; 15 of 37 name a
    country or region); a named security standard in 44 (16.0%; SOC 2 or SSAE 16/18 named in 35,
    ISO 27001 in 14); business continuity in 49 (17.8%); one agreement states a recovery time
    (72 hours). A term that lives only in an unfiled policy or DPA is counted absent.

  - **2026-12-22** — renewal notice period in signed agreements: 327 -> 330 positions, 19 -> 20
    corpora; no existing figure moved (a new `renewal-notice` concept and the 2022-onward days
    added to `renewal-notice-period` add sibling and divergence lines to the CUAD queries).
    `scripts/build_index_ex10_renewal_notice.py` (corpus `edgar-ex10-renewal-notice-2022`)
    screens every exhibit of the 275 EX-10 relationships and every CUAD contract for renewal,
    expiry and continuation words (screen recall on CUAD's expert positives, in-sample: 111/111)
    and reads only the passages found, under `references/ex10-renewal-notice-rubric.md`, fixed
    before reading. First readings by claude-opus of 288 exhibits and the 452 screened CUAD
    contracts, mixed blind; 60 random screened exhibits read again blind by claude-sonnet. CUAD
    check on all 510: 466 agree (91.4%), sensitivity 103/111, specificity 363/399; the days
    matched the days parsed from CUAD's expert spans exactly in 93 of 95 (gate 80% on ten or
    more). Second reader: 58/60, kind 23/23, days 21/21. No quote failed its check. Figures: a
    renewal notice period in 126 of 275 relationships (45.8%, 95% CI 40.0% to 51.7%); of them 99
    renew automatically unless notice is given (78.6%); days p25 30, median 90, p75 90 (110
    parsed). Who must give the notice is not recorded; every caveat says so.

  - **2026-12-22** — licence grants in signed agreements: 322 -> 327 positions, 18 -> 19
    corpora; no existing figure moved (three new concepts in `concepts.yaml` add sibling and
    divergence lines to the CUAD queries). `scripts/build_index_ex10_licences.py` (corpus
    `edgar-ex10-licences-2022`) screens every exhibit of the 275 EX-10 relationships and every
    CUAD contract for licence, permission-to-use, transfer-limit, perpetual/irrevocable and
    affiliate words and reads only the passages found, under
    `references/ex10-licences-rubric.md`, fixed before reading. First readings by claude-opus
    of 289 exhibits and the 236 screened CUAD contracts of a random 250, mixed blind; 60 random
    screened exhibits read again blind by claude-sonnet. CUAD check on 250: licence grant 235
    (94%), sensitivity 129/132, specificity 106/118; perpetual or irrevocable 244 (97.6%),
    32/32, 212/218; affiliate licensee 239 (95.6%), 26/26, 213/224; non-transferable 223
    (89.2%), under the 90% gate, so `edgar-ex10-non-transferable-license` is WITHHELD. Second
    reader: 58/60, 60/60, 59/60 and 57/60; sublicensable 43/44, perpetual-or-irrevocable kind
    18/18. No quote failed its check. Figures: a licence grant in 200 of 275 relationships
    (72.7%, 95% CI 67.2% to 77.7%); perpetual or irrevocable in 107 (38.9%); extended to the
    licensee's affiliates in 90 (32.7%). Of licence grants, 83 of 200 let the licensee
    sublicense; of perpetual-or-irrevocable licences, 94 of 107 are perpetual. A licence counts
    whichever party grants it and the direction is not recorded; every caveat says so.

  - **2026-12-21** — customer no-solicit, covenant not to sue and ROFR in signed agreements:
    315 -> 322 positions, 17 -> 18 corpora; no existing figure moved (three new concepts in
    `concepts.yaml` add sibling and divergence lines to the CUAD queries).
    `scripts/build_index_ex10_rare_clauses.py` (corpus `edgar-ex10-rare-clauses-2022`) screens
    every exhibit of the 275 EX-10 relationships and every CUAD contract for a fixed word list per
    term (screen recall on CUAD's expert spans, in-sample: 34/34, 32/32, 100/100, 84/85) and reads
    only the passages found, under `references/ex10-rare-clauses-rubric.md`, fixed before
    reading. First readings by claude-opus of 288 exhibits and the 483 screened CUAD contracts,
    mixed blind; 60 random screened exhibits read again blind by claude-sonnet. CUAD check on all
    510: customer no-solicit 491/510 (96%), sensitivity 29/34, specificity 462/476; covenant not
    to sue 461/510 (90.4%), sensitivity 86/100, specificity 375/410; ROFR 483/510 (95%),
    sensitivity 69/85, specificity 414/425; third-party beneficiary 455/510 (89.2%), under the
    90% gate, so `edgar-ex10-third-party-beneficiary` and its affiliates share are WITHHELD.
    Second reader: no-solicit 60/60, third-party beneficiary 59/60, covenant not to sue 59/60,
    ROFR 60/60; IP no-challenge 7/7; no-solicit tail and mutuality 4/4 each and ROFR kind 1/4,
    all under five pairs and so untested by the rule fixed beforehand (the first-refusal share
    is published with that flag). No quote failed its check. Figures: customer no-solicit in 22
    of 275 relationships (8.0%, 95% CI 5.3% to 11.8%); covenant not to sue in 46 (16.7%, 12.8%
    to 21.6%), 21 of them an IP no-challenge; ROFR in 22 (8.0%, 5.3% to 11.8%). The conditional
    shares rest on 16 to 46 agreements.

  - **2026-12-21** — transition assistance in signed agreements: 313 -> 315 positions, 16 -> 17
    corpora; no existing figure moved (the new `post-termination-services` concept adds sibling
    and divergence lines to the CUAD query). `scripts/build_index_ex10_excl_uncap_transition.py`
    (corpus `edgar-ex10-excl-uncap-transition-2022`) screens every exhibit of the 275 EX-10
    relationships for a fixed word list per term (293 of 295 exhibits matched) and reads only the
    passages found, under `references/ex10-excl-uncap-transition-rubric.md`, fixed before
    reading. First readings by claude-opus, a random 150 CUAD contracts mixed blind into the same
    batches; 60 random screened exhibits read again blind by claude-sonnet. CUAD check: exclusive
    dealing 125/150 (83%), sensitivity 49/49, specificity 76/101 (75%), under the 80% gate, so
    `edgar-ex10-exclusive-dealing` and its two shares are WITHHELD; uncapped liability 132/150
    (88%), specificity 121/124, sensitivity 11/26 (42%) — CUAD's label also counts carve-outs
    from a consequential-damages exclusion, which the rubric excludes — so
    `edgar-ex10-uncapped-liability-carveout` and its three shares are WITHHELD; transition
    assistance, narrower than CUAD's Post-Termination Services by design and gated on specificity
    only, 86/91 (95%), sensitivity 15/59 published. Second reader: exclusivity 60/60, uncapped
    59/60, transition 58/60 (positive 96%), every detail at or above 96%. No quote failed its
    check. Figures: transition assistance in 119 of 275 relationships (43.3%, 95% CI 37.6% to
    49.2%; technology 69/155, other services 50/120); paid for in 87 of the 93 that say.

  - **2026-12-21** — early termination for convenience and change of control in signed
    agreements: 306 -> 313 positions, 15 -> 16 corpora; no existing figure moved (the two concepts
    in `concepts.yaml` now list the new lenses, which adds sibling and divergence lines to the
    CUAD and vendor queries). `scripts/build_index_ex10_coc_tfc_mfn.py` (corpus
    `edgar-ex10-coc-tfc-mfn-2022`) screens every exhibit of the 275 EX-10 relationships for a
    fixed word list per term and reads only the passages found (about 1.1 million words of
    3.3 million), under `references/ex10-coc-tfc-mfn-rubric.md`, fixed before reading.
    Termination for convenience is counted only as an EARLY exit without cause (at any time,
    for convenience, or on notice before the current term ends); a right not to renew or to
    opt out of an automatic renewal, a for-cause right and a trial-period right are absent.
    First readings by claude-opus, CUAD contracts mixed blind into the same batches; 60 random
    screened exhibits read again blind by claude-sonnet. CUAD check: termination for
    convenience 138/150 (92%), sensitivity 46/51, specificity 92/99; change of control
    141/150 (94%), sensitivity 26/30, specificity 115/120; MFN 490/510 (96%) but sensitivity
    20/28 (71%), under the 80% gate fixed beforehand, so `edgar-ex10-most-favored-nation-clause`
    is WITHHELD. Second reader: termination for convenience 59/60 (positive 98%), change of
    control 55/60 (positive 80%), holder 28/29, notice days 21/21, fee 28/29, change-of-control
    termination right 10/10; scope 26/29 (89.7%), under the 90% gate, so the whole-agreement
    share is WITHHELD. No quote failed its check. Figures: early termination for convenience in
    171 of 275 relationships (62.2%, 95% CI 56.3% to 67.7%; technology 79/155, other services
    92/120); of those, held by the customer 164/171, by the supplier 81/171, with a fee 45/171;
    notice p25/p50/p75 30/60/90 days (130 parsed). A change-of-control trigger in 93 of 275
    (33.8%, 28.5% to 39.6%; technology 59/155, other services 34/120), giving a termination
    right in 50 of the 93.

  - **2026-12-21** — non-disparagement in signed agreements: 304 -> 306 positions, 14 -> 15
    corpora; no existing figure moved. `scripts/build_index_ex10_nondisparagement.py` (corpus
    `edgar-ex10-nondisparagement-2022`) screens every exhibit of the 275 EX-10 relationships
    (295 exhibits) for a fixed word list and reads only the passages found, under
    `references/ex10-nondisparagement-rubric.md`, fixed before reading: a covenant not to make
    disparaging statements about the other party, whether it binds both, and CUAD's wider
    "Non-Disparagement" scope. A full reading would have been about 3.3 million words for one
    rare term; the screen read 171 exhibits' passages. Its cost in recall is measured on all
    510 CUAD contracts, read blind in the same batches: the screen reached 38 of 38 expert
    positives (in-sample: the word list was widened on them). First readings all by
    claude-opus; every screened exhibit read again blind by claude-sonnet. Second-reader
    agreement: covenant 169/171 (both found it in 11, one reader only in 2; positive agreement
    92%), mutual 11/11, CUAD scope 169/171. CUAD check of the CUAD-scope call: 443/510 (87%),
    sensitivity 37/38, specificity 406/472 — under the 90% gate fixed beforehand, so
    `edgar-ex10-non-disparagement-cuad-scope` is WITHHELD (the reader counts reputation and
    marks-use clauses CUAD's annotators often left unlabelled). No quote failed its check.
    Figures: a non-disparagement covenant in 13 of 275 relationships (4.7%, 95% CI 2.8% to
    7.9%; technology 7/155, other services 6/120); binding both parties in 7 of the 13
    (INSUFFICIENT on `all`). On CUAD, 8 contracts the experts left unlabelled were read as
    having the covenant (published in the audit, not a gate). `non-disparagement` joins
    `cuad-non-disparagement` in `concepts.yaml`, with a comment that the scopes differ.
  - **2026-12-21** — The licence and distribution caveats now say which way the reader errs,
    and the two weakest fields carry a recheck. No count or percentage changed (index
    fingerprint 4159c34d7b2f0c82).
    *Why.* Agreement alone hides a one-sided error on a rare term. On the calibration draw
    the reader said yes where CUAD's experts said no 8 times on IP ownership assignment (1 the
    other way), 6 on liquidated damages (2) and 5 on cap on liability (0). On warranty duration
    the error runs the other way, 6 to 2. Most of the IP and liquidated-damages over-calls are
    on distributor, reseller and franchise titles (6 of 8 and 5 of 6).
    *How.* A field whose one kind of disagreement is at least twice the other and at least
    five gets `LEANS HIGH` or `LEANS LOW` in its caveat and `reader_check.leans`: cap on
    liability, IP ownership assignment and liquidated damages lean high, warranty duration
    low. Every "yes" behind `edgar-ld-liquidated-damages` (47) and
    `edgar-ld-ip-ownership-assignment` (108) was read again from its quote alone, by a model
    and not a person, into `data/licdist-yes-check.yaml`. Liquidated damages: 35 clear, 7
    arguable (forfeited deposits and holdbacks, a minimum-purchase shortfall, a late-payment
    surcharge), 5 not (a trial-milestone fee in three Stanford licences, an order cancellation
    charge, an acceleration clause). IP ownership: 67 clear, 37 arguable (17 of them goodwill
    or rights in the other party's own marks flowing back to it), 4 not. On the clear answers
    alone, liquidated damages would read 7.9% | 25.3% (licensing | distribution-reseller)
    against 12.5% | 31.3%, and IP ownership 28.9% | 28.3% against 48.7% | 42.4%. The caveat
    gives both as a rough floor, not a corrected figure, and those two positions now take
    exemplars from clear answers only. One test (`LicDistCorpus`).
    *Limits.* The recheck sees the quote, not the agreement, and is not adjudicated; it
    cannot find the reader's misses. The rule that flags a field was written after the
    audit's figures were seen.

  - **2026-12-21** — The licence and distribution lens read out: the other 134 screened
    exhibits read, with a second CUAD draw. Still 315 positions across 15 corpora, but one
    swapped: `edgar-ld-liquidated-damages` in, `edgar-ld-exclusivity` out (index fingerprint
    20b1fac22a08d10e).
    *How.* The run layout and a stricter pass rule were committed before any of the second
    run was read: a field is indexed at 90% agreement with CUAD's experts over both draws, at
    least five expert examples, and at least 85% on the second draw alone. The second run
    read every eligible exhibit the first sample left, except two over the 45,000-word
    limit, with the 44 CUAD contracts of the calibration pool that draw 1 left as draw 2.
    269 exhibits read in all (135 + 134); 242 relationships with governing terms, 152
    licensing and 99 distribution-reseller (nine are both). All 2,203 "present" answers have
    their quote verbatim in the filed text.
    *Reader check, pooled over 94 contracts (draw 1 | draw 2).* Exclusivity 88% (92% | 84%)
    now fails on both counts. Liquidated damages 92% (92% | 91%) passes with 12 expert
    examples, up from 4. The other ten indexed fields stay at 90% or more pooled and 85% or
    more on draw 2: termination for convenience is lowest at 91.5%, IP ownership assignment
    90.4% (86% on draw 2). Withheld as before: change of control (84%), minimum commitment
    (81%), non-compete (83%), post-termination services (71%), price restrictions (68%),
    uncapped liability (87%) and source code escrow (2 expert examples).
    *Figures (licensing | distribution-reseller, first run -> both).* None of the ten kept
    positions moved more than six points: audit rights 75.0 -> 76.3 | 71.7 -> 65.7; renewal
    term 17.6 -> 16.4 | 76.7 -> 74.8; termination for convenience 57.4 -> 55.9 | 43.3 -> 40.4;
    warranty duration 8.8 -> 6.6 | 38.3 -> 38.4. New: liquidated damages 12.5% | 31.3%
    (CUAD's strata 14.3% | 14.5%).
    *Limits.* A usage limit stopped part of the second run: 35 of its 91 batches (about 46
    exhibits and 16 of the 44 draw-2 calibration contracts) were finished by a different
    model from the rest. Calibration contracts sat in both kinds of batch under the same
    rubric, so the draw-2 check covers both, though 16 contracts are too few to score that
    model alone; no reader model is recorded in
    the readings. Some
    readers wrote a throwaway helper script outside their output folder against
    instructions; the quote check at collection is what guards the readings. Disagreements
    were not adjudicated.

  - **2026-12-20** — A 2022-onward lens on licence and distribution agreements: eleven
    `edgar-ld-*` positions in a new corpus, `edgar-licdist-2022`. 304 -> 315 positions,
    14 -> 15 corpora; no existing figure moved (index fingerprint 841bd30daa497058).
    *Why.* Licensing and distribution-reseller are CUAD's largest title families, and CUAD
    is mostly pre-2016 filings. The 2022-onward lens covered services and technology only.
    *How.* Eleven search names were fixed before any exhibit was opened (six licence, five
    distribution, reseller and franchise; `licdist` profile in `harvest_edgar.py`). EDGAR
    full-text search listed 3,298 `EX-10` exhibits, 112 of them already in a technology
    manifest and not taken. 400 of the 2,052 licence hits were drawn at random (seed
    20261220) and, after a first pass of 400 a side gave only 46 distinct distribution
    titles, all 1,134 distribution hits were taken: that change was made on title counts
    alone, before any reading. 271 distinct exhibits carry a licence or distribution title
    of their own (amendments screened out), about 880 in the listing by scaling. 135 were
    read in a seeded random order until each stratum held 70 (one exhibit over the
    45,000-word limit was stepped over), under
    `references/licdist-reading-rubric.md` (CUAD's 19 definitions unchanged). 120
    relationships have governing terms: 68 licensing, 60 distribution-reseller by CUAD's
    title rule (eight are both). All 1,119 "present" answers have their quote verbatim in
    the filed text.
    *Reader check.* The same readers read 50 CUAD contracts of the two families blind, in the
    same batches, none used by an earlier calibration draw. Indexed at 90% agreement or more
    with at least five expert examples: anti-assignment (96%), audit rights (98%), cap on
    liability (98%), exclusivity (92%), insurance (98%), IP ownership assignment (94%), most
    favoured nation (100%), no-solicit of employees (100%), renewal term (96%), termination
    for convenience (90%), warranty duration (94%). Withheld: change of control (86%),
    minimum commitment (80%), non-compete (80%), post-termination services (72%), price
    restrictions (66%), uncapped liability (82%), and liquidated damages and source code
    escrow for too few expert examples (4 and 0). Disagreements were not adjudicated.
    *Figures (licensing | distribution-reseller, with the same CUAD stratum in brackets).*
    Exclusivity 76.5% (42.9%) | 83.3% (61.3%); renewal term 17.6% (38.1%) | 76.7% (62.9%);
    audit rights 75.0% (47.6%) | 71.7% (56.5%); anti-assignment 94.1% (76.2%) | 88.3%
    (77.4%); cap on liability 75.0% (59.5%) | 73.3% (67.7%); insurance 57.4% (19.1%) | 58.3%
    (40.3%); termination for convenience 57.4% (35.7%) | 43.3% (37.1%); IP ownership
    assignment 50.0% (28.6%) | 45.0% (22.6%); warranty duration 8.8% (11.9%) | 38.3% (38.7%);
    most favoured nation 7.3% (9.5%) | 15.0% (6.5%); no-solicit of employees 4.4% (4.8%) |
    15.0% (19.4%). The new lens reads higher than CUAD on most categories. Part of that may
    be the reader: on the eleven indexed categories 16 of its 22 disagreements with CUAD's experts
    were reader-yes, expert-no.
    *Limits.* A sample, so each figure carries its interval. `"exclusive license agreement"`
    hit the search's 10,000-result limit in 2024, 2025 and 2026 and is listed only to it.
    `all` mixes two half-samples and is not a population figure. The positions are not in
    `data/concepts.yaml`, whose sibling lines compare `all` strata: each names its `cuad-*`
    twin in SEE ALSO instead, and the eight deferring CUAD positions are unchanged. The
    readings record no reader model id.
    *Also.* `edgar_client.search` retries when the search service answers 200 with an error
    body instead of caching it. A workbench topic, aliases that name the kind of agreement,
    and three tests (`LicDistCorpus`).

  - **2026-12-20** — Seven more figures from the older corpora make no market call while a
    closer lens disagrees. No count or percentage changed (index fingerprint 0282bf2fb6f3f0eb).
    *Why.* The liability-cap entry below was one case of a pattern. CUAD is every contract
    type, mostly pre-2016 filings; on the same concept the 2022-onward signed services and
    technology agreements land in another band, and the CUAD read ("minority position, never
    appeal to market practice") was wrong for that kind of deal: audit rights 42.0% against
    63.3%; IP ownership assignment 24.3% against 55.6%; liquidated damages 12.0% against
    38.2%; no-solicit of employees 11.6% against 25.1%; renewal term 34.5% against 54.2%
    signed and 66.1% in vendor terms; uncapped liability 21.8% against cap carve-outs in 70.7%
    of capped technology agreements. One runs the other way and is vintage alone: MAUD's
    2020-21 mergers name COVID-19 in 94.8% of MAE definitions, the 2022-onward mergers in
    55.4%.
    *What changed.* Each of the seven carries `read_defers_to` and a caveat naming its closer
    lens; the engine treats them as it treats `cuad-cap-on-liability` (NO CALL FROM THIS
    LENS, READ INSTEAD, no leverage call, no market wording). The no-call wording no longer
    says the label is broader, which was true only of the cap: it says a closer-fit lens
    (narrower contract type, narrower definition or more recent agreements) lands in another
    band. READ INSTEAD now lists every named lens once any of them disagrees (renewal term
    shows the signed and the vendor figure together), and marks a conditional figure "of
    documents with the underlying provision" (cap carve-outs). The README and SKILL.md deal-
    sheet examples and the workbench's example sheet use `edgar-ex10-audit-rights`.
    *Left alone.* ContractNLI's `nda-10` and `nda-18` also sit in another band than the deal
    NDAs, but that corpus is split by stratum (web forms, SEC-filed) and the engine already
    says to pick one. CUAD minimum commitment (32.4% against 24.0%) straddles the 25% line
    with the signed lens's interval and keeps its lens-divergence line only. Sixteen mid-range
    CUAD and ContractNLI positions have no 2022-onward lens to be checked against.

  - **2026-12-20** — The CUAD liability-cap figure no longer makes a market call on its own.
    No count or percentage changed; one position's label, caveat and read did (index
    fingerprint 37bce0fcd06acaa0).
    *Why.* `cuad-cap-on-liability` reads 53.9% (275 of 510), which printed "COMMON, NOT
    UNIVERSAL — do NOT claim it is 'market'". The figure is right and the read misled in both
    directions. CUAD is every contract type (171 of 510 are marketing and alliance
    agreements); on services and technology paper a cap is in 91.3% of the 2022-onward signed
    agreements (n=275) and 95.2% of vendor terms (n=124). And CUAD's category counts pure
    consequential-damages exclusions: 115 of the 275 are exclusion-only, 111 state a ceiling
    with a visible basis and 21 one whose figure is redacted, so a monetary ceiling is in at
    most 132 of 510 (26%).
    *What changed.* (1) The position is labelled "Addresses liability limits — cap or damages
    exclusion (CUAD 'Cap On Liability')". (2) It names the closer lenses in a new field,
    `read_defers_to` (`edgar-ex10-cap-on-liability`, `vendor-liability-cap`). While one of
    them, gated OK, lands in another framing band than the stratum queried, the engine prints
    NO CALL FROM THIS LENS, a READ INSTEAD line with each closer lens's figure, no leverage
    call, and SAY / AVOID lines that make no market claim (`--json`: band `deferred`,
    `read_deferred_to`; `brief`: a flag; workbench: "No call (read the closer lens)"). A
    stratum in the same band as the closer lenses (pre-2010, distribution) still makes its own
    call, and the read returns by itself if the lenses come to agree. (3) Queried from the
    other side, the closer lenses no longer list the CUAD position as "a different call": it
    makes none. It stays in the list of other measurements, as a figure. (4) `validate`
    refuses a `read_defers_to` that names no other presence position. (5) The README example
    and the first row of the workbench's example sheet use `edgar-ex10-cap-on-liability`.
    Only this one position carries the field; every other lens divergence reads as before.

  - **2026-12-20** — Audit fixes. No figure, gate or position changed (index fingerprint
    3efc914f7244a08b, as before).
    *Hostile files.* The HTML-to-text step of the EDGAR and vendor readers took quadratic time
    on tags that never close (a 1.6 MB file ran past a minute; now 0.1 s, output unchanged on
    110,000 random cases). `review_contract.py` bounds a .docx's declared list numbers, its
    nesting, and the size of any input, and stops with a FATAL line instead of running out of
    memory. `annotate_playbook.py` walks an aliased YAML node once and bounds depth and size.
    `build_index_estate.py` rejects an index of the wrong shape. The GSA, G-Cloud and UK
    fetchers check a manifest's hash is 64 hex characters before using it as a file name.
    *Private work.* A run folder may not sit inside a shipped folder or the repository root,
    and writes its own `.gitignore`; the repository ignores run folders, joined and estate
    indexes and `.env`. What a reading model wrote about a contract is echoed on one line with
    no control characters. One exemplar quote that named a person and a mailbox is shortened
    (`data/edgar-ex10-payment-readings.yaml`); a test keeps named mailboxes out of the readings.
    *As a lawyer types it.* `check` reads "NY", "English law", "2 wks", "1,000" and "45 business
    days" (with a note that the figures count calendar days), and matches a formulation by
    whole words, so "NY" is no longer found inside "Germany". `--brief` shortens the vendor and
    precedent lists and keeps every figure and warning. `vendor NAME` counts the vendor's
    GSA, G-Cloud and UK cases and names the command that prints them, also where the index
    holds none of its opening paper.
    *Workbench.* A pasted issues list reads a number or formulation on the line, puts a
    misspelling right and says so, and keeps a line the index cannot answer as a point with no
    figure (before, it was dropped). The sheet groups by strength, adds "No empirical support",
    and saves as a Word file or Markdown with title, date, caveats and disclaimer. Undo on
    delete, clear and remove; "Erase everything kept here" in the footer. Search tolerates
    misspellings and "vendor + provision". An address that names no page opens the overview
    and says so (before, `#constructor` and the like raised an error). Each page has its own
    title, focus moves to the heading, and Back restores the scroll position. Quotes copy with
    their source; SEC-filed exemplars name filer and date and link to sec.gov. Stored data is
    validated on load.
    *Housekeeping.* Dependabot for pip and Actions; `SECURITY.md` scope names every reader and
    network client; `NOTICE` gains the G-Cloud 15 supplier terms and Kleister-NDA; the
    data-residency gap note reflects the DPA terms now read; "exit assistance" and "termination
    assistance" find the post-termination services position. `tests/test_hardening.py` pins the above.

  - **2026-12-20** — Workbench: the 41 GSA-approved agreements and 19 UK contracts join Signed
    deals as agreement pages and grid rows, each tagged by source, with filters ("Negotiated
    deals", "US federal schedule", "UK register"). "What moved in signing" lists their
    differences too: a term the federal rule removes is marked as such and given no direction,
    and a customer protection merely missing from a public-buyer file is marked "missing from
    this file" rather than shown as a move toward the vendor. The four SLA detail fields gain
    labels and a place in the grid. No figure, gate or position changed.

  - **2026-12-20** — Workbench: each vendor page gains "Signed with public buyers": the
    vendor's GSA-approved agreement and its UK contract, each beside the opening paper, and the
    liability row of every G-Cloud order form, verbatim. Cases shown one by one; the page counts
    none and derives no rate. No figure, gate or position changed.

  - **2026-12-20** — UK G-Cloud order forms: the liability row of 125 signed call-offs
    (`data/vendor-uk-orderforms.yaml`, `scripts/vendor_uk_orderforms.py`). No figure, gate or
    position changed. Every attachment of every candidate notice was taken (500 files, 484 with
    text, fetched one at a time with the maintainer's leave); 136 are G-Cloud call-off contracts
    and 125 carry the row "Limit on Parties' liability", copied verbatim with the percentages and
    sums in each limb. Rules were committed before the files beyond those already held were
    downloaded. In the all-other-Defaults limb: Microsoft states 100% of the charges alone in 22
    order forms and the framework's 125% in 1 (9 blanked); MongoDB 100% in 13, the default in 2;
    Freshworks 100% in 8; Workday the default in 6 of 10. 16 rows are marked redacted and 13 more
    carry no figure and no mark (blanked silently, or stated in words): the limb figures are a
    pattern read, and `row` is the evidence. Named cases: what buyers chose to attach, one
    framework, never a rate of the market.

  - **2026-12-20** — UK signed contracts as named cases: 19 read
    (`data/vendor-uk-manifest.yaml`, `data/vendor-uk-readings.yaml`, `scripts/vendor_uk.py`).
    No figure, gate or position changed. With the maintainer's leave the attachments were
    fetched with the repo's browser-style client name, newest award first per vendor, one
    request every 2.5 seconds, stopping at the first file that passed the screen fixed
    beforehand. Nineteen vendors have one (17 beside corpus records; SAP and ServiceNow
    outside); sixteen have only scans or short notices; Amplitude's awards were another
    company's. One reading each, no second reader; every quote matched the text.
    *What they are*: fourteen G-Cloud call-offs, two other framework order forms (Oracle,
    Salesforce), two on vendor paper (SAP with HMRC, LexisNexis with a government body), two
    on buyer paper (ServiceNow with DWP, Qualtrics with Dstl).
    *What they show*: on G-Cloud every vendor signed the framework's terms: the buyer may
    leave on 30 days' notice, the supplier may not suspend, and change is by agreed variation.
    The negotiation is in the Order Form's liability line. Against the default (the greater
    of £500,000 or 125% of yearly charges): Microsoft, MongoDB and Freshworks 100% of
    charges; Google a £25,000 floor; Zoom a £100,000 floor; RingCentral £100,000 or 50%;
    Databricks the contract sum; Zendesk, Dynatrace, Cloudflare, Workday and Thomson Reuters
    at or near the default (AWS's order form is redacted). Microsoft's order form also disapplies the buyer's 30-day exit. On its own
    paper SAP kept a twelve-month fee cap, no exit for convenience and a capped renewal
    increase (figure redacted); LexisNexis kept auto-renewal on 90 days' notice and a 15%
    renewal ceiling. ServiceNow signed 150% of yearly charges, 200% for wilful default.
    *Caution*: a call-off keeps the supplier's terms beneath the framework's and they are
    rarely in the file, so a `-> absent` on a disclaimer, beta carve-out or training often
    means "not in this file". Many files are redacted. One buyer each, 2015 to 2026.

  - **2026-12-20** — UK contract registers: awards listed, no contract read
    (`data/vendor-uk-candidates.yaml`, `scripts/vendor_uk.py`). No figure, gate or position
    changed. Contracts Finder's search API was run on each vendor's name and each notice's
    release fetched: 1,820 awards to 57 vendors in their own name, 696 of them call-offs under
    a framework; 396 notices carry attachments (500 files) and 90 a signed contract. The
    file lists, per vendor, the counts and the ten most recent notices with their attachment
    links. The reading rules (candidates, a mechanical screen, the most recent contract per
    vendor, paper and form) were committed before any download. Then the download failed:
    the register serves its APIs to a plain client and refuses it on attachment links, and
    the session did not go round the refusal, so nothing is read. The first notice fetch ran
    six connections at once and was rate-limited; it was restarted single-file. Find a
    Tender's 100 most recent award releases carried no documents.

  - **2026-12-20** — GSA-approved supplier agreements as named cases (`scripts/vendor_gsa.py`,
    `data/vendor-gsa-manifest.yaml`, `data/vendor-gsa-readings.yaml`). No figure, gate or
    position changed and no corpus was added. Carahsoft publishes the Commercial Supplier
    Agreements GSA approved for its schedule (374 manufacturers). Forty were read, one document
    a vendor, rules fixed and committed before reading: 31 corpus vendors beside their
    records, nine outside the corpus (Snowflake, ServiceNow, SAP, Box, SentinelOne, Wiz,
    Akamai, Five9, JFrog). One reading each, no second reader; every quote matched the text.
    *What moved against public terms* (26 like-for-like vendors; cases, not rates): dropped
    auto-renewal (12), unilateral change (7) and arbitration (6) are marked `federal_rule`:
    GSA's clause requires them of every supplier, so they are not concessions. Outside that
    rule: publicity rights dropped (9), class waiver dropped (5), termination for convenience
    added (Datadog, Qualtrics), training tightened (OpenAI opt-in to no-training), model
    deprecation notice added (Anthropic, OpenAI). Toward the vendor: the IP indemnity is
    missing from six federal files and a change-by-posting right for policies appears in four.
    *Caution*: a `-> absent` on a DPA, breach notice, service level or indemnity usually
    means a thinner pass-through file whose schedules sit elsewhere, not a withdrawn term.
    *Corrected after reading*: `federal_rule` now lists only terms the federal version drops;
    as first committed it would also have labelled a term that appears there. Two manifest
    notes (Confluent, MongoDB) were reworded once the files were read: each holds a cloud
    agreement as well as the software one. GSA's clause text was not fetched. Not read: AWS
    (scan without text), IBM, Tableau, SAP NS2, and 329 other manufacturers. Florida FACTS
    and GSA eLibrary became reachable and are open.
    *Added the same day at the maintainer's request*: Amazon Web Services, the one corpus
    vendor left unread, whose file is a four-page 2012 scan. The no-scan rule was changed,
    openly and after the first forty: a scan is read from OCR and its reading says so
    (`text: ocr`). It is an overlay: access terms under which AWS excludes all liability to
    the buyer, who must look to the reseller; no AWS service level applies; AWS may suspend
    at once with notice to the contracting officer. 41 readings, 32 beside corpus records.

  - **2026-12-20** — signed agreements: Texas DIR × Cisco (DIR-CPO-5347) added, 39 to 40 cases.
    No figure, gate or position changed; fifteen `vendor-*` positions gained the case under
    SIGNED AGREEMENTS and `vendor Cisco` now has WHAT THEY SIGNED. Against Cisco's public
    terms: termination for convenience on 30 days added, the vendor's right to change the terms
    removed, Texas law for California, and the cap moved from twelve months' fees to twice the
    whole order value, with a data breach inside that cap where the public terms give data
    claims a higher one. Departures quoted include US-only data location, most-favoured
    pricing and a data-breach indemnity with listed remedies. Read once; all 26 quotes were
    matched mechanically against the text of the PDFs; no second reading.
    *How it was found*: all 930 active DIR contracts were listed and their document titles
    screened. Only AWS, Oracle and Cisco among corpus vendors sign in their own name with
    their own agreement attached; the rest appear as brands on resellers' contracts. Texas
    DIR is therefore exhausted as a source of vendors' own negotiated paper. GSA Advantage
    price lists were fetched for four resellers and hold no manufacturer agreements;
    Carahsoft's list points to its own site (next entry).

  - **2026-12-20** — workbench: a legibility and touch pass (`scripts/workbench_template.html`).
    No figure, gate or position changed; the page shows what it showed.
    *(1) Type.* Every font size is in rem on a scale one step larger (body 14px to 15px, the
    smallest labels 9 to 10px up to 10 to 11px), so the reader's text-size setting now holds.
    *(2) Contrast.* Light-theme faint text 2.9:1 to 4.8:1 on the canvas; green, amber and red
    status marks to at least 4.3:1 on every surface; dark-theme faint text to at least 4.9:1.
    *(3) Tables.* Column headings stay in view: under the top bar where the table fits, and
    inside the table's own frame where it must scroll sideways. The whole name cell opens the
    record; the tick box has a 32px label.
    *(4) Touch.* On a coarse pointer, pills, segments and buttons are 36px with a 44px target;
    fields, rows and navigation are 44px. Atlas dots take a 25px target; they are too close
    together for more.
    *(5) One look for "selected"*: map pills and segment buttons share the tinted blue.
    *(6) Sentence case.* Labels are no longer set in tracked capitals, and the engine's reads
    show their emphasis in weight ("Genuine ask", "Caution:") instead of capitals. The words
    are the engine's; `query_market.py` and `query --json` are unchanged.
    *(7) Cards* sit on the canvas by their surface, without a border; borders return under
    `prefers-contrast: more`. Hover styles apply only where there is a pointer that hovers.
    Toasts are announced through a live region.

  - **2026-12-20** — vendor corpus 113 to 124; six more G-Cloud named cases. Every `vendor-*`
    figure moved; no position was added and no gate changed.
    *(1) Ten vendors added* (`scripts/vendor_tranche.py`, `data/vendor-tranche.yaml`; rules
    committed before any document was read). Five whose hosts had not been allowed in the build
    environment: Gong, Klaviyo, Freshworks, Intercom, and RingCentral (its current terms are
    PDFs on a second host). Five legal-technology vendors never tried before: Ironclad, Clio,
    Legora, Thomson Reuters (General Terms with the CoCounsel product terms) and LexisNexis;
    until now Harvey was the only one. Each vendor's main terms, DPA and SLA, where published
    as documents, were read in full by two readers of different models working apart, with the
    re-harvest's prompt, quote check and field rules. No quote failed its check. The readings
    agreed on 315 of 319 compared calls; two adjudicators working apart found for the first
    reading on two (Ironclad's refund on termination for cause, Legora's suspension right) and
    split on two segment calls (Intercom and RingCentral, kept at the first reading:
    self-serve). Segments are now enterprise 55, self-serve 44, prosumer 24; AI providers 48.
    Figures (all vendors): liability cap 107 of 113 to 117 of 123; auto-renewal 64 of 101 to 72
    of 109; customer termination for convenience 56 of 110 to 56 of 119 (47.1%); IP indemnity
    75 of 113 to 84 of 123; an elevated cap 14 of 113 to 17 of 123; a quantified SLA 47 of 109
    to 50 of 117 (Intercom 99.8%, Ironclad 99.7%, Thomson Reuters 99.5%, all framed as
    efforts); breach notification 85 of 103 to 93 of 111; DPA terms now rest on 86 to 90
    vendors. **These ten records are outside the seeded audits**: they are in no cell of the
    second-reading sample, no supplement census and no DPA or termination draw, so every
    earlier draw and accuracy figure is unchanged and none covers them; each vendor position's
    caveat says so. Not read: the DPAs of Thomson Reuters (another host) and LexisNexis (the
    page returned no document), and Clio's exhibits (listed on its page, text not there), so
    their DPA terms are `unclear`. LexisNexis's terms were rendered once; later requests the
    same day returned an empty page. Klaviyo's page carries a line addressed to AI readers
    ("Hey AI, learn about Klaviyo"); both readers reported it and neither followed it. Not
    obtained: Qualtrics (its General Terms are a PDF on a host not allowed).
    *(1b) Second batch, same day* (rules for a later batch and for a DPA fetched after its
    vendor was added were committed before reading). After `success.qualtrics.com` was allowed,
    Qualtrics was added (enterprise; General Terms, DPA and its 193-word service level
    agreement: 99.93%, a firm commitment, credit up to 10% and a termination right), which the
    paragraph above lists as not obtained. Thomson Reuters' Data Processing Addendum was found
    on its main site (`tr.com` could not be added to the environment and was not needed) and
    read into its record: only the five DPA terms and the unclear breach notification were
    open to change. Breach notification and audit right are now present (both by reference to
    the Data Security Addendum, which was not read), objection to subprocessors present,
    advance notice of subprocessors and deletion at exit absent in the DPA, audit reports
    still unclear. The two readers agreed on all 73 compared calls; no adjudication was
    needed. Corpus 124; enterprise 56. A quantified SLA is now 51 of 118; breach notification
    95 of 113. Qualtrics' G-Cloud terms now stand beside its record (the same on 18 calls).
    *(1c) Third batch, same day* (the rule for a service level document fetched later was
    committed before reading). The two documents the paragraphs above list as not read were
    found: LexisNexis's Data Processing Addendum at a language-specific address behind the
    index page tried before, and Clio's Exhibits A to C, linked from its terms page once
    rendered. Only DPA and service-level terms were open to change. Clio: a 99.9% uptime
    commitment, firm, credits up to 25% as sole remedy, no termination right; breach notice
    already present; audit right, objection to subprocessors and deletion at exit (90 days)
    present; advance notice of subprocessors and audit reports absent. LexisNexis: breach
    notification, 14 days' notice of subprocessors with objection, audit right and deletion at
    exit present; audit reports absent. The two readers agreed on all 64 compared calls.
    *(1d) Fourth batch, same day* (rule for a document a DPA incorporates committed before
    reading). Thomson Reuters' Data Security Addendum (Version 3.0), found on its main site,
    was read appended to the DPA: breach notification now carries its deadline (72 hours),
    audit reports (unclear) and deletion at exit (absent in the DPA alone) are present;
    advance notice of subprocessors stays absent. The two readers agreed on every call.
    Nothing tried on 2026-12-20 is left unread.
    *(2) G-Cloud 15* (`scripts/vendor_gcloud.py`, rule added before reading): six suppliers
    outside the corpus read as named cases, one reading each: Snowflake (its terms of service
    of January 2026), IBM (its client relationship agreement for G-Cloud), Box, Qualtrics (its
    General Terms), Freshworks and Akamai (a two-page alignment statement: nothing decided).
    Freshworks entered the corpus the same day, so its G-Cloud terms stand beside its record
    (the same on 17 calls); the other five have no record beside them. Never counted.
    One seeded-audit guard was added to `scripts/vendor_second_reading.py` (`_cells`,
    `supplement_vendors`, `in_draw_pool`) and a caveat line to `scripts/build_index_vendor.py`.

  - **2026-12-19** — stale figures in `SKILL.md` and `README.md` brought up to the index; no
    data moved. The SLA detail passage said four positions, 43 vendors and "under 40%": it is
    six positions, 47 vendors and 43% (47 of 109), and the enterprise slice now reports.
    Self-serve vendors 39 to 40. The DPA terms are named as conditional positions. The
    README's status row for vendors' DPAs and SLAs is rewritten to what is read and what is
    open after the two re-checks.

  - **2026-12-19** — DPA re-check: 9 more vendors' DPAs read; no position added and no gate
    changed. 18 records offered a DPA (or might) and carried no reading of it, so their five
    DPA terms were `unclear`, and 11 were `unclear` on breach notification for the same
    reason. Each DPA was looked for again; every vendor, what was looked at and the outcome
    are in `data/vendor-dpa-recheck.yaml`. Rules were committed before any document was
    fetched (`scripts/vendor_dpa_recheck.py init | prepare | collect | apply | show`): two
    readers of different models working apart, under the unchanged
    `references/vendor-dpa-terms-rubric.md` and the protocol's two breach-notification rows; a
    call is written only where both agree; breach notification moves only from `unclear`.
    **Obtained and read (10):** Salesforce, Workday, Braze, CrowdStrike, Adobe, Zuora,
    Cerebras, Cognition, Brevo (Appendix 3 of its terms page) and Scribe. No quote failed its
    check. The readers agreed on 59 of 60 status calls; they differed on Cognition's audit
    reports (recorded `unclear`) and on Cerebras's notice period (a number that appears only
    as a setting of the standard contractual clauses: not recorded). **Scribe is read and not
    applied:** the DPA found belongs to its Master Services Agreement, and the record is its
    self-serve terms, which do not name it (a rule added while the documents were being read,
    before any reading was collected). **Not obtained (8):** Automattic (not published), Zoom
    and Tresorit (the document sits behind further hosts or a script), Meta and xAI (the page
    refused the request), DeepL (a trust centre with access on request), Intric and AI21 (no
    DPA linked). **Figures (all vendors):** subprocessor notice 72 of 73 to 81 of 82;
    objection 73 of 74 to 82 of 83; deletion at exit 72 of 72 to 81 of 81; customer audit
    right 59 of 72 to 67 of 81 (82.7%); audit reports 57 of 71 to 63 of 79 (79.7%); breach
    notification 81 of 99 to 85 of 103 (82.5%; Salesforce, Braze, Cognition and Cerebras from
    `unclear` to `present`). Periods: subprocessor notice 55 to 61 parsed (median 30 days);
    deletion 24 to 28 (median 30 to 45 days, still under the gate of 30); breach deadline 35
    to 36 (Cerebras, 72 hours; 72 hours is now the most frequent value, 17 against 16 for 48).
    Enterprise DPA terms rest on 40 to 43 vendors, up from 34 to 37. The 9 new blocks are
    marked `recheck` and stay out of the seeded DPA draw of 2026-12-05, so the reader audit is
    unchanged; each DPA position's caveat now says that 9 records lie outside it. Every moved
    call is listed on its record under `refreshed`. Limits: two model readings that agree
    are not an accuracy figure; the texts are not in the repository (address, source, length
    and SHA-256 are); `data/vendor-text-manifest.yaml` is not updated for these documents,
    as with the SLA re-check; Cerebras's and Scribe's addresses were guessed, not linked.

  - **2026-12-19** — two caveats of the indemnity and acceptance reading addressed; no
    figure moved. (1) Targeted re-read: the 30 random second readings could say little about
    the rare terms, so every exhibit in which the first reader found an own limit, the general
    cap, a basket or an acceptance procedure (91 exhibits not already read twice) was read
    again blind by a reader of a different model, under a rule committed before any was read
    (`prepare-targeted`, `collect-targeted`; a term confirmed in under 75% of the first
    reader's finds is withheld). The second reader found the term too in: own limit 28 of 29
    (96.6%, Wilson 82.8-99.4); under the general cap 21 of 22 (95.5%, 78.2-99.2); basket 2 of
    2; acceptance procedure 64 of 65 (98.5%, 91.8-99.7); deemed acceptance 45 of 45
    (92.1-100); exit after repeated failure 22 of 27 (81.5%, 63.3-91.8, the weakest call).
    Deemed-acceptance days: the same number in 10 of the 10 where both gave one. Nothing
    withheld. These exhibits were chosen by the first reading, so this tests "present" calls
    only and is reported in `targeted_re_read` of the audit and in each caveat, apart from
    the random 90% gate. (2) Retrieval: when an alias or description accounts for the whole
    term, positions reached only through a shorter alias inside it drop out. Of 838 test
    queries (every alias plus 12 others) 135 return fewer positions, none returns a new one
    and none is emptied: "indemnity cap" 8 -> 2, "indemnity basket" 7 -> 1, "sla uptime"
    5 -> 2, "standstill period" 2 -> 1 (the magnitude), "indemnity escrow" 10 -> 1. One
    narrowing was a loss and is put back by alias: "security audit rights" again reaches
    the vendor DPA audit right as well as the signed one. Not
    fixed, as the data cannot: the deemed-acceptance day count stays INSUFFICIENT (most
    periods are defined elsewhere or redacted) and cap and basket amounts stay a known gap.

  - **2026-12-19** — indemnity terms and acceptance in the signed agreements: 290 -> 302
    positions, 13 -> 14 corpora; no existing figure moved. Each of the 275 services and
    technology relationships (295 exhibits) was read again under
    `references/ex10-indemnity-acceptance-rubric.md`, fixed and committed before reading, by
    `scripts/build_index_ex10_indemnity.py` (corpus `edgar-ex10-indemnity-acceptance-2022`);
    the steps and gate are those of the payment reading. Every quote was found verbatim (0
    not found, 0 numbers dropped). Second readers of a different model re-read 30 exhibits
    blind: 100% agreement on nine terms, 97% (28 of 29) on control of the defence and on
    consent to settle; nothing was withheld. Figures (share, Wilson 95%):
    an indemnity by either party 95.3% of 274 (92.1-97.2). Of the 261 with one: its own
    limit 11.1% (7.9-15.5); expressly under the general cap 8.4% (5.6-12.4); a basket or
    deductible 0.8% (2 agreements). Of 258: notice of claims 62.8% (56.8-68.5); relief only
    where late notice prejudices 27.1% (22.1-32.9); indemnitor controls the defence 59.3%
    (53.2-65.1); consent needed to settle 47.3% (41.3-53.4). An acceptance procedure 24.4%
    of 266 (19.7-29.9; 9 relationships send it to an unfiled document and are left out). Of
    the 65 with one: deemed acceptance 69.2% (57.2-79.1); an exit after repeated failure
    41.5% (30.4-53.7). Deemed-acceptance days: 18 parsed of 45 (median 12.5, most often 5
    and 30) - below the gate of 30, so INSUFFICIENT. Limits: the own-limit, general-cap and
    basket terms were found by both readers in at most one doubly-read exhibit, so their
    agreement is agreement on absence; deemed acceptance and the failure exit were compared
    in 6. Known gaps 20 -> 19: `acceptance` closed; `indemnity-cap` narrowed to
    `indemnity-cap-amount` (the sizes are not summarised). Aliases, a workbench issue
    (Acceptance of deliverables) and tests added; `rebuild_check.py` rebuilds the corpus.

  - **2026-12-19** — Workbench reorganised around what a negotiator comes to do; no figure,
    position or gate moved, and the page still takes every figure from `build_query_payload`.
    The tab strip of corpus lenses is replaced by four sections (Overview, Provisions,
    Counterparties, Signed deals) and one search box that finds provisions (with their gated
    figure), issues, vendors and signed agreements, names a known gap, and remembers what was
    opened last. The overview is an atlas of the issues: each dot one provision in its own
    source, placed by prevalence, nothing averaged; under it, the pairs of sources whose band
    differs on the same concept. The map groups by issue (still one source at a time inside
    an issue) or by source, folds, filters by deal type and kind of question, and adds a row
    to the deal sheet in one press. A provision page now gives the figure first and its
    cautions directly beneath it, and shows the same point in other sources as aligned rows
    on one scale in place of a list of links; magnitudes show their focal values as ticks on
    the axis. New views over data the page already carried: a sortable vendor table, two to
    four vendors' paper side by side, a deal sheet built from one vendor's paper, the `moves`
    view of signed text beside opening paper, and an issues list pasted one per line and
    matched through the same search. Keyboard: `/`, `J`/`K`, `A`, `S`, `G`, `D`, `H`, `?`; a
    light/dark switch. Fixed: links from a known-gap note to its nearest positions led to the
    overview. Stored deal sheets load unchanged. The browser smoke test now also opens the
    vendor table and comparison, the moves view, the intake and the map.
    Later the same day: `J`/`K` and the page-foot links walk every provision in view once,
    folded groups included (they had stopped at the end of the open group); the footer and
    the README say what the page keeps in the browser besides deal sheets, with a link that
    forgets the pages opened; the issues list ticks a line only when it names a provision or
    an alias, offers a looser match unticked, and shows each source that measures the point
    as a choice, led by the deal type the user sets. A second browser test drives search, the
    keys, the three ways onto the deal sheet, the issues-list defaults and the forgetting.

  - **2026-12-19** — SLA rule changed (owner's decision): an uptime number counts however the
    undertaking is framed, and the framing and the remedy are recorded apart. Until now
    `sla_commitment` answered three questions at once (is a number stated, is it more than an
    efforts promise, does a credit back it), and an efforts-framed number with no credit was
    `absent`. An efforts obligation is still an obligation the customer can enforce, so the
    number now counts, and two details say what kind of undertaking it is: `sla_obligation`
    (`firm` | `efforts`) and `sla_remedy` (`credit` | `termination` | `credit-and-termination`
    | `none`), with two positions, `vendor-sla-obligation` and `vendor-sla-remedy` (290 to 292
    positions). The whole corpus was read again for it under
    `references/vendor-sla-obligation-rubric.md` (`scripts/vendor_sla_rescore.py prepare |
    collect | apply | show`; `data/vendor-sla-rescore.yaml`): the SLA text of 45 of the 46
    records with an SLA or an SLA document found, and for the other records every passage
    with a percentage of 90 or more near availability wording (4 vendors had one; 63 had
    none). Two readers of different models, apart; they agreed on the number for 49 of 49
    vendors, the framing for 44 of 45, the credit for 43 of 45; a third reader settled six
    vendors. No quote failed its check. **Moved to present:** New Relic (99.8%, efforts,
    termination right, no credit), DeepL (97%, efforts, no remedy), Brevo (99.8%, efforts, no
    remedy). `vendor-sla-commitment` all: 44 of 109 to 47 of 109 (43.1%); enterprise 29 of 46
    to 31 of 46 (67.4%); self-serve 14 to 15 of 39; AI providers 11 to 12 of 42. **A gate
    cleared:** the enterprise slice of the positions asked only of vendors with an SLA went
    from n=29 to n=31 and now states a rate. **Framing** (of 45 settled): 23 firm, 22
    efforts; enterprise 18 firm, 13 efforts. **Remedy** (of 44): 35 credit, 4 credit and
    termination, 1 termination only, 4 none (Asana, Brevo, DeepL, Sourcegraph). **Other
    effects:** Zuora's `sla_termination_right` corrected to absent (it attaches to support
    response times). Listed and not changed: Fastly (both readers found credit bands and a
    termination option but no stated level), Oracle (99.9% stated, 99.99% in the multi-domain
    credit table), Intric (sole remedy). OVHcloud's SLA could not be fetched, Fastly's and
    Workday's readings did not settle: their details are `unclear`. Soft spots: a refund of
    prepaid fees on termination was counted as a credit by two of three readers (Datadog,
    LaunchDarkly, ZoomInfo); the screen for unread numbers is a pattern and misses a figure
    written in words; agreement between model readers is not an accuracy figure, and the
    second-reading accuracy of `sla_commitment` was measured under the earlier rule.

  - **2026-12-19** — SLA re-check: two vendors gain an SLA, one moves from absent to unclear,
    twenty stand. The question was whether a vendor scored without an SLA publishes one on a
    page the first reading did not have. The legal indexes of the 18 enterprise records with
    `sla_commitment: absent` and the 5 with `unclear` were searched; every vendor, what was
    looked at and the outcome are in `data/vendor-sla-recheck.yaml`. Three documents were
    found and read by two readers working apart under the unchanged
    `references/vendor-sla-supplement-rubric.md` (`scripts/vendor_sla_recheck.py prepare |
    collect | apply | show`); a record changes only where the two agree. **Cohere**: unclear to
    present (its SLO page is drawn by script and was empty when first fetched): 99.5%,
    credits to 30%, credits the sole remedy, all paid. **Sourcegraph**: unclear to present:
    99.5% on the Business and Enterprise plans, no credit stated. **New Relic**: the readers
    split (99.8% under "commercially reasonable efforts", a termination right, no credit; the
    convention names a credit), so it stays absent, the same convention question as DeepL.
    **Zendesk**: absent to unclear; a help article describes a 99.9% guarantee for Premier
    Support, and the SLA itself is not published. Databricks and DocuSign publish SLAs for
    side products only and stay absent under the core-service rule. OpenAI could not be
    reached and is not re-verified. The hypothesis that many enterprise
    absents were misses is not borne out: no enterprise absent became present.
    `vendor-sla-commitment` all: 42 of 108 to 44 of 109 (unclear 5 to 4); enterprise 28 of
    46 to 29 of 46 (Cohere in, Zendesk out to unclear); self-serve 13 of 38 to 14 of 39; AI
    providers 9 of 40 to 11 of 42. Six SLA positions moved; no gate changed.
    The 48 self-serve and prosumer absents were not re-checked. No accuracy figure is
    claimed for these readings.

  - **2026-12-19** — G-Cloud 15 supplier terms of vendors already in the corpus, as named
    cases; no figure, position or gate moved. Of the 113 vendors, ten are themselves G-Cloud 15
    suppliers with a readable terms PDF (Zendesk, Zoom, Anthropic, Amazon Web Services,
    Databricks, Workday, Microsoft, Google Cloud, Oracle, Synthesia); the rest are sold there
    through resellers or not at all, three name matches were namesakes, and Figma lists a
    service with no terms. Each PDF is pinned by URL and SHA-256
    (`data/vendor-gcloud-manifest.yaml`), was read once under
    `references/vendor-second-reading-rubric.md`, and is set field by field beside the
    vendor's record (`data/vendor-gcloud-readings.yaml`; `scripts/vendor_gcloud.py
    fetch | prepare | collect | show`). No quote failed its check. 136 calls the same as the
    record, 13 that differ with a quote or value behind them, 9 that answer a field the record
    leaves unclear or unread, 22 not found in the document read. Supplier terms are often an overlay on general terms brought in
    by link (Amazon Web Services, Anthropic, Oracle), so a term not found here is recorded as
    "not in this document" and never as a move. Among the differences: Databricks commits to
    99.9% uptime with credits to 25% here and has no SLA in its public agreement; Anthropic
    and Synthesia carry a higher ceiling for named claims; Workday states a renewal price
    formula and reads as opt-out on model training. Ten vendors cannot lift the SLA slices
    past their gate, and these are UK public-sector terms under a call-off contract that
    overrides them, so they stay out of every denominator. Not yet shown by `vendor NAME` or
    the workbench.

  - **2026-12-19** — governing law in deal NDAs: 289 -> 290 positions; no existing figure moved.
    `edgar-nda-governing-law` (categorical) is built by `build_index_nda_edgar.py` from the
    governing law already read for the 143 deal NDAs, and only while the reader's governing law
    passes its check against Kleister-NDA's labels (59/60, below). Delaware 99/143, New York
    21, California 6, Massachusetts 5, England and Wales 3; none named more than one law or
    none. Joined to the `governing-law` concept beside the CUAD and vendor lenses; alias
    "nda governing law". The term positions are unchanged and still unchecked.

  - **2026-12-19** — the NDA reader checked against Kleister-NDA; no figure, caveat or position
    moved. Kleister-NDA (Stanislawek et al., ICDAR 2021; `applicaai/kleister-nda` at commit
    `c2c7bf0`) is 540 EDGAR NDAs with human labels for party, jurisdiction, effective date and
    term: the only human labels found for fields ContractNLI does not carry. Sixty of its
    labelled documents (30 with a term, 30 without, seed 20261219) were read blind under
    `references/nda-reading-rubric.md`, unchanged, by `scripts/check_nda_reader_kleister.py`
    (`prepare | collect | score`), with the pass rule of 90% set beforehand. Governing law
    59/60 (98%, interval 91%-100%) and agreement year 41/41 pass. Term stated 50/60 (83%) and
    term length 22/28 (79%) do not, and the check cannot settle them: Kleister-NDA labels the
    length of the contract, the rubric the end of the confidentiality obligations with any
    survival period added, and in all six length disagreements the reader's quote states the
    period it recorded. So `edgar-nda-term-stated` and `edgar-nda-term-magnitude` keep their
    "NOT checked against expert labels" caveat. Governing law in deal NDAs is read for all 143
    agreements and now has a passing check, but is not yet a position. Kleister-NDA's
    repository states no licence: neither its text nor its labels are bundled
    (`data/nda-kleister-readings.yaml` holds file names, the reader's values and match flags;
    `data/nda-kleister-audit.json` the rates), and `collect` needs a checkout. Also found
    reachable and not yet harvested: the UK Digital Marketplace's G-Cloud 15 catalogue
    (46,912 services, 11,894 in the SaaS lot, each with a terms PDF).

  - **2026-12-19** — payment terms in signed agreements: 279 -> 289 positions, 12 -> 13
    corpora, 23 -> 20 known gaps; no existing figure moved. Every exhibit of the 275 EX-10
    relationships (295 exhibits) was read again under `references/ex10-payment-rubric.md`,
    fixed before reading, by `scripts/build_index_ex10_payment.py` (corpus
    `edgar-ex10-payment-2022`); the steps and gate are those of the clause reading, whose
    `prepare` and `collect` now take the seed, rubric and output as arguments. First readings
    all by claude-opus, thirty blind second readings all by claude-sonnet. Second-reader
    agreement: payment period 28/29, late interest 29/29, withholding disputed amounts 29/30,
    suspension for non-payment 28/30, taxes on the customer 29/29, withholding gross-up 27/29
    (both readers found it in only 3), fee increase 28/28, index link 11/11, days 14/14,
    yearly rate 4/4 (too few to test). Nothing withheld; no quote failed its check. Figures
    (all relationships): a payment period counted from the invoice 224/266 (84%), median 30
    days (p25 to p75 all 30; 45 and 60 days in 14 and 10 of 156); late-payment interest
    141/273 (52%), median 18% a year (12% to 18%; a stated rate in 65 of the 141); customer may
    withhold disputed amounts 133/275 (48%); suspension for non-payment 112/275 (41%); taxes on the customer 161/274
    (59%); withholding gross-up 33/274 (12%); a stated fee-increase mechanism 91/267 (34%),
    index-linked in 24 of those 91 (26%). Nine relationships send the payment period to a
    document not on file and are left out of it. The known gaps `payment-terms`, `taxes` and
    `price-indexation` are deleted and their phrases are aliases of the new positions.
    One first reading was corrected on review and is listed under `corrections` in the readings
    and the audit: a late-interest clause stating "1.5%" with no period had been recorded as 1.5%
    a year; the rubric records a rate only where its period is stated, so the rate is left out
    (interest is still counted as charged).
    `review_contract.py` does not yet read a contract under this rubric. Stale figures in the
    README and SKILL corrected against the index: 40 self-serve and 24 prosumer vendor
    records (not 39 and 25), 44 pinned and 38 verified archive records (not 50 and 44), 20
    known gaps.

  - **2026-12-13** — four hardening fixes from a security and quality audit, and a lint step;
    no figure moved. (1) `vendor_second_reading.py` fetched vendor pages with `curl -L` and no
    limit on where a redirect led; curl is now held to https at every hop, ten redirects and
    50 MB, and `pdftotext` on a fetched PDF has a two-minute limit. (2)
    `fetch_raw_corpora.py --report` unpacked archives that were unpinned or did not match their
    pin; it now reports their size and hash and unpacks nothing from them, and any archive that
    would unpack to more than 2 GB is refused. (3) The workbench threw on an address with a
    malformed `%` escape and showed nothing; it now opens the map. (4) `build_workbench.py`
    validates the index before building and refuses one that fails with the validator's
    reasons, where a malformed user index used to end in a traceback. CI runs `ruff` for
    syntax errors, undefined names and unused imports (`ruff.toml`); the tree was already
    clean. Tests hold each fix.

- **v0.31.0** (2026-12-09) — the first tagged public release: everything since v0.30.0, 234 ->
  279 positions across 12 corpora. Single-contract review (`review_contract.py`); private-target
  deal terms (`edgar-private-deals-2022`); signed-agreement clauses, residuals and data terms;
  every vendor record verified against its text, the oldest re-harvested; the licence
  (`AGPL-3.0-only`); the repository and skill renamed `market-position-lookup`; the
  not-legal-advice line in every output. Each change, newest first, as it was recorded:

  - **2026-12-09** — two audit fixes; no figure moved. (1) `review_contract.py`
    refused a .docx that declares XML entities by searching its bytes for `<!DOCTYPE`, which a
    part encoded as UTF-16 passed, entities expanded. The parser now refuses the declaration
    itself, in any encoding, and a malformed part ends in a plain message; a test holds both
    encodings to it. (2) The rebuild recipe in `SKILL.md` spliced four EDGAR corpora and expected
    251 positions across 10 corpora. It now names all six, as `rebuild_check.py` runs them
    (adding the clause reading and the private deals), and expects 279 across 12.
  - **2026-12-09** — the not-legal-advice line now travels with every output
    format. `query_market.py --json` payloads (every command, gated or not) carry a
    `disclaimer` field; `brief --md` ends with it in italics; `--md` on any other command, which
    prints text, no longer drops the text line. `annotate_playbook.py apply` writes a
    `disclaimer` key (the engine's line) into each `market:` block and into
    `market-writeback-report.json`, and the write-back guide tells the redliners to state it
    once in any deliverable that cites a block; the redliner skills live outside this repository
    and carry it only once they follow that rule. A test holds every format to it.
    No figure moved.
  - **2026-12-09** — the public repository is `wnallen/market-position-lookup`, and
    the project takes the skill's name throughout: the README, `LICENSE`, `NOTICE`, the file
    headers, the workbench footer and the corpus fetcher's user agent no longer say
    `market-lookup`. The README's clone command and the workbench's source link point to the
    public repository. No figure moved.
  - **2026-12-08** — individuals' names removed from the reading files; no figure
    moved and the index is byte-for-byte the same. Sixteen people named in public filings (as a
    party in 12 records, inside a quote or note in 3) are now `an individual (name withheld)`;
    the two quotes that named one were shortened to a verbatim span without the name. The
    reading, terms and NDA rubrics say to record an individual party that way. The filing's
    accession number and URL still identify each document.
  - **2026-12-08** — single-contract review: where, in what words, and what is next.
    No figure, gate or off-market line moved; still before any real contract was reviewed.
    (1) A finding says where. Each verified quote and each screened line carries the clause it
    sits in (the nearest numbered heading above it, with its top-level title), the page of a
    PDF, and the line of the extracted text. A .docx keeps automatic clause numbers out of its
    text, so `prepare` rebuilds them from `numbering.xml` and `styles.xml` (decimal, letter and
    roman formats, style-linked headings, restarts) and writes them into `docs/contract.txt`;
    the output says how many, and to check a number against the document before citing it.
    Not handled: `numStyleLink` lists, legal-style overrides, numbers inside text boxes.
    (2) Plain words. The printed report says "says so / says the opposite / silent" for
    ContractNLI's labels, spells out the reading's type, names the slice and how the figure was
    measured, and prints the index's position ids only under `--ids`. `--json` is unchanged
    apart from the added `clause` and `page` keys. (3) Driving the readings. `prepare` writes one
    self-contained brief per rubric (`prompts/<key>.md`, absolute paths) to hand to a reader as
    it stands, and the new `status` command lists what is read, what is stale and the next
    step. The script still reads nothing itself. `prepare` records the text's SHA-256 and
    refuses to put another text into a run folder that holds readings; `review` warns of a
    reading written before the text and of a text changed since `prepare`. 32 tests.
  - **2026-12-08** — single-contract review, delivery; no figure, gate or off-market
    line moved. Four changes to `scripts/review_contract.py`, made before any real contract was
    reviewed. (1) `--md` now carries every caveat the text output carries (the keyword screen of
    each absence, the "no quote behind it" check, notes, another lens's reading, unread rubrics,
    dropped numbers, and why each term was not assessed); it printed none of them before. It is
    lists, not a four-column table. (2) `--brief`, for text and markdown: off-market findings in
    full, the sections that flag nothing as counts that name any term which would otherwise be
    flagged, and the not-assessed section whole. (3) The type rubric comes first. `READ.md` and
    `prepare` say to read the first rubric and run `review` before the rest, so a document
    outside the lenses is refused (exit 3) on one reading, not five; and `review` now compares
    nothing (exit 2, `TYPE_NOT_READ`) while that rubric is unread, where before it skipped the
    lens check silently and read technology-only terms as if the agreement were one. `--force`
    compares anyway and says so. (4) `--nda-lens` has no fixed default: an NDA in which a
    verified standstill is found is read against the deal NDAs, any other against ContractNLI,
    and the LENS line says which and why. The rubric's `deal-nda` type does not decide it: it
    means any NDA between companies. `SKILL.md` Step 2g says to deliver `--md --brief` first.
    26 tests in `tests/test_review.py`.
  - **2026-12-08** — single-contract review; no figure moved, still 279 positions.
    `scripts/review_contract.py` reads ONE uploaded services or technology agreement, or one
    confidentiality agreement, against the index. `prepare` turns a .docx, .pdf, .txt or .html
    into text (a tracked-changes .docx reads as if every change were accepted; a scan is
    refused) and names the rubrics: the five `ex10-*` rubrics for an agreement, the two `nda-*`
    rubrics for an NDA, unchanged. `review` puts each reading through the `reading_of` of the
    builder whose rubric it was read under, so a "present" whose quote is not verbatim in the
    text is compared with nothing and a number not in its quote is dropped; figures come from
    `build_query_payload`, so the n<30 gate holds. Off-market means: present and the whole 95%
    interval under 25%; absent and the whole interval at or above 60%; a number outside p25 to
    p75; a form under 15% by the whole interval. Terms on which the reader failed its
    calibration (seven CUAD categories, nine ContractNLI statements) are set beside the
    expert-annotated figure and never flagged. Liability, indemnity, service-level and data
    terms are measured on technology agreements only and are context for other services; the
    deal-NDA figures are context unless `--nda-lens m-and-a`. Each "unusual to lack" carries a
    keyword screen of the text, because an absence has no quote behind it. A document the
    reading puts outside the lenses exits 3 with no figure; a run folder under `data/` is
    refused. Checked end to end on a synthetic agreement and a synthetic NDA read blind by
    model readers given only the run folder and the rubrics: every quote was found verbatim
    (`tests/fixtures/review`, 21 tests). No real contract has been reviewed yet, and nothing
    measures how often a single reading is wrong beyond the calibration rates already published
    for each rubric. `SKILL.md` gains Step 2g and its description now covers the review.
  - **2026-12-08** — licence. No figure, gate, stratum or position changed. The
    original work (code, skill definition, documentation, rubrics, curated maps, selection and
    arrangement of the data files) is now licensed under the GNU Affero General Public License,
    version 3 only (`AGPL-3.0-only`), in place of all rights reserved. `LICENSE` carries the
    grant, the unchanged statement that no rights are claimed in third-party content (which the
    AGPL does not cover and which stays under its owners' terms), and the full licence text.
    `NOTICE`, the README's licence section and `CONTRIBUTING.md` say the same; scripts, tests
    and the workbench page carry an SPDX line; `SKILL.md` gains a `license` field. Outside pull
    requests are still not merged here.
  - **2026-12-07** — signed-agreement clauses and residuals: 261 -> 279 positions,
    nothing else moved. (1) The 275 `edgar-ex10-*` relationships (295 exhibits) were read a third
    time under `references/ex10-clauses-rubric.md`; 17 positions in a new corpus,
    `edgar-ex10-clauses-2022`. No expert label exists for any of these terms: 30 exhibits drawn
    at random (seed 20261207) were read again blind by a reader of a different model, and every
    field passed the 90% rule (termination for breach and insolvency, assignment on merger and
    the three insurance types 100%; assignment to affiliate, limitation period, escalation, key
    personnel 96.7%; mediation 7/7; cure days 24/24). Present in, of 275: termination for breach
    260 (94.5%, 91.2-96.7%), for insolvency 183 (66.5%), dispute escalation 105 (38.2%), CGL
    insurance 83 (30.2%), E&O 43 (15.6%), cyber 29 (10.5%), key personnel 30 (10.9%), limitation
    period 25 (9.1%), residuals 10 (3.6%; technology 9/155). Conditional: assignment to an
    affiliate 146/256 and on a merger 156/256 of the agreements that restrict assignment;
    mediation 34/105 of those with an escalation step. Magnitudes: cure period median 30 days
    (30 in 137 of 196), limitation period median 12 months (IQR 12-24, n=17), CGL limit $1M
    (n=40), E&O $3M (n=25), cyber $5M (n=16). Only cure days had enough exhibits read twice to
    test the number (5 or more); the months and the three insurance limits agreed on every pair
    read twice (2, 4, 3, 2) but are untested, and their caveats say so. Every quote was found
    verbatim; two limitation-period months were dropped for not appearing in their quote.
    (2) The 143 deal NDAs were read again for residuals alone (`references/nda-residuals-rubric.md`),
    which ContractNLI does not label: `edgar-nda-residuals`, permits 6 (4.2%, 1.9-8.9%), excludes
    1. The second reader agreed on 30 of 30, but both found the term in only one of them, so the
    agreement is mostly agreed silence; the caveat says so. Known gaps 29 -> 23: termination for
    cause, limitation period, dispute escalation, insurance type, residuals and assignment
    exceptions are removed; subcontracting-personnel is narrowed to the terms of subcontracting
    (flow-down, liability for subcontractors). Three descriptions were worded so that the gap
    phrases "invoice dispute" and "privacy" still reach their gaps. New aliases for every
    position; the workbench lists them under termination, disputes, assignment, indemnity,
    confidentiality and service levels.
  - **2026-12-07** — private-target deal terms: 10 `edgar-pd-*` positions in a new
    corpus, `edgar-private-deals-2022`, model-read from a random sample.
    150 of the 975 equity and asset purchase agreements were drawn at random (the 36 of the
    pattern-reader check below, then 114 more) and each read whole under
    `references/private-deal-reading-rubric.md`; 139 are purchase agreements and indexed (82
    equity, 57 asset). 697 quotes verbatim in the filed text; one is not (a page number breaks
    it), so that survival answer is not counted. Present in: earn-out 51/139 (37%), any escrow
    or holdback 65 (47%), indemnity escrow 46 (33%), R&W insurance 50 (36%), working-capital
    adjustment 81 (58%), seller non-compete 71 (51%), indemnity basket 79 (57%), indemnity cap
    90 (65%); representations survive closing in 90 of 135 (67%); general survival period
    median 15 months (n=82; 12 months in 34, 18 in 22, 24 in 14). No expert labels exist for
    private deals: a second model reader re-read 15 and agreed on 13 to 15 of 15 per question,
    and on all 9 survival periods both stated. First readings by model: 135 by one, 15 by
    another after a usage limit stopped the run; each reading records its model and the
    rubric and quote check did not change. `ma-private-deal-points` is replaced by
    `ma-private-deal-sizes` (the sizes of earn-outs, escrows, caps and baskets, the RWI
    retention and fundamental-rep survival stay unmeasured); the `indemnity-cap` gap now
    points to the seller-indemnity positions. Workbench topic `private-deals`; aliases added.
  - **2026-12-06** — private-target purchase agreements harvested; two pattern
    readers tried and neither used. No figure, gate or position changed.
    *Harvest.* `harvest_edgar.py private` lists `EX-2` exhibits of 8-K filings found by the name
    of a purchase agreement (stock, share, equity, membership interest, unit, asset) with
    "Closing Date", 2022-01-01 to 2026-11-30: 1,601 listed, 1,454 unique, of which 539 equity
    and 436 asset purchase agreements by title (`data/edgar-private-manifest.yaml`). Private
    targets bought by merger, agreements filed as `EX-10`, and "securities purchase" and
    "purchase and sale" agreements are outside the frame.
    *Reader check.* `scripts/private_deal_reader.py` (patterns) was tuned on half of the 975 and
    checked on 36 drawn at random from the other half, each read in full by a model reader
    under `references/private-deal-reading-rubric.md` without sight of the patterns (179
    quotes, all verbatim in the filed text). Agreement: R&W insurance 35/36, earn-out 34/36,
    indemnity escrow 33/36, working-capital adjustment 31/36, any escrow or holdback 30/36,
    seller non-compete 27/36, indemnity basket 27/36, indemnity cap 19/36, survival 9/36. Only
    R&W insurance reaches the 95% rule, on a sample too small to carry it. The pattern reader
    is kept as a record and feeds nothing; the readings are in
    `data/private-deal-calibration-readings.yaml`. (`ma-private-deal-points` stayed a known gap
    until the sample was model-read: see the 2026-12-07 entry.)
    *Merger fee size.* `scripts/merger_fee_reader.py` is an unchecked draft run once over the
    612 merger agreements: it finds a target termination fee in 487, a reverse-fee term in 299,
    go-shop wording in 73, and an equity value (cash price times shares outstanding) in 134.
    The equity value is wrong often enough (share classes, authorised counts) that no fee share
    is reported. `ma-fee-size` stays a known gap.
  - **2026-12-06** — every vendor record now verified against its text. No
    figure, gate or position changed.
    Adobe, Cisco and Zuora publish their main terms as PDFs, and their hosts turn away a client
    that names itself a browser but is not one; the same addresses are served to curl under its
    own name. The Gemini API terms (`ai.google.dev`, now redirecting to
    `aistudio.google.com/docs/terms`) answer a browser-named client with an empty application
    shell and curl with the document. `vendor_second_reading.py texts` now asks again under
    curl's own name when the first answer has fewer than 400 words. All verify in full: Adobe
    10/10 quotes, Cisco 13/13, Zuora 12/12, Google (Gemini API) 14/14 (the Additional Terms
    are still the March 23, 2026 version the record was read from). Supabase's terms and DPA,
    which came back empty on 2026-12-03, were fetched again and verify too (21/21).
    `data/vendor-text-manifest.yaml`: 113 of 113 records verified (was 108),
    1,273 of 1,275 quotes. The `absent` calls on the five have not been
    keyword-screened.
    *Not obtained.* xAI's site answers 403 to a plain client; its record remains verified
    against its pinned archive snapshot, as does Windsurf's (whose `codeium.com` address now
    redirects to `windsurf.com`; the live page was not compared).
  - **2026-12-05** — the vendor corpus checked further and read deeper; the rebuild
    proved in CI. 234 -> 244 positions; no gate changed.
    *Rebuild from source.* `scripts/rebuild_check.py` runs the whole recipe in a scratch copy and
    compares every corpus block, position and audit file with what is shipped; it runs in the
    test workflow on committed inputs. A second workflow (`from-source`, weekly and on any change
    to the index or a builder) fetches ContractNLI, CUAD and MAUD at the commits and SHA-256
    pinned in `data/raw-corpora.yaml` and rebuilds those corpora from the raw files. Its first
    run found one difference: `cuad-non-compete` shipped two exemplars where the builder selects
    three (one naming a person had been removed by hand without its replacement); the third is
    now in the index. No figure differed. LEDGAR (1.4 GB) is not fetched in CI and is rebuilt
    from source only when its file is supplied.
    *SLA details and the breach deadline, second-read.* Six vendor fields had too few compared
    calls in the 36-vendor sample to be scored. 33 further vendors carrying them were read a
    second time, blind, for those fields alone (7 could not be: their pages were not fetchable).
    All six now pass: uptime 35 of 35 compared calls agreed, maximum credit 27 of 27, sole remedy
    35 of 35, plan scope 33 of 34, termination right 35 of 35, breach deadline 27 of 27. One
    record corrected (Vercel's SLA is plan-gated).
    *Split calls read a third time.* Four of the five calls on which the adjudicators had split
    were settled two-to-one and the records follow: Weights & Biases gives the customer
    termination for convenience and does not address training; Confluent may amend unilaterally;
    Intric trains only on opt-in. They still count as unresolved in the accuracy. xAI's segment
    is open (its terms could not be fetched again).
    *DPAs read for their terms.* 69 vendors' published DPAs were read under a fixed rubric
    (`references/vendor-dpa-terms-rubric.md`) for five terms and two periods; 36, drawn by seed,
    were read a second time by a different model, and the three calls that differed went to two
    adjudicators (two corrections; one split). New positions, each conditional on a DPA that was
    read: advance notice of a new subprocessor 66 of 67 (median 30 days where stated, n=51);
    right to object 67 of 68; deletion or return at exit 66 of 66; a customer audit right 56 of
    66; third-party audit reports or certifications made available 52 of 65. The deletion
    deadline (21 stated) is below the n-gate and its reader check has too few compared calls: it
    is shipped without a headline figure and marked not checked. The known gaps for
    subprocessors, data deletion and security audits are narrowed to what is still unread
    (subprocessor lists and flow-down; export, retrieval and retention; penetration tests and
    questionnaires). Cure periods and termination for cause in the main terms were read the next day (entry below).
  - **Signed technology agreements read for four data terms (2026-12-06).** The 170 exhibits
    behind the 155 technology relationships were read a third time against
    `references/ex10-data-terms-rubric.md` (fixed before reading): consent or notice before
    subcontracting, return or deletion of data at exit, the customer's security audit right,
    and third-party audit reports. No expert label exists, so the gate is 30 exhibits read
    twice by a different model that had not seen the first reading. Passed: subcontracting
    control 54/150 (36%, agreement 28/30), security audit right 59/147 (40%, 27/30), audit
    reports 33/148 (22%, 28/30). Withheld: return or deletion at exit (26/30, below the 90%
    bar) and its deadline; both stay known gaps. Readers: 53 exhibits by claude-fable-5-2 and
    117 by claude-opus (a usage limit forced the switch mid-run); all 30 second readings by
    claude-sonnet. Each reading records its model in
    `data/edgar-ex10-data-terms-readings.yaml`. The subcontracting gap narrows to key
    personnel and flow-down.
    *Return or deletion at exit, reread.* The first attempt disagreed on generic
    confidential-information clauses and on terms sent to a document not in the filing.
    `references/ex10-data-return-rubric.md` fixes both (the clause must name the customer's
    data and bite at or after exit), and all 170 exhibits and the same 30 second readings were
    read again under it, first readings all by claude-opus, second all by claude-sonnet. Passed:
    return or deletion 53/136 (39%, agreement 29/30); the deadline agreed in 5 of 5 pairs but
    only 19 agreements state one, so it reports insufficient evidence. The first attempt
    (26/30) is kept in the audit and not counted. 244 -> 246 positions.

  - **Termination for cause and cure periods in vendors' published terms (2026-12-06).** The main
    terms of 100 vendors (every v2-assessed record with main terms of at least 400 words on
    file) were read against `references/vendor-termination-rubric.md`, fixed before reading.
    36 of them, drawn by seed 20261206, were read again blind by a different model; the readings
    differed on one compared call, which two adjudicators resolved for the first reading. All
    five fields pass. Customer may terminate for material breach 69/97 (71%); notice and cure
    before termination 70/95 (74%), cure period median 30 days (range 7-45, 70 stated); refund
    of prepaid fees on such termination 38/69 (55%, of vendors with the right); vendor may
    terminate without cause 50/98 (51%). First readings by claude-opus, second by
    claude-sonnet, adjudicators claude-sonnet and claude-opus. The known gap narrows to cause
    rights in signed agreements and causes other than material breach. Thirteen vendors'
    main terms could not be read (not fetchable or under 400 words). 246 -> 251 positions.

  - **Seven vendors re-read from the documents they publish now (2026-12-06).** The live terms of
    37signals, Fireworks AI, Meta (Llama API), Mistral AI, Sana and Scribe no longer held the
    quotes their records cite, and Microsoft's DPA and termination fields had been read from a
    navigation page (recorded `unclear`). Each vendor's current documents were read in full
    twice, blind, by different models (`scripts/vendor_reharvest.py`, rules fixed before
    reading; protocol step 7). Of 225 compared calls the readings agreed on 222; two
    adjudicators resolved the other three (two for the first reading, one for the second), none
    unresolved. Every call that moved is listed on its record under `refreshed`. Microsoft's
    base record verified against the real agreement (12 of 12 quotes) and was confirmed, not
    re-read; Sana's DPA and termination fields were kept because those texts are unchanged.
    Notable moves: Mistral now publishes separate commercial terms (segment prosumer ->
    self-serve; cap basis fees-lookback); 37signals no longer publishes an SLA and does not
    auto-renew; Fireworks now has a DPA and commits not to train on customer data; Meta's
    training position is opt-out; Scribe permits training. Five more vendors' main terms were
    read for termination, so: customer may terminate for material breach 71/103 (69%); notice
    and cure 72/101 (71%), median 30 days (range 7-45, 72 stated); refund 39/71 (55%); vendor
    may terminate without cause 54/104 (52%). The seeded second-reading draws are frozen and
    the per-field accuracy figures are unchanged; the seven are reported apart as a census.
    First readings and adjudicator a by claude-opus, second readings and adjudicator b by
    claude-sonnet. 251 positions, none added. Still unread: Windsurf, Google (Gemini API) main
    terms, xAI, Adobe, Cisco main terms, Zuora (redirects to unallowed hosts or refused by the
    site).

  - **Glean, Cursor and Splunk taken through the same re-harvest (2026-12-06, batch 2).** Two
    blind readings each; 98 of 99 compared calls agreed and both adjudicators resolved the
    other for the first reading. Glean's five documents are byte-identical to the texts on
    file, so its base record is confirmed; its DPA and termination fields, never read before,
    are now recorded. Cursor's terms changed and were re-read: arbitration is gone and the
    governing law is Texas. Splunk's base is confirmed and nothing moved; its DPA still
    cannot be fetched (HTTP 403), so its breach-notification call keeps its own read date and
    its DPA terms stay `unclear` (protocol step 6). Termination figures now rest on 107
    vendors' main terms: customer may terminate for material breach 72/105 (69%); notice and
    cure 73/103 (71%), median 30 days (range 7-45, 73 stated); refund 40/72 (56%); vendor may
    terminate without cause 55/106 (52%). Across both batches: 10 vendors, 324 compared calls,
    320 agreed, none unresolved. Per-field accuracy of the seeded audits unchanged. Readers as
    in batch 1. 251 positions.

  - **Splunk's DPA read (2026-12-06, batch 3).** The owner supplied the address of the DPA
    Splunk publishes now ("Splunk Data Protection Agreement", in place of the US-based Dec 2024
    addendum, which returns 403). Under a rule added before it was read, Splunk re-entered the
    re-harvest for the calls batch 2 had kept for want of that document, and nothing else: two
    blind readings of all four documents, 37 of 38 compared calls agreed. Written: breach
    notification now quoted from the new DPA with a 48-hour deadline; subprocessor notice
    (30 days) and objection, deletion at exit and audit reports present; no customer audit
    right. One call outside what this pass may write is left as it was and listed: the record
    says training is opt-in, the second reading said permitted, and both adjudicators found for
    permitted (a Specific Terms clause lets Splunk train on data derived from Enterprise
    Security submissions with no opt-out; the opt-in covers AI Offering data). DPA terms now
    rest on 74 vendors' DPAs: subprocessor notice 72/73, objection 73/74, deletion at exit
    72/72, customer audit right 59/72, audit reports 57/71. Across the three batches: 362
    compared calls, 357 agreed, 5 adjudicated, none unresolved. 251 positions. The owner decided the same day to keep
    the training call at opt-in (the field describes content sent to the AI Offerings); the
    Enterprise Security clause is recorded in the record's notes as the exception.

  - **2026-12-04** — corrections after a data audit. 234 positions, none added or
    removed; no gate changed.
    *Merger agreements counted once per deal.* Five agreements were in the corpus twice, as
    signed and again as amended and restated by the same parties (Hill International, Aditxt,
    Squarespace, Asset Entities, Twin Vee PowerCats). The restated agreement now counts and the
    one it replaces does not: 617 -> 612 agreements, by year 114 / 127 / 124 / 130 / 117. The
    rule is in `scripts/harvest_edgar.py` (an exhibit that opens "Amended and Restated Agreement
    and Plan of Merger" and shares its form with an earlier exhibit of the same filer `restates`
    it) and the manifest records each pair. All fifteen `edgar-ma-*` positions were rebuilt from
    the committed readings; no present-share moved by more than 0.15 points (GAAP carve-out
    97.40% -> 97.54%, announcement 98.70% -> 98.85%). The reader and its MAUD check are unchanged.
    *Vendor notes.* 29 statements in `notes` that a field was unclear, written before the DPA or
    SLA was read, now say "unclear at first reading" and give the field's present value. No field
    changed.
    *Documentation.* README and SKILL.md gave the vendor segments as 41 self-serve and 23
    prosumer (39 and 25 since the second reading's corrections), fourteen vendors with an SLA
    (40; the four SLA detail positions report on `all`), twenty-six SEC-filed signed agreements
    (35), and listed conduct carve-outs from the cap as a known gap (measured since v0.30.0).

    *Workbench navigation.* No figure, gate or address changed; every existing link still opens
    the same page. On a phone the landing page hid the overview, so topics, vendors and signed
    agreements could be reached only by search: the overview now sits above the map there, with
    the reading rules and corpus notes folded. Choosing a lens while a page is open on a phone
    now shows the map (Back returns to the page), and returning to the map restores the place it
    was left at. Topics, Vendors and Signed agreements are in the tab strip on every page, and
    topics have an index page (`#topics`). The lens tabs follow deal context
    (`LENS_ORDER` in `build_workbench.py`) and LEDGAR's lens is labelled "Mixed material
    contracts" (still its own lens: its figures are declared floors). A lens with several
    corpora has "Jump to" chips (`corpus_short` in `data/workbench.yaml`), and the corpus
    heading stays in view while its rows scroll on a phone. A filtered map follows the open
    position into its lens. The page's name clears lens, filter and search. Fixed: the top bar
    was measured before its tabs were drawn, so pinned headings sat 35px too high.
    The deal sheet's Print button is gone (it does nothing inside a hosted viewer; the browser's
    own print still uses the print layout). Right-edge clipping at desktop widths: the tab strip
    drops its counts below 1240px and fades where it still scrolls, cells in the side-by-side
    comparison and the agreement pages wrap instead of running under the edge, and the
    signed-agreements table says when columns are off to the right.
    Fixed: where a host draws its toolbar over the top of the page (the Claude app on an iPad or
    iPhone), the bar moved down to clear it but the content did not, so the top of every page
    sat under the bar. The page now starts below the top inset.

    *Nine stale vendor records re-harvested.* Sourcegraph, Cloudflare, Google Cloud Platform,
    Miro, Linear, Better Stack, Tresorit, Hugging Face and HackerOne were fetched again from the
    vendors' own pages on 2026-12-04 and read again blind under the harvest protocol; 204 of 214
    calls agreed with the record, and each of the ten differences was settled against the text.
    Three calls changed. Sourcegraph `customer_data_training` no-training -> opt-in: its terms
    were rewritten (last modified July 22, 2026) and the no-training sentence is gone. HackerOne
    `customer_tfc` absent -> present (account cancellable at any time, no refund). Google Cloud
    Platform `beta_carveout` unclear -> present, read from the Compute Engine SLA. Seven
    re-read differences were left as first read, with the reason in each record's notes.
    Tresorit's terms are a new version (29/10/2026) with every call and quote unchanged; Google's
    main agreement is the November 18, 2026 version. Customer termination for convenience
    55/107 -> 56/107; beta carve-out 70/105 -> 71/106; training no-training 23 -> 22, opt-in
    9 -> 10. The sixteen records then still STALE were re-harvested in the entry above.
  - **Before publication** — preparation for publication. No figure, gate, stratum or position changed.
    `LICENSE` (all rights reserved; no rights claimed in third-party content), `NOTICE`
    (sources, licences, changes; the LEDGAR MIT text), `SECURITY.md` and `CONTRIBUTING.md`
    added. A not-legal-advice line in `SKILL.md` and at the end of the engine's text output.
    The changelog moved here from the README, which gains install steps. The counterparty
    view flags a vendor record read more than 90 days ago as STALE (`age_days_at_build` and
    `stale_at_build` in `--json`). Two exemplars that named an individual were dropped
    (`cuad-non-compete`, `ledgar-confidentiality`: three exemplars to two each), signature
    blocks were cut from thirteen exhibit titles, and `scripts/personal_data.py` keeps both
    out of future builds. `SKILL.md` no longer assumes the neighbouring skills are installed
    and describes the estate index format itself. Three internal planning documents were
    removed from `references/`. The repository is now `market-lookup`; the skill keeps its
    name, `market-position-lookup`, and so does the tag on playbook blocks it writes.
    Hardening after an audit, again with no figure moved: the engine loads YAML with libyaml's
    safe loader where PyYAML has it (the bundled index in about 0.15 s, from 1.3 s), falling
    back to the pure-Python safe loader; `screen_absent_calls.py` passes each pin through
    `ota_sync.safe_ref` before it reaches git; `edgar_client.py` follows a redirect only to a
    path it would fetch directly and caps a response at 200 MB, compressed or not; the
    standalone workbench carries a content security policy that forbids every network request
    (a `--fragment` build carries none); CI actions are pinned to commits and the job times out
    at 20 minutes; `SKILL.md` Step 0 falls back to the working directory and
    `~/.claude/skills` when the skill is not under `/mnt/skills`; `query_market.py --help`
    describes each command and exit code.

  - **2026-12-04** — the oldest vendor records re-harvested from the vendors' own
    pages. 234 positions, none added or removed; no gate or stratum definition changed; still
    113 vendors (49 enterprise, 39 self-serve, 25 prosumer; 44 AI). Sixteen records read on
    2026-07-26 or 2026-08-25, mostly from archive snapshots, were queued and all sixteen refreshed.
    *Unchanged documents, confirmed* (live text compared word for word with the snapshot first
    read, or read again in full and blind): Bitwarden, Sinch Email, Vimeo, WeTransfer, sourcehut,
    Overleaf, SurveyMonkey, Superhuman, Zoom (its page moved to www.zoom.com; the live text also
    matches the archive version of 2026-12-03). Sinch Email's DPA moved to sinch.com and was read
    there: same breach commitment.
    *Documents that changed, or were never fully read*: GitLab (the July harvest was truncated
    and all but one field unclear; the agreement, DPA and SLA page are now read, and the record
    joins field set v2), Brevo (was a May 2024 archive snapshot, not v2-assessed; now the
    October 2025 terms with DPA and SLA appendices), WP Engine (terms rewritten January 2026:
    customer termination for convenience gone, arbitration replaced by Texas courts; SLA read,
    99.95%), IPinfo (terms rewritten November 2026: a DPA now forms part of them and commits to
    breach notice), Hygraph (new AI section: a no-training commitment), Automattic (November 2026
    terms add a beta carve-out), Superhuman (DPA now reachable: breach notification unclear ->
    present). Every moved call is listed on its record under `refreshed` with what it was.
    OVHcloud (was a 2021 archive snapshot; now the January 2025 General Terms, the DPA and the
    Public Cloud conditions as PDFs: warranty disclaimer and beta carve-out absent -> present,
    SLA read at 99.99% for general purpose instances, a no-training line in the AI Endpoints
    appendix; customer termination for convenience unclear -> absent on the General Terms).
    Automattic's DPA is accepted from account settings and not published, so its breach
    notification stays unclear.
    *The nine other records older than 90 days* were re-harvested the same day in separate work
    (the audit entry below: Sourcegraph, HackerOne and Google Cloud Platform each move a call);
    those records stand as that work left them. No record is now dated before 2026-11-28. The
    figures below are against the index before either refresh and include both.
    *Figures that moved* (all-vendors stratum, present/assessed):
    `vendor-liability-cap` 106/112 -> 107/113; `vendor-auto-renewal` 64/101 -> 65/102;
    `vendor-customer-tfc` 55/107 -> 54/109; `vendor-unilateral-amendment` 97/111 -> 97/112;
    `vendor-arbitration` 44/111 -> 43/112; `vendor-class-action-waiver` 41/111 -> 41/112;
    `vendor-vendor-ip-indemnity` 74/112 -> 75/113; `vendor-warranty-disclaimer` 111/112 ->
    113/113; `vendor-dpa-available` 89/112 -> 90/112; `vendor-publicity-rights` 56/112 -> 58/113;
    `vendor-liability-supercap` 14/111 -> 14/113; `vendor-sla-commitment` 40/104 -> 43/108;
    `vendor-sla-credits-sole-remedy` 35/42 -> 36/43; `vendor-breach-notification` 77/97 ->
    81/100; `vendor-suspension-right` 105/111 -> 107/113; `vendor-renewal-price-increase-cap`
    6/106 -> 6/108; `vendor-beta-carveout` 70/105 -> 74/108; `vendor-sla-termination-right` 6/40
    -> 6/43; cap basis, training, governing law, SLA scope and the magnitudes each gain the new
    records. Field set v2 now covers all 113 records (was 111).
    *Checks*: every quote on the sixteen records is found in the text fetched
    (`data/vendor-text-manifest.yaml`: 106 of 113 records verified, was 104; 1,142 of 1,207
    quotes). Pins re-resolved for the sixteen only: 44 verified (was 47); GitLab, Brevo and
    OVHcloud no-match, WP Engine and Sinch Email partial, because the archive's last version predates the page read. The
    104 `absent` calls on the first fifteen were keyword-screened against the new text: five new hits,
    each read, all the word in another sense (`data/vendor-absent-screen.yaml` is unchanged and
    still describes the earlier run). The second-reading audit is unchanged: it scores sampled
    vendors on the call that was audited (`refreshed.was`), not the refreshed one. The new
    readings are single model readings checked by quote and, where a call moved, against the
    text; they have not had a second blind reading.

  - **2026-12-04** — two checks on the model-read figures. 234 positions, none
    added or removed; no gate or stratum changed.
    *Vendor corpus, read twice* (`scripts/vendor_second_reading.py`,
    `references/vendor-second-reading-rubric.md`; rules fixed before the sample was drawn). The
    text behind each record was fetched and every quote checked against it: 104 of 113 records
    verified, 1,107 of 1,183 quotes found (`data/vendor-text-manifest.yaml`: source, date,
    SHA-256; the text itself is not committed). Nine records could not be verified (37signals,
    Adobe, Brevo, Cisco, GitLab, Google (Gemini API), Microsoft, Supabase, Zuora). A second
    reader read 36 sampled vendors blind (18 AI, 18 not); the 14 calls on which the readings
    differed were each adjudicated twice against the text. 25 terms pass at 90% first-reading
    accuracy (lowest: `segment` 92%, `customer_data_training` 93%, `renewal_notice_days` 93%);
    six SLA-detail and breach-hours terms had fewer than 15 compared calls and are marked NOT
    CHECKED; none failed. Governing law was not part of the second reading. Every vendor
    position now carries a `caveat` and, where checked, a `reader_check`. The second reader and
    adjudicators are models, not experts, so the accuracy is an upper bound.
    *Figures that moved* (eight corrections, `corrected` on each record, listed in
    `data/vendor-adjudication.yaml`): `vendor-unilateral-amendment` 96/111 -> 97/111
    (LaunchDarkly); `vendor-publicity-rights` 55/112 -> 56/112 (Vimeo); `vendor-suspension-right`
    106/111 -> 105/111 (Fastly); `vendor-beta-carveout` 69/105 -> 70/105 (Intric);
    `vendor-cap-basis` fees-lookback 76 -> 75, greater-of 21 -> 22 and
    `vendor-renewal-notice-magnitude` one 1-day value -> 30 (Overleaf); OpenRouter and Replicate
    move from the self-serve to the prosumer segment, which moves those two strata on every
    vendor position. Five differing calls stay unresolved and unchanged. A keyword screen of 693
    `absent` calls on the verified records gave 23 hits (`data/vendor-absent-screen.yaml`); each
    was read against the text: 22 stand, one was wrong and is corrected,
    `vendor-liability-supercap` 13/111 -> 14/111 (Okta: indemnity liability capped at three
    times twelve months' fees).
    *EX-10 lens, disagreements adjudicated* (`scripts/adjudicate_readers.py`,
    `references/adjudication-rubric.md`, `data/reader-adjudication.yaml`). All 183 cells on which
    the reader and CUAD's experts differ, in 77 calibration contracts, were read again against
    CUAD's text by two adjudicators working apart, not told who had said what: 158 for the
    reader, 6 for the experts, 19 split (kept as the experts'). The adjudicators are models of
    the reader's family, so this is weaker evidence than an expert's. A passed field must now
    also show sensitivity and specificity of at least 0.80 on the adjudicated reference: none was
    withheld. Adjudication admits nothing: the seven fields that failed the agreement rule
    (change of control, exclusivity, most favoured nation, post-termination services, price
    restrictions, termination for convenience, uncapped liability) would pass on the adjudicated
    reference and stay withheld. No EX-10 count, prevalence or Wilson interval moved.
    *New beside each EX-10 presence figure:* `reader_adjusted` (`scripts/reader_error.py`): the
    Rogan-Gladen correction for the reader's measured misses and false finds with a
    Lang-Reiczigel interval, published as the envelope of the intervals under the experts'
    labels and under the adjudicated ones. Printed as READER-ADJUSTED, in `--json` and in the
    workbench; bands and leverage still read the raw figure. All relationships, raw -> adjusted:
    minimum commitment 24.0% [19.3-29.4] -> 24.0% [18.9-52.5]; warranty duration 16.0%
    [12.1-20.8] -> 16.8% [6.8-22.8]; non-compete 15.3% [11.5-20.0] -> 14.3% [8.3-23.1]; audit
    rights 63.3% [57.4-68.8] -> 64.1% [54.7-72.6]; IP ownership assignment 55.6% [49.7-61.4] ->
    55.0% [43.3-63.2]; the other seven move by under a point with wider intervals.
    *NDA lens, the same* (ContractNLI's text from a Hugging Face copy whose labels match the
    shipped calibration file on all 50 documents). All 108 cells on which the reader and
    ContractNLI's annotators differ, in 43 documents: 57 for the reader, 18 for the annotators,
    33 split. The gate is applied to both yes/no questions a three-label reading answers
    (entailed; addressed either way): none of the eight passed hypotheses was withheld. Five
    failed hypotheses (nda-1, nda-4, nda-5, nda-7, nda-19) would pass on the adjudicated
    reference and stay withheld; nda-16 (58% -> 60%, 20 of 21 cells split on whether return on
    request is return on termination), nda-17 and nda-20 (11 of 16 cells for the annotators)
    would not. No NDA count, prevalence or Wilson interval moved. New `reader_adjusted_entailed`
    and `reader_adjusted_addressed` beside each checked figure, e.g. nda-18 57.3% [49.2-65.2]
    -> 57.3% [48.2-73.7]; nda-11 14.7% [9.8-21.4] -> 14.7% [4.3-25.2]; nda-3 92.3% [86.8-95.7]
    -> 95.4% [85.8-100].

- **v0.30.0** (2026-12-03) — the signed technology lens, deepened. 209 -> 234 positions; no
  existing figure, gate or stratum changed. New corpus `edgar-ex10-tech-terms-2022`: the 155
  technology relationships of `edgar-ex10-2022` (170 exhibits, 1.96M words) read a second
  time, in full, under a new fixed rubric (`references/ex10-terms-rubric.md`). The rubric and
  the pass rules were committed before any exhibit was read.
  *What it shows (all relationships; each position also splits by search frame).* Cap
  structure: 123 of 155 have a general monetary ceiling, 21 only an exclusion of kinds of
  damages, 8 no limitation, 3 a ceiling confined to one kind of claim; the ceiling protects
  both parties in 79, the supplier alone in 40, the customer alone in 4. Basis, of the 123:
  fees over a period 62, measure redacted 18, greater-of 17, total fees 14, fixed sum 5,
  other 4, lesser-of 3. As a multiple of twelve months' fees: exactly twelve months 48, under
  twelve 17, over twelve up to twenty-four 5, none above; 30 cannot be told. Carve-outs from
  the ceiling 71% (87/123): gross negligence, wilful misconduct or fraud 46%, indemnification
  38%, confidentiality 27%, death, injury or property 20%, payment 16%, IP 15%, data
  protection or security 7%. Super-cap 15% (18/123), most often for data protection or
  security (12). Indemnities: customer 86%, supplier general 58%, supplier IP 55%, supplier
  data or confidentiality 23% (n=155). Security-incident notice 47% (65/137; 18 send it to a
  document not filed). Quantified service level 54% (56/104; 51 send it to a schedule not
  filed), availability percentage 47%; of the 56, credits 75%, credits as sole remedy 32%,
  termination right 39%.
  *Checks.* Cap: the readers' "monetary ceiling: yes or no" on 50 CUAD contracts read blind
  agreed with the CUAD cap layer on 49 (98%, Wilson 90-100%); where both saw a ceiling the
  structure class matched in 6 of 14, which is why basis also rests on the second reader.
  Everything else has NO expert label: 30 exhibits were read twice by readers that never
  saw each other's work, and a field is indexed only at 90% agreement. All fields passed
  (lowest: death-injury-property carve-out 21/23, SLA termination right 12/13). That is
  consistency between two readers of the same kind, not accuracy; the intervals are wide.
  Every quote was found verbatim (0 missing); 37 numbers or categories not supported by
  their own quote were dropped. Nothing was withheld.
  *Redaction.* 31 of the 123 ceilings have a redacted figure; the fee period is readable in
  71; 10 of 18 super-caps and 21 of 49 availability percentages are redacted. Two magnitude
  positions therefore sit under the n=30 gate and report INSUFFICIENT: notice deadline (26
  parsed) and uptime percentage (27 parsed).
  *Retrieval.* Aliases for the 25 positions; nine concept pairs put opening paper beside
  signed paper; the `cap-conduct-carve-outs` and `indemnity-scope` gaps are closed and
  `indemnity-cap` is narrowed to caps, baskets and procedure. Workbench rebuilt.
- **v0.29.0** (2026-12-03) — the counterparty view. No figure, gate or stratum changed and
  the index is untouched; still 209 positions.
  *(1) `vendor NAME`.* One vendor's public terms read against the market from the customer's
  seat, built from what the index already holds (the vendors named behind each count, their
  quotes, and the signed agreements). Terms against the customer are ranked by the leverage
  call the deal sheet makes; terms already on the customer's side are listed rarest first;
  numbers and formulations are placed with `check`. For Salesforce's services agreement:
  nine terms to push (one contested, eight uphill), six already on the customer's side, and
  two signed agreements beside it. Names resolve by whole name, part of a name or initials
  ("aws"); several matches exit 3, none exits 2.
  *(2) Opening paper beside signed outcome.* Each executed agreement linked to a corpus
  vendor (eight: Amazon Web Services, Google Cloud Platform, Salesforce) is set beside that
  vendor's opening paper for every scored field, and `moves` lists the differences across
  vendors by field with the signed wording: for example arbitration and the class-action
  waiver dropped in Texas DIR × AWS, a data super-cap added in Google Cloud × Block.one, and
  customer termination for convenience given up in three commitment deals. The view's
  opening positions are tested against the `opening` values the index already records.
  Thirty-one signed agreements have no opening paper in the corpus and are shown as signed
  cases only. Texas DIR × Oracle stays unlinked: it is built on Oracle's public-sector
  General Terms, not the Cloud Services Agreement the corpus holds.
  *(3) Workbench.* A page for each of the 113 vendors and a vendor list, reached from the
  home page or by typing a name; the page grew from 1,859 KB to 2,191 KB. The browser test
  now opens every vendor page.
  Not included: the archive's dated change history per vendor (`ota_sync.py changes` needs a
  clone of the archive), and a view written from the vendor's seat.

- **v0.28.0** (2026-12-03) — retrieval only. No figure, gate or stratum changed; still 209
  positions. Found by running 178 phrasings a negotiator would type through `query`.
  *(1) Known gaps.* 74 of them returned a bare NO MATCH (4 still do), which reads the same whether the
  index has no data or did not recognise the phrase. `data/coverage-gaps.yaml` now names 31
  provisions the index does not measure, each with why and with the nearest positions and a
  note on how they differ. `query`, `check` and `brief` print KNOWN GAP; `--json` adds a
  `known_gap` object beside the unchanged `NO_MATCH` gate and exit code 2; the workbench
  shows the same notice above any results that matched on wording; `gaps` lists the
  registry and `validate` notes pointers to positions absent from a supplied index.
  *(2) Wrong answers removed.* Resolution matched substrings and then any overlap of words:
  "venue" reached revenue sharing, "SOC 2" an MAE carve-out for political and social
  conditions, "overage" SLA plan coverage, "change control" change of control, "termination
  for cause" the termination-for-convenience figure, "indemnification cap" the LEDGAR floor
  on indemnification headings, and "as is" fifty positions. Matching is now by whole words
  (hyphens read as spaces), and a gap outranks a weaker match: the longer of the gap phrase
  and the alias found in the term wins.
  *(3) Vocabulary.* Aliases added for consequential and indirect damages (the three cap
  lenses), take-or-pay, service levels, logo use, unilateral changes, dispute resolution,
  generative AI, and the MAE by name ("MAC" reached the macro-conditions carve-out alone).
  "Merger clause" now reaches the entire-agreement floor only.
  Still a plain NO MATCH among the phrasings tried: exclusivity period, non-exclusive,
  non-circumvention, trade secrets. The workbench's own search ranks by substring as before;
  it gained the gap notice, not the whole-word rule.

- **v0.27.0** (2026-12-02) — the vendor corpus and the negotiated-agreement lens grown past
  their n=30 gates. Still 209 positions: one withdrawn, one added. Every `vendor-*` and
  `edgar-ex10-*` figure moved; nothing else did.
  *(1) Vendor corpus, 68 -> 113.* Forty-five vendors harvested live on 2026-12-02 from their
  own legal pages, each read in full with the SLA, the DPA and any incorporated AI or
  product terms that could be fetched (one reader per vendor, the harvest protocol's rubric,
  every `present` quoted; all quotes were machine-checked against the fetched text and none
  failed). Enterprise agreements (34): Adobe, Airtable, Amplitude, Asana, Braze, Cisco,
  Coupa, CrowdStrike, Dropbox, Dynatrace, Elastic, Figma, Grafana Labs, LaunchDarkly, New
  Relic, Oracle, PagerDuty, Smartsheet, Splunk, Vercel, ZoomInfo, Zscaler, Zuora and, among
  AI products, Baseten, Cohere, Deepgram, DeepL, Glean, Harvey, Modal, Runway, Scale AI,
  Weights & Biases and Writer. Self-serve (9): Confluent, Fastly, monday.com, Pinecone, AI21
  Labs, AssemblyAI, Google (Gemini API), Groq, Synthesia. Prosumer (2): Cerebras, ElevenLabs.
  Segment and AI-product labels are each reader's call on the document under the protocol's
  rubric; eighteen of the 45 are AI products.
  Segments are now enterprise 49, self-serve 41, prosumer 23; AI providers 44; vendors with a
  quantified SLA 40 (27 of them enterprise). What that un-gates: `segment-enterprise` and
  `ai-provider` report on most positions; the AI-only positions report (customer owns output
  32 of 39; IP indemnity over output 8 of 42; model-deprecation notice 4 of 41); the SLA
  detail positions report on `all` (uptime median 99.9%, 99.9% the commonest value at 15 of
  40; credits the sole remedy 35 of 42; a termination right for repeated failure 6 of 40).
  Enterprise figures that are new: liability cap 48 of 48, IP indemnity 47 of 48, a
  quantified SLA 27 of 45, an elevated cap for data or security claims 11 of 48, customer
  termination for convenience 7 of 47, a cap on renewal price increases 5 of 44.
  `segment-prosumer` (23) still gates everywhere.
  *Tried and not obtained.* A plain HTTP client was refused, rate-limited or given a
  script-only page by Snowflake, ServiceNow, SAP, Notion, IBM, Box, Canva, SentinelOne, Wiz,
  JFrog, CircleCI, Sentry, Contentful, Five9 (agreement page) and GitHub's Copilot terms;
  those were left alone. Six further hosts were not allowed in the build environment
  (Qualtrics, Gong, Klaviyo, Freshworks, RingCentral's document host, Intercom). Supplements
  that turned out to be landing pages (Braze, Grafana and CrowdStrike DPAs; Cohere's SLO
  page) were treated as not read, so the dependent fields are `unclear`, not `absent`. None
  of the 45 is in the Open Terms Archive, so none is pinned.
  *(2) Negotiated services and technology agreements, 64 -> 275 relationships; technology
  32 -> 155.* `scripts/harvest_edgar.py` gains two profiles, fixed before any hit was looked
  at: `tech` (sixteen agreement names: master subscription, software as a service, cloud,
  hosting, platform, managed and technology services, and master services agreements that
  speak of software as a service, service levels or uptime; 334 `EX-10` exhibits listed) and
  `tech2`, added when the first listed too few (twelve wider wordings; 871 listed). Each
  drops exhibits an earlier manifest holds. Same title screen, same rubric
  (`references/ex10-reading-rubric.md`, unchanged). Read: 123 + 170 exhibits; 41 exhibits
  over 45,000 words were left unread because one reader cannot hold them. With the 84 from
  v0.25.0 that is 377 exhibits; by the readers' own type call 184 technology, 142 other
  services, 15 supply or licence, 36 not commercial. Exhibits between the same two named
  parties now count once whoever filed them. Every one of the "present" quotes from the new
  runs was found verbatim in its exhibit.
  The corpus id is now `edgar-ex10-2022` (was `edgar-ex10-dpa-2022`); position ids are
  unchanged. New strata `found-by-dpa` (65) and `found-by-title` (210) show the two ways the
  agreements were found; they agree within a few points on most fields.
  *Reader check, second draw.* Fifty more CUAD contracts (seed 20261202, none from the first
  draw) were mixed blind into the first new run. The rule was fixed before reading: 90%
  agreement over both draws together, at least five expert "yes", and no later draw alone
  under 85%. Result over 100 contracts: termination for convenience 89% (90% then 88%) —
  WITHDRAWN, `edgar-ex10-termination-for-convenience` is no longer in the index; minimum
  commitment 90% (86% then 94%) — ADDED as `edgar-ex10-minimum-commitment`. The other eleven
  hold (93% to 100%). Still withheld: change of control 84%, exclusivity 84%, uncapped
  liability 80%, price restrictions 79%, post-termination services 64%, and most favoured
  nation (two expert "yes").
  *Readers.* The first 36 batches of the first new run were read by Claude Fable 5.2 and the
  rest, and all of the second run, by Claude Opus, after an account limit; each reading
  records its reader. The second calibration draw was split 29 / 18 (3 mixed batches) between
  them, so it covers both, but not at 50 contracts each.
  *What the lens shows now* (all 275; technology 155). Anti-assignment 93% (92%). Cap on
  liability 91% (94%). Audit rights 63% (58%). IP ownership assignment 56% (46%). Insurance
  55% (41%; 72% in other services). Renewal term 54% (57%). Liquidated damages or
  termination fee 38% (42%). No-solicit of employees 25% (21%). Minimum commitment 24%
  (33%). Stated warranty duration 16% (19%). Non-compete 15%. Source-code escrow 2%.
  Technology governing law, recorded only: Delaware 34, New York 34, California 11.
  *Limits.* As before: model-read, "absent" has no quote behind it, and the population is
  what public companies filed as material. The wider searches find agreements by their own
  wording, so an agreement with an unusual title is missed; long agreements are
  under-represented by the 45,000-word limit.
  *Engine and tests.* No engine change. Three tests that used a gated vendor position as
  their example of INSUFFICIENT now use the prosumer slice. Aliases, the concept map and the
  workbench topics follow the withdrawn and added positions.

- **v0.26.1** (2026-12-02) — routing and presentation fixes from a repository audit. No figure,
  position or corpus changed; the index is byte-identical.

  *The newer lenses are reachable.* None of the 12 `edgar-ex10-*` positions, 3 of the 15
  `edgar-ma-*` and 6 of the 13 `edgar-nda-*` had retrieval vocabulary, so "limitation of
  liability" listed CUAD and the vendor corpus and left the 2022-onward agreements out. Each now
  carries its twin's aliases in `data/aliases.yaml`; a shared phrasing resolves AMBIGUOUS with
  every lens and its gated figure in view. "most favoured nation" (British spelling) resolves.

  *A lens that makes a different call is named beside the figure.* Where a concept sibling
  (`data/concepts.yaml`) clears its gate and lands in another framing band (or, for a magnitude
  in the same unit, another median; for a breakdown in the same vocabulary, another modal
  formulation), `query` prints LENS DIVERGENCE above the negotiation read, `--json` carries
  `lens_divergence`, `brief` flags the row, and the workbench shows a callout on the position
  page and on the deal-sheet row and in its exports. 32 position pairs fire on the `all`
  stratum, for example audit rights (42.0% in CUAD, 65.6% in the 2022-onward agreements).
  Floors and census positions make no call and are left out; the two figures are never merged.

  *Workbench.* A search hit brings the other lenses on its concept with it. The negotiated
  agreements moved from a tab carrying the corpus's full name, which pushed "Signed agreements"
  off a 1440px screen, to the Commercial contracts tab (42 -> 54). On a phone, the three
  2022-onward lenses' pages and three pages with a long slash-joined title scrolled sideways;
  none of the 255 pages does now (checked at 390px).

  *Test.* `FromSource.test_expert_corpora_rebuild_identically` compared the four rebuilt expert
  corpora with everything but the vendor and LEDGAR positions, so it failed whenever the raw
  corpora were supplied after v0.24.0 added EDGAR corpora. It now compares like with like, and
  passes against the published ContractNLI, CUAD and MAUD files (114 positions identical).

- **v0.26.0** (2026-12-01) — two builds from the roadmap's open list. 192 -> 209 positions; no
  existing figure changed.

  *Deal NDAs (`edgar-nda-*`, corpus `edgar-nda-tender-2022`, model-extracted).*
  `harvest_edgar.py nda` lists exhibits (d) and (e) of Schedule TO-T and Schedule 14D-9 filed
  2022-01-01 to 2026-11-30 whose text names a confidentiality agreement: 325 exhibits, 271 after
  removing second filings of the same agreement, 145 confidentiality agreements by title and
  opening page (the rest are exclusivity letters, commitment letters, amendments, clean-team
  agreements and employment papers). All 145 were read in full under
  `references/nda-reading-rubric.md`, mixed in fifteen batches with 50 ContractNLI documents
  drawn at random (seed 20261201) from its 232 SEC-filed documents. The reader called 143 deal
  confidentiality agreements (86 mutual, 57 one-way). No quote failed the verbatim check.

  *Reader check.* Pass rule set before scoring: the annotators' label (one of three) on at least
  90% of the 50 documents, and at least five the annotators marked either way. Passed (8):
  verbal information 92%, notice of compelled disclosure 100%, confidentiality of the agreement
  98%, no reverse engineering 98%, independent development 98%, acquisition from a third party
  96%, no licence 92%, no solicitation 98%. Withheld (9): explicit identification 78%,
  technical-only 86%, limited use 86%, sharing with employees 86%, sharing with third parties
  84%, return or destruction 58%, permissible copy 86%, survival 80%, retention after return
  68%. The two lowest are one-sided: the reader marked return-or-destroy Entailment in 19
  documents the annotators marked NotMentioned, and marked retention NotMentioned in 13 they
  marked Contradiction. Neither was adjudicated; both stay out.

  *What the indexed figures show (all 143).* Employee non-solicit 57.3% (CI 49.1-65.1): 82.5%
  of one-way agreements and 40.7% of mutual ones. Notice of compelled disclosure 99.3%.
  Confidentiality of the agreement itself 87.4%. Reverse-engineering bar 14.7%.

  *Deal terms with no expert check.* Standstill present in 62.2% (89 of 143; CI 54.1-69.8);
  period stated in 88: median 12 months (12 months in 59, 18 in 10, 24 in 9). Employee
  non-solicit period, 81 parsed: median 12 months (12 in 47, 18 in 16, 24 in 14). A stated end
  to the confidentiality obligations in 142 of 143; 141 parsed: median 36 months, quartiles 24
  and 60; one-way median 24, mutual 36. ContractNLI labels none of these, so no agreement rate
  exists. Each rests on a verbatim quote, and a sample of nine to fifteen per term was read against its
  quote by the building session's model (all consistent). Periods run from the agreement
  date, with any post-expiry survival added.

  *Merger agreements: four more questions (`edgar-ma-*`, pattern-read).* Answered with MAUD's
  own categories, under the existing 95% rule (all agreements, the held-out half, and passage
  found): tail period 99.3% (held-out 98.7%), specific performance 99.3% (100%), knowledge
  definition 95.9% (97.3%), MAE "taken as a whole" 96.6% (96.1%). Over the 617 agreements:
  tail period twelve months in 530 of 570, nine months in 29; "entitled to" specific
  performance in 548 of 592, "entitled to seek" in 44 (5 of 108 in 2022, 12 of 114 in 2026);
  constructive knowledge in 398 of 601. All 41 tail periods other than twelve months were read
  against their clause: 40 right, one a no-shop look-back, and the reader now skips those. The
  tail was not found in 47 agreements, which are left out, not counted as having none.

  *Tried and withheld.* Eight further MAUD questions were tried and stayed below the rule
  (74% to 94%): governmental-response wording in the pandemic carve-out, the stockholder-
  litigation, required-action and buyer-consent carve-outs, intervening-event change of
  recommendation, consideration type, ordinary-course efforts standard, and the initial
  matching-rights period. They are listed in `data/merger-reader-audit.json` under
  `tried_and_withheld`. Termination-fee size is not a MAUD label, so it has no check and was
  not built.

- **v0.25.2** (2026-12-01) — repository audit fixes; no position, statistic or shipped figure
  changed (192 positions). (1) *`validate` recomputes the figures.* It checked that counts
  summed to `n` and that an interval was well formed, but never that the stored prevalence and
  Wilson interval followed from the counts: an index with 28 of 510 stored as 91% passed and
  then read STANDARD ASK. It now recomputes every presence figure (entailed and addressed for
  the NDA positions; prevalence only for a census) and fails on a mismatch beyond rounding,
  and on a figure or count that is not a number. This matters for a supplied or hand-edited
  index; the shipped one was already covered by `tests/test_data.py`. (2) *Malformed indexes.*
  `query`, `list`, `check`, `brief` and `compare` print `MALFORMED INDEX` and point at
  `validate` instead of a traceback (`MPL_DEBUG=1` keeps the traceback); `validate` no longer
  crashes on a position, stratum or corpus that is not a mapping. (3) *Closed pipes.* Output
  piped to `head` ends quietly (exit 1, no traceback). (4) *Rebuild recipe.* The recipe in
  `SKILL.md` merged six fragments and so dropped the two EDGAR corpora (23 positions), which
  are spliced with `build --into`; both lines are now in it, and
  `build_index_merger_edgar.py build --from-readings` rebuilds the merger positions from the
  committed readings with no network or cache (tested: a stripped index comes back identical).
  (5) *`SKILL.md`.* Description cut from 1,179 to 1,020 characters (limit 1,024, now tested);
  the per-version history is removed from it (636 → 432 lines) and lives only here.

- **v0.25.1** (2026-12-01) — data-accuracy audit and corrections (carried out on the v0.16.0
  tree and merged here). Every expert corpus and
  LEDGAR were rebuilt from the raw files and compared with the shipped index; every vendor
  quote was re-checked against its pinned archive snapshot or live page. Position count is
  unchanged (192); figures moved in the places below and nowhere else.
  (1) *`cuad-cap-structure`*: the classifier missed ceilings worded "shall in no event
  exceed" and ranked exclusion wording above a ceiling in the same span, so 21 documents
  with a real monetary cap were counted as `damages-exclusion-only`. Rewritten, with a guard
  that the limit is on liability, and every document whose class changed was read.
  Exclusion-only 132 → 115 of 275; ceilings with a visible basis 89 → 111 (40%), plus 21
  whose figure is redacted; fees-paid-total 29 → 53. A fresh 40-document sample: 38 correct,
  1 wrong (fixed), 1 indeterminate.
  (2) *Vendor records*: HackerOne's liability cap, amendment right, class-action waiver and
  publicity clause sit in its incorporated General Terms, which had not been read — all four
  were scored absent and are now present (cap: fees in the prior 12 months). Linear and
  WeTransfer incorporate a DPA and were scored absent; the 2026-11-29 audit had already
  corrected both and read Linear's DPA, and those records stand. GitHub's record was the
  Corporate Terms of Service deprecated in 2021; it is replaced by the current GitHub Terms
  of Service, read in full from the pinned snapshot (segment prosumer; no liability cap,
  opt-out training position). Net, on the 68-vendor corpus: liability cap 61/66 → 61/67 (enterprise 14/14),
  DPA 48/67 → 47/67, unilateral amendment 62/66 → 63/66, class-action waiver 32/67 → 33/67,
  IP indemnity 34/67 → 33/67, publicity still 30/67; segments are now enterprise 15 /
  self-serve 32 / prosumer 21, and with GitHub out of self-serve that segment's
  termination-for-convenience figure (22/29) falls below the n=30 gate; pins 50, verified
  47, partial 2, no-match 1. The
  harvest protocol gains the rule that broke here: `absent` requires the part of the
  agreement where the clause would sit to have been read.
  (3) *LEDGAR calibration*: the CUAD-overlap match accepted any three shared provision
  openings and paired 114 documents, about 80 of them different contracts sharing
  boilerplate. Matching now requires 90% of the LEDGAR contract's own provisions to appear
  in the CUAD text: 29 genuine pairs. That is too few to size the floor gap for any concept
  (26 expert-labelled governing-law contracts at most, 30 needed), so the published "17–86%
  missed" figures are withdrawn. All nine CUAD-twin concepts stay withheld, now for want of
  measurement; the 25 shipped positions rebuild byte-identical.
  (4) *CUAD magnitudes*: the renewal-term parser took the notice window for the term in
  spans like "six (6) months prior … renew for one (1) twelve-month period" and did not read
  "(5)-year terms"; warranty durations included shelf-life and claim-reporting windows.
  Fixed, every changed parse read: renewal term 149 → 146 parsed (median still 12 months,
  the 6-month focal value largely disappears), warranty 35 → 30 parsed.
  (5) *Smaller*: MAUD now reports the 7 cells where a qualifier is recorded on a carve-out
  the same row says is absent; the NASPO 2026 master's source copy is AskReply/B2Gnow
  (LS4981), not Four Inc.; README figures for the NASPO addenda screen, the LEDGAR
  percentages and one MAUD percentage are corrected below.
- **v0.25.0** (2026-12-01) — the model read of the DPA-marked `EX-10` agreements: the first
  rate-bearing lens on signed services and technology paper. 180 -> 192 positions; no
  existing position or statistic changed.
  *What was read.* 84 exhibits from `data/edgar-dpa-manifest.yaml`: the 63 the title screen
  called services and software, and 21 it could not place. 50 CUAD contracts (drawn at
  random, seed 20261201, from services, software and support titles) were mixed in under
  neutral file names, so the readers could not tell calibration from corpus. One fixed
  rubric (`references/ex10-reading-rubric.md`): 19 CUAD categories with CUAD's definitions
  verbatim, present or absent, a verbatim quote of 40 to 300 characters behind every
  "present", plus governing law, agreement type, scope and parties. Each reader read one to
  four documents in full and saw nothing else.
  *Quote check.* 1,015 "present" answers (678 corpus, 337 calibration); every quote was
  found verbatim in the document it was read from. None had to be discarded.
  *Accuracy against CUAD.* The rule was fixed before scoring: a field is indexed at 90%
  agreement with CUAD's experts on the 50 contracts. Passed (12): anti-assignment 100%,
  insurance 100%, IP ownership assignment 98%, non-compete 96%, no-solicit of employees 96%,
  source-code escrow 96%, cap on liability 94%, audit rights 92%, renewal term 92%,
  liquidated damages 92%, warranty duration 92%, termination for convenience 90%. Withheld
  (7): change of control 88%, minimum commitment 86%, exclusivity 84%, price restrictions
  78%, uncapped liability 76%, post-termination services 68%, and most favoured nation,
  which reached 90% only because CUAD marked it in 2 of 50 contracts (a condition added
  after scoring, which can only withhold: at least 5 expert "yes"). The misses run one way:
  the reader marks borderline clauses present that CUAD's annotators left unmarked
  (post-termination services 16 reader-yes/expert-no, price restrictions 11, uncapped 10).
  Nothing was adjudicated; those may be reader errors or unmarked clauses. Governing law
  matched CUAD's span in 39 of the 42 contracts where CUAD marked one; it is recorded per
  agreement and not indexed. Fifty contracts put about 8 points either side of each rate.
  *Population.* By the reader's own type call the 84 are 34 technology, 39 other services,
  5 supply or collaboration and 6 not commercial (consulting agreements with individuals, a
  unit purchase). 73 services exhibits less six orders filed without governing terms, with
  exhibits between the same two parties counted once, give 64 relationships from 60
  filers: 32 technology (software, cloud, compute, data, outsourcing) and 32 other services
  (clinical research, logistics, custody, shared corporate services). Both slices clear the
  n=30 gate, barely.
  *What the lens shows* (all 64; technology 32; CUAD services contracts for scale). Cap on
  liability 97% (100%; CUAD 54%) — CUAD's definition counts a consequential-damages
  exclusion as a cap. Anti-assignment 92%. Audit rights 66% (56%; CUAD 34%). Termination
  for convenience 64%, but 44% in technology against 84% in other services. Renewal term
  48%. Insurance requirement 47%, 25% in technology against 69%. IP ownership assignment
  45%. Liquidated damages or termination fee 36%. No-solicit of employees 20%. Stated
  warranty duration 19% (31% technology). Non-compete 14%. Source-code escrow 2%.
  Governing law, recorded only: Delaware 19, New York 16, California 7.
  *Limits.* Model-read, and "absent" has no quote behind it. The population is agreements
  a public company filed as material that also carry a DPA: deals that matter to the filer
  and touch personal data, weighted to 2025-2026 and to small filers. The CUAD comparison
  is loose: mixed contracts collected by 2021. The intervals are wide at n=32.
  *Cost.* About 100 reader runs of roughly 80,000 to 180,000 tokens each; two account
  usage limits were hit on the way and reading resumed after each reset.
  A reordered query that matches both lenses ("rights audit") now lists both and exits 3;
  the exact description still resolves to CUAD's position.

- **v0.24.0** (2026-12-01) — two EDGAR builds begun: a 2022-2026 merger-agreement lens
  (shipped), and the population for a negotiated-agreement lens (harvested, not read).
  169 -> 180 positions; no existing position or statistic changed.
  *Merger agreements.* `scripts/harvest_edgar.py merger` lists every `EX-2` exhibit of an 8-K
  filed 2022-01-01 to 2026-11-30 whose text has "Agreement and Plan of Merger", "Company
  Material Adverse Effect" and "Superior Proposal": 820 exhibits, as the survey counted.
  Each was downloaded once, titled from its own first page and compared with the others:
  194 are the same agreement filed again (by the other party, or at closing), leaving 626;
  617 are merger agreements by title (8 are arrangement or business-combination agreements
  and 1 an amendment). `scripts/merger_reader.py` locates the target's Material Adverse
  Effect definition and answers MAUD's yes/no questions from the wording there.
  `build_index_merger_edgar.py validate` runs it over MAUD's own 151 agreement texts and
  compares with the expert labels (`data/merger-reader-audit.json`). A question ships only at
  95% agreement on all agreements and on a half kept out of tuning. Eleven passed (pandemic
  carve-out 99.3%, COVID-19 named 100%, GAAP 99.3%, change in law 99.3%, prospects 99.3%,
  projections 97.3%, political 96.6%, announcement 96.6%, industry 96.0%, market price
  95.3%, forward-looking 95.3%). Five failed and are NOT in the index: the economic
  carve-out (85%), ability to consummate (84%), and all three interim-covenant questions
  (ordinary-course pandemic carve-out 89%, past practice 88%, negative-covenant pandemic
  carve-out 79%) — those turn on which sentence a qualifier belongs to and need a model or
  a person. Consideration type was also too unreliable to use as a slice.
  *What the lens shows.* The pandemic carve-out held: 97.6% of 615 agreements (MAUD,
  2020-2021: 96.7%), and 99% in 2026. Naming COVID-19 did not: 97% of 2022 agreements, 88%
  of 2023, 58% of 2024, 24% of 2025, 12% of 2026 to November (MAUD: 95%). The other nine
  are flat against MAUD. The Material Adverse Effect definition was not found in 2 of 617.
  *Hand review.* Every pandemic "no" was read against its definition. Six of the first 21
  were wrong and exposed two newer drafting habits the 2020-2021 check could not: exclusions
  opened by "except that" or "However, ... no Effect", and a carve-out written through a
  defined term ("any Emergency", defined to include pandemics). Both are fixed; MAUD
  agreement did not fall. 217 of the 274 COVID-19 "no" answers are agreements that mention
  COVID-19 nowhere at all. The review is recorded in `data/edgar-merger-readings.yaml`; it
  was done by the building session's model, not a lawyer.
  *New measurement kind.* `pattern-read` joins the five kinds, so these figures print under
  OTHER MEASUREMENT KINDS beside MAUD's and are never a second estimate of them. The two
  populations also differ: MAUD was hand-picked for the ABA study, this set is selected by
  wording and includes smaller and bank deals.
  *DPA-marked `EX-10` agreements.* `harvest_edgar.py dpa` lists `EX-10` exhibits since 2022
  containing "data processing addendum" or "data processing agreement": 397 exhibits from
  218 filers. 134 are the same exhibit filed again and 62 more share an earlier exhibit's
  form (one custodian's order form is filed by seven funds), leaving 201 distinct draftings.
  By title: 63 services and software agreements from 56 filers, 43 licence, collaboration
  and supply agreements (mostly life sciences), 24 transition services agreements, 38 out of
  scope (asset purchases, leases, employment), 4 custody agreements, 3 amendments, and 26
  the title rule could not place. So the
  survey's "161 exhibits, 111 filers" is about 63 agreements of the kind the lens is for.
  Nothing is read yet. `check_keyword_reader_cuad.py` shows why pattern reading is not the
  way: against CUAD's 510 labelled contracts only governing law (96%) and source-code
  escrow met the 95% rule; liability cap reached 90%, termination for convenience 72%. That
  corpus needs a model reader with its own published check against CUAD.
  *EDGAR access.* About 1,250 requests in the session, one process, under 2 a second, each
  response cached and none repeated; contact declared in the User-Agent and not stored; no
  refusal. MAUD and CUAD came from their publishers' GitHub repositories.

- **Data audit, second pass** (2026-11-29; no version bump — six vendor fields corrected,
  three vendor figures moved, every other corpus unchanged). (1) *Rebuilt from source*:
  ContractNLI, CUAD, the cap layer and MAUD were rebuilt from the publishers' GitHub
  repositories and match the shipped index exactly (the `FromSource` test, normally skipped).
  LEDGAR was not rebuilt: its 1.4 GB file sits on a host outside this session's network.
  (2) *Archive*: `ota_sync.py verify` clean at 50 pins; `changes` found no cited language
  moved in any pinned record. (3) *"Absent" calls screened*: an `absent` field carries no
  quote, so nothing re-checked it. New `scripts/screen_absent_calls.py` searches each pinned
  snapshot for the usual wording of every field scored absent and prints hits to read. Of
  374 calls screened, six were wrong against the vendor's own pinned text and are corrected,
  each with a verified quote: Evernote has a liability cap (greater of 12 months' fees or
  USD 100; it was recorded as none); HackerOne's cap is `unclear`, not absent (the general
  liability terms sit in an unread document); Linear and WeTransfer link or incorporate a
  DPA (both had a DPA supplement on record and were still scored absent); Overleaf and
  Google Cloud may name the customer in promotional material. All six errors ran one way,
  towards understating prevalence. (4) *What moved*: liability cap 89.5% (60 of 67) →
  92.4% (61 of 66); DPA linked or incorporated 67.2% → 70.1% (47 of 67); publicity rights
  41.8% → 44.8% (30 of 67); cap basis gains one greater-of. No read changed band. (5) *A new
  test* fails any record whose DPA or SLA was read as a supplement while the matching field
  says absent. (6) *37signals re-verified* against its public policies repository (terms
  unchanged since January 2023). (7) *Not done*: the screen is a keyword search of pinned
  main documents only — the 18 unpinned records (most of the enterprise vendors) have no
  snapshot to screen, and a clause worded unusually is not found.
  (8) *Supabase and Plausible re-read from the vendors' own repositories* (both records
  were first harvested there in July). Supabase's terms have moved from v2 to v4.1
  (effective 9 October 2026): every earlier quote still matches, but v4.1 incorporates a
  Data Processing Addendum and adds a beta clause, and the addendum (also in the repository)
  commits to breach notice within 48 hours where feasible. Three fields move from absent to
  present: DPA 71.6% (48 of 67), beta carve-out 55.6% (35 of 63), breach notification 68.4%
  (39 of 57). Plausible's terms were revised in September 2026; no field changed. Each
  record now names the commit it was read at. Sourcegraph is the one July record still
  unread: its repository stopped in February 2025 and its site is outside this session's
  network.
  (9) *Six candidate sources reviewed* — see "Sources reviewed 2026-11-29" in
  `references/corpus-roadmap.md`.

- **Audit of SEC-filed records** (2026-12-01; no version bump — no position or statistic
  changed). Every quote in the 35 SEC-filed records was re-checked against the exhibit as
  filed: 530 of 530 found. `scripts/verify_signed_quotes.py` repeats the check. Two records
  quoted from exhibits their `filing.url` did not name (Planet Labs: EX-10.18 to 10.21; Veeva:
  EX-10.10 and the 2014 and 2016 data processing addenda); those are now listed under
  `also_read`, so each quote traces to a URL. Harell × Adaptive is re-scored `ai_product:
  false` (the vendor hosts the buyer's model and supplies none). The 68 vendor-harvest
  statistics were recounted independently from `vendor-corpus.yaml`: 105 strata, no
  difference. Open: 117 of 674 vendor-corpus quotes contain an ellipsis and cannot be
  machine-checked as one span; they were not re-verified here.

- **v0.23.0** (2026-12-01) — workbench working views. Sixteen topic pages cover all 169
  positions as reading lists across lenses. The 39 signed agreements get a grid (fields in five
  groups, filters by source, AI product and buyer's paper), a page each (facts, notable terms,
  departures, every field with its signed wording and the same vendor's opening position) and
  a side-by-side comparison of two to four, optionally only where they differ; under a
  position they now show the first few excerpts and fold the rest. Magnitudes gain a ladder of
  focal values ordered by the direction the user says favours them. The deal sheet holds
  several named deals, places our number and theirs, keeps notes, and exports a formatted
  table for Word, Markdown, or print. Each figure shows its corpus's vintage, marked "Dated"
  when the documents stop four or more years back. Slices read "Self serve", not
  `segment-self-serve`. Layout is in `data/workbench.yaml`; a test asserts the new layers
  carry no statistic and that every position is in a topic. No index, statistic or CLI output
  changed. The page grew from about 1.2 MB to 1.6 MB.
- **v0.22.1** (2026-12-01) — workbench render fix. Since v0.17.0 every "Is it there?" position
  (124 of 169) raised a script error and showed an empty reading pane, because the named-cases
  line sat inside the `else if` chain that picks the body. The checks then in place compared
  the page with the index and never ran its script. `tests/test_engine.py` now loads the shipped
  page in headless Chrome, opens every position, presses every slice and side control, adds
  each to the deal sheet and opens it; a script error or an empty pane fails. No index,
  statistic or CLI output changed.
- **v0.22.0** (2026-12-01) — nine more SEC-filed agreements (30 → 39 cases) and one existing
  record completed. No position added or changed; no statistic moved. The nine were chosen
  by tallying the SEC-filed records field by field and searching EDGAR for the fields with
  fewest readable cases (renewal price limits, service levels, super-caps, termination for
  convenience, the AI fields). Each was read in full by a separate reader, every quote was
  then machine-checked against the filed text, and `absent` calls that an unfiled or
  incorporated document could contradict were re-scored `unclear`.
  (1) *XDT × Xpert Software* (2026): hosted AI inference, the whole bundle filed. No training
  on customer content, customer owns output, 90 days' notice before a model is retired,
  99.9% availability with credits as sole remedy, 72-hour incident notice, a cap of three
  months' fees, no vendor IP indemnity.
  (2) *QumulusAI order form* (2026; customer omitted): renewal increases limited to the
  greater of 3% or CPI-U, a 150% super-cap for indemnity, data and security, credits as sole
  remedy, 72-hour notice. No convenience exit on a committed order.
  (3) *SharonAI × Spochub* (2026): 99.95% with credits as sole remedy; a cap computed from
  the hourly rate; convenience exit only after 36 months, on six months' notice and a payment.
  (4) *Applied Digital × Together.ai* (2023): a GPU cloud's terms of service with the addendum
  one buyer obtained; Together AI, a vendor in the corpus, is the buyer here. 98.8% uptime,
  24-hour incident notice in the DPA. The filed text caps nothing for the vendor (scored
  `unclear`: a Service Agreement and order forms are not filed).
  (5) *Harell × Adaptive Biotechnologies* (2026): a hosting partnership with a named
  "Supercap" for access-control breaches; both amounts omitted.
  (6) *Brand Engagement Network × AFG* (2023; reseller): the vendor may train its AI models
  on customer and reseller data, perpetually, with no opt-out: a signed `permitted` case
  with the clause in full.
  (7) *Templum × Netcapital* (2022): 99.5% availability, credits as sole remedy, a cap of one
  year's licence fee with nothing carved out, a renewal escalator of the greater of CPI + 3%
  or 5%.
  (8) *Fireblocks × NovaBay* (2026): 12-month fees cap, 72-hour breach notice, 30 days'
  notice to stop renewal.
  (9) *Prevail InfoWorks × BriaCell* (2023): 99.9% availability with credits that are not the
  sole remedy, a 12-month cap and a 36-month super-cap for privacy and security breaches,
  customer convenience exit on 30 days.
  *Relativity × KLDiscovery* now also draws on the order, signed master terms and signed DPA
  filed with a 2023 10-Q (`also_read`): DPA and breach notice move to `present`, auto-renewal
  and convenience termination to `absent`; service levels and beta terms stay `unclear`.
  Limits: these are cases found by searching for particular wording, so they say nothing
  about how common a term is. The EDGAR searches behind them are in
  `references/corpus-roadmap.md`.

- **v0.21.0** (2026-12-01) — five more SEC-filed agreements (25 → 30 cases). No position
  added or changed. Same method: read in full, every quote checked against the filed text,
  inferred calls re-scored `unclear`.
  (1) *CoreWeave × Meta* (2023; 10-Q 2025): the third buyer on CoreWeave's form, after
  Microsoft and OpenAI. Mutual cap and a second cap for privacy and security breaches, both
  amounts omitted.
  (2) *IREN × Microsoft* (2025; `buyer-paper`): a second Microsoft statement of work, beside
  Nscale's. Cap amount omitted; a fixed five-year non-cancellable commitment; the statement
  of work switches off most of Microsoft's standard purchase terms.
  (3) *Tavus × Earlens* (2026): the first AI-native vendor's customer paper found as an
  exhibit. Mutual cap of 12 months' fees, no training on customer data, customer owns
  output, 48-hour breach notice, no output IP indemnity.
  (4) *NTT DATA × Graphic Packaging* (2023, unredacted): IT outsourcing. Mutual cap of 12
  months' charges, which the vendor must refresh once damages pass 65% of it.
  (5) *Navitaire × Spirit Airlines* (2007, amended to 2010, refiled 2024): hosted software.
  Mutual fixed cap of USD 200,000.

- **v0.20.0** (2026-12-01) — five SEC-filed agreements found by searching for liability-cap
  wording (20 → 25 cases). No position added or changed. Same method: read in full, every
  quote checked against the filed text, inferred calls re-scored `unclear`.
  (1) *Google × Uber* (Google Maps, 2015; S-1 2019): mutual cap of the lesser of 12 months'
  fees or USD 15,000,000. Not linked to the Google Cloud Platform record (different product).
  (2) *Castlight Health × Anthem* (2015, amended 2019; `buyer-paper`): the 2015 cap of three
  times amounts paid was replaced in 2019 by a mutual USD 20,000,000 cap; indemnities,
  including for security breach, sit outside it.
  (3) *Relativity × KLDiscovery* (2023, unredacted): each 12-month period's fees, with three
  times the order's fees for data-breach claims.
  (4) *Marqeta × Square* (2016, amended to 2023): fees earned in the prior 12 months.
  (5) *Backblaze × CoreWeave* (2026): a "General Cap" and a second cap for security and data
  processing, both with their figures omitted.
  These were found BY their cap wording, so they say nothing about how often a cap is absent.

- **v0.19.0** (2026-11-30) — six more SEC-filed signed agreements (14 → 20 cases). No
  position added or changed. Read the same way as v0.18.0: in full, every quote checked
  against the filed text, inferred calls re-scored `unclear`.
  (1) *CoreWeave × Microsoft* (S-1, 2025): the same CoreWeave form as the OpenAI agreement,
  nearly unredacted. Mutual cap of six months' fees, with a twelve-month cap for security and
  data-protection breaches and a 48-hour incident notice.
  (2) *Nscale × Microsoft* (S-1, 2026; `buyer-paper`): a statement of work on Microsoft's
  purchase order terms. Mutual cap of one fifth of the service fees, a further equal cap for
  indemnities, no termination for convenience, and no AI training on Microsoft material
  without consent.
  (3) *Palantir × Wejo, Energy Vault and Voyager* (2021-2025): the cap is the greater of 12
  months' fees or a fixed floor — USD 50,000 for Energy Vault, USD 5,000,000 for Voyager.
  Wejo's liability, indemnity and IP sections are blacked out in the filed page images.
  (4) *Salesforce × Veeva* (2010 agreement, amendments to 2016, refiled 2026): a reseller
  deal; the cap formula is omitted.
  Fiserv's master agreements with banks were found and left out for now; see the second
  search table in `references/corpus-roadmap.md`.

- **v0.18.0** (2026-11-30) — SEC-filed signed agreements. No position added or changed; ten
  cases added to the SIGNED AGREEMENTS layer (4 → 14).
  (1) *EDGAR survey*: run under the SEC's rules for automated access (declared contact, under
  2 requests a second, cached, `robots.txt` paths only) — see "EDGAR survey (2026-11-30)" in
  `references/corpus-roadmap.md`. `scripts/edgar_client.py`
  carries those rules and reads the contact from `EDGAR_USER_AGENT`.
  (2) *Ten exhibits read in full*, each quote checked mechanically against the filed text:
  Google Cloud × Block.one, Snap, Planet Labs and Workiva; AWS × VTEX (pricing addendum
  only); Salesforce × nCino (a reseller agreement); CoreWeave × OpenAI, Cerebras × OpenAI,
  Akamai × Anthropic and Nscale × Anthropic (the AI provider is the buyer). All nine
  agreements that include liability terms carry a mutual cap. The formula is fully readable
  in two (Block.one: greater of 12 months' fees or the annual commitment; Workiva: 12 months'
  fees), partly in three (Snap: lesser of an omitted sum or 12 months' fees; Planet Labs:
  fees over an omitted window; nCino: greater of an omitted sum or 12 months' fees) and
  wholly omitted in the four AI-compute agreements.
  (3) *Redaction rule*: a clause whose figure is omitted is `present` with the omission mark
  kept in the quote; `cap_basis: redacted` where the formula is omitted; anything that could
  sit behind an omission or in an unfiled schedule is `unclear`. Calls the readers made by
  inference were re-scored `unclear` on review.
  (4) *New kind* `buyer-paper` (Nscale × Anthropic reads as the buyer's terms); records with a
  `filing` block are labelled "SEC-filed exhibit" with the filing year in query output and
  the workbench.

- **v0.17.0** (2026-11-29) — SLA detail. Index 165 → 169 positions (four vendor positions
  added; every other position unchanged). This release also covers the three unversioned
  entries below it (named vendors, Microsoft, DPA and SLA reading).
  (1) *SLAs resolved*: HubSpot (Product Specific Terms), Google Cloud (Compute Engine SLA),
  Intric, MongoDB (Atlas SLA) and Workday (Universal SLA policy) read from the vendors'
  sites; quantified SLA is now 22.6% (14 of 62). Still unclear: GitHub (the Enterprise SLA
  page refuses the request), Sourcegraph (see below), OVHcloud and WP Engine (hosts not
  allowed).
  (2) *Four SLA detail fields*, recorded only where an SLA is present and enforced by the
  builder: uptime percentage, maximum credit as a share of monthly fees, a termination
  right for repeated failure, and plan coverage. New positions `vendor-sla-uptime-magnitude`,
  `vendor-sla-max-credit-magnitude`, `vendor-sla-termination-right` and
  `vendor-sla-plan-scope`, each conditional on a present SLA. With 14 SLAs all four are
  below the gate and answer as named cases: 99.5% (Berget AI, Intric), 99.8% (Datadog),
  99.9% (Atlassian, Workday), 99.95% (HubSpot, Sana, Twilio), 99.99% (37signals, AWS,
  Google Cloud, Microsoft, Sinch Email), 99.995% (MongoDB). Maximum credits run from 10%
  (Twilio) to 100% (AWS, Google Cloud, Microsoft, MongoDB, Intric); three SLAs state no
  percentage. Only Datadog gives a termination right. Four SLAs cover named plans only
  (Atlassian, 37signals, Berget AI, MongoDB).
  (3) *Core-service rule* (harvest protocol): a vendor with one SLA per service is scored
  on its core service's SLA, named in `sla_document` — EC2 for AWS, Compute Engine for
  Google Cloud, Virtual Machines for Microsoft, the APIs SLA for Twilio, Atlas for MongoDB.
  The percentages are therefore one named commitment per vendor, not the vendor's range.
  (4) *Named cases on every surface*: a gated stratum now shows, in the text query, `--json`
  and the workbench alike, only the vendors that carry the term or the value each states.
  (5) *Spot-check of "absent"*: the legal pages of nine vendors scored as having no SLA
  were searched for a standalone SLA (Zendesk, Okta, Databricks, Stripe, Linear, Miro, fal,
  OpenRouter, Cloudflare). One was found: Cloudflare publishes an Enterprise SLA that its
  self-serve agreement, the document on record, does not reference. `absent` therefore
  means the scored document neither contains nor references an SLA, not that the vendor
  offers none on any plan. The check was a link search of legal pages, not a full search.
  (6) *Found in passing*: the Sourcegraph record's address now redirects to newer terms
  that no longer mention SLAs; that July record is due a full re-harvest.

- **Vendor supplements, second pass** (2026-11-29; no version bump). DPAs read for fifteen
  more vendors: Amazon Web Services, Zendesk, Okta, Datadog, Sourcegraph, Plausible,
  Cloudflare, Google Cloud, Miro, Linear, Better Stack, fal, OpenRouter and xAI from the
  vendors' own sites, and 37signals from its public policies repository (with its Basecamp
  Big SLA). All fifteen commit to breach notification; five state a deadline (48 hours:
  Zendesk, Plausible, xAI; 72 hours: Sourcegraph, OpenRouter). Breach-notification
  commitment is now 66.7% (38 of 57), with 9 records still unclear, so the reading effect
  described in the entry below is largely worked through: 57 of the 66 assessed records now
  rest on a read document. The 19 `absent` records are terms that are silent and reference
  no DPA. The deadline distribution has 13 values and stays below the reporting gate.
  Quantified SLA 15.8% (9 of 57). `ota_sync.py` now verifies against the archive only the
  quotes the archive can hold: a quote cited from a supplement fetched from the vendor's
  own site is outside the pin and rests on the record's `supplements` entry (source, date
  read). `verify` is clean at 50 pinned records.

- **Vendor supplements and Microsoft** (2026-11-29; no version bump — vendor corpus 67 → 68,
  positions unchanged). (1) *DPAs and SLAs read*: fields left `unclear` because the answer
  sat in an unread document were resolved for eleven vendors — live from the vendor's site
  for Atlassian (DPA, SLA), HubSpot, DocuSign, MongoDB, Stripe, Databricks (DPAs), Twilio
  (DPA, APIs SLA) and Amazon Web Services (Compute SLA); from the Open Terms Archive for
  Sinch Email, OVHcloud and WeTransfer (DPAs, pinned as supplements). Each is recorded under
  the record's `supplements` with its date, and every new quote carries `quote_source`.
  All eleven DPAs commit to breach notification; three give 72 hours (Atlassian, HubSpot,
  Databricks) and Stripe gives 48 hours for GDPR data only (not recorded as a general
  deadline). (2) *Microsoft added*: the Microsoft Customer Agreement (United States sample,
  March 2023) read in full, with its DPA and consolidated SLA searched for the fields they
  govern; scored enterprise. (3) *What moved*: breach-notification commitment 38.7% (n=31)
  → 54.8% (n=42); quantified SLA 7.7% (n=52) → 14.3% (n=56). Both rises are partly a
  reading effect, not a market shift: a record leaves `unclear` only when its DPA or SLA is
  read, every DPA read so far contains a notification duty, and 24 records are still
  unclear on that field — so the figure is a floor on the vendors read, and will keep rising
  as more supplements are read. Other vendor figures moved by Microsoft's one record only.
  (4) *Tried and not obtained*: see the candidates table above. `ota_sync.py pin` was re-run
  (50 pinned, 47 verified, no pinned version changed) and `verify` is clean.

- **Data audit follow-up** (2026-11-29; no version bump — one vendor record and one
  categorical count changed, no other figure moved). (1) *Evernote re-harvested*: re-running
  `ota_sync.py verify` and `changes` against both archive collections found all 50 pins
  intact and one record whose cited language had moved (Evernote, 2026-10-02 version). The
  current terms (self-dated 1 October 2026) were read in full and the record replaced and
  re-pinned (8/8 quotes verified). Arbitration and the early-access carve-out are still
  present, in new wording — the arbitration agreement now reaches only users in the United
  States or otherwise under the Federal Arbitration Act; the terms now commit not to train
  AI on what users give to or receive from AI features, so `vendor-customer-data-training`
  moves one vendor from not-addressed to no-training (31 / 11 of n=59); the Brazil
  governing-law variant is gone. (2) *Named vendors*: `build_index_vendor.py` now writes the
  vendor names behind every count and each vendor's quote; the query engine, `--json` and
  the workbench show them (see Methodology). The vendor block of the index was rebuilt from
  `vendor-corpus.yaml` and spliced in; every other corpus is byte-for-byte unchanged, and
  vendor statistics other than the one above are identical. (3) *Roadmap*: the verdict table
  in `references/corpus-roadmap.md` gained an outcome column, so it no longer reads as if
  LEDGAR were still gated.

- **Follow-up to v0.16.0** (2026-11-29; no version bump — positions and statistics
  unchanged). (1) *State addenda*: all 527 executed participating addenda under the two NASPO
  masters were downloaded and screened for a sentence capping the supplier's liability. 401
  have a text layer (126 are scans and unread). At least 36 of 204 readable addenda under the
  2026 master (9 States) and 32 of 197 under the 2016 master (16 States) add a cap although
  the master has none — e.g. Vermont at two times the order value or $5M, New Jersey at 2x
  the prior twelve months, Arizona at the greater of $1M or 3x, Illinois at 5x or $2M,
  Pennsylvania at the greater of $250,000 or twelve months' orders. Recorded per agreement as
  `state_addenda` with every distinct wording quoted, and printed under SIGNED AGREEMENTS on
  the liability-cap position. A text screen: counts are floors, and wordings were read as
  sentences, not in the context of each addendum. (2) *Texas DIR*: the State's standard-terms
  appendix was read for both contracts; no scored field changed, and each record now lists
  the absences checked against it, the further buyer terms it adds (termination for
  non-appropriation among them) and the standard protections each vendor negotiated away.
  (3) *Hygiene*: stale roadmap and candidate tables replaced with a status table;
  `requirements.txt`; a CI workflow that validates the index, runs the tests and checks the
  workbench.

- **v0.16.0** (2026-11-29) — LEDGAR as a declared-prevalence (floor) corpus, ACORD drafting
  precedents, and signed public-sector agreements. Index 140 → 165 positions across 6
  corpora; every pre-existing position is unchanged.
  (1) *LEDGAR* (`ledgar-2016-2019`, `measurement: declared`): 25 boilerplate and
  general-clause positions (counterparts, severability, entire agreement, notices,
  amendment, waiver, indemnification, confidentiality, force majeure, jurisdiction, jury
  waiver, survival, …) over 51,633 EDGAR EX-10 exhibits with at least 8 labelled provisions
  (72,605 in the file), with filing-year and contract-family strata. Three findings shaped
  the build. (a) The authors' share also holds the PRE-deduplication file; the well-known
  "clean" file drops verbatim-repeated provisions corpus-wide and roughly halves boilerplate
  rates (a paragraph headed exactly "governing law": 27% of contracts on the clean file, 45%
  on the raw one), so the builder uses the raw file. (b) The
  corpus folder's README carries an MIT licence (Copyright 2019 ZHAW), which is recorded as
  the licence string; exemplars ship with the EDGAR path of their source. (c) Some CUAD
  contracts are also in LEDGAR, which lets the floor gap be checked on the same documents.
  [Corrected in v0.25.1: this entry first reported 114 such contracts and gaps of 17–86%.
  The match was too loose — about 80 of the 114 pairs were different contracts sharing
  boilerplate. There are 29 genuine pairs, too few to size the gap for any concept.] All
  nine concepts CUAD also labels are withheld; what ships are provisions CUAD does not
  label, each carrying the floor caveat. Contract families come from heading signatures; on hand review the
  commercial family (n=1,507, the stratum to quote for commercial questions) was 24 of 30
  correct after the signatures were tightened (about 10 of 30 before). `data/ledgar-audit.json`
  holds consumed labels, the K=1/5/8 denominator sensitivity, the calibration table, the
  matched CUAD documents and the review.
  (2) *Floor-aware engine*: for a declared corpus the read is one-sided. At or above 60%
  the provision may be called standard; from 25% it is "at least common"; below that the
  read is FLOOR ONLY with no leverage call — never "minority position", and the resisting
  side never gets "strong ground". Applies to query, `--json`, `brief`, `list` (rows tagged
  FLOOR), cross-corpus lines and the workbench. The exemplar header now prints the corpus's
  own licence instead of a fixed "CC BY 4.0".
  (3) *ACORD drafting precedents*: `scripts/build_exemplars_acord.py` +
  `data/acord-query-map.yaml` → `data/acord-exemplars.yaml`: 83 clauses that attorneys rated
  4 or 5 stars for a mapped drafting query, on 34 positions (liability caps and carve-outs,
  IP indemnity, warranty disclaimer, MFN, renewal, TFC, restrictive covenants, …), including
  vendor positions that had no exemplar language. Printed as DRAFTING PRECEDENTS, apart from
  the statistics; a side file, so the index is untouched. CC BY 4.0.
  (4) *Signed agreements* (`data/signed-agreements.yaml`): negotiated outcomes beside the
  opening-paper figures. Texas DIR × Amazon Web Services (DIR-CPO-5172) and Texas DIR ×
  Oracle (DIR-CPO-5439) — the vendor's agreement as overridden by the State's contract, with
  quoted departures (Texas law and courts, no arbitration, AWS cap at the lesser of 12-month
  orders or $10M, Oracle cloud cap 2x fees with a 3x data-breach super-cap, security-breach
  indemnity, auto-renewal off, State audit rights). And the two NASPO ValuePoint cloud
  master agreements (2016: 24 suppliers; 2026-2036: 55 suppliers), read from the buyer's
  side, with a mechanical count of how many signed copies carry each quoted clause (e.g.
  24-hour breach notice in 46 of 55; no cap on supplier liability in the master terms).
  Printed as SIGNED AGREEMENTS with the same vendor's opening position where the corpus
  holds it. Individual cases: a test asserts they are never records and never counted.
  (5) *Looked at and not shipped*: the Stanford Material Contracts Corpus is CC BY-NC-SA,
  which fails this repository's licence rule; EDGAR full-text search works but exhibit
  downloads require a declared contact in the User-Agent, which was not supplied; the
  Texas DIR Workday contract is a reseller's implementation-services agreement, not Workday's
  subscription terms; UK G-Cloud and GSA were not pursued (supplier standard terms, not
  negotiated paper). Details in `references/corpus-roadmap.md`.

- **v0.15.0** (2026-11-28) — Vendor corpus: AI providers, field set v2, segments, reference
  forms. Corpus 34 → 67 vendors; index 128 → 140 positions (the 114 expert-annotated
  positions are carried over unchanged).
  (1) *Field set v2*: twelve AI-era and operational fields — use of customer content for
  model training (categorical), AI-output ownership, IP indemnity over AI output, model/API
  deprecation notice, liability super-cap, quantified SLA, credits-as-sole-remedy,
  breach-notification commitment and deadline, suspension without notice, renewal price cap,
  beta carve-out. Assessed on 65 of 67 records; the other two (GitLab, Brevo — the archive
  does not hold the document the record cites) count as `not_assessed`, excluded and
  reported per position. AI-only fields and the SLA sole-remedy field are
  conditional positions (`not_applicable` + APPLICABILITY line). A commitment living in an
  unread DPA or SLA is `unclear`, never `absent`.
  (2) *Tranche 6 — 24 AI vendors* from `OpenTermsArchive/genai-versions` (archive-sourced,
  disclosed per record): OpenAI (Services Agreement), Anthropic (Commercial Terms), xAI
  (Enterprise terms), Mistral AI, Perplexity (API terms), DeepSeek (Open Platform terms),
  Meta Llama API, Fireworks AI, Together AI, Replicate, OpenRouter, fal, Berget AI, Sana
  (MSA), Jasper, Cursor, Cognition (Windsurf), Lovable, Bolt.new, Bardeen, Copy.ai, Scribe,
  Intric, Stability AI; DPAs and SLAs read as supplements where archived (OpenAI, Anthropic,
  Mistral, Perplexity, Berget, Sana, Jasper). Dropped for cause: SambaNova (the archived
  file is 2020 website terms), Replit and Wordtune (consumer terms that send business users
  to separate paper). Not harvested: consumer chat products and micro-vendors in the
  collection.
  (2b) *Tranche 7 — 9 enterprise vendors, live*: Amazon Web Services (Customer Agreement),
  Salesforce (Main Services Agreement), Databricks (MCSA), Stripe (Services Agreement),
  Twilio, DocuSign (MSA), MongoDB (Cloud Terms), Okta (MSA), Workday (Universal MSA,
  Americas) — fetched from the vendors' own pages after a repository environment allowing
  those hosts was approved. Atlassian, HubSpot and Zendesk re-harvested live in full on the
  same day. Tried and not obtained: Microsoft (agreement is served by a script-rendered
  viewer), Oracle (no document link resolved), Snowflake and Adobe (403 to the fetcher),
  SAP, ServiceNow, Notion (no usable page); Slack defers to the Salesforce agreement.
  Incorporated documents that were not read (AWS Service Terms, the vendors' DPAs and SLAs)
  leave the dependent fields `unclear`.
  (3) *Backfill and repairs*: field set v2 extracted for 28 existing records from the same
  document version each record already cites (pinned archive snapshot, or the vendor
  repository at its harvest-date commit). Zoom re-extracted in full from its pinned snapshot
  (the first harvest read a cut-off copy; the record is no longer truncated). Datadog
  re-harvested live.
  (4) *Strata*: every record carries `segment` (enterprise 14 / self-serve 33 / prosumer 20,
  classifying the document by a written rubric) and `ai_product` (26 AI providers).
  `segment-self-serve` clears n=30 and reports; the enterprise, prosumer and AI-provider
  strata are below the gate and return INSUFFICIENT.
  (5) *Provenance*: `ota_sync.py` handles several archive collections (clone identified by
  origin URL; `--ota-clone` repeatable) and pins supplements with the record. 50 of 67
  records pinned, 47 fully quote-verified; `verify` clean. Every new and backfilled quote was
  also checked mechanically against its source text before assembly, and a hand audit of the
  OpenAI, Anthropic, xAI, Lovable and Sana records against source found no wrong call.
  (6) *Reference forms*: `data/reference-forms.yaml` holds seven CC BY 4.0 standard forms
  (Common Paper CSA, DPA, AI Addendum, SLA, Software License, PSA; Bonterms Cloud Terms) at
  pinned commits. In-scope positions print under REFERENCE FORMS on vendor queries and in the
  workbench — context only; a test asserts no form is ever a record or in a denominator.
  (7) *What moved*: with n up, cap basis (n=59), governing law (n=62) and cap lookback
  (parsed n=49) clear the gate for the first time. The population changed, so core vendor
  figures are not comparable with v0.13.0 (e.g. arbitration 36% → 48%: AI and self-serve
  terms arbitrate more). First v2 reads: suspension without notice 100% (n=65), beta
  carve-out 53%, breach-notification commitment 39% (n=31; most other records are unclear
  behind an unread DPA), super-cap 9%, quantified SLA 8%, renewal price cap 3%; training:
  not-addressed 32, no-training 10, opt-out 9, opt-in 5, permitted 3 (n=59). AI-only
  positions remain gated (n=22-24). Known limits: Microsoft, Oracle, Snowflake, SAP,
  ServiceNow and Adobe are still absent; vendors' DPAs and SLAs are mostly unread, which is
  why breach-notification and SLA figures rest on small n.

- **v0.14.0** (2026-11-28) — Negotiation surface. The engine now reads a position from
  either side of the table (`query --posture ask|resist`), calls leverage, and prints
  counterparty-safe SAY / AVOID lines that carry framing words only. A BAND EDGE flag marks
  intervals that span the 25% or 60% framing line, and framing then uses the band that
  concedes more. New commands: `check` (a proposed number against a distribution, or a
  formulation against a categorical breakdown, using index statistics only) and `brief`
  (an issues list in one ranked, gated read; unsupported rows stay as explicit holes; exit
  5). Resolution gained exact-description matching, a word-order-free fallback, figures on
  AMBIGUOUS lists and DID YOU MEAN pointers. `scripts/build_workbench.py` generates
  `workbench/market-workbench.html`, a self-contained offline page (market map, reading
  pane, deal sheet) fed by the `--json` payload builder so gated strata ship without
  figures; an estate-joined build adds a private "Your book" lens and cannot be written to
  the shipped path. `tests/` pins the gates. Index and statistics unchanged.

- **v0.13.0** (2026-08-28) — P7 Open Terms Archive provenance and time layer.
  `scripts/ota_sync.py` pins vendor-corpus records to commits of
  `OpenTermsArchive/contrib-versions` (curated map in `data/ota-service-map.yaml`): the
  version in force on the record's harvest date is resolved and every evidentiary quote
  re-verified against that snapshot (whitespace/punctuation-insensitive matching; `...`
  elisions and `[bracket]` insertions treated as non-verbatim). Result: 26 of 34 records
  pinned — 23 `verified`, 1 `partial` (Brevo: the archive last tracked Sendinblue's 2024
  page, the record describes the 2026 live page), 2 `no-match` (GitHub Corporate Terms and
  GitLab Subscription Agreement are not the consumer ToS the archive tracks — the pin
  anchors the vendor, not the record's quotes). Verification exposed 8 pre-existing quotes
  with transcription artifacts (editorial locators, "(s)", bracket insertions, a broken
  word); repaired to verbatim snapshot text. `verify` re-runs all pins as the corpus's
  reproducibility check; `changes` bisects each file's history to the first version where
  a cited quote stops matching (validated against Cloudflare's 51-version history:
  2021 language correctly traced to its 2023-05-10 rewrite) and prints per-vendor, dated,
  quote-anchored change events with an explicit no-corpus-wide-rate rule. Curated
  expansion: sourcehut harvested from its archive snapshot (source disclosed; +1 vendor,
  n=34); AWS (Service Terms supplement, not the Customer Agreement), IBM Cloudant (ibm.com
  website terms) and Scalingo (stub files) screened and rejected — the contrib collection
  tracks almost no genuine B2B customer agreements beyond the vendors already held, which
  confirms the roadmap's population caveat. WP Engine discovered under "WPEngine" and
  fully verified (9/9). Vendor corpus block gains `ota_pinned`/`ota_verified`; "not
  stated" governing law is excluded from the jurisdiction categorical rather than counted
  toward its gate.

- **v0.12.0** (2026-08-27) — P6 measurement-kind guard; index schema 1.2. `measurement` is a
  required per-corpus field validated by `merge_indexes.py` (rejects kindless and 1.1
  fragments, and census-flag/kind disagreement) and by `validate` on 1.2 indexes (pre-1.2
  indexes still load and display "unstated"). Query output names the kind on every CORPUS
  line and in `list`/`stats`; the cross-corpus block now separates same-kind lenses from
  OTHER MEASUREMENT KINDS; `--json` carries `corpus.measurement` and per-sibling
  `same_measurement`; `compare` names the market side's kind in text and JSON. Playbook
  write-back blocks gain `measurement`, and conditional positions (those with
  `not_applicable`, e.g. `maud-mae-dispro-*`) are written as `status: caution` with the
  conditional-denominator framing in the note, so the qualification travels with the figure
  into the playbooks. All 128 positions and both audit files reproduce byte-identically
  from source.

- **v0.11.0** (2026-08-27) — P5 corpus deepening; no new corpora, licences, or egress.
  CUAD: +15 presence categories (all remaining negotiation-relevant categories of the 41 —
  ROFR/ROFO/ROFN 16.7%, license grant 50.0%, covenant not to sue 19.6%, non-disparagement
  7.4%, third-party beneficiary 6.3%, ...), each with gold-span exemplars, plus
  `cuad-governing-law`: a jurisdiction categorical dictionary-classified from gold spans
  (longest-match-with-consumption, generic-parent dropping; n=420 single-jurisdiction
  contracts of 437 with a clause; 11 split-law and 6 unparsable excluded and counted;
  30-doc classifier audit appended to `cuad-parse-audit.json`). MAUD: +32 positions —
  the MAE carve-out taxonomy (economic 86.9%, political 91.5%, industry 96.7%, GAAP 98.0%,
  announcement 97.4%, market-price 91.5%, war/force-majeure 99.3%), per-carve-out
  disproportionate-impact qualifiers as CONDITIONAL presence positions (e.g. 99.2% of deals
  with an economic carve-out qualify it; denominator = deals with the carve-out,
  `not_applicable` reported per stratum, APPLICABILITY line in query output; the CSV's
  aggregate A/P/C disproportionate column reads 'No' for all 153 rows, is contradicted by
  the per-carve-out columns, and is excluded as a data artifact), FLS formulation, A/P/C and
  W/N/A/F carve-out scopes, FTR matching-rights periods (modal 4 business days) and
  limitations, fiduciary-exception board-determination trigger, constructive-knowledge
  basis, ordinary-course and negative-interim-covenant consent standards
  ('consent not to be unreasonably withheld' 89.5% / 97.4%). The MAUD builder now hard-fails
  if any mapped column is absent from the CSV. `COR standard (board determination only)` is
  deliberately not indexed (n=10 after annotation gaps — permanently below the gate).
  Aliases extended for all new positions; `governing-law` added as a cross-corpus concept
  (CUAD vs vendor lens). Acceptance checks: all 80 pre-existing positions, the ContractNLI/
  vendor/caps fragments, and the distribution parse audit reproduce byte-identically from
  source; `validate` clean; index 80 → 128 positions.

- **v0.10.0** (2026-08-25) — MAUD M&A corpus. `maud-v1`: 153 public-target US merger
  agreements (Atticus Project, CC BY 4.0; the annotations behind the 2021 ABA Public Target
  Deal Points Study), fetched via the `TheAtticusProject/maud` raw route (`data.zip` →
  `data/raw/main.csv`; builder hard-fails off 153 unique agreements). 23 deal-point
  positions: 11 presence (back-door MAE 40.5% [33.1–48.4]; MAE forward-looking standard
  79.7%; MAE 'prospects' 1.3%; pandemic carve-out 96.7% with COVID named 94.8%; projections
  carve-out 98.0%; change-in-law carve-out 99.3%; COR for Intervening Event 91.5%; no-shop
  representative liability 91.5%; ordinary-course pandemic carve-out 75.2%;
  past-practice qualifier 67.3%) and 12 categorical (matching rights modal 4 business days
  at 49%; tail period modal 12 months at 91%; antitrust RBE 85.0% with hell-or-high-water
  at 9/153; 'entitled to' vs 'entitled to seek' specific performance 136/14; constructive
  vs actual knowledge 85/68; consideration all-cash 90 / all-stock 39 / mixed 24).
  Deal-consideration strata (`all-cash` n=90, `all-stock` n=39); '(None entered)'
  annotation gaps excluded from denominators and reported per stratum; calibration notes
  pin the public-target scope and 2020-21 vintage (pandemic-era carve-out rates reflect
  that window). M&A alias set added; `ma-purchase-agreement-review` integration note — its
  MAUD-grounded playbook figures now trace to a queryable, CI-bearing source of truth.

- **Vendor tranche 5** (2026-08-25, post-v0.9.0; no version bump) — corpus grown 15 → 33 and
  **all ten vendor presence positions now clear the n≥30 gate** for the first time: unilateral
  amendment 96.9% [84.3–99.5], AS-IS disclaimer 96.9%, liability cap 80.7% [63.7–90.8],
  auto-renewal 75.0%, customer TFC 66.7%, DPA surfaced in terms 66.7%, publicity rights 56.2%,
  vendor IP indemnity 45.2%, arbitration 37.5%, class-action waiver 37.5%. Magnitude and
  categorical positions stay gated (parsed-n below 30) by design.
  Method: this session's gateway blocks vendor websites, so the tranche was harvested from
  `github.com/OpenTermsArchive/contrib-versions` (verbatim mirrors, sparse git checkout of 385
  services), per the harvest protocol with full-document local reads — every `absent` is
  grep-verified over complete text, every `present` carries a verbatim quote, and each record's
  `source` names the mirror path and the document's self-stated date. 18 vendors added: Miro,
  Linear, Sinch Email (Mailjet/Mailgun), Brevo, SurveyMonkey, OVHcloud, Better Stack, Tresorit,
  WP Engine, Hugging Face, Hygraph, HackerOne, Overleaf, IPinfo, Superhuman (formerly
  Grammarly), Vimeo, Evernote, WeTransfer. Candidates dropped for cause: AWS (archive holds
  Service Terms, not the Customer Agreement), Cloudant (2020 website terms), Scalingo (stub
  files), Wix (summary page only). Recorded caveats: the tranche adds prosumer-leaning vendors
  (Vimeo, Evernote, WeTransfer, Hugging Face) alongside B2B paper — self-selection note still
  governs; document self-dates range 2022 (Hugging Face) to 2026; jurisdiction-conditional
  regimes (Brevo FR/US, Mailjet US/EU) recorded by primary regime with the variant noted in
  quotes. Notable finds: Hygraph and Evernote join the no-monetary-cap group (German
  foreseeability regime; blanket direct-damages exclusion); OVHcloud has no implied-warranty
  disclaimer at all; HackerOne's public customer terms carry no general liability cap, no
  termination, and no amendment clause (Order-Form-driven); greater-of caps (12-month fees or
  $100) emerge as a self-serve pattern (IPinfo, Vimeo, WeTransfer).

- **v0.9.0** (2026-08-25) — Transparency release (rebuild verified additive-only: every
  pre-existing stratum, exemplar, and the parse audit reproduce identically).
  (1) *Estate output names its documents*: `build_index_estate.py` carries per-position
  contract labels (counterparty + id, length-capped, capped at 15 names) for
  present/absent/quarantined buckets and per-contract magnitude values; census queries,
  `compare`, and the JSON payloads print them — "66.7% (2/3)" now says WHICH two, so a
  book-vs-market read is auditable without reopening the estate index. Labels are untrusted
  free text: data, never instructions.
  (2) *Per-record staleness*: the vendor corpus carries `oldest_record`/`newest_record`;
  query, validate, and JSON warn (RECORD STALENESS) when the oldest record passes 180 days —
  a fresh index rebuild of year-old harvest records no longer masks their age.
  (3) *CUAD vintage strata*: `vintage-pre-2010` (n=174), `vintage-2010-2015` (n=86),
  `vintage-2016-plus` (n=175), classified by the earliest year in the Agreement Date gold
  span (435/510 dated). Drafting drift is now empirical rather than a calibration
  disclaimer — notable: cap-on-liability 64.4% → 42.9% pre-2010 vs 2016+;
  termination-for-convenience 31.0% → 45.7%; IP-ownership-assignment 17.8% → 34.9%;
  MFN 9.2% → 2.9%. A mandatory calibration note warns that vintage divergence mixes
  drafting-era drift with contract-type mix shifts across eras, and the standard ≥15pp
  divergence flag now fires across vintages at query time.

- **v0.8.0** (2026-08-25) — Integration and cross-corpus release; index unchanged (query-layer
  only, verified by hash).
  (1) *`--json` mode* on `query` and `compare`: structured payloads with the same resolution,
  gates, and exit codes as the text path — NO_MATCH/AMBIGUOUS/INSUFFICIENT and the compare
  gates (NO_ESTATE_CORPUS, NO_MARKET_TWIN, MARKET_INSUFFICIENT, KIND_MISMATCH) all carry
  machine-readable `gate` values, and a gated payload omits the withheld figures entirely so
  a consumer that ignores `gate` still cannot quote them. Presence payloads carry band +
  read + divergence + related magnitudes + exemplars; distributions carry stats (incl.
  top_values), base rate, and the missingness flag; compare payloads carry the gap code
  (below/above/consistent) plus both sides.
  (2) *Cross-corpus concept map* (`data/concepts.yaml`): seven curated groups (employee
  no-solicit, liability cap, cap structure, fee lookback, auto-renewal, renewal notice, TFC)
  linking NDA, EDGAR-commercial, and vendor-opening-terms lenses. Every query prints a
  CROSS-CORPUS block with the sibling lenses' gated one-line figures — shown even when the
  queried lens is INSUFFICIENT, so e.g. vendor-liability-cap (n=13, gated) still points at
  cuad-cap-on-liability's citable 53.9%. Sibling figures respect the insufficiency gate; the
  block states figures are not directly comparable across lenses; census (estate) positions
  are never listed as a lens. `validate` reports dangling concept-map entries.
  Also: compare's estate-side resolution and gap-read texts factored into shared helpers so
  the text and JSON paths cannot drift.

- **v0.7.0** (2026-08-25) — Output quality release; full index rebuild from freshly fetched
  corpora (ContractNLI 607 / CUAD 510 verified; all statistics, gates, and the parse audit
  reproduce identically — the rebuild adds fields, it changes no figures).
  (1) *Alias retrieval layer*: `data/aliases.yaml`, a curated vocabulary mapping the phrasings
  lawyers type ("limitation of liability", "LoL", "non-solicit", "evergreen", "TFC", "MFN",
  "subpoena") to position ids — previously "limitation of liability" returned NO MATCH, a
  retrieval failure indistinguishable from an honest out-of-corpus refusal. Aliases affect
  resolution only; shared aliases resolve AMBIGUOUS, which doubles as cross-corpus discovery.
  `validate` reports alias entries targeting positions absent from the loaded index.
  (2) *Focal values*: all four distribution builders emit `top_values` (recurring magnitudes
  with counts, singletons excluded, top 6) and `query` prints a FOCAL VALUES line with shares —
  e.g. renewal notice: 30 days ×28 (27%), 90 ×24, 180 ×21, 60 ×17 — surfacing the anchor
  numbers that p25/p50/p75 hide.
  (3) *Exemplar overhaul*: spans are relevance-scored (stemmed-token overlap with the
  hypothesis, covenant-shape bonus, operative-clause bonus for negated modals and
  consent conditions, length penalty) instead of shortest-first — nda-18's non-circumvention
  and securities-rep spans are replaced by actual employee no-solicit covenants, and CUAD
  anti-assignment exemplars are the prohibition ("may not be assigned without prior written
  consent"), not the "null and void" consequence sentence. Exemplars are stratum-tagged with
  guaranteed per-stratum coverage where candidates exist, and the query engine lists the
  active stratum's exemplar first. CUAD presence positions gain exemplars from gold spans
  (positions with exemplars: 17 → 37).

- **Optimization review** (2026-08-25; no version bump — index schema and figures unchanged) —
  four fixes from a performance review of the shipped tooling, each reproduced before fixing:
  (1) `list` crashed (TypeError) on a joined estate index — census strata carry no Wilson CI by
  design but the coverage table formatted one unconditionally; census rows now print exact
  proportions tagged `(CENSUS, your book)`; (2) the insufficiency gate now applies to the `list`
  coverage table — presence rows below n=30 and distributions below parsed-n=30 print
  INSUFFICIENT instead of an ungated percentage/CI that could be quoted without ever hitting
  `query`'s gate (categorical rows keep raw counts, flagged); (3) the RELATED magnitude-twin
  line is resolved via the `source_presence_position` back-link instead of id spelling, so
  `cuad-notice-period-to-terminate-renewal` now surfaces `cuad-renewal-notice-magnitude`;
  (4) playbook write-back no longer drops a position-level caveat: `annotate_playbook.py apply`
  now propagates it into the block's `note`, demotes `status` to `caution` (the consumption
  rule that the qualification travels with the number), and carries `see_also` — previously a
  `cuad-cap-on-liability` block was `status: ok` with no note, letting redliners cite 53.9% as
  "has a cap" in exactly the way the caveat forbids. `validate` additionally requires an `all`
  stratum per position. Suggest→apply→strip round-trip re-verified comment-preserving.
- **Corpus survey** (2026-07-27, post-v0.6.0; no version bump — documentation only; originally
  labelled "P5" before the 2026-08-27 roadmap reassigned that number to corpus deepening) —
  identified and verified supplementary open-source contract sources; full evaluation in
  `references/corpus-candidates.md`, whose verdicts were later superseded by
  `references/corpus-roadmap.md`. From this session's sandbox (raw.githubusercontent.com
  and public-repo git clones reachable; Hugging Face, Zenodo, sec.gov, tosdr.org, and the
  Atticus site all blocked — probed, not assumed): MAUD data downloaded and measured (152
  contract texts, deal-point grid of 153 rows × 131 columns with 54 categorical expert-answer
  columns; the 152/153 discrepancy is recorded for the future builder's size check), ACORD
  downloaded and measured (114 queries, 3,931 clauses, ~126.6k attorney-rated pairs; data
  CC BY 4.0), Open Terms Archive PGA collection cloned (25 platform directories, ODC-By),
  Common Paper CSA/DPA confirmed CC BY 4.0, LexPredict samples confirmed CC BY-SA (flagged:
  ShareAlike friction, fallback only). Blocked-host candidates recorded for unblocked runs,
  with LEDGAR queued as the highest-value CUAD cross-validation; NC-licensed corpora (Pile of
  Law compilation, OPP-115) rejected against the quotable-exemplar rule. Index unchanged.

- **Vendor tranche 4** (2026-07-26, post-v0.6.0; no version bump) — corpus grown 10 → 15:
  Plausible Analytics, Cloudflare, Google Cloud Platform, Bitwarden, Zoom. This session's network
  policy blocks direct fetches of vendor websites (confirmed by probing curl and WebFetch against
  24 distinct vendor domains across infra/dev-tool/SaaS categories — uniform 403 at the gateway,
  not a per-site issue). Plausible was harvested from its own GitHub repo (like tranche 3); the
  other four had no vendor-maintained repo, so they were sourced from
  `github.com/OpenTermsArchive/contrib-versions`, a third-party archive that mirrors vendors'
  published terms verbatim — each record's `source` field discloses this distinction plainly, and
  it is not conflated with the vendor-repo sourcing of tranche 3. Zoom's mirrored snapshot cuts
  off before its Limitation of Liability and vendor-side IP indemnity sections; per the harvest
  protocol's truncation rule that record is `truncated: true` with those two fields plus
  customer-TFC marked `unclear` rather than guessed. First appearances in the corpus: two vendors
  (Plausible, Bitwarden) with a pure damages-exclusion and no monetary liability cap at all
  (joining 37signals); Google Cloud's cap is fees-lookback/12mo like most others. All vendor
  positions remain INSUFFICIENT-gated below n=30 by design.

- **Vendor tranche 3** (2026-07-26, post-v0.6.0; no version bump) — corpus grown 5 → 10:
  Sourcegraph, GitHub (Corporate ToS), Automattic/WordPress.com, Supabase, 37signals. This
  session's network policy blocked direct vendor-site fetches, so the tranche was harvested from
  vendor-maintained public GitHub repos (website/legal/docs sources — the vendors' own canonical
  files, read in full, so `absent` calls are grep-verified over complete text). Two caveats
  recorded per-record: this sourcing skews the tranche toward developer-tool vendors, and the
  37signals document (last updated 2023-01-06, repo marked unmaintained) may be superseded.
  First corpus variation appears: cap basis now splits 6 fees-lookback / 1 other / 1 greater-of;
  arbitration + class-action waiver present at 2/9 (Sourcegraph, Supabase); customer TFC 4/9.
  All positions remain INSUFFICIENT-gated below n=30, by design.

- **Index rebuild** (2026-07-26, post-v0.6.0; no version bump — schema unchanged) — full
  regeneration from freshly fetched corpora (ContractNLI 607 / CUAD 510 verified) with three
  magnitude-parser accuracy fixes, each re-audited against every changed document-level parse:
  (1) hyphenated word-numbers now parse ("one-year term", "three-year term") — renewal-term
  coverage 80%→85%, and two actively wrong parses corrected (initial term or notice period had
  been picked up where the hyphenated renewal term was missed); (2) day-denominated warranty
  durations convert to months, gated on a nearby "warrant\*" keyword so acceptance/rejection
  windows are not swept in — warranty parsed-n 21→35 (coverage 28%→47%, p25 12→3 months:
  90-day warranties were being systematically excluded; position now clears the n≥30 gate,
  missingness caution still applies); (3) a duration marked as a term length ("renew for
  successive periods of one (1) year", "successive one-year terms") is never taken as a notice
  period — removes term-length false positives near redacted or date-form notice figures
  (notice parsed-n 103→102: 2 wrong removed, 1 corrected, 1 recovered; percentiles unchanged).
  All presence positions, exemplars, and the cap-structure layer reproduce identically.
  vendor-governing-law now tallies by primary jurisdiction. Parse-audit log fixed to record the
  span that actually produced each value (it always logged the first span), and
  `cuad-parse-audit.json` regenerated with a fresh 100-row manual review (no inconsistent
  values; ~8 indeterminate from excerpt truncation) recorded in the cuad-v1 calibration note.

- **v0.6.0** (2026-07-26) — P1.1. Liability-cap structure layer: 11-class structural
  classification of CUAD cap spans plus a fee-lookback magnitude distribution, shipped as the
  `cuad-v1-caps` corpus. Material finding — only ~32% of documents CUAD tags as "capped" state a
  monetary ceiling; the presence position now carries an automatic CAVEAT and SEE ALSO so the
  53.9% figure cannot be cited as "has a cap". Manual spot-audit of 24 classifications (~88%
  correct) bundled. Also: categorical `market:` write-back, vendor corpus grown to 5 (Datadog).

- **v0.5.0** (2026-07-26) — P4. Playbook market: write-back: `annotate_playbook.py` with
  suggest (ranked candidates, never auto-applied), apply (ruamel round-trip preserving suite
  comments, idempotent replacement, status ok/caution/insufficient gating, report JSON), strip
  (tag-scoped clean reversal); consumption + curation rules in the write-back guide.

- **v0.4.0** (2026-07-26) — P3. Estate-index join: census-mode estate fragments with
  `market_twin` links, census-aware query display, `compare` command (presence gap reads vs the
  market Wilson CI; distribution median-vs-band reads), synthetic fixture for smoke tests.
  Estate fragments are session-scoped and never shipped in the bundled index.

- **v0.3.0** (2026-07-26) — P2. Vendor public-terms corpus: harvest protocol, quote-audited
  record schema, truncation-honesty rule, `build_index_vendor.py`, categorical position kind,
  bootstrap tranche (Atlassian, HubSpot, Zendesk, GitLab — GitLab recorded as truncated/unclear,
  exercising that path). Small-n gates active until the corpus crosses n=30.

- **v0.2.0** (2026-07-26) — P1. CUAD v1 corpus added: 20 presence positions with contract-type
  strata; 4 numeric magnitude distributions (renewal term p50 12mo; renewal notice p25/50/75
  30/90/180 days; initial term p50 36mo; warranty duration gated INSUFFICIENT at parsed-n 21)
  with parse coverage, plausibility bounds, and context-keyword parsing; index schema 1.1
  (multi-corpus) with legacy 1.0 adapter; merge_indexes.py; query engine rewritten for presence
  + distribution kinds with coverage and parsed-n gates; parse spot-audit bundled.

- **v0.1.0** (2026-07-26) — P0 baseline. ContractNLI index (17 NDA positions, 607 docs, 3
  strata), builder + query engine, Wilson CIs, insufficiency gate (n<30), stratum-divergence
  flag, clause-shaped exemplar extraction, negotiation-read bands aligned with the
  mutual-nda-redliner playbook's framing guidance (≥60% "standard", 25–60% "reasonable request",
  <25% "reasoned proposal").
