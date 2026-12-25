# The workbench page

`SKILL.md` Step 2e sends you here when the user wants to know what the page holds or how to
find something in it. Moved from `SKILL.md` unchanged (v0.32.0).

Finding one's way: the top bar holds five sections named for what the user came to do
(Overview, Provisions, Counterparties, Signed deals, Sources), the ask-bar and the deal sheet. The
ask-bar is the one search: as the user types it lists provisions (each with its gated figure),
issues, vendors, signed agreements, sources and the filers of the agreements read, names a known gap, and can send every match to the map;
empty, it lists what was opened last. The Overview is an atlas: one card per issue, each dot
one provision in its own source placed by prevalence (nothing averaged), filtered by deal
type, followed by the pairs of sources that read the same concept and land in different
bands. Provisions is the map beside a reading pane: filter by deal type and by question (is
it there, how much, which form), group by issue or by source (inside an issue, still one
source at a time), fold groups, and add any row to the deal sheet with its "+". A provision
page gives the figure first, with what qualifies it directly beneath, then the same point in
other sources on one scale in separate rows, then slices, named cases and language. Keys:
`/` search, `J`/`K` next and previous provision, `A` add to the sheet, `S` switch sides, `G`
map, `D` deal sheet, `H` overview, `?` the list. On a phone the map has its own address and
a page replaces it. The page's name is the way home: it clears the deal type, the question
and the filter.

Beyond the map and the reading pane the page has these working views, all navigation over the
same gated payload (`data/workbench.yaml` lays them out; none adds a figure):

- **Sources** — every set of documents the index reads, grouped by deal type: how many
  documents, how they were read (expert labels, a model reader, a rule), what it answers and
  how many of its figures the gate lets through. A source's page adds what it measures, each
  slice with its definition grouped by what it cuts on (deal, paper, period, how found), its
  limits, and "Looked for, and withheld": the questions the source tried and does not publish
  because the reader failed its check. A missing figure is then visibly withheld, not overlooked.
- **The documents behind a figure** — on a provision whose list rebuilds the published count
  exactly (150 of the presence positions over 1,816 agreements): the documents that have the
  term, each with the quoted wording and a link to the filing, the documents that lack it,
  those taking the opposite position, and those read but not counted; a filter by filer,
  date or wording, and a CSV download. A list that does not reconcile to the count is not
  shipped, and neither is one for a figure the gate withholds. Quotes are brief excerpts cut
  at 420 characters; a quote or title that names a person is left out. The page
  names the filer; the other party is not listed, but a title or the quoted wording can name
  it, as the public filing does. Sources without per-document readings in the repository
  (CUAD, MAUD, ContractNLI, LEDGAR, the vendor terms) have no such list: the vendor terms
  keep their "Named vendors" block.
- **A document's page** — one agreement read for the index: filer, date, governing law, the
  link to the public record, and every provision it was read for, as found (with the quote),
  not found, or not counted, each beside the market figure. It is what one agreement says,
  never a review of it.
- **Reading a figure** — the slice menu names each slice in words, groups them by what they
  cut on once there are more than six, and prints the chosen slice's definition; "By slice"
  is grouped the same way. "Read before citing" opens with the check in numbers: how the
  reader did against expert labels or a second reader, and what a ceiling or cap covers.
- **Issues** — a reading list per issue (liability, term and renewal, data and AI, MAE, ...):
  every position that bears on it, source by source. An issue is not a concept grouping: its
  positions are never averaged or compared as estimates (that join is `concepts.yaml`).
- **Counterparties** — a table of the vendors (terms against the customer by leverage, terms
  already on the customer's side, whether a signed deal is on file, when the terms were read;
  sortable, filterable); a page per vendor; two to four vendors' paper side by side beside the
  market figure, optionally only where they differ; and "Build a deal sheet from this paper",
  which opens a deal named for the vendor holding every term its paper puts against the
  customer, each on the side the customer would take. The counts are of terms in one paper,
  never a score.
- **Signed deals** — a grid of the executed contracts against their fields, one field
  group at a time, with filters; a page per agreement (facts, notable terms, departures, each
  field with its signed wording and the same vendor's opening position); a side-by-side
  comparison of two to four agreements, optionally only where they differ; and "What moved in
  signing", the `moves` view: each recorded difference between a signed agreement and the same
  vendor's opening paper, point by point, with the signed wording. Cases, never counted: the
  page shows no tally of them.
- **Ladder** — on a magnitude, the focal values ordered from the user's best to worst once
  they say which direction favours them, each labelled reach, ordinary or concession. The
  zones are the same placement `check` makes; only the direction is the user's. The focal
  values are also ticks on the distribution's axis.
- **Issues list** — paste a list, one issue per line, as a provision's name or as a sentence
  ("Vendor may suspend service without notice"); each line goes through the ask-bar's
  search and known-gap check. A figure in the line ("90 days", "99.5%", "net 30") takes it to the
  magnitude that measures the point, as ours or theirs ("we want" marks ours; a line opening
  with the other side marks theirs; each row can be switched). "Your seat" (customer or
  supplier) starts each row as proposing or resisting from `data/party-direction.yaml` and
  `data/vendor-view.yaml`: a curated reading of who ordinarily asks for the term, never a
  measurement, and each row has its own switch. A line holding several points is split. A line that names a provision or an alias is ticked; a looser
  match is shown unticked; each source that measures the point is offered as a choice, the
  user's deal type first. The ticked ones go to a deal sheet. A match points at a provision to read; it is not a
  reading of the user's clause (that is `review_contract.py`).
- **Deal sheet** — several named deals; per issue, our number and theirs each placed against
  the market, and free-text notes; export as a formatted table for Word or as Markdown (the browser's own print still lays the
  sheet out for paper).
Every figure shows its corpus's vintage beside it, and a corpus whose documents stop four or
more years back is marked "Dated" (computed in the page at viewing time).
