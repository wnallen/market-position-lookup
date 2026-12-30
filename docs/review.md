# Reviewing one contract against the index

`scripts/review_contract.py` reads one services or technology agreement, or one NDA, and
reports where it departs from the index. It is a report, not a redline.

[Back to the README](../README.md)

## Commands

```bash
R=scripts/review_contract.py
python3 $R prepare contract.docx --run /tmp/run      # .docx .pdf .txt .html -> text, and a brief per rubric (prompts/<key>.md)
# a model follows each brief: reads /tmp/run/docs/contract.txt under that rubric, writes /tmp/run/out/<key>.json
python3 $R status --run /tmp/run                     # what is read, what is stale, the next step
python3 $R review --run /tmp/run                     # quotes re-checked, then each answer beside its market figure
python3 $R review --run /tmp/run --md --brief        # for a narrow screen: off-market in full, the rest as counts
```

## How the reading works

- The reading uses the rubrics the index itself was read under.
- Each answer goes through the same quote check: a "present" whose quote is not in the text is
  compared with nothing.
- The first rubric says what the document is. Read it first: nothing is compared without it,
  and a document outside the lenses is refused on it alone.
- A services or technology agreement has seventeen rubrics:
  - the first five are the core review;
  - the next eleven are the later readings (payment, indemnity and acceptance, licence grants,
    renewal notice, force majeure and the rest), reported under their reading's name;
  - the last sets the contract beside vendors' published terms (opening paper, named as such
    on every finding).
- An NDA is read against deal NDAs where the reading finds a standstill, otherwise against
  NDAs at large, unless `--nda-lens` says which.

## When a term is called off-market

Only when the whole 95% interval is past a line:

- present, and under 25%;
- absent, and at or above 60%;
- a number outside p25 to p75.

Three limits on that:

- Terms on which the reader failed its calibration are shown but never flagged.
- Every "unusual to lack" is screened by keyword, because an absence has no quote behind it.
- A keyword-screened floor is printed as "at least X%" and never makes a term unusual to have.

## What the report holds

- Plain words, with the index's ids under `--ids`. Text and Markdown carry the same caveats.
- Each quote names the clause it sits in (and the page of a PDF). A .docx's automatic clause
  numbers, which Word keeps out of the text, are rebuilt from its numbering.
- What is unusual, and under WHOSE SIDE the terms that run one way (a cap that limits one
  party, indemnities one party alone gives, the vendor corpus's vendor-side and customer-side
  terms), listed by the party favoured. That is a curated reading and not a measurement.

## The run folder

- A run folder is for one text: a reading older than the text is reported as stale.
- The contract and its reading stay in the run folder.

For how hostile files are handled, see [`SECURITY.md`](../SECURITY.md).
