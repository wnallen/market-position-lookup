# Corpus candidates and what is still open

Sources considered for the index, and where each one stands. None of this is shipped
behaviour: only `validate` and `list` say what the index holds.

Which hosts a build session can reach depends on its network policy; a refusal recorded
here means "not reachable from that session", not "gone".

[Back to the README](../README.md)

## CUAD, MAUD (deepening)

**State:** Shipped v0.11.0

## Open Terms Archive

**State:** Shipped v0.13.0 (provenance), v0.15.0 (GenAI collection)

Used as a pinned source and time layer, never swept as a population

## LEDGAR

**State:** Shipped v0.16.0 as declared prevalence

Floor only; nine CUAD-twin concepts withheld (overlap with CUAD too small to size the gap)

## ACORD

**State:** Shipped v0.16.0 as drafting precedents

No document denominator, so never prevalence

## Common Paper, Bonterms forms

**State:** Shipped v0.15.0 as reference forms

One document each, never counted

## Texas DIR, NASPO ValuePoint agreements

**State:** Shipped v0.16.0 as signed agreements

Named cases, never a rate

## Texas DIR, the whole active list

**State:** Shipped 2026-12-20: Cisco added; the source is exhausted for vendors' own paper

All 930 active DIR contracts were listed on 2026-12-20 and the titles of their documents screened
(916 carry documents). Almost all are resellers' contracts on the State's terms with no
manufacturer agreement attached: corpus vendors appear as brands (Okta on 18 contracts, Microsoft
17, AWS 14, Zoom 13, Cloudflare 12) but only AWS, Oracle and Cisco sign in their own name with
their own agreement as an appendix. Cisco (DIR-CPO-5347) is now a signed case. IBM's contract
attaches a services agreement template and was not read. Nine large outsourcing master agreements
(Accenture, Atos, Capgemini, Deloitte, KPMG, SAIC, Tyler, Xerox, Fiserv) carry service levels,
change control and continuity schedules: a possible source for those known gaps, not read

## New York OGS, Virginia VITA, Sourcewell, Washington DES

**State:** Shipped 2026-12-24 as five signed-agreement cases; each source is open beyond them

Named cases, never a rate. **OGS**: the manufacturer umbrella contract (Award 22802, 182
contractors listed) is published only as a form, so it is read as the form and no wording is
counted across copies; the other OGS awards and the executed copies were not sought. **VITA**: 112
contract pages of the public portal were listed before the listing was stopped; Microsoft's
Enterprise Agreement and Everlaw's SaaS contract were read (scans, through OCR). Esri, Oracle
through Mythics and the cloud resellers' contracts were seen and not read. **Sourcewell**: the 13
contracts of the software solicitation (RFP 060624) only; the contract search runs on a host that
was not opened, so other solicitations were not listed. **Washington DES**: the 13 participating
addenda published under contract 12425; other DES master contracts were not listed

## GSA Schedule supplier agreements

**State:** Shipped. Named cases for 32 corpus vendors and nine outside it (2026-12-20); all 300 of
the other listed agreements within the word limit read and counted (corpus `gsa-csa-2026`).

Carahsoft publishes the Commercial Supplier Agreements GSA approved for its schedule (374
manufacturers). The readings, checks and figures are in `CHANGELOG.md` and
`data/gsa-csa-reader-audit.json`; `scripts/vendor_gsa.py show` prints the named cases.

Still open or not usable:

- Not read: IBM, Tableau (Salesforce's terms were read), LexisNexis Special Services (a
  different business from the corpus record), SAP NS2. GSA's clause text was not fetched.
- GSA eLibrary: its `robots.txt` disallows everything under `/ElibMain/` but its home page, so
  it is not a source for an automated client. One contractor page was fetched before the file
  was read; nothing from it is kept.
- Florida FACTS: a search form answered by postbacks, with no `robots.txt`. It would need a
  search by vendor name like Texas DIR's, not yet written.

## UK contract registers (Contracts Finder, Find a Tender)

**State:** Shipped 2026-12-20 as named cases: 19 signed contracts, and the liability row of 125
G-Cloud order forms across 16 vendors. The rest of the register is open.

Contracts Finder's API was searched for awards made to a vendor in its own name: 1,820 awards
to 57 vendors, 396 notices with attachments (`data/vendor-uk-candidates.yaml`). Per vendor the
most recent attachment passing a mechanical screen was read once
(`scripts/vendor_uk.py show`). `CHANGELOG.md` has what each contract and order form shows.
Named cases, never a rate.

Still open or not usable:

- Sixteen vendors' attachments failed the screen (scans, one-page notices).
- The register refuses a plain client on attachment links; they were fetched with the repo's
  browser-style client with the maintainer's leave.
- Find a Tender's award feed carried no documents.

## EDGAR EX-10 cloud agreements

**State:** Shipped v0.18.0 (signed cases), v0.25.0 and v0.27.0 (negotiated-agreement lens)

Exhibit downloads need a declared contact in the request header (`EDGAR_USER_AGENT`)

## EDGAR EX-10 licence and distribution agreements

**State:** Shipped 2026-12-20, read out 2026-12-21 (`edgar-licdist-2022`)

All 271 screened exhibits but two over the word limit are read. More would need a wider download
from the listing (1,652 licence hits were not drawn) or a new search frame. `"exclusive license
agreement"` hit the search's 10,000-result limit in 2024, 2025 and 2026

## EDGAR frames outside the `EX-10` commercial searches

**State:** Harvested 2026-12-24 as manifests. One frame read and indexed (`edgar-rega-2022`,
six positions; `edgar-rega-licence-2022`, eight). Two frames closed, one stopped.

Four frames were set from hit counts before any exhibit was opened
(`scripts/harvest_edgar.py`):

| Frame | What it lists | Outcome |
|---|---|---|
| `rega` | Material contracts of Regulation A offerings (`EX1A-6` exhibits of Form 1-A) | Read and indexed as two corpora |
| `baa` | `EX-10` exhibits naming a business associate agreement | Closed: under the floor of 30 for a rate, nothing read |
| `aup` | `EX-10` exhibits naming an acceptable use policy | Closed: same reason, nothing read |
| `fpi` | `EX-4` material contracts of Form 20-F | Not harvested |

- `rega`: the counts, the fields that passed against CUAD and the second reading are in
  `CHANGELOG.md`, `data/rega-reader-audit.json` and `data/rega-licence-reader-audit.json`. The
  fields that failed the 90% rule stay unindexed though the two readers agree on them.
- `baa` and `aup`: the screen is in `data/edgar-frame-screen.yaml`. No rubric is written.
- `fpi`: the SEC answered 429 during the downloads and the run stopped, as the client
  requires; there is no manifest. Its searches listed 392 to 2,555 documents a query.

No known gap is closed by any of these.

## Microsoft

**State:** Shipped 2026-11-29 (Customer Agreement, DPA, SLA)

Sample agreements are published as files on the licensing documents site

## Stale-record refresh of 2026-12-04

**State:** Shipped; one item open

All sixteen queued records were re-harvested live. Automattic's DPA is accepted from account
settings and its text is not published, so breach notification stays unclear there. The nine other
records older than 90 days were re-harvested the same day: no record is now dated before
2026-11-28. Tresorit's DPA is available only inside its application, so breach notification stays
unclear there too

## Vendors added on 2026-12-20

**State:** Shipped; corpus 113 -> 124

Five of the six vendors whose hosts had not been allowed (Gong, Klaviyo, Freshworks,
RingCentral, Intercom), five legal-technology vendors never tried before (Ironclad, Clio,
Legora, Thomson Reuters with its CoCounsel terms, LexisNexis), and Qualtrics. Each was read by
two readers of different models working apart, every difference adjudicated twice
(`data/vendor-tranche.yaml`; batches and agreement counts in `CHANGELOG.md`).

These records are outside the seeded audits and carry no accuracy check; each vendor
position's caveat says so.

## Enterprise vendors tried on 2026-12-02 and not obtained

**State:** Open

A plain client was refused or got no document from Snowflake, ServiceNow, SAP, Notion (script-
rendered), IBM, Box, Canva, SentinelOne, Wiz, JFrog, CircleCI, Sentry, Contentful, Five9
(agreement page), GitHub Copilot terms. Snowflake and ServiceNow still refused a plain client on
2026-12-19. G-Cloud 15 holds the terms of Snowflake, IBM and Box as named cases (row below).
Qualtrics entered the corpus on 2026-12-20. Oracle and Adobe are in the corpus since 2026-12-02

## Largest enterprise vendors still missing (Oracle public terms, Snowflake, SAP, ServiceNow, Adobe)

**State:** Superseded 2026-12-02 by the row above

Tried with a headless browser on 2026-11-29: Snowflake, Adobe and ServiceNow refuse automated
clients (bot protection); SAP's index loads but its document downloads are refused; Oracle's
agreement list is served by a search service that could not be read

## Vendors' DPAs and SLAs

**State:** Shipped 2026-11-29 (26 vendors), 2026-12-05 (DPA terms) and 2026-12-19 (SLA and DPA re-
checks); eight DPAs open

90 vendors' DPAs are read for their terms and 50 vendors carry an SLA (83 and 47 before ten
vendors were added on 2026-12-20). The DPA re-check of 2026-12-19 (`data/vendor-dpa-recheck.yaml`)
read nine more, Salesforce's among them; eight were not obtained (Automattic, whose DPA is not
published; Zoom, Tresorit, Meta, xAI, DeepL, Intric, AI21 Labs) and Scribe's was read and not
applied. Breach notification is still unclear for 10 records (Automattic, Tresorit, HackerOne,
Intric, Meta, Scribe, AI21 Labs, Deepgram, DeepL, Elastic). The SLA re-check covered the
enterprise records; the self-serve and prosumer records without an SLA were not re-checked

## Kleister-NDA

**State:** Used 2026-12-19 as a reader check, not bundled; `edgar-nda-governing-law` rests on it

Human labels for NDA jurisdiction, date and term; no licence stated. The NDA reader's governing
law (59/60) and agreement year (41/41) pass; its term does not, because Kleister labels the
contract's length and the rubric the end of the confidentiality obligations (`data/nda-kleister-
audit.json`)

## G-Cloud 15 supplier terms (UK Digital Marketplace)

**State:** Shipped 2026-12-19 as named cases for ten corpus vendors, and 2026-12-20 for six more
suppliers; the SaaS lot listed and sampled 2026-12-27 (corpus `gcloud15-saas-2026`)

Twelve corpus vendors are themselves suppliers there (Freshworks and Qualtrics from 2026-12-20);
their terms are read beside their records (`scripts/vendor_gcloud.py show`), never counted. Four
suppliers outside the corpus are read the same way with no record beside them: Snowflake, IBM and
Box, whose public terms were not obtained, and Akamai, held only as signed agreements (its PDF is
a two-page alignment statement and decides nothing). Not suppliers under their own name: Notion,
Canva, SentinelOne, JFrog, CircleCI, Sentry, Contentful, Five9, RingCentral, Intercom, Gong,
Klaviyo; ServiceNow and SAP unconfirmed. The SaaS lot was listed whole on 2026-12-27
(`scripts/gcloud_catalogue.py`: 11,921 services, 2,108 suppliers) and a seeded sample of 120
suppliers' terms read and counted under rules committed beforehand
(`scripts/build_index_gcloud.py`, sixteen positions; 40 read twice). Open: the other 1,977
suppliers of the lot, the rubric's numbers, and Lots 1a (hosting, 2,122 services), 2a
(infrastructure software, 3,003) and 3 (support, 30,325), which were counted and not listed

## State of Michigan contracts (DTMB Contract Connect, MiDEAL)

**Standard protocol (v0.50.0).** Michigan's contracts now enter the product the way Texas's do
(`references/state-contracts-protocol.md`). Rule, fixed before reading: a software contract whose
vendor has a record in `data/vendor-corpus.yaml`. Name matching found four: LexisNexis VitalChek
(190000000305), LexisNexis Coplogic (190000001014), SurveyMonkey (210000000403) and Oracle America
(071B4300149). Three are recorded in `data/signed-agreements.yaml`, read whole, files pinned, 63
quotes found in them. **Oracle is not recorded:** the State's published file (936 pages) holds
Change Notices 10 to 17 and their appendices only and says the earlier notices "have been
deleted" for size; the 2014 master agreement and its liability, termination and dispute terms
are not in it, so 14 of the 22 fields could not be settled. Two name matches were false
(Coherentrx is not Cohere; Metalink is not Meta). The cap survey below stays as background and
is not shown in the engine or the workbench.

**Second rule, fixed 2027-01-02 before any of these was opened for its terms.** Every in-scope
contract of `data/michigan-cap-frame.yaml` or `data/indiana-cap-frame.yaml` that states its own
value as $25,000,000 or more (`data/state-contract-values.yaml`, taken mechanically;
`scripts/state_contract_values.py select`). It picks 30: 29 in Michigan, one in Indiana. 62 of the
312 contracts state no value and the rule cannot reach them; 34 of those are Indiana's, many of
them quantity-purchase agreements that set no ceiling.

**Read.** 27 of the 30 are recorded in `data/signed-agreements.yaml`, 26 in Michigan and one in
Indiana (Indiana Interactive, 59725), all on the State's own paper, 613 quotes found in the pinned
files. Whether the contractor is capped was compared with the earlier cap survey, a separate
reading: 26 agreed, and the other (Advanced Technologies Group, a limit in a low-ranking licence
schedule only) was settled as the survey has it. Three are not recorded, because the published
file holds no text of the governing terms: Oracle America (071B4300149; earlier notices deleted by
the State), EMC (071B7700099; the base contract, pages 46-109, is a scan) and Accenture
(071B7700075; pages 91-236 are a scan).

**State:** Listed 2027-01-02, twice over (`data/michigan-contract-list.yaml`,
`data/michigan-mideal-catalogue.yaml`); thirty contracts read in a pilot
(`data/michigan-pilot-readings.yaml`), then the contractor's cap on liability read across the
302 software and systems contracts (`data/michigan-cap-readings.yaml`) and the exceptions to it
in the 129 capped ones (`data/michigan-carveout-readings.yaml`); no figure moved

The State's Contract List is a Power BI report in a frame (`app.powerbigov.us`), so a plain client
finds no contract in the page. The State publishes the report to the web with no sign-in, and
`scripts/michigan_catalogue.py contract-list` asks the report's service for the table the report
shows, under the report's own three page filters: 3,342 active contracts. 3,266 are listed, from
1,529 vendors, and 1,479 carry a document's address (1,478 distinct); 76 whose contractor reads as
a person under their own name are counted and not listed, and the buyer's name and e-mail address,
which the table shows, are not asked for. About 350 descriptions name software, cloud, data or
systems work, 302 of them with a document. This is the interface the report's own page uses, not a
documented one; the command stops if the report's table, filters or model change.

The MiDEAL contract search beside it is ordinary HTML, one page a
category, and was listed whole (`scripts/michigan_catalogue.py`): 232 pages, none refused, 497
rows, 493 contract documents, 441 vendors; 31 linked documents that are price schedules, guides
or forms are counted and not listed. About 110 documents sit under software, cloud, data or
telecommunications categories. The site's `robots.txt` disallowed none of these paths.

Twelve documents were opened to see what the source holds, none read for terms. Six contracts
found by a web search are on the State's own software, hosted-software and SaaS forms (service
levels, change control and disaster recovery in each). Three from the catalogue are vendors'
paper under a State cover: Amazon Web Services (230000000198, an amended AWS Enterprise
Agreement), Google (230000000200, the Google Cloud Master Agreement) and Oracle America
(071B4300149). All twelve have a text layer.

Still open or not usable:

- The two lists overlap and neither holds the other: 391 of MiDEAL's 493 documents are at an
  address the Contract List also gives, and 102 are not (expired or differently filed contracts,
  not looked into). Together they name about 1,580 documents.
- 1,787 listed contracts carry no document's address in the report.
- The person check is a pattern on the name (a common given name first, no mark of an
  organisation); the unmarked names of this listing were also read by eye. A later listing needs
  the same look.
- The pages are written by hand: two spellings of a vendor are two vendors, and 29 rows state no
  expiry date.
- No rubric is set for a rate. A reading for one would need it fixed before any further
  document is opened; as named cases these would be `buyer-paper` or `vendor-negotiated`.

**Pilot, 2027-01-02.** The question was which terms differ from one contract on the State's form
to the next, and whether they can be found mechanically. `scripts/michigan_pilot.py draw` took
the 302 contracts with a document whose description matches a fixed word list (266 vendors),
walked them in a seeded order, one a vendor, and stopped at thirty with a text layer: 34 walked,
4 scans. The thirty run to 1.7 million words; the longest is 1,050 pages.

- **The contractor's cap on liability differs, and is the term worth a reading.** The current
  form caps only the State. Fifteen of the thirty leave the contractor uncapped; fifteen cap it,
  on eleven different bases (fees of the preceding twelve months, twice the fees or the contract
  value, a fixed sum from $50,000 to $5,000,000, the greater of two of these). Each was read, and
  each rests on a quotation `michigan_pilot.py check` holds to its document.
- **Recovery objectives and availability differ where they are stated.** Twelve state a recovery
  point and time objective (24 hours in most; from 1 to 13 hours in the rest) and twelve an
  availability percentage (99.98 in five; from 97 to 99.95 in the rest). Found by pattern, unread.
- **The time to report a compromise of State data does not differ:** 24 hours in all 21 that
  state it (one also says 48 hours elsewhere in the file). Nothing to read there.
- What the pilot cannot say: thirty contracts of one buyer give no rate. Two files hold both an
  older and a newer cap and which governs was not determined; a file is often a contract and its
  change notices bound together. Two of the thirty are not software (a crash cushion, T-shirts):
  the word list reads a one-line description. One is on the vendor's paper (SAP).

**The contractor's cap, read across the frame, 2027-01-02.** Rubric
`references/michigan-cap-rubric.md` and frame `data/michigan-cap-frame.yaml` were fixed and
committed before any document beyond the pilot's was opened: 302 contracts, 258 in scope and 44
out on the State's description alone. 282 files had a text layer, 17 were scans and 3 were not
obtained. The wording that stands first in a file governs, a file being bound latest first.

- **In scope, 232 contracts have a limitation of liability: the contractor is capped in 121 and
  uncapped in 110**, and capped for one head of loss only in 1. Nine more have no wording on a
  cap and 17 were not read. By vendor: 106 capped in every contract read, 94 uncapped in every
  one, 3 both ways.
- **The contract's number goes with the cap; the number is not the form.** Of the 47 on the old
  contract numbering (071B…), 42 are capped and 5 are not. Of the 184 numbered from 2018 on, 79
  are capped and 105 are not. But only 11 of the 42 stand in the older form's own sentence, which
  capped the contractor itself (commonly at twice the contract value or $500,000): 16 stand in
  the current form's sentence and 15 in other wording. Of the 79, 59 stand in the current form's
  sentence, 3 in the older form's and 17 in other wording.
- **What contractors obtained against the current form** is therefore not the 79 alone. That
  form caps only the State: 110 contracts leave its sentence as it is and are uncapped, and 75
  (the 59 and the 16) carry a cap on the contractor written into it. `form` is read from the
  exact words, so a variant of the older sentence is `other` (Agile Fleet's "shall be limited
  to"): the 14 on the older form, in scope, are a floor.
- **What a cap rests on** (121): the fees or value of the whole contract or a statement of
  work, 49; the greater of two measures, 25; the fees of a period, 24 (twelve months in 23); a
  fixed sum, 17 (from $50,000 to $10,000,000, median $2,000,000); something else, 6. The
  multiple of fees is one in 93, two in 21, three or more in 5. The same wording caps both
  parties in 56.
- Out of scope, for comparison: 32 uncapped and 8 capped of 40 with a clause.
- **How it was read.** Patterns classed 131 contracts, all `uncapped`, the only class the rubric
  lets them give; a model reader classed the other 151 from the passages the script prints and
  from the file where those did not settle it. Every class rests on a quotation, and
  `scripts/michigan_cap.py check` holds all 272 to their files. On the pilot's thirty the two
  readings agree. One reading; no second reader.
- **What it cannot say.** One buyer, one date: named cases and a count, not a rate for the
  market. Carve-outs from a cap were not read in this pass; the block below reads them. Three contracts classed `uncapped` on the State's form bind a
  licence later in the file that caps the licensor (Advanced Technologies Group, AASHTO, and
  third parties' licences in JEM Computers'); the rubric's rule was kept and each is noted. In
  two older contracts the clause excludes consequential damages and caps neither party, and in
  a third the section is marked Reserved; the rubric counts them `no-clause`, though the
  contractor is in effect uncapped. The year in a
  contract number is read from the number, not from the document.

**What stands outside the cap, 2027-01-02.** Rubric `references/michigan-carveout-rubric.md`
was fixed and committed before any clause was read for its exceptions; readings
`data/michigan-carveout-readings.yaml`. The frame is the 129 capped contracts, 121 in scope.
The exceptions are read in the clause that holds the quoted cap and nowhere else.

- **A cap that reaches everything is rare: 16 of the 121.** 104 take at least one liability
  out; in 1 the clause is not legible.
- **Liabilities the 121 take out of the cap** (no cap at all / a separate cap of their own):

  | Head | No cap | Own cap | Not named |
  |---|---|---|---|
  | Indemnities generally | 59 | 11 | 51 |
  | Gross negligence, wilful misconduct, fraud | 55 | 1 | 65 |
  | Infringement of intellectual property | 47 | 4 | 70 |
  | State data, confidentiality, security | 31 | 28 | 62 |
  | Injury and property damage | 31 | 0 | 90 |
  | Anything else (liquidated damages, insured losses, costs) | 40 | 0 | 81 |

- **Data is where the bargaining shows.** On the current form (75 capped contracts) data has
  no cap in 24, its own cap in 24 and is not named in 27. The own caps run from $2 million to
  $150 million, or a multiple of the general cap or of fees (two, three, six times). The older
  form (14) never names data. All 14 take out infringement, injury or property damage caused
  by gross negligence or wilful misconduct, and court costs and attorney's fees awarded by a
  court; 11 also take out liquidated damages, and 1 the indemnities.
- **In 64 of the 121, data or the indemnities have no cap at all**, so the cap governs what is
  left, chiefly the contractor's own failure to perform. In 40 neither is outside the cap: the
  16 with no exception and 24 whose exceptions name other heads only.
- Out of scope, for comparison: 7 of 8 take something out.
- **How it was read.** The script prints each clause and proposes heads; a model reader read
  all 129 and decided each. `scripts/michigan_carveout.py check` holds the 111 quotations to
  their clauses. One reading; no second reader.
- **What it cannot say.** One buyer, one date: named cases and a count, not a rate. An
  exception that stands outside the cap's clause (in a data schedule, say) is not found, so
  "not named" is a floor for what is outside the cap, not a finding that the cap covers it.
  Where the indemnities are out, third-party claims over a data breach are out with them even
  if data is not named. A head is counted whole where the clause takes out one limb of it (one
  indemnity of several; injury only where grossly negligent); the notes say which.

## State of Indiana contracts (Office of Technology, Public Contract Search)

**Standard protocol (v0.50.0).** Indiana's contracts now enter the product the way Texas's do
(`references/state-contracts-protocol.md`), under the same rule: a contract whose vendor has a
record in `data/vendor-corpus.yaml`. One matched, Microsoft (contract 91247), recorded in
`data/signed-agreements.yaml`: read whole, file pinned, 22 quotes found in it; 33 of its 105
pages are scans without text (order forms, the discount disclosure, five pricing and reference
amendments) and four fields are `unclear` for that reason. The cap survey below stays as
background and is not shown in the engine or the workbench.

**State:** Listed 2027-01-02 (`data/indiana-iot-contracts.yaml`); twenty originals read in a pilot
(`data/indiana-pilot-sample.yaml`); then the contractor's cap on liability and what stands outside
it read across the 137 active contracts (`data/indiana-cap-readings.yaml`); no figure moved

The State's Public Contract Search (`secure.in.gov/apps/idoa/contractsearch`) runs in the browser
and asks its own service for rows; `scripts/indiana_catalogue.py list` asks it the same way. It
shows 207,542 actions across all agencies. An action is a new contract, an amendment or a
renewal, each with its own PDF on `contracts.idoa.in.gov`. **The search gives no description of
what a contract buys**, so the frame cannot be a word list as Michigan's was: it is one buying
office, the Office of Technology. Its 2,414 actions group into 1,132 contracts; 137 are active
and listed (106 vendors, 320 documents, 117 with the original), 994 expired are counted, and 1
whose vendor reads as a person is counted and not listed. The zip code the search shows is not
kept. This is the interface the page uses, not a documented one. The table of 124 current
Quantity Purchase Agreements on `www.in.gov` links no documents and was not used.

**Pilot, 2027-01-02.** Twenty originals in a seeded walk, one a vendor, all with a text layer.

- **Indiana's own form has no limitation of liability.** The Professional Services Contract
  says only that the contractor "shall be and remain liable … for all damages to the State caused
  by the Contractor's negligent performance". Michigan's form caps the State and is silent on
  the contractor; Indiana's is silent on both.
- **A cap arrives on the contractor's paper.** Where the State signs a contractor's form
  contract it puts an addendum before it. The addendum's standing list of deleted provisions
  (indemnity by the State, foreign law, automatic renewal and the like) does not name limits of
  liability, so the form contract's cap stands.
- **Much of the office's list is not procurement.** Fourteen of the twenty are broadband grants
  or agreements with counties and a university.

**The cap and its exceptions, read across the frame, 2027-01-02.** Rubric
`references/indiana-cap-rubric.md` fixed both questions together, after the pilot and before any
other document was opened. Scope is judged mechanically from the vendor's name and the first
700 characters of the earliest file: 54 contracts in scope (47 vendors), 83 out (grants,
memoranda, governmental bodies). 300 of the 320 files had a text layer.

- **In scope, 37 contracts could be read: the contractor is capped in 20, capped for a named
  service only in 2, and uncapped by silence in 15.** 17 could not be read: in 15 the original
  is not in the search and no later action speaks to liability, 1 original is a scan, and 1
  refers to a cap in an agreement the file does not hold (Carahsoft, for Salesforce).
- **Whose paper the cap is on** (20): the contractor's form contract, 13; another public body's
  cooperative master agreement (NASPO ValuePoint, a county's contract), 4; a clause the State
  added to its own contract, 3 (EMC at $10,000,000, Mainline at $250,000, SHI at a year's fees).
- **What a cap rests on** (20): the fees of a period, 8 (twelve months in 6, three months in 2);
  the fees of the whole contract or order, 5; the greater of two measures, 3 (each with a floor
  of $3,000,000 or $5,000,000); a fixed sum, 2; service credits or nothing, 2. The same wording
  caps both parties in 5.
- **What stands outside the cap** (20): 11 take at least one liability out, 7 take nothing out,
  and in 2 the clause cannot be read through. Out of the cap, by head: indemnities 6, injury and
  property damage 5, infringement 4, misconduct 3, data or confidentiality 2, anything else 2.
  None gives a head its own separate cap. Michigan's capped contracts took data out or capped it
  apart in 59 of 121; here data is named in 2 of 20.
- **Silence needs care.** Of the 15 classed uncapped by silence, 13 were classed by pattern
  (no file prints a passage) and 2 by a reader (the clause excludes consequential damages only;
  the passages relieve the contractor for the State's own content). In 4 of the 15 a third or
  more of the pages have no text (Crown Castle, Avtex and two Indiana Interactive contracts): a
  scanned form contract or exhibit sits behind a typed addendum, and silence there is the text
  layer's. Cable One's attachment has a text layer that does not decode. The safe count of
  contracts read whole and silent is 10.
- Out of scope, for comparison: 81 read, 1 capped (a university's own agreement).
- **How it was read.** Patterns classed 109 contracts, as `uncapped-silent` or `not-read`, the
  only classes the rubric lets them give; a model reader classed the other 28 from the passages
  the script prints and from the file where those did not settle it. `scripts/indiana_cap.py
  check` holds all 34 quotations to their files. One reading; no second reader.
- **Where the reading left the rubric.** Two places, both recorded in the readings file. The
  rubric foresaw a cap on the vendor's paper or the State's; four stand in a cooperative master
  agreement, and `paper` has a third value for them. And the Carahsoft contract is `not-read`
  though its files have text, since the cap it refers to is elsewhere.
- **What it cannot say.** One buying office, one date: named cases and a count, not a rate.
  The frame is not Michigan's (a buyer, not a word list over all agencies), so the two counts
  stand side by side and are not added. An exception outside the cap's clause is not found.
  Two clauses are set in two columns that the text layer runs together; their quotations are
  the fragments that stand whole (Comcast, twice). The addendum's sentence on negligent
  performance is not read as lifting a form contract's cap; one addendum (Metro Fibernet) says
  so itself, and a court might read the others differently.

## SRS Acquiom deal terms study; Common Paper benchmark report

**State:** Open, as citable context only

Proprietary. The only outside figures for the private-deal lens and for signed SaaS terms; never
blended into a figure

## Columbia definitive M&A agreements corpus

**State:** Open

About 7,900 agreements, 2000-2020, machine-extracted provisions; host not reachable from the build
session on 2026-12-19, licence unread

## Stanford Material Contracts Corpus

**State:** Declined

CC BY-NC-SA: non-commercial

## CLAUDETTE-ToS

**State:** Declined

Consumer population; "unfair" is a normative label

## Proprietary deal-point studies

**State:** Declined

Citable context only, never bundleable
