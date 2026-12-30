# Layout

Every file in the repository and what it is for.

[Back to the README](../README.md)

```
market-position-lookup/               # the repository, named for the skill
├── SKILL.md
├── README.md
├── CHANGELOG.md                      # every release, with the figures that moved
├── LICENSE                           # AGPL-3.0-only for the original work; no rights claimed in third-party content
├── NOTICE                            # third-party sources: attribution, licence, changes made
├── SECURITY.md                       # how to report a vulnerability privately
├── CONTRIBUTING.md                   # issues welcome; fork freely; outside pull requests are not merged here
├── docs/                             # for people: methodology, commands, the review, the workbench, this tree, candidates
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
