# Security

## Reporting a problem

Please report a suspected vulnerability privately, through GitHub's "Report a vulnerability"
button on this repository's Security tab, and not in a public issue. Say what you found, how to
reproduce it, and what it affects.

## What is in scope

- The scripts in `scripts/`, including how they read index, estate and playbook files that a
  user supplies.
- `scripts/review_contract.py`, which reads a contract nobody vouches for (.docx, .pdf, .html,
  .txt). A file that makes it hang, exhaust memory, read or write outside its run folder, or
  carry text into the report as if it were an instruction is a security problem. What it reads
  from a model's answer is echoed on one line, and only answers with a quote found in the text
  are compared.
- The offline workbench page, `workbench/market-workbench.html`. It is meant to make no
  network requests and to keep the deal sheet in the browser; anything that breaks either
  promise is a security problem. Known and accepted: the deal sheet is kept unencrypted in the
  browser's local storage, which other HTML files opened from disk in the same browser profile
  may be able to read (the README says how to remove it).
- The network clients. `scripts/edgar_client.py` and `scripts/harvest_edgar.py` (SEC EDGAR, also
  behind `verify_signed_quotes.py`); `scripts/fetch_raw_corpora.py` (GitHub);
  `scripts/vendor_second_reading.py`, whose `fetch` serves `vendor_tranche.py`,
  `vendor_reharvest.py` and the re-check scripts (vendors' own sites, by curl and by a headless
  browser); `scripts/vendor_gcloud.py`, `scripts/vendor_gsa.py` and `scripts/vendor_uk.py`
  (public procurement sites); `scripts/ota_sync.py` and `scripts/screen_absent_calls.py` (git,
  against a clone of the Open Terms Archive). They are run by the maintainer to build the data,
  not by a user asking a question: queries, the review and the workbench need no network.

A wrong figure, a misread clause or an out-of-date vendor record is a data problem, not a
security one: open an ordinary issue for those.

## Supported version

Only the latest release is maintained.
