# Checklists

`check_file.py` compares the file with a list of documents commonly requested for the claim type. "Core" items are requested on most claims of that type; "if applicable" items depend on the facts (an advance payment, a displaced household, a police response). None of this is a rule: the policy, the carrier's claim guidelines, and the state decide what's required, so say "not in the file", not "the insured failed to provide".

## Claim types

| Type | Use for |
|---|---|
| `property` | Any property claim, when no narrower type fits |
| `property-water` | Plumbing leaks, appliance failures, water backup, and other water damage |
| `property-fire` | Fire and smoke damage |
| `property-wind-hail` | Wind, hail, and storm damage, mostly roofs and exteriors |
| `property-theft` | Theft and burglary |
| `auto-physical-damage` | Damage to a vehicle, including total losses |
| `auto-injury` | Bodily injury from an auto accident |
| `general-liability` | Injury or damage claims made against a business or person |

Every property type includes the property base list: loss notice, declarations page, the full policy forms and endorsements, photos, a repair estimate, and (if applicable) a proof of loss, payment records, and letters. Run `python3 scripts/check_file.py types` for each type's full list.

## How an item is matched

An item lists the document classes that satisfy it, sometimes with a subtype (`incident_report:fire_report`) or a text pattern the document must contain (a "Mitigation invoice" is an invoice whose text mentions mitigation, extraction, drying, or equipment). Parts of a packet count, and are shown with their pages (`D004 p1`). A document whose class is wrong won't match, so confirm classes first (claims-document-pipeline's relabel).

## Adding items

For one run, add items with `--require "Label=class[,class...][:text pattern]"`, such as `--require "Roofer's invoice=invoice:roof"` or `--require "Engineer report=expert_report"`. Added items are core. To change a list for good, edit `CHECKLISTS` in `check_file.py`.

## Reading the attention list

| Group | What to do |
|---|---|
| Couldn't be read | Ask for an unlocked copy, the PDF estimate report, or a supported format |
| Conflicts | Put each in the review with both sources; a document may settle it |
| Estimate checks | Summarize math problems and flags; the estimate review explains them |
| Extracted facts | Facts that failed their check, and core facts with none |
| Classes to confirm, pages to look at | Resolve them before relying on the checklist |
| Photos | Photos dated before the loss and look-alike photos are questions, not findings |
| Spreadsheets | Repeated rows, blank amounts, and totals that need confirming |
| Duplicates, sensitive numbers | Note duplicates; mask sensitive numbers in everything you write |
