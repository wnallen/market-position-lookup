# State and public-buyer contracts: the one way in

A government buyer's executed contracts enter this repository one way, whichever state they
come from. The record of each is a named case in `data/signed-agreements.yaml`, read whole
under the same fields as every other signed agreement, and printed by the engine and the
workbench beside the opening-paper figures. Texas, New York and Virginia were done this way
from the start. Michigan and Indiana were first read for one question only (is the
contractor's liability capped), which produced counts nothing else in the product could show;
from v0.50.0 they follow this protocol, and so does every state after them.

## The five steps

1. **List.** Take the buyer's own catalogue whole, by script, into `data/<state>-….yaml`:
   contract number, vendor, what is bought where the catalogue says, dates, and the address of
   each document. Nothing is read at this step. (`scripts/michigan_catalogue.py`,
   `scripts/indiana_catalogue.py`.)
2. **Choose, by a rule written before any contract is opened.** The standing rule: a contract
   is read when its vendor has a record in `data/vendor-corpus.yaml` (so the signed position
   prints beside that vendor's published opening paper), or when it is a cooperative or
   umbrella master that many suppliers sign. A selected contract whose published file does not
   hold the governing terms (Michigan × Oracle: the later change notices only) is not recorded;
   it is named, with the reason, in the state's section of `docs/corpus-candidates.md`. A state may add contracts by a second rule
   (Michigan and Indiana: every in-scope contract that states its own value as $25M or more,
   `scripts/state_contract_values.py`), but the rule is written into the state's
   section of `docs/corpus-candidates.md` first, and the contracts it selects are all read or
   listed as not read with the reason. A vendor match is by name and is confirmed by a person
   or a reader: "Coherentrx" is not Cohere.
3. **Read whole, under the signed-agreement fields.** The field set and its rules are the
   vendor harvest protocol's (`references/vendor-harvest-protocol.md`, the field tables and
   "Signed agreements (negotiated outcomes)"): the 22 fields, `order_of_precedence`,
   `departures` or `notable_terms`, `notes`. The controlling position of the signed bundle is
   recorded: the buyer's cover contract, the vendor's agreement, the schedules, and every
   amendment or change notice that alters a term. `absent` means searched for and not found in
   the documents read; a term that sits in a document incorporated but not published is
   `unclear` and the document is named in `notes`. A page with no text layer cannot be quoted
   and is listed in `notes`.
4. **Hold every quote to its file.** Each document of the record carries its address, the
   SHA-256 of the file read and its page count. `scripts/state_contracts.py fetch` downloads
   the documents and `check` finds every quote in them (white space, case and typographic marks
   ignored; an elided quote by its segments; on a scanned page, by letters and digits, counted
   apart). A quote that is not found is corrected from the file or removed with its call; it
   is never left. No quote names an individual (`scripts/personal_data.py`).
5. **Record and rebuild.** Append the record to `data/signed-agreements.yaml`, set
   `corpus_vendor` where the vendor corpus holds the vendor, rebuild the index and the
   workbench (`references/rebuild-recipe.md`), and run the tests.

## Calls settled across records (2027-01-02)

Made after 27 readings by ten readers were laid side by side, and applied to every Michigan and
Indiana record:

- **`dpa_available`** is present on an attached data security schedule, as the New York, NASPO and
  Washington records score one. `notes` says when nothing is called a data processing agreement.
- **`renewal_price_increase_cap`** needs a limit that reaches the renewal: a percentage, an index,
  or prices firm for the whole term with its options. Prices firm for the base years or for one
  order only are `absent`, and so is "CPI or 4%, whichever is higher", which is a floor.
- **`suspension_right`, `unilateral_amendment`** are present when the contractor has the right for
  any part of what it sells, and `notes` names the part. A right that belongs only to a third
  party whose terms are attached is not the contractor's.
- **`liability_cap`** follows the document that ranks first. A limit in a lower-ranking schedule,
  for claims under that schedule only, is `absent`, with the limit quoted in `notable_terms`.
- **`customer_data_training`** is `not-addressed` where a clause bars the contractor's own use of
  the State's data and never mentions training.
- **Third-party licences** attached for resold products are not scored.

## What a state's contracts are, and are not

- **Named cases, never a rate.** Contracts of one buyer share that buyer's form and its
  counsel; they are not independent observations. They never make a prevalence figure, a
  stratum or an interval, however many are read.
- **One buyer at one date.** `retrieved` is the day the documents were fetched. A contract
  amended later is not followed until it is fetched again.
- **A survey of one term is not a record.** A single-question pass across a whole catalogue
  (Michigan's and Indiana's liability caps, `data/michigan-cap-readings.yaml`,
  `data/indiana-cap-readings.yaml`) may be kept as background in `docs/corpus-candidates.md`.
  It is not shown in the product, and it is not a substitute for step 3: a contract appears
  in the engine and the workbench only through its full record.

## Record shape

As the existing procurement records in `data/signed-agreements.yaml`:

```yaml
- agreement: Michigan DTMB × Vendor (what is bought, contract number)
  kind: vendor-negotiated | buyer-paper | buyer-master
  buyer: State of Michigan, Department of Technology, Management and Budget
  vendor: Vendor
  corpus_vendor: Vendor            # only when data/vendor-corpus.yaml holds it
  contract_id: '071B0000000'
  contract_page: https://…         # the buyer's catalogue page
  retrieved: '2027-01-02'
  documents:
  - name: contract                 # quote_source names one of these
    title: 071B0000000.pdf
    url: https://…
    sha256: …
    pages: 127
    pages_without_text: 0
  license: public procurement record (State of Michigan); brief excerpts for audit
  document_date: …
  governing_law: Michigan
  order_of_precedence: {statement: …, quote: …, quote_source: contract}
  fields: {…}                      # the 22 fields
  departures: […]                  # vendor-negotiated: where the signed terms leave the vendor's paper
  notable_terms: […]
  notes: …
```
