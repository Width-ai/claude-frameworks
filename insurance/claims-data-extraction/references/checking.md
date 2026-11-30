# Reading the check

`python3 scripts/claim_facts.py check` checks each fact on its own, then checks the passing facts (verified, verified_ocr, and check) against each other.

## How a single fact is checked

1. The field exists and has a qualifier when it needs one.
2. The value parses as its type: a date, an amount, a percentage, an ID, or text.
3. The quote is on the cited page. Text is compared in lowercase with punctuation and spacing ignored, so `$1,000` and `$ 1,000` match. If there's no exact match, a fuzzy match of 0.85 or better gives the status `check`.
4. The value is in the quote: the same date, the same amount to the cent, the same percentage, the same ID characters, or the same words.

## Cross-checks

| Check | Reported when |
|---|---|
| Conflicting values | A single-value field (such as the date of loss or the policy number), or a qualified field with the same qualifier (such as Coverage A's limit), has different values in different documents |
| Policy period | The date of loss is inside or outside the policy period |
| Dates in order | Report, inspection, proof of loss, invoice, and payment dates come before or after the date of loss, with the number of days |
| Estimate math | For each estimate: RCV - depreciation = ACV, and ACV - deductible = net claim |
| Percentage deductibles | A deductible stated as a percentage, figured on the dwelling limit, as a calculation to confirm against the policy wording |
| Deductible applied | An estimate applies a dollar deductible that isn't one of the deductibles on the declarations page |
| Over the limit | An estimate's RCV is more than the dwelling limit |
| Proof of loss | The whole loss and the amount claimed, and the difference between them |
| Payments | How many payments, and their total |

These are checks on what the documents say, not conclusions. A date of loss outside the policy period may be a typo on one document; a different deductible may be correct under an endorsement. Report them with their sources and let the claim handler decide.

## Core fields

`missing_core` in the results lists core fields with no passing fact. For each one, search the documents (`python3 scripts/claimdocs.py find`). If it isn't there, add it to `not_found` in `claim-data.json` and check again, so the report says it was searched for.
