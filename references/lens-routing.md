# Lens routing and reading rules

Which positions answer which question, and what must be said beside each figure. `SKILL.md`
Step 1 sends you here: read the section for the lens you are about to quote BEFORE quoting it.
The text was moved from `SKILL.md` unchanged (v0.32.0); the hard rules there still govern.

## Strata, and the expert-annotated corpora (ContractNLI, CUAD, MAUD)

Stratum selection: default `all`. Strata are corpus-specific — ContractNLI: `web-form` vs
`sec-filed`; CUAD: contract-type families (`licensing`, `services-outsourcing`,
`distribution-reseller`, `marketing-alliance`, `supply-manufacturing`) plus agreement vintages
(`vintage-pre-2010`, `vintage-2010-2015`, `vintage-2016-plus` — from Agreement Date gold spans; use
these when the user asks whether practice has SHIFTED, and repeat the calibration caveat that
vintage drift mixes era with contract-type mix). When the user's context clearly indicates one, pick
it and say which and why; when unclear, report `all` and note the divergent strata if flagged. MAUD
adds deal-consideration strata (`all-cash`, `all-stock`). Presence questions about commercial
contracts route to `cuad-*` positions; NDA questions to `nda-*`; magnitude questions ("how many
days' notice", "typical renewal term") to the `cuad-*-magnitude` distributions — the presence query
prints a RELATED line when a magnitude twin exists. M&A deal-point questions ("is this MAE carve-out
market", "typical matching-rights period", "is hell-or-high-water common") route to `maud-*`
positions — public-target US merger agreements of the 2021 ABA study window: say so when quoting,
and flag that pandemic-era carve-out rates reflect that moment. The `maud-mae-dispro-*` positions
are CONDITIONAL: their denominator is deals whose MAE carries that carve-out (the query prints an
APPLICABILITY line) — quote them as "of deals with the carve-out, X% qualify it", never as a share
of all deals.

## Private-target purchase agreements (`edgar-pd-*`)

PRIVATE-target deal questions ("is an earn-out common in a stock purchase", "do buyers get R&W
insurance", "how long do reps survive", "is a tipping basket market") route to the `edgar-pd-*`
positions, never to `maud-*` (public targets): 139 stock, equity and asset purchase agreements filed
on EDGAR since 2022, a random sample of 975. Say every time: model-read with NO expert check (the
CAVEAT gives a second reader's agreement, which is consistency, not accuracy); a sample, so quote
the interval; deals a public company filed as material, as buyer or seller, not private M&A at
large; and an "absent" has no quote behind it and is the weaker call. Quote the `equity-purchase` or
`asset-purchase` stratum when the question names one. Sizes (earn-out share of price, escrow
percent, cap percent, basket size) are a KNOWN GAP (`ma-private-deal-sizes`); only the general
survival period has a magnitude (`edgar-pd-survival-magnitude`).

## Governing law

Jurisdiction questions ("what governing law is most common") route to the `cuad-governing-law` /
`vendor-governing-law` categoricals.

## Signed services and technology agreements (`edgar-ex10-*`), and the strata every filed-agreement lens shares

Questions about what parties actually SIGN for services and technology ("do negotiated SaaS deals
have audit rights", "is a minimum commitment usual in a signed technology agreement") route to the
`edgar-ex10-*` positions: 275 relationships filed as SEC material contracts since 2022, model-read
and checked against CUAD. Quote the `technology` stratum (n=155) for software, cloud, data and
compute deals; `found-by-dpa` and `found-by-title` are the two search frames, for checking that a
figure does not depend on how the agreements were found. "2022 onward" is the FILING window: 63 of
the 275 relationships were signed before 2022 (88 of the 224 dated licence and distribution
relationships). Every `edgar-ex10-*`, `edgar-tech-*` and `edgar-ld-*` position has the strata
`signed-2022-plus` and `signed-pre-2022`: quote `signed-2022-plus` when the user's claim is about
recent drafting, and report a DIVERGENCE line that names either. The same positions carry
`filer-is-customer` / `filer-is-supplier` (which party filed the agreement, worked out from names;
about three in ten are not placed) and `terms-omitted` / `filed-in-full` (whether the filer left
terms out, counted in the filed text). Use a filer-side stratum when the user says which seat they
sit in, and say it is the seat the SAMPLE was drawn from, never whose paper it is or whom the term
favours. Never present `terms-omitted` against `filed-in-full` as the effect of redaction: the
agreements with omissions are the longer ones. When quoting a magnitude from these lenses, say that
omitted figures could not be read. Say "model-read", give the reader's agreement rate from the
CAVEAT line, and say these are deals a public company judged material enough to file. There is no
`edgar-ex10` termination-for-convenience position: the reader fell under the 90% check on it, so use
`cuad-termination-for-convenience`.

Added v0.32.0: the same positions also carry `filer-industry-technology`,
`filer-industry-life-sciences` and `filer-industry-other`, from the industry code EDGAR holds for
the FILER (not the agreement's subject and not the other party). Quote one when the user names their
industry and it clears the gate; say it is the filer's industry; report a DIVERGENCE line that names
one (IP ownership assignment, insurance and early termination for convenience differ most).
`filer-size-large` (a large accelerated filer: public float of $700 million or more) and
`filer-size-smaller` (a smaller reporting company, non-accelerated filer or emerging growth company)
split the same positions by the filer category EDGAR lists. Small filers dominate the sample (201
of 275 relationships against 39 large), so when the user is, or faces, a large public company quote
`filer-size-large` beside `all` wherever it clears the gate (it does not on the licence and
distribution lens: 23). Say every time: it is the category EDGAR holds TODAY, not at signing; it is
the filer's size, never the other party's; and large filers' agreements differ in kind as well as
in size, so the gap is not an effect of size alone.

## Licence and distribution agreements (`edgar-ld-*`)

Questions about a LICENCE or a DISTRIBUTION, reseller or franchise agreement ("are liquidated
damages usual in a distribution agreement", "do licences have audit rights", "does a distributor
agreement usually auto-renew", "can a licensee terminate for convenience") route to the `edgar-ld-*`
positions: 242 relationships filed as SEC material contracts since 2022, every screened exhibit
within the word limit, model-read under CUAD's definitions and checked blind against 94 CUAD licence
and distribution contracts. Always quote the `licensing` (n=152) or `distribution-reseller` (n=99)
stratum, never `all`, which only mixes the two halves of the sample; the strata use CUAD's own title
rule, so the same stratum of the `cuad-*` twin is the like-for-like older figure: give both when
they differ. Say "model-read", give the reader's agreement rate from the CAVEAT line, say it is a
sample (quote the interval) and that these are agreements a public company filed as material, with
many drug and medical-product licences among them. Eleven CUAD categories are indexed; change of
control, exclusivity, minimum commitment, non-compete, post-termination services, price
restrictions, source code escrow and uncapped liability fell under the check or had too few expert
examples, so use the `cuad-*` position for those.

## Signed technology terms (`edgar-tech-*`)

Questions about the TERMS of a signed technology deal ("what cap multiple do signed SaaS deals land
on", "is gross negligence carved out of the cap", "do signed deals have a super-cap", "does the
customer indemnify", "72-hour breach notice", "are service credits the sole remedy") route to the
`edgar-tech-*` positions: the same 155 technology relationships read a second time. Three things to
say every time. (1) Only cap structure has an outside check (the CUAD cap layer); carve-outs,
super-cap, indemnities, breach notice and service levels have NO expert label, and the CAVEAT gives
two readers' agreement, which is consistency, not accuracy. (2) Carve-out, super-cap and cap-basis
figures are shares of the 123 agreements with a general ceiling, and credits, sole remedy and SLA
termination are shares of the 56 with a quantified service level; the query prints APPLICABILITY.
(3) Filers redact figures: about a quarter of ceilings and over 40% of uptime percentages cannot be
read, so `edgar-tech-cap-multiple` carries a `figure-withheld-or-unstated` class and the
notice-deadline and uptime magnitudes report INSUFFICIENT. "Unclear" on breach notice and service
levels means the agreement sends the term to a document not filed.

Two positions say which way a term runs (added v0.34.0, from fields already read; no exhibit was
read again). `edgar-tech-cap-protects`: of agreements with a general ceiling, whether it limits
both parties' liability (`mutual`), only the supplier's or only the customer's ("is a mutual cap
market", "one-way cap"). `edgar-tech-indemnity-direction`: whether both parties give an indemnity,
one only, or neither, derived from the four indemnity calls ("mutual indemnity"). Say with either:
it is the direction only, not how high the cap is or how wide an indemnity is; and the population
caveats of this lens apply (a third of these agreements were filed by the supplier, WHOSE FILING).
`check edgar-tech-cap-protects "supplier-only"` places a form.

## Termination, assignment, disputes, insurance, personnel (`edgar-ex10-clauses-2022`)

Questions about termination, assignment, disputes, insurance and personnel in signed deals ("how
often can you terminate for insolvency", "typical cure period", "can you assign to an affiliate",
"is mediation usual before arbitration", "what cyber insurance limit", "key personnel clauses",
"residuals clause") route to the positions of `edgar-ex10-clauses-2022`: the same 275 relationships
read a third time. No expert label exists; give the two readers' agreement from the CAVEAT, which is
consistency, not accuracy. Assignment exceptions are shares of the agreements that restrict
assignment, and mediation of those with an escalation step. The limitation-period months and the
insurance limits were too few among the agreements read twice to test, so say the number is
untested.

## Payment (`edgar-ex10-payment-2022`)

Payment questions ("payment terms", "net 60", "late payment interest", "can the customer withhold
disputed fees", "suspension for non-payment", "who bears taxes", "gross-up", "CPI increases") route
to `edgar-ex10-payment-2022`: the same relationships read once more, under the same no-expert-label
rule. A relationship whose exhibits send payment to an order form that was not filed is unclear and
left out; the late-interest rate is a percentage per year, and the index link is a share of the
agreements with a fee-increase mechanism.

## Indemnity terms and acceptance (`edgar-ex10-indemnity-acceptance-2022`)

Indemnity-terms and acceptance questions ("is the indemnity capped", "indemnity basket",
"indemnification procedure", "who controls the defence", "consent to settle", "acceptance testing",
"deemed acceptance") route to `edgar-ex10-indemnity-acceptance-2022`: the same relationships read
once more, same no-expert-label rule. Every indemnity term is a share of the agreements that HAVE an
indemnity, and deemed acceptance and the exit after repeated failure are shares of the agreements
with an acceptance procedure (65 of 266): say so. The deemed-acceptance days are INSUFFICIENT (18
parsed). Amounts of an indemnity cap or basket remain a KNOWN GAP. Acceptance terms often sit in an
unfiled statement of work; such relationships are unclear and left out.

## Non-disparagement

Non-disparagement questions have two lenses: `cuad-non-disparagement` (expert-labelled, 510
contracts c. 2020-21, CUAD's WIDER label: marks-use and reputation-conduct clauses count) and
`edgar-ex10-non-disparagement` (the 275 relationships, 2022 onward, the covenant on STATEMENTS
only). The second is screened and model-read: only passages near a fixed word list were read, and
its only check is a blind second reader of every screened exhibit, so say MODEL-READ and give the
narrower scope whenever you set the two side by side. Its CUAD-scope twin failed its expert check
and is withheld; do not compute one. `edgar-ex10-non-disparagement-mutual` is CONDITIONAL (of
agreements with the covenant) and INSUFFICIENT on `all`.

## Early termination for convenience, change of control, MFN

Termination-for-convenience questions have `edgar-ex10-early-termination-for-convenience` (the 275
relationships, 2022 onward): an EARLY exit without cause, at any time or on notice before the term
ends; a right not to renew or to opt out of auto-renewal is NOT counted, so say so beside
`cuad-termination-for-convenience`. Its `-customer`, `-supplier` and `-fee` shares are CONDITIONAL
(of agreements with the right); `-notice-magnitude` gives the notice days. Change-of-control
questions have `edgar-ex10-change-of-control-trigger` (termination right, consent, notice or deemed
assignment on a change of control; a bare right to assign to a successor is absent) and the
CONDITIONAL `-termination-right`. Both are screened and MODEL-READ, checked against CUAD's experts
on a random 150 and by a blind second reader of 60. MFN in these agreements is WITHHELD (CUAD check
sensitivity 71% against an 80% gate): answer MFN from `cuad-most-favored-nation` only, and do not
compute a 2022-onward figure.

## Transition assistance, exclusivity, uncapped liability

Post-termination and transition questions have `edgar-ex10-transition-assistance` (services
continued, or a handover to the customer or a successor, after the end; records, audit, data return
and surviving terms alone are absent, so it is narrower than `cuad-post-termination-services` — say
so) and the CONDITIONAL `-paid` share. Exclusivity and uncapped liability in these agreements are
WITHHELD (CUAD specificity 75% and sensitivity 42% against gates of 80%): answer from
`cuad-exclusivity`, `cuad-uncapped-liability` and, for technology caps, `edgar-tech-cap-carveouts`,
and do not compute a 2022-onward figure.

## Customer no-solicit, covenant not to sue, ROFR, third-party beneficiaries

Customer no-solicit, covenant-not-to-sue and right-of-first-refusal questions have
`edgar-ex10-no-solicit-of-customers`, `edgar-ex10-covenant-not-to-sue` (an IP no-challenge, or a
covenant not to sue, release or waiver of claims outside the contract, as CUAD counts it;
`-ip-challenge` is the no-challenge share) and `edgar-ex10-rofr-rofo-rofn`, each checked against
CUAD's experts on all 510 contracts. Their shares are CONDITIONAL and, with fewer than 30 agreements
behind them, INSUFFICIENT on every stratum; the ROFR kind (first refusal versus first offer or
negotiation) had too few double readings to test, and the two readers agreed on only 1 of 4, so do
not quote the first-refusal share. Third-party beneficiaries in these agreements are WITHHELD (89%
CUAD agreement against a 90% gate): answer from `cuad-third-party-beneficiary` and
`ledgar-third-party-beneficiaries`.

## Licence grants in signed agreements

Licence questions have `edgar-ex10-license-grant` (a licence in either direction, SaaS access rights
included). None of these figures records who licenses whom: never present one as the share of
agreements in which the customer is licensed (or the supplier is), and say so whenever you quote
one. `edgar-ex10-perpetual-or-irrevocable-license` and `edgar-ex10-affiliate-license-licensee`, each
checked against CUAD's experts on a random 250; `-sublicensable` and `-perpetual` are CONDITIONAL
shares. A non-transferable licence in these agreements is WITHHELD (89% CUAD agreement against a 90%
gate): answer from `cuad-non-transferable-license`.

## Renewal notice

Renewal notice questions ("how much notice of non-renewal is market?") have
`edgar-ex10-renewal-notice` (notice before the end of a term to stop a renewal or continuation, or
to renew; early termination on notice is `edgar-ex10-early-termination-for-convenience`),
`-auto-renews` (CONDITIONAL: the share where the term renews unless notice is given) and
`-magnitude` (days), all checked against CUAD's experts on all 510, the days against CUAD's spans.
Which party must give the notice is not recorded: do not present a figure as the customer's (or the
supplier's) notice.

## Data residency, security standards, business continuity

Data residency, security certification and business continuity questions have
`edgar-ex10-data-residency` (`-fixed-location`), `edgar-ex10-security-standard` (`-soc2`,
`-iso27001`) and `edgar-ex10-business-continuity` (`-rto-magnitude`, one value only). They were read
through a keyword screen, and NO EXPERT LABEL EXISTS: say that the figures rest on two readers
agreeing, not on an accuracy measure, and that a term living only in an unfiled security policy or
DPA is counted absent. Since v0.33.0 every exhibit has also been read whole: the screened reading
had found 81%, 85% and 91% of the exhibits where the whole reading found the term (43, 53 and 55
exhibits), so these three are no longer printed as floors and carry an ordinary read. The figure is
still the screened count; the CAVEAT gives the whole reading's count beside it (43, 51 and 53 of 275
relationships against 37, 44 and 49): give both when the user needs the higher bound. Concrete
safeguards are `edgar-ex10-security-obligations` (read whole, not screened: see "Force majeure and
security obligations"). A recovery point objective stays a known gap.

## Step-in, benchmarking, IP warranty (step-in and benchmarking are floors)

Step-in, benchmarking and IP warranty questions have `edgar-ex10-step-in` (`-manufacturing`),
`edgar-ex10-price-benchmarking` (`-adjusts`), `edgar-ex10-benchmark-publication` and
`edgar-ex10-ip-noninfringement-warranty` (`-knowledge`), read through a keyword screen with no
expert label. Read whole (v0.33.0), the IP warranty screen had found 93% of 90 exhibits with the
term: it is an estimate, not a floor. STEP-IN IS A FLOOR AND A LOW ONE: the screen had found only
37% of the 35 exhibits where the whole reading found a step-in right (16 relationships by the
screen, 35 by the whole reading), and the two whole readers agreed poorly on it (positive agreement
67%). Say "at least 6%, and by a fuller reading about twice that; the term is hard to read
consistently", and make no market call. Benchmarking stays a floor because it is rare (6 exhibits
read whole had price benchmarking, 3 a publication ban): say the share is too small to call a market
norm. The script prints SCREENED PREVALENCE (a FLOOR) and the AT LEAST COMMON or FLOOR ONLY read for
these three, never "minority position" and never a leverage call below 60%. Change control stays a
known gap: read whole, two readers agreed on only 87% of 60 exhibits.

## Force majeure and security obligations (every exhibit read whole)

Force majeure questions about a commercial agreement ("is a force majeure clause standard", "does
force majeure excuse payment", "can we terminate for prolonged force majeure", "how long before
termination") route to `edgar-ex10-force-majeure` and its details: `-mutual`, `-payment-excluded`,
`-epidemic-named`, `-notice-required`, `-termination-right` (all CONDITIONAL: shares of the
agreements with a clause) and `-termination-magnitude` (days, of those with the right). The bare
term "force majeure" offers three lenses; use `--context signed` (or `ma` for the MAE carve-out).
Concrete security safeguards ("security requirements", "encryption", "information security
programme") route to `edgar-ex10-security-obligations`. Both come from the 275 signed services and
technology relationships with EVERY exhibit read whole, no keyword screen. Say every time:
model-read with NO EXPERT LABEL; the only check is a second reader of a different model on 60
exhibits (100% agreement on force majeure and each of its details, 95% on security obligations),
which is consistency, not accuracy; a clause in a schedule or policy that was not filed is counted
absent, so the figures lean low; agreements a public company filed as material.
`ledgar-force-majeure` is a different thing (a HEADED paragraph in any filed contract, a floor of
about 2%): never set it beside the 2022-onward figure as a trend. An exclusion from a service-level
calculation alone is not a force majeure clause here.

## NDA residuals

NDA residuals questions also have `edgar-nda-residuals` (143 deal NDAs, also model-read, also
unlabelled by ContractNLI).

## Deal NDAs and the pattern-read merger questions (`edgar-nda-*`, `edgar-ma-*`)

From the v0.26.0 release note, where these reading rules used to live: (1) `edgar-nda-*` (corpus
`edgar-nda-tender-2022`, `model-extracted`): 143 confidentiality agreements filed in tender offers
2022-2026, strata `mutual`, `one-way`, `filed-2022`, `filed-2025`. Eight ContractNLI hypotheses
(`edgar-nda-3`, `-8`, `-10`, `-11`, `-12`, `-13`, `-15`, `-18`), each at 90% or more agreement with
ContractNLI's annotators on 50 documents read blind; nine withheld. `edgar-nda-standstill`,
`edgar-nda-term-stated` and three period distributions (`-standstill-magnitude`,
`-employee-non-solicit-magnitude`, `-term-magnitude`, in months) have NO expert check: say
"quote-audited extraction" when quoting them. The population is public-company M&A, not ordinary
commercial NDAs: never offer these figures as market for a commercial NDA without saying so. (2)
`edgar-ma-tail-period`, `edgar-ma-specific-performance`, `edgar-ma-knowledge-definition`,
`edgar-ma-mae-taken-as-whole`: categorical, pattern-read over the 612 merger agreements, each at 95%
or more against MAUD.

## Boilerplate and general clauses (LEDGAR, a floor)

Boilerplate and general-clause questions ("is a severability clause standard", "how common is force
majeure", "do contracts usually have a jury waiver") route to `ledgar-*` positions. LEDGAR is
DECLARED prevalence — a FLOOR: it counts contracts that HEAD a paragraph with the provision, and
misses the same content under another heading (how much it misses is not measured: only 29 CUAD
contracts are also in LEDGAR — on those the heading missed 7 of 26 governing-law clauses and 12 of
17 liability caps, a descriptive read, not a rate). So: say "at least X% carry it under its own
heading"; a floor at or above 60% supports "standard"; a low floor supports NOTHING — never call a
provision uncommon on a LEDGAR figure, and use the script's FLOOR ONLY read as written. For a
commercial-contract question quote the `family-commercial` stratum, not `all` (the corpus mixes
employment, equity, credit and lease paper), and say that stratum is a commercial-leaning slice (24
of 30 on hand review). Concepts CUAD also labels (liability cap, assignment, change of control, …)
are deliberately absent from LEDGAR: use the `cuad-*` position.

## AI and operational terms in vendor paper (`vendor-*`)

AI and operational questions ("do vendors train on our data", "who owns the output", "is a super-cap
market", "is 72 hours market for breach notice", "is an SLA standard") route to the vendor corpus's
field set v2 — the only lens that has them. Three reading rules for those positions: (a) a COVERAGE
line means some records were never assessed for the field, so the n is not the whole corpus; (b)
`vendor-output-*`, `vendor-model-deprecation-notice` and `vendor-sla-credits-sole-remedy` are
CONDITIONAL (of AI providers / of vendors with an SLA), and so are the DPA terms (subprocessor
notice and objection, deletion at exit, audit right, audit reports: of vendors that offer a DPA,
read from the 86 to 90 DPAs that were read); (c) the corpus is not a balanced sample: 124 vendors,
of which 56 enterprise agreements, 44 self-serve and 24 prosumer terms, and 48 AI providers — say
which slice you are quoting, and check the `segment-*` and `ai-provider` strata (a stratum gates
INSUFFICIENT until it reaches n=30: `segment-enterprise`, `segment-self-serve` and `ai-provider`
report on most positions, `segment-prosumer` on none).

Data, feedback and usage questions ("who owns the data", "can the vendor use our usage data", "is a
feedback licence market", "are overage fees usual", "is an AUP standard", "can we get our data out
at exit") route to six positions read on 2027-01-01 from each vendor's MAIN TERMS ALONE:
`vendor-customer-data-ownership`, `vendor-usage-data-rights`, `vendor-feedback-licence`,
`vendor-overage-fees`, `vendor-acceptable-use-policy`, `vendor-data-export-at-exit` (and
`vendor-data-retrieval-magnitude`, the days allowed, which reports on no slice yet: 29 stated
periods, one short of the gate - answer by the named vendors). Three things to say with them: (a) a
matter the main terms leave to an order form, a pricing page or a DPA is `unclear` and outside the
n - for overage fees and usage data that is about one vendor in six, so the share is of terms that
speak to it; (b) the terms were fetched again that day, and the caveat says for how many vendors
that text is later than the one the rest of the record rests on; (c) export at exit in the main
terms is not the DPA's return-or-delete duty (`vendor-data-deletion-at-exit`): give both when the
question is about getting data back; (d) usage data rights failed its first check and passed a fresh one
after correction, and a licence over customer content as it is does not count there: for that, see
`vendor-customer-data-training`. Overage and export differ sharply by segment - quote the slice.

## The blocks printed beside a vendor figure: reference forms, signed agreements, vendors, SLA detail, drafting precedents

A REFERENCE FORMS block lists what the Common Paper and Bonterms standard forms do on the same
point: mention it as a committee default, never as a vendor, never as part of the percentage. A
SIGNED AGREEMENTS block lists executed contracts from public procurement records (Texas DIR with
AWS, Oracle and Cisco; NASPO master agreements signed by dozens of suppliers; New York OGS, Virginia
VITA, Sourcewell and Washington DES contracts) and from SEC-filed
exhibits (tagged "SEC-filed exhibit" with the filing year; figures the filer omitted show as `[***]`
and must be reported as omitted, never estimated; several are a decade old, so give the year): these
are negotiated OUTCOMES for named parties — quote them as "the State of Texas's contract with AWS
provides …" or "N of 56 suppliers signed this wording", never as a rate and never blended with the
percentage; where the line shows the same vendor's opening position, the pair is an
opening-versus-signed comparison for that vendor only. Where a NASPO line carries "State addenda
under this master", it means individual States added a liability cap in their own addendum although
the master has none: quote it as "at least N of the readable addenda add a cap, for example Vermont
at …" — a floor from a text screen, never "N% of States". A VENDORS block names the records behind a
vendor figure (which vendors' terms carry the provision, which do not, which are unclear), with
VENDOR LANGUAGE excerpts from the named vendors: use it to answer "which vendors?" and to show real
wording, always as that vendor's public opening paper on its harvest date, never as what the vendor
signs. On a gated stratum only a NAMED CASES line prints — anecdote, never counted into a share;
`--json` and the workbench carry the same named cases and nothing else for that stratum. The six
`vendor-sla-*` detail positions (uptime percentage, maximum credit, termination right, plan
coverage, firm or efforts obligation, remedy) are CONDITIONAL on a quantified SLA (47 vendors): on
`all` they report a distribution or share — give it with its FOCAL VALUES and the base rate (an SLA
is in 43% of the terms read, 47 of 109), and say it is each vendor's core-service SLA. The
enterprise slice (31 vendors) reports on all but the maximum credit; the other slices are gated and
answer by named cases: say "Datadog commits to 99.8%; AWS, Google Cloud and Microsoft to 99.99% on
multi-zone compute", name the SLA document, and give no typical or median figure for that slice. A
DRAFTING PRECEDENTS block gives attorney-rated clauses (ACORD) — offer them as drafting language
when the user is drafting; they say nothing about how common a clause is.
