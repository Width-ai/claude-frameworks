# Xactimate Estimate Review | Check, Audit, and Compare Insurance Estimates with Claude

**Skill folder:** [`insurance/xactimate-estimate-review/`](../../insurance/xactimate-estimate-review/)

Ask Claude to *"check the math on this Xactimate estimate"* or *"compare the carrier's estimate with our contractor's"*. Claude parses the estimate into line items, recomputes every line, room total, and coverage summary in code, and flags the lines worth a second look. With two estimates, it matches them line by line and splits the difference into its parts, down to the cent.

Nothing is eyeballed. The script recomputes quantity times unit price plus tax and O&P on every line, rebuilds every total, and checks the summary from line item total to net claim. The flags are questions, such as a removal with no replacement or depreciation on labor, worded for a claim handler to check, never as accusations. Xactimate is a trademark of Verisk Analytics; this skill isn't affiliated with Verisk and reads the estimate reports Xactimate produces.

---

## What it's used for

- **Checking an estimate before it goes out.** Math that doesn't add up, possible duplicates, and missing replacements, caught before the insured or the contractor sees them.
- **Reviewing an estimate you received.** A contractor's, a public adjuster's, or a carrier's estimate, explained line by line with what to question.
- **Supplements.** What one estimate includes that the other doesn't, what differs in quantity, and what differs in price.
- **Explaining depreciation and O&P.** Recoverable and non-recoverable depreciation totals, depreciation on labor-type lines, and overhead and profit rates.

## At a glance

| | |
|---|---|
| **Area** | [Insurance](../../insurance/) |
| **Works in** | Claude (web and desktop apps), Claude Code, the Claude API, and other agents that support Agent Skills |
| **Use it by** | Asking in plain English, such as *"what's different between these two estimates?"*, or naming the skill |
| **You provide** | An Xactimate PDF estimate report (best), or a readable ESX, XML, CSV, or Excel export; a second estimate to compare |
| **You get** | A review in the chat, review and comparison reports in Markdown, and a CSV of every compared line |
| **Tools it uses** | Code execution, with pdfplumber or pypdf for PDFs |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Estimate file, or a claim workspace"] --> B["estimate_parser.py<br/>line items, rooms, totals, summaries"]
    B --> C{"Every line read?"}
    C -- "No" --> D["Claude reads the missing lines on the page"]
    C -- "Yes" --> E["review_estimate.py<br/>every total recomputed, lines flagged"]
    D --> E
    E --> F{"Second estimate?"}
    F -- "Yes" --> G["compare_estimates.py<br/>lines matched, difference split into parts"]
    F -- "No" --> H["Claude looks into each flag"]
    G --> H
    H --> I["Review: bottom line, math, lines to look at, comparison"]
```

### Step 1: Parse the estimate

The parser reads the column header on each page (standard, with O&P, remove and replace, or with age and condition columns), then every numbered line: description, quantity and unit, unit price, tax, O&P, RCV, depreciation, and ACV. It tells recoverable depreciation `( )` from non-recoverable `< >`, and reads room totals, line item totals, every coverage summary, and the recaps. Lines it couldn't read are listed by page, so nothing silently drops out.

### Step 2: Check the math

| Check | Example of what it catches |
|---|---|
| Each line's RCV and ACV | A line whose RCV is $9.00 more than its own quantity and price give |
| Each room's totals | A room total that doesn't add up to its lines |
| Line item totals | The estimate total against every line |
| Each coverage summary | Line item total plus taxes and O&P to RCV, RCV to ACV, ACV less deductible to net claim, net claim plus recoverable depreciation |
| The recap by category | Trade totals against the lines |

### Step 3: Flag lines to look at

Possible duplicates, removals with no replacement in the same room, depreciation on lines that look like labor or services, non-recoverable depreciation, unmarked depreciation, zero amounts, lines whose columns were matched by position, missing O&P, and the O&P rates.

### Step 4: Compare two estimates

Lines are matched by room and description (exact, then close, then the same item in another room, noted). The difference is split into lines only in one estimate, quantity differences, unit price differences, and tax and O&P, and the parts add up to the total difference exactly. A by-room table shows where it sits.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The rules, the five steps, and the output format | Every time the skill runs |
| `references/estimate-format.md` | Xactimate layouts, units, depreciation marks, the estimate math, and the parser's limits | When parsing |
| `references/review-checks.md` | What each math check and flag means, what to look at, and the checks that need a person | When looking into flags |
| `references/report-template.md` | The review's structure and tone | When writing the review |
| `scripts/estimate_parser.py` | The estimate parser | Step 1 |
| `scripts/review_estimate.py` | The math checks and flags | Step 2 |
| `scripts/compare_estimates.py` | The line-by-line comparison | Step 3 |
| `scripts/claimdocs.py` | The shared claims toolkit, for reading PDFs and claim workspaces | Used by the other scripts |

---

## Setup

Plan on about 5 minutes.

### 1. Install the skill

**Claude (web and desktop apps):** Download this repo (**Code → Download ZIP**), unzip it, and zip the `insurance/xactimate-estimate-review` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**.

**Claude Code:** Copy the `xactimate-estimate-review` folder into `~/.claude/skills/` for all your projects, or into `.claude/skills/` in one project. On your own machine, `pip install pdfplumber pypdf` once.

**Skills CLI (Claude Code, Codex, Cursor, and other agents):**

```bash
npx skills add Width-ai/claude-frameworks --skill xactimate-estimate-review --global
```

See [Installing a skill](../../README.md#installing-a-skill) for the Claude API and more options.

### 2. Get the estimate in a readable form

Ask for the PDF estimate report. Carrier-issued ESX files are often locked so they open only in Xactimate; the skill reports a locked file and never tries to unlock it. Scanned estimates work through OCR (with [claims-document-pipeline](claims-document-pipeline.md)), but check their totals against the page.

### 3. Add a line to your AGENTS.md (optional)

If your project has an AGENTS.md or CLAUDE.md, add this line so your agent follows the rule even before the skill loads:

```markdown
- Review estimates with the xactimate-estimate-review skill: every amount from its scripts, flags worded as questions, and no unit prices judged from memory.
```

### 4. Test it

1. Start a new chat, attach an Xactimate PDF estimate, and send: *"Check the math on this estimate and tell me what to look at."*
2. Claude parses the estimate, runs the review, reads the flagged lines on the page, and writes the review. Allow a couple of minutes.
3. Check the review: it says whether every line was read, how many math checks match, and lists each flag with line numbers.

### 5. Make it yours

- **Labor-type lines:** change `LABOR_LIKE` in `scripts/review_estimate.py` to match how your state and your policies treat labor depreciation.
- **Tolerances:** `TOTAL_TOLERANCE` and `line_tolerance` in the same file set how close totals must be.
- **Matching:** `FUZZY_MATCH` in `scripts/compare_estimates.py` sets how close two descriptions must be to pair them.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Check the math on this Xactimate estimate"* | The parse check, every math mismatch with amounts, and the totals by room |
| *"What should I question in this contractor's estimate?"* | The flags, with line numbers and what to check for each |
| *"Compare the carrier estimate with our contractor's"* | The difference split into parts, by room, and line by line |
| *"What's in the contractor's estimate that the carrier left out?"* | The lines only in the contractor's estimate, with their RCV |
| *"How much of the depreciation is non-recoverable?"* | Recoverable and non-recoverable totals, with the lines in angle brackets |
| *"Draft a supplement request from the comparison"* | The items and quantity differences in a neutral list, for you to edit and send |

Tips for better results:

- Put the baseline estimate first when comparing (usually the carrier's), so "only in B" means what the other estimate adds.
- Share the photos and the scope notes if you have them; the flags are easier to resolve with them.
- If two estimates use different price lists (see the cover sheet), expect unit price differences on every line.
- Ask for the PDF report rather than a summary page; the review needs the line items.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | The skill is turned off in **Customize → Skills**, or the request doesn't match its description. Name it directly: *"Use the xactimate-estimate-review skill to ..."* |
| "No line items found" | The PDF is a scan with no text layer, or only the summary pages were sent. Run claims-document-pipeline for OCR, or send the full report |
| Missing line numbers in the parse check | Those lines don't follow the column layout. Claude reads them on the page and says so in the review |
| Every line's math is off by a few cents | Rounded unit prices. The checks allow for it; differences under the tolerance pass |
| The comparison pairs the wrong lines | Descriptions differ a lot between the two estimates. Check the pairs "matched with a note"; raise `FUZZY_MATCH` to be stricter |
| An ESX file can't be read | It's locked. Ask for the PDF estimate report or an XML export |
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
