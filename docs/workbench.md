# The workbench

`workbench/market-workbench.html` is the whole index as one offline page. Open it in a
browser. This page covers what it does, what it keeps, and how to check a copy.
[`references/workbench-guide.md`](../references/workbench-guide.md) describes each view in
detail.

[Back to the README](../README.md)

## What is on the page

- **Search.** One search box finds provisions, issues, vendors, signed agreements, sources and
  the filers of the agreements read.
- **Sources.** Every set of documents, with what it measures and what it looked for and
  withheld.
- **Documents behind a figure.** Where a figure's document list rebuilds the published count
  (150 positions, 1,816 agreements), the provision page shows the documents behind it, each
  quoted and linked to its filing. Each document has a page of everything read from it.
- **Overview.** Maps every issue (each dot one provision in its own source) and lists where
  two sources disagree.
- **A provision page.** The figure with its interval first, what qualifies it directly
  beneath, then a leverage call, a line you can say across the table (framing words only, no
  figures), the same point in other sources side by side, a box to test a specific number,
  and verbatim market language. Each figure shows how old its documents are.
- **Counterparties.** A sortable table of the vendors with a page for each, up to four
  vendors' paper side by side, and a button that turns one vendor's paper into a deal sheet.
- **Signed deals.** A grid of the executed agreements, a page for each, a side-by-side
  comparison of up to four, and every recorded difference between a signed agreement and the
  same vendor's opening paper. The grid also carries the GSA-approved agreements and UK
  contracts, tagged by source and filterable. A vendor's page lists them with the liability
  row of each of its G-Cloud order forms.
- **Quotes.** A quoted clause copies with its source. An SEC-filed exemplar names its filer
  and filing date and links to the exhibit on sec.gov.

## Differences between signed and opening paper

Each difference says why it differs:

- the vendor's own paper reads differently for that buyer (the only kind worth citing); or
- it is NOT A CONCESSION: the federal rule that binds every supplier, the buyer's or
  framework's own paper, or a customer protection missing from a thin file with no quote
  behind it.

A State's signed term is marked STATE'S LAW where the text recorded for it names the State's
own law, with the phrase found. Each G-Cloud order form's stated cap is printed.

The same cases are on the command line:

- `vendor NAME` prints a vendor's public-buyer cases term by term (also for a vendor the index
  does not hold);
- `moves` lists them under each term;
- the `show` commands of `vendor_gsa.py`, `vendor_uk.py` and `vendor_uk_orderforms.py` print
  the cases themselves.

## Issues list

Paste an issues list to match it to the index in one pass.

- A line may be a provision's name or a sentence from your notes ("Vendor may suspend service
  without notice").
- A line may carry its own number or formulation ("Auto-renewal / 90 days notice", "Governing
  law: New York"), which goes to the provision that measures it as ours or theirs.
- Say whether you are the customer or the supplier and each term starts as proposed or
  resisted accordingly. That is a curated reading in `data/party-direction.yaml`, changeable
  row by row.
- A misspelling is put right and shown.
- A line the index cannot answer (a known gap, or no match) goes on the sheet in your words
  with no figure beside it.

## Deal sheet

- Sorts issues into strong ground, contested, uphill and no empirical support, with your
  number, theirs and your notes on each.
- Sheets are kept as named deals and saved as a Word file or as Markdown. The title, date,
  the caveats to read before citing, and the disclaimer travel with it.
- A sheet built from a vendor's paper is named for that vendor.
- Deleting a deal, clearing a sheet or removing an issue can be undone for a few seconds.

## What the page keeps, and who can read it

- The page makes no network requests (its content security policy forbids them) and the deal
  sheet never leaves the browser. It runs one script, its own, named in its policy by SHA-256.
- It keeps the deal sheets, the last eight pages opened and the display choices. A link in
  the footer forgets the pages.
- All of it is kept unencrypted in that browser's local storage until it is erased. Anyone who
  uses that browser profile can read it. So can other HTML files opened from disk in the same
  profile or, where the page is hosted, every other page at the same address (scheme, host
  and port).
- So host it only where nothing you do not trust is served beside it.
- On a shared computer erase it when you finish: delete a deal on the sheet, press "Erase
  everything kept here" beside the sheet or in the footer, or clear the browser's site data.

[`SECURITY.md`](../SECURITY.md) has the full statement.

## Checking a copy

A copy of the page that came by email or a shared drive may not be the one published here,
and a rewritten copy could read what a genuine one kept in the same browser.

1. Each release publishes the page's SHA-256 in `workbench/market-workbench.html.sha256`.
   Take the checksum from this repository, not from whoever sent the file.
2. Put it beside the copy.
3. Check it:

   | System | Command |
   |---|---|
   | Linux | `sha256sum -c market-workbench.html.sha256` |
   | macOS | `shasum -a 256 -c market-workbench.html.sha256` |
   | Windows | `Get-FileHash market-workbench.html`, then compare by eye |

A page you built from your own index has no published checksum.

## How the page is built

`scripts/build_workbench.py` generates the page from the same payload builder as
`query --json`, so the insufficiency gate is applied before the data reaches the page.
`--check` verifies the shipped page still matches the index, and that the checksum file is
the page's.
