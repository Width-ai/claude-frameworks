# Document classes

Every page and every document gets one of these classes. The class comes from weighted text signals (and a few file-name hints), scored in `claimdocs.py` under `DOC_CLASSES`. A confidence under 0.5, or no class at all, puts the document in "Needs a look".

| Class | What belongs in it | Subtypes |
|---|---|---|
| `fnol` | First notice of loss, loss notices, notices of occurrence, claim intake forms | |
| `declarations_page` | The declarations (dec) page: named insured, policy period, coverages, limits, deductibles, forms list | |
| `policy_form` | Policy forms and endorsements: the policy wording itself | `endorsement` |
| `proof_of_loss` | Sworn statement in proof of loss, and other proof of loss forms | |
| `estimate` | Repair or replacement estimates and bids, from the carrier, a contractor, or a public adjuster | `xactimate`, `xactimate_esx`, `estimate_xml`, `vehicle_estimate` |
| `invoice` | Invoices and bills for work done | `mitigation_invoice` |
| `mitigation_records` | Drying logs, moisture readings and maps, equipment logs | |
| `receipt` | Receipts for purchases, lodging, meals, and repairs | |
| `contents_inventory` | Lists of damaged, lost, or stolen personal property | |
| `photo` | Photos (set for image files) | |
| `photo_report` | Photo sheets and reports with numbered, captioned photos | |
| `incident_report` | Police, fire, crash, and incident reports | `police_report`, `fire_report` |
| `medical` | Medical records and bills | `medical_bill` |
| `expert_report` | Engineer, cause and origin, and other expert reports | |
| `coverage_letter` | Reservation of rights, denial, and coverage position letters | `reservation_of_rights`, `denial` |
| `payment_record` | Payment letters, checks, and payment ledgers | |
| `statement` | Recorded statements, examinations under oath, and transcripts | `examination_under_oath` |
| `valuation_report` | Total loss and market valuation reports | |
| `appraisal` | Appraisal demands and appraisal awards | |
| `correspondence` | Letters and emails that fit no other class | |
| `spreadsheet` | A spreadsheet of no recognized kind | |
| `packet` | A PDF holding several documents; its `segments` give each part | |
| `unknown` | Not enough signals to say | |

## Confirming a class

1. Read the first page or two: `python3 scripts/claimdocs.py show --workspace claim-workspace --doc D007 --pages 1-2`.
2. Pick the class that matches what the document is, not what it mentions. A letter asking for a proof of loss is `correspondence` (or `coverage_letter` if it takes a coverage position), not `proof_of_loss`.
3. Record it: `python3 scripts/claimdocs.py relabel --workspace claim-workspace --doc D007 --class correspondence --note "letter requesting proof of loss"`. Add `--subtype reservation_of_rights` when one applies.

## Packets

A packet is a PDF holding several documents, such as everything an insured sent in one scan. The pipeline classifies every page and starts a new part when a page clearly belongs to a different class (score 4 or more and confidence 0.5 or more). Pages with weak signals stay with the part before them.

When a split is wrong, relabel the pages that are wrong: `python3 scripts/claimdocs.py relabel --workspace claim-workspace --doc D004 --pages 3-4 --class receipt`. The parts are rebuilt from the page classes, and the document becomes a single class again if every page ends up the same.

## Changing the rules

Signals are regular expressions with weights in `DOC_CLASSES` in `claimdocs.py`. A carrier's own forms often have a unique title line; adding that title with a weight of 6 or more classifies them reliably. Edit the canonical copy in claims-document-pipeline, since the other claims skills carry copies of `claimdocs.py`.
