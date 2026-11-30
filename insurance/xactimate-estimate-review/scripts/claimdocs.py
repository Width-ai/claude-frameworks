# Shared module. Canonical copy: insurance/claims-document-pipeline/scripts/claimdocs.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""claimdocs: the shared toolkit for the insurance claims skills.

Turns claim documents into a claim workspace: an inventory (manifest.json),
the text of every page (with OCR for pages that have no text layer), form
fields, tables, and a document class for every page, so a packet that holds
several documents is split into its parts. All the claims skills read the
same workspace.

Only the Python standard library is required. These are used when present:
  pdfplumber, pypdf ........... PDF text, tables, and form fields
                                (the pdftotext command is the last fallback)
  pytesseract + tesseract ..... OCR for pages with no text layer
  pypdfium2 or pdftoppm ....... page images, for OCR and for looking at a page
  Pillow ...................... images

Commands (add --help to any of them):
  check      list the optional tools that are installed
  inventory  build a basic workspace: PDFs, emails, Word, text, HTML, and ZIP files are read;
             photos and spreadsheets are listed (run_pipeline.py in claims-document-pipeline does the rest)
  text       print the page text of one file
  show       print pages of a document in a workspace
  find       search every page in a workspace for a phrase
  relabel    record a reviewed class for a document or some of its pages
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from email import policy as email_policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

SCHEMA_VERSION = 1
DEFAULT_WORKSPACE = "claim-workspace"
MIN_TEXT_CHARS = 40        # a PDF page with less text than this is read as a scan
OCR_DPI = 300
VIEW_DPI = 110
LOW_OCR_CONFIDENCE = 70    # OCR pages under this mean word confidence also go to visual review
REVIEW_CONFIDENCE = 0.5    # document classes under this confidence go to review
MAX_OCR_PAGES = 60         # per run; raise it with --max-ocr-pages
MAX_ARCHIVE_BYTES = 500 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 500
SKIP_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def _module(name):
    try:
        return __import__(name)
    except Exception:  # missing, or a broken install
        return None


def now_iso():
    return dt.datetime.now().replace(microsecond=0).isoformat()


# ---------------------------------------------------------------- text helpers

_TRANSLATE = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "−": "-", " ": " ",
    "ﬁ": "fi", "ﬂ": "fl",
})


def norm_space(text):
    return re.sub(r"\s+", " ", (text or "").translate(_TRANSLATE)).strip()


def match_key(text):
    """Lowercase letters and digits, single-spaced: the form quotes are compared in."""
    return re.sub(r"[^a-z0-9]+", " ", (text or "").translate(_TRANSLATE).lower()).strip()


def fuzzy_find(needle, haystack):
    """Best similarity (0 to 1) between needle and any run of about the same number of words in haystack."""
    target_words = match_key(needle).split()
    hay_words = match_key(haystack).split()
    if not target_words or not hay_words:
        return 0.0
    target = " ".join(target_words)
    if target in " ".join(hay_words):
        return 1.0
    size = len(target_words)
    best = 0.0
    for width in sorted({max(1, size - 1), size, size + 1}):
        for i in range(0, max(1, len(hay_words) - width + 1)):
            matcher = difflib.SequenceMatcher(None, " ".join(hay_words[i:i + width]), target, autojunk=False)
            if matcher.real_quick_ratio() <= best or matcher.quick_ratio() <= best:
                continue
            best = max(best, matcher.ratio())
    return best


def safe_name(name):
    name = os.path.basename(str(name).replace("\\", "/")) or "file"
    name = re.sub(r"[^\w.\- ]+", "_", name).strip(" .") or "file"
    return name[:150]


# ---------------------------------------------------------------- money and dates

_MONEY = re.compile(r"^[(<]?\s*(-)?\s*\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*[)>]?$")


def parse_money(value):
    """'$1,234.56' -> 1234.56. Brackets are dropped ('(12.00)' -> 12.0); money_marks() reports them."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("USD", "").replace(" ", "")
    match = _MONEY.match(text)
    if not match:
        return None
    number = float(match.group(2).replace(",", "") + (match.group(3) or ""))
    return -number if match.group(1) else number


def money_marks(value):
    text = str(value or "").strip()
    if text.startswith("(") and text.endswith(")"):
        return "()"
    if text.startswith("<") and text.endswith(">"):
        return "<>"
    return ""


def fmt_money(value):
    return "" if value is None else f"{value:,.2f}"


def plural(count, word, many=None):
    return f"{count} {word if count == 1 else (many or word + 's')}"


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_MON = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
        r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DATE_RES = [
    (re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/])"), "mdy"),
    (re.compile(r"(?<![\d-])(\d{4})-(\d{1,2})-(\d{1,2})(?![\d-])"), "ymd"),
    (re.compile(r"(?<![\d-])(\d{1,2})-(\d{1,2})-(\d{4})(?![\d-])"), "mdy"),
    (re.compile(r"\b" + _MON + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I), "Mdy"),
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _MON + r"\.?,?\s+(\d{4})\b", re.I), "dMy"),
]


def _make_date(year, month, day):
    try:
        year = int(year)
        if year < 100:
            year += 2000 if year < 70 else 1900
        return dt.date(year, int(month), int(day)).isoformat()
    except (TypeError, ValueError):
        return None


def find_dates(text):
    """Every date in text as {date (ISO), text, start, end}, in reading order. US month/day order."""
    found, taken = [], []
    for regex, order in _DATE_RES:
        for m in regex.finditer(text or ""):
            if any(s < m.end() and m.start() < e for s, e in taken):
                continue
            g = m.groups()
            if order == "mdy":
                iso = _make_date(g[2], g[0], g[1])
            elif order == "ymd":
                iso = _make_date(g[0], g[1], g[2])
            elif order == "Mdy":
                iso = _make_date(g[2], _MONTHS[g[0][:3].lower()], g[1])
            else:
                iso = _make_date(g[2], _MONTHS[g[1][:3].lower()], g[0])
            if iso:
                found.append({"date": iso, "text": m.group(0), "start": m.start(), "end": m.end()})
                taken.append((m.start(), m.end()))
    return sorted(found, key=lambda f: f["start"])


def parse_date(value):
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    hits = find_dates(str(value or ""))
    return hits[0]["date"] if hits else None


# ---------------------------------------------------------------- sensitive numbers

_SSN = re.compile(r"(?<!\d)(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?!\d)")
_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){12,18}\d(?![\d-])")
_ACCOUNT = re.compile(r"\b(?:account|acct|routing|aba)\b\W{0,3}(?:no\.?|number|#)?\W{0,3}(\d[\d -]{4,20}\d)", re.I)


def _luhn(digits):
    total, alternate = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alternate:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alternate = not alternate
    return total % 10 == 0


def _is_card(text):
    digits = re.sub(r"\D", "", text)
    return 13 <= len(digits) <= 19 and _luhn(digits)


def _keep_last4(text):
    digits = re.sub(r"\D", "", text)
    return "*" * max(0, len(digits) - 4) + digits[-4:]


def find_sensitive(text):
    """Kinds of sensitive numbers on a page: ssn, card, account."""
    text = text or ""
    kinds = set()
    if _SSN.search(text):
        kinds.add("ssn")
    if any(_is_card(m.group(0)) for m in _CARD.finditer(text)):
        kinds.add("card")
    if _ACCOUNT.search(text):
        kinds.add("account")
    return sorted(kinds)


def mask_sensitive(text):
    text = _SSN.sub(lambda m: "***-**-" + m.group(0)[-4:], text or "")
    text = _CARD.sub(lambda m: _keep_last4(m.group(0)) if _is_card(m.group(0)) else m.group(0), text)
    return _ACCOUNT.sub(lambda m: m.group(0)[: m.start(1) - m.start(0)] + _keep_last4(m.group(1)), text)


# ---------------------------------------------------------------- pages

def parse_pages(spec, total=None):
    pages = set()
    for part in str(spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a, b = int(a), int(b) if b.strip() else (total or int(a))
            pages.update(range(min(a, b), max(a, b) + 1))
        else:
            pages.add(int(part))
    return sorted(p for p in pages if p >= 1 and (total is None or p <= total))


def page_spec(pages):
    pages = sorted(set(pages))
    runs, start, prev = [], None, None
    for p in pages:
        if start is None:
            start = prev = p
        elif p == prev + 1:
            prev = p
        else:
            runs.append((start, prev))
            start = prev = p
    if start is not None:
        runs.append((start, prev))
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in runs)


# ---------------------------------------------------------------- capabilities

def capabilities():
    caps = {name: bool(_module(name)) for name in
            ("pdfplumber", "pypdf", "pypdfium2", "PIL", "pytesseract", "openpyxl", "xlrd")}
    for cmd in ("tesseract", "pdftotext", "pdftoppm"):
        caps[cmd] = bool(shutil.which(cmd))
    caps["ocr"] = caps["tesseract"] and caps["PIL"]
    caps["render"] = caps["PIL"] and (caps["pypdfium2"] or caps["pdftoppm"])
    caps["pdf_text"] = caps["pdfplumber"] or caps["pypdf"] or caps["pdftotext"]
    return caps


INSTALL_HINTS = {
    "pdf_text": "pip install pdfplumber pypdf",
    "ocr": "install Tesseract (apt install tesseract-ocr, or brew install tesseract) and pip install pytesseract pillow",
    "render": "pip install pypdfium2 pillow",
    "openpyxl": "pip install openpyxl",
    "xlrd": "pip install xlrd (only for old .xls files)",
}


# ---------------------------------------------------------------- PDF reading

class PdfLocked(Exception):
    """The PDF needs a password. This toolkit never tries to remove one."""


def _looks_locked(exc):
    text = (type(exc).__name__ + " " + str(exc)).lower()
    return "password" in text or "encrypted" in text


def pdf_page_texts(path):
    """Text of each page and a list of warnings. Raises PdfLocked for a password-protected file."""
    path, warnings = str(path), []
    plumber = _module("pdfplumber")
    if plumber:
        try:
            with plumber.open(path) as pdf:
                return [(p.extract_text(x_tolerance=1.5, y_tolerance=3) or "") for p in pdf.pages], warnings
        except Exception as exc:
            if _looks_locked(exc):
                raise PdfLocked(str(exc))
            warnings.append(f"pdfplumber couldn't read it ({type(exc).__name__}); used the next reader")
    pypdf = _module("pypdf")
    if pypdf:
        try:
            reader = pypdf.PdfReader(path)
            if reader.is_encrypted and not reader.decrypt(""):
                raise PdfLocked("password required")
            return [(p.extract_text() or "") for p in reader.pages], warnings
        except PdfLocked:
            raise
        except Exception as exc:
            if _looks_locked(exc):
                raise PdfLocked(str(exc))
            warnings.append(f"pypdf couldn't read it ({type(exc).__name__}); used the next reader")
    if shutil.which("pdftotext"):
        proc = subprocess.run(["pdftotext", "-enc", "UTF-8", path, "-"], capture_output=True, timeout=300)
        if proc.returncode == 0:
            pages = proc.stdout.decode("utf-8", "replace").split("\f")
            if pages and not pages[-1].strip():
                pages = pages[:-1]
            return pages, warnings
        if b"password" in proc.stderr.lower():
            raise PdfLocked("password required")
        warnings.append("pdftotext couldn't read it")
    if not capabilities()["pdf_text"]:
        warnings.append("No PDF text reader is installed: " + INSTALL_HINTS["pdf_text"])
    return [], warnings


def pdf_page_count(path):
    pypdf = _module("pypdf")
    if pypdf:
        try:
            return len(pypdf.PdfReader(str(path)).pages)
        except Exception:
            pass
    pdfium = _module("pypdfium2")
    if pdfium:
        try:
            doc = pdfium.PdfDocument(str(path))
            count = len(doc)
            doc.close()
            return count
        except Exception:
            pass
    return 0


def render_pdf_page(path, index, dpi=VIEW_DPI):
    """A PIL image of one page (0-based index), or None when no renderer is installed."""
    if not _module("PIL"):
        return None
    pdfium = _module("pypdfium2")
    if pdfium:
        try:
            doc = pdfium.PdfDocument(str(path))
            try:
                page = doc[index]
                image = page.render(scale=dpi / 72).to_pil()
                page.close()
                return image
            finally:
                doc.close()
        except Exception:
            pass
    if shutil.which("pdftoppm"):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            prefix = os.path.join(tmp, "page")
            proc = subprocess.run(["pdftoppm", "-f", str(index + 1), "-l", str(index + 1), "-r", str(dpi),
                                   "-png", str(path), prefix], capture_output=True, timeout=180)
            files = sorted(Path(tmp).glob("page*.png"))
            if proc.returncode == 0 and files:
                with Image.open(files[0]) as im:
                    return im.copy()
    return None


def _text_from_tesseract_rows(rows):
    lines, order, confs = {}, [], []
    for row in rows:
        word = (row.get("text") or "").strip()
        if not word:
            continue
        try:
            conf = float(row.get("conf", -1))
        except (TypeError, ValueError):
            conf = -1
        if conf >= 0:
            confs.append(conf)
        key = tuple(int(row.get(k, 0) or 0) for k in ("page_num", "block_num", "par_num", "line_num"))
        if key not in lines:
            lines[key] = []
            order.append(key)
        lines[key].append(word)
    out, last_block = [], None
    for key in order:
        if last_block is not None and key[:2] != last_block:
            out.append("")
        out.append(" ".join(lines[key]))
        last_block = key[:2]
    return "\n".join(out), (round(sum(confs) / len(confs), 1) if confs else None)


def ocr_image(image):
    """OCR a PIL image: (text, mean word confidence 0-100), or (None, None) without Tesseract."""
    if image is None or not shutil.which("tesseract"):
        return None, None
    image = image.convert("L")
    pytesseract = _module("pytesseract")
    if pytesseract:
        try:
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            rows = [dict(zip(data.keys(), values)) for values in zip(*data.values())]
            return _text_from_tesseract_rows(rows)
        except Exception:
            pass
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "page.png")
        image.save(png)
        proc = subprocess.run(["tesseract", png, "stdout", "tsv"], capture_output=True, timeout=300)
        if proc.returncode != 0:
            return None, None
        lines = proc.stdout.decode("utf-8", "replace").splitlines()
        if not lines:
            return None, None
        header = lines[0].split("\t")
        return _text_from_tesseract_rows([dict(zip(header, line.split("\t"))) for line in lines[1:]])


def pdf_form_fields(path):
    """Filled-in form fields (name -> value). Fillable claim forms often keep their answers only here."""
    pypdf = _module("pypdf")
    if not pypdf:
        return {}
    try:
        reader = pypdf.PdfReader(str(path))
        if reader.is_encrypted:
            reader.decrypt("")
        fields = reader.get_fields() or {}
    except Exception:
        return {}
    values = {}
    for name, field in fields.items():
        value = field.get("/V") if hasattr(field, "get") else None
        if value is None:
            continue
        value = str(value).strip()
        if value in ("", "/Off", "Off"):
            continue
        values[str(name)] = value[1:] if value.startswith("/") else value
    return values


def pdf_tables(path, max_pages=40):
    """Ruled tables as (page number, rows). Needs pdfplumber."""
    plumber = _module("pdfplumber")
    if not plumber:
        return []
    found = []
    try:
        with plumber.open(str(path)) as pdf:
            for number, page in enumerate(pdf.pages[:max_pages], 1):
                for table in page.extract_tables() or []:
                    rows = [[norm_space(cell) for cell in row] for row in table if row]
                    filled = sum(1 for row in rows for cell in row if cell)
                    if len(rows) >= 2 and max(len(r) for r in rows) >= 2 and filled >= 4:
                        found.append((number, rows))
    except Exception:
        return found
    return found


# ---------------------------------------------------------------- other documents

class _HTMLText(HTMLParser):
    BLOCKS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "table", "section"}

    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in self.BLOCKS:
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" | ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(markup):
    parser = _HTMLText()
    parser.feed(markup or "")
    parser.close()
    text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def docx_text(path):
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"</w:tc>", " | ", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    xml = re.sub(r"<w:br/>", "\n", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml)).strip()


def read_email(path):
    """(text, [(attachment name, bytes)]) for an .eml file."""
    with open(path, "rb") as fh:
        message = BytesParser(policy=email_policy.default).parse(fh)
    head = [f"{h}: {message[h]}" for h in ("From", "To", "Cc", "Date", "Subject") if message[h]]
    body, text = message.get_body(preferencelist=("plain", "html")), ""
    if body is not None:
        content = body.get_content()
        text = html_to_text(content) if body.get_content_type() == "text/html" else content
    attachments = []
    for part in message.iter_attachments():
        data = part.get_payload(decode=True) or b""
        if data:
            attachments.append((part.get_filename() or "attachment", data))
    return "\n".join(head) + "\n\n" + text.strip(), attachments


# ---------------------------------------------------------------- classification

def _rx(pattern):
    return re.compile(pattern, re.I | re.M)


# Each class: a label, text signals with weights, and file-name signals.
# Scores add up; the top class wins, and its margin over the runner-up sets the confidence.
DOC_CLASSES = {
    "fnol": ("First notice of loss or loss notice", [
        (r"first notice of loss", 6), (r"\bfnol\b", 5), (r"notice of (?:loss|occurrence|claim)", 4),
        (r"(?:property|automobile|auto) loss notice", 6), (r"notice of occurrence", 5),
        (r"\bacord\s*(?:1|2|3)\b", 4), (r"date (?:and time )?of (?:loss|accident|occurrence)", 1.5),
        (r"description of (?:loss|accident|occurrence|damage)", 2), (r"reported by", 1),
        (r"loss location|location of loss", 1.5), (r"claim (?:intake|report form)", 2),
    ], [(r"fnol|loss[ _-]?notice|acord", 4)]),
    "declarations_page": ("Policy declarations page", [
        (r"declarations? page", 6), (r"^\s*(?:\w+ ){0,3}(?:policy )?declarations\s*$", 5),
        (r"policy period", 3), (r"named insured", 2), (r"total (?:annual )?premium|\bpremium\b", 2),
        (r"coverage a\b", 2), (r"coverage b\b", 1), (r"coverage c\b", 1), (r"coverage d\b", 1),
        (r"forms? and endorsements", 3), (r"limits? of (?:liability|insurance)", 2),
        (r"\bdeductibles?\b", 1), (r"mortgagee", 1), (r"policy (?:number|no\.?)", 1),
    ], [(r"\bdec(?:s|laration)?s?\b|dec[ _-]?page", 5)]),
    "policy_form": ("Policy form or endorsement", [
        (r"this endorsement changes the policy", 7), (r"in consideration of the premium", 4),
        (r"\"you\" and \"your\" refer", 5), (r"\bdefinitions\b", 1), (r"\bexclusions\b", 2),
        (r"we (?:will|do) not (?:pay|cover|insure)", 3), (r"we will pay", 2), (r"\bconditions\b", 1),
        (r"(?:copyright|copyrighted material),? insurance services office|iso properties", 4),
        (r"\b(?:HO|CP|CG|PP|DP|CA|IL)\s?\d{2}\s?\d{2}\b", 2), (r"section i\b.{0,30}(?:property|coverages)", 3),
    ], [(r"policy|endorsement|form", 2)]),
    "proof_of_loss": ("Proof of loss", [
        (r"sworn statement in proof of loss", 8), (r"proof of loss", 5), (r"whole loss and damage", 3),
        (r"amount claimed", 2), (r"subscribed and sworn", 3), (r"notary public", 1),
        (r"actual cash value of (?:said|the) property", 2),
    ], [(r"proof[ _-]?of[ _-]?loss|\bpol\b|\bspol\b", 5)]),
    "estimate": ("Repair or replacement estimate", [
        (r"xactimate", 5), (r"replacement cost value|\brcv\b", 3), (r"actual cash value|\bacv\b", 2),
        (r"\bdeprec", 2), (r"line item totals?", 4), (r"overhead (?:and|&) profit|\bo&p\b", 3),
        (r"price list:?", 2), (r"recap (?:by|of) (?:room|category|areas?)", 4),
        (r"summary for (?:dwelling|contents|other structures|coverage)", 4),
        (r"\b\d[\d,]*\.\d{2}\s+(?:SF|LF|SQ|SY|EA|HR|CF|CY)\b", 3), (r"\bestimate\b", 1),
        (r"scope of (?:work|repairs?|loss)", 2), (r"date inspected|type of loss", 1.5),
        (r"\bccc\s*one\b|\bmitchell\b|\baudatex\b", 3), (r"body labor|paint (?:labor|materials)|refinish", 2),
    ], [(r"estimate|xact|\besx\b|scope|bid|quote", 3)]),
    "invoice": ("Invoice", [
        (r"\binvoice\b", 4), (r"invoice (?:#|no\.?|number|date)", 3), (r"bill to", 2),
        (r"(?:amount|balance|total) due", 3), (r"remit (?:to|payment)", 2), (r"due date|terms:? net", 2),
        (r"\bsubtotal\b", 1),
    ], [(r"invoice|\binv\b|bill", 3)]),
    "mitigation_records": ("Mitigation and drying records", [
        (r"(?:drying|moisture|psychrometric) (?:log|record|report|chart)", 6), (r"moisture (?:map|readings?)", 5),
        (r"dehumidifier|air mover|air scrubber", 3), (r"grains per pound|\bgpp\b", 4),
        (r"water (?:mitigation|extraction)", 3), (r"\biicrc\b|\bs500\b", 3), (r"equipment (?:log|days)", 2),
    ], [(r"dry(?:ing)?|moisture|mitigation", 3)]),
    "receipt": ("Receipt", [
        (r"\breceipt\b", 3), (r"thank you for (?:your )?(?:purchase|shopping|business)", 3),
        (r"cash tendered|change due", 3), (r"\b(?:visa|mastercard|amex|discover|debit)\b", 1),
        (r"store #|register|cashier|trans(?:action)? #", 3), (r"\bsubtotal\b", 1),
    ], [(r"receipt|rcpt", 4)]),
    "contents_inventory": ("Contents or personal property inventory", [
        (r"(?:personal property|contents) (?:inventory|list|schedule)", 6),
        (r"inventory of (?:damaged|lost|destroyed|stolen)", 5), (r"item description", 2),
        (r"\bage\b|years? old", 1), (r"original (?:cost|price)|purchase (?:date|price)", 2),
        (r"replacement cost", 1), (r"\b(?:qty|quantity)\b", 1), (r"brand|model", 1),
    ], [(r"inventory|contents|personal[ _-]?property", 4)]),
    "photo_report": ("Photo report", [
        (r"photo(?:graph)? (?:sheet|log|report|documentation)", 6), (r"\bphoto\s*#?\s*\d+", 2),
        (r"date taken", 3), (r"taken by", 2),
    ], [(r"photo[ _-]?(?:report|sheet|log)", 4)]),
    "incident_report": ("Police, fire, or incident report", [
        (r"police (?:department|report)|sheriff", 4), (r"incident report", 4),
        (r"(?:report|case|incident) (?:no\.?|number|#)", 2), (r"\bofficer\b|\bbadge\b", 3),
        (r"fire (?:department|marshal|incident)|\bnfirs\b", 5), (r"(?:crash|accident|collision) report", 5),
        (r"\boffense\b|\bsuspect\b", 2),
    ], [(r"police|fire[ _-]?report|incident|crash", 4)]),
    "medical": ("Medical record or bill", [
        (r"\bdiagnos(?:is|es)\b|\bicd-?10\b", 3), (r"\bcpt\b", 2), (r"\bpatient\b", 2),
        (r"date of service", 3), (r"chief complaint|history of present illness", 4), (r"physician|provider", 1),
        (r"\bub-?04\b|\bcms-?1500\b|\bhcfa\b", 5), (r"treatment plan", 2),
    ], [(r"medical|\bmed\b|records|hospital|clinic", 3)]),
    "expert_report": ("Engineer or expert report", [
        (r"engineer(?:ing)? report|structural engineer", 5), (r"cause and origin", 5), (r"\bforensic\b", 3),
        (r"findings and conclusions|our conclusions", 3), (r"scope of (?:our )?(?:investigation|assignment)", 3),
        (r"\bP\.\s?E\.(?:\s|,)", 2),
    ], [(r"engineer|expert|forensic", 4)]),
    "coverage_letter": ("Coverage letter (reservation of rights, denial, or coverage position)", [
        (r"reservation of rights", 8), (r"(?:deny|denying|denial of|declin\w*)\s+(?:your\s+|the\s+|this\s+)?claim", 6),
        (r"coverage (?:position|determination|decision)", 5), (r"the policy (?:states|provides|reads)", 2),
        (r"^\s*dear\b", 1), (r"\bexclusion\b", 1),
    ], [(r"\bror\b|reservation|denial|coverage[ _-]?letter", 5)]),
    "payment_record": ("Payment letter, check, or ledger", [
        (r"payment (?:letter|summary|ledger|history|explanation)", 5), (r"pay to the order of", 6),
        (r"check (?:no\.?|number|#)", 3), (r"\bpayee\b", 2), (r"amount paid|total paid|prior payments?", 3),
        (r"(?:eft|ach) (?:payment|deposit)", 3),
    ], [(r"payment|check|ledger", 3)]),
    "statement": ("Recorded statement or examination under oath", [
        (r"recorded statement", 6), (r"examination under oath|\beuo\b", 6), (r"^\s*q[:.]\s", 3),
        (r"^\s*a[:.]\s", 2), (r"\btranscript\b", 3), (r"court reporter|deponent|deposition", 4),
    ], [(r"statement|transcript|\beuo\b", 4)]),
    "valuation_report": ("Vehicle or property valuation report", [
        (r"total loss valuation|market valuation|vehicle valuation", 6), (r"comparable vehicles?", 4),
        (r"base value|adjusted vehicle value|condition adjustment", 3),
    ], [(r"valuation|total[ _-]?loss", 4)]),
    "appraisal": ("Appraisal demand or award", [
        (r"appraisal award", 7), (r"\bumpire\b", 4), (r"demand(?:s)? (?:for )?appraisal|invok\w+ appraisal", 5),
    ], [(r"appraisal|umpire", 4)]),
    "correspondence": ("Letter or email", [
        (r"^\s*dear\b", 3), (r"^\s*(?:sincerely|regards|best regards|respectfully),?\s*$", 2),
        (r"^\s*re:\s", 2), (r"^from:\s.+$", 2), (r"^subject:\s", 2), (r"^\s*cc:", 1),
    ], [(r"letter|email|corresp|\bltr\b", 3)]),
}
CLASS_LABELS = {k: v[0] for k, v in DOC_CLASSES.items()}
CLASS_LABELS.update({"photo": "Photo", "spreadsheet": "Spreadsheet", "packet": "Packet of several documents",
                     "unknown": "Not classified"})
_COMPILED = {k: ([(_rx(p), w) for p, w in sig], [(_rx(p), w) for p, w in fn])
             for k, (_, sig, fn) in DOC_CLASSES.items()}

SUBTYPES = [
    ("estimate", "xactimate", _rx(r"xactimate|price list:?\s*[A-Z]{2}[A-Z0-9_]{3,}|line item totals?:")),
    ("estimate", "vehicle_estimate", _rx(r"\bccc\s*one\b|\bmitchell\b|\baudatex\b|body labor|refinish")),
    ("policy_form", "endorsement", _rx(r"this endorsement changes the policy")),
    ("coverage_letter", "reservation_of_rights", _rx(r"reservation of rights")),
    ("coverage_letter", "denial", _rx(r"(?:deny|denying|denial of|declin\w*)\s+(?:your\s+|the\s+|this\s+)?claim")),
    ("medical", "medical_bill", _rx(r"\bub-?04\b|\bcms-?1500\b|\bhcfa\b|statement of charges|amount billed")),
    ("incident_report", "fire_report", _rx(r"fire (?:department|marshal|incident)|\bnfirs\b")),
    ("incident_report", "police_report", _rx(r"police|sheriff|\bofficer\b|\bbadge\b")),
    ("statement", "examination_under_oath", _rx(r"examination under oath|\beuo\b")),
    ("invoice", "mitigation_invoice", _rx(r"mitigation|water extraction|dehumidifier|air mover|drying")),
]


def classify_text(text, filename=""):
    """(class, confidence 0-1, [(class, score), ...]) for a page or document."""
    scores = {}
    name = (filename or "").lower()
    for cls, (signals, name_signals) in _COMPILED.items():
        score = sum(w for regex, w in signals if regex.search(text or ""))
        score += sum(w for regex, w in name_signals if name and regex.search(name))
        if score:
            scores[cls] = score
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:3]
    if not ranked or ranked[0][1] < 3:
        return "unknown", 0.0, ranked
    first = ranked[0][1]
    second = ranked[1][1] if len(ranked) > 1 else 0
    return ranked[0][0], round(first / (first + second + 3), 2), ranked


def subtype_for(cls, text):
    for parent, subtype, regex in SUBTYPES:
        if parent == cls and regex.search(text or ""):
            return subtype
    return None


def segment_pages(page_results):
    """Group consecutive pages into documents. page_results: [(class, confidence, ranked), ...]."""
    segments = []
    for number, (cls, conf, ranked) in enumerate(page_results, 1):
        score = ranked[0][1] if ranked else 0
        strong = cls != "unknown" and conf >= REVIEW_CONFIDENCE and score >= 4
        if segments and (not strong or cls == segments[-1]["class"]):
            segments[-1]["end"] = number
        elif segments and segments[-1]["class"] == "unknown" and segments[-1]["start"] == segments[-1]["end"] == 1:
            segments[-1].update({"class": cls, "confidence": conf, "end": number})
        else:
            segments.append({"start": number, "end": number, "class": cls if strong else "unknown",
                             "confidence": conf if strong else 0.0})
    return [{"pages": f"{s['start']}-{s['end']}" if s["end"] > s["start"] else str(s["start"]),
             "class": s["class"], "confidence": s["confidence"]} for s in segments]


def classify_record(rec, page_texts, filename, extra_text=""):
    """Set class, confidence, subtype, alternatives, and page segments on a manifest record."""
    page_results = [classify_text(t) for t in page_texts]
    segments = segment_pages(page_results) if len(page_texts) > 1 else []
    head = "\n".join(page_texts[:3]) + "\n" + (extra_text or "")
    cls, conf, ranked = classify_text(head, filename)
    distinct = {s["class"] for s in segments if s["class"] != "unknown"}
    if len(distinct) > 1:
        rec["class"], rec["class_confidence"] = "packet", min(s["confidence"] for s in segments if s["class"] != "unknown")
    else:
        rec["class"], rec["class_confidence"] = cls, conf
    rec["class_source"] = "rules"
    rec["class_alternatives"] = [{"class": c, "score": round(s, 1)} for c, s in ranked]
    rec["subtype"] = subtype_for(rec["class"], "\n".join(page_texts) + "\n" + (extra_text or ""))
    rec["segments"] = segments if len(distinct) > 1 else []
    for seg in rec["segments"]:
        pages = parse_pages(seg["pages"])
        seg["subtype"] = subtype_for(seg["class"], "\n".join(page_texts[p - 1] for p in pages))
    rec["needs_review"] = rec["class"] == "unknown" or rec["class_confidence"] < REVIEW_CONFIDENCE \
        or any(s["class"] == "unknown" for s in rec["segments"])


# ---------------------------------------------------------------- workspace

class Options:
    def __init__(self, ocr=True, max_ocr_pages=MAX_OCR_PAGES, tables=True, force=False, review_images=True):
        self.ocr, self.tables, self.force, self.review_images = ocr, tables, force, review_images
        self.ocr_budget = max_ocr_pages
        self.extra = {}


class Workspace:
    def __init__(self, root):
        self.root = Path(root)

    @property
    def manifest_path(self):
        return self.root / "manifest.json"

    def exists(self):
        return self.manifest_path.exists()

    def load(self):
        if self.manifest_path.exists():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return {"schema": SCHEMA_VERSION, "created": now_iso(), "documents": [], "notes": []}

    def save(self, manifest):
        self.root.mkdir(parents=True, exist_ok=True)
        manifest["schema"], manifest["updated"] = SCHEMA_VERSION, now_iso()
        tmp = self.manifest_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.manifest_path)

    def sub(self, name):
        path = self.root / name
        path.mkdir(parents=True, exist_ok=True)
        return path

    def rel(self, path):
        return Path(path).resolve().relative_to(self.root.resolve()).as_posix()

    def document(self, manifest, doc_id):
        for rec in manifest["documents"]:
            if rec["doc_id"] == doc_id:
                return rec
        raise SystemExit(f"No document {doc_id} in {self.manifest_path}")


_PAGE_MARK = re.compile(r"^<!-- page (\d+) \| ([^>]*?) -->$", re.M)


def write_page_text(ws, doc_id, title, pages):
    """pages: [{text, method, conf}]. Writes text/<doc_id>.md with a marker line before each page."""
    out = [f"# {doc_id}: {title}", ""]
    for number, page in enumerate(pages, 1):
        meta = page.get("method", "text-layer")
        if page.get("conf") is not None:
            meta += f" conf={page['conf']:.0f}"
        out += [f"<!-- page {number} | {meta} -->", (page.get("text") or "").rstrip(), ""]
    path = ws.sub("text") / f"{doc_id}.md"
    path.write_text("\n".join(out), encoding="utf-8")
    return ws.rel(path)


def read_pages(ws_root, rec_or_path):
    """[{page, method, text}] from a text/<doc_id>.md file."""
    path = rec_or_path if isinstance(rec_or_path, (str, Path)) else rec_or_path.get("text_path")
    if not path:
        return []
    path = Path(ws_root) / path if not Path(path).is_absolute() else Path(path)
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    marks = list(_PAGE_MARK.finditer(raw))
    pages = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(raw)
        pages.append({"page": int(m.group(1)), "method": m.group(2), "text": raw[m.end():end].strip("\n")})
    return pages


def quote_check(ws_root, rec, page, quote, fuzzy=0.85):
    """Is quote on that page (or, with page 'form', in a form field)? Returns (status, ratio)."""
    if not quote:
        return "no_quote", 0.0
    if str(page).lower() == "form":
        form_path = rec.get("form_fields")
        values = json.loads((Path(ws_root) / form_path).read_text()) if form_path else {}
        text = "\n".join(f"{k}: {v}" for k, v in values.items())
        method = "form"
    else:
        pages = {p["page"]: p for p in read_pages(ws_root, rec)}
        try:
            entry = pages.get(int(page))
        except (TypeError, ValueError):
            entry = None
        if entry is None:
            return "page_missing", 0.0
        text, method = entry["text"], entry["method"]
    if match_key(quote) and match_key(quote) in match_key(text):
        return ("found_ocr" if method.startswith("ocr") else "found"), 1.0
    ratio = fuzzy_find(quote, text)
    if ratio >= fuzzy:
        return "close_match", round(ratio, 3)
    return "not_found", round(ratio, 3)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def new_record(doc_id, path, name, parent=None):
    path = Path(path)
    return {"doc_id": doc_id, "name": name, "source": str(path.resolve()), "sha256": None,
            "bytes": path.stat().st_size, "ext": path.suffix.lower(), "kind": None, "status": "ok",
            "parent": parent, "pages": None, "class": "unknown", "class_confidence": 0.0,
            "class_source": "rules", "subtype": None, "segments": [], "needs_review": False,
            "text_path": None, "summary": "", "warnings": []}


def _ocr_page(path, index, opts, rec, ws):
    """OCR one page within the run's budget. Returns (text, conf) or (None, None)."""
    if not opts.ocr or opts.ocr_budget <= 0 or not shutil.which("tesseract"):
        if opts.ocr and opts.ocr_budget <= 0:
            rec.setdefault("ocr_skipped_pages", []).append(index + 1)
        return None, None
    image = render_pdf_page(path, index, OCR_DPI)
    if image is None:
        return None, None
    opts.ocr_budget -= 1
    return ocr_image(image)


def save_review_image(ws, rec, index, path=None, image=None):
    """Save a page image to pages/ so a person or Claude can look at it."""
    if image is None and path is not None:
        image = render_pdf_page(path, index, VIEW_DPI)
    if image is None:
        return None
    out = ws.sub("pages") / f"{rec['doc_id']}-p{index + 1:03d}.png"
    image.convert("RGB").save(out)
    return ws.rel(out)


def process_pdf(ws, rec, path, opts):
    rec["kind"] = "pdf"
    try:
        texts, warnings = pdf_page_texts(path)
    except PdfLocked:
        rec["status"] = "locked"
        rec["warnings"].append("Password-protected. Ask for an unlocked copy; never try to remove the password.")
        return []
    rec["warnings"] += warnings
    if not texts:
        count = pdf_page_count(path)
        if not count:
            rec["status"] = "unreadable"
            rec["warnings"].append("Couldn't read any pages from this PDF.")
            return []
        texts = [""] * count
    pages, review = [], []
    for index, text in enumerate(texts):
        text, method, conf = text or "", "text-layer", None
        if len(text.strip()) < MIN_TEXT_CHARS:
            ocr_text, ocr_conf = _ocr_page(path, index, opts, rec, ws)
            if ocr_text and len(ocr_text.strip()) > len(text.strip()):
                text, method, conf = ocr_text, "ocr", ocr_conf
            if method != "ocr" or (conf is not None and conf < LOW_OCR_CONFIDENCE):
                review.append(index + 1)
        pages.append({"text": text, "method": method, "conf": conf})
    rec["pages"] = len(pages)
    rec["text_path"] = write_page_text(ws, rec["doc_id"], rec["name"], pages)
    rec["ocr_pages"] = [i for i, p in enumerate(pages, 1) if p["method"] == "ocr"]
    rec["visual_review_pages"] = review
    look_at = sorted(set(review) | set(rec["ocr_pages"]))[:25]
    if look_at and opts.review_images:
        rec["page_images"] = [img for img in (save_review_image(ws, rec, p - 1, path=path) for p in look_at) if img]
    forms = pdf_form_fields(path)
    if forms:
        out = ws.sub("forms") / f"{rec['doc_id']}.json"
        out.write_text(json.dumps(forms, indent=2, ensure_ascii=False), encoding="utf-8")
        rec["form_fields"], rec["form_field_count"] = ws.rel(out), len(forms)
    if opts.tables:
        tables = []
        for n, (page_no, rows) in enumerate(pdf_tables(path), 1):
            out = ws.sub("tables") / f"{rec['doc_id']}-t{n}-p{page_no}.csv"
            _write_csv(out, rows)
            tables.append(ws.rel(out))
        if tables:
            rec["tables"] = tables
    form_text = "\n".join(f"{k}: {v}" for k, v in forms.items())
    classify_record(rec, [p["text"] for p in pages], rec["name"], form_text)
    rec["sensitive_pages"] = [i for i, p in enumerate(pages, 1) if find_sensitive(p["text"])]
    bits = [plural(rec["pages"], "page")]
    if rec["ocr_pages"]:
        bits.append(f"OCR on pages {page_spec(rec['ocr_pages'])}")
    if forms:
        bits.append(plural(len(forms), "form field"))
    rec["summary"] = "; ".join(bits)
    return []


def _write_csv(path, rows):
    import csv
    with open(path, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(rows)


def process_textdoc(ws, rec, path, opts):
    ext, extra = rec["ext"], []
    if ext == ".eml":
        rec["kind"] = "email"
        text, attachments = read_email(path)
        folder = ws.sub(f"attachments/{rec['doc_id']}")
        for name, data in attachments:
            target = folder / safe_name(name)
            stem, n = target.stem, 2
            while target.exists():
                target = folder / f"{stem}-{n}{target.suffix}"
                n += 1
            target.write_bytes(data)
            extra.append(target)
        if attachments:
            rec["attachments"] = len(attachments)
    elif ext == ".docx":
        rec["kind"], text = "word", docx_text(path)
    elif ext in (".html", ".htm"):
        rec["kind"], text = "html", html_to_text(Path(path).read_text(encoding="utf-8", errors="replace"))
    else:
        rec["kind"], text = "text", Path(path).read_text(encoding="utf-8", errors="replace")
    rec["pages"] = 1
    rec["text_path"] = write_page_text(ws, rec["doc_id"], rec["name"], [{"text": text, "method": rec["kind"]}])
    classify_record(rec, [text], rec["name"])
    if rec["kind"] == "email" and rec["class"] == "unknown":
        rec["class"], rec["class_confidence"], rec["needs_review"] = "correspondence", 0.6, False
    rec["sensitive_pages"] = [1] if find_sensitive(text) else []
    rec["summary"] = plural(len(text.split()), "word") + (f"; {plural(len(extra), 'attachment')}" if extra else "")
    return extra


def process_archive(ws, rec, path, opts):
    rec["kind"], extracted = "archive", []
    try:
        with zipfile.ZipFile(path) as archive:
            members = [m for m in archive.infolist() if not m.is_dir()]
            total = sum(m.file_size for m in members)
            if len(members) > MAX_ARCHIVE_MEMBERS or total > MAX_ARCHIVE_BYTES:
                rec["status"] = "skipped"
                rec["warnings"].append(f"Archive too large to unpack here ({len(members)} files, {total:,} bytes).")
                return []
            folder = ws.sub(f"attachments/{rec['doc_id']}")
            for member in members:
                parts = [safe_name(p) for p in member.filename.replace("\\", "/").split("/") if p not in ("", ".", "..")]
                if not parts or parts[-1].startswith("._") or "__MACOSX" in member.filename:
                    continue
                target = folder.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                extracted.append(target)
    except (zipfile.BadZipFile, RuntimeError) as exc:
        rec["status"] = "unreadable"
        rec["warnings"].append(f"Couldn't open the archive ({exc}). If it's password-protected, ask for an unlocked copy.")
        return []
    rec["summary"] = plural(len(extracted), "file") + " unpacked"
    return extracted


def process_image_basic(ws, rec, path, opts):
    """Basic inventory only: record an image as a photo. claims-document-pipeline reads EXIF, duplicates, and OCR."""
    rec.update({"kind": "image", "pages": 1, "class": "photo", "class_confidence": 0.9,
                "summary": "image (EXIF dates, duplicates, and OCR need claims-document-pipeline)"})
    return []


def process_table_basic(ws, rec, path, opts):
    """Basic inventory only: each sheet as one page of text. claims-document-pipeline checks the sheets."""
    import csv
    rec["kind"], sheets = "spreadsheet", []
    try:
        if rec["ext"] in (".csv", ".tsv"):
            raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
            sheets.append((Path(path).stem, list(csv.reader(raw.splitlines(), delimiter="\t" if rec["ext"] == ".tsv" else ","))))
        elif _module("openpyxl"):
            import openpyxl
            book = openpyxl.load_workbook(path, data_only=True, read_only=True)
            sheets = [(sh.title, [["" if c is None else str(c) for c in row] for row in sh.iter_rows(values_only=True)])
                      for sh in book.worksheets]
        else:
            rec["status"] = "not_processed"
            rec["warnings"].append("Reading Excel files needs openpyxl: " + INSTALL_HINTS["openpyxl"])
            return []
    except Exception as exc:
        rec["status"] = "unreadable"
        rec["warnings"].append(f"Couldn't read the spreadsheet ({type(exc).__name__}).")
        return []
    pages = [{"text": f"Sheet: {name}\n" + "\n".join(" | ".join(r) for r in rows[:400] if any(r)), "method": "sheet"}
             for name, rows in sheets]
    rec["pages"] = len(pages)
    rec["text_path"] = write_page_text(ws, rec["doc_id"], rec["name"], pages)
    classify_record(rec, [p["text"] for p in pages], rec["name"])
    if rec["class"] == "unknown":
        rec["class"] = "spreadsheet"
    rec["sensitive_pages"] = [i for i, p in enumerate(pages, 1) if find_sensitive(p["text"])]
    rec["summary"] = plural(len(pages), "sheet") + " (totals and checks need claims-document-pipeline)"
    return []


def default_handlers():
    """Handlers for the basic inventory. run_pipeline.py replaces the image and spreadsheet ones with full processors."""
    handlers = {".pdf": process_pdf, ".zip": process_archive}
    for ext in (".txt", ".md", ".eml", ".docx", ".html", ".htm", ".rtf", ".json", ".xml"):
        handlers[ext] = process_textdoc
    for ext in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".heif", ".webp", ".bmp", ".gif"):
        handlers[ext] = process_image_basic
    for ext in (".csv", ".tsv", ".xlsx", ".xlsm"):
        handlers[ext] = process_table_basic
    return handlers


def iter_input_files(inputs, ws_root):
    """(path, display name) for every file under the inputs, skipping the workspace and hidden files."""
    ws_root = Path(ws_root).resolve()
    for item in inputs:
        item = Path(item)
        if item.is_file():
            yield item, item.name
            continue
        if not item.is_dir():
            print(f"warning: {item} not found", file=sys.stderr)
            continue
        for path in sorted(item.rglob("*")):
            rel_parts = path.relative_to(item).parts
            if not path.is_file() or path.name in SKIP_NAMES or path.name.startswith(("~$", ".")):
                continue
            if any(part.startswith(".") for part in rel_parts) or ws_root in path.resolve().parents:
                continue
            yield path, path.relative_to(item).as_posix()


def build_workspace(inputs, ws_root, handlers=None, opts=None, log=None):
    """Process every input file into the workspace. Unchanged files keep their IDs and results."""
    handlers = handlers or default_handlers()
    opts = opts or Options()
    log = log or (lambda msg: print(msg, file=sys.stderr))
    ws = Workspace(ws_root)
    manifest = ws.load()
    old = manifest.get("documents", [])
    by_key = {(d["source"], d["sha256"]): d for d in old}
    children = {}
    for d in old:
        if d.get("parent"):
            children.setdefault(d["parent"], []).append(d)
    next_id = 1 + max([int(re.sub(r"\D", "", d["doc_id"]) or 0) for d in old] or [0])
    queue = [(path, name, None) for path, name in iter_input_files(inputs, ws_root)]
    docs, seen_sha, used_ids = [], {}, set()

    def keep_old(rec):
        docs.append(rec)
        used_ids.add(rec["doc_id"])
        seen_sha.setdefault(rec["sha256"], rec["doc_id"])
        for child in children.get(rec["doc_id"], []):
            keep_old(child)

    while queue:
        path, name, parent = queue.pop(0)
        sha = sha256_file(path)
        prev = by_key.get((str(Path(path).resolve()), sha))
        if prev and prev["doc_id"] not in used_ids and not opts.force:
            keep_old(prev)
            continue
        if prev and prev["doc_id"] not in used_ids:
            doc_id = prev["doc_id"]
        else:
            doc_id, next_id = f"D{next_id:03d}", next_id + 1
        used_ids.add(doc_id)
        rec = new_record(doc_id, path, name, parent)
        rec["sha256"] = sha
        if sha in seen_sha:
            original = next(d for d in docs if d["doc_id"] == seen_sha[sha])
            rec.update({"status": "duplicate", "duplicate_of": original["doc_id"], "kind": original.get("kind"),
                        "class": original.get("class"), "class_confidence": original.get("class_confidence"),
                        "summary": f"Same file as {original['doc_id']}"})
            docs.append(rec)
            continue
        seen_sha[sha] = doc_id
        handler = handlers.get(rec["ext"])
        if handler is None and Path(path).read_bytes()[:5] == b"%PDF-":
            handler = handlers.get(".pdf")
        log(f"{doc_id} {name}")
        if handler is None:
            rec.update({"kind": "other", "status": "not_processed"})
            rec["warnings"].append(f"No processor for {rec['ext'] or 'files without an extension'}; look at it directly.")
            extra = []
        else:
            try:
                extra = handler(ws, rec, Path(path), opts) or []
            except Exception as exc:
                rec["status"] = "error"
                rec["warnings"].append(f"Processing failed: {type(exc).__name__}: {exc}")
                extra = []
        if prev and prev.get("class_source") == "reviewed":
            for key in ("class", "class_confidence", "class_source", "subtype", "segments", "needs_review", "review_note"):
                if key in prev:
                    rec[key] = prev[key]
        docs.append(rec)
        for child in extra:
            queue.append((Path(child), f"{name} > {Path(child).name}", doc_id))
    manifest["documents"] = docs
    manifest["inputs"] = [str(Path(i).resolve()) for i in inputs]
    manifest["tools"] = capabilities()
    if opts.ocr and opts.ocr_budget <= 0:
        manifest.setdefault("notes", []).append(
            f"{now_iso()}: OCR stopped at the page limit. Rerun with a higher --max-ocr-pages for the rest.")
    ws.save(manifest)
    return manifest


# ---------------------------------------------------------------- index

def write_index(ws_root, manifest=None, extra_sections=None):
    ws = Workspace(ws_root)
    manifest = manifest or ws.load()
    docs = manifest["documents"]
    pages = sum(d.get("pages") or 0 for d in docs if d.get("status") != "duplicate")
    lines = ["# Claim workspace index", "",
             f"Updated {manifest.get('updated', now_iso())}. {len(docs)} documents, {pages} pages.", "",
             "## Documents", "", "| ID | File | Type | Class | Pages | Notes |", "|---|---|---|---|---|---|"]
    for d in docs:
        cls = d.get("class") or "unknown"
        label = cls + (f" ({d['subtype']})" if d.get("subtype") else "")
        if d.get("class_source") == "reviewed":
            label += ", reviewed"
        elif cls not in ("unknown",) and d.get("class_confidence"):
            label += f", {d['class_confidence']:.2f}"
        note = d.get("summary", "")
        if d.get("status") not in ("ok", None, "duplicate"):
            note = f"**{d['status']}**. " + note
        name = d["name"].replace("|", "/")
        lines.append(f"| {d['doc_id']} | {name} | {d.get('kind') or ''} | {label} | {d.get('pages') or ''} | {note} |")
    packets = [d for d in docs if d.get("segments")]
    if packets:
        lines += ["", "## Packets split by page", "", "| ID | Pages | Class |", "|---|---|---|"]
        for d in packets:
            for s in d["segments"]:
                sub = f" ({s['subtype']})" if s.get("subtype") else ""
                lines.append(f"| {d['doc_id']} | {s['pages']} | {s['class']}{sub} |")
    look = []
    for d in docs:
        if d.get("status") in ("locked", "unreadable", "error", "not_processed", "skipped"):
            look.append(f"- {d['doc_id']} {d['name']}: {d['status']}. {' '.join(d.get('warnings', []))}")
        if d.get("visual_review_pages"):
            imgs = ", ".join(i for i in d.get("page_images", []) if any(f"-p{p:03d}" in i for p in d["visual_review_pages"])) or "no image (install a renderer)"
            look.append(f"- {d['doc_id']} pages {page_spec(d['visual_review_pages'])}: no text layer or weak OCR. Look at: {imgs}")
        if d.get("needs_review") and d.get("class_source") != "reviewed" and d.get("status") == "ok":
            alts = ", ".join(f"{a['class']} {a['score']}" for a in d.get("class_alternatives", [])) or "no signals"
            look.append(f"- {d['doc_id']} {d['name']}: class unclear ({alts}). Read it and relabel.")
    if look:
        lines += ["", "## Needs a look", ""] + look
    dups = [d for d in docs if d.get("status") == "duplicate"]
    if dups:
        lines += ["", "## Exact duplicates", ""] + [f"- {d['doc_id']} {d['name']} is the same file as {d['duplicate_of']}" for d in dups]
    sens = [d for d in docs if d.get("sensitive_pages")]
    if sens:
        lines += ["", "## Sensitive numbers", "",
                  "These pages hold what looks like a Social Security, card, or account number. Mask it (last 4 digits only) in anything you write.", ""]
        lines += [f"- {d['doc_id']} {d['name']}: page {page_spec(d['sensitive_pages'])}" for d in sens]
    for title, body in (extra_sections or []):
        lines += ["", f"## {title}", ""] + body
    notes = manifest.get("notes") or []
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes[-10:]]
    out = ws.root / "index.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------- commands

def _cmd_check(args):
    caps = capabilities()
    for key in ("pdf_text", "ocr", "render", "openpyxl", "xlrd"):
        state = "yes" if caps[key] else "no"
        hint = "" if caps[key] else f"   ({INSTALL_HINTS[key]})"
        print(f"{key:9} {state}{hint}")
    print(json.dumps(caps, indent=2) if args.json else "")


def _cmd_inventory(args):
    opts = Options(ocr=not args.no_ocr, max_ocr_pages=args.max_ocr_pages, tables=not args.no_tables, force=args.force)
    manifest = build_workspace(args.inputs, args.workspace, opts=opts)
    out = write_index(args.workspace, manifest)
    print(f"{len(manifest['documents'])} documents. Index: {out}")


def _cmd_text(args):
    path = Path(args.file)
    with tempfile.TemporaryDirectory() as tmp:
        ws = Workspace(tmp)
        rec = new_record("D000", path, path.name)
        handler = default_handlers().get(path.suffix.lower())
        if handler is None:
            raise SystemExit(f"No text reader for {path.suffix}")
        handler(ws, rec, path, Options(ocr=not args.no_ocr, tables=False, review_images=False))
        if rec["status"] != "ok":
            print(f"{path.name}: {rec['status']}. " + " ".join(rec["warnings"]), file=sys.stderr)
        for page in read_pages(tmp, rec):
            print(f"<!-- page {page['page']} | {page['method']} -->\n{page['text']}\n")


def _cmd_show(args):
    ws = Workspace(args.workspace)
    rec = ws.document(ws.load(), args.doc)
    wanted = set(parse_pages(args.pages)) if args.pages else None
    for page in read_pages(ws.root, rec):
        if wanted is None or page["page"] in wanted:
            print(f"<!-- {rec['doc_id']} page {page['page']} | {page['method']} -->\n{page['text']}\n")


def _cmd_find(args):
    ws = Workspace(args.workspace)
    needle = match_key(args.phrase)
    hits = 0
    for rec in ws.load()["documents"]:
        if args.doc and rec["doc_id"] != args.doc:
            continue
        for page in read_pages(ws.root, rec):
            for line in page["text"].splitlines():
                if needle and needle in match_key(line):
                    print(f"{rec['doc_id']} p{page['page']}: {line.strip()}")
                    hits += 1
    if not hits:
        print("No matches. Try fewer words; OCR text can split or misspell words.")


def _cmd_relabel(args):
    ws = Workspace(args.workspace)
    manifest = ws.load()
    rec = ws.document(manifest, args.doc)
    if args.cls not in CLASS_LABELS:
        raise SystemExit(f"Unknown class {args.cls}. Use one of: {', '.join(sorted(CLASS_LABELS))}")
    if args.pages:
        total = rec.get("pages") or 1
        per_page = [("unknown", None)] * total
        for seg in rec.get("segments") or [{"pages": f"1-{total}", "class": rec.get("class", "unknown"),
                                            "subtype": rec.get("subtype")}]:
            for p in parse_pages(seg["pages"], total):
                per_page[p - 1] = (seg["class"], seg.get("subtype"))
        for p in parse_pages(args.pages, total):
            per_page[p - 1] = (args.cls, args.subtype or None)
        segments, start = [], 1
        for i in range(1, total + 1):
            if i == total or per_page[i] != per_page[i - 1]:
                segments.append({"pages": f"{start}-{i}" if i > start else str(start), "class": per_page[i - 1][0],
                                 "confidence": 1.0, "subtype": per_page[i - 1][1]})
                start = i + 1
        rec["segments"] = segments if len({s["class"] for s in segments}) > 1 else []
        rec["class"] = "packet" if rec["segments"] else args.cls
    else:
        rec["class"], rec["segments"] = args.cls, []
    if args.subtype is not None and not args.pages:
        rec["subtype"] = args.subtype or None
    rec.update({"class_confidence": 1.0, "class_source": "reviewed", "needs_review": False})
    if args.note:
        rec["review_note"] = args.note
    ws.save(manifest)
    write_index(ws.root, manifest)
    print(f"{rec['doc_id']}: {rec['class']}" + (f" ({len(rec['segments'])} parts)" if rec["segments"] else ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="list the optional tools that are installed")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_check)
    p = sub.add_parser("inventory", help="build a basic workspace (PDFs, emails, Word, text, HTML, ZIP)")
    p.add_argument("inputs", nargs="+")
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    p.add_argument("--no-ocr", action="store_true")
    p.add_argument("--max-ocr-pages", type=int, default=MAX_OCR_PAGES)
    p.add_argument("--no-tables", action="store_true")
    p.add_argument("--force", action="store_true", help="reprocess files that haven't changed")
    p.set_defaults(func=_cmd_inventory)
    p = sub.add_parser("text", help="print the page text of one file")
    p.add_argument("file")
    p.add_argument("--no-ocr", action="store_true")
    p.set_defaults(func=_cmd_text)
    p = sub.add_parser("show", help="print pages of a document in a workspace")
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    p.add_argument("--doc", required=True)
    p.add_argument("--pages")
    p.set_defaults(func=_cmd_show)
    p = sub.add_parser("find", help="search every page for a phrase")
    p.add_argument("phrase")
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    p.add_argument("--doc")
    p.set_defaults(func=_cmd_find)
    p = sub.add_parser("relabel", help="record a reviewed class")
    p.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    p.add_argument("--doc", required=True)
    p.add_argument("--class", dest="cls", required=True)
    p.add_argument("--pages", help="only these pages, such as 3-5")
    p.add_argument("--subtype")
    p.add_argument("--note")
    p.set_defaults(func=_cmd_relabel)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
