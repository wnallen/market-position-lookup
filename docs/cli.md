# Commands

Everything runs from `scripts/query_market.py` against the bundled index, with no network
access. `python3 scripts/query_market.py --help` is the full reference.

[Back to the README](../README.md)

## Commands at a glance

| Command | What it answers |
|---|---|
| `query TERM` | The market read for a provision (a position id or plain words) |
| `check TERM VALUE` | Is this number or formulation market? |
| `brief --ask … --resist …` | A deal sheet: several issues at once, ranked by leverage |
| `vendor NAME` | One vendor's paper: where to push, what they signed |
| `moves` | Signed deals beside the same vendor's opening paper |
| `supplier NAME` | What one supplier signed across buyers' master agreements |
| `compare TERM` | Your own book beside the market (needs an estate index) |
| `gaps` | Everything the index knows it does not measure |
| `list`, `stats` | The positions and corpora the index holds |
| `validate` | Checks the index is consistent |

## Options

| Option | Use |
|---|---|
| `--context KIND` | One kind of agreement: `nda`, `vendor`, `signed`, `services`, `licence`, `ma`, `federal`, `uk-public` |
| `--stratum NAME` | One slice of a corpus (an unknown name lists the ones available) |
| `--posture ask\|resist` | Read from the proposing or the resisting side |
| `--brief` | Same figures and warnings, shorter lists (for a narrow screen) |
| `--json` | Machine-readable output, same gates and exit codes |
| `--md` | `brief` as a Markdown table |

## Examples

```bash
Q=scripts/query_market.py
python3 $Q query "non-solicit"                       # ambiguous by design: lists each lens with its figure
python3 $Q query nda-18 --stratum sec-filed          # the full market read
python3 $Q query "audit rights" --context signed     # one kind of agreement: nda | vendor | signed | services | licence | ma | federal | uk-public
python3 $Q query cuad-most-favored-nation --posture resist   # read it from the resisting side
python3 $Q check cuad-renewal-notice-magnitude "45 days"     # is THIS number market?
python3 $Q check vendor-governing-law NY                     # or THIS formulation ("NY", "English law")
python3 $Q query edgar-ex10-cap-on-liability --brief         # same figures and warnings, shorter lists
python3 $Q query "change control"                    # KNOWN GAP: not measured, why, and the nearest positions
python3 $Q gaps                                      # everything the index knows it does not measure
python3 $Q vendor "Salesforce"                       # the paper across the table: where to push, what they signed
python3 $Q moves                                     # signed deals beside the same vendor's opening paper
python3 $Q supplier "Tyler"                          # what one supplier signed across buyers' master agreements
python3 $Q brief --ask edgar-ex10-audit-rights --resist cuad-most-favored-nation \
                 --ask "cuad-renewal-notice-magnitude=45"    # the whole issues list, ranked by leverage
python3 $Q brief --context signed --ask "audit rights" --ask "renewal notice=90 days" \
                 --resist "non-compete"              # plain words, read for one kind of agreement
python3 $Q query "mutual cap"                        # whose liability a cap limits; "mutual indemnity" likewise
python3 -m unittest discover tests                   # the gates, pinned
```

## Related

- Reviewing one contract against the index: [review.md](review.md).
- The offline page: [workbench.md](workbench.md).
- Harvesting vendors and rebuilding the index:
  [`references/vendor-harvest-protocol.md`](../references/vendor-harvest-protocol.md) and
  [`references/rebuild-recipe.md`](../references/rebuild-recipe.md).
- Writing market figures into a playbook:
  [`references/playbook-writeback-guide.md`](../references/playbook-writeback-guide.md).
