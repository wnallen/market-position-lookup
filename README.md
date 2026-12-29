# market-position-lookup

Empirical "what's market?" engine for contract provisions. Answers prevalence questions from a
bundled, reproducible index with Wilson 95% confidence intervals, strata, verbatim exemplar
language, and a hard insufficiency gate — so a market claim quoted in a negotiation traces to a
dataset run, not to model recall. It ships as a Claude Skill of the same name.

> **Disclaimer**
>
> This tool is provided for informational and workflow-support purposes only and does not
> constitute legal advice. Its outputs are statistical summaries of public corpora and may be
> incomplete, outdated, or inapplicable to any particular transaction. No attorney–client
> relationship is created by its use. Outputs must be reviewed by a qualified attorney before
> being relied upon or communicated to any counterparty. Empirical prevalence is not a legal
> standard and does not establish reasonableness, enforceability, or fitness of any provision.

## Install

Needs Python 3 (CI runs 3.12) and two packages:

```bash
git clone https://github.com/wnallen/market-position-lookup
cd market-position-lookup
pip install -r requirements.txt    # PyYAML; ruamel.yaml only for scripts/annotate_playbook.py
python3 scripts/query_market.py validate
```

The index is bundled, so queries and the workbench need no network access. Only the harvest
and rebuild scripts fetch anything, and the EDGAR ones refuse to run until `EDGAR_USER_AGENT`
is set to your own name and contact email.

To use it as a Claude Skill, keep the folder whole (`SKILL.md` at its root, with `data/`,
`scripts/` and `references/` beside it) and add it wherever your Claude product loads skills
from; for Claude Code that is a `market-position-lookup/` folder under `.claude/skills/`. The
folder should keep that name, which is the skill's and the repository's: where skills are
mounted under `/mnt/skills` the skill finds its own scripts by it. Elsewhere it falls back to looking for
`scripts/query_market.py` under the working directory and `~/.claude/skills`.

## Quick start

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

To review one contract against the index (a services or technology agreement, or an NDA):

```bash
R=scripts/review_contract.py
python3 $R prepare contract.docx --run /tmp/run      # .docx .pdf .txt .html -> text, and a brief per rubric (prompts/<key>.md)
# a model follows each brief: reads /tmp/run/docs/contract.txt under that rubric, writes /tmp/run/out/<key>.json
python3 $R status --run /tmp/run                     # what is read, what is stale, the next step
python3 $R review --run /tmp/run                     # quotes re-checked, then each answer beside its market figure
python3 $R review --run /tmp/run --md --brief        # for a narrow screen: off-market in full, the rest as counts
```

The reading uses the rubrics the index itself was read under, and each answer goes through the
same quote check: a "present" whose quote is not in the text is compared with nothing. A term
is called off-market only when the whole 95% interval is past a line (present and under 25%;
absent and at or above 60%; a number outside p25 to p75). Terms on which the reader failed its
calibration are shown but never flagged, and every "unusual to lack" is screened by keyword
because an absence has no quote behind it. The first rubric says what the document is: read it
first, since nothing is compared without it and a document outside the lenses is refused on it
alone. A services or technology agreement has seventeen rubrics: the first five are the core
review, the next eleven the later readings (payment, indemnity and acceptance, licence grants,
renewal notice, force majeure and the rest), reported under their reading's name, and the last
sets the contract beside vendors' published terms (opening paper, named as such on every finding); a keyword-screened floor is
printed as "at least X%" and never makes a term unusual to have. An NDA is read against deal NDAs where the reading finds a standstill, otherwise against
NDAs at large, unless `--nda-lens` says which. Text and markdown carry the same caveats. Each quote names the clause it sits in (and the page
of a PDF); a .docx's automatic clause numbers, which Word keeps out of the text, are rebuilt
from its numbering. The report is in plain words, with the index's ids under `--ids`. A run
folder is for one text: a reading older than the text is reported as stale. It is a report, not a redline: it says what is
unusual, and under WHOSE SIDE lists the terms that run one way (a cap that limits one party, indemnities
one party alone gives, the vendor corpus's vendor-side and customer-side terms) by the party favoured, which is a
curated reading and not a measurement. The contract and its reading stay in the run folder.

Or open **`workbench/market-workbench.html`** in a browser: the whole index as one offline
page. One search box finds provisions, issues, vendors, signed agreements, sources and the
filers of the agreements read. Sources lists every set of documents with what it measures and
what it looked for and withheld; where a figure's document list rebuilds the published count
(150 positions, 1,816 agreements) the provision page shows the documents behind it, each
quoted and linked to its filing, and each document has a page of everything read from it. The overview
maps every issue (each dot one provision in its own source) and lists where two sources
disagree. A provision page gives the figure with its interval first, what qualifies it
directly beneath, then a leverage call, a line you can say across the table (framing words
only, no figures), the same point in other sources side by side, a box to test a specific
number, and verbatim market language. Counterparties is a sortable table of the vendors with
a page for each, up to four vendors' paper side by side, and a button that turns one vendor's
paper into a deal sheet. Signed deals has a grid of the executed agreements, a page for each,
a side-by-side comparison of up to four, and every recorded difference between a signed
agreement and the same vendor's opening paper. The grid also carries the GSA-approved
agreements and UK contracts, tagged by source and filterable; a vendor's page lists them with
the liability row of each of its G-Cloud order forms. The `vendor` command prints a vendor's
public-buyer cases term by term (also for a vendor the index does not hold), and `moves` lists
them under each term. Each difference says why it differs: the vendor's own paper reads
differently for that buyer (the only kind worth citing), or it is NOT A CONCESSION: the
federal rule that binds every supplier, the buyer's or framework's own paper, or a customer
protection missing from a thin file with no quote behind it. A State's signed term is marked
STATE'S LAW where the text recorded for it names the State's own law, with the phrase found,
and each G-Cloud order form's stated cap is printed; the page and the `vendor_gsa.py`, `vendor_uk.py` and `vendor_uk_orderforms.py`
`show` commands print the cases themselves. Paste an issues list to match it to the index
in one pass: a line may be a provision's name or a sentence from your notes ("Vendor may
suspend service without notice"), and may carry its own number or formulation ("Auto-renewal /
90 days notice", "Governing law: New York"), which goes to the provision that measures it as
ours or theirs. Say whether you are the customer or the supplier and each term starts as
proposed or resisted accordingly (a curated reading in `data/party-direction.yaml`, changeable
row by row). A misspelling is put right and shown, and a line the index cannot
answer (a known gap, or no match) goes on the sheet in your words with no figure beside it.
The deal sheet sorts issues into strong ground, contested, uphill and no empirical support,
with your number, theirs and your notes on each, kept as named deals and saved as a Word
file or as Markdown (title, date, the caveats to read before citing, and the disclaimer
travel with it). Deleting a deal, clearing a sheet or removing an issue can be undone for a
few seconds. A quoted clause copies with its source; an SEC-filed exemplar names its filer
and filing date and links to the exhibit on sec.gov. Each figure shows how old its documents
are. The page
makes no network requests (its content security policy forbids them) and the deal sheet never
leaves the browser. The page also keeps the last eight pages opened and the display choices
there (a link in the footer forgets the pages), and a sheet built from a vendor's paper is
named for that vendor. All of it is kept unencrypted in that browser's local storage until it is
erased: anyone who uses that browser profile can read it, and so can other HTML files opened
from disk in the same profile or, where the page is hosted, every other page at the same
address (scheme, host and port). So host it only where nothing you do not trust is served
beside it, and on a shared computer erase it when you finish: delete a deal on the sheet,
press "Erase everything kept here" beside the sheet or in the footer, or clear the browser's
site data. The page runs one script, its own, named in its policy by SHA-256.

**Checking a copy.** A copy of the page that came by email or a shared drive may not be the
one published here, and a rewritten copy could read what a genuine one kept in the same
browser. Each release publishes the page's SHA-256 in
`workbench/market-workbench.html.sha256`. Take the checksum from this repository, not from
whoever sent the file, put it beside the copy, and run `sha256sum -c
market-workbench.html.sha256` (macOS: `shasum -a 256 -c`; Windows: `Get-FileHash
market-workbench.html` and compare by eye). A page you built from your own index has no
published checksum. The page is generated by
`scripts/build_workbench.py` from the same payload builder as `query --json`, so the
insufficiency gate is applied before the data reaches the page; `--check` verifies the shipped
page still matches the index, and that the checksum file is the page's.

## Methodology

- **Corpora:** (1) ContractNLI (Koreeda & Manning, Findings of EMNLP 2021), CC BY 4.0 — 607 real
  NDAs, each annotated against 17 fixed hypotheses as Entailment (provision present),
  Contradiction (opposite position), or NotMentioned. (2) CUAD v1 (Hendrycks et al., NeurIPS 2021
  Datasets & Benchmarks), CC BY 4.0 — 510 EDGAR-filed commercial contracts with 41 expert-labeled
  categories; 35 negotiation-relevant categories indexed for presence, a governing-law
  jurisdiction categorical (dictionary-classified from gold spans, split/unparsable/absent
  excluded and counted), and 4 numeric magnitudes
  (renewal term, renewal-notice period, initial term, warranty duration) parsed from gold spans
  with context-keyword selection, plausibility bounds, per-stratum parse coverage, and a manual
  spot-audit recorded in the index.
  (3) MAUD (Wang et al. 2023, arXiv:2301.00876), CC BY 4.0 (Atticus Project) — 153
  public-target US merger agreements expert-annotated for the 2021 ABA Public Target Deal
  Points Study; 29 presence and 26 categorical deal-point positions with deal-consideration
  strata, including the MAE carve-out taxonomy with per-carve-out disproportionate-impact
  qualifiers as conditional positions (denominator = deals carrying that carve-out). (4) A vendor public-terms corpus (124 SaaS and AI vendors: 56 enterprise agreements, 44 self-serve and 24 prosumer terms; 44 AI providers, model-extracted with mandatory
  evidentiary quotes — see the harvest protocol), with document-segment and AI-provider
  strata and a second field set for AI-era terms (model training on customer content, output
  ownership and indemnity, super-caps, SLAs, breach notification, price caps).
  (5) LEDGAR (Tuggener et al., LREC 2020; MIT licence in the authors' corpus folder) — 51,633
  EDGAR EX-10 exhibits filed 2016-2019, each paragraph labelled by its own heading: 25
  boilerplate and general-clause positions as DECLARED prevalence, a floor, never an
  estimate (see Measurement kinds), with filing-year and contract-family strata.
  (6) EDGAR merger agreements, 2022 onward — 612 agreements and plans of merger filed as `EX-2`
  exhibits to Form 8-K between 2022-01-01 and 2026-11-30, PATTERN-READ: eleven of MAUD's
  yes/no questions about the Material Adverse Effect definition, each answered by fixed
  wording patterns that agreed with MAUD's experts on at least 95% of MAUD's own agreements,
  with filing-year strata. It is the 2022-2026 continuation of the MAUD lens, in a different
  measurement kind.
  (7) EDGAR negotiated services and technology agreements, 2022 onward — 275 commercial
  relationships (155 technology, 120 other services) from 377 `EX-10` exhibits found by three
  full-text searches (a data processing addendum; the name of a technology agreement; wider
  technology wording), MODEL-READ under a fixed rubric using CUAD's own category definitions:
  twelve CUAD categories, each indexed only because the readers, reading 100 CUAD contracts
  blind in two draws, agreed with CUAD's experts on at least 90% of them. Every "present" rests on a quote
  found verbatim in the filed text. The first rate-bearing lens on signed technology paper.
  (8) EDGAR tender-offer confidentiality agreements, 2022 onward — 143 deal NDAs filed as
  exhibits (d) and (e) to Schedule TO-T and Schedule 14D-9, MODEL-READ under a fixed rubric
  using ContractNLI's own hypotheses: eight of the seventeen are indexed, each only because the
  same reader, reading 50 ContractNLI documents blind, gave the annotators' label on at least
  90% of them. Standstill, employee non-solicit period and term are also recorded; ContractNLI
  does not label them, so they are quote-audited extraction with no agreement rate and say so.
  Governing law is indexed too (`edgar-nda-governing-law`): the reader named the jurisdiction
  Kleister-NDA's human labels give on 59 of 60 of its NDAs read blind. The same check does not
  certify the term, which Kleister-NDA defines differently.
  The only dated NDA lens, and a narrow one: public-company M&A.
  (9) EDGAR private-target purchase agreements, 2022 onward — 150 drawn at random from 975
  stock, equity and asset purchase agreements filed as `EX-2` exhibits to 8-Ks, each MODEL-READ
  whole under a fixed rubric (139 are purchase agreements and indexed): earn-out, escrow or
  holdback, indemnity escrow, R&W insurance, working-capital adjustment, seller non-compete,
  indemnity basket and cap, survival of the representations and its period. No open corpus
  labels private deals, so there is NO expert check: every "present" rests on a quote found
  verbatim in the filed text, and a second model reader re-read 15 for consistency. A sample,
  so each figure carries sampling error; and the deals are ones a public company found
  material enough to file, as buyer or seller. A pattern reader was tried first, failed its
  check on eight of nine questions, and feeds nothing.
  (10) EDGAR licence and distribution agreements, 2022 onward — CUAD's two largest title
  families given a recent lens. Full-text search listed 3,186 `EX-10` exhibits under the name
  of a licence or a distribution, reseller or franchise agreement (search frame fixed before
  any exhibit was opened); 400 of the 2,052 licence hits were drawn at random and all 1,134
  distribution hits taken, and 271 distinct exhibits passed a title screen. 269 of those
  (all but two over the 45,000-word limit), in two runs, were MODEL-READ whole under CUAD's
  own definitions; 242 relationships with governing terms are indexed (152 licensing, 99
  distribution-reseller, by CUAD's title rule). The same readers read 94 CUAD licence and
  distribution contracts blind, mixed into the same batches in two draws: 11 of 19
  categories reached 90% agreement with CUAD's experts over both draws and 85% on the second
  alone, and are indexed; the other eight are withheld. Every "present" rests on a quote found verbatim in
  the filed text. Reader-expert disagreements were not adjudicated, the two strata are
  half-samples and not a population mix, and a search year that hit EDGAR's 10,000-result
  limit is listed only to that limit.
  (10) Payment terms in the signed services and technology agreements — the 275 relationships
  of (7), every exhibit MODEL-READ again on 2026-12-19 under a rubric fixed beforehand: a
  payment period and its days, late-payment interest and its yearly rate, the customer's
  right to withhold disputed amounts, suspension for non-payment, taxes on the customer,
  withholding gross-up, and a stated mechanism for raising fees with whether it follows a
  published index. No expert label exists: a reader of a different model re-read a random
  thirty blind and every term reached 90% agreement, which is consistency, not accuracy.
  Payment terms often sit in an order form that was not filed; such relationships are unclear
  and left out of the figure.
  (11) Indemnity terms and acceptance in the same agreements — the 275 relationships of (7),
  every exhibit MODEL-READ once more on 2026-12-19 under a rubric fixed beforehand: whether
  either party gives an indemnity and, of those that do, whether it has its own limit, sits
  under the general cap, or has a basket; notice of claims, the effect of late notice,
  control of the defence and consent to settle; and an acceptance procedure for
  deliverables with, of those that have one, deemed acceptance (and its days) and an exit
  after repeated failure. No expert label exists: a reader of a different model re-read a
  random thirty blind and every term reached 90% agreement (all but two 100%), which is
  consistency, not accuracy; the dependent terms rest on few doubly-read agreements.
  (12) Non-disparagement in the same agreements — the 275 relationships of (7), every exhibit
  SCREENED on 2026-12-21 for a fixed word list and the passages found MODEL-READ under a
  rubric fixed beforehand: a covenant not to make disparaging statements about the other
  party, and whether it binds both. Every screened exhibit was read again blind by a reader of
  a different model (99% agreement, 92% positive agreement). CUAD's own label is wider
  (marks-use and reputation-conduct clauses); the same screen and reader scored against it on
  all 510 CUAD contracts reached 87% agreement, under the 90% gate, so the CUAD-scope figure
  is withheld and only the narrower covenant is indexed.
  (13) Early termination for convenience and change of control in the same agreements — the
  275 relationships of (7), SCREENED on 2026-12-21 for a fixed word list per term and the
  passages found MODEL-READ under a rubric fixed beforehand. Termination for convenience counts
  only an early exit without cause (at any time or on notice before the term ends), never a
  right not to renew. Against CUAD's experts on a random 150 contracts the screen and reader
  agreed on 92% (termination for convenience) and 94% (change of control); a blind second reader
  of a different model on 60 exhibits agreed on 98% and 92%. MFN, scored on all 510 CUAD
  contracts, reached 96% agreement but 71% sensitivity, under the 80% gate, and is withheld.
  (14) Transition assistance in the same agreements — the 275 relationships of (7), SCREENED on
  2026-12-21 and MODEL-READ under a rubric fixed beforehand: services continued, or a handover to
  the customer or a successor, after termination or expiry. Narrower than CUAD's Post-Termination
  Services by design, so only its specificity against that label is gated (95%); a blind second
  reader of a different model on 60 exhibits agreed on 97%. Exclusive dealing (CUAD specificity
  75%) and uncapped liability (CUAD sensitivity 42%: CUAD also counts carve-outs from the
  consequential-damages exclusion, which the rubric excludes) failed gates fixed beforehand and
  are withheld.
  (15) Customer no-solicit, covenant not to sue and rights of first refusal in the same
  agreements — the 275 relationships of (7), SCREENED on 2026-12-21 for a fixed word list per
  term and MODEL-READ under a rubric fixed beforehand; every screened CUAD contract was read too,
  so each term is checked against CUAD's experts on all 510. Agreement 96% (no-solicit), 90%
  (covenant not to sue) and 95% (ROFR); a blind second reader of a different model on 60
  exhibits agreed on 98% or more. Third-party beneficiary reached 89% against CUAD, under the
  90% gate, and is withheld.
  (16) Licence grants in the same agreements — the 275 relationships of (7), SCREENED on
  2026-12-22 for licence, permission-to-use, transfer, perpetual and affiliate words and
  MODEL-READ under a rubric fixed beforehand; a random 250 CUAD contracts read as a check.
  Licence grant 94% agreement with CUAD's experts, perpetual or irrevocable 98%, affiliate
  licensee 96%. A licence counts in either direction and the direction is not recorded, so no
  figure is the share in which the customer is licensed; a blind second reader of a different model on 60 exhibits agreed on 91% or more.
  Non-transferable licence reached 89% against CUAD, under the 90% gate, and is withheld.
  (17) The renewal notice period in the same agreements — the 275 relationships of (7), SCREENED
  on 2026-12-22 for renewal, expiry and continuation words and MODEL-READ under a rubric fixed
  beforehand; every screened CUAD contract was read too, so the term is checked against CUAD's
  experts on all 510 (91% agreement) and the days against the days parsed from CUAD's expert
  spans (93 of 95 exact). A blind second reader of a different model on 60 exhibits agreed on
  97%, and on every number both gave. Which party must give the notice is not recorded.
  (18) Data residency, a named security standard (SOC 2, ISO 27001 and the like) and business
  continuity in the same agreements — SCREENED and MODEL-READ on 2026-12-22 under a rubric fixed
  beforehand. NO EXPERT LABEL EXISTS for any of them: a blind second reader of a different model
  on 60 exhibits (92-100% agreement) and a whole-text reading of 20 random exhibits, to see what
  the screen misses, are the only checks, and they measure consistency, not accuracy. Concrete
  security safeguards were read too but withheld: the whole-text reading found 7 and the
  screened reading 4.
  (19) Step-in rights, price benchmarking, a ban on publishing benchmarks and a supplier IP
  non-infringement warranty in the same agreements — the same method and checks as (18), no
  expert label. Change control was read too but withheld: the whole-text reading found 8 and the
  screened reading 6.
- **Statistics:** per position × stratum: present-share and addressed-either-way share, each with
  a Wilson 95% score interval. Contradiction is reported separately from silence — an active
  counter-position in market drafts is negotiation-relevant information that a bare presence rate
  destroys.
- **Strata:** corpus-specific. ContractNLI: `all` (607), `web-form` (375), `sec-filed` (232) —
  no-solicitation is the canonical divergence (≈7% web vs ≈46% SEC-filed). CUAD: `all` (510) plus
  contract-type families with n≥30 (`marketing-alliance`, `services-outsourcing`,
  `distribution-reseller`, `licensing`, `supply-manufacturing`), keyword-classified from titles,
  plus agreement-vintage strata (`vintage-pre-2010` n=174, `vintage-2010-2015` n=86,
  `vintage-2016-plus` n=175) classified from Agreement Date gold spans (~85% of docs dated;
  undated docs appear only in non-vintage strata — non-random missingness; vintage divergence
  mixes drafting-era drift with contract-type mix shifts). Cross-stratum divergence ≥15pp is
  flagged at query time.
- **Gates:** any stratum with n < 30 (presence) or parsed-n < 30 (distribution) returns
  INSUFFICIENT and no figure; distribution parse coverage < 50% triggers a mandatory non-random-
  missingness caveat (date-form terms, redacted values, and bespoke formulations do not parse,
  and their absence is not random).
- **Focal values:** distribution strata additionally carry a `top_values` frequency table
  (recurring magnitudes with counts, singletons excluded) — negotiators anchor on focal
  numbers (30/60/90 days) that percentiles alone hide.
- **Exemplars:** up to 3 clause-shaped evidence spans per position (verb-bearing, sentence-
  bounded, one per source document), quotable under CC BY 4.0 with attribution. Spans are
  relevance-scored against the position's hypothesis (operative clauses preferred over
  consequence sentences and oblique entailments), stratum-tagged, and selected for
  per-stratum coverage; the query engine lists the active stratum's exemplar first.
- **Individuals:** company names identify the documents read and stay; people's names do not
  belong in a market read. No exemplar that names an individual is selected and no exhibit
  title keeps a signature block (`scripts/personal_data.py`, pinned by the tests). It is a
  pattern check (courtesy titles, signature marks, phone and social security numbers), not
  name recognition. Where an individual is a party to a filed agreement, the readings files
  still carry that name as the party.
- **Retrieval aliases:** `data/aliases.yaml` maps common lawyer phrasings ("limitation of
  liability", "non-solicit", "evergreen") to position ids so a vocabulary miss is not
  reported as out-of-corpus. Aliases affect resolution only, never statistics.
- **Known gaps:** `data/coverage-gaps.yaml` lists provisions negotiators ask about that no
  position measures (change control, the amount of an
  indemnity cap, security safeguards, the sizes of earn-outs, escrows and caps in private deals, and others; `gaps` lists all of them). A term naming one returns KNOWN GAP
  — the reason, and the nearest positions with a note on how they differ — instead of a bare
  NO MATCH, so "no figure exists" is told apart from "phrase not recognised". A gap never
  carries a figure; exit code 2 and the JSON gate `NO_MATCH` are unchanged, with a
  `known_gap` object added. Resolution matches whole words, and a gap outranks a weaker
  match: the longer of the gap phrase and the alias found in the term wins, so "indemnity
  cap amount" is a gap while "personal data breach notification" still reaches breach
  notification. When an alias or description accounts for the whole term, positions reached
  only through a shorter alias inside it drop out: "indemnity cap" returns the two positions
  on a limit for the indemnity, not every position aliased to "indemnity".
  The tests fail if a gap phrase also reaches a position.
- **Stale vendor records:** a vendor's terms are read on one day and change without notice.
  The counterparty view prints each record's harvest date, and flags any record read more
  than 90 days ago as STALE (the text view and the workbench count to the day you read them;
  `--json` carries `age_days_at_build` and `stale_at_build`, counted to the index build date).
- **Counterparty view:** `vendor NAME` turns the vendor corpus around: instead of one
  provision across 124 vendors, one vendor across every provision. Read from the customer's
  seat, their public terms sort into PUSH (a vendor-side term they have or a customer-side
  term they lack, with the leverage call and framing line the deal sheet would give),
  ALREADY ON YOUR SIDE, and their numbers and formulations placed against the market. Each
  figure is for the vendor's own segment where that slice clears the gate, otherwise the
  whole corpus, through the same gated payload as `query`. Which side a term favours is
  curated in `data/vendor-view.yaml` (a reading, not a measurement). WHAT THEY SIGNED sets
  each executed agreement with that vendor beside its opening paper, field by field: MOVED
  (with direction where the field has a side), SAME, or not comparable (unread, not
  applicable, or a figure the filer omitted). `moves` gives the same comparison across all
  vendors, grouped by field. These are named cases: no count of them is offered as a share,
  and the opening paper is the vendor's current terms, so a difference is a pointer to read
  the signed text. A counterparty with no public terms in the corpus (Palantir, CoreWeave)
  prints its signed cases only. The workbench has a page per vendor, reached from the home
  page or by typing the name.
- **Per-supplier view:** `supplier NAME` lists every buyer-drafted master a supplier is on (the two
  NASPO masters, the Washington addendum, Sourcewell, the New York OGS contractor list) beside
  agreements on its own paper. Where the signed copies were compared it says whether each quoted
  wording is in that supplier's own copy, and quotes what its copy changes and what its proposal
  commits to. A contractor on the OGS list gets the buyer's wording only: its copy was not read.
  For the two NASPO masters every published copy was compared with the template: the view
  quotes what a copy says in place of the recorded wording, the State's own list of that copy's
  negotiated sections, that supplier's changes (for many, an added liability cap), and an
  outcome for every section the header lists, so a copy's unrecorded changes are a stated gap.
  Fourteen corpus vendors are on that list and `vendor NAME` points to it. Named cases, never a
  rate; `supplier` alone lists the parties named in more than one agreement.
- **Cross-corpus lenses:** `data/concepts.yaml` groups positions measuring the same concept
  in different corpora; queries print the sibling lenses' gated one-line figures (never
  blended — the lenses answer different questions), so an INSUFFICIENT lens still points at
  the corpus with a citable figure.
- **Confidence and validation:** the `CONFIDENCE` tier is the sample size (30 to 199
  MODERATE, 200 or more HIGH) held down by how the figure was checked. Every read prints a
  `VALIDATION` line with one of five grades: `expert-annotated` (114 positions),
  `expert-benchmarked` (61: a model or pattern reader scored against expert labels),
  `model-agreement` (137: a second model reader only), `unchecked` (18: quote-audited, no
  accuracy rate recorded) and `declared` (25). The last three never print HIGH: a large sample
  narrows the interval, it does not make the reading right. No person has yet checked a
  model-read figure (`review/spot-check-sheet.csv` is unfilled).
- **Filed is not signed:** "2022 onward" is when an exhibit was filed. Of the 275 services and
  technology relationships 196 are dated 2022 or later, 63 earlier (back to 2006) and 16 state
  no year; of the 242 licence and distribution relationships, 136 against 88 (18 undated). Every position
  of those fourteen corpora has the strata `signed-2022-plus` and `signed-pre-2022`. Five
  figures differ by 15 points or more between them: early termination for convenience (57%
  against 79%), assignment to an affiliate (60% | 45%), a customer indemnity in technology
  agreements (91% | 74%), and insurance (50% | 77%) and audit rights (66% | 82%) in licence
  and distribution agreements.
- **Whose filing, and what was left out:** two covariates of a filed exhibit that no rubric
  reads split every position of the same fourteen corpora (`scripts/edgar_covariates.py`).
  `filer-is-customer` and `filer-is-supplier` say which party put the agreement on EDGAR, worked
  out from the names the readings hold by four fixed rules (the filer's name matches one party;
  its first distinctive word does; a former name or co-registrant on EDGAR's own record does; or
  the other party is a university or public body): 130 against 68 of the 275 services and
  technology relationships (77 not placed) and 109 against 62 of the 242 licence and
  distribution relationships (71 not placed). A filer that is a parent under an unrelated name
  stays unplaced: nothing is placed from recall of who owns whom. It is
  the seat the sample was drawn from, not a reading of whose paper it is or whom a term favours.
  `terms-omitted` and `filed-in-full` say whether the filer left terms out under Item
  601(b)(10)(iv): each of the 646 exhibits was fetched once and its omission marks and legend
  counted in the filed text (`data/edgar-exhibit-redaction.yaml`; marks hiding a contact detail
  are not counted). 149 of 275 and 137 of 242 relationships have terms omitted. Those are the
  longer agreements and carry more of many clauses (insurance in licence and distribution
  agreements 78% against 36%), so the split shows two populations, not an effect of omission;
  for a NUMBER it is a warning that the values on file are the ones filers chose to show.
  Early termination for convenience is 70% where the customer filed and 47% where the supplier
  did; late-payment interest 58% against 34% (as measured on 2026-12-23, before the former-name
  rule placed 20 more exhibits; `query` prints the current split).
  `filer-industry-technology`, `filer-industry-life-sciences` and `filer-industry-other` split
  the same positions by the industry code EDGAR holds for the filer
  (`data/edgar-filer-profile.yaml`, one filing header a filer; 481 of 492 filers have a code):
  70, 59 and 141 of the 275 services and technology relationships and 22, 130 and 85 of the
  242 licence and distribution relationships. It is the filer's industry, not the agreement's
  subject. Twenty-two presence figures differ by 15 points or more between two groups of 30 or
  more: IP ownership assignment is 81% where a life sciences company filed and 44% where a
  technology company did; insurance in licence and distribution agreements 79% against 40%
  elsewhere.
  `filer-size-large` and `filer-size-smaller` split them by the filer category EDGAR lists
  today (`category` in the same file, from EDGAR's submissions record; 446 of 492 filers have
  one): 39 relationships filed by a large accelerated filer against 201 by a smaller reporting
  company, non-accelerated filer or emerging growth company, of 275 (35 in neither), and 23
  against 183 of 242. A contract is material more easily to a small company, and the split
  shows it: five in six placed relationships come from the smaller group. Nineteen presence
  figures differ by 15 points or more between the two: a dispute escalation step 74% against
  30%, audit rights 90% against 59%, a right to withhold disputed amounts 72% against 45%. It
  is today's category, not the filer's size at signing, and never the other party's.
- **Measurement kinds (schema 1.2):** every corpus declares how its numbers were measured —
  `expert-annotated` (ContractNLI, CUAD, cap layer, MAUD), `model-extracted` (vendor corpus),
  `census` (estate), `declared` (LEDGAR: a contract counts only when it HEADS a paragraph
  with the provision, so the figure is a floor — a high floor supports "standard", a low one
  supports nothing, and the engine reads it that way; a keyword-SCREENED model reading whose
  recall was tested on fewer than 30 agreements with the term is read as the same sort of
  floor, because an agreement the screen did not match is absent unread), `pattern-read` (EDGAR merger
  agreements: fixed regular expressions over a located passage, shipped only for questions
  where the reader matched MAUD's expert labels on at least 95% of agreements, on the whole
  set and on a half kept out of tuning; the agreement rate prints in every figure's caveat
  and the interval beside it is sampling error only); `change-event` is reserved. The kind prints on every figure; cross-corpus siblings of a
  different kind are listed under a separate OTHER MEASUREMENT KINDS label (a different sort
  of number, never a second estimate); the merger and `validate` hard-fail on undeclared or
  inconsistent kinds, so a future non-expert layer cannot masquerade as expert prevalence.
- **Provenance pins (vendor corpus):** records are pinned to immutable snapshots of the
  Open Terms Archive's verbatim terms mirror (commit SHA + version date), with every
  evidentiary quote re-verified against the pinned snapshot where the archive tracks the
  harvested document (`scripts/ota_sync.py`; 44/124 pinned and 38 fully verified, as the index records (`ota_pinned`, `ota_verified`): records harvested live from vendors the archive does not track carry no pin, and a record re-harvested after the archive's last version of its document is no longer verified against it, across the archive's general and
  GenAI collections). `verify`
  re-checks all pins (reproducibility); `changes` detects, per vendor and per quoted field,
  the first archived version where the cited language moved — dated, quote-anchored,
  per-vendor facts, never aggregated into a change rate (the archive's version panel is
  unbalanced by orders of magnitude).
- **Named vendors:** every vendor-corpus stratum carries the names behind each count
  (`vendors`: present / absent / unclear, or per category or magnitude) and the position
  carries each named vendor's evidentiary quote (`vendor_quotes`). Queries print them as
  VENDORS and VENDOR LANGUAGE and the workbench as "Named vendors", so "6 of 64" opens into
  which six. On a gated stratum every surface shows only the vendors that have the term (or
  the value each states), as NAMED CASES — anecdote, never a share or a percentile; the
  absent and unclear lists, and so the denominator, stay withheld.
- **SLA detail:** where a vendor commits to a quantified SLA, the record also holds the
  uptime percentage, the maximum service credit, whether repeated failure gives a
  termination right, and whether the SLA covers all paid plans. A vendor with one SLA per
  service is scored on its core service's SLA, named in the record. Forty-seven vendors carry
  an SLA (as firm or efforts undertakings, recorded apart with the remedy since 2026-12-19),
  so the detail positions report on `all` (the maximum credit from the 34 that state
  one); the enterprise slice (31) reports on all but the maximum credit, and the self-serve,
  prosumer and AI-provider slices are below the gate and answer as named cases.
- **Reference forms:** seven CC BY 4.0 standard-form agreements (Common Paper, Bonterms) are
  recorded in `data/reference-forms.yaml` at pinned commits and printed beside vendor figures
  as REFERENCE FORMS — a committee default to compare the market against, never a record and
  never in a denominator.
- **Signed agreements:** `data/signed-agreements.yaml` holds executed agreements from two
  sources: public procurement records (Texas DIR with AWS, Oracle and Cisco; the NASPO ValuePoint
  master agreements signed by 24 and 56 suppliers; the New York OGS manufacturer umbrella
  contract, read as the form OGS publishes; Virginia VITA with Microsoft and Everlaw; the
  Sourcewell software contract and the Washington DES cloud addendum, 13 signed copies each) and thirty-five exhibits filed on SEC EDGAR
  (Google Cloud with Block.one, Snap, Planet Labs and Workiva; Google Maps with Uber; an AWS
  pricing addendum with VTEX; Salesforce reseller agreements with nCino and Veeva; Palantir
  with Wejo, Energy Vault and Voyager; Castlight with Anthem, Relativity with KLDiscovery,
  Marqeta with Square, Backblaze with CoreWeave; Tavus with Earlens, NTT DATA with Graphic
  Packaging, Navitaire with Spirit Airlines; eight AI-compute agreements in which OpenAI,
  Anthropic, Microsoft or Meta is the buyer; and nine more found by searching for the fields with
  fewest readable cases, listed under v0.22.0 in Status). Negotiated outcomes printed beside the opening-paper
  figures as SIGNED AGREEMENTS. Named cases, never counted and never a rate. SEC filers may
  omit figures, so a cap can be recorded as present with its amount unreadable.
- **Drafting precedents:** `data/acord-exemplars.yaml` holds clauses attorneys rated 4-5
  stars for a drafting query (ACORD, CC BY 4.0), printed as DRAFTING PRECEDENTS — language to
  draft from, never evidence of prevalence.
- **Machine-readable output:** `--json` on `query`/`compare` emits structured payloads with
  identical gates and exit codes; gated figures are absent from the payload rather than
  flagged, so downstream consumers cannot quote what a gate withheld.
- **Reader error, stated beside the figure:** a model-read EX-10 figure prints a
  READER-ADJUSTED line: the figure corrected for the reader's misses and false finds on the
  calibration contracts, its interval the envelope of two views of who was right where reader
  and experts differ (the experts' labels as published; those labels changed only where two
  adjudicators, apart, both sided with the reader). The raw figure, its Wilson interval, the
  bands and the leverage call are unchanged. The vendor corpus has no expert labels; its
  accuracy comes from a blind second reading of 36 vendors with every difference adjudicated
  twice (plus, since 2026-12-05, a second reading of 33 more vendors for the SLA details and
  the breach deadline alone, and of 36 of the 69 DPAs read for their terms; 9 more DPAs, read
  on 2026-12-19 by two readers with a call written only on agreement, are outside it), and each vendor
  position's caveat gives the result. In both cases the second
  opinions are models, not experts.
- **Known calibration limits:** each corpus prints its own calibration notes, and they differ.
  The NDA corpus skews toward short, simple forms and mixes one-way and mutual NDAs; the
  expert-annotated corpora (ContractNLI, CUAD, MAUD) were collected by about 2021, so newer
  provision types are absent from them by construction — AI-era terms exist only in the
  vendor corpus, which describes opening paper and over-represents AI and self-serve vendors;
  LEDGAR figures are floors on 2016-2019 filings.

## Layout

```
market-position-lookup/               # the repository, named for the skill
├── SKILL.md
├── README.md
├── CHANGELOG.md                      # every release, with the figures that moved
├── LICENSE                           # AGPL-3.0-only for the original work; no rights claimed in third-party content
├── NOTICE                            # third-party sources: attribution, licence, changes made
├── SECURITY.md                       # how to report a vulnerability privately
├── CONTRIBUTING.md                   # issues welcome; fork freely; outside pull requests are not merged here
├── data/
│   ├── market-index.yaml             # shipped merged index (portable, user-held)
│   ├── vendor-corpus.yaml            # vendor harvest records (user-held, grows by tranche)
│   ├── aliases.yaml                  # retrieval vocabulary (lawyer phrasings -> position ids)
│   ├── coverage-gaps.yaml            # known gaps: provisions no position measures, with the nearest positions
│   ├── vendor-view.yaml              # counterparty view: which side each vendor term favours (curated, no figures)
│   ├── party-direction.yaml          # whose side a services term is on, and whom a higher number favours (curated, no figures)
│   ├── concepts.yaml                 # cross-corpus concept map (same concept, other lenses)
│   ├── reference-forms.yaml          # standard forms (Common Paper, Bonterms): context, never counted
│   ├── signed-agreements.yaml        # executed agreements (procurement records, SEC exhibits): cases, never counted
│   ├── workbench.yaml                # workbench layout: topics, agreement field groups, corpus vintage (no figures)
│   ├── acord-query-map.yaml          # curated position -> ACORD drafting queries
│   ├── acord-exemplars.yaml          # generated: attorney-rated drafting precedents
│   ├── ledgar-label-map.yaml         # curated LEDGAR heading -> concept and family roll-up
│   ├── ledgar-audit.json             # LEDGAR audit: labels, K sensitivity, CUAD calibration, review
│   ├── ota-service-map.yaml          # curated vendor -> Open Terms Archive service map
│   ├── edgar-private-manifest.yaml   # 1,601 EX-2 purchase-agreement exhibits listed on EDGAR, 2022 on: title, family, duplicates
│   ├── edgar-private-readings.yaml   # the model reader's answers, quotes and survival period for the 150 sampled agreements, with reader model
│   ├── private-deal-calibration-readings.yaml # 36 blind model readings beside the failed pattern reader's answers
│   ├── edgar-merger-manifest.yaml    # 820 EX-2 merger exhibits listed on EDGAR, 2022 on: title, family, duplicates, restatements
│   ├── edgar-merger-readings.yaml    # the pattern reader's answer for each of 612 agreements, with evidence
│   ├── merger-reader-audit.json      # the reader against MAUD's expert labels: which questions passed
│   ├── edgar-nda-manifest.yaml       # 325 tender-offer exhibits (d)/(e): title, family, duplicates
│   ├── edgar-nda-readings.yaml       # the model reader's labels, quotes and deal terms for 145 confidentiality agreements read (143 are deal NDAs and indexed)
│   ├── nda-calibration-readings.yaml # the same reader on 50 ContractNLI documents, beside the annotators' labels
│   ├── vendor-sla-rescore.yaml       # every vendor read again for the amended SLA rule: number, firm or efforts, remedy; two readers and a third on differences
│   ├── vendor-dpa-recheck.yaml       # 18 vendors whose DPA was never read, looked for again: what was looked at, found, and read by two readers
│   ├── vendor-sla-recheck.yaml       # 23 vendors scored without an SLA, re-checked for a separate SLA document: what was looked at, found, and read
│   ├── vendor-gcloud-readings.yaml   # G-Cloud 15 supplier terms of eleven corpus vendors beside their records and of five vendors outside the corpus: named cases (PDF pins: vendor-gcloud-manifest.yaml)
│   ├── vendor-gsa-readings.yaml      # GSA-approved supplier agreements of 32 corpus vendors beside their records and of nine vendors outside the corpus: named cases (PDF pins: vendor-gsa-manifest.yaml)
│   ├── gcloud15-catalogue.yaml       # every service of the G-Cloud 15 SaaS lot by supplier (11,921 services, 2,108 suppliers): a frame, no document fetched
│   ├── gcloud15-sample.yaml          # the 131 suppliers walked in the seeded order until 120 terms documents qualified: service, URL, hash, words, outcome
│   ├── gcloud15-readings.yaml, gcloud15-second-readings.yaml # the counted reading of the 120 documents, and the first 40 read again blind
│   ├── gcloud15-reader-audit.json    # the two readings compared: 16 of 21 fields indexed
│   ├── gsa-csa-readings.yaml, gsa-csa-second-readings.yaml # the counted GSA agreements: all 300 readable, and 80 of them read again blind
│   ├── gsa-csa-reader-audit.json     # the two readings compared: 18 of 21 fields pass
│   ├── gsa-csa-file-tags.yaml        # each of the 300 tagged by pattern: rider, federalized or commercial-form; whether it cites a FAR termination clause
│   ├── gsa-csa-linked-documents.yaml, gsa-csa-linked-readings.yaml # the SLA and DPA addresses the undecided GSA files print, what each fetch returned, and the two readings
│   ├── gsa-csa-frame-exclusions.yaml, gsa-paired-vendors.yaml # the 13 files in no GSA figure, and the 30 corpus vendors tallied against their GSA-approved agreement
│   ├── edgar-frame-screen.yaml       # which baa and aup exhibits carry the document under its own heading: both frames closed
│   ├── vendor-gsa-candidates.yaml    # the 333 listed GSA supplier agreements not yet read: URL, hash, pages, words, text layer; a frame, nothing read
│   ├── vendor-uk-candidates.yaml     # Contracts Finder awards made to vendors in their own name, with links to the attached contracts: a list, nothing read
│   ├── vendor-uk-orderforms.yaml     # the liability row of 125 G-Cloud order forms vendors signed, verbatim with its figures: named cases
│   ├── vendor-uk-readings.yaml       # 19 contracts UK public bodies signed with vendors, beside the vendors' records: named cases (pins: vendor-uk-manifest.yaml)
│   ├── nda-kleister-audit.json       # the NDA reader's governing law, year and term against Kleister-NDA's labels (readings: nda-kleister-readings.yaml)
│   ├── nda-reader-audit.json         # per-hypothesis agreement with ContractNLI: which hypotheses passed
│   ├── edgar-dpa-manifest.yaml       # 397 DPA-marked EX-10 exhibits: title, family, duplicates, same-form groups
│   ├── edgar-tech-manifest.yaml      # 334 EX-10 exhibits found by the name of a technology agreement
│   ├── edgar-tech2-manifest.yaml     # 871 EX-10 exhibits found by wider technology wording
│   ├── dpa-keyword-pilot.json        # keyword reading against CUAD: why that corpus needs a model reader
│   ├── edgar-ex10-readings.yaml      # the model readers' answers and quotes for 377 EX-10 exhibits, each with its search frame
│   ├── ex10-calibration-readings.yaml # the readers on 100 CUAD contracts (two blind draws), beside CUAD's expert labels
│   ├── ex10-reader-audit.json        # per-field agreement with CUAD: which fields passed
│   ├── edgar-rega-manifest.yaml      # 392 EX1A-6 material contracts of Form 1-A offerings, by the name of a services, licence, distribution or supply agreement: a frame
│   ├── edgar-rega-readings.yaml      # 89 of them (services, software, other and untitled titles) read under the EX-10 rubric; the first reading, which corpus edgar-rega-2022 counts
│   ├── rega-calibration-readings.yaml # the 41 CUAD services contracts read blind in the same batches
│   ├── edgar-rega-second-readings.yaml # the same 89 read again, blind, by a reader of a different model: a check, never counted
│   ├── rega-second-calibration-readings.yaml # and the same 41 calibration contracts
│   ├── edgar-rega-licence-readings.yaml, edgar-rega-licence-second-readings.yaml # the 41 licence, distribution and supply titles, read by two readers
│   ├── rega-licence-calibration-readings.yaml, rega-licence-second-calibration-readings.yaml # 41 CUAD licence and distribution contracts read blind beside them
│   ├── rega-licence-reader-audit.json # both readers against CUAD and each other: 8 of 19 fields pass both
│   ├── rega-reader-audit.json        # each reader against CUAD's labels and against the other: 6 of 19 fields pass both; counts of what was read
│   ├── edgar-baa-manifest.yaml       # 266 EX-10 exhibits naming a business associate agreement: a frame, nothing read
│   ├── edgar-aup-manifest.yaml       # 123 EX-10 exhibits naming an acceptable use policy: a frame, nothing read
│   ├── edgar-licdist-manifest.yaml   # 1,534 EX-10 exhibits found by the name of a licence or distribution agreement: title, family, duplicates
│   ├── edgar-licdist-readings.yaml   # the model readers' answers and quotes for 269 licence and distribution exhibits
│   ├── edgar-exhibit-redaction.yaml  # omission marks and legends counted in the filed text of those 646 exhibits
│   ├── edgar-filer-profile.yaml      # industry code, former names, co-registrants and current filer category of their 492 filers, from EDGAR
│   ├── licdist-calibration-readings.yaml # the same readers on 94 CUAD licence and distribution contracts, beside CUAD's expert labels
│   ├── licdist-reader-audit.json     # per-field agreement with CUAD, pooled and by draw: which fields passed
│   ├── licdist-yes-check.yaml        # every "yes" behind two lean-high licdist fields, reread from its quote: clear, arguable or not
│   ├── reader-adjudication.yaml      # every reader-vs-expert disagreement, read again by two adjudicators apart
│   ├── raw-corpora.yaml              # where the published raw corpora come from: commit and SHA-256 of each archive
│   ├── vendor-text-manifest.yaml     # the text behind each vendor record: source, date, SHA-256, quotes found
│   ├── vendor-second-readings.yaml   # 36 sampled vendors read a second time, blind
│   ├── vendor-adjudication.yaml      # the 14 differing calls, adjudicated twice; the corrections applied
│   ├── vendor-reader-audit.json      # first-reading accuracy per vendor term: passed, not checked
│   ├── vendor-absent-screen.yaml     # keyword hits on `absent` calls, listed for reading
│   ├── edgar-ex10-data-terms-readings.yaml # the technology exhibits read for subcontracting, security audits, audit reports and data return at exit
│   ├── edgar-ex10-clauses-readings.yaml # the 275 relationships read for termination, assignment exceptions, disputes, insurance, key personnel and residuals
│   ├── ex10-clauses-audit.json       # second-reader agreement on that reading, field by field; what was indexed
│   ├── edgar-ex10-payment-readings.yaml # the 275 relationships read for payment period, late interest, disputed amounts, suspension, taxes and fee increases
│   ├── ex10-payment-audit.json       # second-reader agreement on that reading, field by field; what was indexed
│   ├── edgar-ex10-indemnity-readings.yaml # the 275 relationships read for indemnity limits, baskets and claims procedure, and for acceptance
│   ├── ex10-indemnity-audit.json     # second-reader agreement on that reading, field by field; what was indexed
│   ├── edgar-ex10-nondisparagement-readings.yaml # the screen, the 171 screened exhibits read twice, and the 510 CUAD contracts read as a check
│   ├── ex10-nondisparagement-audit.json # screen recall and reader against CUAD's experts; second-reader agreement; what was indexed
│   ├── edgar-ex10-coc-tfc-mfn-readings.yaml # the screen, 292 screened exhibits read, 60 read twice, and the CUAD contracts read as a check
│   ├── ex10-coc-tfc-mfn-audit.json   # reader against CUAD's experts per term; second-reader agreement; what was indexed and withheld
│   ├── edgar-ex10-excl-uncap-transition-readings.yaml # the screen, 293 screened exhibits read, 60 read twice, and the CUAD contracts read as a check
│   ├── ex10-excl-uncap-transition-audit.json # reader against CUAD's experts per term; second-reader agreement; what was indexed and withheld
│   ├── edgar-ex10-rare-clauses-readings.yaml # the screen, 288 screened exhibits read, 60 read twice, and 483 screened CUAD contracts read as a check
│   ├── ex10-rare-clauses-audit.json  # reader against CUAD's experts on all 510 per term; second-reader agreement; what was indexed and withheld
│   ├── edgar-ex10-licences-readings.yaml # the screen, 289 screened exhibits read, 60 read twice, and 236 screened CUAD contracts of a random 250 read as a check
│   ├── ex10-licences-audit.json      # reader against CUAD's experts per term; second-reader agreement; what was indexed and withheld
│   ├── edgar-ex10-renewal-notice-readings.yaml # the screen, 288 screened exhibits read, 60 read twice, and 452 screened CUAD contracts read as a check
│   ├── ex10-renewal-notice-audit.json # reader against CUAD's experts on all 510, days against CUAD's spans; second-reader agreement
│   ├── edgar-ex10-tech-gaps-readings.yaml # the screen, 287 screened exhibits read, 60 read twice and 20 read whole as checks
│   ├── ex10-tech-gaps-audit.json     # second-reader agreement and the whole-text check per term; what was indexed and withheld
│   ├── edgar-ex10-tech-gaps-2-readings.yaml # the same for step-in, benchmarking, change control and IP warranty: 250 screened, 60 twice, 20 whole
│   ├── ex10-tech-gaps-2-audit.json   # second-reader agreement and the whole-text check per term; what was indexed and withheld
│   ├── edgar-ex10-whole-readings.yaml # every exhibit of the 275 relationships read whole under three rubrics (295), and 60 read whole twice
│   ├── ex10-whole-read-audit.json    # second-reader agreement per term, and the recall of the two screened readings against the whole one
│   ├── edgar-nda-residuals-readings.yaml # the 143 deal NDAs read again for residuals, with 30 blind second readings
│   ├── vendor-reharvest.yaml         # vendors re-read from their current documents: batches, readings and what moved
│   ├── vendor-tranche.yaml           # vendors added on 2026-12-20: both readings, the adjudication, what was not obtained
│   ├── edgar-ex10-terms-readings.yaml # the technology exhibits read again for negotiated terms: 170 readings, 30 second readings
│   ├── ex10-terms-calibration-readings.yaml # the same readers on 50 CUAD contracts, beside the CUAD cap layer's class
│   ├── ex10-terms-audit.json         # cap check against the CUAD cap layer; second-reader agreement, field by field
│   ├── cuad-parse-audit.json         # sampled magnitude parses for manual re-audit
│   └── cap-class-audit.json          # sampled cap-structure classifications for re-audit
├── references/
│   ├── lens-routing.md               # per lens: which positions answer which question, and what to say beside the figure (SKILL.md Step 1)
│   ├── workbench-guide.md            # what each view of the workbench holds
│   ├── rebuild-recipe.md             # the whole rebuild, in order
│   ├── private-deal-reading-rubric.md # the fixed rubric for the private-deal readers
│   ├── nda-reading-rubric.md         # the fixed rubric for the NDA readers (ContractNLI hypotheses verbatim)
│   ├── ex10-reading-rubric.md        # the fixed rubric the model readers followed (CUAD definitions verbatim)
│   ├── licdist-reading-rubric.md     # the same CUAD definitions, with licence and distribution agreement types
│   ├── ex10-terms-rubric.md          # the fixed rubric for the second reading: cap, carve-outs, super-cap, indemnities, breach notice, service levels
│   ├── ex10-data-terms-rubric.md     # the fixed rubric for the four data terms in signed technology agreements
│   ├── ex10-data-return-rubric.md    # the tightened rubric for return or deletion at exit
│   ├── ex10-clauses-rubric.md        # the fixed rubric for termination, assignment, disputes, insurance, personnel and residuals
│   ├── ex10-payment-rubric.md        # the fixed rubric for payment, taxes and fee increases
│   ├── ex10-indemnity-acceptance-rubric.md # the fixed rubric for indemnity terms and acceptance
│   ├── ex10-nondisparagement-rubric.md # the fixed rubric for non-disparagement, read from screened passages
│   ├── ex10-coc-tfc-mfn-rubric.md    # the fixed rubric for early termination for convenience, change of control and MFN
│   ├── ex10-excl-uncap-transition-rubric.md # the fixed rubric for exclusive dealing, uncapped liability and transition assistance
│   ├── ex10-rare-clauses-rubric.md   # the fixed rubric for customer no-solicit, third-party beneficiary, covenant not to sue and ROFR
│   ├── ex10-licences-rubric.md       # the fixed rubric for licence grant, non-transferable, perpetual or irrevocable, and affiliate licensee
│   ├── ex10-renewal-notice-rubric.md # the fixed rubric for the notice period to stop or exercise a renewal, and its days
│   ├── ex10-tech-gaps-rubric.md      # the fixed rubric for data residency, security standards and safeguards, and business continuity
│   ├── ex10-tech-gaps-2-rubric.md    # the fixed rubric for step-in, benchmarking, change control and the IP non-infringement warranty
│   ├── ex10-force-majeure-rubric.md  # the fixed rubric for force majeure, read from the whole exhibit
│   ├── nda-residuals-rubric.md       # the fixed rubric for residuals in the deal NDAs
│   ├── adjudication-rubric.md        # the rubric the two adjudicators followed on reader-vs-expert disagreements
│   ├── vendor-harvest-protocol.md    # per-vendor harvest + extraction rubric
│   ├── vendor-second-reading-rubric.md  # the blind second reading of sampled vendors
│   ├── vendor-sla-obligation-rubric.md  # the amended SLA rule: an undertaken number, firm or efforts, credit, termination right
│   ├── vendor-sla-supplement-rubric.md  # SLA details and the breach deadline
│   ├── vendor-dpa-terms-rubric.md    # the vendors' DPAs: subprocessors, deletion at exit, audit right, audit reports
│   ├── vendor-termination-rubric.md  # termination for cause, cure period, refund, the vendor's no-cause right
│   ├── example-estate-index.yaml     # synthetic fixture for estate-join smoke tests
│   └── playbook-writeback-guide.md   # write-back workflow, block schema, citation rules
└── scripts/
    ├── build_index_contractnli.py    # ContractNLI fragment builder (hard-fails on wrong corpus)
    ├── build_index_cuad.py           # CUAD fragment builder (presence + magnitudes + audit log)
    ├── build_index_vendor.py         # vendor corpus builder (quote-gated, unclear-excluded)
    ├── vendor_second_reading.py      # vendor corpus check: texts, blind second reading, adjudication, corrections
    ├── vendor_termination_terms.py   # the vendors' terms read for termination for cause, cure, refund and the no-cause right
    ├── vendor_reharvest.py           # vendors whose published terms changed, re-read from their current documents
    ├── vendor_tranche.py             # fetch | prepare | collect | docket | judge | apply: new vendors, two readers each, outside the seeded audits
    ├── build_index_ex10_data_terms.py # the data-terms reading of the technology relationships: prepare | collect | build
    ├── build_index_ex10_clauses.py   # the clause reading of the 275 relationships: prepare | collect | build
    ├── build_index_ex10_payment.py   # the payment-terms reading of the same relationships: prepare | collect | prepare-targeted | collect-targeted | build
    ├── build_index_ex10_indemnity.py # the indemnity-terms and acceptance reading of the same relationships: prepare | collect | build
    ├── build_index_ex10_nondisparagement.py # the screened non-disparagement reading of the same relationships, checked on CUAD: prepare | collect | build
    ├── build_index_ex10_coc_tfc_mfn.py # the screened early-termination, change-of-control and MFN reading, checked on CUAD: prepare | collect | build
    ├── build_index_ex10_excl_uncap_transition.py # the screened exclusivity, uncapped-liability and transition reading, checked on CUAD: prepare | collect | build
    ├── build_index_ex10_rare_clauses.py # the screened customer no-solicit, third-party beneficiary, covenant-not-to-sue and ROFR reading, checked on all of CUAD: prepare | collect | build
    ├── build_index_ex10_licences.py  # the screened licence reading, checked on CUAD: prepare | collect | build
    ├── build_index_ex10_renewal_notice.py # the screened renewal-notice reading, checked on all of CUAD with its days: prepare | collect | build
    ├── build_index_ex10_tech_gaps.py # the screened residency, security and continuity reading, no expert label: prepare | collect | build
    ├── build_index_ex10_tech_gaps_2.py # the same machinery for step-in, benchmarking, change control and IP warranty
    ├── build_index_ex10_whole_read.py # every exhibit read whole: force majeure, security obligations, and the screens' recall: prepare | collect | build
    ├── build_index_nda_residuals.py  # the residuals reading of the deal NDAs: prepare | collect (build_index_nda_edgar.py builds it)
    ├── vendor_dpa_terms.py           # the vendors' DPAs read for their terms: prepare | collect (first reading, and the seeded second)
    ├── rebuild_check.py              # the whole rebuild recipe in a scratch copy, compared with the shipped index and audits
    ├── fetch_raw_corpora.py          # ContractNLI, CUAD and MAUD fetched at the commits and hashes pinned in data/raw-corpora.yaml
    ├── adjudicate_readers.py         # reader-vs-expert disagreements laid out for and taken from two adjudicators
    ├── human_review_sheet.py         # blind sheet for a person to check the adjudicators on withheld fields (review/)
    ├── reader_error.py               # prevalence corrected for a reader's measured error (Rogan-Gladen, Lang-Reiczigel)
    ├── build_index_estate.py         # estate join builder (census mode, market_twin links)
    ├── annotate_playbook.py          # playbook market: write-back (suggest | apply | strip)
    ├── build_index_cap_classes.py    # P1.1 cap structure layer (classes + lookback magnitudes)
    ├── build_index_maud.py           # MAUD M&A deal-point fragment (presence + categorical)
    ├── build_index_ledgar.py         # LEDGAR declared-prevalence fragment + CUAD calibration
    ├── personal_data.py              # keeps individuals out of exemplars and exhibit titles (pattern check)
    ├── edgar_client.py               # throttled, cached SEC EDGAR client (declared contact required)
    ├── edgar_covariates.py           # filer side (from names), omitted terms (counted in the filed text), filer industry (SIC) and filer size (filer category) as strata
    ├── gcloud_catalogue.py           # list: every service of the G-Cloud 15 SaaS lot and its supplier (needs the network)
    ├── build_index_gcloud.py         # draw | fetch | prepare | collect | audit | build: the counted sample of G-Cloud 15 suppliers' terms (fetch needs the network; prepare needs pdftotext)
    ├── build_index_gsa.py            # sample | prepare | collect | audit | build: the counted GSA agreements (prepare needs pdftotext)
    ├── gsa_detail.py                 # tag: the kinds of GSA paper (needs the PDFs); the strata, termination split and value positions of gsa-csa-2026
    ├── gsa_links.py                  # list | fetch | prepare | collect: the linked SLA and DPA pages of the GSA agreements (fetch needs the network)
    ├── gsa_frame.py                  # write: the fragments screen of the GSA frame and the paired-vendor tally
    ├── screen_edgar_frames.py        # counts the exhibits of a frame that carry the document it names (needs the EDGAR cache)
    ├── harvest_edgar.py              # lists, downloads, titles and de-duplicates an EDGAR exhibit population (network)
    ├── merger_reader.py              # pattern reader: MAE definition, interim covenants, tail period, specific performance, knowledge
    ├── vendor_sla_rescore.py         # prepare | collect | apply | show: the corpus-wide SLA re-score (obligation and remedy)
    ├── vendor_dpa_recheck.py         # init | prepare | collect | apply | show: DPAs found by the re-check, two readers, calls written on agreement
    ├── vendor_sla_recheck.py         # prepare | collect | apply | show: SLA documents found by the re-check, two readers, records change on agreement
    ├── vendor_gcloud.py              # fetch | prepare | collect | show: G-Cloud 15 supplier terms of vendors in and outside the corpus (prepare needs pdftotext)
    ├── vendor_gsa.py                 # fetch | prepare | collect | show: GSA-approved supplier agreements (Carahsoft's schedule) of vendors in and outside the corpus (prepare needs pdftotext)
    ├── vendor_uk_orderforms.py       # build | show: the 'Limit on Parties' liability' row of every G-Cloud order form on Contracts Finder
    ├── vendor_uk.py                  # fetch | prepare | collect | show: contracts UK public bodies signed with vendors, from Contracts Finder (prepare needs pdftotext and pandoc)
    ├── check_nda_reader_kleister.py  # prepare | collect | score: sixty Kleister-NDA documents read blind under the NDA rubric
    ├── build_index_nda_edgar.py      # prepare (lay out a reading run) | collect (check quotes) | build (score vs ContractNLI, write positions)
    ├── build_index_private_edgar.py  # collect (check quotes, record reader models) | build (private-deal positions from the sample)
    ├── private_deal_reader.py        # pattern reader for purchase agreements: failed its check, kept as a record, feeds nothing
    ├── merger_fee_reader.py          # unchecked draft: termination fees, go-shop, equity value; feeds nothing
    ├── build_index_merger_edgar.py   # validate (reader vs MAUD) | build (pattern-read corpus from the manifest)
    ├── check_keyword_reader_cuad.py  # keyword reading against CUAD's expert labels (the DPA-corpus pilot)
    ├── build_index_ex10_edgar.py     # prepare (lay out a reading run) | collect (check quotes) | build (score vs CUAD, write positions)
    ├── build_index_licdist_edgar.py  # the licence and distribution lens: prepare | collect | build (score vs CUAD, write positions)
    ├── build_index_ex10_terms.py     # the second reading of the technology relationships: prepare | collect | build (pass rules in its docstring)
    ├── verify_signed_quotes.py       # re-checks every SEC-record quote against its filed exhibit (network)
    ├── build_exemplars_acord.py      # ACORD attorney-rated drafting precedents (side file)
    ├── ota_sync.py                   # OTA provenance layer: pin | verify | changes
    ├── screen_absent_calls.py        # keyword screen of quote-less `absent` calls against pinned text
    ├── merge_indexes.py              # fragment merger (collision-checked)
    ├── query_market.py               # list | stats | validate | query | check | brief | compare [--json]
    ├── review_contract.py            # one contract against the index: prepare (text, briefs) | status | review (quote check, findings)
    ├── build_workbench.py            # offline workbench builder (deterministic; --check)
    ├── workbench_documents.py        # the documents behind a figure: per-position lists rebuilt from the readings, shipped only where they equal the published count
    └── workbench_template.html       # the workbench page (markup, styles, script; data slot)
├── workbench/
│   ├── market-workbench.html         # generated: the whole index as one offline page
│   └── market-workbench.html.sha256  # generated: the page's SHA-256, to check a copy against
├── review/                           # a blind sheet for a person to check the adjudicators (scripts/human_review_sheet.py)
│   ├── spot-check-sheet.csv          # the sheet: two answers per cell, unlabelled; fill `your_answer`
│   ├── spot-check-key.csv            # which answer is the reader's; open it only after the sheet is filled
│   ├── spot-check-model-read.csv     # a model's pass over the same sheet, for comparison
│   └── cuad-clauses.md               # the full CUAD clause behind each EX-10 row
├── requirements.txt                  # runtime and test dependencies
├── requirements-ci.txt               # the same, at exact versions held to their SHA-256, for CI
├── .github/workflows/
│   ├── tests.yml                     # CI: validate, tests, workbench check, rebuild check
│   └── from-source.yml               # weekly: the expert corpora fetched at pinned hashes and rebuilt
└── tests/
    ├── test_engine.py                # gate invariants across engine, CLI and workbench
    ├── test_hardening.py             # hostile files are bounded, private work stays out of shipped folders
    ├── test_data.py                  # data audit: arithmetic, denominators, vendor records
    ├── test_reader_error.py          # the reader-error correction and its intervals
    ├── test_dpa_recheck.py           # the DPA re-check: a call is written only where two readers agree
    ├── test_reharvest.py             # the vendor re-harvest: what is kept, replaced and listed
    ├── test_tranche.py               # new vendors: no seeded draw moves; records follow from the readings
    ├── test_review.py                # the single-contract review: quote check, gate, flags, lenses
    └── fixtures/review/              # a synthetic agreement and NDA with their blind model readings
```

## Status

Everything on the original roadmap has shipped; `CHANGELOG.md` is the record. Each row gives
the counts as they stood at that release; later releases moved some (617 merger agreements
are now 612, 31 known gaps are now 15, 40 vendors with an SLA are now 47). Methodology above
has the current figures.

| Item | Shipped | What it is |
|---|---|---|
| P0 | v0.1.0 | ContractNLI NDA index, Wilson intervals, insufficiency gate |
| P1, P1.1 | v0.2.0, v0.6.0 | CUAD presence + magnitudes; liability-cap structure layer |
| P2 | v0.3.0 | Vendor public-terms corpus and harvest protocol |
| P3 | v0.4.0 | Estate join: your book versus market (`compare`) |
| P4 | v0.5.0 | Playbook `market:` write-back |
| MAUD | v0.10.0 | Public-target M&A deal points |
| P5 | v0.11.0 | CUAD and MAUD deepened (all negotiation-relevant categories) |
| P6 | v0.12.0 | Measurement-kind guard (index schema 1.2) |
| P7 | v0.13.0 | Open Terms Archive provenance and time layer |
| Negotiation surface | v0.14.0 | Posture reads, `check`, `brief`, offline workbench |
| Vendor field set v2 | v0.15.0 | AI providers, enterprise vendors, AI-era fields, segments, reference forms |
| P8 and side layers | v0.16.0 | LEDGAR as a floor corpus; ACORD precedents; signed agreements |
| SLA detail, named vendors | v0.17.0 | Vendors named behind every figure; DPAs and SLAs read; four SLA detail positions |
| SEC-filed signed agreements | v0.18.0 | Ten EDGAR exhibits read as signed-agreement cases; EDGAR survey and client |
| Evidence grade, screened floors and signing-year strata | v0.32.0 (2026-12-22) | No count or percentage moved. `CONFIDENCE` is HIGH only with an expert anchor: the 155 positions checked by a second model reader alone, or not checked, never print HIGH (36 did), and every read prints a `VALIDATION` line (`validation` in `--json`). Seven keyword-screened positions whose recall was tested on 0 to 4 agreements are read as floors, like LEDGAR's. "2022 onward" is the filing window, so the fourteen `EX-10` corpora carry the strata `signed-2022-plus` and `signed-pre-2022` (63 of 275 services and technology relationships were signed before 2022) and say "filed 2022 onward" in their names |
| Signed agreements read whole: force majeure, security obligations, and the recall of the screens | v0.33.0 (2026-12-24) | All 295 exhibits of the 275 relationships read whole under three rubrics, 60 of them twice by a different model: 8 positions (corpus `edgar-ex10-whole-read-2022`). A force majeure clause is in 83% (227 of 275); of those, 90% excuse either party, 39% say payment is not excused, 56% name an epidemic or pandemic, 58% require notice, 44% give a right to terminate after a median 40 days (30 the commonest). Concrete security obligations are in 39% (51% of technology agreements). The keyword-screened readings keep their counts; against the whole reading they had found 81% (data residency), 85% (security standards), 91% (business continuity) and 93% (IP warranty) of the exhibits with the term, so those four are no longer floors. Step-in (37%) and benchmarking (too rare) stay floors; change control stays withheld (two whole readers agreed on 87%). No expert label exists for any of these. Known gaps 17 to 15 |
| A lens-aware deal sheet, party direction, and the review against vendors' published terms | v0.34.0 (2026-12-24) | 363 -> 365 positions; no existing figure moved. `brief --context` narrows each row; a figure that defers to one closer-fit lens is read from it, a lens the gate withholds is never a choice, and an unstated row names another lens that has a figure. `edgar-tech-cap-protects` (of 123 general ceilings: mutual 64%, supplier-only 33%, customer-only 3%) and `edgar-tech-indemnity-direction` (of 155: mutual 70%, customer-only 16%, supplier-only 8%, none 5%), from fields already read. `review_contract.py` reads a seventeenth rubric against vendors' published terms and prints WHOSE SIDE. Not measured still: who may assign freely, whose a termination-for-breach right is, an express bar on withholding disputed fees. |
| An issues list in the negotiator's own words | v0.35.0 (2026-12-24) | No count or call moved. The workbench's issues list matches sentences, takes a figure to the magnitude that measures it as ours or theirs, splits a line that holds several points, and starts each row on the side the user's seat (customer or supplier) ordinarily takes, from a curated reading in `data/party-direction.yaml`. An AMBIGUOUS `query` lists the provision the term names first. Not done: a supplier's seat on the counterparty pages; a seat for `brief`. |
| The data beneath the figures, in the workbench | v0.44.0 (2026-12-25) | 403 positions, unchanged; no count, gate or call moved. A Sources section (what each corpus measures, slice definitions, what was tried and withheld); the documents behind 150 presence positions (1,816 agreements, each quoted and linked, each list equal to the published count; 33 EDGAR and GSA positions do not reconcile and ship none, and one is withheld by the gate); a page per document; the reader's check in numbers. The page is about 8.5 MB (was 5.6). |
| Four more public buyers, and each supplier's own record | v0.43.0 (2026-12-25) | 403 positions, unchanged; signed-agreement cases 40 -> 45, never a rate. New York OGS, Virginia VITA (two contracts), Sourcewell (13 copies and proposals) and Washington DES (13 copies) added; both NASPO masters read copy by copy (1,291 supplier variations, each quoted, plus which document prevails in 44 copies); `query_market.py supplier <name>` and the workbench show one supplier across every source. The current-term NASPO solicitation was not read. |
| G-Cloud 15 suppliers' terms, sampled and counted | v0.48.0 (2026-12-27) | 403 -> 419 positions, 27 -> 28 corpora; no existing figure moved. The SaaS lot listed (11,921 services, 2,108 suppliers); a seeded sample of 120 suppliers, one service's terms each, read under the vendor rubric and 40 read twice by a reader of a different model (corpus `gcloud15-saas-2026`, sixteen fields): liability cap 102 of 106 (96%), warranty disclaimer 95 of 115 (83%), suspension 78 of 116 (67%), automatic renewal 60 of 106 (57%), IP indemnity 58 of 110 (53%), termination for convenience 45 of 105 (43%), unilateral amendment 37 of 115 (32%), binding arbitration 8 of 113 (7%). Supplier paper under the call-off contract, not signed contracts; answered only for `g-cloud` in the term or `--context uk-public` |
| GSA agreements: fragments out, vendors paired | v0.42.0 (2026-12-25) | 403 positions, unchanged. 13 of the 300 files leave the frame: 12 fragments by a fixed screen and one channel agreement (`scripts/gsa_frame.py`, `data/gsa-csa-frame-exclusions.yaml`); 287 counted. 30 corpus vendors with a whole GSA-approved agreement are tallied against their public terms, field by field (`data/gsa-paired-vendors.yaml`): automatic renewal is in the public terms only for 13 and in the federal paper for none; arbitration dropped by 6 of 6 that had it; liability cap and warranty disclaimer in both for all 30. Counts of named cases, never a rate |
| GSA agreements: the linked SLA and DPA pages | v0.41.0 (2026-12-24) | 403 positions, unchanged. 65 files leave the service level or breach notice undecided; 7 print an address whose path names the document; 4 documents for 3 manufacturers were fetched and read twice (`scripts/gsa_links.py`, `data/gsa-csa-linked-documents.yaml`, `data/gsa-csa-linked-readings.yaml`). Four calls resolved: quantified SLA 63 of 252, breach notification 86 of 264. The limit is the files, not the fetch: 58 of the 65 name no address |
| GSA agreements: kinds of paper, the termination split, the values | v0.40.0 (2026-12-24) | 397 -> 403 positions; nothing read again. Each file tagged by pattern as rider (47), federalized (230) or commercial-form (23), a stratum on every rate (`scripts/gsa_detail.py`, `data/gsa-csa-file-tags.yaml`). Termination for convenience split by rule: own text 47, by citation to FAR 52.212-4 67, not granted 163 of 277. Values indexed where the two readers give the same one: cap basis (fees over a lookback 162 of 272), lookback months (12 in 160 of 171), uptime (median 99.9%, 61), SLA plan scope, training on customer data (not addressed in 254 of 285) |
| GSA-approved supplier agreements, read whole | v0.39.0 (2026-12-24) | 394 -> 397 positions, 27 corpora; only `gsa-csa-2026` moved. The 180 agreements outside the sample read under rules committed beforehand, 40 more read twice: the corpus is now all 300 readable agreements, 80 read twice. Eighteen fields: warranty disclaimer 285 of 291 (98%), liability cap 272 of 288 (94%), vendor ip indemnity to customer 205 of 285 (72%), service credits as sole remedy for sla failure 34 of 61 (56%), vendor may suspend without prior notice 124 of 287 (43%), security-incident / data-breach notification commitment 84 of 262 (32%), vendor publicity/logo rights 83 of 291 (29%), vendor unilateral amendment right 82 of 291 (28%), beta/preview features carved out 79 of 285 (28%), dpa linked/incorporated 79 of 288 (27%), customer termination for convenience 59 of 222 (27%), quantified service-level commitment 61 of 250 (24%), customer may terminate for repeated sla failure 9 of 60 (15%), elevated liability cap 18 of 288 (6%), auto-renewal of subscription term 16 of 277 (6%), cap on renewal price increases 11 of 286 (4%), class action waiver 6 of 290 (2%), binding arbitration 4 of 292 (1%). Unilateral amendment and two SLA details are new |
| GSA-approved supplier agreements, counted; two EDGAR frames closed | v0.38.0 (2026-12-24) | 379 -> 394 positions, 26 -> 27 corpora; no existing figure moved. A seeded sample of 120 of the 300 readable agreements surveyed on Carahsoft's GSA schedule, read under the vendor rubric, 40 of them twice by a reader of a different model (corpus `gsa-csa-2026`, fifteen fields): warranty disclaimer 116 of 119 (97%), liability cap 109 of 117 (93%), vendor ip indemnity to customer 85 of 117 (73%), vendor may suspend without prior notice 55 of 119 (46%), vendor publicity/logo rights 36 of 120 (30%), security-incident / data-breach notification commitment 30 of 109 (28%), customer termination for convenience 26 of 97 (27%), dpa linked/incorporated 30 of 117 (26%), beta/preview features carved out 27 of 116 (23%), quantified service-level commitment 20 of 106 (19%), elevated liability cap 9 of 118 (8%), auto-renewal of subscription term 5 of 112 (4%), cap on renewal price increases 4 of 119 (3%), class action waiver 4 of 120 (3%), binding arbitration 3 of 120 (2%). Federal paper, no expert check. The `baa` and `aup` frames are closed by a mechanical screen (23 and 7 exhibits carry the document) |
| Regulation A issuers' licence, distribution and supply agreements | v0.37.0 (2026-12-24) | 371 -> 379 positions, 25 -> 26 corpora; no existing figure moved. 41 `EX1A-6` exhibits read twice, blind, by readers of different models under the licence and distribution rubric (38 relationships): eight fields passed the CUAD check and the second reading, both fixed beforehand (corpus `edgar-rega-licence-2022`): anti-assignment 30 of 38 (79%), termination for convenience 19 (50%), renewal term 16 (42%), audit rights 14 (37%), insurance 9 (24%), uncapped liability 7 (18%), warranty duration 2 (5%), no-solicit of employees 1 (3%). Small issuers, a small sample |
| Regulation A issuers' services and technology agreements | v0.36.0 (2026-12-24) | 365 -> 371 positions, 24 -> 25 corpora; no existing figure moved. 89 `EX1A-6` exhibits read twice, blind, by readers of different models (62 relationships): six fields passed the CUAD check and the second reading, both fixed beforehand (corpus `edgar-rega-2022`): anti-assignment 52 of 62 (84%), renewal term 27 (44%), insurance 21 (34%), exclusivity 15 (24%), no-solicit of employees 10 (16%), warranty duration 5 (8%). Small issuers, a small sample |
| Deal context, one-provision answers and the review's later readings | v0.32.0 (2026-12-23) | No count or percentage moved. `query --context` narrows a term to one kind of agreement; candidates that are all lenses on one concept answer as `LENSES` (exit 0) instead of `AMBIGUOUS`; a short alias inside a longer term no longer answers for it; `tests/fixtures/retrieval-cases.yaml` holds what a phrasing must resolve to. Force majeure in commercial agreements is a known gap (17). Every position of the fourteen filed-agreement corpora gains three filer-industry and two filer-size strata (660 position-strata) and a former name or co-registrant places 20 more exhibits (`data/edgar-filer-profile.yaml`). `review_contract.py` reads the ten later lens groups: fifteen rubrics for a services agreement |
| Filer-side and omitted-terms strata | v0.32.0 (2026-12-23) | No count or percentage moved. Every position of the fourteen filed-agreement corpora gains the strata `filer-is-customer`, `filer-is-supplier`, `terms-omitted` and `filed-in-full` (528 position-strata) and two calibration notes; `scripts/edgar_covariates.py` works the side out from names and counts omission marks in the filed text of all 646 exhibits |
| Licence and distribution agreements, 2022 on | v0.32.0 (2026-12-21) | 269 `EX-10` licence, distribution, reseller and franchise exhibits model-read, every screened one within the word limit (242 relationships): 11 CUAD categories as `edgar-ld-*` positions (corpus `edgar-licdist-2022`), strata `licensing` and `distribution-reseller` by CUAD's title rule; reader checked blind on 94 CUAD contracts of the same families in two draws; eight categories withheld; four flagged as leaning high or low, and every yes of liquidated damages and IP ownership reread |
| Indemnity terms and acceptance in signed agreements | v0.32.0 (2026-12-19) | The 275 relationships read again for an indemnity's own limit, the general cap, a basket, claim notice, late notice, control of the defence, consent to settle, an acceptance procedure, deemed acceptance and exit after repeated failure: 12 `edgar-ex10-*` positions (corpus `edgar-ex10-indemnity-acceptance-2022`); the acceptance gap closed and the indemnity-cap gap narrowed to amounts. Part of `review_contract.py` since 2026-12-23 |
| Non-disparagement in signed agreements | v0.32.0 (2026-12-21) | The 275 relationships screened for a fixed word list and the passages read for a covenant on statements and whether it binds both: 2 `edgar-ex10-*` positions (corpus `edgar-ex10-nondisparagement-2022`); the screen and reader scored against CUAD's experts on all 510 contracts, and the CUAD-scope term withheld at 87% agreement. Part of `review_contract.py` since 2026-12-23 |
| Early termination for convenience and change of control in signed agreements | v0.32.0 (2026-12-21) | The 275 relationships screened per term and the passages read for an early exit without cause (holder, scope, notice, fee) and a change-of-control trigger (and whether it gives a termination right): 7 `edgar-ex10-*` positions (corpus `edgar-ex10-coc-tfc-mfn-2022`); each term scored against CUAD's experts; MFN withheld at 71% sensitivity, and the whole-agreement scope share withheld at 90% second-reader agreement (just under the gate). Part of `review_contract.py` since 2026-12-23 |
| Step-in, benchmarking and IP warranty in signed agreements | v0.32.0 (2026-12-22) | The 275 relationships screened and read for five terms no corpus labels: 7 `edgar-ex10-*` positions (corpus `edgar-ex10-tech-gaps-2-2022`); same checks as the security reading; change control withheld. Part of `review_contract.py` since 2026-12-23 |
| Data residency, security standards and continuity in signed agreements | v0.32.0 (2026-12-22) | The 275 relationships screened and read for four terms no corpus labels: 7 `edgar-ex10-*` positions (corpus `edgar-ex10-tech-gaps-2022`); checked only by a second reader and a whole-text reading of 20 exhibits; concrete safeguards withheld. Part of `review_contract.py` since 2026-12-23 |
| Renewal notice period in signed agreements | v0.32.0 (2026-12-22) | The 275 relationships screened and the passages read for the notice to stop or exercise a renewal: 3 `edgar-ex10-*` positions (corpus `edgar-ex10-renewal-notice-2022`), presence, auto-renewal share and days; checked against CUAD's experts on all 510, days included. Part of `review_contract.py` since 2026-12-23 |
| Licence grants in signed agreements | v0.32.0 (2026-12-22) | The 275 relationships screened and the passages read for licence grants: 5 `edgar-ex10-*` positions (corpus `edgar-ex10-licences-2022`); each term scored against CUAD's experts on a random 250; non-transferable licence withheld at 89% agreement. Part of `review_contract.py` since 2026-12-23 |
| Customer no-solicit, covenant not to sue and ROFR in signed agreements | v0.32.0 (2026-12-21) | The 275 relationships screened per term and the passages read for four rare CUAD clauses: 7 `edgar-ex10-*` positions (corpus `edgar-ex10-rare-clauses-2022`); each term scored against CUAD's experts on all 510 contracts; third-party beneficiary withheld at 89% agreement. Part of `review_contract.py` since 2026-12-23 |
| Transition assistance in signed agreements | v0.32.0 (2026-12-21) | The 275 relationships screened per term and the passages read for exclusive dealing, uncapped liability and transition assistance: 2 `edgar-ex10-*` positions (corpus `edgar-ex10-excl-uncap-transition-2022`); exclusive dealing withheld at 75% CUAD specificity and uncapped liability at 42% CUAD sensitivity (CUAD's label also counts consequential-damages carve-outs). Part of `review_contract.py` since 2026-12-23 |
| Payment terms in signed agreements | v0.32.0 (2026-12-19) | The 275 relationships read again for payment period, late-payment interest, withholding of disputed amounts, suspension for non-payment, taxes, withholding gross-up and fee increases: 10 `edgar-ex10-*` positions (corpus `edgar-ex10-payment-2022`); three known gaps closed. Part of `review_contract.py` since 2026-12-23 |
| Single-contract review | v0.31.0 | `review_contract.py`: one services, technology or confidentiality agreement read under the index's own rubrics and set beside its figures; off-market by the whole interval only; a report, not a redline |
| Private-target deal terms, 2022 on | v0.31.0 | 150 of 975 stock, equity and asset purchase agreements model-read at random: earn-out, escrows, R&W insurance, working-capital adjustment, seller non-compete, indemnity basket and cap, survival and its period: 10 `edgar-pd-*` positions |
| Signed technology terms | v0.30.0 | The 155 technology relationships read again for cap structure, basis and multiple, carve-outs, super-cap, indemnities, breach notice and service levels, then (2026-12-06) for subcontracting control, security audit rights, audit reports and return or deletion of the customer's data at exit: 30 `edgar-tech-*` positions |
| Counterparty view | v0.29.0 | `vendor NAME`: one vendor's public terms against the market from the customer's seat, and its opening paper beside what it signed; `moves` across all vendors; a workbench page per vendor |
| Known gaps and whole-word retrieval | v0.28.0 | 31 unmeasured provisions answer KNOWN GAP with the reason and the nearest positions; `gaps` lists them; matching by whole words; a gap outranks a weaker match |
| Vendor and negotiated-agreement lenses past their gates | v0.27.0 | Vendor corpus 68 -> 113 (enterprise 15 -> 49, AI providers 26 -> 44, vendors with an SLA 14 -> 40); negotiated relationships 64 -> 275 (technology 32 -> 155) from two wider EDGAR searches; reader re-checked on a second blind CUAD draw |
| Negotiated services and technology agreements, 2022 on | v0.25.0 | Twelve CUAD categories model-read from 64 signed relationships filed as `EX-10` exhibits, technology and other-services slices; reader checked blind against CUAD |
| Deal NDAs and more merger labels, 2022 on | v0.26.0 | 143 tender-offer confidentiality agreements model-read: eight ContractNLI hypotheses (reader checked blind against ContractNLI) plus standstill, non-solicit period and term as quote-audited extraction. Four more MAUD questions pattern-read over the 617 merger agreements: tail period, specific performance, knowledge definition, MAE "taken as a whole" |
| EDGAR merger agreements, 2022 on | v0.24.0 | Eleven MAE positions pattern-read from 617 merger agreements, with filing-year slices; reader checked against MAUD. The DPA-marked `EX-10` population is harvested and classified, not yet read |
| Cases chosen for thin fields | v0.22.0 | Nine more, found by searching for the fields with fewest readable cases: XDT × Xpert, QumulusAI, SharonAI × Spochub, Applied Digital × Together.ai, Harell × Adaptive, Brand Engagement Network × AFG, Templum × Netcapital, Fireblocks × NovaBay, Prevail × BriaCell; the Relativity record completed from its order and DPA |
| AI compute, an AI vendor, outsourcing and hosted software | v0.21.0 | Five more: CoreWeave × Meta, IREN × Microsoft, Tavus × Earlens, NTT DATA × Graphic Packaging, Navitaire × Spirit |
| Cases chosen for readable liability caps | v0.20.0 | Five more: Google × Uber, Castlight × Anthem, Relativity × KLDiscovery, Marqeta × Square, Backblaze × CoreWeave |
| More SEC-filed cases | v0.19.0 | Six more: Microsoft as buyer from CoreWeave and Nscale, three Palantir customers, Salesforce × Veeva |

## Corpus candidates and what is still open

Sources considered for the index, and where each one stands.

| Candidate | State | Why |
|---|---|---|
| CUAD, MAUD (deepening) | Shipped v0.11.0 | — |
| Open Terms Archive | Shipped v0.13.0 (provenance), v0.15.0 (GenAI collection) | Used as a pinned source and time layer, never swept as a population |
| LEDGAR | Shipped v0.16.0 as declared prevalence | Floor only; nine CUAD-twin concepts withheld (overlap with CUAD too small to size the gap) |
| ACORD | Shipped v0.16.0 as drafting precedents | No document denominator, so never prevalence |
| Common Paper, Bonterms forms | Shipped v0.15.0 as reference forms | One document each, never counted |
| Texas DIR, NASPO ValuePoint agreements | Shipped v0.16.0 as signed agreements | Named cases, never a rate |
| Texas DIR, the whole active list | Shipped 2026-12-20: Cisco added; the source is exhausted for vendors' own paper | All 930 active DIR contracts were listed on 2026-12-20 and the titles of their documents screened (916 carry documents). Almost all are resellers' contracts on the State's terms with no manufacturer agreement attached: corpus vendors appear as brands (Okta on 18 contracts, Microsoft 17, AWS 14, Zoom 13, Cloudflare 12) but only AWS, Oracle and Cisco sign in their own name with their own agreement as an appendix. Cisco (DIR-CPO-5347) is now a signed case. IBM's contract attaches a services agreement template and was not read. Nine large outsourcing master agreements (Accenture, Atos, Capgemini, Deloitte, KPMG, SAIC, Tyler, Xerox, Fiserv) carry service levels, change control and continuity schedules: a possible source for those known gaps, not read |
| New York OGS, Virginia VITA, Sourcewell, Washington DES | Shipped 2026-12-24 as five signed-agreement cases; each source is open beyond them | Named cases, never a rate. **OGS**: the manufacturer umbrella contract (Award 22802, 182 contractors listed) is published only as a form, so it is read as the form and no wording is counted across copies; the other OGS awards and the executed copies were not sought. **VITA**: 112 contract pages of the public portal were listed before the listing was stopped; Microsoft's Enterprise Agreement and Everlaw's SaaS contract were read (scans, through OCR). Esri, Oracle through Mythics and the cloud resellers' contracts were seen and not read. **Sourcewell**: the 13 contracts of the software solicitation (RFP 060624) only; the contract search runs on a host that was not opened, so other solicitations were not listed. **Washington DES**: the 13 participating addenda published under contract 12425; other DES master contracts were not listed |
| GSA Schedule supplier agreements | Shipped 2026-12-20 as named cases for 32 corpus vendors and nine outside it; the other 333 listed agreements were surveyed (2026-12-24: `data/vendor-gsa-candidates.yaml`, 306 with a text layer) and all 300 within the word limit are read and counted (`scripts/build_index_gsa.py`, corpus `gsa-csa-2026`, eighteen positions; a seeded sample of 120 first, then the rest; 80 read twice, rules committed before each reading) | Carahsoft publishes the Commercial Supplier Agreements GSA approved for its schedule (374 manufacturers). Forty-one were read once under the fixed rubric and set beside the vendor's record (`scripts/vendor_gsa.py show`), never counted; all quotes matched the text. Dropped auto-renewal, unilateral change and arbitration are marked as the federal rule (GSAR 552.212-4(w)), not concessions. A `-> absent` without a quote usually means a thinner pass-through file, not a withdrawn term. Five files are for a different product line than the record (Confluent, Elastic, Microsoft, MongoDB, Oracle) and say so. Outside the corpus: Snowflake, ServiceNow, SAP, Box, SentinelOne, Wiz, Akamai, Five9, JFrog. AWS's file is a 2012 scan read from OCR: access terms under which AWS is not liable to the buyer, who looks to the reseller. Not read: IBM, Tableau (Salesforce's terms were read), LexisNexis Special Services (a different business from the corpus record), SAP NS2. GSA's clause text was not fetched. Florida FACTS and GSA eLibrary became reachable the same day. Looked at on 2026-12-24 and neither harvested: GSA eLibrary's `robots.txt` disallows everything under `/ElibMain/` but its home page, so it is not a source for an automated client (one contractor page was fetched before the file was read; nothing from it is kept); FACTS is a search form answered by postbacks with no `robots.txt`, and would need a search by vendor name like Texas DIR's, not yet written |
| UK contract registers (Contracts Finder, Find a Tender) | Shipped 2026-12-20 as named cases: 19 signed contracts, one a vendor; the rest of the register is open | Contracts Finder's API was searched for awards made to a vendor in its own name: 1,820 awards to 57 vendors, 696 of them call-offs under a framework, 396 notices with attachments (`data/vendor-uk-candidates.yaml`). Per vendor the most recent attachment passing a mechanical screen was read once under the fixed rubric (`scripts/vendor_uk.py show`); all quotes matched. Fourteen are G-Cloud call-offs, two are other framework order forms (Oracle, Salesforce), two are vendor paper (SAP with HMRC, LexisNexis) and two buyer paper (ServiceNow with DWP, Qualtrics with Dstl). What the order forms show is how far vendors moved the framework's default cap (the greater of £500,000 or 125% of yearly charges): Microsoft, MongoDB and Freshworks to 100% of charges, Google to a £25,000 floor, Zoom to a £100,000 floor, RingCentral to £100,000 or 50%, Databricks to the contract sum; Microsoft also struck the buyer's 30-day exit. Sixteen vendors' attachments failed the screen (scans, one-page notices). The register refuses a plain client on attachment links; they were fetched with the repo's browser-style client with the maintainer's leave. Find a Tender's award feed carried no documents Also shipped 2026-12-20: the order-form liability row of 125 G-Cloud call-offs across 16 vendors, copied verbatim (`data/vendor-uk-orderforms.yaml`): Microsoft's states 100% of the charges in 22 and the framework default in 1; MongoDB's 100% in 13. Named cases, never a rate. |
| EDGAR EX-10 cloud agreements | Shipped v0.18.0 (signed cases), v0.25.0 and v0.27.0 (negotiated-agreement lens) | Exhibit downloads need a declared contact in the request header (`EDGAR_USER_AGENT`) |
| EDGAR EX-10 licence and distribution agreements | Shipped 2026-12-20, read out 2026-12-21 (`edgar-licdist-2022`) | All 271 screened exhibits but two over the word limit are read. More would need a wider download from the listing (1,652 licence hits were not drawn) or a new search frame. `"exclusive license agreement"` hit the search's 10,000-result limit in 2024, 2025 and 2026 |
| EDGAR frames outside the `EX-10` commercial searches | Harvested 2026-12-24 as manifests; one frame read and indexed (`edgar-rega-2022`, six positions; `edgar-rega-licence-2022`, eight); one frame stopped | Four frames set from hit counts before any exhibit was opened (`scripts/harvest_edgar.py`). `rega`: material contracts of Regulation A offerings (`EX1A-6` exhibits of Form 1-A, which the `EX-10` searches never see), 392 listed, 250 unique, 190 distinct draftings, 56 titled as services or software agreements and 42 as licence, collaboration or supply. `baa`: `EX-10` exhibits naming a business associate agreement, 266 listed (45 already in a technology manifest), 114 distinct draftings, 2 of them business associate agreements by title and 53 out of scope. `aup`: `EX-10` exhibits naming an acceptable use policy, 123 listed (34 already held), 53 distinct draftings, 13 titled as services or software agreements. Both were screened mechanically on 2026-12-24 (`scripts/screen_edgar_frames.py`, `data/edgar-frame-screen.yaml`): of 159 distinct `baa` exhibits 31 show a business associate agreement's heading and 23 also speak of it five times or more; of 87 `aup` exhibits 21 and 7. Under the floor of 30 for a rate, both frames are closed: no rubric, nothing read. `fpi` (`EX-4` material contracts of Form 20-F) was not harvested: the SEC answered 429 during the downloads and the run stopped, as the client requires; there is no manifest. Its searches listed 392 to 2,555 documents a query. The `rega` services and technology titles were then read (`scripts/build_index_rega_edgar.py`, rules fixed before reading, `data/edgar-rega-readings.yaml`): 89 exhibits (the 56 services-and-software, 27 other and 6 untitled draftings) by one model reader under `references/ex10-reading-rubric.md`, with 41 unused CUAD services contracts mixed in blind. The reader called 44 other services, 21 technology, 13 goods, licence or other commercial and 11 not commercial (three of those are exhibit stubs with no text); 62 services and technology relationships carry governing terms. Every one of 277 'present' answers on the calibration contracts carried a quote found verbatim. Against CUAD's labels 6 of 19 fields passed the 90% rule fixed beforehand (anti-assignment, exclusivity, insurance, no-solicit of employees, renewal term, warranty duration); 13 did not, and two of those (price restrictions, source-code escrow) had no expert yes to test against (`data/rega-reader-audit.json`). Under rules committed before it was made, a reader of a different model then read all 89 exhibits and the 41 calibration contracts again, blind (`data/edgar-rega-second-readings.yaml`): the readers gave the same answer on 98% of 1,691 exhibit answers and the same agreement type on 83 of 89, and none of the six fields was withheld (pair agreement 99% to 100%, the second reader 90% to 98% against CUAD). Corpus `edgar-rega-2022`, six positions over the 62 relationships, counted from the first reader: anti-assignment 52 of 62 (84%), renewal term 27 (44%), insurance 21 (34%), exclusivity 15 (24%), no-solicit of employees 10 (16%), warranty duration 5 (8%). The other 13 fields stay unindexed though the readers agree on them, because neither agrees with CUAD at 90%. The 42 licence, collaboration and supply titles were read next (`--set licence`, rules committed before reading; one over the word limit is unread): 41 exhibits and 41 CUAD licence and distribution contracts, by two readers of different models, each blind to the other, under `references/licdist-reading-rubric.md`. The first reader called 31 licences, 4 distribution, 1 both, 4 other commercial and 1 not commercial; 38 relationships carry governing terms. Eight fields passed 90% against CUAD and none was withheld by the second reading (pair agreement 98% to 100%): anti-assignment 30 of 38 (79%), termination for convenience 19 (50%), renewal term 16 (42%), audit rights 14 (37%), insurance 9 (24%), uncapped liability 7 (18%), warranty duration 2 (5%), no-solicit of employees 1 (3%) (corpus `edgar-rega-licence-2022`). Every CUAD licence title had been read before by the licence and distribution lens, so the calibration contracts are a seeded draw of 41 read afresh. `baa` and `aup`: no rubric is written and no exhibit is read. No known gap is closed |
| Microsoft | Shipped 2026-11-29 (Customer Agreement, DPA, SLA) | Sample agreements are published as files on the licensing documents site |
| Stale-record refresh of 2026-12-04 | Shipped; one item open | All sixteen queued records were re-harvested live. Automattic's DPA is accepted from account settings and its text is not published, so breach notification stays unclear there. The nine other records older than 90 days were re-harvested the same day: no record is now dated before 2026-11-28. Tresorit's DPA is available only inside its application, so breach notification stays unclear there too |
| Vendors added on 2026-12-20 | Shipped; corpus 113 -> 124 | Five of the six vendors whose hosts had not been allowed (Gong, Klaviyo, Freshworks, RingCentral, Intercom) and five legal-technology vendors never tried before (Ironclad, Clio, Legora, Thomson Reuters with its CoCounsel terms, LexisNexis). Each was read in full by two readers of different models working apart, every difference adjudicated twice (`scripts/vendor_tranche.py`, `data/vendor-tranche.yaml`): 315 of 319 compared calls agreed. A second batch the same day, after `success.qualtrics.com` was allowed, added Qualtrics (General Terms, DPA and service level agreement) and read Thomson Reuters' DPA, found on its main site, into its record (DPA terms and breach notification only): the two readers agreed on all 73 compared calls. A third batch read LexisNexis's DPA and Clio's three exhibits (service levels, DPA, subprocessor list) into their records, again only the DPA and service-level terms: all 64 compared calls agreed. A fourth read Thomson Reuters' Data Security Addendum with the DPA that incorporates it: breach notice within 72 hours, audit reports and deletion at exit now present; all compared calls agreed. These records are outside the seeded audits and carry no accuracy check; each vendor position's caveat says so. |
| Enterprise vendors tried on 2026-12-02 and not obtained | Open | A plain client was refused or got no document from Snowflake, ServiceNow, SAP, Notion (script-rendered), IBM, Box, Canva, SentinelOne, Wiz, JFrog, CircleCI, Sentry, Contentful, Five9 (agreement page), GitHub Copilot terms. Snowflake and ServiceNow still refused a plain client on 2026-12-19. G-Cloud 15 holds the terms of Snowflake, IBM and Box as named cases (row below). Qualtrics entered the corpus on 2026-12-20. Oracle and Adobe are in the corpus since 2026-12-02 |
| Largest enterprise vendors still missing (Oracle public terms, Snowflake, SAP, ServiceNow, Adobe) | Superseded 2026-12-02 by the row above | Tried with a headless browser on 2026-11-29: Snowflake, Adobe and ServiceNow refuse automated clients (bot protection); SAP's index loads but its document downloads are refused; Oracle's agreement list is served by a search service that could not be read |
| Vendors' DPAs and SLAs | Shipped 2026-11-29 (26 vendors), 2026-12-05 (DPA terms) and 2026-12-19 (SLA and DPA re-checks); eight DPAs open | 90 vendors' DPAs are read for their terms and 50 vendors carry an SLA (83 and 47 before ten vendors were added on 2026-12-20). The DPA re-check of 2026-12-19 (`data/vendor-dpa-recheck.yaml`) read nine more, Salesforce's among them; eight were not obtained (Automattic, whose DPA is not published; Zoom, Tresorit, Meta, xAI, DeepL, Intric, AI21 Labs) and Scribe's was read and not applied. Breach notification is still unclear for 10 records (Automattic, Tresorit, HackerOne, Intric, Meta, Scribe, AI21 Labs, Deepgram, DeepL, Elastic). The SLA re-check covered the enterprise records; the self-serve and prosumer records without an SLA were not re-checked |
| Kleister-NDA | Used 2026-12-19 as a reader check, not bundled; `edgar-nda-governing-law` rests on it | Human labels for NDA jurisdiction, date and term; no licence stated. The NDA reader's governing law (59/60) and agreement year (41/41) pass; its term does not, because Kleister labels the contract's length and the rubric the end of the confidentiality obligations (`data/nda-kleister-audit.json`) |
| G-Cloud 15 supplier terms (UK Digital Marketplace) | Shipped 2026-12-19 as named cases for ten corpus vendors, and 2026-12-20 for six more suppliers; the SaaS lot listed and sampled 2026-12-27 (corpus `gcloud15-saas-2026`) | Twelve corpus vendors are themselves suppliers there (Freshworks and Qualtrics from 2026-12-20); their terms are read beside their records (`scripts/vendor_gcloud.py show`), never counted. Four suppliers outside the corpus are read the same way with no record beside them: Snowflake, IBM and Box, whose public terms were not obtained, and Akamai, held only as signed agreements (its PDF is a two-page alignment statement and decides nothing). Not suppliers under their own name: Notion, Canva, SentinelOne, JFrog, CircleCI, Sentry, Contentful, Five9, RingCentral, Intercom, Gong, Klaviyo; ServiceNow and SAP unconfirmed. The SaaS lot was listed whole on 2026-12-27 (`scripts/gcloud_catalogue.py`: 11,921 services, 2,108 suppliers) and a seeded sample of 120 suppliers' terms read and counted under rules committed beforehand (`scripts/build_index_gcloud.py`, sixteen positions; 40 read twice). Open: the other 1,977 suppliers of the lot, the rubric's numbers, and Lots 1a (hosting, 2,122 services), 2a (infrastructure software, 3,003) and 3 (support, 30,325), which were counted and not listed |
| SRS Acquiom deal terms study; Common Paper benchmark report | Open, as citable context only | Proprietary. The only outside figures for the private-deal lens and for signed SaaS terms; never blended into a figure |
| Columbia definitive M&A agreements corpus | Open | About 7,900 agreements, 2000-2020, machine-extracted provisions; host not reachable from the build session on 2026-12-19, licence unread |
| Stanford Material Contracts Corpus | Declined | CC BY-NC-SA: non-commercial |
| CLAUDETTE-ToS | Declined | Consumer population; "unfair" is a normative label |
| Proprietary deal-point studies | Declined | Citable context only, never bundleable |

Which hosts a build session can reach depends on its network policy; a refusal recorded
here means "not reachable from that session", not "gone".

## Changelog

Every release, with the figures that moved, is in [`CHANGELOG.md`](CHANGELOG.md).

## Licence and third-party content

Copyright (C) 2026 Warren Allen. The original work in this repository (the code, the skill
definition, the documentation, the rubrics, the curated maps and the selection and arrangement
of the data files) is free software under the GNU Affero General Public License, version 3 only
(`AGPL-3.0-only`): see [`LICENSE`](LICENSE). You may use, modify and redistribute it on those
terms; if you distribute a modified version, or let others use one over a network, you must
offer them its source under the same licence. It comes with no warranty.

No rights are claimed in third-party content. The datasets, filed agreements, vendor terms and
standard forms that the index measures and quotes belong to their own owners and stay under
their own terms; the AGPL does not cover them, and where an owner has granted no licence this
repository grants none. [`NOTICE`](NOTICE) lists each source, its licence and what was changed.
