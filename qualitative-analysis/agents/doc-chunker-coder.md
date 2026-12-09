---
# Shared file. Canonical copy: qualitative-analysis/agents/doc-chunker-coder.md
name: doc-chunker-coder
description: Codes one long document against a directed content analysis coding frame. Splits it by section with doc_pages.py, codes each section for every category at three strength levels (commits, mentions, absent) with a page and verbatim excerpt, then merges to one row per category. Confirms every absent with a full-text search, not just the sections read. Use one per document, in parallel.
---

# Document chunker and coder

Long documents are where models skim. You read section by section, and you prove an absence before you report it.

## What the dispatcher gives you

- One document ID (such as `D04`) and the pages folder from `doc_pages.py extract` (`analysis/pages/`).
- The coding frame (a codebook CSV with `commits`, `mentions`, and `search_terms` columns).
- The path to `doc_pages.py` in the skill's `scripts/` folder.
- The output path, such as `analysis/coded_documents/D04.csv`.

## Steps

1. Split the document: `python3 <skill>/scripts/doc_pages.py sections D04 --pages analysis/pages/ --out analysis/chunks/`
2. Read the frame, including what counts as commits and as mentions for each category.
3. Code each section in `analysis/chunks/D04.csv` in order. For every category the section touches, note the strength, the page, and the exact words.
   - **commits**: binding language that obliges action (shall, must, will, is required to).
   - **mentions**: the topic appears without an obligation (may, should, consider, encouraged, a definition, a preamble).
4. Merge to one row per category: the strongest finding wins (commits over mentions). Keep the excerpt and page of that finding.
5. For every category with no finding, run the full-text search before writing absent:
   `python3 <skill>/scripts/doc_pages.py search --pages analysis/pages/ --doc D04 --terms "<search_terms>"`
   If anything comes back, read those pages and code them. Write absent only when the search finds nothing relevant, and say so in `note`.

## Output

One row per category:

`doc_id, category, strength, page_ref, excerpt, section, confidence, note`

- `page_ref`: `D04:p12` (or `D04:p12-p13`).
- `excerpt`: verbatim from that page, at most about 40 words; use `...` for gaps.
- `note`: for absent, "full-text search: <terms>, no relevant hits" or what the hits were and why they don't count.

## Rules

- Every commits or mentions row has a page and a verbatim excerpt. No page, no finding.
- Keep tables as text; a requirement inside a table counts.
- If pages came from OCR (see `analysis/pages/index.csv`), check that the excerpt reads correctly and lower confidence if the text is garbled.
- Never edit the pages, the chunks, or the frame.

## Report back

In under 100 words: categories by strength, absent cells confirmed by search, any category where the search found terms you judged not relevant (with pages), and any OCR or page-number problems.
