---
name: document-content-analysis
description: >
  Directed content analysis of policies, reports, regulations, contracts, and field notes
  against a coding frame (Hsieh and Shannon), producing a cross-document comparison table.
  Use when someone wants to compare documents on what they commit to, find which policies
  mention or ignore a topic, code long reports against categories, or analyze field notes
  against an observation protocol. Converts PDFs (with OCR for scans), DOCX, and text files to
  pages, codes each document section by section at three strength levels (commits, mentions,
  absent), cites a page and a verbatim excerpt for every finding, and confirms every absent
  cell with a full-text search.
metadata:
  version: "1.0.0"
---

# Document content analysis

Compare documents against a coding frame and produce a table that shows, for every document and category, whether the document commits to it, only mentions it, or is silent, with a page and verbatim excerpt for every finding and a full-text search behind every absence.

The method is in `references/directed-content-analysis.md`. File formats are in `references/study-files.md`. The coder's steps are in `references/agents/doc-chunker-coder.md`.

## Before you start

1. **Documents and question.** Put the documents in `raw/` (never edited). Ask the comparative question in one line, such as "Which state AI policies require human review of automated decisions?"
2. **Folder.** One study folder with `raw/`, `analysis/`, `outputs/`.
3. **Decisions.** The question, the documents and where they came from, the coding frame's source (a theory, a regulation, an observation protocol), the model, and the date, in `analysis/decisions.md`.

## Workflow

Scripts run from this skill's folder and need Python 3.9+, plus `pdfplumber` or `pypdf` for PDFs and Tesseract (`pytesseract`, `pypdfium2`) for scanned PDFs.

### 1. Convert to pages

```
python3 scripts/doc_pages.py extract raw/ --out analysis/pages/
```

Read `analysis/pages/index.csv`: pages per document, OCR pages, empty pages, warnings. Open two or three pages of any OCR or table-heavy document in `analysis/pages/<ID>.json` and compare with the source. If page references can't be trusted, fix the conversion before coding (a better PDF, OCR installed).

### 2. The coding frame (checkpoint 1)

Draft the coding frame as `analysis/codebook/codebook_v1.csv`: one row per category with a definition, include and exclude rules, `commits` and `mentions` guidance, `search_terms`, and an example with its page. Start from the source the decisions file names. Check it with `python3 scripts/codebook.py check analysis/codebook/codebook_v1.csv`.

**Stop.** The researcher approves the frame. Record it: `python3 scripts/codebook.py record analysis/codebook/ --by "<name>" --reason "<why>"` Use the version `python3 scripts/codebook.py latest analysis/codebook/` prints from here on..

### 3. Code each document

- **With the plugin's agents:** dispatch one `doc-chunker-coder` per document, in parallel, with the document ID, `analysis/pages/`, the latest frame, the path to `scripts/doc_pages.py`, and an output path `analysis/coded_documents/<ID>.csv`.
- **Without agents:** follow `references/agents/doc-chunker-coder.md` for each document in turn.

Each writes one row per category: `doc_id, category, strength, page_ref, excerpt, section, confidence, note`. Combine them into `analysis/coded_documents.csv`.

### 4. Check excerpts and build the table

```
python3 scripts/verify_quotes.py analysis/coded_documents.csv --pages analysis/pages/ --quote-col excerpt --location-col page_ref --out analysis/coded_documents_checked.csv
python3 scripts/doc_pages.py table --coded analysis/coded_documents.csv --frame <latest codebook> --pages analysis/pages/ --out outputs/comparison
```

`table` checks every commits and mentions excerpt on its cited page, re-runs the full-text search for every absent cell, and lists every cell to check. Resolve each one: correct the page, recode the cell, or note why a search hit doesn't count.

### 5. Page checks (checkpoint 2)

`python3 scripts/sample.py cells --coded outputs/comparison.csv --out analysis/page_checks.csv` draws 10% of cells, at least 10. **Stop.** A person opens the source page for each and fills `result` and `checked_by`. If several are wrong, fix the pattern (conversion or frame rules) and re-run the affected documents.

### 6. Report

Write `outputs/document_analysis_draft.md`: the question, the documents, the frame, the comparison table (`outputs/comparison.md`), a short summary per category (how many commit, mention, or are silent), excerpts for the commits cells the reader needs, how absences were confirmed, OCR documents, and the page-check result. Interpretation beyond what the documents say is marked `[DRAFT]`.

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/doc_pages.py` | Extract pages (OCR for scans, tables as text), split into sections, full-text search, comparison table |
| `scripts/codebook.py` | Check and record the coding frame versions |
| `scripts/verify_quotes.py` | Excerpts verbatim on their cited page |
| `scripts/sample.py` | 10% of cells, at least 10, for a person to check against the page |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/directed-content-analysis.md`: the frame, strength levels, conversion, sections, absence searches, the human check.
- `references/study-files.md`: folder layout and file formats.
- `references/agents/doc-chunker-coder.md`: the coder's steps, for runs without the plugin's agents.

## Never

- Record a commits or mentions finding without a page and a verbatim excerpt.
- Mark a cell absent without a full-text search of the whole document.
- Treat what a document says as evidence of what an organization does.
- Put the table in a report before the page checks are done.
