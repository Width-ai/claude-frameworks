# Shared module. Canonical copy: insurance/claims-document-pipeline/scripts/estimate_parser.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Parse property estimates (mainly Xactimate) into line items, room totals, and summaries.

Reads:
  - Xactimate PDF estimate reports: the text layer, or the page text in a claim workspace
  - .esx files: lists what's inside (including photos) and reads the estimate XML when it is
    readable. Carrier-issued ESX files are often locked. Those are reported, never unlocked:
    ask for the PDF estimate report or an XML export instead.
  - Estimate XML exports (best effort: any element with a description and a quantity)
  - CSV and Excel line-item exports

Every number is read from the document; nothing is recalculated here. The review script
in xactimate-estimate-review does the math checks.

Usage:
  python3 estimate_parser.py FILE --out estimate.json [--csv lines.csv]
  python3 estimate_parser.py --workspace claim-workspace --doc D004 [--out estimate.json]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import zipfile
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402

UNITS = {"SF", "SY", "LF", "SQ", "EA", "HR", "DA", "DY", "WK", "MO", "CF", "CY", "GL", "GAL", "LB", "TN",
         "BF", "RM", "LS", "KT", "MH", "PR", "RL", "BX", "BG", "CT", "IN", "FT", "YD", "SH", "TB", "CS"}
MONEY_COLS = ("unit_price", "remove", "replace", "tax", "op", "rcv", "total", "deprec", "acv")
TOTAL_COLS = ("tax", "op", "rcv", "total", "deprec", "acv")
LINE_FIELDS = ["num", "page", "room", "cat", "sel", "description", "qty", "unit", "unit_price", "remove", "replace",
               "tax", "op", "rcv", "age_life", "condition", "dep_pct", "deprec", "deprec_type", "acv",
               "column_fit", "notes"]

_COLUMN_WORDS = [
    (r"UNIT\s+PRICE|UNIT\s+COST", "unit_price"), (r"QUANTITY|QTY", "qty"), (r"REMOVE", "remove"),
    (r"REPLACE", "replace"), (r"O\s*&\s*P|OH\s*&\s*P", "op"), (r"TAX", "tax"), (r"AGE\s*/\s*LIFE", "age_life"),
    (r"COND\.?|CONDITION", "condition"), (r"DEP\s*%|DEPR\s*%", "dep_pct"),
    (r"DEPREC\.?|DEPRECIATION|DEPR\.?", "deprec"), (r"RCV", "rcv"), (r"ACV", "acv"), (r"TOTAL", "total"),
    (r"PRICE|UNIT", "unit_price"),
]
_COLUMN_RE = re.compile("|".join(f"(?P<c{i}>\\b(?:{p}))" for i, (p, _) in enumerate(_COLUMN_WORDS)))
_ITEM = re.compile(r"^\s*(\d{1,4})\.\s+(.*\S)\s*$")
_QTY_UNIT = re.compile(r"(-?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2})\s*([A-Z]{2,3})(?=\s|$)")
_MONEY_TOK = re.compile(r"[(<]?-?\$?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}[)>]?")
_AGE_LIFE = re.compile(r"\b(\d+|NA)\s*/\s*(\d+|NA)(?:\s*yrs?\.?)?", re.I)
_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_COND = re.compile(r"\b(Above\s+Avg\.?|Below\s+Avg\.?|Avg\.?|Average|Good|Fair|Poor|New|Excellent)(?=\s|$)", re.I)
_TOTALS = re.compile(
    r"^\s*(?P<label>Line Item Totals?|Totals?|(?:Area |Level )?Subtotals?|Area Totals?)\s*:?\s*(?P<name>.*?)\s*"
    r"(?P<nums>(?:[(<]?-?\$?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}[)>]?\s*){1,8})$", re.I)
_CONTINUED = re.compile(r"^\s*CONTINUED\s*[-:]\s*(.+?)\s*$", re.I)
_DIM_LINE = re.compile(
    r"\b(?:SF|SY|LF|SQ)\s+(?:Walls?|Ceiling|Floor|Ceil\.?|Long Wall|Short Wall|Flooring|Perimeter|Walls &)"
    r"|Height:|Opens into|Missing Wall|Subroom|Surface Area|Number of Squares|Total Perimeter|Total Ridge"
    r"|Total Hip|Goes to (?:Floor|Neither)|Area Totals?:|^\s*Area:", re.I)
_PAGE_LINE = re.compile(r"\bPage:?\s*\d+(?:\s*of\s*\d+)?\s*$", re.I)
_SUMMARY_START = re.compile(r"^\s*Summary(?:\s+for\s+(?P<cov>.+?))?\s*$", re.I)
_RECAP = re.compile(r"^\s*Recap\s+(?:by|of)\s+(?P<what>.+?)\s*$", re.I)
_LABEL_AMOUNT = re.compile(r"^\s*(?P<label>[A-Za-z][A-Za-z0-9 &/().,'-]*?)\s*:?\s*"
                           r"(?P<amt>[(<]?-?\$?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}[)>]?)\s*$")
_RECAP_ROW = re.compile(r"^\s*(?P<name>.+?)\s+(?P<amt>(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2})\s+(?P<pct>\d+(?:\.\d+)?)\s*%\s*$")

SUMMARY_LABELS = [  # (normalized prefix, key); longest phrases first
    ("net claim if depreciation is recovered", "net_if_recovered"),
    ("net claim if recoverable depreciation", "net_if_recovered"),
    ("total recoverable depreciation", "recoverable_depreciation"),
    ("less non recoverable depreciation", "nonrecoverable_depreciation"),
    ("less non-recoverable depreciation", "nonrecoverable_depreciation"),
    ("less recoverable depreciation", "depreciation"),
    ("less depreciation", "depreciation"), ("depreciation", "depreciation"),
    ("replacement cost value", "rcv"), ("actual cash value", "acv"), ("line item total", "line_item_total"),
    ("material sales tax", "material_sales_tax"), ("cleaning mtl tax", "cleaning_tax"),
    ("manuf. home tax", "other_tax"), ("sales tax", "sales_tax"), ("storage tax", "other_tax"),
    ("overhead and profit", "op"), ("overhead & profit", "op"), ("o&p", "op"),
    ("overhead", "overhead"), ("profit", "profit"),
    ("less deductible", "deductible"), ("deductible", "deductible"),
    ("less prior payments", "prior_payments"), ("prior payments", "prior_payments"),
    ("less amount over limit", "over_limits"), ("less over limits", "over_limits"),
    ("net claim", "net_claim"), ("subtotal", "subtotal"), ("total", "total"),
]
HEADER_LABELS = ["Insured", "Property", "Claim Number", "Claim #", "Policy Number", "Policy #", "Type of Loss",
                 "Date of Loss", "Date Contacted", "Date Received", "Date Inspected", "Date Entered",
                 "Date Est. Completed", "Date Job Completed", "Price List", "Estimate", "Estimator", "Adjuster",
                 "Company", "Deductible", "Coverage", "Operator", "Restoration/Service/Remodel", "Home", "Business",
                 "Cellular", "Cell", "E-mail", "Email", "Phone"]
_HEADER = re.compile(r"(?P<label>" + "|".join(re.escape(x) for x in sorted(HEADER_LABELS, key=len, reverse=True))
                     + r")\s*:\s*", re.I)


def parse_columns(line):
    upper = line.upper()
    if "DESCRIPTION" not in upper:
        return None
    columns = []
    for m in _COLUMN_RE.finditer(upper.split("DESCRIPTION", 1)[1]):
        name = _COLUMN_WORDS[int(m.lastgroup[1:])][1]
        if name not in columns:
            columns.append(name)
    if len(columns) >= 3 and any(c in columns for c in ("rcv", "total", "acv")):
        return columns
    return None


def _assign_money(item, tokens, columns):
    money_cols = [c for c in columns if c in MONEY_COLS]
    values = [(cd.parse_money(t), cd.money_marks(t)) for t in tokens]
    if money_cols and len(values) == len(money_cols):
        for col, (value, mark) in zip(money_cols, values):
            item[col] = value
            if col == "deprec":
                item["deprec_type"] = mark
    else:
        item["column_fit"] = "guessed"
        item["acv"] = values[-1][0]
        brackets = [i for i, (_, mark) in enumerate(values) if mark]
        if brackets:
            i = brackets[-1]
            item["deprec"], item["deprec_type"] = values[i][0], values[i][1]
            rcv_index = i - 1
        else:
            rcv_index = len(values) - 2
        if rcv_index >= 1:
            item["rcv"] = values[rcv_index][0]
        item["unit_price"] = values[0][0]
        middle = [c for c in money_cols if c in ("tax", "op")]
        for col, (value, _) in zip(middle, values[1:max(1, rcv_index)]):
            item[col] = value
    if "total" in item:
        item.setdefault("rcv", item["total"])
        item.pop("total")
    mark = item.get("deprec_type")
    item["deprec_type"] = {"()": "recoverable", "<>": "non-recoverable"}.get(mark) if mark else (
        None if not item.get("deprec") else "unmarked")


def parse_item(number, body, columns):
    """One numbered line into an item, or None when no quantity and money columns are found."""
    for m in reversed(list(_QTY_UNIT.finditer(body))):
        if m.group(2) not in UNITS:
            continue
        tail = body[m.end():]
        clean_tail = _PCT.sub(" ", _AGE_LIFE.sub(" ", tail))
        tokens = _MONEY_TOK.findall(clean_tail)
        if len(tokens) < 2:
            continue
        leftover = _COND.sub(" ", _MONEY_TOK.sub(" ", clean_tail))
        if re.search(r"[A-Za-z]{3,}", re.sub(r"\b(?:yrs?|NA|N/A)\b", " ", leftover, flags=re.I)):
            continue
        item = {"num": int(number), "description": body[:m.start()].strip(), "qty": cd.parse_money(m.group(1)),
                "unit": m.group(2)}
        _assign_money(item, tokens, columns or [])
        if (al := _AGE_LIFE.search(tail)):
            item["age_life"] = re.sub(r"\s+", " ", al.group(0).strip())
        if (pc := _PCT.search(tail)):
            item["dep_pct"] = float(pc.group(1))
        if (co := _COND.search(_MONEY_TOK.sub(" ", tail))):
            item["condition"] = re.sub(r"\s+", " ", co.group(1))
        return item
    return None


def _boilerplate(pages):
    """Lines repeated on most pages (report headers and footers)."""
    if len(pages) < 3:
        return set()
    counts = {}
    for text in pages:
        for line in {cd.norm_space(x) for x in text.splitlines() if x.strip()}:
            counts[line] = counts.get(line, 0) + 1
    return {line for line, n in counts.items() if n >= max(3, len(pages) * 0.5) and not _ITEM.match(line)
            and not parse_columns(line)}


def _summary_key(label):
    norm = re.sub(r"\s+", " ", label.lower().replace("-", " ")).strip(" :")
    for prefix, key in SUMMARY_LABELS:
        if norm.startswith(prefix.replace("-", " ")):
            return key
    return None


def parse_header_fields(pages):
    fields = {}
    for text in pages[:2]:
        for line in text.splitlines():
            marks = list(_HEADER.finditer(line))
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(line)
                value = line[m.end():end].strip(" ,")
                key = re.sub(r"[^a-z]+", "_", m.group("label").lower()).strip("_")
                if value and key not in fields:
                    fields[key] = value
    return fields


def parse_estimate_pages(pages):
    """Parse the page texts of an estimate report."""
    result = {"format": "pdf", "header": parse_header_fields(pages), "columns": None, "lines": [],
              "room_totals": [], "other_totals": [], "line_item_totals": None, "summaries": [],
              "recap_by_category": [], "recap_by_room": [], "unparsed_lines": [], "warnings": []}
    joined = "\n".join(pages)
    if re.search(r"xactimate|price list:?\s*[A-Z]{2}[A-Z0-9_]{3,}|line item totals?:", joined, re.I):
        result["format"] = "xactimate_pdf"
    skip = _boilerplate(pages)
    columns, room, title, last = None, None, None, None
    mode, summary, pending_room = "items", None, []
    for page_no, text in enumerate(pages, 1):
        for raw in text.splitlines():
            line = cd.norm_space(raw)
            if not line or line in skip or _PAGE_LINE.search(line):
                continue
            cols = parse_columns(line)
            if cols:
                columns, mode = cols, "items"
                result["columns"] = result["columns"] or cols
                if title:
                    room, pending_room = title, []
                title = None
                continue
            s = _SUMMARY_START.match(line)
            if s and (s.group("cov") or line.lower().strip() == "summary"):
                mode = "summary"
                summary = {"coverage": (s.group("cov") or "").strip() or None, "page": page_no, "values": {},
                           "raw": []}
                result["summaries"].append(summary)
                last = None
                continue
            r = _RECAP.match(line)
            if r:
                what = r.group("what").lower()
                mode = "recap_category" if "categor" in what else "recap_room" if ("room" in what or "area" in what) else "recap_other"
                last = None
                continue
            if mode == "summary":
                m = _LABEL_AMOUNT.match(line)
                if m:
                    key = _summary_key(m.group("label"))
                    amount = cd.parse_money(m.group("amt"))
                    summary["raw"].append([m.group("label").strip(), m.group("amt")])
                    if key and key not in summary["values"]:
                        summary["values"][key] = amount
                continue
            if mode in ("recap_category", "recap_room"):
                m = _RECAP_ROW.match(line)
                if m:
                    target = "recap_by_category" if mode == "recap_category" else "recap_by_room"
                    result[target].append({"name": m.group("name").strip(), "amount": cd.parse_money(m.group("amt")),
                                           "pct": float(m.group("pct")), "page": page_no})
                continue
            if mode == "recap_other":
                continue
            c = _CONTINUED.match(line)
            if c:
                room, title, last = c.group(1).strip(), None, None
                continue
            t = _TOTALS.match(line)
            if t:
                values = _MONEY_TOK.findall(t.group("nums"))
                total_cols = [x for x in (columns or ["tax", "rcv", "deprec", "acv"]) if x in TOTAL_COLS]
                record = {"label": t.group("label"), "name": t.group("name").strip() or None, "page": page_no}
                for col, value in zip(total_cols[-len(values):], values[-len(total_cols):]):
                    record["rcv" if col == "total" else col] = cd.parse_money(value)
                label = t.group("label").lower()
                if label.startswith("line item"):
                    result["line_item_totals"] = record
                elif label.startswith("total") and record["name"] and not re.match(r"(?i)(?:area|level)\b", record["name"]):
                    for item in pending_room:
                        if not item.get("room"):
                            item["room"] = record["name"]
                    result["room_totals"].append(record)
                    room = record["name"] if room is None else room
                else:
                    result["other_totals"].append(record)
                pending_room, last, title = [], None, None
                continue
            i = _ITEM.match(line)
            if i:
                item = parse_item(i.group(1), i.group(2), columns)
                if item:
                    item["page"], item["room"] = page_no, room
                    if title and not room:
                        item["room"] = title
                    result["lines"].append(item)
                    pending_room.append(item)
                    last = item
                    continue
                if re.search(r"\d\.\d{2}", line):
                    result["unparsed_lines"].append({"page": page_no, "text": line})
                    last = None
                    continue
            if _DIM_LINE.search(line):
                head = re.split(r"\s+Height:", line, flags=re.I)[0].strip()
                if "Height:" in line and head and not re.search(r"\d", head):
                    title = head
                continue
            if last is not None:
                desc = last["description"]
                if not last.get("notes") and (line[:1].islower() or re.search(r"(?:-|,|&|/|\(|\bor|\band|\bw)$", desc)):
                    last["description"] = f"{desc} {line}".strip()
                else:
                    last["notes"] = f"{last.get('notes', '')} {line}".strip()
                continue
            words = line.split()
            if 1 <= len(words) <= 8 and re.search(r"[A-Za-z]", line) and not re.search(r"\d\.\d{2}", line):
                title = line
    nums = [x["num"] for x in result["lines"]]
    if nums:
        missing = sorted(set(range(min(nums), max(nums) + 1)) - set(nums))
        result["missing_line_numbers"] = missing
        if missing:
            result["warnings"].append(f"Line numbers missing from the parse: {cd.page_spec(missing)}. "
                                      "Read those lines on the page and add them by hand.")
    guessed = [x["num"] for x in result["lines"] if x.get("column_fit") == "guessed"]
    if guessed:
        result["warnings"].append(f"Columns were matched by position on lines {cd.page_spec(guessed)}. Check them.")
    if not result["lines"]:
        result["warnings"].append("No line items found. The layout may be unusual or the text may be OCR noise; "
                                  "read the pages directly.")
    return result


# ---------------------------------------------------------------- ESX and XML

def _decode_xactdoc(data):
    candidates = [data]
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as inner:
            names = inner.namelist()
            if names:
                candidates.append(inner.read(names[0]))
    except zipfile.BadZipFile:
        pass
    for fn in (zlib.decompress, lambda d: zlib.decompress(d, -15), gzip.decompress):
        try:
            candidates.append(fn(data))
        except Exception:
            pass
    for blob in candidates:
        for encoding in ("utf-8-sig", "utf-16"):
            try:
                text = blob.decode(encoding).lstrip()
            except UnicodeDecodeError:
                continue
            if text.startswith("<"):
                return text
    return None


def inspect_esx(path, photo_dir=None):
    """List an ESX container, copy its photos out, and parse the estimate XML if it's readable."""
    result = {"format": "esx", "members": [], "photos": [], "lines": [], "warnings": [], "locked": False}
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        result["locked"] = True
        result["warnings"].append("This ESX file isn't a readable container. It's probably locked by the sender. "
                                  "Ask for the PDF estimate report or an XML export; never try to unlock it.")
        return result
    with archive:
        doc_member = None
        for info in archive.infolist():
            result["members"].append({"name": info.filename, "bytes": info.file_size})
            upper = info.filename.upper()
            if upper.startswith("XACTDOC") and doc_member is None:
                doc_member = info.filename
            if upper.endswith((".JPG", ".JPEG", ".PNG")) and photo_dir:
                target = Path(photo_dir) / cd.safe_name(info.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    target.write_bytes(archive.read(info.filename))
                    result["photos"].append(str(target))
                except Exception:
                    pass
        xml_text = None
        if doc_member:
            try:
                xml_text = _decode_xactdoc(archive.read(doc_member))
            except RuntimeError:  # encrypted member
                xml_text = None
        if not xml_text:
            result["locked"] = True
            result["warnings"].append("The estimate data inside this ESX file is locked or in a format that isn't "
                                      "readable here. Never try to unlock it. Ask for the PDF estimate report "
                                      "or an XML export." + (f" {cd.plural(len(result['photos']), 'photo')} copied out."
                                                             if result["photos"] else ""))
            return result
    parsed = parse_xml_estimate(xml_text)
    result.update({k: v for k, v in parsed.items() if k != "warnings"})
    result["format"] = "esx"
    result["warnings"] += parsed["warnings"]
    return result


_XML_FIELDS = {
    "description": ("desc", "description", "itemdesc", "linedesc", "longdesc"),
    "qty": ("qty", "quantity", "calc"),
    "unit": ("unit", "units", "uom", "unitofmeasure"),
    "unit_price": ("unitprice", "price", "unitcost", "rate", "replaceprice"),
    "remove": ("remove", "removeprice"), "cat": ("cat", "category"), "sel": ("sel", "selector"),
    "act": ("act", "action"), "tax": ("tax", "salestax"), "op": ("op", "oandp", "overheadprofit", "oandpamount"),
    "rcv": ("rcv", "replacementcost", "linetotal", "rcvtotal", "total"),
    "deprec": ("deprec", "depreciation", "depamount", "deprecamount"), "acv": ("acv", "actualcashvalue", "acvtotal"),
}


def _local(tag):
    return tag.split("}", 1)[-1].lower().replace("_", "").replace("-", "")


def parse_xml_estimate(xml_text):
    result = {"format": "xml", "header": {}, "columns": None, "lines": [], "room_totals": [], "summaries": [],
              "warnings": ["Read from XML by matching field names (best effort). Check a few lines against the PDF."]}
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        result["warnings"] = [f"The XML couldn't be parsed ({exc})."]
        return result
    parents = {child: parent for parent in root.iter() for child in parent}

    def values(el):
        vals = {_local(k): v for k, v in el.attrib.items()}
        for child in el:
            if len(child) == 0 and (child.text or "").strip():
                vals.setdefault(_local(child.tag), child.text.strip())
        return vals

    def pick(vals, field):
        for alias in _XML_FIELDS[field]:
            if alias in vals and str(vals[alias]).strip() != "":
                return vals[alias]
        return None

    number = 0
    for el in root.iter():
        vals = values(el)
        desc, qty = pick(vals, "description"), pick(vals, "qty")
        if not desc or qty is None or cd.parse_money(qty) is None:
            continue
        number += 1
        item = {"num": number, "description": desc, "qty": cd.parse_money(qty), "unit": pick(vals, "unit")}
        for field in ("unit_price", "remove", "tax", "op", "rcv", "deprec", "acv"):
            value = pick(vals, field)
            if value is not None and cd.parse_money(value) is not None:
                item[field] = cd.parse_money(value)
        for field in ("cat", "sel"):
            if pick(vals, field):
                item[field] = pick(vals, field)
        node = parents.get(el)
        while node is not None:
            nv = {_local(k): v for k, v in node.attrib.items()}
            name = nv.get("name") or nv.get("desc") or nv.get("roomname")
            if name:
                item["room"] = name
                break
            node = parents.get(node)
        result["lines"].append(item)
    if not result["lines"]:
        result["warnings"].append("No line items found in the XML.")
    return result


# ---------------------------------------------------------------- CSV and Excel

_TABLE_HEADERS = [  # first match wins, in this order
    ("unit_price", r"unit\s*(?:price|cost)|^price$|^rate$"), ("unit", r"^units?$|^uom$|unit of measure"),
    ("qty", r"^qty$|quantity"), ("description", r"desc|^item$|line item|^activity$"),
    ("op", r"o\s*&\s*p|overhead"), ("tax", r"tax"), ("deprec", r"deprec|^depr"), ("acv", r"^acv|actual cash"),
    ("rcv", r"^rcv|replacement cost|^total$|line total"), ("room", r"^room|^area|location|^group"),
    ("cat", r"^cat\b|category|trade"), ("sel", r"^sel\b|selector|^code$"), ("num", r"^#$|^line\s*#?$|^no\.?$"),
]


def _map_headers(row):
    mapping, used = {}, set()
    for index, cell in enumerate(row):
        text = cd.norm_space(str(cell or "")).lower()
        if not text:
            continue
        for field, pattern in _TABLE_HEADERS:
            if field not in used and re.search(pattern, text):
                mapping[index] = field
                used.add(field)
                break
    return mapping


def parse_table_rows(rows, source_format):
    result = {"format": source_format, "header": {}, "columns": None, "lines": [], "room_totals": [],
              "summaries": [], "warnings": []}
    header_index, mapping = None, {}
    for i, row in enumerate(rows[:20]):
        candidate = _map_headers(row)
        if "description" in candidate.values() and len(candidate) >= 3:
            header_index, mapping = i, candidate
            break
    if header_index is None:
        result["warnings"].append("No header row with a description column and at least two other estimate "
                                  "columns was found in the first 20 rows.")
        return result
    result["columns"] = [mapping[i] for i in sorted(mapping)]
    number = 0
    for row in rows[header_index + 1:]:
        item = {}
        for index, field in mapping.items():
            if index >= len(row):
                continue
            cell = row[index]
            if field in ("qty", "unit_price", "tax", "op", "rcv", "deprec", "acv"):
                value = cd.parse_money(cell)
                if value is not None:
                    item[field] = value
                if field == "deprec" and cd.money_marks(cell):
                    item["deprec_type"] = {"()": "recoverable", "<>": "non-recoverable"}[cd.money_marks(cell)]
            elif cell not in (None, ""):
                item[field] = str(cell).strip()
        if not item.get("description") or "qty" not in item:
            continue
        number += 1
        item["num"] = int(cd.parse_money(item["num"]) or number) if "num" in item else number
        result["lines"].append(item)
    return result


def read_table_file(path):
    path = Path(path)
    if path.suffix.lower() == ".csv":
        raw = path.read_text(encoding="utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        return [list(csv.reader(io.StringIO(raw), dialect))]
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        openpyxl = cd._module("openpyxl")
        if not openpyxl:
            raise SystemExit("Reading Excel files needs openpyxl: pip install openpyxl")
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        return [[list(r) for r in sheet.iter_rows(values_only=True)] for sheet in book.worksheets]
    raise SystemExit(f"Not a table file: {path}")


# ---------------------------------------------------------------- entry points

def parse_file(path, page_texts=None, photo_dir=None):
    """Parse any supported estimate file. page_texts: page text from a claim workspace, if any."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".esx":
        result = inspect_esx(path, photo_dir)
    elif ext == ".xml":
        result = parse_xml_estimate(path.read_text(encoding="utf-8", errors="replace"))
    elif ext in (".csv", ".xlsx", ".xlsm"):
        best = None
        for rows in read_table_file(path):
            parsed = parse_table_rows(rows, ext.strip("."))
            if best is None or len(parsed["lines"]) > len(best["lines"]):
                best = parsed
        result = best
    else:
        if page_texts is None:
            page_texts, _ = cd.pdf_page_texts(path)
        result = parse_estimate_pages(page_texts)
    result["source"] = str(path)
    return result


def write_lines_csv(estimate, out):
    with open(out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=LINE_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for line in estimate.get("lines", []):
            writer.writerow(line)


def summarize(estimate):
    lines = estimate.get("lines", [])
    rcv = sum(x.get("rcv") or 0 for x in lines)
    rooms = len({x.get("room") for x in lines if x.get("room")})
    text = f"{estimate.get('format')}: {cd.plural(len(lines), 'line item')} in {cd.plural(rooms, 'room')}, line RCV {cd.fmt_money(rcv)}"
    if estimate.get("locked"):
        text = "ESX locked: estimate data not readable"
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", help="estimate PDF, ESX, XML, CSV, or XLSX")
    parser.add_argument("--workspace", help="claim workspace, to use its page text (with OCR)")
    parser.add_argument("--doc", help="document ID in the workspace")
    parser.add_argument("--out", help="write the estimate JSON here")
    parser.add_argument("--csv", help="also write the line items as CSV")
    args = parser.parse_args(argv)
    page_texts = None
    if args.workspace and args.doc:
        ws = cd.Workspace(args.workspace)
        rec = ws.document(ws.load(), args.doc)
        source = Path(rec["source"])
        if rec.get("text_path") and source.suffix.lower() == ".pdf":
            page_texts = [p["text"] for p in cd.read_pages(ws.root, rec)]
        path = source
        args.out = args.out or str(ws.sub("estimates") / f"{args.doc}.json")
        args.csv = args.csv or str(ws.sub("estimates") / f"{args.doc}-lines.csv")
    elif args.file:
        path = Path(args.file)
    else:
        parser.error("give a file, or --workspace and --doc")
    estimate = parse_file(path, page_texts)
    text = json.dumps(estimate, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"{summarize(estimate)}. Wrote {args.out}")
    else:
        print(text)
    if args.csv:
        write_lines_csv(estimate, args.csv)
    for warning in estimate.get("warnings", []):
        print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
