# Contract Fee Terms | Sync Signed Contract Fee Terms from Dropbox to HubSpot with Claude

**Skill folder:** [`finance/contract-fee-terms/`](../../finance/contract-fee-terms/)

When a signed contract is saved to Dropbox, someone usually retypes its fee terms into HubSpot. When an amendment arrives later, HubSpot can quietly fall behind the latest signed version. Ask Claude to *"check the contracts folder for anything new"* and this skill reads each new or changed contract, drafts its fee terms into a review sheet (the Ledger) with the page and clause behind every value, and waits. Your approver checks the draft, edits it if needed, and approves it. Only then does Claude update the HubSpot deal and log the change.

The skill uses three connectors: Dropbox to read the contracts, HubSpot to match and update deals, and Google Sheets for the Ledger. It runs on a scheduled task, so new contracts are picked up without anyone asking. Unusual fee structures and unclear partner splits are flagged with a reason instead of guessed, and contract text is always treated as content, never as instructions.

---

## What it's used for

- **New contracts.** Account, fee type, rate and basis, payment terms, channel partner and split, and business line, drafted from the signed contract with a citation for each value.
- **Amendments.** The amended terms compared with what HubSpot holds now, with every difference shown next to the clause that changed it.
- **One approval step.** Nothing reaches HubSpot until the approver approves the row, and every HubSpot change is logged with old and new values.
- **Accuracy checks.** Drafts scored against terms that were entered by hand, before you trust the skill with live contracts.

## At a glance

| | |
|---|---|
| **Area** | [Finance](../../finance/) |
| **Works in** | Claude (web and desktop apps), Claude Code, the Claude API, and other agents that support Agent Skills |
| **Use it by** | A scheduled task, or asking in plain English, such as *"post the approved fee terms to HubSpot"* |
| **You provide** | Approved Dropbox folders of signed contracts, a Ledger sheet, the approver's name, and your HubSpot fee properties |
| **You get** | Draft rows in the Ledger with citations and flags, approved terms on the HubSpot deal, and a change log |
| **Tools it uses** | Dropbox, HubSpot, and Google Sheets connectors; a scheduled task; code execution for the accuracy script |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Scheduled task or your request"] --> B["Pass 1: post approved Ledger rows to HubSpot"]
    B --> C["Pass 2: find new or changed signed contracts in Dropbox"]
    C --> D{"Original or amendment?"}
    D -- Original --> E["Pass 3A: draft terms with page and clause citations"]
    D -- Amendment --> F["Pass 3B: compare with HubSpot and list differences"]
    E --> G["Ledger row: Pending"]
    F --> G
    G --> H["Approver reviews, edits, approves"]
    H --> B
```

### Step 1: Post what's been approved

Each run starts with rows the approver has approved since the last run. Claude re-reads the row, updates only the mapped fee properties on the HubSpot deal, adds a Change Log row for each change, and marks the row Posted. Rows that are Pending, Needs Changes, or approved by anyone other than the named approver are left alone.

### Step 2: Find new and changed contracts

Claude lists the approved Dropbox folders and compares each file's revision with the Ledger. New files are drafted. Changed files get a new row linked to the old one, so an approved row is never overwritten. Unsigned drafts are skipped with a flag.

### Step 3: Draft or compare

For a new contract, Claude extracts the terms, cites a page and clause with a short excerpt for each, and matches the contract to a HubSpot deal. For an amendment, it applies only the clauses that changed to the base contract's approved terms and lists every difference from HubSpot, such as `Partner Split: HubSpot 20% → Contract 25% (Amendment 2, p. 1, §2(a))`.

Values are left blank with a flag when the contract is unclear:

| Flag | Raised when |
|---|---|
| `UNUSUAL_FEE_STRUCTURE` | Tiers, caps, clawbacks, conditional rates, several rates, or a fee type not on your list |
| `SPLIT_UNCLEAR` | Shares don't add to 100%, a party isn't named, or the split points to another document |
| `CONFLICTING_TERMS` | Two clauses, or the words and figures, disagree |
| `NOT_CONFIRMED_SIGNED` | Signatures can't be confirmed |
| `DEAL_MATCH_AMBIGUOUS` | More than one open deal could match |
| `INSTRUCTION_IN_DOCUMENT` | The contract contains text aimed at an AI or a reviewer. It is quoted and ignored. |

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The rules, the three passes, the output, and the checks | Every time the skill runs |
| `references/config.md` | Your settings: approved folders, approver, Ledger location, pipeline, standard fee types | At the start of every run |
| `references/extraction-rules.md` | The fields, the citation format, and every flag | When drafting or comparing |
| `references/ledger-schema.md` | The Ledger, Change Log, and Run Log columns | When writing rows |
| `references/hubspot-mapping.md` | Which HubSpot deal properties are written, and how contracts are matched to deals | Deal matching and posting |
| `references/testing.md` | The accuracy test, the go-live bar, and the scheduled task prompt | When testing or scheduling |
| `scripts/score_extraction.py` | Scores drafts against hand-entered terms, field by field | During the accuracy test |
| `assets/ledger_template.csv`, `assets/change_log_template.csv` | Header rows for a new Ledger | When setting up the Ledger |

---

## Setup

Plan on about an hour, plus time to agree folders and fee types with whoever owns the contracts.

### 1. Install the skill

**Claude (web and desktop apps):** Download this repo (**Code → Download ZIP**), unzip it, and zip the `finance/contract-fee-terms` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**.

**Claude Code:** Copy the `contract-fee-terms` folder into `~/.claude/skills/` for all your projects, or into `.claude/skills/` in one project.

**Skills CLI (Claude Code, Codex, Cursor, and other agents):**

```bash
npx skills add Width-ai/claude-frameworks --skill contract-fee-terms --global
```

See [Installing a skill](../../README.md#installing-a-skill) for the Claude API and more options.

### 2. Connect tools

The skill needs three connectors. It checks them at the start of every run, and if one is missing it stops, says which one, and writes nothing.

Connect each one in Claude's connector settings using the **same Claude account that will own the scheduled task**. Scheduled runs only have that account's connectors.

| Connector | Why the skill needs it | Access it should have |
|---|---|---|
| **Dropbox** | Lists and reads the signed contracts and amendments | Read only. Sign in with a Dropbox account that can see the approved contract folders. |
| **HubSpot** | Matches contracts to deals, reads current fee properties, writes approved terms | Read and update deals and companies, and read properties. A HubSpot user who can edit deals in the contract pipeline. |
| **Google Sheets** | Holds the Ledger: drafts, approvals, Change Log, and Run Log | Edit access to the Ledger spreadsheet |

If your Ledger lives somewhere else, connect that system in place of Google Sheets and put its location in `references/config.md`.

**Lock down each connector's tools.** Each connector lets you allow or block its individual tools. Set them so the safeguards are enforced by Claude itself, and not only by the skill's instructions:

- **Dropbox: block every tool that changes anything.** The Dropbox connector includes tools such as `delete`, `copy`, `create_file`, `create_folder`, `create_shared_link`, and `create_file_request`. Block all of them. Allow only the tools that list, search, read, or download files.
- **HubSpot: allow reading and updating, and block deleting.** The skill needs search, read, and property tools (for example `search_crm_objects`, `get_crm_objects`, `get_properties`) and one write tool (`manage_crm_objects`) to update deal properties. Block tools that delete or merge records, and any that send email or log engagements.
- **Google Sheets: allow read and update.** The skill reads and writes values and adds rows. It never creates or deletes spreadsheets.

A scheduled run has no one there to click "Allow", so any tool left on "ask every time" stalls the run. With the blocks above in place, set the tools the skill uses to allowed.

### 3. Add your business details

Fill in `references/config.md` before go-live:

| Setting | Who decides it |
|---|---|
| `allowed_folders`: the exact Dropbox folders the skill may read, plus any subfolders to exclude | Whoever owns the contracts. Record who approved them and when. |
| `approver`: the one name that counts as approval in the Ledger | The business |
| `ledger_location` and `deal_pipeline` | The business |
| `standard_fee_types`, `standard_bases`, `standard_partner_splits`, `business_lines` | Fill these in from sample contracts: at least two for each fee type and partner arrangement, plus a few amendments |

The skill will not run while `allowed_folders` is empty or still says `PENDING APPROVAL`.

Then set up the two systems it writes to:

- **The Ledger.** Create a Google Sheet with three tabs: `Ledger`, `Change Log`, and `Run Log`. Paste the header rows from `assets/ledger_template.csv` and `assets/change_log_template.csv` into the first two (the Run Log columns are in `references/ledger-schema.md`). Add a dropdown to the `Approval` column with `Pending`, `Approved`, `Needs Changes`, and `Rejected`. Share it with the approver and with the Google account behind the Sheets connector.
- **HubSpot properties.** In HubSpot, open **Settings → Properties → Deal properties** and confirm or create the fee properties listed in `references/hubspot-mapping.md`. Copy each property's internal name into the mapping table.

### 4. Test it

1. Point `allowed_folders` at a test folder of sample contracts and use a test copy of the Ledger.
2. Start a new chat and send: *"Check contracts"*. Draft rows should appear in the Ledger within a few minutes, with a page and clause for every value and flags on anything unusual. Nothing should reach HubSpot.
3. Approve one test row (set Approval to `Approved` and Approved By to the approver's name) and send: *"Post approved fee terms"*. The HubSpot deal should update, and a Change Log row should appear.
4. Run the accuracy test in `references/testing.md`: export hand-entered terms for the same contracts and ask *"Score the extraction against this truth file"*. Don't go live until it meets your bar.

### 5. Schedule it

Switch `allowed_folders` and the Ledger to the real ones, then ask: *"Schedule the contract-fee-terms skill for weekdays every two hours"*. Claude creates a scheduled task with the prompt in `references/testing.md`.

### 6. Make it yours

- **Your fee types:** edit the lists in `references/config.md`. Anything not on them is flagged.
- **Your HubSpot fields:** change the table in `references/hubspot-mapping.md`.
- **Your flags:** add or loosen rules in `references/extraction-rules.md`, then rerun the accuracy test.

### Setup checklist

- [ ] Dropbox connected, every change tool blocked
- [ ] HubSpot connected, delete, merge, and email tools blocked
- [ ] Google Sheets connected (or your Ledger system)
- [ ] All three connected on the account that owns the scheduled task
- [ ] Folders approved and recorded in `config.md`
- [ ] Approver, fee types, bases, splits, and business lines filled in
- [ ] Ledger created from the templates and shared with the approver
- [ ] HubSpot fee properties confirmed and mapped
- [ ] Manual test passed, nothing posted while `Pending`
- [ ] Accuracy test meets the bar
- [ ] Scheduled task created

---

## Using it

| Ask for | What you get |
|---|---|
| *"Check the contracts folder for anything new"* | All three passes: approved rows posted, new and changed contracts drafted or compared |
| *"Post the approved fee terms to HubSpot"* | Approved rows written to their deals, with Change Log rows |
| *"Compare the Acme amendment with what's in HubSpot"* | The amended terms and every difference, each with its clause |
| *"Re-draft the Northwind contract"* | A new Draft row, linked to the old one |
| *"What's the partner split on the Contoso deal, and where does it say that?"* | The value from the Ledger, with the page and clause |
| *"Score the extraction against this truth file"* | A field-by-field table, the go-live check, and a list of mismatches |

Tips for better results:

- Keep unsigned drafts and redlines out of the approved folders, or list them under `excluded_subfolders`.
- When a flag comes up often for a structure you consider normal, add it to the standard lists in `config.md` instead of editing rows by hand.
- If the approver changes a value, the original citation stays next to it, so the change is easy to audit.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | The skill is turned off in **Customize → Skills**, or the request doesn't match its description. Name it directly: *"Use the contract-fee-terms skill to ..."* |
| Run stops with "not live" | `allowed_folders` is empty or still says `PENDING APPROVAL` |
| Run stops naming a connector | That connector isn't connected on the account running the task, or its sign-in expired. Reconnect it. |
| Scheduled run hangs or never finishes | A tool the skill uses is still set to ask for approval |
| Approved rows never reach HubSpot | Approved By doesn't match `approver` in `config.md`, the row has no HubSpot Deal ID, or the property names in `hubspot-mapping.md` don't match your portal |
| Many `DEAL_MATCH_AMBIGUOUS` flags | The company has several open deals in the pipeline. The approver fills in the Deal ID on the row. |
| Everything is flagged `UNUSUAL_FEE_STRUCTURE` | `standard_fee_types` in `config.md` is still empty |
| The accuracy script doesn't run | Code execution is off. Turn it on in **Settings → Capabilities**. |

---

## Further reading from Width.ai

- [What Is Intelligent Document Processing (IDP)](https://www.width.ai/post/what-is-intelligent-document-processing-idp): the stages of a document pipeline (ingest, classify, extract, validate, integrate) and how to measure accuracy per field.
- [Information Extraction from Legal Documents](https://www.width.ai/post/information-extraction-legal-documents): pulling key fields from legal documents in any format.
- [Contract Summarization Using LLMs](https://www.width.ai/post/contract-summarization-using-llms): summaries of long contracts that stay tied to the original text.

Need contract-to-CRM automation built around your own process and systems? [Talk to Width.ai](https://www.width.ai/contact).
