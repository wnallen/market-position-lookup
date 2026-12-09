# Contract reading rubric (fixed; do not adapt it)

You are reading commercial contracts filed with the SEC and recording, for each one, whether
it contains each provision below. Your answers will be compared with expert annotation, and
every quote will be machine-checked against the file, so accuracy matters more than speed.

## How to read

- Read EVERY line of each document with the Read tool (use `offset`/`limit` to page through;
  files run to a few thousand lines). Do not answer from a search alone, from the title, or
  from what such agreements usually say. You may use Grep afterwards to re-find a passage.
- Include schedules, exhibits, order forms and addenda that are part of the file.
- `[***]`, `[●]` or similar marks are redactions. A clause with a redacted number still counts
  as present.
- Answer about THIS document only. If a provision is said to be in another document that is
  not in the file, it is not present.
- A document may be something other than a commercial agreement. Still answer every field.

## Fields

For each provision answer `"present": true` or `false`. When true, give `"quote"`: ONE
contiguous passage copied character-for-character from the file, 40 to 300 characters, taken
from the operative clause. No ellipses, no paraphrase, no stitching of separate passages, no
corrections of typos. A line break inside the passage may be written as a single space.
When false, omit the quote.

The definitions are CUAD's own (Hendrycks et al. 2021), quoted verbatim:

| key | Definition |
|---|---|
| `cap_on_liability` | Does the contract include a cap on liability upon the breach of a party's obligation? This includes time limitation for the counterparty to bring claims or maximum amount for recovery. |
| `uncapped_liability` | Is a party's liability uncapped upon the breach of its obligation in the contract? This also includes uncap liability for a particular type of breach such as IP infringement or breach of confidentiality obligation. |
| `audit_rights` | Does a party have the right to audit the books, records, or physical locations of the counterparty to ensure compliance with the contract? |
| `anti_assignment` | Is consent or notice required of a party if the contract is assigned to a third party? |
| `change_of_control` | Does one party have the right to terminate or is consent or notice required of the counterparty if such party undergoes a change of control, such as a merger, stock sale, transfer of all or substantially all of its assets or business, or assignment by operation of law? |
| `termination_for_convenience` | Can a party terminate this contract without cause (solely by giving a notice and allowing a waiting period to expire)? |
| `renewal_term` | What is the renewal term after the initial term expires? This includes automatic extensions and unilateral extensions with prior notice. (present = the contract provides for such a renewal or extension) |
| `insurance` | Is there a requirement for insurance that must be maintained by one party for the benefit of the counterparty? |
| `exclusivity` | Is there an exclusive dealing commitment with the counterparty? This includes a commitment to procure all "requirements" from one party of certain technology, goods, or services or a prohibition on licensing or selling technology, goods or services to third parties, or a prohibition on collaborating or working with other parties), whether during the contract or after the contract ends (or both). |
| `non_compete` | Is there a restriction on the ability of a party to compete with the counterparty or operate in a certain geography or business or technology sector? |
| `no_solicit_of_employees` | Is there a restriction on a party's soliciting or hiring employees and/or contractors from the counterparty, whether during the contract or after the contract ends (or both)? |
| `most_favored_nation` | Is there a clause that if a third party gets better terms on the licensing or sale of technology/goods/services described in the contract, the buyer of such technology/goods/services under the contract shall be entitled to those better terms? |
| `liquidated_damages` | Does the contract contain a clause that would award either party liquidated damages for breach or a fee upon the termination of a contract (termination fee)? |
| `minimum_commitment` | Is there a minimum order size or minimum amount or units per-time period that one party must buy from the counterparty under the contract? |
| `ip_ownership_assignment` | Does intellectual property created by one party become the property of the counterparty, either per the terms of the contract or upon the occurrence of certain events? |
| `post_termination_services` | Is a party subject to obligations after the termination or expiration of a contract, including any post-termination transition, payment, transfer of IP, wind-down, last-buy, or similar commitments? |
| `warranty_duration` | What is the duration of any warranty against defects or errors in technology, products, or services provided under the contract? (present = the contract states such a duration) |
| `source_code_escrow` | Is one party required to deposit its source code into escrow with a third party, which can be released to the counterparty upon the occurrence of certain events (bankruptcy, insolvency, etc.)? |
| `price_restrictions` | Is there a restriction on the ability of a party to raise or reduce prices of technology, goods, or services provided? |

Also record:

- `governing_law`: the single state, province or country whose law governs (e.g. "New York",
  "Delaware", "England and Wales"), `"multiple"` if the document names more than one, or
  `null` if it names none or the name is redacted. Give `governing_law_quote` when not null.
- `agreement_type`: one of
  - `"technology"`: software, SaaS, cloud, hosting, data or analytics services, IT or
    business-process outsourcing run on the supplier's systems, compute or network capacity,
    payment or other processing platforms, technology development or licensing;
  - `"other-services"`: any other agreement for services (clinical research, logistics,
    manufacturing services, administration, marketing, consulting by a firm, staffing);
  - `"goods-licence-other-commercial"`: supply, distribution, IP licence, collaboration or
    other commercial agreement that is not mainly services;
  - `"not-commercial"`: employment, equity, financing, corporate, M&A, lease, settlement,
    or not an agreement at all.
- `scope`: `"full-agreement"` if the file holds the governing terms (alone or with orders),
  `"order-or-sow-only"` if it is an order form, statement of work or amendment whose
  governing terms are elsewhere.
- `supplier` and `customer`: the party providing and the party receiving the services or
  product, as named in the document (`null` if not applicable or redacted).
  A party who is an individual is written `an individual (name withheld)`, never by name.
- `agreement_year`: the year of the agreement date as an integer, or `null`.

## Output

For each document `doc_NNN.txt` write one file `out/doc_NNN.json` (same directory level as
`docs/`), valid JSON, exactly this shape:

```json
{"doc": "doc_NNN",
 "agreement_type": "technology", "scope": "full-agreement",
 "supplier": "…", "customer": "…", "agreement_year": 2024,
 "governing_law": "New York", "governing_law_quote": "…",
 "fields": {"cap_on_liability": {"present": true, "quote": "…"},
            "uncapped_liability": {"present": false},
            "…": {}}}
```

All 19 keys must appear under `fields`. Write each file as soon as you finish that document,
before starting the next one.
