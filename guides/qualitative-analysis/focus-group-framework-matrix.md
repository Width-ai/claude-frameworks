# Focus Group Framework Matrix | Analyze Focus Groups with Claude Using the Framework Method, Without Losing the Dissent

**Skill folder:** [`qualitative-analysis/focus-group-framework-matrix/`](../../qualitative-analysis/focus-group-framework-matrix/)

Ask Claude to *"compare these four focus groups on pricing, onboarding, and support"* and it applies Ritchie and Spencer's framework method: it confirms the speaker labels with you, indexes every participant turn to the framework with a stance (agrees, disagrees, adds, questions), and charts a group-by-theme matrix where every cell is labeled consensus, majority, split, or single voice, with speaker and line references.

Focus groups add a layer interviews don't have: people respond to each other. A model summarizing the room tends to report consensus that wasn't there. This skill keeps a speaker label and line on every charted point, separates individual statements from group agreement, and charts dissent instead of summarizing it away.

---

## What it's used for

- **Comparing groups or sites.** How group 2 differed from group 3 on the same themes, side by side.
- **Concept and message testing.** Who liked what, who pushed back, and whether one loud voice carried the room.
- **Finding the disagreement.** The split and single-voice cells, where the useful findings usually live.
- **Reports that say how many.** "Three of six participants said ..." instead of "the group felt ..."

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. Parallel indexing needs the plugin. |
| **Use it by** | Asking in plain English, such as *"build a framework matrix for these focus groups"*, or naming the skill |
| **You provide** | Group transcripts with speaker labels, and the discussion guide |
| **You get** | Index CSVs, `analysis/cells.csv`, `outputs/matrix.md` and `matrix.csv`, and a findings draft |
| **Tools it uses** | Code execution (Python scripts, standard library only) |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Group transcripts and discussion guide"] --> B["prepare_transcripts.py --group<br/>S1, S2 ... per group"]
    B --> C{"Checkpoint 1<br/>you confirm speaker labels"}
    C --> D{"Checkpoint 2<br/>you approve the framework"}
    D --> E["framework-charter, index mode<br/>one per group, a stance on every turn"]
    E --> F["framework_matrix.py cells<br/>labels and dominance flags"]
    F --> G["framework-charter, chart mode<br/>summaries and quotes from every side"]
    G --> H{"Checkpoint 3<br/>you read split and single-voice cells"}
    H --> I["Matrix and findings draft"]
```

### Step 1: Speaker labels first

`prepare_transcripts.py prepare raw/ --group --prefix FG` labels participants S1, S2 ... within each group and the moderator `INT`, and flags personal data. You confirm the labels against the session notes before anything is indexed, because one merged speaker breaks every count.

### Step 2: Index every turn

The framework is a codebook of themes from the discussion guide plus anything that recurs. With the plugin, one framework-charter per group tags every participant turn to the framework with a stance relative to what was said before: adds, agrees, disagrees, or questions. When people take sides, each side gets a position label. `framework_matrix.py check` confirms every row's speaker matches its lines and no moderator turns slipped in.

### Step 3: Label and chart the cells

`framework_matrix.py cells` labels every group-by-theme cell from the index:

| Label | Rule |
|---|---|
| single voice | one participant spoke to the theme |
| split | someone disagreed, or participants hold more than one position |
| majority | no one disagreed, and those still questioning are outnumbered |
| consensus | two or more participants, and every turn agrees or adds |

It flags any speaker who made more than half the turns on a theme, and notes when fewer than half the group spoke. The charter then writes a plain summary and quotes for each cell, with both sides of a split.

A finished cell might read: Group 2, pricing, split. Three participants said the annual plan felt risky, one said it was the only plan worth buying, and the quotes for both sides sit in the cell with speaker labels. Without the labels, the summary would have said the group found annual pricing risky.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The workflow and the three checkpoints | Every time the skill runs |
| `references/framework-method.md` | Stages, speaker labels, stances, cell labels, reporting | Before indexing and when writing |
| `references/study-files.md` | Folder layout and file formats | When writing any file |
| `references/agents/framework-charter.md` | Index mode and chart mode | Without the plugin's agents |
| `scripts/prepare_transcripts.py` | Group speaker labels, personal-data flags, stats | Step 1 |
| `scripts/codebook.py` | Framework versions | Step 2 |
| `scripts/framework_matrix.py` | Index check, cell labels, matrix | Steps 2 and 3 |
| `scripts/verify_quotes.py` | Quotes verbatim and said by the labeled speaker | Step 2 |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** Ritchie and Spencer's framework method, the coding structure in [Marazii's qualitative-coding skill](https://github.com/Marazii/research-co-pilot/blob/main/skills/qualitative-coding/SKILL.md), and the reporting rules in [drarunmitra's qual-researcher skill](https://github.com/drarunmitra/research-skills).

---

## Setup

Plan on about 5 minutes.

### 1. Install the skill

**As the plugin (recommended):** in Claude Code, `/plugin marketplace add Width-ai/claude-frameworks` then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Skill only:** zip the `qualitative-analysis/focus-group-framework-matrix` folder and upload it under **Customize → Skills**, copy it into `~/.claude/skills/`, or run `npx skills add Width-ai/claude-frameworks --skill focus-group-framework-matrix --global`.

### 2. Test it

1. Put two or three group transcripts in `raw/` of a study folder (each line starting with a speaker name and a colon).
2. Send: *"Run focus-group-framework-matrix on this folder. The discussion guide covered pricing, onboarding, and support."*
3. Confirm the speaker labels when Claude shows them, then approve the framework.

### 3. Make it yours

- **Moderator labels:** add your transcription service's moderator label to `INTERVIEWER_LABELS` in the canonical `qa_common.py` and run `python3 scripts/sync_shared.py`.
- **Cell rules:** the labeling rules are in `label_cell` in `scripts/framework_matrix.py`.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Compare these focus groups"* | The full workflow and the matrix |
| *"Where did the groups disagree?"* | The split cells, with both sides' quotes and speaker labels |
| *"Did anyone dominate the discussion?"* | Dominance flags per theme |
| *"Summarize pricing across all groups"* | One theme down every group, with labels and quotes |

Tips for better results:

- Transcripts with consistent speaker names give the cleanest labels. Fix inconsistencies (Jen, Jennifer) before preparing.
- Keep participant attributes (role, plan) in a separate table keyed by group and speaker label.
- Read the split and single-voice cells before the summary; they change it more than anything else.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| A group shows fewer participants than were in the room | Two people share a label in the transcript. Fix the raw labels in a copy and re-prepare |
| Many `UNKNOWN` lines | The transcript has lines without a speaker prefix. Add prefixes or tell Claude who speaks |
| Every cell is consensus | Stances were all tagged agrees or adds. Spot-check the index; disagreement in groups is often polite ("I see it a bit differently") |
| `matrix` reports no summary | The charter hasn't run in chart mode yet |

---

## Further reading from Width.ai

- [GPT-4 Dialogue Summarization](https://www.width.ai/post/gpt-4-dialogue-summarization): why who said what is the hard part of summarizing conversations.
- [GPT-4 for Meeting Summarization](https://www.width.ai/post/gpt-4-for-meeting-summarization): summarizing multi-speaker calls without losing the thread.

Need focus group analysis built around your discussion guides? [Talk to Width.ai](https://www.width.ai/contact).
