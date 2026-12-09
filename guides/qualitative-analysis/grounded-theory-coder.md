# Grounded Theory Coder | Open and Axial Coding, Memos, and Reliability Reporting with Claude

**Skill folder:** [`qualitative-analysis/grounded-theory-coder/`](../../qualitative-analysis/grounded-theory-coder/)

Ask Claude to *"help me open code the first four transcripts of my grounded theory study"* and it runs line-by-line open coding in batches of three to five transcripts, drafts memos that compare new codes with existing ones, proposes categories with properties and dimensions for axial coding, runs a reliability check only if your design calls for it, exports codes for NVivo, ATLAS.ti, or MAXQDA, and drafts a methods section that discloses how Claude was used.

Academic work has to survive peer review, so speed matters less than an audit trail. The skill keeps dated codebook versions, memos, and decisions, marks every memo DRAFT, and never names a core category or claims saturation. The researcher builds the theory and writes the reflexivity.

---

## What it's used for

- **Dissertations and papers.** First-pass open coding and memo drafts that a researcher reviews, with every step on file.
- **Constant comparison at volume.** Comparing each batch's codes with everything coded so far, without losing earlier detail.
- **Reliability reporting.** A blind second coding pass on 20 to 30% of segments with Cohen's kappa and Krippendorff's alpha, when the design calls for it.
- **Disclosure and reporting.** A methods draft that says what Claude did and how it was checked, and a COREQ or SRQR checklist mapped to the manuscript.

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. Parallel coding and the memo-writer need the plugin. |
| **Use it by** | Asking in plain English, such as *"do line-by-line open coding on this batch"*, or naming the skill |
| **You provide** | Transcripts or field notes, the research question, and the grounded theory tradition you follow |
| **You get** | Dated codebook versions, coded CSVs, memos in `analysis/memos/`, agreement results if run, `.qdc` and CSV exports, `methods_draft.md`, `reporting_checklist.md` |
| **Tools it uses** | Code execution (Python scripts, standard library only) |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Transcripts, tradition, ethics scope"] --> B["prepare_transcripts.py and sample.py groups<br/>batches of three to five"]
    B --> C["transcript-coder, inductive, line by line"]
    C --> D{"You edit the codebook version"}
    D --> E["memo-writer drafts memos, marked DRAFT"]
    E --> F{"You review and choose the next batch"}
    F --> C
    F --> G["Axial coding: categories, properties, dimensions"]
    G --> H["Optional: second-coder and agreement.py"]
    H --> I["qda_export.py and the methods draft"]
```

### Step 1: Tradition, ethics, and reliability

Claude asks which tradition the study follows (classic, Straussian, or constructivist), whether the ethics approval covers AI processing, and whether the design calls for inter-coder agreement. Some traditions reject it, so the skill asks before running it.

### Step 2: Rounds of open coding and memos

`sample.py groups` makes batches of three to five transcripts, in the order you choose if you're sampling theoretically. For each batch, transcript-coders code line by line in inductive mode (gerunds for constructivist studies). You keep, merge, or rename the candidate codes and record a dated codebook version. The memo-writer compares new codes with existing ones and drafts memos with properties, dimensions, deviant cases, and questions for the next round, every claim with a location.

### Step 3: Axial coding

Claude proposes categories with properties and dimensions as a proposals file. You decide each; `codebook.py apply` makes the version. Placing codes under a category doesn't need re-coding.

### Step 4: Reliability, exports, and the methods draft

If the design calls for it, a second coder codes 20 to 30% of segments blind and `agreement.py` reports kappa and alpha. `qda_export.py` writes a REFI-QDA codebook (`.qdc`) and coded segments for your QDA software. The methods draft states the model, what it did, and how its work was checked:

> Claude (Anthropic) produced first-pass open codes and draft memos; the first author reviewed every code, and a second coding pass on 25% of segments gave a mean kappa of 0.78.

You replace the numbers with the study's own and add the reflexivity statement.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The workflow, checkpoints, and limits | Every time the skill runs |
| `references/grounded-theory.md` | Traditions, rounds, open and axial coding, memos | Every round |
| `references/reporting-checklists.md` | COREQ and SRQR domains, the checklist table, the methods draft | Write-up |
| `references/validation.md` | Second coder, agreement bands, disclosure | Reliability check |
| `references/study-files.md` | Folder layout and file formats | When writing any file |
| `references/agents/` | The transcript-coder's, memo-writer's, and second-coder's steps | Without the plugin's agents |
| `scripts/prepare_transcripts.py` | Line numbers, speakers, personal-data flags | Step 1 |
| `scripts/sample.py` | Batches of three to five; blind holdout | Steps 2 and 4 |
| `scripts/codebook.py` | Dated versions, change log, categories | Steps 2 and 3 |
| `scripts/agreement.py` | Kappa and alpha | Step 4 |
| `scripts/verify_quotes.py` | Quotes verbatim at their location | Before the write-up |
| `scripts/qda_export.py` | `.qdc` codebook, codes CSV, coded segments | Step 4 |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** Glaser and Strauss, Strauss and Corbin, and Charmaz for the method; [Marazii's qualitative-coding skill](https://github.com/Marazii/research-co-pilot/blob/main/skills/qualitative-coding/SKILL.md) for the audit trail; and [drarunmitra's research skills](https://github.com/drarunmitra/research-skills) for the COREQ and SRQR reporting checklists.

---

## Setup

Plan on about 10 minutes.

### 1. Install the skill

**As the plugin (recommended):** in Claude Code, `/plugin marketplace add Width-ai/claude-frameworks` then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Skill only:** zip the `qualitative-analysis/grounded-theory-coder` folder and upload it under **Customize → Skills**, copy it into `~/.claude/skills/`, or run `npx skills add Width-ai/claude-frameworks --skill grounded-theory-coder --global`.

### 2. Check ethics and data handling

Confirm your ethics approval and consent forms cover processing by an AI tool, and use the Claude plan your institution requires. Anonymize before analysis and keep the name key outside the study folder.

### 3. Test it

Send: *"Run grounded-theory-coder on this folder. Constructivist grounded theory, no inter-coder agreement. Code the first batch and stop for my review."*

### 4. Use git as the audit trail (Claude Code)

Commit the codebook, coded files, and memos after each round. Reviewers can see what changed, when, and why.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Open code the next batch"* | Line-by-line codes for three to five transcripts and a codebook version for your review |
| *"Draft memos for this round"* | Dated memos marked DRAFT, with locations for every claim |
| *"Propose categories for axial coding"* | A proposals file of categories with properties and dimensions |
| *"Run a reliability check on 25% of segments"* | A blind holdout, second coding, and kappa and alpha |
| *"Export my codebook for NVivo"* | A REFI-QDA `.qdc` file and a codes CSV |
| *"Draft the methods section and COREQ checklist"* | `methods_draft.md` and `reporting_checklist.md`, with researcher-only items marked |

Tips for better results:

- Record the model name and date every round. Models change, and a paper has to say which version did the coding.
- Rewrite the memos you keep in your own words; they're where your theory takes shape.
- Ask Claude to check a storyline you've drafted against the data: which categories it covers and which cases cut against it.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Codes are too abstract | The decisions file says semantic but the coder drifted, or the tradition isn't recorded. Ask for codes close to participants' words, or gerunds |
| Memos claim too much | Memos are drafts. Ask the memo-writer to cite a location for every claim and cut the rest |
| Claude won't name a core category | By design. The core category and saturation are your judgments |
| The `.qdc` file won't import | Check your software's REFI-QDA codebook import (it's separate from project import), and that the file has the `.qdc` extension |

---

## Further reading from Width.ai

- [Topic Extraction with GPT-3](https://www.width.ai/post/gpt3-topic-extraction): what automated extraction can and can't do with qualitative text.
- [GPT-4 for Meeting Summarization](https://www.width.ai/post/gpt-4-for-meeting-summarization): summarizing long conversations while keeping them traceable.

Need grounded theory or reliability workflows built for your lab? [Talk to Width.ai](https://www.width.ai/contact).
