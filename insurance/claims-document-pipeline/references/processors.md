# What the pipeline does with each file

`run_pipeline.py` sends each file to a processor by its extension (and reads a file with no extension as a PDF when it starts with `%PDF`). Exact duplicates, found by SHA-256, are recorded once and point to the first copy.

## PDFs

| Step | How | Limit |
|---|---|---|
| Page text | pdfplumber, then pypdf, then the pdftotext program | Text order follows the page's layout; two-column pages can interleave |
| Scanned pages | A page with fewer than 40 characters of text is rendered at 300 dpi and read with Tesseract OCR | 60 OCR pages per run by default (`--max-ocr-pages`). Handwriting reads poorly |
| Page images | Pages read by OCR, or with no usable text, are saved to `pages/` at 110 dpi | Up to 25 per document |
| Weak OCR | A page whose mean word confidence is under 70 is listed for visual review | |
| Form fields | Filled-in fields from fillable PDFs go to `forms/<doc>.json` | Many claim forms keep their answers only here, not in the page text |
| Tables | Ruled tables (with drawn lines) go to `tables/` as CSV | Tables without lines are left in the page text |
| Class | Every page is classified; consecutive pages of one class form a part, so packets split | See `document-classes.md` |
| Sensitive numbers | Pages with a Social Security, card (checked with the Luhn test), or account number are flagged | Patterns, not certainty |
| Password | A PDF that needs a password is marked `locked` | Never opened |

## Estimates

Estimate PDFs are read like any PDF, then parsed into line items (see `estimates.md`). Parts of a packet classed as estimates are parsed on their own pages.

| File | How |
|---|---|
| `.esx` | Opened as a ZIP. Photos inside are copied to `attachments/<doc>/` and processed as images. The estimate member (`XACTDOC...`) is read only when it's plain or compressed XML; carrier-issued files are often locked, and those are marked `locked` |
| `.xml` | Parsed for any element with a description and a quantity. With no line items found, it's read as text |
| `.csv`, `.xlsx` | Read as spreadsheets; a sheet whose header names a description, a quantity, and estimate amounts is also parsed as estimate lines |

## Spreadsheets (.xlsx, .xlsm, .xls, .csv, .tsv)

| Step | How |
|---|---|
| Header | The row in the first 20 with the most text cells that name known columns |
| Kind | From the header: contents inventory, estimate lines, payment ledger, invoice lines, or other |
| Tables | Each sheet to `tables/<doc>-s<N>-<sheet>.csv` |
| Text | Each sheet becomes one page of text, cells joined with ` \| `, so it can be searched and quoted (first 400 rows) |
| Totals | Money and quantity columns are summed in code. A row starting with "Total" is compared with the rows above it |
| Checks | Blank required cells, repeated rows, formula cells with no saved value, and (for inventories) whether the cost is per item or per line |

Formula cells only have values if the file was last saved by a spreadsheet program. A file written by another program can have formulas with no saved results; those are reported and not used.

## Images (.jpg, .jpeg, .png, .tif, .tiff, .heic, .heif, .webp, .bmp, .gif)

| Step | How |
|---|---|
| EXIF | Date taken, camera, software, and GPS position |
| Orientation | Corrected from EXIF before anything else |
| Fingerprint | A 64-bit difference hash. Two photos within 6 bits look like the same shot, even resized or recompressed |
| Documents | With 40 or fewer images (or `--ocr-images yes`), each is OCR'd. Twenty-five words or more means it's probably a photo of a document, which is classified like a page |
| Before the loss | Photos with an EXIF date before the date of loss are listed |
| Contact sheets | 12 photos per sheet in `contact-sheets/`, labeled with the document ID, date, and file name |
| Photo log | `photo-log.csv`, one row per photo. Captions written in it are kept when the pipeline runs again |

HEIC photos need the pillow-heif package. Without it they're reported as unreadable; ask for JPEGs.

## Email, Word, text, HTML, and ZIP

| File | How |
|---|---|
| `.eml` | Headers (from, to, date, subject) and the body become the text. Attachments are saved to `attachments/<doc>/` and processed as their own documents, named `email.eml > attachment.pdf` |
| `.docx` | Paragraphs and table cells from the document XML |
| `.txt`, `.md`, `.html`, `.htm`, `.rtf`, `.json` | Read as text (HTML tags removed) |
| `.zip` | Unpacked into `attachments/<doc>/`, up to 500 files and 500 MB, and each file processed |

Outlook `.msg` files, old `.doc` files, and videos aren't processed. They're listed as not processed; ask for a PDF, a .docx, or an .eml instead.

## Settings

The thresholds sit at the top of `claimdocs.py` (`MIN_TEXT_CHARS`, `OCR_DPI`, `LOW_OCR_CONFIDENCE`, `REVIEW_CONFIDENCE`, `MAX_OCR_PAGES`) and `image_processor.py` (`NEAR_DUPLICATE_BITS`, `DOCUMENT_WORDS`, `OCR_IMAGES_AUTO_LIMIT`).
