"""Spreadsheets in a claim file: .xlsx, .xlsm, .xls, and .csv.

Each sheet becomes a clean table (CSV) and a page of text, so it can be searched and quoted like
any other document. The sheet's kind is detected from its header row: contents inventory,
estimate lines, payment ledger, invoice lines, or other. Column totals are computed here, and
the sheet is checked for blank required cells, repeated rows, total rows that don't match the
rows above them, and formula cells that have no saved value.

Usage (normally run by run_pipeline.py):
  python3 spreadsheet_processor.py FILE [--json]
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402

SHEET_EXTS = (".xlsx", ".xlsm", ".xls", ".csv", ".tsv")
SUM_COLUMNS = r"cost|price|amount|value|rcv|acv|total|paid|tax|deprec|o\s*&\s*p|qty|quantity|due|balance|charge"
NOT_SUM_COLUMNS = r"number|#|\bno\.?$|\bid\b|zip|phone|\bage\b|year|date|%|percent|rate"
MAX_TEXT_ROWS = 400   # rows written into the page text; the CSV always has every row

KINDS = {  # kind: (required header patterns, supporting patterns, minimum supporting matches)
    "estimate_lines": ([r"desc|item"], [r"^qty$|quantity", r"rcv|replacement cost", r"acv|actual cash", r"deprec",
                                        r"unit\s*(?:price|cost)|^price$", r"o\s*&\s*p", r"^unit$|uom"], 3),
    "contents_inventory": ([r"desc|item"], [r"\bage\b|years|purchase", r"original|replacement|cost|price|value",
                                            r"qty|quantity", r"brand|model|make", r"room|location", r"receipt"], 2),
    "payment_ledger": ([r"amount|paid|payment"], [r"date", r"payee|paid to", r"check|eft|ach|reference",
                                                  r"coverage|type"], 2),
    "invoice_lines": ([r"desc|service|item"], [r"invoice", r"rate|price", r"hours|qty|quantity", r"amount|total"], 2),
}
KIND_CLASS = {"estimate_lines": "estimate", "contents_inventory": "contents_inventory",
              "payment_ledger": "payment_record", "invoice_lines": "invoice"}
REQUIRED = {  # columns that should be filled on every row, by kind
    "contents_inventory": [r"desc|item", r"qty|quantity", r"\bage\b|years|purchase", r"replacement|rcv"],
    "estimate_lines": [r"desc|item", r"qty|quantity"],
    "payment_ledger": [r"date", r"amount|paid|payment"],
}


def _cell_text(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if hasattr(value, "isoformat"):
        return value.isoformat()[:10] if getattr(value, "hour", 0) == 0 else value.isoformat()
    return str(value).strip()


def read_workbook(path):
    """[(sheet name, rows, formula cells without saved values)]."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".csv", ".tsv"):
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel_tab if ext == ".tsv" else csv.excel
        return [(path.stem, [list(r) for r in csv.reader(io.StringIO(raw), dialect)], [])]
    if ext == ".xls":
        xlrd = cd._module("xlrd")
        if not xlrd:
            raise RuntimeError("Reading .xls files needs xlrd: pip install xlrd")
        book = xlrd.open_workbook(str(path))
        return [(s.name, [s.row_values(i) for i in range(s.nrows)], []) for s in book.sheets()]
    openpyxl = cd._module("openpyxl")
    if not openpyxl:
        raise RuntimeError("Reading Excel files needs openpyxl: pip install openpyxl")
    values = openpyxl.load_workbook(path, data_only=True)
    formulas = openpyxl.load_workbook(path, data_only=False)
    sheets = []
    for sheet in values.worksheets:
        rows = [list(r) for r in sheet.iter_rows(values_only=True)]
        missing = []
        fsheet = formulas[sheet.title]
        for row in fsheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    if sheet[cell.coordinate].value is None:
                        missing.append(cell.coordinate)
        sheets.append((sheet.title, rows, missing))
    return sheets


def _trim(rows):
    rows = [[_cell_text(c) for c in row] for row in rows]
    while rows and not any(rows[-1]):
        rows.pop()
    width = max((max((i + 1 for i, c in enumerate(r) if c), default=0) for r in rows), default=0)
    return [r[:width] + [""] * (width - len(r[:width])) for r in rows]


def find_header(rows):
    """Index of the header row: the row in the first 20 with the most text cells that names known columns."""
    best, best_score = None, 0
    patterns = {p for spec in KINDS.values() for group in spec[:2] for p in group}
    for i, row in enumerate(rows[:20]):
        texts = [c.lower() for c in row if c and not re.fullmatch(r"[\d.,$()%-]+", c)]
        if len(texts) < 2:
            continue
        score = len(texts) + 2 * sum(1 for t in texts if any(re.search(p, t) for p in patterns))
        if score > best_score:
            best, best_score = i, score
    return best


def detect_kind(header):
    cells = [c.lower() for c in header if c]
    best, best_hits = "other", 0
    for kind, (required, support, minimum) in KINDS.items():
        if not all(any(re.search(p, c) for c in cells) for p in required):
            continue
        hits = sum(1 for p in support if any(re.search(p, c) for c in cells))
        if hits >= minimum and hits > best_hits:
            best, best_hits = kind, hits
    return best


def _column(header, pattern):
    for i, cell in enumerate(header):
        if cell and re.search(pattern, cell.lower()):
            return i
    return None


def analyze_sheet(name, rows, missing_formulas):
    rows = _trim(rows)
    info = {"name": name, "kind": "other", "rows": 0, "header": [], "totals": {}, "blank_cells": {},
            "repeated_rows": [], "total_rows": [], "missing_formula_values": missing_formulas[:20], "notes": []}
    if not rows:
        info["notes"].append("Empty sheet.")
        return info, []
    h = find_header(rows)
    if h is None:
        info["notes"].append("No header row found; the table is saved as-is.")
        return info, rows
    header = [c or f"column_{i + 1}" for i, c in enumerate(rows[h])]
    info["header_row"], info["header"], info["kind"] = h + 1, header, detect_kind(rows[h])
    data, total_rows = [], []
    for offset, row in enumerate(rows[h + 1:], start=h + 2):
        if not any(row):
            continue
        first = " ".join(c for c in row[:3] if c).lower()
        if re.match(r"^(?:grand )?(?:sub)?totals?\b", first):
            total_rows.append((offset, row))
            continue
        data.append((offset, row))
    info["rows"] = len(data)
    numeric = {}
    for col, title in enumerate(header):
        lowered = title.lower()
        if not re.search(SUM_COLUMNS, lowered) or re.search(NOT_SUM_COLUMNS, lowered):
            continue
        values = [cd.parse_money(r[col]) for _, r in data if col < len(r) and r[col] != ""]
        nums = [v for v in values if v is not None]
        if nums and len(nums) >= 0.6 * len(values):
            numeric[col] = round(sum(nums), 2)
            info["totals"][title] = numeric[col]
    for line, row in total_rows:
        stated = {header[c]: cd.parse_money(row[c]) for c in numeric if c < len(row) and cd.parse_money(row[c]) is not None}
        diffs = {k: [v, info["totals"][k]] for k, v in stated.items() if abs(v - info["totals"][k]) > 0.01}
        info["total_rows"].append({"row": line, "stated": stated, "differs": diffs})
        if diffs:
            info["notes"].append(f"Row {line} states totals that differ from the rows above it: "
                                 + "; ".join(f"{k} {cd.fmt_money(a)} vs {cd.fmt_money(b)} computed" for k, (a, b) in diffs.items()))
    for pattern in REQUIRED.get(info["kind"], []):
        col = _column(header, pattern)
        if col is not None:
            blanks = [line for line, r in data if col >= len(r) or not r[col]]
            if blanks:
                info["blank_cells"][header[col]] = blanks
    seen = {}
    for line, row in data:
        key = tuple(row)
        if key in seen:
            info["repeated_rows"].append([seen[key], line])
        else:
            seen[key] = line
    if info["kind"] == "contents_inventory":
        qty_col = _column(header, r"qty|quantity")
        cost_col = _column(header, r"replacement")
        if qty_col is not None and cost_col is not None:
            extended = sum((cd.parse_money(r[qty_col]) or 0) * (cd.parse_money(r[cost_col]) or 0) for _, r in data)
            info["replacement_cost_if_per_item"] = round(extended, 2)
            info["notes"].append("The sheet doesn't say whether the replacement cost is per item or per line. "
                                 f"As listed it totals {cd.fmt_money(info['totals'].get(header[cost_col]))}; "
                                 f"times quantity it totals {cd.fmt_money(extended)}.")
    if missing_formulas:
        info["notes"].append(f"{cd.plural(len(missing_formulas), 'formula cell')} {'has' if len(missing_formulas) == 1 else 'have'} no saved value (for example "
                             f"{', '.join(missing_formulas[:3])}). Their results aren't in the file, so they were not used.")
    return info, [header] + [r for _, r in data] + [r for _, r in total_rows]


def sheet_text(name, table, header_row=None):
    lines = [f"Sheet: {name}"]
    for row in table[:MAX_TEXT_ROWS]:
        lines.append(" | ".join(row))
    if len(table) > MAX_TEXT_ROWS:
        lines.append(f"... {len(table) - MAX_TEXT_ROWS} more rows in the CSV")
    return "\n".join(lines)


def process_spreadsheet(ws, rec, path, opts):
    """Claim workspace handler for one spreadsheet file."""
    rec["kind"] = "spreadsheet"
    try:
        sheets = read_workbook(path)
    except Exception as exc:
        rec["status"] = "unreadable"
        rec["warnings"].append(f"Couldn't read the spreadsheet ({exc}). If it's password-protected, ask for an unlocked copy.")
        return []
    pages, infos, tables = [], [], []
    for number, (name, rows, missing) in enumerate(sheets, 1):
        info, table = analyze_sheet(name, rows, missing)
        if not table:
            continue
        out = ws.sub("tables") / f"{rec['doc_id']}-s{number}-{cd.safe_name(name).replace(' ', '_')}.csv"
        cd._write_csv(out, table)
        info["table"] = ws.rel(out)
        infos.append(info)
        tables.append(info["table"])
        pages.append({"text": sheet_text(name, table), "method": "sheet"})
    rec["sheets"], rec["tables"], rec["pages"] = infos, tables, len(pages)
    if pages:
        rec["text_path"] = cd.write_page_text(ws, rec["doc_id"], rec["name"], pages)
    kinds = [i["kind"] for i in infos if i["kind"] != "other"]
    if kinds:
        rec["class"], rec["class_confidence"], rec["class_source"] = KIND_CLASS[kinds[0]], 0.75, "rules"
        rec["needs_review"] = False
    else:
        cd.classify_record(rec, [p["text"] for p in pages], rec["name"])
        if rec["class"] == "unknown":
            rec["class"] = "spreadsheet"
    rec["sensitive_pages"] = [i for i, p in enumerate(pages, 1) if cd.find_sensitive(p["text"])]
    rec["summary"] = "; ".join(f"{i['name']}: {i['kind'].replace('_', ' ')}, {i['rows']} rows" for i in infos)
    for info in infos:
        for note in info["notes"]:
            rec["warnings"].append(f"Sheet {info['name']}: {note}")
        if info["repeated_rows"]:
            rec["warnings"].append(f"Sheet {info['name']}: repeated rows " +
                                   ", ".join(f"{a} and {b}" for a, b in info["repeated_rows"][:10]))
        for col, blank in info["blank_cells"].items():
            rec["warnings"].append(f"Sheet {info['name']}: {col} is blank on rows {cd.page_spec(blank)}")
    return []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    args = parser.parse_args(argv)
    for name, rows, missing in read_workbook(args.file):
        info, table = analyze_sheet(name, rows, missing)
        print(json.dumps(info, indent=2, default=str))


if __name__ == "__main__":
    main()
