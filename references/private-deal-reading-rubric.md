# Reading rubric: private-target purchase agreements

Fixed 2026-12-06, before any blind reading. Used to check `scripts/private_deal_reader.py`
(a pattern reader) against an independent reading of the same agreements.

Read the whole agreement, not a search of it. Answer from the agreement's own operative
terms: what this deal provides, not what a definition mentions in passing (a definition of
the target's "Indebtedness" that lists "earn-outs" owed on the target's past acquisitions
says nothing about this deal). Schedules and exhibits that are filed with it count; ones
that are only referred to do not.

For every `true`, give a verbatim quote of at most 40 words, copied exactly from the text.

| Field | Question | Values |
|---|---|---|
| `earn_out` | Is any part of the consideration payable after closing only if the acquired business or assets meet a performance target or a stated event occurs (earn-out, milestone payment, contingent consideration)? A fixed deferred payment is not one. | true / false |
| `escrow_or_holdback` | Is any part of the consideration placed in escrow, or held back by the buyer, at closing, for any purpose (indemnity, price adjustment, other)? A deposit paid before closing is not one. | true / false |
| `indemnity_escrow` | Is an escrow or holdback available to satisfy the buyer's indemnification claims (alone or among other uses)? | true / false |
| `rw_insurance` | Does the agreement provide for, or refer to, a representations and warranties insurance policy obtained by the buyer for this deal? | true / false |
| `working_capital_adjustment` | Is the purchase price adjusted by reference to the working capital of the acquired business (at or after closing)? | true / false |
| `seller_non_compete` | Does the seller, or its owners, covenant in this agreement not to compete with the acquired business after closing? A non-solicit alone is not one; a non-compete contained only in a separate agreement that is not filed with it is not one. | true / false |
| `indemnity_basket` | Is the seller's indemnity for breaches of representations subject to an aggregate minimum (deductible, threshold or tipping basket) before the buyer can recover? A per-claim minimum alone is not one. | true / false |
| `indemnity_cap` | Is the seller's indemnity for breaches of its general representations subject to a monetary ceiling (a stated amount, a share of the price, the escrow, or the retention under an insurance policy)? | true / false |
| `survival` | Do the seller's general (non-fundamental) representations survive closing? `none`: they do not survive, or expire at closing. `period`: they survive for a stated time; give `survival_months`. `other`: they survive without a stated time, or until a statute of limitations. `unclear`: cannot tell. | none / period / other / unclear |
| `survival_months` | The general survival period in months, when `survival` is `period`. | integer or null |
| `doc_type` | What the document is: `equity-purchase`, `asset-purchase`, or `other` (say what). | text |

Answer `false` when the agreement has no seller indemnity at all for the basket and cap
questions.
