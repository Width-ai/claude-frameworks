---
name: focus-group-framework-matrix
description: >
  Framework method analysis of focus group transcripts (Ritchie and Spencer): speaker-labeled
  indexing, a group-by-theme matrix, and agreement labels that keep dissent visible. Use when
  someone has focus group, group interview, or workshop transcripts and wants themes compared
  across groups, a framework matrix, or a summary of what each group thought. Confirms speaker
  labels first, indexes every participant turn to the framework with a stance (agrees,
  disagrees, adds, questions), labels each cell consensus, majority, split, or single voice,
  flags speakers who dominate a theme, and keeps a speaker label and line on every charted point.
metadata:
  version: "1.0.0"
---

# Focus group framework matrix

Chart every focus group against a set of themes, with who said what on every point. The output is a matrix a researcher can read across (one group, all themes) and down (one theme, all groups), where every cell says whether the group agreed, split, or heard a single voice.

The method is in `references/framework-method.md`. File formats are in `references/study-files.md`. The charter's steps are in `references/agents/framework-charter.md`.

## Before you start

1. **Consent.** Ask whether participants agreed to processing by an AI tool. If not, stop.
2. **Folder.** One study folder with `raw/`, `prepared/`, `analysis/`, `outputs/`. Never edit `raw/`.
3. **Decisions.** The research question, the discussion guide (the starting framework), the groups and how they were composed, the unit (participant turn), and whether new themes may be added. Write them, the model, and the date to `analysis/decisions.md`.

## Workflow

Scripts run from this skill's folder and need only Python 3.9+.

### 1. Prepare and confirm speaker labels (checkpoint 1)

```
python3 scripts/prepare_transcripts.py prepare raw/ --out prepared/ --flags analysis/pii_flags.csv --group --prefix FG
```

A person sets `approve` on every personal-data flag, then:

```
python3 scripts/prepare_transcripts.py apply --prepared prepared/ --flags analysis/pii_flags.csv --key-out <path outside the folder>
python3 scripts/prepare_transcripts.py stats --prepared prepared/
```

**Stop.** Show the speakers and line counts per group and ask the researcher to confirm them against the session notes: the number of participants, the moderator labeled `INT`, no `UNKNOWN` lines. One merged speaker breaks every count, so don't index until the labels are confirmed.

### 2. The framework (checkpoint 2)

1. Read every group transcript. Note first impressions per group in `analysis/familiarization.md`.
2. Draft `analysis/codebook/codebook_v1.csv` from the discussion guide's topics plus themes that recur across groups. Each theme gets a definition, include and exclude rules, and an example quote with its location.
3. `python3 scripts/codebook.py check analysis/codebook/codebook_v1.csv`
4. **Stop.** The researcher approves the framework. Record it: `python3 scripts/codebook.py record analysis/codebook/ --by "<name>" --reason "<why>"`.

### 3. Index every group

- **With the plugin's agents:** dispatch one `framework-charter` per group transcript in index mode, in parallel, with the transcript, the framework from `python3 scripts/codebook.py latest analysis/codebook/`, `analysis/decisions.md`, and an output path `analysis/index/FG01.csv` (and so on).
- **Without agents:** follow `references/agents/framework-charter.md` (index mode) for each group in turn.

Then check the index against the transcripts:

```
python3 scripts/framework_matrix.py check --index analysis/index/ --prepared prepared/ --framework <latest framework>
python3 scripts/verify_quotes.py analysis/index/ --transcripts prepared/ --out analysis/index_quotes_checked.csv
```

Fix every problem: wrong speakers, moderator turns, unknown themes, quotes that aren't FOUND (WRONG_SPEAKER matters most here).

### 4. Label the cells and chart them

```
python3 scripts/framework_matrix.py cells --index analysis/index/ --prepared prepared/ --out analysis/cells.csv
```

Then the `framework-charter` in chart mode (or you, following its chart-mode steps) fills `summary` and `quotes` for every cell, keeping both sides of a split with speaker labels. Render the matrix:

```
python3 scripts/framework_matrix.py matrix --cells analysis/cells.csv --out outputs/matrix
```

### 5. Read the dissent (checkpoint 3)

**Stop.** Ask the researcher to read every split and single-voice cell (the matrix command lists them) and any cell with a dominance flag. Record label overrides with their reasons in `analysis/cells.csv`, and re-render.

### 6. Readout

Write `outputs/focus_group_findings_draft.md`: method and groups; then each theme across groups, saying how many participants spoke to each point and where groups differed; quotes with group and speaker label (`FG02 S3`); the split and single-voice cells called out; cross-group interpretation marked `[DRAFT]` for the researcher to rewrite. Include `outputs/matrix.md` or link it.

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/prepare_transcripts.py` | Line numbers, S1/S2 speaker labels per group, personal-data flags, stats |
| `scripts/codebook.py` | Check, latest, and record the framework versions |
| `scripts/framework_matrix.py` | Check the index, compute cell labels and dominance flags, render the matrix |
| `scripts/verify_quotes.py` | Quotes verbatim at their location, said by the labeled speaker |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/framework-method.md`: stages, speaker labels, stances, cell labels, reporting.
- `references/study-files.md`: folder layout and file formats.
- `references/agents/framework-charter.md`: index and chart mode, for runs without the plugin's agents.

## Never

- Index before a person confirms the speaker labels, or merge two speakers.
- Report "the group felt" when the cell is split, majority, or single voice.
- Summarize dissent away, or drop the minority side's quote from a split cell.
- Guess a participant's real name behind a speaker label.
