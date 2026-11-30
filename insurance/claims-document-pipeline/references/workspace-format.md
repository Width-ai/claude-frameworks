# Claim workspace format

The claims skills share one folder per claim: the claim workspace. claims-document-pipeline creates it, and the other claims skills read it and add their own files. Paths are relative to the workspace.

## Layout

| Path | Written by | What it holds |
|---|---|---|
| `manifest.json` | pipeline | One record per document, plus the date of loss found and the photo findings |
| `index.md` | pipeline | The readable index |
| `text/<doc>.md` | pipeline | The text of every page, after a marker line for each page |
| `forms/<doc>.json` | pipeline | Filled-in form fields from fillable PDFs |
| `tables/<doc>-*.csv` | pipeline | Ruled tables from PDFs, and every spreadsheet sheet |
| `estimates/<doc>.json`, `estimates/<doc>-lines.csv` | pipeline | Parsed estimates |
| `pages/<doc>-p<NNN>.png` | pipeline | Images of pages read by OCR or with no text |
| `contact-sheets/sheet-NN.jpg` | pipeline | Photos, 12 per sheet |
| `photo-log.csv` | pipeline, then review | One row per photo; `caption`, `room`, and `damage_shown` are filled in by review |
| `attachments/<doc>/` | pipeline | Email attachments, ZIP contents, and photos from ESX files |
| `claim-data.json` | claims-data-extraction | Facts with sources |
| `claim-data.checked.json`, `claim-data.csv`, `extraction-report.md` | claims-data-extraction | The check results |
| `estimate-review/` | xactimate-estimate-review | Estimate reviews and comparisons |
| `file-check.json`, `file-check.md`, `timeline.csv`, `timeline.md`, `claim-file-review.md` | claims-file-review | The file review |

## Document IDs

`D001`, `D002`, and so on, in sorted path order. Email attachments and files inside ZIP or ESX files get the next free ID, and their record names the parent. An unchanged file keeps its ID when the pipeline runs again.

## manifest.json

Top level: `schema`, `created`, `updated`, `inputs`, `tools` (what was installed), `documents`, `loss_date` (`date`, `source` given or found, and `found`: every date of loss with its sources), `photo_findings`, and `notes`.

Each document record:

| Field | Meaning |
|---|---|
| `doc_id`, `name`, `source` | ID, display name (path in the claim folder), and full path |
| `sha256`, `bytes`, `ext` | Fingerprint, size, extension |
| `kind` | pdf, image, spreadsheet, email, word, html, text, archive, estimate_file, or other |
| `status` | ok, duplicate, locked, unreadable, error, not_processed, or skipped |
| `parent`, `duplicate_of` | The document this came out of, or the identical file it repeats |
| `pages` | Page count (sheets for spreadsheets, 1 for images and text files) |
| `class`, `subtype`, `class_confidence` | Document class (`packet` when it holds several), subtype, and confidence from 0 to 1 |
| `class_source`, `review_note` | `rules`, or `reviewed` once confirmed with relabel; the note given then |
| `class_alternatives` | The top classes by score, for deciding unclear ones |
| `segments` | For packets: `pages`, `class`, `subtype`, and `confidence` of each part |
| `needs_review` | The class needs a person to confirm it |
| `text_path`, `ocr_pages`, `visual_review_pages`, `page_images`, `ocr_skipped_pages` | Page text, pages read by OCR, pages to look at, saved page images, pages past the OCR limit |
| `form_fields`, `form_field_count`, `tables` | Paths to form fields and tables |
| `estimates` | Paths to parsed estimates |
| `sheets` | For spreadsheets: each sheet's name, kind, header, rows, totals, blank cells, repeated rows, total rows, and notes |
| `image` | For images: `taken`, `taken_date`, `camera`, `latitude`, `longitude`, `width`, `height`, `dhash`, and when found `document_like`, `looks_like`, `before_loss`, `sheet` |
| `sensitive_pages` | Pages with a Social Security, card, or account number |
| `summary`, `warnings` | One-line description and anything to know |

## Page text

```
# D004: Documents from insured.pdf

<!-- page 1 | text-layer -->
INVOICE
...

<!-- page 2 | ocr conf=91 -->
DRYING LOG
...
```

The method after the page number is `text-layer`, `ocr` (with the mean word confidence, 0 to 100), `sheet` (one page per spreadsheet sheet, cells joined with ` | `), `email`, `word`, `html`, or `text`. Quote from these files when citing a page: the quote checker in claims-data-extraction compares quotes with this text.

## Estimate JSON

| Field | Meaning |
|---|---|
| `format` | xactimate_pdf, pdf, esx, xml, csv, xlsx, or spreadsheet |
| `header` | Cover sheet fields found: insured, claim_number, policy_number, type_of_loss, date_of_loss, price_list, estimator, and others |
| `columns` | The line item columns from the header row |
| `lines` | One per line item: `num`, `page`, `room`, `description`, `notes`, `qty`, `unit`, `unit_price` (or `remove` and `replace`), `tax`, `op`, `rcv`, `age_life`, `condition`, `dep_pct`, `deprec`, `deprec_type` (recoverable, non-recoverable, or unmarked), `acv`, `column_fit` |
| `room_totals`, `line_item_totals`, `other_totals` | Totals lines as printed |
| `summaries` | Each "Summary for ..." block: `coverage`, `page`, `values` (line_item_total, material_sales_tax, overhead, profit, rcv, depreciation, acv, deductible, net_claim, recoverable_depreciation, net_if_recovered, and others), and `raw` label and amount pairs |
| `recap_by_category`, `recap_by_room` | Recap rows: name, amount, percent |
| `missing_line_numbers`, `unparsed_lines`, `warnings` | What the parser couldn't read |
| `locked`, `members`, `photos` | For ESX files |

## claim-data.json

Written by claims-data-extraction:

```json
{
  "facts": [
    {"field": "policy.number", "value": "HO-5521938", "doc": "D003", "page": 1,
     "quote": "Policy Number: HO-5521938"},
    {"field": "coverage.limit", "qualifier": "Coverage A - Dwelling", "value": "$385,000",
     "doc": "D003", "page": 1, "quote": "Coverage A - Dwelling ................ $385,000"}
  ],
  "not_found": ["claim.date_reported"]
}
```

`page` is a page number, or `"form"` for a value in a form field (quote it as `field name: value`).
