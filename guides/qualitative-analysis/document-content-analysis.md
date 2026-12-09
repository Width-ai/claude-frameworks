# Document Content Analysis | Compare Policies and Reports with Claude: Commits, Mentions, or Absent, with Page Citations

**Skill folder:** [`qualitative-analysis/document-content-analysis/`](../../qualitative-analysis/document-content-analysis/)

Ask Claude to *"compare these fourteen state AI policies on human review of automated decisions"* and it applies Hsieh and Shannon's directed content analysis: it converts every document to pages (with OCR for scans), codes each one section by section against your coding frame at three strength levels (commits, mentions, absent), cites a page and a verbatim excerpt for every finding, and confirms every "absent" with a full-text search before building a cross-document comparison table.

Long documents are where models skim. This skill reads section by section, checks every excerpt on its cited page, and won't call a document silent on a topic until a search of every page agrees.

---

## What it's used for

- **Policy comparisons.** Which policies commit to something ("agencies shall provide"), which only mention it ("agencies may consider"), and which are silent.
- **Report and contract reviews.** Coding long reports, regulations, or contracts against a set of categories, with page references a reviewer can check.
- **Field notes.** Coding observation notes against your protocol, where the "page" is the date and entry.
- **Tables for reports.** A comparison table with a per-category summary, after a person has checked 10% of the cells against the source.

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. Parallel coding needs the plugin. |
| **Use it by** | Asking in plain English, such as *"which of these policies require human review?"*, or naming the skill |
| **You provide** | Documents (PDF, DOCX, TXT, MD, HTML) and the comparative question, or a coding frame |
| **You get** | `analysis/pages/`, coded rows per document, `outputs/comparison.md` and `comparison.csv`, page checks, and a report draft |
| **Tools it uses** | Code execution (Python; `pdfplumber` or `pypdf` for PDFs, Tesseract for scans) |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Documents and your question"] --> B["doc_pages.py extract<br/>pages, OCR for scans, tables as text"]
    B --> C{"You approve the coding frame<br/>commits, mentions, search terms"}
    C --> D["doc-chunker-coder, one per document<br/>section by section"]
    D --> E["Absent cells confirmed by full-text search"]
    E --> F["doc_pages.py table<br/>excerpts checked on their page"]
    F --> G{"You check 10% of cells, at least 10"}
    G --> H["Comparison table and report draft"]
```

### Step 1: Convert to pages

`doc_pages.py extract` writes every page's text with its page number. Scanned PDFs go through OCR, and tables are kept as text rather than dropped. If a page reference can't be trusted, the finding can't be either, so check the conversion on a few pages first.

### Step 2: The coding frame

The frame lists each category with a definition, what counts as commits (binding language) and as mentions (non-binding language), and the search terms that confirm an absence. You approve it before coding.

### Step 3: Code section by section

With the plugin, one doc-chunker-coder per document splits it by section, codes each section, and merges to one row per category: the strongest finding wins. Every commits or mentions row has a page and a verbatim excerpt. Every absent row is backed by a full-text search of the whole document.

### Step 4: Table and checks

`doc_pages.py table` builds the documents-by-categories table and a per-category summary, checks each excerpt on its cited page, and re-runs the search for every absent cell. A hit means a person decides: sometimes the term is there but irrelevant, like a field note saying no one mentioned the topic. Then a person reads the source page for 10% of cells, at least 10.

A sample table row from the repo's tests: one state's policy reads *commits (p2)* for human review, with the excerpt "Agencies shall provide a human review of any automated decision that denies a benefit"; another reads *mentions (p2)*, "Agencies may consider human oversight"; a third is *absent*, confirmed by searching every page for the frame's terms.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | The workflow and the two checkpoints | Every time the skill runs |
| `references/directed-content-analysis.md` | The frame, strength levels, conversion, sections, absence searches, page checks | Before the frame and during coding |
| `references/study-files.md` | Folder layout and file formats | When writing any file |
| `references/agents/doc-chunker-coder.md` | The coder's steps | Without the plugin's agents |
| `scripts/doc_pages.py` | Extract, sections, search, table | Every step |
| `scripts/codebook.py` | Frame versions | Step 2 |
| `scripts/verify_quotes.py` | Excerpts verbatim on their page | Step 4 |
| `scripts/sample.py` | 10% of cells for page checks | Step 4 |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** Hsieh and Shannon's directed content analysis, and the page-cited extraction Width.ai uses in its legal and insurance document work.

---

## Setup

Plan on about 10 minutes.

### 1. Install the skill

**As the plugin (recommended):** in Claude Code, `/plugin marketplace add Width-ai/claude-frameworks` then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Skill only:** zip the `qualitative-analysis/document-content-analysis` folder and upload it under **Customize → Skills**, copy it into `~/.claude/skills/`, or run `npx skills add Width-ai/claude-frameworks --skill document-content-analysis --global`.

### 2. Install OCR if you have scans (Claude Code)

`pip install pdfplumber pypdfium2 pytesseract` and install Tesseract (`brew install tesseract` on a Mac). Without it, scanned pages are listed as empty.

### 3. Test it

Put three or four policies in `raw/` and send: *"Run document-content-analysis on this folder. Which policies require human review of automated decisions, and which require a public inventory of systems?"*

---

## Using it

| Ask for | What you get |
|---|---|
| *"Compare these policies on X and Y"* | A frame for your approval, then the comparison table |
| *"Which documents are silent on X?"* | Absent cells, each confirmed by a full-text search |
| *"Show me the exact wording for every commitment"* | Commits cells with page and excerpt |
| *"Code my field notes against the observation protocol"* | A table by date and entry instead of page |

Tips for better results:

- Write generous search terms in the frame: synonyms and the phrasing the documents actually use.
- Check the conversion of one OCR document before coding the rest.
- Keep the question comparative and specific. "Human review of automated decisions that deny benefits" codes better than "AI governance".

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Pages show as empty | Scanned PDF without OCR installed. Install Tesseract, or get a text PDF |
| An excerpt isn't found on its page | The coder cited the wrong page, or OCR garbled the text. The table says which |
| An absent cell is marked for checking | A search term appears in the document. Read the page; recode or note why it doesn't count |
| DOCX page numbers look wrong | DOCX files have no pages; references are to heading parts, and the table notes say so |

---

## Further reading from Width.ai

- [What Is Intelligent Document Processing (IDP)](https://www.width.ai/post/what-is-intelligent-document-processing-idp): the stages of a document pipeline and where each one fails.
- [Information Extraction from Legal Documents](https://www.width.ai/post/information-extraction-legal-documents): OCR, layout, and language models together on legal documents.
- [Contract Summarization Using LLMs](https://www.width.ai/post/contract-summarization-using-llms): summaries of long documents that stay tied to the original text.

Need document analysis built around your frames and sources? [Talk to Width.ai](https://www.width.ai/contact).
