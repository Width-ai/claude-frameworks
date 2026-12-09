---
name: grounded-theory-coder
description: >
  Grounded theory coding for academic qualitative studies: line-by-line open coding in batches
  of three to five transcripts, constant comparison, draft memos, axial coding into categories
  with properties and dimensions, an optional reliability check, exports for NVivo, ATLAS.ti,
  or MAXQDA, and a methods section that discloses how Claude was used. Use when a researcher,
  PhD student, or academic team wants to build theory from interviews or field notes, do open
  and axial coding, write memos, report inter-coder reliability, or prepare COREQ or SRQR
  reporting. Keeps a dated audit trail and leaves the core category, saturation, theory, and
  reflexivity to the researcher.
metadata:
  version: "1.0.0"
---

# Grounded theory coder

Support a grounded theory study the way peer review expects: dated codebook versions, memos, decisions, and a methods section that says exactly what Claude did and how it was checked. Claude codes and drafts; the researcher builds the theory.

The method and traditions are in `references/grounded-theory.md`. Reporting checklists and the methods draft are in `references/reporting-checklists.md`. Agreement and disclosure are in `references/validation.md`. File formats are in `references/study-files.md`.

## Before you start

1. **Ethics scope.** Ask whether the ethics approval and consent forms cover processing by an AI tool, and which Claude plan the institution requires. If not covered, stop: the study needs an amendment first.
2. **Tradition.** Ask which tradition the study follows: classic (Glaser), Straussian (Strauss and Corbin), or constructivist (Charmaz). It changes the coding stages and whether reliability is measured.
3. **Reliability.** Ask whether the design calls for inter-coder agreement. Some traditions reject it; don't assume either way.
4. **Folder and decisions.** One study folder with `raw/`, `prepared/`, `analysis/`, `outputs/`. Write the research question, tradition, reliability decision, unit (line by line), model, and date to `analysis/decisions.md`.

## Workflow

Scripts run from this skill's folder and need only Python 3.9+.

### 1. Prepare

```
python3 scripts/prepare_transcripts.py prepare raw/ --out prepared/ --flags analysis/pii_flags.csv
```

A person approves every personal-data flag; then `python3 scripts/prepare_transcripts.py apply --prepared prepared/ --flags analysis/pii_flags.csv --key-out <path outside the folder>`. Field notes in .txt or .md prepare the same way.

### 2. Plan the batches

`python3 scripts/sample.py groups --prepared prepared/ --size 4 --out analysis/batches.csv` makes batches of three to five. If the researcher is sampling theoretically, they give the order (`--order`) or choose the next batch after each round.

### 3. Each round: open coding, memos, review

For each batch:

1. **Open coding.** Dispatch one `transcript-coder` per transcript in inductive mode, unit = line, with the latest codebook (`python3 scripts/codebook.py latest analysis/codebook/`; for the first batch there's none, so the coder works from candidate codes only). Constructivist studies: codes as gerunds. Without agents, follow `references/agents/transcript-coder.md` for each transcript.
2. **Codebook version.** Collect the candidate codes; draft the next codebook version (definition, include, exclude, example with location, for every code kept). **Stop** for the researcher to edit it, then record it with `python3 scripts/codebook.py record analysis/codebook/ --by "<name>" --reason "<what this batch changed>"`.
3. **Memos.** Dispatch the `memo-writer` (or follow `references/agents/memo-writer.md`) to draft memos in `analysis/memos/`, each marked DRAFT, comparing this batch's codes with earlier ones.
4. **Researcher review (checkpoint).** The researcher reviews the codes and memos and decides the next batch. Record the decision and the date in `analysis/decisions.md`.

### 4. Axial or focused coding

Draft categories with properties and dimensions as a proposals file (`references/study-files.md`): `change` add for each new category (with `properties` and `dimensions`), and `change` redefine with `parent` to place codes under it. **Stop** for the researcher to decide each row, then:

```
python3 scripts/codebook.py apply analysis/codebook/ --proposals analysis/proposals_axial1.csv --coded analysis/coded/ --by "<name>"
```

Placing codes under categories doesn't need re-coding; rule changes do, and the command lists those transcripts.

### 5. Reliability, only if the design calls for it

1. `python3 scripts/sample.py holdout --coded analysis/coded/ --transcripts prepared/ --rate 0.25 --out analysis/holdout.csv` (20 to 30% of segments).
2. Dispatch the `second-coder` (or follow `references/agents/second-coder.md`) with the holdout file and the codebook only.
3. `python3 scripts/agreement.py analysis/coded/ analysis/coded_second.csv --codebook <latest> --out analysis/agreement/ --text-from analysis/holdout.csv`. It reports Cohen's kappa per code and Krippendorff's alpha.

### 6. Check quotes and export

1. `python3 scripts/verify_quotes.py analysis/coded/ --transcripts prepared/ --out analysis/coded_quotes_checked.csv`, plus any quotes file for the paper. Fix everything that isn't FOUND.
2. Export for the researcher's QDA software:
   - `python3 scripts/qda_export.py qdc <latest> --out outputs/codebook_vN.qdc` (REFI-QDA codebook for NVivo, ATLAS.ti, MAXQDA)
   - `python3 scripts/qda_export.py codes <latest> --out outputs/codes_vN.csv`
   - `python3 scripts/qda_export.py segments --coded analysis/coded/ --codebook <latest> --out outputs/segments_vN.csv`

### 7. Methods draft and reporting checklist

Write `outputs/methods_draft.md` and `outputs/reporting_checklist.md` following `references/reporting-checklists.md`: the model and dates, what Claude did, what the researchers did, how it was checked (kappa and sample if run, quote checks), and data handling. Leave reflexivity, the core category, and saturation for the researcher, marked as such.

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/prepare_transcripts.py` | Line numbers, speaker labels, personal-data flags |
| `scripts/sample.py` | Batches of three to five transcripts; blind holdout of 20 to 30% of segments |
| `scripts/codebook.py` | Dated versions, change log, categories with properties and dimensions |
| `scripts/agreement.py` | Cohen's kappa per code and Krippendorff's alpha |
| `scripts/verify_quotes.py` | Quotes verbatim at their location and speaker |
| `scripts/qda_export.py` | REFI-QDA codebook (.qdc), codes CSV, coded segments CSV |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/grounded-theory.md`: traditions, rounds, open coding, memos, axial coding, what stays with the researcher.
- `references/reporting-checklists.md`: COREQ and SRQR domains, the checklist table, the methods draft.
- `references/validation.md`: second coder, agreement bands, disclosure.
- `references/study-files.md`: folder layout and file formats.
- `references/agents/transcript-coder.md`, `references/agents/memo-writer.md`, `references/agents/second-coder.md`: the worker steps, for runs without the plugin's agents.

## Never

- Name a core category, claim saturation, or write the theory.
- Draft the reflexivity statement.
- Run inter-coder agreement without asking, or report it without the sample size.
- Present a memo as the researcher's: Claude's memos stay marked DRAFT until the researcher rewrites them.
- Overwrite a codebook version or a memo.
