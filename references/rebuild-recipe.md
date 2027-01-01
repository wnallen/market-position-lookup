# Rebuilding the index

`SKILL.md` Step 3 sends you here. Only when asked. Moved from `SKILL.md` unchanged (v0.32.0).

Per-corpus builders emit schema-1.2 fragments (each corpus declares its measurement kind;
`merge_indexes.py` hard-fails on a fragment without one, and on a 1.1 fragment — rebuild it):

```bash
python3 scripts/build_index_contractnli.py --data-dir DIR --out /tmp/cnli.yaml
python3 scripts/build_index_cuad.py --cuad-json CUADv1.json --out /tmp/cuad.yaml
python3 scripts/build_index_vendor.py --corpus data/vendor-corpus.yaml --out /tmp/vendor.yaml
python3 scripts/build_index_cap_classes.py --cuad-json CUADv1.json --out /tmp/caps.yaml \
    --audit data/cap-class-audit.json
python3 scripts/build_index_maud.py --maud-csv maud/data/raw/main.csv --out /tmp/maud.yaml
python3 scripts/build_index_ledgar.py --jsonl sec_corpus_2016-2019.jsonl --out /tmp/ledgar.yaml \
    --audit data/ledgar-audit.json --cuad-json CUADv1.json     # 1.4 GB raw file, ~2 min
python3 scripts/merge_indexes.py /tmp/cnli.yaml /tmp/cuad.yaml /tmp/vendor.yaml /tmp/caps.yaml \
    /tmp/maud.yaml /tmp/ledgar.yaml --out data/market-index.yaml
# the twenty EDGAR corpora, the GSA frame and the G-Cloud sample are not fragments: splice them into the merged index, or it ships 236 short
python3 scripts/build_index_merger_edgar.py build --from-readings --into data/market-index.yaml
python3 scripts/build_index_ex10_edgar.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_terms.py build --into data/market-index.yaml   # after the line above: it reads that lens's relationships
python3 scripts/build_index_ex10_clauses.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_payment.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_indemnity.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_nondisparagement.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_coc_tfc_mfn.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_excl_uncap_transition.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_rare_clauses.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_licences.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_renewal_notice.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_tech_gaps.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_tech_gaps_2.py build --into data/market-index.yaml
python3 scripts/build_index_ex10_whole_read.py build --into data/market-index.yaml   # the two lines above read its readings for their recall
python3 scripts/build_index_nda_edgar.py build --into data/market-index.yaml
python3 scripts/build_index_private_edgar.py build --into data/market-index.yaml
python3 scripts/build_index_licdist_edgar.py build --into data/market-index.yaml
python3 scripts/build_index_rega_edgar.py build --into data/market-index.yaml      # after the lenses above: its see_also names their positions
python3 scripts/build_index_rega_edgar.py build --set licence --into data/market-index.yaml
python3 scripts/build_index_gsa.py build --into data/market-index.yaml             # not EDGAR: the GSA frame; its see_also names vendor positions
python3 scripts/build_index_gcloud.py build --into data/market-index.yaml          # not EDGAR: the G-Cloud 15 sample; its see_also names vendor positions
python3 scripts/query_market.py validate    # expect 426 positions across 28 corpora (124 vendors; 275 EX-10 relationships)
python3 scripts/build_exemplars_acord.py --acord-dir "ACORD Dataset & ReadMe (external)"
python3 scripts/build_workbench.py          # the shipped workbench must follow the index
python3 scripts/rebuild_check.py            # the whole recipe in a scratch copy, compared with what is shipped
python3 -m unittest discover tests          # gates still hold; workbench matches the index
```

`merge_indexes.py` writes only the fragments it is given, so the twenty-two `build --into` lines are
part of every re-merge. All twenty-two run from committed files with no network: `--from-readings` takes
the merger answers from `data/edgar-merger-readings.yaml`; without it the merger build
re-reads all 612 exhibits (EDGAR cache or network, declared contact required).

`tests/test_data.py` is the data audit: it recomputes every prevalence and Wilson interval,
checks that denominators plus reported exclusions account for every document, checks strata,
quartiles and focal tables against each other, checks vendor-record integrity (quote on every
`present`, no `absent` from a truncated read), and rebuilds the vendor fragment from
`vendor-corpus.yaml`. Set `MPL_CNLI_DIR`, `MPL_CUAD_JSON` and `MPL_MAUD_CSV` to the raw
corpora to also rebuild the expert-annotated positions from source and require an exact match.

Raw corpora are fetchable via GitHub raw routes (raw.githubusercontent.com — verified working
where codeload tarballs 403 behind some session gateways): ContractNLI as
`stanfordnlp/contract-nli` gh-pages `resources/contract-nli.zip`; CUAD as
`TheAtticusProject/cuad` `data.zip` (contains `CUADv1.json`); MAUD as `TheAtticusProject/maud`
`data.zip` (contains `data/raw/main.csv`). Each
builder hard-fails unless it sees the exact published corpus size (607 / 510 / 153). The CUAD builder
also writes a `.audit.json` of sampled magnitude parses — re-audit it manually after any parser
change and update the spot-audit calibration note. Bump this skill's version (the Version section of `SKILL.md`, mirrored
in `CHANGELOG.md`) on any release that changes shipped data, positions or engine
behaviour; bump the INDEX schema version only when the index format itself changes.
