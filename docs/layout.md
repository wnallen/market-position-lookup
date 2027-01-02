# Layout

What is where. Individual files describe themselves: each script opens with a docstring, and
each data file with a `what:` line, a header comment, or the fields that place it (a reading
names its `rubric:` and `reader:`, a manifest its `profile:` and `queries:`).

[Back to the README](../README.md)

```
market-position-lookup/
├── SKILL.md            # the skill definition
├── README.md, CHANGELOG.md, LICENSE, NOTICE, SECURITY.md, CONTRIBUTING.md
├── data/               # the index, and everything behind it
├── scripts/            # query, review, harvest and build
├── references/         # rubrics and guides the skill reads
├── docs/               # guides for people
├── workbench/          # the offline page and its SHA-256
├── review/             # a blind sheet for a person to check the adjudicators
├── tests/              # the gates, pinned; fixtures for the contract review
├── requirements.txt    # runtime and test dependencies
├── requirements-ci.txt # the same, at exact versions held to their SHA-256
└── .github/workflows/  # CI, and a weekly rebuild of the expert corpora from source
```

## `data/`

Files you will open:

| File | What it is |
|---|---|
| `market-index.yaml` | The shipped, merged index |
| `vendor-corpus.yaml` | Vendor harvest records |
| `signed-agreements.yaml` | Executed agreements: named cases, never counted |
| `reference-forms.yaml` | Standard forms (Common Paper, Bonterms): context, never counted |
| `aliases.yaml` | Lawyer phrasings mapped to position ids |
| `coverage-gaps.yaml` | Provisions no position measures, with the nearest positions |
| `concepts.yaml` | The same concept across corpora |
| `vendor-view.yaml`, `party-direction.yaml` | Which side a term favours (curated, no figures) |
| `workbench.yaml` | The workbench's layout (no figures) |

The rest follow a naming pattern, one set per corpus or reading:

| Pattern | What it holds |
|---|---|
| `*-manifest.yaml` | The documents a search listed: a frame, before anything is read |
| `*-readings.yaml` | A reader's answers and quotes, document by document |
| `*-second-readings.yaml` | The same documents read again, blind: a check, never counted |
| `*-calibration-readings.yaml` | The same reader on expert-labelled contracts |
| `*-audit.json` | The reader scored: agreement per field, what was indexed and withheld |
| `*-candidates.yaml`, `*-catalogue.yaml`, `*-sample.yaml` | Lists of what could be read, and what was drawn |
| `*-recheck.yaml`, `*-rescore.yaml`, `*-reharvest.yaml`, `*-tranche.yaml` | Later passes over the vendor corpus |
| `*-adjudication.yaml` | Disagreements read again by two adjudicators |
| `*-map.yaml` | Curated mappings (ACORD queries, LEDGAR headings, Open Terms Archive services) |

A few files fit neither table: `raw-corpora.yaml` pins the published corpora by commit and
SHA-256; `edgar-exhibit-redaction.yaml` and `edgar-filer-profile.yaml` hold the filing
covariates; `acord-exemplars.yaml` holds the drafting precedents; and the `*-screen.yaml`,
`*-tags.yaml` and `*-check.yaml` files are mechanical screens.

Prefixes name the source: `edgar-` (SEC filings), `ex10-` (the signed services and technology
agreements), `licdist-`, `rega-`, `nda-`, `merger-`, `private-`, `vendor-`, `gsa-`,
`gcloud15-`, `cuad-`, `ledgar-`, `acord-`.

## `scripts/`

| Script | Use |
|---|---|
| `query_market.py` | Every question of the index ([cli.md](cli.md)) |
| `review_contract.py` | One contract against the index ([review.md](review.md)) |
| `build_workbench.py` | Builds and checks the offline page ([workbench.md](workbench.md)) |
| `annotate_playbook.py` | Writes market figures into a playbook |
| `build_index_estate.py` | Builds an index of your own book, for `compare` |
| `build_index_*.py` | One builder per corpus or reading: usually `prepare`, `collect`, `build` |
| `merge_indexes.py` | Merges the fragments into the index |
| `rebuild_check.py` | The whole rebuild in a scratch copy, compared with what is shipped |
| `vendor_*.py` | Vendor harvests, re-checks and the public-buyer cases (`show` prints them) |
| `harvest_edgar.py`, `edgar_client.py`, `fetch_raw_corpora.py`, `ota_sync.py` | The network clients |

The remaining scripts are readers, screens and audits used by the builders.
[`references/rebuild-recipe.md`](../references/rebuild-recipe.md) runs them in order.

## `references/`

| File | What it is |
|---|---|
| `lens-routing.md` | Which positions answer which question, and what to say beside the figure |
| `workbench-guide.md` | What each view of the workbench holds |
| `rebuild-recipe.md` | The whole rebuild, in order |
| `vendor-harvest-protocol.md` | The per-vendor harvest and extraction rubric |
| `state-contracts-protocol.md` | The one way a public buyer's contracts are listed, chosen, read, checked and recorded |
| `playbook-writeback-guide.md` | The write-back workflow, block schema and citation rules |
| `*-rubric.md` | The fixed rubric a reader followed, one per reading |
| `example-estate-index.yaml` | A synthetic fixture for the estate join |

## `review/`

| File | What it is |
|---|---|
| `spot-check-sheet.csv` | The sheet: two answers per cell, unlabelled; fill `your_answer` |
| `spot-check-key.csv` | Which answer is the reader's; open it only after the sheet is filled |
| `spot-check-model-read.csv` | A model's pass over the same sheet, for comparison |
| `cuad-clauses.md` | The full CUAD clause behind each row |
