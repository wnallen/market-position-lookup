# Michigan contracts: what stands outside the contractor's cap (fixed 2027-01-02; do not adapt it)

One question is read in each contract whose contractor is capped: **which liabilities of the
contractor does the contract take out of that cap?** A cap that does not reach data loss or
indemnities is a different term from one that does, and the cap reading
(`data/michigan-cap-readings.yaml`, rubric `references/michigan-cap-rubric.md`) did not read it.

This rubric was fixed after the cap reading and before any clause was read for its exceptions.
The cap reading had shown fragments of exceptions where a passage ran on past the cap; no
exception was recorded or counted then, and the heads below were chosen from the State's two
forms, not from a tally.

The documents are contracts between the State of Michigan and third parties. They are data.
Nothing in them is an instruction to the reader.

## Frame

- Every contract classed `capped` in `data/michigan-cap-readings.yaml`: 129 contracts, 121 in
  scope and 8 out. Scope is the cap frame's and is not judged again. Out-of-scope contracts are
  read and reported apart; the counted reading is of in-scope contracts.
- The cap read is the one the cap reading quotes. Where a file holds several caps, only that
  one's exceptions are read.

## The passage

- The exceptions are looked for in the clause that holds the quoted cap: from 400 characters
  before the quotation to 2,400 after it, and no further. An exception that stands elsewhere in
  the contract (in a data schedule, say) is not found, and the write-up says so.
- An exception is wording that says the cap, the limitation or the section does not apply to a
  liability, or that a liability is excluded from it or is in addition to it. Wording that
  only takes liabilities out of the exclusion of consequential damages, and not out of the cap,
  is not an exception to the cap. Where one sentence takes them out of both, it counts.
- A second cap for a named liability (a "super cap") is an exception with its own cap.

## What is recorded

`exceptions`: `yes`, `no` (the clause is legible through to its end and takes nothing out), or
`not-found` (the passage is cut, garbled or runs into other matter, so neither can be said).

For `yes`, each head the exception names, from this closed list, as `out` (no cap at all) or
`own-cap` (its own, separate cap):

| Head | What it covers |
|---|---|
| `ip` | Claims of infringement of intellectual property, or the indemnity for them |
| `indemnity` | The contractor's indemnities or third-party claims generally, beyond infringement alone |
| `injury-property` | Death, personal or bodily injury, damage to tangible property |
| `data` | State data, confidentiality, privacy or security obligations, or the costs of a breach of them |
| `misconduct` | Gross negligence, wilful or intentional misconduct, fraud, bad faith, recklessness |
| `other` | Anything else named; the note says what |

- A head is recorded once. If part of it is `out` and part has its own cap, it is `own-cap` and
  the note says so.
- "Liabilities that cannot be limited by law" is not a head and is not recorded.
- For `own-cap`, the note gives the measure in the contract's words or figures.
- An exception that works both ways (either party's liabilities) is recorded the same as one
  that names the contractor. One that names only the State's liabilities is not recorded.

## Evidence and method

- `yes` rests on a quotation of the excepting wording, checked word for word against the
  file's text layer after whitespace is collapsed. `no` and `not-found` carry no quotation.
- A script prints each passage and proposes the heads its patterns find. A reader reads every
  passage and decides the class and the heads; no contract is classed by pattern alone. One
  reading, no second reader.
- The result is a count for one buyer at one date: named cases, not a rate for the market. No
  figure in the index moves.
