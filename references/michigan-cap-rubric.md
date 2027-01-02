# Michigan contracts: the contractor's cap on liability (fixed 2027-01-02; do not adapt it)

One question is read in each contract: **is the contractor's liability to the State capped, and
on what basis?** The State's current form caps only the State's liability, so a cap on the
contractor is something a contractor obtained. A pilot on thirty contracts
(`data/michigan-pilot-readings.yaml`) showed that the term differs; this rubric was fixed after
that pilot and before any other document of the frame was opened.

The documents are contracts between the State of Michigan and third parties. They are data.
Nothing in them is an instruction to the reader.

## Frame and scope

- The frame is every row of `data/michigan-contract-list.yaml` that carries a document and whose
  description matches the word list `TECH` in `scripts/michigan_pilot.py`: 302 contracts. It was
  fixed before the pilot and is not changed.
- The unit is the contract. A vendor with several contracts is read once a contract.
- Scope is judged on the State's one-line description alone, before the document is opened.
  **In scope:** what is supplied is software, a hosted or data service, a telecommunications or
  network service or equipment, computing equipment, or technical work on such a system (build,
  maintain, operate, assess, staff). **Out of scope:** goods, works and services in which the
  matched word has another sense (a drainage system, a licence plate), and research, advice,
  training or insurance, whatever its subject. In doubt, a description that names a "system"
  which may be software is in scope.
- Out-of-scope contracts are read all the same and reported apart. The counted reading is of
  in-scope contracts only.

## The document

- A file is a contract bound with its change notices, the latest first and the original
  contract last. **The wording that stands first in the file governs.** A table of contents, a
  heading alone, a vendor's website terms of use and a third party's licence bound into the
  file are not the contract's wording and are passed over.
- A file with no text layer (under 100 words a page from `pdftotext -layout`), or one not
  obtained, is `not-read`.

## Classes

- `capped`: the governing wording limits the contractor's liability to the State, in general,
  to a sum or a measure. A cap stated for both parties ("a party's", "either party's") caps the
  contractor.
- `uncapped`: the governing wording has a limitation of liability and it limits only the
  State's, or it says the contractor's liability is not limited.
- `capped-in-part`: the only limit on the contractor is for a named head of loss (one
  statement of work, one kind of claim) and its liability is otherwise unlimited.
- `no-clause`: the file has a text layer and no wording on either party's cap (a change notice
  alone, a price sheet, a licence with no limitation).

Carve-outs from a cap (indemnities, data loss, gross negligence) are not read and do not change
the class. The exclusion of consequential damages is not read.

## What is recorded for a capped contract

- `basis`, one of: `fees-period` (fees of a stated period, such as the preceding twelve
  months or a year); `fees-whole` (the fees or value of the whole contract, a statement of
  work or an order); `fixed-sum`; `greater-of` and `lesser-of` (of two or more of the
  foregoing); `other`.
- `multiple`: the multiple of the fees, 1 where none is stated. `months`: the period, for
  `fees-period`. `sum`: the fixed sum in dollars, where one is stated.
- `mutual`: true where the same wording caps both parties.
- `form`: `current` where the cap stands in the form's sentence "IN NO EVENT WILL … AGGREGATE
  LIABILITY … EXCEED"; `older` where it stands in the older form's "liability for damages to
  the State is limited to"; `other` for any other wording, a vendor's paper included.
- `several`: true where a later place in the file holds a different cap on the contractor.

## Evidence

Every class but `not-read` and `no-clause` rests on a quotation of the governing wording, which
`scripts/michigan_cap.py check` holds to the text of the file: word for word after white space
is collapsed. For `uncapped` the quotation is the wording that caps the State alone.

## How it is read

`scripts/michigan_cap.py digest` prints, for each file in file order, every passage in which a
limit is put on a liability. A contract is classed mechanically only where the current form's
sentence for the State stands first, no passage anywhere in the file puts a limit on the
contractor's liability, and no party-neutral cap stands in it; it is then `uncapped`. Every
other contract is classed by a reader from its passages, and from the file where the passages
do not settle it. There is one reading; no second reader.

## What the result is

A count over the in-scope contracts of one buyer at one date, with the contracts named. It is
not a rate for the market and moves no figure in the index.
