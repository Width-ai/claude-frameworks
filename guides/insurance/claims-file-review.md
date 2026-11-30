# Claims File Review | Review an Insurance Claim File, Find Missing Documents, and Build a Timeline with Claude

**Skill folder:** [`insurance/claims-file-review/`](../../insurance/claims-file-review/)

Ask Claude to *"review this claim file and tell me what's missing"*. Claude checks the file against a checklist for the type of claim, builds a dated timeline from the documents, reads the key documents, and writes a claim file review: a short summary, a snapshot of the claim with sources, what's in the file and what isn't, the timeline, estimate problems, conflicts, and a draft list of information to request.

Every statement in the review cites a document and page, or says it isn't in the file. The review pulls in the other claims skills' results when they're present: checked facts from claims-data-extraction and math problems from xactimate-estimate-review. It doesn't decide coverage, liability, value, or fraud; it gives the claim handler what they need to decide.

---

## What it's used for

- **Supervisor and file reviews.** A two-minute summary of where a claim stands, with the detail underneath.
- **Handoffs.** Everything a new adjuster or a defense attorney needs to pick up the claim.
- **Missing documents.** What's commonly requested for this type of claim and isn't in the file yet.
- **Timelines.** Key dates with sources and the days between them (loss to report, report to inspection, proof of loss to payment).
- **Requests for information.** A draft list of what to ask for and from whom, or a draft letter.

## At a glance

| | |
|---|---|
| **Area** | [Insurance](../../insurance/) |
| **Works in** | Claude (web and desktop apps), Claude Code, the Claude API, and other agents that support Agent Skills |
| **Use it by** | Asking in plain English, such as *"build a timeline for this claim"*, or naming the skill |
| **You provide** | The claim documents or a claim workspace, and the type of claim (or let Claude read it from the file) |
| **You get** | `claim-file-review.md`, `file-check.md`, and `timeline.md`, with a summary and the request list in the chat |
| **Tools it uses** | Code execution |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Your request"] --> B["Claim workspace, with facts and estimate reviews when present"]
    B --> C["check_file.py<br/>checklist for the claim type, and everything that needs attention"]
    B --> D["build_timeline.py<br/>key dates from checked facts, and every date mentioned"]
    C --> E["Claude reads the key documents"]
    D --> E
    E --> F["claim-file-review.md<br/>summary, snapshot, documents, timeline, estimates, conflicts"]
    F --> G["Draft information requests"]
```

### Step 1: Check the file

`check_file.py` compares the file with the documents commonly requested for the claim type:

| Type | Adds to the base list |
|---|---|
| Property (all) | Loss notice, declarations page, full policy, photos, estimate; proof of loss, payments, and letters if applicable |
| Water | Mitigation invoice, drying logs; plumber's invoice, contents inventory, living expense receipts if applicable |
| Fire | Fire department report, contents inventory; cause and origin report and living expense receipts if applicable |
| Wind and hail | Roof measurements; weather report and engineer report if applicable |
| Theft | Police report, contents inventory, proof of ownership |
| Auto damage, auto injury, general liability | Their own lists: repair estimates and valuations; crash reports, medical records and bills; notices, statements, and demand letters |

It then gathers everything that needs attention across the workspace: unreadable files, conflicts, estimate math problems, photo questions, spreadsheet gaps, duplicates, and sensitive numbers.

### Step 2: Build the timeline

Key dates come from checked facts, each with its source. Every other date mentioned in the documents is listed with the line it's on, as leads for Claude to read. The days between key dates are computed.

### Step 3: Read and write

Claude reads the key documents and anything flagged, then writes the review: summary, claim snapshot, documents, timeline, estimates, conflicts and open questions, information to request, and what the review doesn't decide.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The rules, the five steps, and the output format | Every time the skill runs |
| `references/checklists.md` | The claim types, how documents are matched, adding items, and reading the attention list | When checking the file |
| `references/review-template.md` | The review's structure, and the draft letter format | When writing |
| `scripts/check_file.py` | The checklists and the attention list | Step 1 |
| `scripts/build_timeline.py` | The timeline | Step 2 |
| `scripts/claimdocs.py` | The shared claims toolkit, for building a basic workspace, showing pages, and searching | When there's no workspace, and while reading |

---

## Setup

Plan on about 5 minutes.

### 1. Install the skill

**Claude (web and desktop apps):** Download this repo (**Code → Download ZIP**), unzip it, and zip the `insurance/claims-file-review` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**.

**Claude Code:** Copy the `claims-file-review` folder into `~/.claude/skills/` for all your projects, or into `.claude/skills/` in one project.

**Skills CLI (Claude Code, Codex, Cursor, and other agents):**

```bash
npx skills add Width-ai/claude-frameworks --skill claims-file-review --global
```

See [Installing a skill](../../README.md#installing-a-skill) for the Claude API and more options.

### 2. Install the other claims skills (recommended)

The review is fullest with the whole set: [claims-document-pipeline](claims-document-pipeline.md) builds the workspace (OCR, estimates, photos, spreadsheets), [claims-data-extraction](claims-data-extraction.md) supplies checked facts for the snapshot and timeline, and [xactimate-estimate-review](xactimate-estimate-review.md) supplies the estimate checks. On its own, the skill builds a basic workspace: PDFs (with OCR), emails, Word, text, ZIP files, and spreadsheets are read and photos are listed, but estimates aren't parsed and photo dates aren't checked.

### 3. Add a line to your AGENTS.md (optional)

If your project has an AGENTS.md or CLAUDE.md, add this line so your agent follows the rule even before the skill loads:

```markdown
- Write claim file reviews with the claims-file-review skill: cite a document and page for every statement, and leave coverage, liability, and value decisions to the claim handler.
```

### 4. Test it

1. Start a new chat, attach a small claim file (loss notice, declarations page, estimate, a few photos), and send: *"Review this water damage claim file: what's missing, what happened when, and what should we ask for?"*
2. Claude checks the file, builds the timeline, reads the documents, and writes the review. Allow a few minutes.
3. Check the review: every statement has a source, and the missing documents and requests match what you'd expect.

### 5. Make it yours

- **Your checklists:** edit `CHECKLISTS` in `scripts/check_file.py` to match your carrier's or your firm's file requirements, or add items per claim with `--require`.
- **Your review format:** change `references/review-template.md` to the sections your supervisors expect.
- **Your timeline window:** `--from` and `--to` on `build_timeline.py` limit which dates are listed.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Review this claim file"* | The full review, with the file check and timeline beside it |
| *"What's missing from this file?"* | The checklist for the claim type, with what's found and what isn't |
| *"Build a timeline for this claim"* | Key dates with sources, the days between them, and every other date mentioned |
| *"Get me ready for the supervisor review on the Rivera claim"* | The summary, the open problems, and the next steps |
| *"Draft a request for the documents we still need"* | The request list, and a draft letter or email if you ask |
| *"This is going to a new adjuster, write the handoff"* | The review written as a handoff: where things stand and what's next |

Tips for better results:

- Say the claim type if the file is unusual (a water claim with a theft component, for example); Claude can run more than one checklist.
- Run claims-data-extraction first when you want a timeline of checked dates rather than mentions.
- Confirm unclear document classes first: a misclassified document reads as missing.
- Tell Claude who the review is for. A supervisor review, a handoff, and a litigation summary emphasize different things.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | The skill is turned off in **Customize → Skills**, or the request doesn't match its description. Name it directly: *"Use the claims-file-review skill to ..."* |
| A document you have shows as missing | Its class is wrong, or it didn't match the item's text pattern. Relabel it with claims-document-pipeline, or add the item with `--require` |
| The timeline has only mentions | No checked facts yet. Run claims-data-extraction, then rebuild the timeline |
| The timeline lists irrelevant dates | Mentions include print dates and policy dates; Claude picks the events that matter. Narrow the window with `--from` and `--to` |
| The checklist doesn't fit your claims | The lists are common requests, not rules. Edit `CHECKLISTS` or use `--require` |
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
