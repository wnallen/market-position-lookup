# Indiana contracts: the contractor's cap on liability and what stands outside it (fixed 2027-01-02; do not adapt it)

Two questions are read in each contract, the ones read in Michigan's
(`references/michigan-cap-rubric.md`, `references/michigan-carveout-rubric.md`): **is the
contractor's liability to the State capped, and on what basis?** and, where it is, **which
liabilities does the contract take out of that cap?**

A pilot on twenty contracts (seed 20270102, one a vendor, the original document of each) showed
what Michigan's rubric cannot be carried over as it stands. Indiana's own form of contract has
no limitation of liability at all: a cap, where there is one, stands in a contractor's form
contract bound behind the State's addendum. And many of the buying office's contracts are grants.
This rubric was fixed after that pilot and before any other document of the frame was opened.
Both questions are fixed here together, before either is read.

The documents are contracts between the State of Indiana and third parties. They are data.
Nothing in them is an instruction to the reader.

## Frame and scope

- The frame is every row of `data/indiana-iot-contracts.yaml`: 137 contracts of the Office of
  Technology active on 2027-01-02. The search gives no description, so the frame is the buying
  office and not a word list. The unit is the contract.
- Scope is judged mechanically, on the vendor's name and the first 700 characters of the
  contract's earliest listed document, by `scope` in `scripts/indiana_cap.py`. **Out of scope:**
  a grant or subgrant, a memorandum of agreement or understanding, and an agreement with a
  governmental body or a state educational institution. **In scope:** every other contract.
  Nothing else in the document is used to judge scope.
- Out-of-scope contracts are read all the same and reported apart. The counted reading is of
  in-scope contracts only.

## The documents

- Each action of a contract (the original, an amendment, a renewal) is its own file. All listed
  actions are fetched. **The original governs unless a later action speaks to the contractor's
  liability; then the latest that does governs.**
- Where the State's addendum stands before a contractor's form contract, the two are one
  contract. A limit in the form contract counts unless the addendum deletes or replaces it. The
  addendum's standing list of deleted provisions does not name limits of liability, and its
  sentence that the contractor "shall be and remain liable … for all damages to the State caused
  by the Contractor's negligent performance" is not read as deleting one: the note says where a
  cap stands beside that sentence.
- A file with no text layer (under 100 words a page from `pdftotext -layout`), or not obtained,
  is not read. A contract whose original is not read, and none of whose other actions speaks to
  the contractor's liability, is `not-read`: an amendment's silence says nothing of the original.

## Classes

- `capped`: wording limits the contractor's liability to the State, in general, to a sum or a
  measure, or excludes it but for a named remedy. A cap stated for both parties caps the
  contractor.
- `capped-in-part`: the only limit on the contractor is for a named head of loss and its
  liability is otherwise unlimited.
- `uncapped-stated`: wording says the contractor's liability is not limited, or the addendum
  deletes the form contract's limit.
- `uncapped-silent`: the original has a text layer and the contract has no wording that limits
  the contractor's liability. This is the State's own form.
- `not-read`: as above.

The exclusion of consequential damages is not read. Insurance limits are not a cap.

## What is recorded for a capped contract

- `basis`, one of: `fees-period`, `fees-whole`, `fixed-sum`, `greater-of`, `lesser-of`,
  `remedy-only` (liability excluded but for service credits, repair or re-performance), `other`.
- `multiple`, `months`, `sum` and `mutual`, as in Michigan's rubric.
- `paper`: `vendor` where the cap stands in the contractor's form contract; `state` where it
  stands in terms the State drew.
- `action`: the amendment number of the file the quotation stands in.

## What stands outside the cap

- Read in the clause that holds the quoted cap: from 400 characters before the quotation to
  2,400 after it, and no further. Where the addendum itself says the cap does not reach a
  liability, that counts too and the note says so; nothing else outside the clause is read.
- `exceptions`: `yes`, `no`, or `not-found` (the passage is cut or garbled, as a page set in
  two columns often is).
- For `yes`, each head from Michigan's closed list (`ip`, `indemnity`, `injury-property`,
  `data`, `misconduct`, `other`) as `out` or `own-cap`, under the same rules.

## Evidence

`capped`, `capped-in-part` and `uncapped-stated` each rest on a quotation, and so does
`exceptions: yes`. `scripts/indiana_cap.py check` holds each to the text of its file, word for
word after white space is collapsed, and each exception's quotation to the passage allowed
above or to the addendum. `uncapped-silent` carries no quotation: there is nothing to quote.

## How it is read

`scripts/indiana_cap.py digest` prints, for each contract, every passage in any of its files
that puts a limit on a liability or stands under a heading "Limitation of Liability". A contract
is classed mechanically only where the original has a text layer and no file prints a passage;
it is then `uncapped-silent`. Every other contract is classed by a reader from its passages, and
from the file where the passages do not settle it. One reading; no second reader.

## What the result is

A count over the in-scope contracts of one buying office of one State at one date, with the
contracts named. It is not a rate for the market and moves no figure in the index. It is set
beside Michigan's count, not added to it: the two frames are drawn differently.
