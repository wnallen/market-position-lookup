# Playbook `market:` Write-Back Guide (P4)

Annotates the playbook suite with empirical market blocks so the redliners can cite data in
Word comments and playbook review can see which declared positions are aggressive vs market.
Requires `ruamel.yaml` (`pip install ruamel.yaml --break-system-packages`) — round-trip edits
preserve the suite's hand-written comments.

## Workflow (three deliberate stages — matching is never automatic)

```bash
# 1. Propose: find every position record (same H1/H2/H3 heuristics as
#    playbook-drift-auditor) and rank candidate market positions per record.
python3 scripts/annotate_playbook.py suggest --suite <suite_dir> \
    --index data/market-index.yaml --out mapping-skeleton.yaml

# 2. Curate (human or explicit user sign-off in chat): for each entry, set
#    market_position to ONE id, pick the stratum, or leave null to skip.
#    Candidates are suggestions, not decisions — a wrong mapping silently
#    poisons every future redline comment.

# 3. Apply: writes annotated COPIES (originals untouched) + a JSON report.
python3 scripts/annotate_playbook.py apply --suite <suite_dir> \
    --index data/market-index.yaml --mapping mapping.yaml --out-dir <annotated_dir>

# Refresh after an index rebuild: re-run apply (idempotent — blocks are replaced).
# Remove all blocks: annotate_playbook.py strip --suite <dir> --out-dir <clean_dir>
```

## Block schema

```yaml
market:
  source: market-position-lookup     # ownership tag — strip only removes blocks with this tag
  as_of: "2026-07-26"                # index build date; staleness is visible
  position: cuad-cap-on-liability
  corpus: cuad-v1
  stratum: all
  kind: presence                     # presence | presence-nli | distribution | categorical
  measurement: expert-annotated      # how the number was measured (schema 1.2): expert-annotated
                                     # | model-extracted | census | declared | change-event —
                                     # never compare or blend figures across different kinds
  n: 510
  prevalence: 0.5392                 # presence kinds; entailed-share for NLI
  wilson95: [0.4958, 0.582]
  # distribution kinds instead carry: unit, p25, p50, p75, coverage
  status: ok                         # ok | caution | insufficient
  note: "..."                        # present when status != ok, and for vendor-corpus blocks
  disclaimer: "NOT LEGAL ADVICE ..." # in every block, whatever its status: the query engine's line
```

## Consumption rules (for the redliner skills)

- Cite **only `status: ok`** blocks in outward-facing comments. `insufficient` blocks exist to
  show the position was checked and the data cannot support a figure — never quote their `n`.
- `caution` blocks may be cited only with the note's qualification included.
- Citation template for comments:
  *"Empirically, this provision appears in {prevalence:.0%} of {corpus description}
  (95% CI {lo:.0%}–{hi:.0%}, n={n}; as of {as_of})."* — for distributions:
  *"Market notice periods run {p25}–{p75} {unit} (median {p50}; n={n}, as of {as_of})."*
- Vendor-corpus blocks always carry the opening-paper note; include it when citing.
- Conditional positions (block carries `not_applicable`) are `caution` by construction: the
  figure is a share of documents WITH the underlying provision — the note's framing is part
  of the citation.
- `measurement` travels with the figure: a `model-extracted` block must never be cited as if
  it were expert prevalence, and figures of different measurement kinds are never compared.
- `disclaimer` travels with the figure: a deliverable that cites any block states it once (a
  closing comment or the cover summary is enough; not on every comment). A block without the
  key predates it: re-run `apply`, or state the README's disclaimer instead.
- A `market:` block is context, not a position: the playbook's ladder still governs what to ask
  for. The block only arms the ask with evidence.

## Curation rules

- Map only where the playbook position and the market position measure the same thing at the
  same grain (e.g. playbook "liability cap" ↔ `cuad-cap-on-liability` presence; playbook
  renewal-notice number ↔ `cuad-renewal-notice-magnitude` distribution). Presence and magnitude
  are different positions — map the ladder to the magnitude twin when the ladder is numeric.
- Out-of-corpus positions stay unmapped. An unannotated position is honest; a stretched mapping
  is not.
- Strata: prefer the contract-type stratum matching the playbook file (e.g.
  `services-outsourcing` for a services MSA playbook) when its n clears the gate; the tool
  gates automatically either way.
