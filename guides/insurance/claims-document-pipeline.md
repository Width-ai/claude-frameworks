# Claims Document Pipeline | Organize and Read Insurance Claim Files, Xactimate Estimates, and Photos with Claude

**Skill folder:** [`insurance/claims-document-pipeline/`](../../insurance/claims-document-pipeline/)

Ask Claude to *"organize this claim file and tell me what's in it"* and attach the documents. Claude runs the pipeline over every file: PDFs (with OCR for scanned pages), Xactimate estimates, spreadsheets, photos, emails and their attachments, Word files, and ZIP files. You get a claim workspace with an index of every document, the text of every page, parsed estimates, photo details, and a short list of what needs a person's eyes.

The scripts do the reading, so nothing is guessed. Every page gets a document class, which splits a packet of mixed documents (an invoice, a drying log, and a hotel receipt in one scan) into its parts. Locked files are reported and never unlocked, and pages with Social Security or account numbers are flagged so they stay masked.

---

## What it's used for

- **Setting up a new claim file.** Turn a pile of attachments into a numbered, classified index you can work from.
- **Reading Xactimate estimates.** Get every line item, room total, and summary out of an Xactimate PDF report, and the photos out of an ESX file.
- **Handling scanned and mixed documents.** OCR for scans, form answers from fillable PDFs, and packets split page by page.
- **Sorting photos.** Dates, GPS positions, duplicates, photos dated before the loss, and contact sheets for captioning.
- **Preparing for the other claims skills.** Extraction, estimate review, and file review all read the same workspace.

## At a glance

| | |
|---|---|
| **Area** | [Insurance](../../insurance/) |
| **Works in** | Claude (web and desktop apps), Claude Code, the Claude API, and other agents that support Agent Skills |
| **Use it by** | Asking in plain English, such as *"index these claim documents"*, or naming the skill |
| **You provide** | The claim documents: a folder, files, or a ZIP |
| **You get** | A claim workspace: index, page text, tables, parsed estimates, photo log and contact sheets, and a summary in the chat |
| **Tools it uses** | Code execution, with pdfplumber or pypdf, Tesseract OCR, pypdfium2, Pillow, and openpyxl when they're installed |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Your claim documents"] --> B["Check which tools are installed"]
    B --> C["run_pipeline.py: one processor per file type"]
    C --> D["PDFs: text, OCR, form fields, tables, class for every page"]
    C --> E["Estimates: Xactimate PDF, ESX, XML, CSV and Excel"]
    C --> F["Spreadsheets, photos, emails and attachments, Word, ZIP"]
    D --> G["Claim workspace and index"]
    E --> G
    F --> G
    G --> H["Claude resolves what needs a look and captions the photos"]
    H --> I["Summary and next steps"]
```

### Step 1: Check the tools

Claude checks which libraries are installed. With all of them, every file type is read. Without OCR, scanned pages are saved as images for Claude to read by eye.

### Step 2: Run the pipeline

`run_pipeline.py` sends each file to its processor:

| File | What comes out |
|---|---|
| PDFs | Text of every page, OCR for scanned pages (with a confidence score), filled-in form fields, ruled tables, and a document class for every page |
| Xactimate PDF reports | Line items with quantity, unit price, tax, O&P, RCV, depreciation (recoverable or not), and ACV; room totals; coverage summaries; recaps |
| ESX files | The photos inside, and the estimate when it isn't locked. Locked files are reported, never unlocked |
| Spreadsheets | Each sheet as a clean table, its kind (contents inventory, payment ledger, estimate lines), totals computed in code, and gaps such as blank prices or repeated rows |
| Photos | EXIF date, camera, and GPS; exact and near-duplicate photos; photos dated before the loss; OCR for photos of documents |
| Emails, Word, ZIP | Text, with attachments and ZIP contents processed as their own documents |

Running it again after new documents arrive keeps the IDs and the classes already confirmed.

### Step 3: Read the index

`index.md` lists every document with its ID, class, and pages, then the packets it split, what needs a look, duplicates, sensitive pages, every date of loss found (with sources), the estimates, the spreadsheets, and the photos.

### Step 4: Resolve what needs a look

Claude confirms unclear classes by reading the page and records each decision, reads scanned pages with weak OCR from their images, and says exactly what to ask for when a file is locked or unreadable.

### Step 5: Caption the photos

Claude looks at the contact sheets (12 photos each) and fills in a caption, room, and visible damage for each photo in `photo-log.csv`, describing only what's visible.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The rules, the six steps, and the output format | Every time the skill runs |
| `references/processors.md` | What each processor does with each file type, and its limits | When running the pipeline |
| `references/workspace-format.md` | The workspace layout, the manifest fields, and the page text and estimate formats | When it needs a detail of the format |
| `references/document-classes.md` | The document classes, how packets are split, and how to confirm a class | When confirming classes |
| `references/estimates.md` | Xactimate layouts, depreciation marks, the estimate math, ESX files, and the parser's limits | When an estimate has parse warnings |
| `scripts/run_pipeline.py` | The pipeline | Step 2 |
| `scripts/claimdocs.py` | The shared toolkit: PDF reading, OCR, classification, the workspace, and the check, show, find, and relabel commands | Steps 1 and 4 |
| `scripts/estimate_parser.py` | The estimate parser | When re-parsing an estimate |
| `scripts/image_processor.py` | Photo details, duplicates, contact sheets, and the photo log | Step 5 |
| `scripts/spreadsheet_processor.py` | Spreadsheet reading and checks | When a spreadsheet needs a closer look |

---

## Setup

Plan on about 10 minutes.

### 1. Install the skill

**Claude (web and desktop apps):** Download this repo (**Code → Download ZIP**), unzip it, and zip the `insurance/claims-document-pipeline` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**, because the skill runs Python scripts.

**Claude Code:** Copy the `claims-document-pipeline` folder into `~/.claude/skills/` for all your projects, or into `.claude/skills/` in one project.

**Skills CLI (Claude Code, Codex, Cursor, and other agents):**

```bash
npx skills add Width-ai/claude-frameworks --skill claims-document-pipeline --global
```

See [Installing a skill](../../README.md#installing-a-skill) for the Claude API and more options.

### 2. Install the document libraries (Claude Code and your own machine)

Claude's code execution environment usually has the PDF and image libraries already. On your own machine, install them once:

```bash
pip install pdfplumber pypdf pypdfium2 pillow openpyxl pytesseract
brew install tesseract        # macOS; on Ubuntu: sudo apt install tesseract-ocr
```

Ask Claude to *"check the claims pipeline tools"* to see what's installed. Without Tesseract, scanned pages are saved as images and Claude reads them by eye, which is slower.

### 3. Add a line to your AGENTS.md (optional)

If your project has an AGENTS.md or CLAUDE.md, add this line so your agent follows the rule even before the skill loads:

```markdown
- Process claim documents with the claims-document-pipeline skill into claim-workspace/; never unlock protected files, and mask Social Security and account numbers in everything you write.
```

### 4. Test it

1. Start a new chat, attach three or four claim documents (a declarations page, an estimate PDF, a photo or two), and send: *"Organize these claim documents and tell me what's in the file."*
2. Claude checks the tools, runs the pipeline, and reports the documents, the date of loss, and anything that needs attention. Allow a minute or two, longer for scanned files.
3. Check that every file you attached appears in the summary, and that the estimate shows its line count and RCV.

### 5. Make it yours

- **Your carriers' forms:** add a carrier's form titles to `DOC_CLASSES` in `scripts/claimdocs.py` (a title with a weight of 6 classifies reliably).
- **Large scanned files:** raise the OCR page limit with `--max-ocr-pages`, or `MAX_OCR_PAGES` in `scripts/claimdocs.py`.
- **Photo checks:** change `NEAR_DUPLICATE_BITS` and the OCR settings at the top of `scripts/image_processor.py`.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Organize this claim file and tell me what's in it"* | The workspace and a summary of every document |
| *"What's in this Xactimate estimate?"* | The parsed line items, room totals, and summary, with any lines it couldn't read |
| *"Split this scanned packet into its documents"* | The packet's parts by page, with classes to confirm |
| *"Go through the photos and log what each one shows"* | Captions, rooms, and visible damage in the photo log, plus duplicates and date questions |
| *"New documents came in for the Rivera claim, add them"* | The new files processed, with the existing IDs kept |
| *"Can you read this ESX file?"* | The photos inside, and the estimate if it isn't locked; otherwise what to ask for instead |

Tips for better results:

- Send the PDF estimate report along with any ESX file. Carrier-issued ESX files are often locked.
- Give the date of loss if you know it, so photos dated before it are flagged correctly.
- Keep one workspace per claim, and add new documents to the same folder so the IDs stay stable.
- Ask Claude to confirm unclear classes before you rely on a missing-documents check.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | The skill is turned off in **Customize → Skills**, or the request doesn't match its description. Name it directly: *"Use the claims-document-pipeline skill to ..."* |
| Scanned pages have no text | Tesseract isn't installed. Install it, or let Claude read the page images in `pages/` |
| A PDF is marked locked | It needs a password. Ask the sender for an unlocked copy; the skill never removes passwords |
| An ESX file is marked locked | The estimate inside is locked to Xactimate. Ask for the PDF estimate report or an XML export |
| An estimate shows missing line numbers | Those lines didn't match the column layout (often OCR noise). Claude reads them on the page |
| A packet is split in the wrong place | Ask Claude to relabel the pages; the split is rebuilt and kept on reruns |
| HEIC photos are unreadable | Install pillow-heif, or ask for JPEGs |
| Spreadsheet totals are missing | Formula cells were never saved by a spreadsheet program. Open and save the file in Excel, or ask for a version with values |
| Scripts don't run in Claude | Code execution is off. Turn it on in **Settings → Capabilities** |

---

## Further reading from Width.ai

- [What Is Intelligent Document Processing (IDP)](https://www.width.ai/post/what-is-intelligent-document-processing-idp): the five stages of a document pipeline (ingest, classify, extract, validate, integrate), where each one fails, and how to measure accuracy per field.
- [Information Extraction from Legal Documents](https://www.width.ai/post/information-extraction-legal-documents): a production pipeline that combines OCR, computer vision, and language models to pull key fields from legal documents in any format.
- [Contract Summarization Using LLMs](https://www.width.ai/post/contract-summarization-using-llms): extractive and abstractive summaries of long legal documents that stay tied to the original text.
- [Chat With Case Depositions](https://scalr.notion.site/Chat-With-Case-Depositions-387dafa2975780e6a405f88ab2c6f36f): answers from a large set of depositions, each with citations back to the source.
- [Building an NLP Legal Clause Rewriter](https://www.width.ai/post/building-an-nlp-legal-clause-rewriter-that-improves-clause-clarity-and-reduces-risk): a case study on rewriting legal clauses for clarity with full-document context.
- [Automated Information Extraction for Loan Processing](https://www.width.ai/post/loan-processing-automation): document automation for another paperwork-heavy financial workflow.
- [Extract Data from Invoices](https://www.width.ai/post/how-to-extract-data-from-invoices) and [Automated Invoice Matching](https://www.width.ai/post/automated-invoice-matching): extracting line items and totals, and matching invoices against other records.

Need claims automation built around your own process and systems? [Talk to Width.ai](https://www.width.ai/contact).
