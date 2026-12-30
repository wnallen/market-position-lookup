# Methodology

How the index is built and how each figure is gated. Counts here are as of the last
release; `python3 scripts/query_market.py stats` prints what the bundled index holds now.

[Back to the README](../README.md)

Contents: [Corpora](#corpora) · [Statistics](#statistics) · [Strata](#strata) · [Gates](#gates) · [Focal values](#focal-values) · [Exemplars](#exemplars) · [Individuals](#individuals) · [Retrieval aliases](#retrieval-aliases) · [Known gaps](#known-gaps) · [Stale vendor records](#stale-vendor-records) · [Counterparty view](#counterparty-view) · [Per-supplier view](#per-supplier-view) · [Cross-corpus lenses](#cross-corpus-lenses) · [Confidence and validation](#confidence-and-validation) · [Filed is not signed](#filed-is-not-signed) · [Whose filing, and what was left out](#whose-filing-and-what-was-left-out) · [Measurement kinds (schema 1.2)](#measurement-kinds-schema-12) · [Provenance pins (vendor corpus)](#provenance-pins-vendor-corpus) · [Named vendors](#named-vendors) · [SLA detail](#sla-detail) · [Reference forms](#reference-forms) · [Signed agreements](#signed-agreements) · [Drafting precedents](#drafting-precedents) · [Machine-readable output](#machine-readable-output) · [Reader error, stated beside the figure](#reader-error-stated-beside-the-figure) · [Known calibration limits](#known-calibration-limits)

## Corpora

### 1. ContractNLI (Koreeda & Manning, Findings of EMNLP 2021), CC BY 4.0

607 real NDAs, each annotated against 17 fixed hypotheses as Entailment (provision present),
Contradiction (opposite position), or NotMentioned.

### 2. CUAD v1 (Hendrycks et al., NeurIPS 2021 Datasets & Benchmarks), CC BY 4.0

510 EDGAR-filed commercial contracts with 41 expert-labeled categories; 35 negotiation-relevant
categories indexed for presence, a governing-law jurisdiction categorical (dictionary-classified
from gold spans, split/unparsable/absent excluded and counted), and 4 numeric magnitudes (renewal
term, renewal-notice period, initial term, warranty duration) parsed from gold spans with context-
keyword selection, plausibility bounds, per-stratum parse coverage, and a manual spot-audit
recorded in the index.

### 3. MAUD (Wang et al. 2023, arXiv:2301.00876), CC BY 4.0 (Atticus Project)

153 public-target US merger agreements expert-annotated for the 2021 ABA Public Target Deal Points
Study; 29 presence and 26 categorical deal-point positions with deal-consideration strata,
including the MAE carve-out taxonomy with per-carve-out disproportionate-impact qualifiers as
conditional positions (denominator = deals carrying that carve-out).

### 4. A vendor public-terms corpus

124 SaaS and AI vendors: 56 enterprise agreements, 44 self-serve and 24 prosumer terms; 44 AI
providers. Model-extracted with mandatory evidentiary quotes (see the [harvest
protocol](../references/vendor-harvest-protocol.md)), with document-segment and AI-provider strata
and a second field set for AI-era terms (model training on customer content, output ownership and
indemnity, super-caps, SLAs, breach notification, price caps).

### 5. LEDGAR (Tuggener et al., LREC 2020; MIT licence in the authors' corpus folder)

51,633 EDGAR EX-10 exhibits filed 2016-2019, each paragraph labelled by its own heading: 25
boilerplate and general-clause positions as DECLARED prevalence, a floor, never an estimate (see
Measurement kinds), with filing-year and contract-family strata.

### 6. EDGAR merger agreements, 2022 onward

612 agreements and plans of merger filed as `EX-2` exhibits to Form 8-K between 2022-01-01 and
2026-11-30, PATTERN-READ: eleven of MAUD's yes/no questions about the Material Adverse Effect
definition, each answered by fixed wording patterns that agreed with MAUD's experts on at least
95% of MAUD's own agreements, with filing-year strata. It is the 2022-2026 continuation of the
MAUD lens, in a different measurement kind.

### 7. EDGAR negotiated services and technology agreements, 2022 onward

275 commercial relationships (155 technology, 120 other services) from 377 `EX-10` exhibits found
by three full-text searches (a data processing addendum; the name of a technology agreement; wider
technology wording), MODEL-READ under a fixed rubric using CUAD's own category definitions: twelve
CUAD categories, each indexed only because the readers, reading 100 CUAD contracts blind in two
draws, agreed with CUAD's experts on at least 90% of them. Every "present" rests on a quote found
verbatim in the filed text. The first rate-bearing lens on signed technology paper.

### 8. EDGAR tender-offer confidentiality agreements, 2022 onward

143 deal NDAs filed as exhibits (d) and (e) to Schedule TO-T and Schedule 14D-9, MODEL-READ under
a fixed rubric using ContractNLI's own hypotheses: eight of the seventeen are indexed, each only
because the same reader, reading 50 ContractNLI documents blind, gave the annotators' label on at
least 90% of them. Standstill, employee non-solicit period and term are also recorded; ContractNLI
does not label them, so they are quote-audited extraction with no agreement rate and say so.
Governing law is indexed too (`edgar-nda-governing-law`): the reader named the jurisdiction
Kleister-NDA's human labels give on 59 of 60 of its NDAs read blind. The same check does not
certify the term, which Kleister-NDA defines differently. The only dated NDA lens, and a narrow
one: public-company M&A.

### 9. EDGAR private-target purchase agreements, 2022 onward

150 drawn at random from 975 stock, equity and asset purchase agreements filed as `EX-2` exhibits
to 8-Ks, each MODEL-READ whole under a fixed rubric (139 are purchase agreements and indexed):
earn-out, escrow or holdback, indemnity escrow, R&W insurance, working-capital adjustment, seller
non-compete, indemnity basket and cap, survival of the representations and its period. No open
corpus labels private deals, so there is NO expert check: every "present" rests on a quote found
verbatim in the filed text, and a second model reader re-read 15 for consistency. A sample, so
each figure carries sampling error; and the deals are ones a public company found material enough
to file, as buyer or seller. A pattern reader was tried first, failed its check on eight of nine
questions, and feeds nothing.

### 10. EDGAR licence and distribution agreements, 2022 onward

CUAD's two largest title families given a recent lens. Full-text search listed 3,186 `EX-10`
exhibits under the name of a licence or a distribution, reseller or franchise agreement (search
frame fixed before any exhibit was opened); 400 of the 2,052 licence hits were drawn at random and
all 1,134 distribution hits taken, and 271 distinct exhibits passed a title screen. 269 of those
(all but two over the 45,000-word limit), in two runs, were MODEL-READ whole under CUAD's own
definitions; 242 relationships with governing terms are indexed (152 licensing, 99 distribution-
reseller, by CUAD's title rule). The same readers read 94 CUAD licence and distribution contracts
blind, mixed into the same batches in two draws: 11 of 19 categories reached 90% agreement with
CUAD's experts over both draws and 85% on the second alone, and are indexed; the other eight are
withheld. Every "present" rests on a quote found verbatim in the filed text. Reader-expert
disagreements were not adjudicated, the two strata are half-samples and not a population mix, and
a search year that hit EDGAR's 10,000-result limit is listed only to that limit.

### 11. Payment terms in the signed services and technology agreements

the 275 relationships of (7), every exhibit MODEL-READ again on 2026-12-19 under a rubric fixed
beforehand: a payment period and its days, late-payment interest and its yearly rate, the
customer's right to withhold disputed amounts, suspension for non-payment, taxes on the customer,
withholding gross-up, and a stated mechanism for raising fees with whether it follows a published
index. No expert label exists: a reader of a different model re-read a random thirty blind and
every term reached 90% agreement, which is consistency, not accuracy. Payment terms often sit in
an order form that was not filed; such relationships are unclear and left out of the figure.

### 12. Indemnity terms and acceptance in the same agreements

the 275 relationships of (7), every exhibit MODEL-READ once more on 2026-12-19 under a rubric
fixed beforehand: whether either party gives an indemnity and, of those that do, whether it has
its own limit, sits under the general cap, or has a basket; notice of claims, the effect of late
notice, control of the defence and consent to settle; and an acceptance procedure for deliverables
with, of those that have one, deemed acceptance (and its days) and an exit after repeated failure.
No expert label exists: a reader of a different model re-read a random thirty blind and every term
reached 90% agreement (all but two 100%), which is consistency, not accuracy; the dependent terms
rest on few doubly-read agreements.

### 13. Non-disparagement in the same agreements

the 275 relationships of (7), every exhibit SCREENED on 2026-12-21 for a fixed word list and the
passages found MODEL-READ under a rubric fixed beforehand: a covenant not to make disparaging
statements about the other party, and whether it binds both. Every screened exhibit was read again
blind by a reader of a different model (99% agreement, 92% positive agreement). CUAD's own label
is wider (marks-use and reputation-conduct clauses); the same screen and reader scored against it
on all 510 CUAD contracts reached 87% agreement, under the 90% gate, so the CUAD-scope figure is
withheld and only the narrower covenant is indexed.

### 14. Early termination for convenience and change of control in the same agreements

the 275 relationships of (7), SCREENED on 2026-12-21 for a fixed word list per term and the
passages found MODEL-READ under a rubric fixed beforehand. Termination for convenience counts only
an early exit without cause (at any time or on notice before the term ends), never a right not to
renew. Against CUAD's experts on a random 150 contracts the screen and reader agreed on 92%
(termination for convenience) and 94% (change of control); a blind second reader of a different
model on 60 exhibits agreed on 98% and 92%. MFN, scored on all 510 CUAD contracts, reached 96%
agreement but 71% sensitivity, under the 80% gate, and is withheld.

### 15. Transition assistance in the same agreements

the 275 relationships of (7), SCREENED on 2026-12-21 and MODEL-READ under a rubric fixed
beforehand: services continued, or a handover to the customer or a successor, after termination or
expiry. Narrower than CUAD's Post-Termination Services by design, so only its specificity against
that label is gated (95%); a blind second reader of a different model on 60 exhibits agreed on
97%. Exclusive dealing (CUAD specificity 75%) and uncapped liability (CUAD sensitivity 42%: CUAD
also counts carve-outs from the consequential-damages exclusion, which the rubric excludes) failed
gates fixed beforehand and are withheld.

### 16. Customer no-solicit, covenant not to sue and rights of first refusal in the same agreements

the 275 relationships of (7), SCREENED on 2026-12-21 for a fixed word list per term and MODEL-READ
under a rubric fixed beforehand; every screened CUAD contract was read too, so each term is
checked against CUAD's experts on all 510. Agreement 96% (no-solicit), 90% (covenant not to sue)
and 95% (ROFR); a blind second reader of a different model on 60 exhibits agreed on 98% or more.
Third-party beneficiary reached 89% against CUAD, under the 90% gate, and is withheld.

### 17. Licence grants in the same agreements

the 275 relationships of (7), SCREENED on 2026-12-22 for licence, permission-to-use, transfer,
perpetual and affiliate words and MODEL-READ under a rubric fixed beforehand; a random 250 CUAD
contracts read as a check. Licence grant 94% agreement with CUAD's experts, perpetual or
irrevocable 98%, affiliate licensee 96%. A licence counts in either direction and the direction is
not recorded, so no figure is the share in which the customer is licensed; a blind second reader
of a different model on 60 exhibits agreed on 91% or more. Non-transferable licence reached 89%
against CUAD, under the 90% gate, and is withheld.

### 18. The renewal notice period in the same agreements

the 275 relationships of (7), SCREENED on 2026-12-22 for renewal, expiry and continuation words
and MODEL-READ under a rubric fixed beforehand; every screened CUAD contract was read too, so the
term is checked against CUAD's experts on all 510 (91% agreement) and the days against the days
parsed from CUAD's expert spans (93 of 95 exact). A blind second reader of a different model on 60
exhibits agreed on 97%, and on every number both gave. Which party must give the notice is not
recorded.

### 19. Data residency, a named security standard (SOC 2, ISO 27001 and the like) and business continuity in the same agreements

SCREENED and MODEL-READ on 2026-12-22 under a rubric fixed beforehand. NO EXPERT LABEL EXISTS for
any of them: a blind second reader of a different model on 60 exhibits (92-100% agreement) and a
whole-text reading of 20 random exhibits, to see what the screen misses, are the only checks, and
they measure consistency, not accuracy. Concrete security safeguards were read too but withheld:
the whole-text reading found 7 and the screened reading 4.

### 20. Step-in rights, price benchmarking, a ban on publishing benchmarks and a supplier IP non-infringement warranty in the same agreements

the same method and checks as (19), no expert label. Change control was read too but withheld: the
whole-text reading found 8 and the screened reading 6.

## Statistics

per position × stratum: present-share and addressed-either-way share, each with a Wilson 95% score
interval. Contradiction is reported separately from silence — an active counter-position in market
drafts is negotiation-relevant information that a bare presence rate destroys.

## Strata

corpus-specific. ContractNLI: `all` (607), `web-form` (375), `sec-filed` (232) — no-solicitation
is the canonical divergence (≈7% web vs ≈46% SEC-filed). CUAD: `all` (510) plus contract-type
families with n≥30 (`marketing-alliance`, `services-outsourcing`, `distribution-reseller`,
`licensing`, `supply-manufacturing`), keyword-classified from titles, plus agreement-vintage
strata (`vintage-pre-2010` n=174, `vintage-2010-2015` n=86, `vintage-2016-plus` n=175) classified
from Agreement Date gold spans (~85% of docs dated; undated docs appear only in non-vintage strata
— non-random missingness; vintage divergence mixes drafting-era drift with contract-type mix
shifts). Cross-stratum divergence ≥15pp is flagged at query time.

## Gates

any stratum with n < 30 (presence) or parsed-n < 30 (distribution) returns INSUFFICIENT and no
figure; distribution parse coverage < 50% triggers a mandatory non-random- missingness caveat
(date-form terms, redacted values, and bespoke formulations do not parse, and their absence is not
random).

## Focal values

distribution strata additionally carry a `top_values` frequency table (recurring magnitudes with
counts, singletons excluded) — negotiators anchor on focal numbers (30/60/90 days) that
percentiles alone hide.

## Exemplars

up to 3 clause-shaped evidence spans per position (verb-bearing, sentence- bounded, one per source
document), quotable under CC BY 4.0 with attribution. Spans are relevance-scored against the
position's hypothesis (operative clauses preferred over consequence sentences and oblique
entailments), stratum-tagged, and selected for per-stratum coverage; the query engine lists the
active stratum's exemplar first.

## Individuals

company names identify the documents read and stay; people's names do not belong in a market read.
No exemplar that names an individual is selected and no exhibit title keeps a signature block
(`scripts/personal_data.py`, pinned by the tests). It is a pattern check (courtesy titles,
signature marks, phone and social security numbers), not name recognition. Where an individual is
a party to a filed agreement, the readings files still carry that name as the party.

## Retrieval aliases

`data/aliases.yaml` maps common lawyer phrasings ("limitation of liability", "non-solicit",
"evergreen") to position ids so a vocabulary miss is not reported as out-of-corpus. Aliases affect
resolution only, never statistics.

## Known gaps

`data/coverage-gaps.yaml` lists provisions negotiators ask about that no position measures (change
control, the amount of an indemnity cap, security safeguards, the sizes of earn-outs, escrows and
caps in private deals, and others; `gaps` lists all of them). A term naming one returns KNOWN GAP
— the reason, and the nearest positions with a note on how they differ — instead of a bare NO
MATCH, so "no figure exists" is told apart from "phrase not recognised". A gap never carries a
figure; exit code 2 and the JSON gate `NO_MATCH` are unchanged, with a `known_gap` object added.
Resolution matches whole words, and a gap outranks a weaker match: the longer of the gap phrase
and the alias found in the term wins, so "indemnity cap amount" is a gap while "personal data
breach notification" still reaches breach notification. When an alias or description accounts for
the whole term, positions reached only through a shorter alias inside it drop out: "indemnity cap"
returns the two positions on a limit for the indemnity, not every position aliased to "indemnity".
The tests fail if a gap phrase also reaches a position.

## Stale vendor records

a vendor's terms are read on one day and change without notice. The counterparty view prints each
record's harvest date, and flags any record read more than 90 days ago as STALE (the text view and
the workbench count to the day you read them; `--json` carries `age_days_at_build` and
`stale_at_build`, counted to the index build date).

## Counterparty view

`vendor NAME` turns the vendor corpus around: instead of one provision across 124 vendors, one
vendor across every provision. Read from the customer's seat, their public terms sort into PUSH (a
vendor-side term they have or a customer-side term they lack, with the leverage call and framing
line the deal sheet would give), ALREADY ON YOUR SIDE, and their numbers and formulations placed
against the market. Each figure is for the vendor's own segment where that slice clears the gate,
otherwise the whole corpus, through the same gated payload as `query`. Which side a term favours
is curated in `data/vendor-view.yaml` (a reading, not a measurement). WHAT THEY SIGNED sets each
executed agreement with that vendor beside its opening paper, field by field: MOVED (with
direction where the field has a side), SAME, or not comparable (unread, not applicable, or a
figure the filer omitted). `moves` gives the same comparison across all vendors, grouped by field.
These are named cases: no count of them is offered as a share, and the opening paper is the
vendor's current terms, so a difference is a pointer to read the signed text. A counterparty with
no public terms in the corpus (Palantir, CoreWeave) prints its signed cases only. The workbench
has a page per vendor, reached from the home page or by typing the name.

## Per-supplier view

`supplier NAME` lists every buyer-drafted master a supplier is on (the two NASPO masters, the
Washington addendum, Sourcewell, the New York OGS contractor list) beside agreements on its own
paper. Where the signed copies were compared it says whether each quoted wording is in that
supplier's own copy, and quotes what its copy changes and what its proposal commits to. A
contractor on the OGS list gets the buyer's wording only: its copy was not read. For the two NASPO
masters every published copy was compared with the template: the view quotes what a copy says in
place of the recorded wording, the State's own list of that copy's negotiated sections, that
supplier's changes (for many, an added liability cap), and an outcome for every section the header
lists, so a copy's unrecorded changes are a stated gap. Fourteen corpus vendors are on that list
and `vendor NAME` points to it. Named cases, never a rate; `supplier` alone lists the parties
named in more than one agreement.

## Cross-corpus lenses

`data/concepts.yaml` groups positions measuring the same concept in different corpora; queries
print the sibling lenses' gated one-line figures (never blended — the lenses answer different
questions), so an INSUFFICIENT lens still points at the corpus with a citable figure.

## Confidence and validation

the `CONFIDENCE` tier is the sample size (30 to 199 MODERATE, 200 or more HIGH) held down by how
the figure was checked. Every read prints a `VALIDATION` line with one of five grades: `expert-
annotated` (114 positions), `expert-benchmarked` (61: a model or pattern reader scored against
expert labels), `model-agreement` (137: a second model reader only), `unchecked` (18: quote-
audited, no accuracy rate recorded) and `declared` (25). The last three never print HIGH: a large
sample narrows the interval, it does not make the reading right. No person has yet checked a
model-read figure (`review/spot-check-sheet.csv` is unfilled).

## Filed is not signed

"2022 onward" is when an exhibit was filed. Of the 275 services and technology relationships 196
are dated 2022 or later, 63 earlier (back to 2006) and 16 state no year; of the 242 licence and
distribution relationships, 136 against 88 (18 undated). Every position of those fourteen corpora
has the strata `signed-2022-plus` and `signed-pre-2022`. Five figures differ by 15 points or more
between them: early termination for convenience (57% against 79%), assignment to an affiliate (60%
| 45%), a customer indemnity in technology agreements (91% | 74%), and insurance (50% | 77%) and
audit rights (66% | 82%) in licence and distribution agreements.

## Whose filing, and what was left out

two covariates of a filed exhibit that no rubric reads split every position of the same fourteen
corpora (`scripts/edgar_covariates.py`). `filer-is-customer` and `filer-is-supplier` say which
party put the agreement on EDGAR, worked out from the names the readings hold by four fixed rules
(the filer's name matches one party; its first distinctive word does; a former name or co-
registrant on EDGAR's own record does; or the other party is a university or public body): 130
against 68 of the 275 services and technology relationships (77 not placed) and 109 against 62 of
the 242 licence and distribution relationships (71 not placed). A filer that is a parent under an
unrelated name stays unplaced: nothing is placed from recall of who owns whom. It is the seat the
sample was drawn from, not a reading of whose paper it is or whom a term favours.

`terms-omitted` and `filed-in-full` say whether the filer left terms out under Item
601(b)(10)(iv): each of the 646 exhibits was fetched once and its omission marks and legend
counted in the filed text (`data/edgar-exhibit-redaction.yaml`; marks hiding a contact detail are
not counted). 149 of 275 and 137 of 242 relationships have terms omitted. Those are the longer
agreements and carry more of many clauses (insurance in licence and distribution agreements 78%
against 36%), so the split shows two populations, not an effect of omission; for a NUMBER it is a
warning that the values on file are the ones filers chose to show. Early termination for
convenience is 70% where the customer filed and 47% where the supplier did; late-payment interest
58% against 34% (as measured on 2026-12-23, before the former-name rule placed 20 more exhibits;
`query` prints the current split).

`filer-industry-technology`, `filer-industry-life-sciences` and `filer-industry-other` split the
same positions by the industry code EDGAR holds for the filer (`data/edgar-filer-profile.yaml`,
one filing header a filer; 481 of 492 filers have a code): 70, 59 and 141 of the 275 services and
technology relationships and 22, 130 and 85 of the 242 licence and distribution relationships. It
is the filer's industry, not the agreement's subject. Twenty-two presence figures differ by 15
points or more between two groups of 30 or more: IP ownership assignment is 81% where a life
sciences company filed and 44% where a technology company did; insurance in licence and
distribution agreements 79% against 40% elsewhere.

`filer-size-large` and `filer-size-smaller` split them by the filer category EDGAR lists today
(`category` in the same file, from EDGAR's submissions record; 446 of 492 filers have one): 39
relationships filed by a large accelerated filer against 201 by a smaller reporting company, non-
accelerated filer or emerging growth company, of 275 (35 in neither), and 23 against 183 of 242. A
contract is material more easily to a small company, and the split shows it: five in six placed
relationships come from the smaller group. Nineteen presence figures differ by 15 points or more
between the two: a dispute escalation step 74% against 30%, audit rights 90% against 59%, a right
to withhold disputed amounts 72% against 45%. It is today's category, not the filer's size at
signing, and never the other party's.

## Measurement kinds (schema 1.2)

every corpus declares how its numbers were measured — `expert-annotated` (ContractNLI, CUAD, cap
layer, MAUD), `model-extracted` (vendor corpus), `census` (estate), `declared` (LEDGAR: a contract
counts only when it HEADS a paragraph with the provision, so the figure is a floor — a high floor
supports "standard", a low one supports nothing, and the engine reads it that way; a keyword-
SCREENED model reading whose recall was tested on fewer than 30 agreements with the term is read
as the same sort of floor, because an agreement the screen did not match is absent unread),
`pattern-read` (EDGAR merger agreements: fixed regular expressions over a located passage, shipped
only for questions where the reader matched MAUD's expert labels on at least 95% of agreements, on
the whole set and on a half kept out of tuning; the agreement rate prints in every figure's caveat
and the interval beside it is sampling error only); `change-event` is reserved. The kind prints on
every figure; cross-corpus siblings of a different kind are listed under a separate OTHER
MEASUREMENT KINDS label (a different sort of number, never a second estimate); the merger and
`validate` hard-fail on undeclared or inconsistent kinds, so a future non-expert layer cannot
masquerade as expert prevalence.

## Provenance pins (vendor corpus)

records are pinned to immutable snapshots of the Open Terms Archive's verbatim terms mirror
(commit SHA + version date), with every evidentiary quote re-verified against the pinned snapshot
where the archive tracks the harvested document (`scripts/ota_sync.py`; 44/124 pinned and 38 fully
verified, as the index records (`ota_pinned`, `ota_verified`): records harvested live from vendors
the archive does not track carry no pin, and a record re-harvested after the archive's last
version of its document is no longer verified against it, across the archive's general and GenAI
collections). `verify` re-checks all pins (reproducibility); `changes` detects, per vendor and per
quoted field, the first archived version where the cited language moved — dated, quote-anchored,
per-vendor facts, never aggregated into a change rate (the archive's version panel is unbalanced
by orders of magnitude).

## Named vendors

every vendor-corpus stratum carries the names behind each count (`vendors`: present / absent /
unclear, or per category or magnitude) and the position carries each named vendor's evidentiary
quote (`vendor_quotes`). Queries print them as VENDORS and VENDOR LANGUAGE and the workbench as
"Named vendors", so "6 of 64" opens into which six. On a gated stratum every surface shows only
the vendors that have the term (or the value each states), as NAMED CASES — anecdote, never a
share or a percentile; the absent and unclear lists, and so the denominator, stay withheld.

## SLA detail

where a vendor commits to a quantified SLA, the record also holds the uptime percentage, the
maximum service credit, whether repeated failure gives a termination right, and whether the SLA
covers all paid plans. A vendor with one SLA per service is scored on its core service's SLA,
named in the record. Forty-seven vendors carry an SLA (as firm or efforts undertakings, recorded
apart with the remedy since 2026-12-19), so the detail positions report on `all` (the maximum
credit from the 34 that state one); the enterprise slice (31) reports on all but the maximum
credit, and the self-serve, prosumer and AI-provider slices are below the gate and answer as named
cases.

## Reference forms

seven CC BY 4.0 standard-form agreements (Common Paper, Bonterms) are recorded in `data/reference-
forms.yaml` at pinned commits and printed beside vendor figures as REFERENCE FORMS — a committee
default to compare the market against, never a record and never in a denominator.

## Signed agreements

`data/signed-agreements.yaml` holds executed agreements from two sources: public procurement
records (Texas DIR with AWS, Oracle and Cisco; the NASPO ValuePoint master agreements signed by 24
and 56 suppliers; the New York OGS manufacturer umbrella contract, read as the form OGS publishes;
Virginia VITA with Microsoft and Everlaw; the Sourcewell software contract and the Washington DES
cloud addendum, 13 signed copies each) and thirty-five exhibits filed on SEC EDGAR (Google Cloud
with Block.one, Snap, Planet Labs and Workiva; Google Maps with Uber; an AWS pricing addendum with
VTEX; Salesforce reseller agreements with nCino and Veeva; Palantir with Wejo, Energy Vault and
Voyager; Castlight with Anthem, Relativity with KLDiscovery, Marqeta with Square, Backblaze with
CoreWeave; Tavus with Earlens, NTT DATA with Graphic Packaging, Navitaire with Spirit Airlines;
eight AI-compute agreements in which OpenAI, Anthropic, Microsoft or Meta is the buyer; and nine
more found by searching for the fields with fewest readable cases, listed under v0.22.0 in `CHANGELOG.md`). Negotiated outcomes printed beside the opening-paper figures as SIGNED AGREEMENTS. Named
cases, never counted and never a rate. SEC filers may omit figures, so a cap can be recorded as
present with its amount unreadable.

## Drafting precedents

`data/acord-exemplars.yaml` holds clauses attorneys rated 4-5 stars for a drafting query (ACORD,
CC BY 4.0), printed as DRAFTING PRECEDENTS — language to draft from, never evidence of prevalence.

## Machine-readable output

`--json` on `query`/`compare` emits structured payloads with identical gates and exit codes; gated
figures are absent from the payload rather than flagged, so downstream consumers cannot quote what
a gate withheld.

## Reader error, stated beside the figure

a model-read EX-10 figure prints a READER-ADJUSTED line: the figure corrected for the reader's
misses and false finds on the calibration contracts, its interval the envelope of two views of who
was right where reader and experts differ (the experts' labels as published; those labels changed
only where two adjudicators, apart, both sided with the reader). The raw figure, its Wilson
interval, the bands and the leverage call are unchanged. The vendor corpus has no expert labels;
its accuracy comes from a blind second reading of 36 vendors with every difference adjudicated
twice (plus, since 2026-12-05, a second reading of 33 more vendors for the SLA details and the
breach deadline alone, and of 36 of the 69 DPAs read for their terms; 9 more DPAs, read on
2026-12-19 by two readers with a call written only on agreement, are outside it), and each vendor
position's caveat gives the result. In both cases the second opinions are models, not experts.

## Known calibration limits

each corpus prints its own calibration notes, and they differ. The NDA corpus skews toward short,
simple forms and mixes one-way and mutual NDAs; the expert-annotated corpora (ContractNLI, CUAD,
MAUD) were collected by about 2021, so newer provision types are absent from them by construction
— AI-era terms exist only in the vendor corpus, which describes opening paper and over-represents
AI and self-serve vendors; LEDGAR figures are floors on 2016-2019 filings.
