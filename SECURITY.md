# Security

## Reporting a problem

Please report a suspected vulnerability privately, through GitHub's "Report a vulnerability"
button on this repository's Security tab, and not in a public issue. Say what you found, how to
reproduce it, and what it affects.

## What is in scope

- The scripts in `scripts/`, including how they read index, estate and playbook files that a
  user supplies. Such a file is refused when its YAML aliases stand for more values than any
  real one holds, and what it says is printed one printable line at a time.
- `scripts/review_contract.py`, which reads a contract nobody vouches for (.docx, .pdf, .html,
  .txt). A file that makes it hang, exhaust memory, read or write outside its run folder, or
  carry text into the report as if it were an instruction is a security problem. Only the
  printable characters of the text are kept. What it reads from a model's answer is echoed on
  one line, only answers with a quote found in the text are compared, and a quote is printed
  on one line of at most 400 characters. The run folder is made for its user alone (mode 0700,
  files 0600) and is never written through a link.
- The offline workbench page, `workbench/market-workbench.html`. It is meant to make no
  network requests, to run no script but its own, and to keep the deal sheet in the browser;
  anything that breaks one of those promises is a security problem. Its content security
  policy forbids every request the page could make for something to load (a script, an image,
  a style sheet, a font, a frame, a fetch, a form) and names its one script by SHA-256, so a
  script that reached the page some other way does not run. Known and accepted:
  - A policy does not govern where a page may be taken or what may frame it, and one written
    in the file cannot say `frame-ancestors`. Following a link is a navigation the reader
    makes. If you host the page, send the same policy as a response header with
    `frame-ancestors 'none'` added, so no other site can show it inside a frame.
  - The deal sheets, the last eight pages opened and the display choices are kept unencrypted
    in the browser's local storage until they are erased. Anyone with the browser profile can
    read them. So can any other page of the same origin: opened from disk, that is other HTML
    files opened from disk in the same profile (in Chrome, all of them); hosted, it is every
    page at the same scheme, host and port. Host the page at an origin that serves nothing
    you do not trust, not beside other people's pages on a shared host. The page says this
    beside the deal sheet and in its footer, where one button erases all of it.
  - The policy travels inside the file, so it does not protect a copy someone has rewritten:
    whoever can change the script can change the policy with it, and a rewritten copy opened
    from disk could read the sheets a genuine copy kept. The checksum is the defence. Each
    release publishes the page's SHA-256 in `workbench/market-workbench.html.sha256`; take
    the checksum from this repository, never from whoever sent the file (`docs/workbench.md`, "Checking a
    copy").
  - A page built with `--fragment` carries no policy: the page that hosts it sets its own.
  - Following a link to a source (sec.gov, a vendor's site) is a visit to that site like any
    other; the page sends no referrer with it.
- The network clients. `scripts/edgar_client.py` and `scripts/harvest_edgar.py` (SEC EDGAR, also
  behind `verify_signed_quotes.py`); `scripts/fetch_raw_corpora.py` (GitHub);
  `scripts/vendor_second_reading.py`, whose `fetch` serves `vendor_tranche.py`,
  `vendor_reharvest.py` and the re-check scripts (vendors' own sites, by curl and by a headless
  browser; each address, and each redirect in turn, must be https on the standard port to a
  named public host); `scripts/vendor_gcloud.py`, `scripts/vendor_gsa.py` and `scripts/vendor_uk.py`
  (public procurement sites); `scripts/state_contracts.py` (the documents named in the procurement
  records of `data/signed-agreements.yaml`, under the same address rule, into a cache directory the
  caller names); `scripts/ota_sync.py` and `scripts/screen_absent_calls.py` (git,
  against a clone of the Open Terms Archive). They are run by the maintainer to build the data,
  not by a user asking a question: queries, the review and the workbench need no network.

A wrong figure, a misread clause or an out-of-date vendor record is a data problem, not a
security one: open an ordinary issue for those.

## Supported version

Only the latest release is maintained.
