# Claims Data Extraction | Extract Claim Facts with Page Citations from Insurance Documents with Claude

**Skill folder:** [`insurance/claims-data-extraction/`](../../insurance/claims-data-extraction/)

Ask Claude to *"pull the key facts from this claim file, with sources"*. Claude drafts facts from the labeled fields in the documents (Policy Number, Date of Loss, coverage limits, deductibles, estimate totals), reads the documents to add the rest, and runs a script that checks every fact against its page. You get a table of claim facts where every value has a document, a page, and an exact quote, plus every place the documents disagree.

The check is what makes it reliable. A fact passes only when its quote is really on the cited page and the value is really in the quote. Then the facts are checked against each other: one date of loss across documents, the loss inside the policy period, dates in a sensible order, and estimate amounts that add up. Conflicts are shown with both sources instead of being quietly settled.

---

## What it's used for

- **Claim intake and setup.** Claim and policy numbers, dates, coverages, deductibles, and parties, ready to key into a claims system, with a CSV export.
- **Coverage facts at a glance.** Every limit and deductible as the declarations page states it, including percentage deductibles worked out against the dwelling limit (labeled as a calculation).
- **Finding disagreements.** Different dates of loss, policy numbers, or amounts across documents, each with its source.
- **Citations for a report or letter.** Every fact can be traced to a page, so a claim summary or a letter can cite it.

## At a glance

| | |
|---|---|
| **Area** | [Insurance](../../insurance/) |
| **Works in** | Claude (web and desktop apps), Claude Code, the Claude API, and other agents that support Agent Skills |
| **Use it by** | Asking in plain English, such as *"what are the limits and deductibles on this claim?"*, or naming the skill |
| **You provide** | The claim documents, or a claim workspace from claims-document-pipeline |
| **You get** | A facts table in the chat, plus `claim-data.json`, `claim-data.checked.json`, `claim-data.csv`, and `extraction-report.md` |
| **Tools it uses** | Code execution |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Your request"] --> B["Claim workspace: from claims-document-pipeline,<br/>or a basic one built by the skill"]
    B --> C["claim_facts.py draft<br/>labeled values with document, page, and quote"]
    C --> D["Claude reviews the drafts and adds<br/>cause of loss, parties, payments, deadlines"]
    D --> E["claim_facts.py check<br/>quotes, values, conflicts, dates, amounts"]
    E --> F{"Every fact passes?"}
    F -- "No" --> D
    F -- "Yes" --> G["Facts table, conflicts, and what's not in the file"]
```

### Step 1: Draft facts from labeled fields

The script finds values next to familiar labels ("Policy Number:", "Date of Loss:", "Policy Period:", coverage lines on the declarations page, "Amount Claimed:", "Amount Due") and the summary page of each parsed estimate. Each draft fact already has its document, page, and quote.

### Step 2: Review and complete

Claude reads the key documents, deletes wrong drafts, sets qualifiers (which coverage a limit is for, whose estimate a total comes from), and adds what labels miss: the cause and description of loss in the document's words, parties and their roles, inspection and letter dates, payments, and deadlines stated in letters.

### Step 3: Check every fact

| Check | What it catches |
|---|---|
| The quote is on the cited page | A wrong page, or a quote that was paraphrased instead of copied |
| The value is in the quote | A typo in the value, such as $358,000 for $385,000 |
| One value per field across documents | Two dates of loss, two policy numbers, two limits for the same coverage |
| Date of loss inside the policy period | Losses outside the period, or a typo on one document |
| Dates in order | A report, inspection, or payment dated before the loss |
| Estimate math | RCV minus depreciation not equal to ACV, or ACV minus deductible not equal to the net claim |
| Deductibles | A percentage deductible's dollar amount, and an estimate that applies a deductible not on the declarations page |

Facts from OCR pages pass as "verified_ocr", and Claude confirms their digits on the page image.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The rules, the four steps, and the output format | Every time the skill runs |
| `references/claim-fields.md` | Every field, where it's usually found, and how to write a good fact | When reviewing and adding facts |
| `references/checking.md` | How each fact is checked, and what each cross-check means | When reading the check results |
| `scripts/claim_facts.py` | The draft and check commands | Steps 1 and 3 |
| `scripts/claimdocs.py` | The shared claims toolkit, for building a basic workspace, showing pages, and searching | When there's no workspace, and while reading |

---

## Setup

Plan on about 5 minutes.

### 1. Install the skill

**Claude (web and desktop apps):** Download this repo (**Code → Download ZIP**), unzip it, and zip the `insurance/claims-data-extraction` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**.

**Claude Code:** Copy the `claims-data-extraction` folder into `~/.claude/skills/` for all your projects, or into `.claude/skills/` in one project.

**Skills CLI (Claude Code, Codex, Cursor, and other agents):**

```bash
npx skills add Width-ai/claude-frameworks --skill claims-data-extraction --global
```

See [Installing a skill](../../README.md#installing-a-skill) for the Claude API and more options.

### 2. Install claims-document-pipeline too (recommended)

This skill works from a claim workspace. With [claims-document-pipeline](claims-document-pipeline.md) installed, the workspace includes OCR for scans, parsed estimates, spreadsheets, and photos. Without it, the skill builds a basic workspace on its own: PDFs (with OCR), emails, Word, text, ZIP files, and spreadsheets are read and photos are listed, but estimates aren't parsed.

### 3. Add a line to your AGENTS.md (optional)

If your project has an AGENTS.md or CLAUDE.md, add this line so your agent follows the rule even before the skill loads:

```markdown
- Extract claim facts with the claims-data-extraction skill: every fact needs a document, page, and exact quote that passes claim_facts.py check, and conflicts are reported, not resolved.
```

### 4. Test it

1. Start a new chat, attach a declarations page and a loss notice (or point to a claim workspace), and send: *"Pull the claim number, policy number, date of loss, policy period, limits, and deductibles, with sources."*
2. Claude drafts the facts, reads the documents, checks every fact, and fixes any that fail. Allow a few minutes.
3. Check the table: each fact has a document and page, and the report lists anything that conflicts or wasn't found.

### 5. Make it yours

- **Your fields:** add fields to `FIELDS` in `scripts/claim_facts.py`, or use `other.<name>` for one-off facts.
- **Your labels:** add your carrier's labels to `DRAFT_PATTERNS` in the same file so drafts find them.
- **Your core list:** change `CORE` to the facts every claim must have in your process.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Pull the key facts from this claim file, with sources"* | The core facts table, coverages, amounts, conflicts, and what's not in the file |
| *"What are the limits and deductibles?"* | Coverages and deductibles as the declarations page states them, each with its page |
| *"Do the documents agree on the date of loss?"* | Every date of loss in the file with its source, and any conflict |
| *"Give me the claim data as a CSV for our system"* | `claim-data.csv` with every checked fact |
| *"What does each estimate say the net claim is?"* | Each estimate's RCV, depreciation, ACV, deductible, and net claim, with the math checked |
| *"List every deadline in the letters"* | Deadlines as written, with the sentence they're in |

Tips for better results:

- Run claims-document-pipeline first on scanned files, so OCR text exists to check against.
- Say whose estimate is whose (carrier, contractor, public adjuster) if the cover sheets don't make it clear.
- When the report says a fact came from OCR, take a quick look at the page image: digits are what OCR gets wrong.
- Keep the facts file with the claim. Run the check again after new documents arrive, and new conflicts show up.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | The skill is turned off in **Customize → Skills**, or the request doesn't match its description. Name it directly: *"Use the claims-data-extraction skill to ..."* |
| "No claim workspace" | Run claims-document-pipeline first, or let the skill build a basic workspace |
| Many facts fail with quote_not_found | The quotes were paraphrased, or the page numbers are off. Quotes must be copied from the page text |
| Facts from a scanned page fail | The page has no text yet. Run the pipeline with OCR, or read the page image and cite it |
| A deductible shows as a percentage only | That's what the declarations page says. The report adds the dollar amount as a calculation for you to confirm against the policy |
| The date of loss conflicts across documents | The documents disagree. The report shows each date with its source; the claim handler decides |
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
