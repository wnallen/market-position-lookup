# Security

## Reporting a problem

Please report a suspected vulnerability privately, through GitHub's "Report a vulnerability"
button on this repository's Security tab, and not in a public issue. Say what you found, how to
reproduce it, and what it affects.

## What is in scope

- The scripts in `scripts/`, including how they read index, estate and playbook files that a
  user supplies.
- The offline workbench page, `workbench/market-workbench.html`. It is meant to make no
  network requests and to keep the deal sheet in the browser; anything that breaks either
  promise is a security problem.
- The network clients (`scripts/edgar_client.py`, `scripts/harvest_edgar.py`).

A wrong figure, a misread clause or an out-of-date vendor record is a data problem, not a
security one: open an ordinary issue for those.

## Supported version

Only the latest release is maintained.
