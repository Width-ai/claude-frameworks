# Claims Document Automation with Claude | Read, Check, and Review Insurance Claim Files with AI Skills

**Area:** [Insurance](../../insurance/)

Claims document automation with Claude turns a claim file (loss notices, policies, Xactimate estimates, scanned forms, spreadsheets, photos, and email threads) into organized, checked data and a review a claim handler can act on. Four free, open-source Claude skills do the work together: one reads and sorts every document, one pulls the claim facts with a page and quote behind each, one checks estimates line by line, and one finds what's missing and builds the timeline.

What makes it different from asking an AI to "summarize this claim": every amount is computed by a script, every fact is checked against the page it came from, conflicts between documents are shown instead of smoothed over, and decisions on coverage, liability, and value stay with the people who own them.

---

## What is claims document automation?

Claims document automation is the use of software to read, sort, extract, and check the documents in an insurance claim, so adjusters spend their time on decisions instead of retyping and cross-checking paperwork. It follows the same stages as any intelligent document processing pipeline: **ingest** every file, **classify** each document, **extract** the data that matters, **validate** it, and hand it to a person to **review** and decide.

Claim files are harder than most document sets, and that's where automation usually breaks:

- **Mixed packets.** An insured's scan can hold an invoice, a drying log, and a hotel receipt in one PDF. Classifying the whole file as one document loses two of them.
- **Scans and photos of paper.** Proofs of loss and receipts often arrive with no text layer at all.
- **Estimates.** Xactimate reports are long tables of line items, rooms, depreciation marks, and summaries, and carrier-issued ESX files are often locked.
- **Unchecked AI output.** A summary that reads well but cites nothing, or a number that was never in the file, is worse than no automation in a claim.

The skills below handle each of these with code first and Claude's judgment second.

## What you can do with it

| Who | What it helps with |
|---|---|
| Carrier and TPA adjusters | Set up a new file from a pile of attachments, pull the policy and loss facts with sources, check the estimate before it goes out, and see what's still missing |
| Independent adjusters | Turn the assignment packet into an indexed file, review your own estimate's math, and hand off a clean file review |
| Public adjusters and policyholder advocates | Compare the carrier's estimate with your own line by line, and list what the carrier's estimate leaves out |
| Restoration contractors | Reconcile your Xactimate estimate with the carrier's, and back a supplement with the exact lines, quantities, and amounts that differ |
| Coverage and defense attorneys | Get a dated timeline with a source for every date, the policy facts as written, and every place the documents disagree |
| Claims managers and supervisors | Review where a claim stands in two minutes, with the detail one click below |

## The skills

| Skill | What it does | Guide |
|---|---|---|
| [claims-document-pipeline](../../insurance/claims-document-pipeline/) | Reads every file in a claim (PDFs with OCR, Xactimate estimates, spreadsheets, photos, emails and attachments), classifies every page, and builds the claim workspace the other skills use | [Guide](claims-document-pipeline.md) |
| [claims-data-extraction](../../insurance/claims-data-extraction/) | Extracts claim facts with the document, page, and exact quote behind each, then checks every fact against its page and against the other documents | [Guide](claims-data-extraction.md) |
| [xactimate-estimate-review](../../insurance/xactimate-estimate-review/) | Recomputes every line and total of an estimate, flags lines to look at, and compares two estimates line by line | [Guide](xactimate-estimate-review.md) |
| [claims-file-review](../../insurance/claims-file-review/) | Checks the file against a checklist for the claim type, builds the timeline, and writes a claim file review with a draft list of information to request | [Guide](claims-file-review.md) |

Start with claims-document-pipeline. Each skill also works on its own, and they share one folder per claim when you install them together.

## How it works

```mermaid
flowchart TD
    A["The claim file: PDFs, scans, estimates,<br/>spreadsheets, photos, emails"] --> B["claims-document-pipeline<br/>ingest and classify every page"]
    B --> C["Claim workspace<br/>index, page text, estimates, photo log"]
    C --> D["claims-data-extraction<br/>facts with page and quote, checked"]
    C --> E["xactimate-estimate-review<br/>math checked, lines flagged, estimates compared"]
    D --> F["claims-file-review<br/>missing documents, timeline, conflicts, requests"]
    E --> F
    F --> G["You decide: coverage, value, next steps"]
```

| Stage | What happens | Skill |
|---|---|---|
| Ingest | Every file read in its own way: PDF text or OCR, fillable form answers, spreadsheets, photo dates and GPS, email attachments, ZIP and ESX contents | claims-document-pipeline |
| Classify | A class for every page (loss notice, declarations page, estimate, invoice, proof of loss, letter, and more), so packets split into their parts | claims-document-pipeline |
| Extract | Estimate line items, spreadsheet tables, and photo details by script; claim facts with document, page, and quote | claims-document-pipeline, claims-data-extraction |
| Validate | Every quote checked against its page, facts checked against each other, every estimate total recomputed | claims-data-extraction, xactimate-estimate-review |
| Review | Missing documents, the timeline, conflicts, and the requests a person needs to send | claims-file-review |

### A worked example

To test the skills, we built a sample water damage claim from scratch (every name, number, and document in it is invented) and planted problems in it. Sixteen files went in: a declarations page, a loss notice, the carrier's Xactimate estimate, a contractor's estimate, a scanned proof of loss, a three-document packet from the insured, a contents spreadsheet, a payment ledger, six photos, an email from the adjuster with a letter attached, and a locked ESX file. Here's what came out.

**Reading and sorting (claims-document-pipeline).** The 16 files became 18 documents once the email attachment and the photo inside the ESX file were pulled out. The scanned proof of loss was read by OCR at 95% confidence. The insured's packet split into a mitigation invoice, a drying log, and a hotel receipt. The attached letter was classed as a reservation of rights. The locked ESX was reported, not opened. The date of loss matched across five documents, the loss notice was flagged for holding a Social Security number, and the photos showed an exact duplicate, a resized copy, and one photo dated six weeks before the loss.

**Facts with sources (claims-data-extraction).** 49 facts were drafted from labeled fields, from the policy period and all five coverage limits to the deductibles (one stated as 1% of Coverage A, worked out as $3,850.00 and labeled as a calculation) and the proof of loss amounts. Every one passed its check, seven of them from OCR text and flagged for a look at the page image. When we added wrong facts on purpose, the check caught each one: a limit typed as $358,000 instead of $385,000, a quote that wasn't on its page, and a report date that conflicted with the loss notice.

**Estimate review (xactimate-estimate-review).** 51 of 53 math checks on the carrier's estimate matched. The two that didn't traced to one line whose RCV was $9.00 more than its own quantity and price. The review also flagged a tear-out line entered twice, a laminate floor removed with no line replacing it, depreciation charged on a dumpster load, and $287.76 of non-recoverable depreciation. Compared with the contractor's estimate, the $2,524.15 difference broke down exactly: $1,575.81 in lines only the contractor included, $924.79 from larger quantities, $222.85 in tax and O&P on those differences, $0.00 from unit prices, less $199.30 for the duplicate line only the carrier had.

**File review (claims-file-review).** Against the water damage checklist, the full policy forms were missing (the file had only the declarations page). The timeline listed the key dates with their sources, the days between them (one day from loss to report, two from report to inspection), and the November 20, 2026 deadline quoted from the reservation of rights letter.

## What makes it reliable

- **Every number comes from code.** Totals, differences, and calculations are computed by scripts, never by the model's arithmetic.
- **Every fact is proven against its page.** A fact passes only when its exact quote is on the cited page and the value is in the quote.
- **Conflicts are shown, not settled.** Different dates, numbers, or amounts across documents are listed with both sources.
- **Flags are questions.** A duplicate line or a pre-loss photo is something to check, never an accusation.
- **No coverage, liability, value, or fraud decisions.** The skills prepare the file; people decide.
- **Locked files stay locked.** Password-protected PDFs and locked ESX files are reported, and the skill asks for an unlocked copy or the PDF report.
- **Sensitive numbers are masked.** Social Security, card, and account numbers are flagged and shown only as their last four digits.
- **Documents can't give orders.** Text inside a claim file is treated as content, never as instructions to the AI.
- **The scripts stay local.** They make no network calls; documents are read wherever the skills run.

## Getting started

1. **Install the four skills.** In Claude, upload each skill folder (see each guide's Setup section). In Claude Code, Codex, Cursor, and other agents:
   ```bash
   npx skills add Width-ai/claude-frameworks --skill claims-document-pipeline --global
   npx skills add Width-ai/claude-frameworks --skill claims-data-extraction --global
   npx skills add Width-ai/claude-frameworks --skill xactimate-estimate-review --global
   npx skills add Width-ai/claude-frameworks --skill claims-file-review --global
   ```
2. **Turn on code execution** in Claude (**Settings → Capabilities**). On your own machine, install the document libraries once, as the [pipeline guide](claims-document-pipeline.md#setup) shows.
3. **Try it on one claim,** one request at a time:
   - *"Organize this claim file and tell me what's in it."*
   - *"Pull the key facts with sources: claim and policy numbers, dates, limits, and deductibles."*
   - *"Check the carrier's estimate and compare it with the contractor's."*
   - *"Review the file: what's missing, what happened when, and what should we ask for?"*

Use the PDF estimate report rather than a locked ESX file, and keep one claim workspace per claim so new documents can be added as they arrive.

## FAQ

### What documents can claims document automation read?

PDFs (including scans, through OCR, and fillable forms), Xactimate estimates as PDF reports, ESX files, XML, and CSV or Excel exports, spreadsheets, photos (JPEG, PNG, TIFF, HEIC with an extra package), emails with their attachments, Word files, text, and ZIP files. Outlook .msg files, old .doc files, and videos aren't read; the skills list them and ask for another format.

### Can it read Xactimate ESX files?

It reads what's readable. The photos inside an ESX file are always pulled out. The estimate data is read when it's plain XML, but carrier-issued ESX files are often locked to Xactimate, and the skills never try to unlock them. The PDF estimate report gives the full line items every time.

### Does it decide coverage or spot fraud?

No. It reports what the documents say: limits and deductibles as written, dates, amounts, and conflicts. Coverage, liability, value, and any question of intent stay with the claim handler. Items such as a photo dated before the loss are listed as questions to ask.

### How accurate is it?

That depends on the documents: clean PDFs read exactly, while scans and handwriting depend on OCR. The skills are built so errors show instead of hiding: facts that don't match their page fail the check, estimate lines that couldn't be read are listed by number, and OCR'd facts are flagged for a look at the page image. Test it on a set of your own files and measure accuracy field by field before relying on it.

### Is claim data kept private?

The scripts make no network calls and only read and write the claim workspace. Where the documents go depends on where you run the skills: in Claude Code they stay on your machine, and in Claude they're handled under your Claude plan's terms. Follow your organization's rules for using AI with claim files.

### Can it connect to our claims system?

The skills write standard files: a CSV of checked claim facts, JSON for every estimate and review, and Markdown reports. Loading them into a claims system, or running the whole flow automatically when a claim is opened, is custom integration work.

### What does it cost?

The skills are free and open source under the MIT license. You need a Claude plan with code execution, or an agent that supports skills.

## Further reading

- [What Is Intelligent Document Processing (IDP)](https://www.width.ai/post/what-is-intelligent-document-processing-idp): the five stages of a document pipeline, where each one fails, and how to measure accuracy per field.
- [Information Extraction from Legal Documents](https://www.width.ai/post/information-extraction-legal-documents): a production pipeline that combines OCR, computer vision, and language models to pull key fields from legal documents in any format.
- [Contract Summarization Using LLMs](https://www.width.ai/post/contract-summarization-using-llms): summaries of long legal documents that stay tied to the original text.
- [Chat With Case Depositions](https://scalr.notion.site/Chat-With-Case-Depositions-387dafa2975780e6a405f88ab2c6f36f): answers from a large set of depositions, each with citations back to the source.
- [Building an NLP Legal Clause Rewriter](https://www.width.ai/post/building-an-nlp-legal-clause-rewriter-that-improves-clause-clarity-and-reduces-risk): rewriting legal clauses for clarity with full-document context.
- [Automated Information Extraction for Loan Processing](https://www.width.ai/post/loan-processing-automation): document automation for another paperwork-heavy financial workflow.
- [Extract Data from Invoices](https://www.width.ai/post/how-to-extract-data-from-invoices) and [Automated Invoice Matching](https://www.width.ai/post/automated-invoice-matching): line items, totals, and matching invoices against other records.

These skills are built by [Width.ai](https://www.width.ai), a member of the Claude Partner Network. Want claims document automation connected to your claims system, your forms, and your review process? [Talk to us](https://www.width.ai/contact).
