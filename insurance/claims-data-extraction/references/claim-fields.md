# Claim fields

List them with `python3 scripts/claim_facts.py fields`. A field marked "qualifier" needs one: it says which coverage, whose estimate, or which payment the value belongs to. Anything else worth keeping can go in `other.<name>` as text.

## Core fields

Find these in every claim, or list them under `not_found`.

| Field | Type | Usually found in |
|---|---|---|
| `claim.number` | id | Loss notice, estimate cover sheet, letters, proof of loss |
| `policy.number` | id | Declarations page, loss notice, estimate cover sheet, proof of loss |
| `claim.date_of_loss` | date | Loss notice, estimate cover sheet, proof of loss, letters |
| `policy.period_start`, `policy.period_end` | date | Declarations page ("Policy Period") |
| `coverage.limit` (qualifier: the coverage as named) | money | Declarations page, one fact per coverage |
| `coverage.deductible` (qualifier: the peril, or "All Perils") | money or percent | Declarations page; endorsements can change it |
| `claim.type_of_loss` or `claim.cause_of_loss` | text | Loss notice, estimate cover sheet ("Type of Loss"), proof of loss, engineer reports |

## Other fields

| Field | Type | Qualifier | Usually found in |
|---|---|---|---|
| `claim.carrier` | text | | Letterheads, declarations page |
| `claim.date_reported` | date | | Loss notice ("Date Reported"). An estimate's "Date Received" is when the estimator got the assignment, not when the claim was reported |
| `claim.loss_description` | text | | Loss notice, proof of loss; quote it, don't summarize it |
| `claim.loss_location` | text | | Loss notice |
| `policy.form`, `policy.endorsement` | text | | Declarations page forms list, form footers |
| `policy.named_insured`, `policy.insured_location`, `policy.mortgagee` | text | | Declarations page |
| `party` | text | role (insured, field adjuster, desk adjuster, contractor, mitigation company, public adjuster, attorney, engineer) | Letters, estimates, invoices, reports |
| `inspection.date` | date | | Estimate cover sheet ("Date Inspected"), adjuster reports |
| `estimate.rcv`, `estimate.acv`, `estimate.depreciation`, `estimate.recoverable_depreciation`, `estimate.deductible`, `estimate.net_claim` | money | whose estimate, with the document ID | The estimate's summary page |
| `invoice.total`, `invoice.date` | money, date | vendor and invoice number | Invoices |
| `proof_of_loss.whole_loss`, `proof_of_loss.amount_claimed`, `proof_of_loss.date_signed` | money, date | | Proof of loss |
| `payment.amount`, `payment.date` | money, date | payee or coverage, and check number (the same on both) | Payment letters, checks, ledgers |
| `contents.amount_claimed` | money | | Contents inventory totals, proof of loss |
| `letter.date` | date | which letter | Letters |
| `deadline` | date | what is due, as stated | Letters ("please send ... by ..."), proofs of loss. Quote the sentence |
| `vehicle.vin`, `vehicle.description` | id, text | | Auto loss notices and estimates |
| `injury.reported` | text | | Only what the document states, only when the task needs it |

## Writing good facts

- One fact per value per document. The same date of loss in four documents is four facts.
- The quote is the shortest exact run of text on the page that contains the value, such as `Policy Number: HO-5521938`. Spreadsheet pages join cells with ` | `, so quote the row as it appears in the page text.
- Values keep their written form (`$385,000`, `10/14/2026`, `1% of Coverage A`). The script normalizes them.
- Form fields from fillable PDFs: use `"page": "form"` and quote `field name: value`.
- Never record a Social Security, card, or bank account number as a value.
