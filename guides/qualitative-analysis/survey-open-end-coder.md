# Survey Open-End Coder | Code Open-Ended Survey and NPS Responses with Claude, with Kappa Before Counts

**Skill folder:** [`qualitative-analysis/survey-open-end-coder/`](../../qualitative-analysis/survey-open-end-coder/)

Ask Claude to *"code the open-ended answers in this NPS export and tell me what detractors are saying"* and it drafts a codebook of 8 to 20 codes from a random 10% sample, codes every response multi-label with a confidence flag and the respondent's own words as justification, has a second coder code a blind holdout, and reports kappa per code before it reports a single percentage.

Counts are only as good as the codebook behind them. The skill won't report counts until mean kappa reaches 0.70 (or you accept a lower figure in writing), reports percentages of respondents rather than mentions, always states the base, and says when a segment is too small to compare.

---

## What it's used for

- **NPS and CSAT verbatims.** What promoters, passives, and detractors say, as percentages with a base.
- **Open ends in research surveys.** Hundreds or thousands of short answers coded the same way from the first to the last.
- **Segment comparisons.** The same codes broken down by plan, region, or NPS group, with small segments called out instead of ranked.
- **Numbers that survive a deck review.** Every count sits next to the agreement figure and the sample it was measured on.

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. Parallel batch coding needs the plugin. |
| **Use it by** | Asking in plain English, such as *"code these survey comments and break them down by plan"*, or naming the skill |
| **You provide** | A CSV or XLSX export with a response ID and the open-ended answers, plus any segment columns |
| **You get** | A codebook with versions, coded CSVs, `analysis/agreement/` (kappa per code, disagreements), `outputs/counts.csv`, and a findings draft |
| **Tools it uses** | Code execution (Python scripts; `openpyxl` for .xlsx) |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Survey export"] --> B["prepare_transcripts.py table<br/>personal-data flags you approve"]
    B --> C["sample.py draft<br/>10%, at least 100, at most 300"]
    C --> D{"You approve 8 to 20 codes plus other"}
    D --> E["sample.py batches<br/>one transcript-coder per 200 rows"]
    E --> F["You read low-confidence and other rows"]
    F --> G["sample.py holdout + second-coder, blind"]
    G --> H["agreement.py<br/>kappa per code, gate at 0.70"]
    H --> I["code_counts.py<br/>percent of respondents with the base"]
```

### Step 1: Draft the codebook from a sample

`sample.py draft` takes a random 10% of answered responses, at least 100 and at most 300, and records the seed. Blank answers and non-answers ("n/a", "no comment") stay out of the sample and out of every base. Claude drafts 8 to 20 codes plus `other`. A useful survey code is narrow enough to count and broad enough to recur: "wants a cheaper plan" works, "negative about value" is too vague, and "mentions the $49 tier" is too narrow. You approve the codebook before scale coding.

### Step 2: Code every response

`sample.py batches` splits the answers into files of 200. With the plugin, one transcript-coder per batch codes in parallel, multi-label, with a confidence flag, a short rationale, and the respondent's words that justify each code. You read every low-confidence and every `other` row.

### Step 3: Measure agreement

`sample.py holdout` draws 30 responses or 10%, whichever is larger. A second coder codes them from the codebook alone, blind to the first labels, because a coder who can see the answers agrees with them. `agreement.py` reports kappa per code. Sentiment is the easy layer; the topical codes are where the check matters.

```
$ python3 scripts/agreement.py examples/survey/human.csv examples/survey/claude.csv
Segments compared: 10   Codes: 5
code                             n_ref n_oth  agree%   kappa
access_delay                         2     3    90.0   0.737
pricing                              2     2   100.0   1.000
setup_friction                       4     4   100.0   1.000
summary_preferred                    3     2    90.0   0.737
templates_valued                     2     2   100.0   1.000
Mean Cohen's kappa across codes: 0.895
Krippendorff's alpha (nominal, pooled): 0.897
Misses: 1   Misfires: 1   Decisions: 50
Band: strong
```

That's the repo's synthetic sample (in the skill's `examples/survey/` folder), with the human file as the reference. Any code under 0.60 gets a tighter definition and a re-run; no counts are reported under a mean of 0.70 unless you accept a lower figure in writing.

### Step 4: Count and report

`code_counts.py counts` refuses to run until the agreement check passes. It reports percentages of respondents, not of mentions, with the base, overall and by segment: "23% of detractors mentioned setup time (n = 212)" is a finding; "setup was the top theme" is not. Segments under 30 answers are reported as too few to compare.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The workflow, the checkpoints, and the gates | Every time the skill runs |
| `references/survey-coding.md` | Sample rules, code granularity, coding at scale, reporting rules | Drafting the codebook and writing the readout |
| `references/validation.md` | Second coder, agreement bands and gates, disclosure | Step 3 |
| `references/study-files.md` | Folder layout and file formats | When writing any file |
| `references/agents/` | The transcript-coder's and second-coder's steps | Without the plugin's agents |
| `examples/survey/` | Ten synthetic responses with human and Claude coding | To show the agreement output |
| `scripts/prepare_transcripts.py` | Personal-data flags for a responses table | Before coding |
| `scripts/sample.py` | Draft sample, batches, blind holdout | Steps 1 to 3 |
| `scripts/codebook.py` | Check (8 to 20 codes plus other), record, apply | Step 1 |
| `scripts/agreement.py` | Kappa per code, alpha, misses and misfires | Step 3 |
| `scripts/verify_quotes.py` | Justification quotes verbatim in their response | Before counting |
| `scripts/code_counts.py` | Percentages of respondents with the base | Step 4 |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** [Marazii's qualitative-coding skill](https://github.com/Marazii/research-co-pilot/blob/main/skills/qualitative-coding/SKILL.md) for agreement targets and the advice to validate model coding against humans, and the NPS and CSAT inputs in Anthropic's research synthesis skills in [knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins).

---

## Setup

Plan on about 5 minutes.

### 1. Install the skill

**As the plugin (recommended):** in Claude Code, `/plugin marketplace add Width-ai/claude-frameworks` then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Skill only:** zip the `qualitative-analysis/survey-open-end-coder` folder and upload it under **Customize → Skills**, or copy it into `~/.claude/skills/`, or run `npx skills add Width-ai/claude-frameworks --skill survey-open-end-coder --global`. Code execution must be on.

### 2. Test it

1. In a chat with code execution, ask: *"Run the survey-open-end-coder example: compare the human and Claude coding in examples/survey."* You should see the output above.
2. Then, with your own export in a study folder: *"Code the open ends in raw/nps_q3.csv by NPS group. Stop after the codebook draft."*

### 3. Make it yours

- **Minimum base:** `--min-base` on `code_counts.py counts` (default 30).
- **Batch size:** `--size` on `sample.py batches` (default 200).
- **Your codes:** start from a codebook you already track by saving it as `analysis/codebook/codebook_v1.csv`.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Code these open ends"* | The full workflow with the codebook checkpoint and the agreement gate |
| *"What are detractors saying?"* | Percentages of detractors per code, with the base and verified quotes |
| *"Break it down by plan"* | Counts per segment, with small segments called out |
| *"How reliable is the coding?"* | Kappa per code, the mean, alpha, and the disagreements file |
| *"Recode with the tighter definitions"* | A new codebook version, re-coded batches, and a fresh agreement check |

Tips for better results:

- Code each open-ended question separately; one codebook per question.
- Read the draft sample yourself before approving the codebook. It shows which level the answers sit at.
- Use a different model or a person as the second coder when the numbers go to leadership.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| "No free-text column found" | The answers column has an unusual header and short values. Name it with `--text-col` |
| Counts refuse to run | No agreement check yet, or mean kappa is under 0.70. Run step 3, or record a written acceptance with `--accept-low` |
| One code has low kappa | Its definition or exclusion rule is ambiguous. Read `analysis/agreement/disagreements.csv` for that code: many misses means too narrow, many misfires means too loose |
| Too many responses in `other` | The codebook is missing a code. Propose one, approve it, and re-code the `other` rows |
| The base looks too small | Blank and non-answers are left out of every base by design. The counts output says how many |

---

## Further reading from Width.ai

- [Topic Extraction with GPT-3](https://www.width.ai/post/gpt3-topic-extraction): extracting topics from short texts at scale.
- [Opinion Summarization with GPT](https://www.width.ai/post/opinion-summarization-with-gpt): summarizing many short opinions without losing the minority view.

Need survey coding built around your codebook and reporting? [Talk to Width.ai](https://www.width.ai/contact).
