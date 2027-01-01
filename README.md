# market-position-lookup

Empirical "what's market?" engine for contract provisions. Answers prevalence questions from a
bundled, reproducible index with Wilson 95% confidence intervals, strata, verbatim exemplar
language, and a hard insufficiency gate — so a market claim quoted in a negotiation traces to a
dataset run, not to model recall. It ships as a Claude Skill of the same name.

> **Disclaimer**
>
> This tool is provided for informational and workflow-support purposes only and does not
> constitute legal advice. Its outputs are statistical summaries of public corpora and may be
> incomplete, outdated, or inapplicable to any particular transaction. No attorney–client
> relationship is created by its use. Outputs must be reviewed by a qualified attorney before
> being relied upon or communicated to any counterparty. Empirical prevalence is not a legal
> standard and does not establish reasonableness, enforceability, or fitness of any provision.

## Install

Needs Python 3 (CI runs 3.12) and two packages:

```bash
git clone https://github.com/wnallen/market-position-lookup
cd market-position-lookup
pip install -r requirements.txt    # PyYAML; ruamel.yaml only for scripts/annotate_playbook.py
python3 scripts/query_market.py validate
```

- **No network needed.** The index is bundled, so queries and the workbench run offline.
- **Harvest and rebuild scripts do fetch.** The EDGAR ones refuse to run until
  `EDGAR_USER_AGENT` is set to your own name and contact email.

### As a Claude Skill

- Keep the folder whole: `SKILL.md` at its root, with `data/`, `scripts/` and `references/`
  beside it.
- Add it wherever your Claude product loads skills from. For Claude Code that is a
  `market-position-lookup/` folder under `.claude/skills/`.
- Keep the folder's name, which is the skill's and the repository's. Where skills are mounted
  under `/mnt/skills` the skill finds its own scripts by it. Elsewhere it falls back to
  looking for `scripts/query_market.py` under the working directory and `~/.claude/skills`.

## Quick start

```bash
Q=scripts/query_market.py
python3 $Q query "non-solicit"                       # lists each lens with its figure
python3 $Q query "audit rights" --context signed     # one kind of agreement
python3 $Q check cuad-renewal-notice-magnitude "45 days"     # is THIS number market?
python3 $Q vendor "Salesforce"                       # one vendor's paper: where to push
python3 $Q brief --ask "audit rights" --resist "non-compete" # several issues, ranked by leverage
python3 $Q gaps                                      # what the index does not measure
```

Three ways in:

| You want to | Use | Guide |
|---|---|---|
| Ask about a provision, a number or a vendor | `scripts/query_market.py` | [docs/cli.md](docs/cli.md) |
| Check one contract for off-market terms | `scripts/review_contract.py` | [docs/review.md](docs/review.md) |
| Browse the whole index and build a deal sheet | `workbench/market-workbench.html`, opened in a browser | [docs/workbench.md](docs/workbench.md) |

## What the index holds

426 positions across 28 corpora, as built on 2027-01-01. `python3 scripts/query_market.py
stats` prints the current list.

| Agreements | Source | Size | How it was read |
|---|---|---|---|
| NDAs | ContractNLI | 607 | Expert labels |
| Deal NDAs, 2022 on | EDGAR tender-offer exhibits | 143 | Model, checked against ContractNLI |
| Commercial contracts | CUAD | 510 | Expert labels |
| Commercial contracts, 2016-2019 | LEDGAR | 51,633 | Clause headings: a floor, never an estimate |
| Signed services and technology, 2022 on | EDGAR `EX-10` exhibits | 275 | Model, checked against CUAD or a second reader |
| Signed licence and distribution, 2022 on | EDGAR `EX-10` exhibits | 242 | Model, checked against CUAD |
| Regulation A issuers' contracts, 2022 on | EDGAR `EX1A-6` exhibits | 62 and 38 | Model, checked against CUAD |
| SaaS and AI vendors' published terms | Vendor sites, Open Terms Archive | 124 | Model, every call backed by a quote |
| Federal supplier agreements | GSA schedule | 287 | Model, with a blind second reading |
| UK public-sector SaaS terms | G-Cloud 15 | 120 | Model, with a blind second reading |
| Public-target mergers | MAUD | 153 | Expert labels |
| Mergers, 2022 on | EDGAR `EX-2` exhibits | 612 | Fixed patterns, checked against MAUD |
| Private-target purchases, 2022 on | EDGAR `EX-2` exhibits | 139 | Model, no expert check |

Beside the figures, and never counted in them:

- signed agreements from procurement records and SEC filings (named cases);
- Common Paper and Bonterms standard forms (reference points);
- ACORD attorney-rated clauses (drafting precedents).

## How to read a figure

- **Interval.** Every prevalence comes with a Wilson 95% interval.
- **Stratum.** A figure is for one slice of one corpus. Corpora are never blended; the same
  point in another corpus is shown beside it as a separate lens.
- **Insufficiency gate.** A slice with fewer than 30 documents returns INSUFFICIENT and no
  figure.
- **Measurement kind.** Each figure says how it was read and checked. A model-read figure
  never prints HIGH confidence on sample size alone.
- **Known gaps.** A provision nothing measures returns KNOWN GAP with the nearest positions,
  not a guess.
- **Filed is not signed, and opening paper is not a deal.** SEC exhibits skew to material
  contracts; vendors' published terms are where a negotiation starts.

[docs/methodology.md](docs/methodology.md) has each corpus, check and limit in full.

## Layout

```
market-position-lookup/
├── SKILL.md        # the skill definition
├── data/           # the index, and the readings and audits behind it
├── scripts/        # query, review, harvest and build scripts
├── references/     # rubrics and guides the skill reads
├── docs/           # guides for people
├── workbench/      # the offline page and its checksum
├── review/         # a blind sheet for a person to check the adjudicators
└── tests/
```

[docs/layout.md](docs/layout.md) explains what is in each folder.

## More

- [docs/methodology.md](docs/methodology.md): corpora, statistics, gates and limits.
- [docs/corpus-candidates.md](docs/corpus-candidates.md): sources considered, shipped,
  open and declined.
- [`CHANGELOG.md`](CHANGELOG.md): every release, with the figures that moved. Everything on
  the original roadmap has shipped.
- [`SECURITY.md`](SECURITY.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Licence and third-party content

Copyright (C) 2026 Warren Allen. The original work in this repository (the code, the skill
definition, the documentation, the rubrics, the curated maps and the selection and arrangement
of the data files) is free software under the GNU Affero General Public License, version 3 only
(`AGPL-3.0-only`): see [`LICENSE`](LICENSE). You may use, modify and redistribute it on those
terms; if you distribute a modified version, or let others use one over a network, you must
offer them its source under the same licence. It comes with no warranty.

No rights are claimed in third-party content. The datasets, filed agreements, vendor terms and
standard forms that the index measures and quotes belong to their own owners and stay under
their own terms; the AGPL does not cover them, and where an owner has granted no licence this
repository grants none. [`NOTICE`](NOTICE) lists each source, its licence and what was changed.
