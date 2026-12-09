# Shared module. Canonical copy: qualitative-analysis/document-content-analysis/scripts/doc_pages.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Documents as pages: extract text with page numbers, split into sections, search, and build the table.

  extract   PDF, DOCX, TXT, MD, and HTML files -> analysis/pages/<ID>.json, one entry per page, plus
            index.csv. PDF pages with no text layer go through OCR (Tesseract) when it's installed;
            tables are kept as text rows. DOCX files have no pages, so each heading section is a
            numbered part. Text files split at form feeds, else at dated entries (field notes: the
            page is the date and entry), else at headings.
  sections  Splits one document into sections (by headings, at most --max-chars each) with their page
            ranges, for the doc-chunker-coder: analysis/chunks/<ID>.csv.
  search    Full-text search of every page for a category's search terms. An "absent" cell is
            confirmed by this search, not by the chunks a coder happened to read.
  table     Builds the cross-document comparison from the merged coding (one row per document and
            category: strength commits, mentions, or absent; page_ref; excerpt). Checks each excerpt
            on its cited page, re-runs the search for every absent cell, and writes comparison.md
            and comparison.csv.

Usage:
  python3 doc_pages.py extract docs/ --out analysis/pages/
  python3 doc_pages.py sections D04 --pages analysis/pages/ --out analysis/chunks/
  python3 doc_pages.py search --pages analysis/pages/ --terms "human review;human oversight;appeal" [--doc D04]
  python3 doc_pages.py table --coded analysis/coded_documents.csv --frame analysis/codebook/codebook_v1.csv \\
      --pages analysis/pages/ --out outputs/comparison
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

STRENGTHS = ("commits", "mentions", "absent")
RANK = {"commits": 3, "mentions": 2, "absent": 1, "": 0}
MIN_TEXT = 25
HEADING = re.compile(r"^\s*(?:#{1,6}\s+\S.*|(?:section|article|part|chapter)\s+[\dIVXLC]+\b.*|"
                     r"\d+(?:\.\d+){0,3}\.?\s+[A-Z][^.]{2,90}|[A-Z][A-Z0-9 ,&/\-]{4,80})\s*$", re.IGNORECASE)
DATED = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})\b")


def ocr_page(pdf_path, index):
    try:
        import pypdfium2 as pdfium
        import pytesseract
    except ImportError:
        return None
    try:
        page = pdfium.PdfDocument(str(pdf_path))[index]
        image = page.render(scale=200 / 72).to_pil()
        return pytesseract.image_to_string(image)
    except Exception:  # noqa: BLE001 - OCR is best effort; the page is reported as empty
        return None


def pdf_pages(path):
    pages = []
    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                tables = []
                try:
                    for table in page.extract_tables():
                        tables += [" | ".join((c or "").strip() for c in row) for row in table if row and any(row)]
                except Exception:  # noqa: BLE001
                    pass
                if tables:
                    text += "\n[table]\n" + "\n".join(tables)
                pages.append([text, "text"])
    except ImportError:
        try:
            from pypdf import PdfReader
        except ImportError:
            sys.exit("Reading PDFs needs pdfplumber or pypdf (pip install pdfplumber).")
        pages = [[p.extract_text() or "", "text"] for p in PdfReader(str(path)).pages]
    for i, page in enumerate(pages):
        if len(page[0].strip()) < MIN_TEXT:
            text = ocr_page(path, i)
            if text and len(text.strip()) >= MIN_TEXT:
                pages[i] = [text, "ocr"]
            else:
                pages[i] = [page[0], "empty"]
    return pages


def docx_pages(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    parts, current = [], []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<w:tab/>", "\t", para))).strip()
        if not text:
            continue
        is_heading = re.search(r'<w:pStyle w:val="(?:Heading|Title)', para) is not None
        if is_heading and current:
            parts.append(["\n".join(current), "docx part"])
            current = []
        current.append(text)
    if current:
        parts.append(["\n".join(current), "docx part"])
    return parts


def text_pages(path):
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        raw = html.unescape(re.sub(r"<[^>]+>", "\n", re.sub(r"(?is)<(script|style).*?</\1>", "", raw)))
    if "\f" in raw:
        return [[p, "text"] for p in raw.split("\f")]
    lines = raw.splitlines()
    for rule in (DATED, re.compile(r"^\s*#{1,3}\s+\S")):
        starts = [i for i, line in enumerate(lines) if rule.match(line)]
        if len(starts) >= 2:
            starts = ([0] if starts[0] > 0 and any(l.strip() for l in lines[:starts[0]]) else []) + starts
            bounds = starts + [len(lines)]
            label = "entry" if rule is DATED else "part"
            return [["\n".join(lines[a:b]), label] for a, b in zip(bounds, bounds[1:])]
    return [[raw, "text"]]


def cmd_extract(args):
    files = sorted(p for p in Path(args.docs).iterdir() if p.suffix.lower() in (".pdf", ".docx", ".txt", ".md", ".html", ".htm"))
    if not files:
        sys.exit(f"No PDF, DOCX, TXT, MD, or HTML files in {args.docs}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for n, path in enumerate(files, start=1):
        doc_id = f"{args.prefix}{n:02d}"
        ext = path.suffix.lower()
        pages = pdf_pages(path) if ext == ".pdf" else docx_pages(path) if ext == ".docx" else text_pages(path)
        record = {"doc_id": doc_id, "source": path.name,
                  "page_kind": "pdf page" if ext == ".pdf" else ("dated entry" if pages and pages[0][1] == "entry" else "part"),
                  "pages": []}
        for i, (text, method) in enumerate(pages, start=1):
            entry = {"page": i, "method": method, "text": text.strip()}
            m = DATED.match(text) if method == "entry" else None
            if m:
                entry["label"] = m.group(1)
            record["pages"].append(entry)
        (out / f"{doc_id}.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        ocr = sum(1 for p in record["pages"] if p["method"] == "ocr")
        empty = [str(p["page"]) for p in record["pages"] if p["method"] == "empty"]
        warnings = []
        if ocr:
            warnings.append(f"{ocr} OCR pages: check a few against the PDF before trusting page references")
        if empty:
            warnings.append(f"no text on pages {', '.join(empty[:10])}" + (" (install Tesseract for OCR)" if ext == ".pdf" else ""))
        if ext == ".docx":
            warnings.append("DOCX has no page numbers; references are to heading parts")
        index.append({"doc_id": doc_id, "file": path.name, "pages": len(pages), "ocr_pages": ocr, "empty_pages": len(empty),
                      "chars": sum(len(p["text"]) for p in record["pages"]), "page_kind": record["page_kind"],
                      "warnings": "; ".join(warnings)})
    qa.write_table(out / "index.csv", index)
    print(f"{'ID':5} {'file':38} {'pages':>5} {'ocr':>4} {'empty':>5}  warnings")
    for row in index:
        print(f"{row['doc_id']:5} {row['file'][:38]:38} {row['pages']:>5} {row['ocr_pages']:>4} {row['empty_pages']:>5}  {row['warnings']}")
    print(f"Wrote {len(index)} documents to {out}/ (index.csv lists them).")


def load_doc(pages_dir, doc_id):
    path = Path(pages_dir) / f"{doc_id}.json"
    if not path.exists():
        sys.exit(f"No {path}. Run extract first.")
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_sections(args):
    doc = load_doc(args.pages, args.doc)
    sections, current = [], None
    for page in doc["pages"]:
        for line in page["text"].splitlines():
            if HEADING.match(line) and len(line.strip()) < 100:
                if current and current["text"].strip():
                    sections.append(current)
                current = {"heading": line.strip().lstrip("#").strip(), "page_start": page["page"], "page_end": page["page"], "text": ""}
            if current is None:
                current = {"heading": "(start)", "page_start": page["page"], "page_end": page["page"], "text": ""}
            if len(current["text"]) + len(line) > args.max_chars and current["text"].strip():
                sections.append(current)
                current = {"heading": current["heading"] + " (cont.)", "page_start": page["page"], "page_end": page["page"], "text": ""}
            current["text"] += line + "\n"
            current["page_end"] = page["page"]
    if current and current["text"].strip():
        sections.append(current)
    rows = [{"doc_id": args.doc, "chunk_id": f"{args.doc}-c{i:03d}", "heading": s["heading"][:120],
             "page_start": s["page_start"], "page_end": s["page_end"], "chars": len(s["text"]), "text": s["text"].strip()}
            for i, s in enumerate(sections, start=1)]
    out = Path(args.out) / f"{args.doc}.csv"
    qa.write_table(out, rows, ["doc_id", "chunk_id", "heading", "page_start", "page_end", "chars", "text"])
    kind = {"pdf page": "pages", "dated entry": "dated entries"}.get(doc.get("page_kind"), "parts")
    print(f"{args.doc} ({doc['source']}): {len(rows)} sections over {len(doc['pages'])} {kind}. Wrote {out}")


def search(pages_dir, terms, doc_id=None):
    hits = []
    paths = [Path(pages_dir) / f"{doc_id}.json"] if doc_id else sorted(Path(pages_dir).glob("*.json"))
    # Whole words in the normalized text, allowing a plural: "appeal" finds "appeals", not "appealing".
    patterns = [(t, re.compile(r"\b" + re.escape(qa.match_key(t)) + r"s?\b")) for t in terms if qa.match_key(t)]
    for path in paths:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for page in doc["pages"]:
            text_key = qa.match_key(page["text"])
            for term, rx in patterns:
                m = rx.search(text_key)
                if m:
                    snippet = text_key[max(0, m.start() - 80):m.end() + 80]
                    hits.append({"doc_id": doc["doc_id"], "page": page["page"], "term": term, "snippet": snippet})
    return hits


def cmd_search(args):
    terms = [t.strip() for t in re.split(r"[;|]", args.terms) if t.strip()]
    hits = search(args.pages, terms, args.doc)
    for h in hits[:args.limit]:
        print(f"{h['doc_id']}:p{h['page']}  [{h['term']}]  ...{h['snippet']}...")
    docs = sorted({h["doc_id"] for h in hits})
    print(f"{len(hits)} hits in {len(docs)} documents" + (f": {', '.join(docs)}" if docs else "") +
          (f" (showing {args.limit})" if len(hits) > args.limit else ""))


def cmd_table(args):
    frame = qa.read_table(args.frame)
    cats = [qa.norm_code(r["code"]) for r in frame if r.get("code")]
    terms = {qa.norm_code(r["code"]): [t.strip() for t in re.split(r"[;|]", r.get("search_terms", "")) if t.strip()] for r in frame}
    docs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(args.pages).glob("*.json"))}
    coded = qa.read_table(args.coded)
    cells = {}
    for r in coded:
        key = (r.get("doc_id", ""), qa.norm_code(r.get("category", "")))
        strength = (r.get("strength") or "").strip().lower()
        if strength not in STRENGTHS:
            print(f"warning: {key[0]} / {key[1]}: strength {strength!r} isn't commits, mentions, or absent", file=sys.stderr)
        if RANK.get(strength, 0) > RANK.get(cells.get(key, {}).get("strength", ""), 0):
            cells[key] = {**r, "strength": strength}
    rows, flags = [], []
    for doc_id in sorted(docs):
        for cat in cats:
            c = cells.get((doc_id, cat))
            status, note = "ok", ""
            if not c:
                status, note = "not coded", "no row for this document and category"
                c = {"strength": "", "page_ref": "", "excerpt": ""}
            elif c["strength"] in ("commits", "mentions"):
                loc = qa.parse_location(c.get("page_ref", ""))
                parts = qa.fragments(c.get("excerpt", ""))
                if not loc or not parts:
                    status, note = "check", "needs a page reference and a verbatim excerpt"
                else:
                    pages = {p["page"]: p["text"] for p in docs[doc_id]["pages"]}
                    key = qa.match_key(" ".join(pages.get(n, "") for n in range(loc[2], loc[3] + 1)))
                    if not qa.contains_in_order(key, parts):
                        whole = qa.match_key(" ".join(pages.values()))
                        status = "check"
                        note = "excerpt is in the document but not on the cited page" if qa.contains_in_order(whole, parts) \
                            else "excerpt not found verbatim in the document"
            elif c["strength"] == "absent":
                if not terms.get(cat):
                    status, note = "check", "absent, but the frame has no search_terms to confirm it"
                else:
                    hits = search(args.pages, terms[cat], doc_id)
                    if hits:
                        pages = sorted({h["page"] for h in hits})
                        status, note = "check", f"absent, but search terms appear on p{', p'.join(map(str, pages[:6]))}"
                    else:
                        note = f"confirmed by full-text search ({'; '.join(terms[cat])})"
            rows.append({"doc_id": doc_id, "source": docs[doc_id]["source"], "category": cat, "strength": c["strength"],
                         "page_ref": c.get("page_ref", ""), "excerpt": c.get("excerpt", ""), "status": status, "note": note})
            if status != "ok":
                flags.append(rows[-1])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    qa.write_table(out.with_suffix(".csv"), rows, ["doc_id", "source", "category", "strength", "page_ref", "excerpt", "status", "note"])
    md = ["| Document | " + " | ".join(c.replace("_", " ") for c in cats) + " |", "| :--- |" + " :--- |" * len(cats)]
    for doc_id in sorted(docs):
        cols = []
        for cat in cats:
            r = next(x for x in rows if x["doc_id"] == doc_id and x["category"] == cat)
            loc = qa.parse_location(r["page_ref"])
            page = f" (p{loc[2]}{'-' + str(loc[3]) if loc and loc[3] != loc[2] else ''})" if loc else ""
            mark = " **check**" if r["status"] != "ok" else ""
            cols.append(f"{r['strength'] or 'not coded'}{page}{mark}")
        md.append(f"| {doc_id} {docs[doc_id]['source']} | " + " | ".join(cols) + " |")
    md += ["", "| Category | Commits | Mentions | Absent |", "| :--- | ---: | ---: | ---: |"]
    for cat in cats:
        n = {s: sum(1 for r in rows if r["category"] == cat and r["strength"] == s) for s in STRENGTHS}
        md.append(f"| {cat.replace('_', ' ')} | {n['commits']} | {n['mentions']} | {n['absent']} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\nWrote {out.with_suffix('.md')} and {out.with_suffix('.csv')}.")
    if flags:
        print(f"{len(flags)} cells to check before the table goes in a report:")
        for f in flags[:30]:
            print(f"  {f['doc_id']} / {f['category']}: {f['status']}: {f['note']}")
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract")
    p.add_argument("docs")
    p.add_argument("--out", default="analysis/pages")
    p.add_argument("--prefix", default="D")
    p = sub.add_parser("sections")
    p.add_argument("doc")
    p.add_argument("--pages", default="analysis/pages")
    p.add_argument("--max-chars", type=int, default=6000)
    p.add_argument("--out", default="analysis/chunks")
    p = sub.add_parser("search")
    p.add_argument("--pages", default="analysis/pages")
    p.add_argument("--terms", required=True)
    p.add_argument("--doc")
    p.add_argument("--limit", type=int, default=40)
    p = sub.add_parser("table")
    p.add_argument("--coded", required=True)
    p.add_argument("--frame", required=True)
    p.add_argument("--pages", default="analysis/pages")
    p.add_argument("--out", default="outputs/comparison")
    args = parser.parse_args(argv)
    return {"extract": cmd_extract, "sections": cmd_sections, "search": cmd_search, "table": cmd_table}[args.command](args) or 0


if __name__ == "__main__":
    sys.exit(main())
