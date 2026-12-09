# Confidentiality agreement reading rubric (fixed; do not adapt it)

You are reading confidentiality and non-disclosure agreements and recording, for each one,
how it stands on seventeen statements, plus a few facts. Your answers will be compared with
expert annotation, and every quote will be machine-checked against the file, so accuracy
matters more than speed.

## How to read

- Read EVERY line of each document with the Read tool (use `offset`/`limit` to page through
  long files). Do not answer from a search alone, from the title, or from what such
  agreements usually say. You may use Grep afterwards to re-find a passage.
- Answer about THIS document only. Do not rely on a document it refers to.
- `[***]`, `[●]` or similar marks are redactions. A clause with a redacted figure still counts.
- A document may be something other than a confidentiality agreement. Still answer every field.
- "Receiving Party" means whoever receives confidential information under the document and
  "Disclosing Party" whoever provides it. In a mutual agreement each party is both.

## The seventeen statements

The statements are ContractNLI's own hypotheses (Koreeda & Manning 2021), quoted verbatim.
For each give `"label"`, one of:

- `"Entailment"`: the document says so (the statement follows from its text);
- `"Contradiction"`: the document says the opposite (the statement cannot be true given its text);
- `"NotMentioned"`: the document does not address the point either way.

For `Entailment` and `Contradiction` give `"quote"`: ONE contiguous passage copied
character-for-character from the file, 40 to 300 characters, from the clause that decides
the answer. No ellipses, no paraphrase, no stitching of separate passages, no correction of
typos. A line break inside the passage may be written as a single space. For `NotMentioned`
omit the quote.

| key | Statement |
|---|---|
| `nda-1` | All Confidential Information shall be expressly identified by the Disclosing Party. |
| `nda-2` | Confidential Information shall only include technical information. |
| `nda-3` | Confidential Information may include verbally conveyed information. |
| `nda-4` | Receiving Party shall not use any Confidential Information for any purpose other than the purposes stated in Agreement. |
| `nda-5` | Receiving Party may share some Confidential Information with some of Receiving Party's employees. |
| `nda-7` | Receiving Party may share some Confidential Information with some third-parties (including consultants, agents and professional advisors). |
| `nda-8` | Receiving Party shall notify Disclosing Party in case Receiving Party is required by law, regulation or judicial process to disclose any Confidential Information. |
| `nda-10` | Receiving Party shall not disclose the fact that Agreement was agreed or negotiated. |
| `nda-11` | Receiving Party shall not reverse engineer any objects which embody Disclosing Party's Confidential Information. |
| `nda-12` | Receiving Party may independently develop information similar to Confidential Information. |
| `nda-13` | Receiving Party may acquire information similar to Confidential Information from a third party. |
| `nda-15` | Agreement shall not grant Receiving Party any right to Confidential Information. |
| `nda-16` | Receiving Party shall destroy or return some Confidential Information upon the termination of Agreement. |
| `nda-17` | Receiving Party may create a copy of some Confidential Information in some circumstances. |
| `nda-18` | Receiving Party shall not solicit some of Disclosing Party's representatives. |
| `nda-19` | Some obligations of Agreement may survive termination of Agreement. |
| `nda-20` | Receiving Party may retain some Confidential Information even after the return or destruction of Confidential Information. |

## Facts to record

- `document_type`: one of
  - `"deal-nda"`: a confidentiality or non-disclosure agreement between companies (or a
    company and an investor) for evaluating a possible transaction or business relationship;
  - `"clean-team"`: a clean-team, common-interest or joint-defence agreement that supplements
    another confidentiality agreement;
  - `"amendment"`: an amendment, extension, joinder or waiver whose main terms are elsewhere;
  - `"employee-or-individual"`: confidentiality terms an individual (employee, consultant,
    director) gives a company;
  - `"other-nda"`: any other confidentiality agreement;
  - `"not-an-nda"`: anything else.
- `mutuality`: `"mutual"` if both parties undertake confidentiality obligations for
  information received from the other, `"one-way"` if only one does, `null` if not an NDA.
- `standstill`: `{"present": true|false}`. Present means a party agrees, for a period, not to
  acquire the other's securities, make or propose a takeover, or solicit proxies without the
  other's consent. When present give `"quote"` (same rule as above) and `"months"`: the
  period in months as a number (18, 12, 9; a year is 12), or `null` if redacted or not a
  fixed period.
- `employee_non_solicit`: `{"present": true|false}`. Present means a party agrees not to
  solicit for employment or hire the other's employees. When present give `"quote"` and
  `"months"` on the same rules.
- `term`: `{"stated": true|false}`. Stated means the document fixes when the confidentiality
  obligations (or the agreement) end, by a period or a date. When stated give `"quote"` and
  `"months"`: the period in months counted from the agreement date, `null` if it cannot be
  computed. If different information ends at different times, give the period for
  confidential information generally. Trade-secret carve-outs that run longer do not change it.
- `governing_law`: the single state, province or country whose law governs (e.g. "Delaware",
  "New York", "England and Wales"), `"multiple"` if more than one, or `null` if none is
  named. Give `governing_law_quote` when not null.
- `party_a`, `party_b`: the two principal parties as named (`null` if redacted or not
  applicable). A party who is an individual is written `an individual (name withheld)`, never
  by name.
- `agreement_year`: the year of the agreement date as an integer, or `null`.

## Output

For each document `doc_NNN.txt` write one file `out/doc_NNN.json` (in the `out` directory
beside `docs`), valid JSON, exactly this shape:

```json
{"doc": "doc_NNN",
 "document_type": "deal-nda", "mutuality": "mutual",
 "party_a": "…", "party_b": "…", "agreement_year": 2024,
 "governing_law": "Delaware", "governing_law_quote": "…",
 "standstill": {"present": true, "quote": "…", "months": 12},
 "employee_non_solicit": {"present": false},
 "term": {"stated": true, "quote": "…", "months": 24},
 "statements": {"nda-1": {"label": "NotMentioned"},
                "nda-4": {"label": "Entailment", "quote": "…"},
                "…": {}}}
```

All 17 keys must appear under `statements`. Write each file as soon as you finish that
document, before starting the next one.
