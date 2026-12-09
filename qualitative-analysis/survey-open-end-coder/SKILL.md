---
name: survey-open-end-coder
description: >
  Codebook coding of open-ended survey and NPS or CSAT responses at scale, with a blind
  second-coder agreement check before any percentage is reported. Use when someone has a CSV
  or spreadsheet of open-ended answers and wants them coded, categorized, counted, or broken
  down by segment, or asks what detractors or customers are saying in a survey. Drafts 8 to 20
  codes from a random 10% sample (100 to 300 responses), codes every response multi-label with
  a confidence flag and the respondent's words as justification, measures Cohen's kappa per
  code on a held-out sample, and reports percentages of respondents with the base.
metadata:
  version: "1.0.0"
---

# Survey open-end coder

Code every open-ended answer in a survey export against an approved codebook, check the coding against a blind second coder, and report counts that hold up: percentages of respondents, with the base, by segment.

The coding method and reporting rules are in `references/survey-coding.md`. The folder layout and file formats are in `references/study-files.md`. Agreement bands, gates, and disclosure are in `references/validation.md`.

## Before you start

1. **Consent and data.** Ask whether respondents agreed to their answers being processed by an AI tool, and whether the export includes personal data beyond the open ends. Drop columns the analysis doesn't need (names, emails) from the working copy.
2. **Folder.** One study folder with `raw/`, `prepared/`, `analysis/`, `outputs/`. The export goes in `raw/` and is never edited.
3. **Decisions.** The research question, the exact survey question, inductive or deductive (usually both), unit = whole answer, the segment columns to report by, and the minimum base (default 30). Write them, the model name, and the date to `analysis/decisions.md`.

## Workflow

Scripts run from this skill's folder and need only Python 3.9+ (`openpyxl` for .xlsx files).

### 1. Prepare the responses

```
python3 scripts/prepare_transcripts.py table raw/<export>.csv --out prepared/responses.csv --flags analysis/pii_flags.csv
```

It copies the table and flags emails, phone numbers, and likely names in the text column (it picks the column with the longest answers when the header is the question text; pass `--text-col` to choose). A person sets `approve` on each flag, then:

```
python3 scripts/prepare_transcripts.py apply --table prepared/responses.csv --flags analysis/pii_flags.csv --key-out <path outside the folder>
```

### 2. Draft the codebook (checkpoint 1)

1. `python3 scripts/sample.py draft --responses prepared/responses.csv --out analysis/draft_sample.csv`
2. Read the whole sample. Draft `analysis/codebook/codebook_v1.csv`: 8 to 20 codes plus `other`, each with a definition, include and exclude rules, and a verbatim example with its response ID. See `references/survey-coding.md` for the right level of detail.
3. `python3 scripts/codebook.py check analysis/codebook/codebook_v1.csv --min 8 --max 20 --require-other`
4. **Stop.** The researcher edits and approves the codebook. Record it: `python3 scripts/codebook.py record analysis/codebook/ --by "<name>" --reason "<why>"`. Use the version `python3 scripts/codebook.py latest analysis/codebook/` prints from here on.

### 3. Code every response

1. `python3 scripts/sample.py batches --responses prepared/responses.csv --size 200 --out-dir analysis/batches/`
2. **With the plugin's agents:** dispatch one `transcript-coder` per batch file, in batch mode, in parallel, with the codebook path, `analysis/decisions.md`, and an output path `analysis/coded/batch_001.csv` (and so on). **Without agents:** follow `references/agents/transcript-coder.md` for each batch in turn.
3. Check the output: every answered response has exactly one row; codes are from the codebook or `other`.

### 4. Review low-confidence and other rows (checkpoint 2)

List every row with `confidence` low or code `other` for the researcher. If `other` holds more than about 10% of responses, propose a new code (a proposals file, as in `references/study-files.md`), get it approved, apply it with `python3 scripts/codebook.py apply`, and re-code the affected rows.

### 5. Agreement check

1. `python3 scripts/sample.py holdout --coded analysis/coded/ --responses prepared/responses.csv --out analysis/holdout.csv` (30 responses or 10%, whichever is larger).
2. Dispatch the `second-coder` (or follow `references/agents/second-coder.md`) with the holdout file and the codebook only. It must not see the first labels.
3. `python3 scripts/agreement.py analysis/coded/ analysis/coded_second.csv --codebook <latest> --out analysis/agreement/ --text-from analysis/holdout.csv`
4. Mean kappa under 0.70: no counts. Tighten the codebook (codes under 0.60 first, using `analysis/agreement/disagreements.csv`), re-code, and re-check on a fresh holdout (new `--seed`). The researcher can accept a lower figure only in writing, recorded in `analysis/decisions.md`.

To see the output format, run the repo's synthetic sample: `python3 scripts/agreement.py examples/survey/human.csv examples/survey/claude.csv` compares `examples/survey/claude.csv` with the human reference `examples/survey/human.csv` for the responses in `examples/survey/responses.csv`.

### 6. Quotes and counts

1. Check every justification quote: `python3 scripts/verify_quotes.py analysis/coded/ --responses prepared/responses.csv --out analysis/coded_quotes_checked.csv`. Fix or drop any that aren't FOUND.
2. Count: `python3 scripts/code_counts.py counts --coded analysis/coded/ --responses prepared/responses.csv --by <segment> --agreement analysis/agreement/agreement.json --out outputs/counts.csv`. It refuses to run until the agreement gate passes.

### 7. Readout

Write `outputs/survey_findings_draft.md`: the question, the base and how blanks were handled, the agreement figure and sample, then findings as percentages of respondents with the base ("23% of detractors mentioned setup time (n = 212)"), each with one or two verified quotes by response ID. Say when a segment is too small to compare. Note that percentages don't sum to 100.

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/prepare_transcripts.py` | Copies the responses table and flags personal data; applies approved flags |
| `scripts/sample.py` | Draft sample (10%, 100 to 300), batches of 200, blind holdout (30 or 10%) |
| `scripts/codebook.py` | Check (8 to 20 codes plus other), latest, record, apply proposals |
| `scripts/agreement.py` | Cohen's kappa per code, Krippendorff's alpha, misses, misfires, gates |
| `scripts/verify_quotes.py` | Justification quotes verbatim in the response they cite |
| `scripts/code_counts.py` | Percentages of respondents with the base, by segment, behind the kappa gate |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/survey-coding.md`: decisions, sample rules, code granularity, coding at scale, reporting rules.
- `references/study-files.md`: folder layout and file formats.
- `references/validation.md`: second coder, agreement bands and gates, pilot, disclosure.
- `references/agents/transcript-coder.md`, `references/agents/second-coder.md`: the worker steps, for runs without the plugin's agents.

## Never

- Report a count before the agreement gate passes, or without its base.
- Report percentages of mentions as if they were percentages of respondents.
- Rank a segment that's under the minimum base.
- Let the second coder see the first coder's labels.
- Count blank or non-answers in the base.
