---
name: interview-thematic-analysis
description: >
  Reflexive thematic analysis of interview transcripts, following Braun and Clarke's six
  phases, with a versioned codebook, parallel coding, and verified quotes. Use when someone
  wants themes or findings from interviews, user research calls, or qualitative transcripts,
  asks why participants do something, or wants a readout with quotes. Asks the four analytic
  decisions first, flags personal data for anonymization, drafts a codebook from three varied
  transcripts for the researcher to edit, codes every transcript, proposes codebook changes
  without applying them, and requires every theme to have verbatim quotes from at least two
  participants with line references.
metadata:
  version: "1.0.0"
---

# Interview thematic analysis

Turn a folder of interview transcripts into themes a researcher can defend: a decisions file, codebook versions with a change log, one coded CSV per transcript, checked quotes, and a findings draft. Claude does the reading; the researcher makes the interpretive calls at three checkpoints.

Four rules hold for every run:

1. Every theme is backed by quotes from at least two participants, each with a location (`P03:L0142-L0148`).
2. Quotes are verbatim. Run `scripts/verify_quotes.py` before any readout.
3. Themes are patterns of shared meaning, not topic buckets.
4. Record disconfirming cases for every theme.

The method is in `references/braun-clarke.md`. The folder layout and every file format are in `references/study-files.md`. Checks and disclosure are in `references/validation.md`.

## Before you start

1. **Consent.** Ask whether the consent forms and any ethics approval cover processing by an AI tool. If not, stop and say the study needs approval first.
2. **Folder.** Work in one study folder with `raw/`, `prepared/`, `analysis/`, and `outputs/`. Create the missing ones. Never edit `raw/`.
3. **The four decisions.** Inductive or deductive, semantic or latent, the unit of analysis, and what counts as a theme. If the user hasn't given them, ask in one message and offer defaults (inductive, semantic, participant turn). Write them, the research question, the model name, and today's date to `analysis/decisions.md` (format in `references/study-files.md`).

## Workflow

Scripts run from this skill's folder; pass the study folder paths as arguments. All scripts need only Python 3.9+.

### 1. Prepare and anonymize

```
python3 scripts/prepare_transcripts.py prepare raw/ --out prepared/ --flags analysis/pii_flags.csv
```

This numbers the lines (`L0142 | P03 | text`), labels speakers (`INT` for the interviewer), and flags emails, phone numbers, and likely names. If the transcripts are already anonymized and the user says so, record that and skip the flags. Otherwise:

- Show the user the flags file. A person sets `approve` to yes or no on every row. Don't approve flags yourself.
- Then apply them, with the name key written outside the study folder:
  `python3 scripts/prepare_transcripts.py apply --prepared prepared/ --flags analysis/pii_flags.csv --key-out <path outside the folder>`
- Check speaker labels with `python3 scripts/prepare_transcripts.py stats --prepared prepared/`. Every transcript should show `INT` and one participant. Fix `UNKNOWN` speakers with the user before coding.

### 2. Familiarize and draft the codebook (checkpoint 1)

1. Read every prepared transcript. Write a short familiarization note per transcript in `analysis/familiarization.md`, marked as impressions.
2. Pick three varied transcripts: `python3 scripts/sample.py transcripts --prepared prepared/ --k 3` (add `--participants` and `--by` when there's a participants table).
3. Draft `analysis/codebook/codebook_v1.csv` from those three, following `references/braun-clarke.md`. For a deductive study, start from the user's prior codebook or framework instead.
4. Check it: `python3 scripts/codebook.py check analysis/codebook/codebook_v1.csv`
5. **Stop.** Show the codebook and ask the researcher to edit it. They can edit the CSV directly. When they approve, record it: `python3 scripts/codebook.py record analysis/codebook/ --by "<name>" --reason "<why>"` (saving edits as the next version number first).

Don't code the remaining transcripts until a version is recorded. Before every later step, run `python3 scripts/codebook.py latest analysis/codebook/` and use the version it prints.

### 3. Code every transcript

- **With the plugin's agents:** dispatch one `transcript-coder` per transcript, in parallel. Give each the transcript path, the codebook path from `latest`, `analysis/decisions.md`, the mode (inductive or deductive, from the decisions), and an output path `analysis/coded/<ID>.csv`.
- **Without agents** (a single uploaded skill): follow `references/agents/transcript-coder.md` yourself for each transcript in turn, and write the same files.

For more than about 20 transcripts, code a small batch first, read the coded CSVs with the researcher, and fix the codebook before launching the rest. A definition problem caught on five files costs minutes.

### 4. Merge the codebook (checkpoint 2)

1. Dispatch the `codebook-merger` (or follow `references/agents/codebook-merger.md`) to write `analysis/proposals_round1.csv`.
2. **Stop.** The researcher marks every proposal accept or reject.
3. Apply: `python3 scripts/codebook.py apply analysis/codebook/ --proposals analysis/proposals_round1.csv --coded analysis/coded/ --by "<name>"`
4. Re-code the transcripts it lists with the new version. Repeat the round if the researcher wants.

### 5. Reliability, if the design calls for it

Ask first. Reflexive thematic analysis often treats inter-coder agreement as a poor fit; record the answer in `analysis/decisions.md`. If yes:

1. `python3 scripts/sample.py holdout --coded analysis/coded/ --transcripts prepared/ --rate 0.25 --out analysis/holdout.csv`
2. Dispatch the `second-coder` (or follow `references/agents/second-coder.md`) with the holdout file and the codebook only. Never give it the coded files.
3. `python3 scripts/agreement.py analysis/coded/ analysis/coded_second.csv --codebook <latest> --out analysis/agreement/ --text-from analysis/holdout.csv`
4. Report the figures as `references/validation.md` describes, and take any code under 0.60 back to the codebook.

### 6. Candidate themes and quotes

1. Draft `analysis/themes.csv` with columns `theme, codes, essence, disconfirming`: candidate themes as claims of meaning, the codes behind each, a one-sentence essence, and the cases that cut against it.
2. Count support: `python3 scripts/code_counts.py themes --themes analysis/themes.csv --coded analysis/coded/ --out analysis/theme_support.csv`. A theme with fewer than two participants is a single-case insight, kept out of the headline findings.
3. Write `analysis/quotes.csv` (`theme, quote, location, speaker`), two to four quotes per theme, from at least two participants.
4. Dispatch the `quote-verifier` (or follow `references/agents/quote-verifier.md`). At minimum run `python3 scripts/verify_quotes.py analysis/quotes.csv --transcripts prepared/ --out analysis/quotes_checked.csv` and fix every row that isn't FOUND. Then re-run `code_counts.py themes` with `--quotes analysis/quotes_checked.csv`.

### 7. Readout (checkpoint 3)

Write `outputs/findings_draft.md` from `references/readout-template.md`: each theme with its essence, two to four paragraphs of interpretation with every interpretive sentence marked `[DRAFT]`, verified quotes with locations, and the cases that cut against it. Close with what the data can't support.

**Stop.** The researcher signs off on theme names and rewrites the interpretation. Record the sign-off in `analysis/decisions.md`.

### 8. Exports (optional)

For NVivo, ATLAS.ti, or MAXQDA:

```
python3 scripts/qda_export.py qdc <latest codebook> --out outputs/codebook_vN.qdc
python3 scripts/qda_export.py segments --coded analysis/coded/ --codebook <latest codebook> --out outputs/segments_vN.csv
```

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/prepare_transcripts.py` | Line numbers, speaker labels, personal-data flags, apply approved flags, stats |
| `scripts/codebook.py` | Check, latest, diff, record, and apply proposals; lists what to re-code |
| `scripts/sample.py` | Varied transcripts for the codebook draft; blind holdout for a second coder |
| `scripts/agreement.py` | Cohen's kappa per code, Krippendorff's alpha, misses and misfires |
| `scripts/code_counts.py` | Participants and segments behind each theme; single-case labels |
| `scripts/verify_quotes.py` | Every quote verbatim at its location and speaker |
| `scripts/qda_export.py` | REFI-QDA codebook (.qdc) and coded segments for QDA software |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/braun-clarke.md`: the six phases, the four decisions, topics versus themes, theme support.
- `references/study-files.md`: folder layout, decisions file, codebook, coded CSV, proposals, quotes, personal data.
- `references/validation.md`: the second coder, agreement bands and gates, the pilot, disclosure.
- `references/readout-template.md`: the findings draft.
- `references/agents/transcript-coder.md`, `references/agents/codebook-merger.md`, `references/agents/quote-verifier.md`, `references/agents/second-coder.md`: the worker steps, for runs without the plugin's agents.

## Never

- Code at scale with an unapproved codebook, or apply a codebook change the researcher didn't accept.
- Put a quote in a readout that isn't FOUND, or attribute words to a participant who didn't say them.
- Present a topic heading as a theme, or a single-case insight as a headline finding.
- Name a participant, or write the name key into the study folder.
- Write the reflexivity statement or decide the themes for the researcher.
