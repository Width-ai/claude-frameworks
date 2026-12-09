# Shared module. Canonical copy: qualitative-analysis/interview-thematic-analysis/scripts/qa_common.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Shared helpers for the qualitative analysis scripts.

Tables (CSV, TSV, XLSX), coded data (codes per unit), locations such as P03:L0142-L0148 or
D04:p12, the three corpora quotes are checked against (prepared transcripts, a responses table,
and document pages), quote matching, and personal-data patterns. Standard library only;
openpyxl is used for .xlsx files when it's installed.
"""
from __future__ import annotations

import csv
import difflib
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

ID_COLUMNS = ("segment_id", "response_id", "unit_id", "item_id", "ticket_id", "row_id", "respondent_id", "id")
CODES_COLUMNS = ("codes", "code", "labels", "themes", "theme")
TEXT_COLUMNS = ("text", "response", "answer", "comment", "feedback", "verbatim", "body", "message")
INTERVIEWER_LABELS = {"int", "interviewer", "moderator", "mod", "facilitator", "researcher", "q", "host"}


# ---------------------------------------------------------------- tables

def read_table(path, sheet=None):
    """Rows of a CSV, TSV, or XLSX file as dicts with stripped keys and values."""
    path = Path(path)
    if not path.exists():
        sys.exit(f"File not found: {path}")
    ext = path.suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError:
            sys.exit("Reading .xlsx files needs openpyxl (pip install openpyxl), or save the sheet as CSV.")
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        sh = book[sheet] if sheet else book.worksheets[0]
        rows = [["" if c is None else str(c).strip() for c in r] for r in sh.iter_rows(values_only=True)]
        rows = [r for r in rows if any(r)]
        if not rows:
            return []
        header = [h or f"column_{i + 1}" for i, h in enumerate(rows[0])]
        return [dict(zip(header, r + [""] * (len(header) - len(r)))) for r in rows[1:]]
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if ext == ".tsv":
        delim = "\t"
    else:
        try:
            delim = csv.Sniffer().sniff(raw[:4096], delimiters=",;\t").delimiter
        except csv.Error:
            delim = ","
    out = []
    for row in csv.DictReader(io.StringIO(raw), delimiter=delim):
        out.append({k.strip(): (v or "").strip() for k, v in row.items() if k is not None})
    return out


def read_many(path):
    """Rows of one table, or of every CSV, TSV, and XLSX file in a folder (sorted by name)."""
    path = Path(path)
    if path.is_dir():
        rows = []
        for p in sorted(x for x in path.iterdir() if x.suffix.lower() in (".csv", ".tsv", ".xlsx")):
            rows.extend(read_table(p))
        return rows
    return read_table(path)


def write_table(path, rows, fields=None):
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def find_column(rows, candidates, required=True, label="column", given=None):
    """The first header (case-insensitive) that matches a candidate name."""
    header = list(rows[0].keys()) if rows else []
    lower = {h.lower().strip(): h for h in header}
    if given:
        if given in header:
            return given
        if given.lower() in lower:
            return lower[given.lower()]
        sys.exit(f"Column {given!r} not found. Columns: {', '.join(header)}")
    for name in candidates:
        if name in lower:
            return lower[name]
    if required:
        sys.exit(f"No {label} found. Looked for {', '.join(candidates)}; the columns are {', '.join(header) or 'none'}. "
                 "Name it with the matching option.")
    return None


NON_ANSWERS = {"", "na", "n a", "none", "no", "nothing", "no comment", "nope", "nil", "idk", "dont know", "don t know",
               "not sure", "no answer", "x"}


def is_answered(text):
    """False for blanks and non-answers (n/a, none, no comment). Non-answers stay out of every base."""
    key = match_key(text)
    return len(key) >= 2 and key not in NON_ANSWERS


def find_text_column(rows, given=None):
    """The free-text column: by name, else the column whose values are longest on average.

    Survey exports often use the question as the header ("What is the main reason for your score?"),
    so a name match alone isn't enough. The choice is printed so a person can correct it.
    """
    col = find_column(rows, TEXT_COLUMNS, required=False, given=given)
    if col:
        return col
    best, best_len = None, 0.0
    for h in (rows[0].keys() if rows else []):
        values = [r.get(h, "") for r in rows[:500]]
        if not values or h.lower() in ID_COLUMNS:
            continue
        numeric = sum(1 for v in values if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", v.strip() or "0"))
        if numeric > 0.8 * len(values):
            continue
        avg = sum(len(v) for v in values) / len(values)
        if avg > best_len:
            best, best_len = h, avg
    if not best or best_len < 8:
        sys.exit("No free-text column found. Name it with --text-col.")
    print(f"Using {best!r} as the text column (longest answers). Pass --text-col to choose another.", file=sys.stderr)
    return best


# ---------------------------------------------------------------- codes

_CODE_SPLIT = re.compile(r"\s*[;|]\s*")


def norm_code(code):
    """Codes compare in lowercase snake_case: 'Setup friction' and 'setup-friction' are the same code."""
    return re.sub(r"[^a-z0-9_]+", "", re.sub(r"[\s\-/]+", "_", (code or "").strip().lower())).strip("_")


def split_codes(value):
    return [c for c in (norm_code(x) for x in _CODE_SPLIT.split(value or "")) if c and c not in ("none", "na", "n_a")]


def coded_sets(rows, id_col=None, codes_col=None):
    """{unit id: set of codes}. Accepts one row per unit (codes joined with ; or |), one row per unit and
    code, or one 0/1 column per code."""
    if not rows:
        return {}
    idc = find_column(rows, ID_COLUMNS, label="ID column", given=id_col)
    cc = find_column(rows, CODES_COLUMNS, required=False, label="codes column", given=codes_col)
    out = {}
    if cc:
        for r in rows:
            uid = r.get(idc, "").strip()
            if uid:
                out.setdefault(uid, set()).update(split_codes(r.get(cc, "")))
        return out
    flags = [h for h in rows[0] if h != idc and all(r.get(h, "").strip() in ("", "0", "1", "true", "false", "yes", "no", "x")
                                                   for r in rows)]
    if not flags:
        sys.exit("No codes column (codes, code, labels, themes) and no 0/1 code columns found.")
    for r in rows:
        uid = r.get(idc, "").strip()
        if uid:
            out.setdefault(uid, set()).update(norm_code(h) for h in flags
                                              if r.get(h, "").strip().lower() in ("1", "true", "yes", "x"))
    return out


# ---------------------------------------------------------------- locations

_LOCATION = re.compile(r"^\s*(?P<src>[A-Za-z0-9_.-]+?)\s*:\s*(?P<kind>[LlPp])?\s*(?P<start>\d+)"
                       r"(?:\s*[-–]\s*(?:[LlPp])?\s*(?P<end>\d+))?\s*$")


def parse_location(text):
    """'P03:L0142-L0148' -> ('P03', 'L', 142, 148); 'D04:p12' -> ('D04', 'p', 12, 12); 'P03:142-148' works too."""
    m = _LOCATION.match(text or "")
    if not m:
        return None
    kind = (m.group("kind") or "L")
    kind = "p" if kind in "Pp" else "L"
    start = int(m.group("start"))
    end = int(m.group("end") or start)
    return m.group("src"), kind, min(start, end), max(start, end)


def format_location(src, start, end=None, kind="L"):
    if kind == "p":
        return f"{src}:p{start}" + (f"-p{end}" if end and end != start else "")
    end = end or start
    return f"{src}:L{start:04d}" + (f"-L{end:04d}" if end != start else "")


# ---------------------------------------------------------------- corpora

_PREPARED_LINE = re.compile(r"^L(\d{3,6})\s*\|\s*([^|]*?)\s*\|\s?(.*)$")


def read_prepared(path):
    """A prepared transcript: '# key: value' header lines, then 'L0001 | SPEAKER | text' lines."""
    meta, lines = {}, {}
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        if raw.startswith("#"):
            key, _, value = raw[1:].partition(":")
            meta[key.strip().lower()] = value.strip()
            continue
        m = _PREPARED_LINE.match(raw)
        if m:
            lines[int(m.group(1))] = (m.group(2).strip(), m.group(3))
    return meta.get("transcript") or Path(path).stem, meta, lines


def load_transcripts(folder):
    """{transcript id: {line number: (speaker, text)}} for every prepared transcript in a folder."""
    corpus = {}
    for path in sorted(Path(folder).glob("*.txt")):
        tid, _, lines = read_prepared(path)
        if lines:
            corpus[tid] = lines
    return corpus


def load_responses(path, id_col=None, text_col=None):
    """{response id: {1: ('', text)}} from a table of responses."""
    rows = read_table(path)
    idc = find_column(rows, ID_COLUMNS, label="ID column", given=id_col)
    tc = find_text_column(rows, text_col)
    return {r[idc]: {1: ("", r.get(tc, ""))} for r in rows if r.get(idc)}


def load_pages(folder):
    """{document id: {page: ('', text)}} from the page files document-content-analysis writes."""
    corpus = {}
    for path in sorted(Path(folder).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        corpus[data["doc_id"]] = {int(p["page"]): ("", p.get("text", "")) for p in data.get("pages", [])}
    return corpus


# ---------------------------------------------------------------- text matching

_TRANSLATE = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-",
                            "—": "-", " ": " ", "…": "..."})
# Gaps a researcher may put in a quote: ellipses and bracketed insertions such as [the app] or [...].
_GAP = re.compile(r"\s*(?:\.\.\.|\[[^\]]*\])\s*")


def match_key(text):
    """Lowercase letters and digits, single-spaced: the form quotes are compared in."""
    text = unicodedata.normalize("NFKC", text or "").translate(_TRANSLATE).lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def fragments(quote):
    """A quote split at gaps, so 'I tried ... it failed' needs both parts, in order."""
    text = unicodedata.normalize("NFKC", quote or "").translate(_TRANSLATE)
    return [k for k in (match_key(p) for p in _GAP.split(text)) if k]


def contains_in_order(haystack_key, parts):
    pos = 0
    for part in parts:
        found = haystack_key.find(part, pos)
        if found < 0:
            return False
        pos = found + len(part)
    return True


def fuzzy_ratio(needle_key, hay_key):
    """Best similarity between the needle and any run of about the same number of words in the haystack."""
    nw, hw = needle_key.split(), hay_key.split()
    if not nw or not hw:
        return 0.0
    best, size = 0.0, len(nw)
    for width in sorted({max(1, size - 1), size, size + 1}):
        for i in range(0, max(1, len(hw) - width + 1)):
            sm = difflib.SequenceMatcher(None, " ".join(hw[i:i + width]), needle_key, autojunk=False)
            if sm.real_quick_ratio() > best and sm.quick_ratio() > best:
                best = max(best, sm.ratio())
    return best


# ---------------------------------------------------------------- personal data

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?![\w-])")
NAME_INTRO = re.compile(r"\b(?:my name is|my name's|i'm|i am|this is|call me|named)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")
TITLE_NAME = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")
CAP_PAIR = re.compile(r"(?<=[a-z,;]\s)([A-Z][a-z]+\s+[A-Z][a-z]+)\b")
NOT_NAMES = set("""monday tuesday wednesday thursday friday saturday sunday january february march april may june july
august september october november december the this that google microsoft excel slack zoom teams new york san
francisco los angeles united states north south east west street avenue road customer success product team""".split())


def find_pii(text):
    """[(kind, text)] for emails, phone numbers, and likely names. Names are guesses for a person to review."""
    found = [("email", m.group(0)) for m in EMAIL.finditer(text or "")]
    found += [("phone", m.group(0)) for m in PHONE.finditer(text or "")]
    names = {m.group(1) for rx in (NAME_INTRO, TITLE_NAME) for m in rx.finditer(text or "")}
    names |= {m.group(1) for m in CAP_PAIR.finditer(text or "")
              if not any(w.lower() in NOT_NAMES for w in m.group(1).split())}
    found += [("name", n) for n in sorted(names) if n.split()[0].lower() not in ("i", "im")]
    return found


def mask_pii(text):
    """Replace emails and phone numbers. Names need a person's review, so they aren't masked here."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text or ""))


def plural(n, word, many=None):
    """'1 group', '2 groups'; pass many for irregular plurals ('1 entry', '3 entries')."""
    return f"{n} {word if n == 1 else (many or word + 's')}"


def is_interviewer(speaker):
    return (speaker or "").strip().lower().rstrip(".") in INTERVIEWER_LABELS
