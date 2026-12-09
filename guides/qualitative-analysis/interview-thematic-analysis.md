# Interview Thematic Analysis | Find Themes in Interview Transcripts with Claude, with a Codebook and Verified Quotes

**Skill folder:** [`qualitative-analysis/interview-thematic-analysis/`](../../qualitative-analysis/interview-thematic-analysis/)

Ask Claude to *"run thematic analysis on these interviews: why do trial users stop before inviting their team?"* and it follows Braun and Clarke's reflexive thematic analysis: it asks the four analytic decisions, flags personal data for anonymization, drafts a codebook from three varied transcripts for you to edit, codes every transcript against the version you approve, proposes codebook changes for you to accept or reject, and drafts a readout where every theme has verbatim quotes from at least two participants.

Without the skill, asking for "themes" gets you topic summaries. With it, you get a method and a paper trail: a decisions file, codebook versions with a change log, one coded CSV per transcript, a quotes file checked against the source by script, and a findings draft with Claude's interpretation marked for you to rewrite.

---

## What it's used for

- **User research synthesis.** Turn ten to forty customer or user interviews into themes a product team can act on, with the quotes behind each.
- **Why questions.** Why trial users stall, why customers churn, why a team adopted one tool and not another: patterns of meaning across participants, not a summary of each call.
- **Readouts that hold up.** Every quote verbatim with a line reference, every theme with the cases that cut against it, and a closing section on what twelve interviews can't support.
- **Codebooks you can reuse.** A versioned codebook with include and exclude rules that a second coder, a model, or next quarter's study can apply the same way.

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. The parallel coder agents need the plugin (Claude Code or Cowork). |
| **Use it by** | Asking in plain English, such as *"find the themes in these onboarding interviews"*, or naming the skill |
| **You provide** | Transcripts (.txt, .md, .docx, .vtt, or .srt) in a folder, and your research question |
| **You get** | `analysis/decisions.md`, codebook versions with `changelog.md`, coded CSVs, `quotes_checked.csv`, and `outputs/findings_draft.md` |
| **Tools it uses** | Code execution (Python scripts, standard library only) |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Transcripts and your research question"] --> B["Four decisions and prepare_transcripts.py<br/>line numbers, speaker labels, personal-data flags"]
    B --> C["Codebook v1 from three varied transcripts"]
    C --> D{"Checkpoint 1<br/>you edit and approve"}
    D --> E["One transcript-coder per transcript, in parallel"]
    E --> F["codebook-merger proposes changes"]
    F --> G{"Checkpoint 2<br/>you accept or reject each"}
    G --> H["Candidate themes, participant counts, verify_quotes.py"]
    H --> I{"Checkpoint 3<br/>you sign off on themes"}
    I --> J["Findings draft"]
```

### Step 1: Decide and prepare

Claude asks the four decisions before coding a line: inductive or deductive, semantic or latent, the unit of analysis, and what counts as a theme. It writes them, the model name, and the date to `analysis/decisions.md`. `prepare_transcripts.py` numbers every line (`L0142 | P03 | text`), labels the interviewer `INT`, and flags emails, phone numbers, and likely names, including speaker names. You approve each flag; the name key is written outside the study folder.

### Step 2: Draft the codebook from three varied transcripts

`sample.py transcripts` picks three transcripts spread by length (and by role or plan if you give a participants table). Claude drafts a codebook where every code has five parts: the code, a one-line definition, when to include it, when to exclude it, and an example quote with its location. The include and exclude rules do most of the work, because they are what a second coder and a model both read when a segment is borderline. Claude stops here and waits for your edits.

### Step 3: Code in parallel and merge

With the plugin, one transcript-coder agent per transcript codes in parallel with the approved codebook, so no single context holds the whole study. A codebook-merger reads every coded file and proposes new codes, merges, and splits, and never applies them. You decide each one; `codebook.py apply` writes the next version, records it, relabels merged codes, and lists the transcripts to re-code.

### Step 4: Themes and quotes

Claude drafts candidate themes as claims of meaning, with the codes behind each and the cases that cut against it. `code_counts.py themes` counts the participants behind each theme; one participant means a single-case insight, kept out of the headline findings. `verify_quotes.py` checks every quote: verbatim at the cited lines, said by the labeled participant, not the interviewer's words, not from another transcript.

### A sample round

Twelve onboarding interviews. The researcher answers the four decisions, Claude drafts eleven codes from three varied transcripts, and the researcher merges two and drops one. Twelve coder agents code in parallel, and the merger proposes three changes, including a split of "setup friction" into data access and permissions. The researcher accepts the split, the two affected transcripts are re-coded, and Claude drafts five candidate themes. One has quotes from a single participant, so it's labeled single-case and kept out of the headline findings.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The four rules, the workflow, and the three checkpoints | Every time the skill runs |
| `references/braun-clarke.md` | The six phases, the four decisions, topics versus themes, theme support | Before drafting the codebook and themes |
| `references/study-files.md` | Folder layout and every file format | When writing any file |
| `references/validation.md` | Second coder, agreement bands and gates, disclosure | For the reliability check and the readout |
| `references/readout-template.md` | The findings draft | When writing the readout |
| `references/agents/` | The steps of the transcript-coder, codebook-merger, quote-verifier, and second-coder | When running without the plugin's agents |
| `scripts/prepare_transcripts.py` | Line numbers, speakers, personal-data flags | Step 1 |
| `scripts/sample.py` | Varied transcripts; blind holdout | Step 2 and the reliability check |
| `scripts/codebook.py` | Check, latest, record, apply proposals | Steps 2 and 3 |
| `scripts/agreement.py` | Cohen's kappa, Krippendorff's alpha, misses and misfires | Reliability check |
| `scripts/code_counts.py` | Participants and segments per theme | Step 4 |
| `scripts/verify_quotes.py` | Quote check | Step 4 |
| `scripts/qda_export.py` | REFI-QDA codebook and coded segments for NVivo, ATLAS.ti, MAXQDA | Exports |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** Braun and Clarke's reflexive thematic analysis; Anthropic's research synthesis skills in [knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins); the thematic-analysis skill by keemanxp collected in [brycewang-stanford's list](https://github.com/brycewang-stanford/awesome-agent-skills-for-empirical-research); and the codebook format in [Marazii's qualitative-coding skill](https://github.com/Marazii/research-co-pilot/blob/main/skills/qualitative-coding/SKILL.md).

---

## Setup

Plan on about 10 minutes.

### 1. Install the skill

**As the plugin (recommended, brings the parallel agents):** in Claude Code, run `/plugin marketplace add Width-ai/claude-frameworks` and `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add `Width-ai/claude-frameworks` as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Claude (web and desktop apps), skill only:** Download this repo (**Code → Download ZIP**), unzip it, and zip the `qualitative-analysis/interview-thematic-analysis` folder on its own. In Claude, go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution must be on in **Settings → Capabilities**. Without the plugin, Claude codes one transcript at a time in the conversation.

**Claude Code, skill only:** Copy the `interview-thematic-analysis` folder into `~/.claude/skills/` or a project's `.claude/skills/`.

**Skills CLI:** `npx skills add Width-ai/claude-frameworks --skill interview-thematic-analysis --global`

### 2. Check consent and set up the folder

Make sure your consent forms and any ethics approval cover processing by an AI tool. Make one study folder with `raw/` holding the transcripts. Keep the name key somewhere else entirely.

### 3. Test it

1. Open the study folder in Cowork or Claude Code and send: *"Run interview-thematic-analysis on this folder. Research question: why do trial users stop before inviting their team? Inductive, semantic, unit = participant turn. Stop after the codebook draft and wait for my edits."*
2. Review the personal-data flags when Claude shows them, then the codebook draft.
3. Edit the codebook CSV, save it, and tell Claude to continue.

### 4. Make it yours

- **Your codebook:** for a deductive study, put your prior codebook in `analysis/codebook/codebook_v1.csv` and say "deductive".
- **Your readout:** change `references/readout-template.md` to the format your stakeholders expect.
- **Your speaker labels:** if your transcripts use other interviewer labels, add them to `INTERVIEWER_LABELS` in `scripts/qa_common.py` (the canonical copy) and run `python3 scripts/sync_shared.py`.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Find the themes in these interviews"* | The four decisions first, then the full workflow with three checkpoints |
| *"Draft a codebook from these transcripts and stop"* | Codebook v1 from three varied transcripts, checked, waiting for your edits |
| *"Continue with codebook v2"* | Coding of every transcript with v2, then the merger's proposals |
| *"Check every quote in the findings draft"* | `quotes_checked.csv` with a status and fix for each quote, and a context review |
| *"Which themes are single-case?"* | Participant and segment counts per theme, with single-case insights labeled |
| *"Export the codebook for NVivo"* | A REFI-QDA `.qdc` codebook and a coded segments CSV |

Tips for better results:

- Give the research question in one sentence. Themes answer a question; without one, Claude drifts toward topics.
- Read the three codebook transcripts yourself. Your edits to the include and exclude rules are the most valuable minutes in the study.
- Run a small batch first on a large study, and fix the codebook before launching the rest.
- Tell Claude who reads the readout, so the "what this data can't support" section answers their likely stretch.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Claude doesn't use the skill | It's turned off in **Customize → Skills**, or the request doesn't match. Name it: *"Use interview-thematic-analysis to ..."* |
| Themes read like topic headings | The research question is missing or broad, or the decisions file says nothing about what counts as a theme. Add both and re-run step 4 |
| Codes don't match the approved codebook | A coder read an older version. Run `codebook.py latest` and check the newest version has a change-log entry |
| A quote shows WRONG_SOURCE or WRONG_SPEAKER | The quote is real but attributed to the wrong participant. Use the location in `found_at` |
| Speaker labels show `UNKNOWN` | The transcript has lines without a speaker prefix. Add prefixes in a copy, or tell Claude who speaks |
| Coding is slow on a big study | Without the plugin, coding runs one transcript at a time. Install the plugin, or use Claude Code |

---

## Further reading from Width.ai

- [GPT-4 for Meeting Summarization](https://www.width.ai/post/gpt-4-for-meeting-summarization): reading a call for what was said, the step before thematic analysis asks what the pattern means across participants.
- [GPT-4 Dialogue Summarization](https://www.width.ai/post/gpt-4-dialogue-summarization): why who said what is the hard part of summarizing conversations.
- [Topic Extraction with GPT-3](https://www.width.ai/post/gpt3-topic-extraction): pulling topics from text at scale, and why topics alone aren't themes.

Need qualitative analysis skills built around your codebook and your data? [Talk to Width.ai](https://www.width.ai/contact).
