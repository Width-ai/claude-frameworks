# Directed content analysis of documents

Hsieh and Shannon describe three approaches to qualitative content analysis: conventional (categories from the data), directed (categories from a theory or a prior framework), and summative (counting and interpreting terms). Comparing documents against defined categories is directed content analysis: the coding frame comes first, and every document is read against it.

Documents are long, and the question is usually comparative: which policies commit to something, which only mention it, and which are silent. Long files are also where models skim, so the skill codes section by section and proves every absence with a full-text search.

## The coding frame

A codebook (`references/study-files.md`) with three extra columns:

| Column | What goes in it |
| :--- | :--- |
| commits | what binding language looks like for this category: shall, must, will provide, is required to |
| mentions | what non-binding language looks like: may, should, consider, encouraged, definitions, preambles |
| search_terms | words and phrases, separated by `;`, that a full-text search uses to confirm an absent cell |

Every category also has a definition, include and exclude rules, and an example with its page (`D02:p2`). Write search terms generously: synonyms, singular forms (the search also matches plurals), and the phrasing the documents actually use.

## Three strength levels

| Strength | Meaning | Example |
| :--- | :--- | :--- |
| commits | the document obliges action | "Agencies shall provide a human review of any automated decision that denies a benefit." |
| mentions | the topic appears without an obligation | "Agencies may consider human oversight where automated tools affect residents." |
| absent | the topic doesn't appear, confirmed by a full-text search | a search for the category's terms finds nothing relevant |

When a document has both, the strongest wins: one commits sentence makes the cell commits.

## Converting documents to pages

`scripts/doc_pages.py extract` writes the text of every page with its page number:

- Text PDFs: the text layer, with tables kept as rows of text (`a | b | c`), because a requirement inside a table counts.
- Scanned PDFs: OCR with Tesseract when it's installed. OCR pages are listed in `analysis/pages/index.csv`; check a few against the PDF before trusting page references. Pages with no text and no OCR are listed as empty.
- DOCX files have no page numbers, so each heading section becomes a numbered part. Say so in the table's notes.
- Field notes: text files with dated entries split at each date, so "the page" is the date and entry. The frame is the observation protocol.

If a page reference can't be trusted, the finding can't be either. Check the conversion on a few pages before coding.

## Section by section

`scripts/doc_pages.py sections` splits a document by headings (numbered sections, ALL CAPS headings, Markdown headings), at most about 6,000 characters each, with page ranges. The doc-chunker-coder codes every section for every category, then merges to one row per category.

## Absent means searched

An absent cell is confirmed by a full-text search of every page (`scripts/doc_pages.py search --doc <ID> --terms "<search_terms>"`), not by the sections a coder happened to read. `doc_pages.py table` re-runs the search for every absent cell and marks it for checking if any term appears. Sometimes the hit isn't relevant ("no one mentioned human review" in a field note): a person decides, and the note says why.

## The comparison table

`scripts/doc_pages.py table` builds the cross-document table (documents by categories) and a per-category summary (how many commit, mention, or are silent). It checks that every commits and mentions cell has a page and an excerpt that is verbatim on that page.

## The human check

Before the table goes into a report, a person reads the source page for 10% of cells, at least 10 (`scripts/sample.py cells`). They record whether the strength and page are right. A pattern of wrong pages usually means a conversion problem; a pattern of wrong strengths means the frame's commits and mentions rules need tightening.

## Reporting

- Report each cell as strength plus page: "commits (p2)". Quote the excerpt for commits and mentions cells when the reader needs the wording.
- Say how absences were confirmed, and list any OCR documents.
- Comparisons are about what the documents say, not what organizations do. A policy that commits on paper may not be implemented.
