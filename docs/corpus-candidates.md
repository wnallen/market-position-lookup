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

**State:** Shipped 2026-12-20 as named cases for 32 corpus vendors and nine outside it; the other
333 listed agreements were surveyed (2026-12-24: `data/vendor-gsa-candidates.yaml`, 306 with a
text layer) and all 300 within the word limit are read and counted (`scripts/build_index_gsa.py`,
corpus `gsa-csa-2026`, eighteen positions; a seeded sample of 120 first, then the rest; 80 read
twice, rules committed before each reading)

Carahsoft publishes the Commercial Supplier Agreements GSA approved for its schedule (374
manufacturers). Forty-one were read once under the fixed rubric and set beside the vendor's record
(`scripts/vendor_gsa.py show`), never counted; all quotes matched the text. Dropped auto-renewal,
unilateral change and arbitration are marked as the federal rule (GSAR 552.212-4(w)), not
concessions. A `-> absent` without a quote usually means a thinner pass-through file, not a
withdrawn term. Five files are for a different product line than the record (Confluent, Elastic,
Microsoft, MongoDB, Oracle) and say so. Outside the corpus: Snowflake, ServiceNow, SAP, Box,
SentinelOne, Wiz, Akamai, Five9, JFrog. AWS's file is a 2012 scan read from OCR: access terms
under which AWS is not liable to the buyer, who looks to the reseller. Not read: IBM, Tableau
(Salesforce's terms were read), LexisNexis Special Services (a different business from the corpus
record), SAP NS2. GSA's clause text was not fetched. Florida FACTS and GSA eLibrary became
reachable the same day. Looked at on 2026-12-24 and neither harvested: GSA eLibrary's `robots.txt`
disallows everything under `/ElibMain/` but its home page, so it is not a source for an automated
client (one contractor page was fetched before the file was read; nothing from it is kept); FACTS
is a search form answered by postbacks with no `robots.txt`, and would need a search by vendor
name like Texas DIR's, not yet written

## UK contract registers (Contracts Finder, Find a Tender)

**State:** Shipped 2026-12-20 as named cases: 19 signed contracts, one a vendor; the rest of the
register is open

Contracts Finder's API was searched for awards made to a vendor in its own name: 1,820 awards to
57 vendors, 696 of them call-offs under a framework, 396 notices with attachments (`data/vendor-
uk-candidates.yaml`). Per vendor the most recent attachment passing a mechanical screen was read
once under the fixed rubric (`scripts/vendor_uk.py show`); all quotes matched. Fourteen are
G-Cloud call-offs, two are other framework order forms (Oracle, Salesforce), two are vendor paper
(SAP with HMRC, LexisNexis) and two buyer paper (ServiceNow with DWP, Qualtrics with Dstl). What
the order forms show is how far vendors moved the framework's default cap (the greater of £500,000
or 125% of yearly charges): Microsoft, MongoDB and Freshworks to 100% of charges, Google to a
£25,000 floor, Zoom to a £100,000 floor, RingCentral to £100,000 or 50%, Databricks to the
contract sum; Microsoft also struck the buyer's 30-day exit. Sixteen vendors' attachments failed
the screen (scans, one-page notices). The register refuses a plain client on attachment links;
they were fetched with the repo's browser-style client with the maintainer's leave. Find a
Tender's award feed carried no documents Also shipped 2026-12-20: the order-form liability row of
125 G-Cloud call-offs across 16 vendors, copied verbatim (`data/vendor-uk-orderforms.yaml`):
Microsoft's states 100% of the charges in 22 and the framework default in 1; MongoDB's 100% in 13.
Named cases, never a rate.

## EDGAR EX-10 cloud agreements

**State:** Shipped v0.18.0 (signed cases), v0.25.0 and v0.27.0 (negotiated-agreement lens)

Exhibit downloads need a declared contact in the request header (`EDGAR_USER_AGENT`)

## EDGAR EX-10 licence and distribution agreements

**State:** Shipped 2026-12-20, read out 2026-12-21 (`edgar-licdist-2022`)

All 271 screened exhibits but two over the word limit are read. More would need a wider download
from the listing (1,652 licence hits were not drawn) or a new search frame. `"exclusive license
agreement"` hit the search's 10,000-result limit in 2024, 2025 and 2026

## EDGAR frames outside the `EX-10` commercial searches

**State:** Harvested 2026-12-24 as manifests; one frame read and indexed (`edgar-rega-2022`, six
positions; `edgar-rega-licence-2022`, eight); one frame stopped

Four frames set from hit counts before any exhibit was opened (`scripts/harvest_edgar.py`).
`rega`: material contracts of Regulation A offerings (`EX1A-6` exhibits of Form 1-A, which the
`EX-10` searches never see), 392 listed, 250 unique, 190 distinct draftings, 56 titled as services
or software agreements and 42 as licence, collaboration or supply. `baa`: `EX-10` exhibits naming
a business associate agreement, 266 listed (45 already in a technology manifest), 114 distinct
draftings, 2 of them business associate agreements by title and 53 out of scope. `aup`: `EX-10`
exhibits naming an acceptable use policy, 123 listed (34 already held), 53 distinct draftings, 13
titled as services or software agreements. Both were screened mechanically on 2026-12-24
(`scripts/screen_edgar_frames.py`, `data/edgar-frame-screen.yaml`): of 159 distinct `baa` exhibits
31 show a business associate agreement's heading and 23 also speak of it five times or more; of 87
`aup` exhibits 21 and 7. Under the floor of 30 for a rate, both frames are closed: no rubric,
nothing read. `fpi` (`EX-4` material contracts of Form 20-F) was not harvested: the SEC answered
429 during the downloads and the run stopped, as the client requires; there is no manifest. Its
searches listed 392 to 2,555 documents a query. The `rega` services and technology titles were
then read (`scripts/build_index_rega_edgar.py`, rules fixed before reading, `data/edgar-rega-
readings.yaml`): 89 exhibits (the 56 services-and-software, 27 other and 6 untitled draftings) by
one model reader under `references/ex10-reading-rubric.md`, with 41 unused CUAD services contracts
mixed in blind. The reader called 44 other services, 21 technology, 13 goods, licence or other
commercial and 11 not commercial (three of those are exhibit stubs with no text); 62 services and
technology relationships carry governing terms. Every one of 277 'present' answers on the
calibration contracts carried a quote found verbatim. Against CUAD's labels 6 of 19 fields passed
the 90% rule fixed beforehand (anti-assignment, exclusivity, insurance, no-solicit of employees,
renewal term, warranty duration); 13 did not, and two of those (price restrictions, source-code
escrow) had no expert yes to test against (`data/rega-reader-audit.json`). Under rules committed
before it was made, a reader of a different model then read all 89 exhibits and the 41 calibration
contracts again, blind (`data/edgar-rega-second-readings.yaml`): the readers gave the same answer
on 98% of 1,691 exhibit answers and the same agreement type on 83 of 89, and none of the six
fields was withheld (pair agreement 99% to 100%, the second reader 90% to 98% against CUAD).
Corpus `edgar-rega-2022`, six positions over the 62 relationships, counted from the first reader:
anti-assignment 52 of 62 (84%), renewal term 27 (44%), insurance 21 (34%), exclusivity 15 (24%),
no-solicit of employees 10 (16%), warranty duration 5 (8%). The other 13 fields stay unindexed
though the readers agree on them, because neither agrees with CUAD at 90%. The 42 licence,
collaboration and supply titles were read next (`--set licence`, rules committed before reading;
one over the word limit is unread): 41 exhibits and 41 CUAD licence and distribution contracts, by
two readers of different models, each blind to the other, under `references/licdist-reading-
rubric.md`. The first reader called 31 licences, 4 distribution, 1 both, 4 other commercial and 1
not commercial; 38 relationships carry governing terms. Eight fields passed 90% against CUAD and
none was withheld by the second reading (pair agreement 98% to 100%): anti-assignment 30 of 38
(79%), termination for convenience 19 (50%), renewal term 16 (42%), audit rights 14 (37%),
insurance 9 (24%), uncapped liability 7 (18%), warranty duration 2 (5%), no-solicit of employees 1
(3%) (corpus `edgar-rega-licence-2022`). Every CUAD licence title had been read before by the
licence and distribution lens, so the calibration contracts are a seeded draw of 41 read afresh.
`baa` and `aup`: no rubric is written and no exhibit is read. No known gap is closed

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

Five of the six vendors whose hosts had not been allowed (Gong, Klaviyo, Freshworks, RingCentral,
Intercom) and five legal-technology vendors never tried before (Ironclad, Clio, Legora, Thomson
Reuters with its CoCounsel terms, LexisNexis). Each was read in full by two readers of different
models working apart, every difference adjudicated twice (`scripts/vendor_tranche.py`,
`data/vendor-tranche.yaml`): 315 of 319 compared calls agreed. A second batch the same day, after
`success.qualtrics.com` was allowed, added Qualtrics (General Terms, DPA and service level
agreement) and read Thomson Reuters' DPA, found on its main site, into its record (DPA terms and
breach notification only): the two readers agreed on all 73 compared calls. A third batch read
LexisNexis's DPA and Clio's three exhibits (service levels, DPA, subprocessor list) into their
records, again only the DPA and service-level terms: all 64 compared calls agreed. A fourth read
Thomson Reuters' Data Security Addendum with the DPA that incorporates it: breach notice within 72
hours, audit reports and deletion at exit now present; all compared calls agreed. These records
are outside the seeded audits and carry no accuracy check; each vendor position's caveat says so.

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
