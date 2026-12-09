# Shared module. Canonical copy: qualitative-analysis/interview-thematic-analysis/scripts/verify_quotes.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Check every quote against the source text before it reaches a readout.

Reads a CSV with a quote column and a location column (a quotes file, a coded CSV, a
framework matrix, or a findings table) and looks for each quote in the corpus:

  --transcripts prepared/     prepared transcripts (locations like P03:L0142-L0148)
  --responses responses.csv   a table of responses or feedback items (locations are the IDs)
  --pages analysis/pages/     document pages from doc_pages.py (locations like D04:p12)

Statuses:
  FOUND            verbatim (after normalizing case, punctuation and curly quotes) in the cited lines
  FOUND_ELSEWHERE  verbatim in the same source, but not in the cited lines; found_at has the right place
  WRONG_SPEAKER    verbatim in the cited lines, but said by someone other than the row's speaker
  INTERVIEWER      verbatim, but every matched line is the interviewer's or moderator's
  WRONG_SOURCE     verbatim in a different transcript, response, or document; the quote is misattributed
  CLOSE            not verbatim; the nearest text is close (similarity >= 0.85). Fix the quote to match
  NOT_FOUND        not in the corpus
  NO_SOURCE        the location names a source that isn't in the corpus
Ellipses and bracketed insertions ([the app], [...]) count as gaps: the parts must appear in order.

Writes the rows back with check_status, found_at, similarity and nearest_text columns, and
exits with status 1 when any quote isn't FOUND, so a readout can't skip the check.

Usage:
  python3 verify_quotes.py analysis/quotes.csv --transcripts prepared/ --out analysis/quotes_checked.csv
  python3 verify_quotes.py analysis/coded/survey_coded.csv --responses raw/responses.csv
  python3 verify_quotes.py analysis/coded_documents.csv --pages analysis/pages/ --quote-col excerpt --location-col page_ref
"""
from __future__ import annotations

import argparse
import bisect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

CLOSE_AT = 0.85
QUOTE_COLUMNS = ("quote", "excerpt", "verbatim", "example_quote")
LOCATION_COLUMNS = ("location", "page_ref", "example_location", "ref", "source_location")


class Source:
    """One transcript, response, or document, indexed for matching across line breaks."""

    def __init__(self, sid, lines, kind):
        self.sid, self.kind = sid, kind
        self.numbers = sorted(lines)
        self.speakers = {n: lines[n][0] for n in self.numbers}
        self.texts = {n: lines[n][1] for n in self.numbers}
        keys, starts, pos = [], [], 0
        for n in self.numbers:
            key = qa.match_key(lines[n][1])
            starts.append(pos)
            keys.append(key)
            pos += len(key) + 1
        self.starts, self.keys = starts, keys
        self.joined = " ".join(keys)

    def find(self, parts, first=None, last=None):
        """(start line, end line) of the first in-order match within [first, last], or None."""
        lo = 0 if first is None else bisect.bisect_left(self.numbers, first)
        hi = len(self.numbers) if last is None else bisect.bisect_right(self.numbers, last)
        if lo >= hi:
            return None
        begin = self.starts[lo]
        end = self.starts[hi - 1] + len(self.keys[hi - 1])
        hay = self.joined[begin:end]
        pos, match_start = 0, None
        for part in parts:
            found = hay.find(part, pos)
            if found < 0:
                return None
            if match_start is None:
                match_start = found
            pos = found + len(part)
        a = bisect.bisect_right(self.starts, begin + match_start) - 1
        b = bisect.bisect_right(self.starts, begin + pos - 1) - 1
        return self.numbers[a], self.numbers[b]

    def location(self, start, end):
        if self.kind == "R":
            return self.sid
        return qa.format_location(self.sid, start, end, "p" if self.kind == "p" else "L")

    def nearest(self, key, first=None, last=None):
        """(similarity, location, text) of the closest one to three lines, checking near the cited lines first."""
        best = (0.0, 0, "", "")
        windows = [(first, last)] if first is not None else []
        windows.append((None, None))
        for f, l in windows:
            nums = [n for n in self.numbers if (f is None or n >= f - 3) and (l is None or n <= l + 3)]
            for i in range(len(nums)):
                for width in (1, 2, 3):
                    span = nums[i:i + width]
                    if len(span) < width:
                        break
                    ratio = qa.fuzzy_ratio(key, " ".join(qa.match_key(self.texts[m]) for m in span))
                    if (ratio, -width) > (best[0], -best[1] if best[1] else 0):
                        best = (ratio, width, self.location(span[0], span[-1]),
                                " ".join(self.texts[m] for m in span)[:200])
            if best[0] >= CLOSE_AT:
                break
        return best[0], best[2], best[3]


def load_corpus(args):
    sources = {}
    if args.transcripts:
        for sid, lines in qa.load_transcripts(args.transcripts).items():
            sources[sid] = Source(sid, lines, "L")
    if args.responses:
        for sid, lines in qa.load_responses(args.responses, args.id_col, args.text_col).items():
            sources[sid] = Source(sid, lines, "R")
    if args.pages:
        for sid, lines in qa.load_pages(args.pages).items():
            sources[sid] = Source(sid, lines, "p")
    if not sources:
        sys.exit("No source text loaded. Give --transcripts, --responses, or --pages with at least one file.")
    return sources


def check(row, quote_col, loc_col, sources, unit_col):
    quote = row.get(quote_col, "")
    parts = qa.fragments(quote)
    if not parts:
        return None
    raw_loc = (row.get(loc_col, "") if loc_col else "") or (row.get(unit_col, "") if unit_col else "")
    loc = qa.parse_location(raw_loc)
    if loc:
        sid, _, first, last = loc
    else:
        sid, first, last = raw_loc.strip(), None, None
    src = sources.get(sid)
    speaker = (row.get("speaker") or "").strip()
    if src:
        hit = src.find(parts, first, last) if first is not None else src.find(parts)
        if hit:
            said = {src.speakers[n] for n in src.numbers if hit[0] <= n <= hit[1]} - {""}
            if src.kind == "L" and said and all(qa.is_interviewer(s) or s == "INT" for s in said):
                return "INTERVIEWER", src.location(*hit), "", ""
            if speaker and said and speaker not in said:
                return "WRONG_SPEAKER", src.location(*hit) + f" ({', '.join(sorted(said))})", "", ""
            return "FOUND", src.location(*hit), "1.00", ""
        if first is not None:
            hit = src.find(parts)
            if hit:
                return "FOUND_ELSEWHERE", src.location(*hit), "1.00", ""
    others = []
    for other in sources.values():
        if other is src:
            continue
        hit = other.find(parts)
        if hit:
            others.append(other.location(*hit))
    if others:
        return "WRONG_SOURCE", "; ".join(others[:3]) + (" ..." if len(others) > 3 else ""), "1.00", ""
    if not src:
        return "NO_SOURCE", "", "", f"no source {sid!r} in the corpus" if sid else "no location given"
    ratio, where, text = src.nearest(" ".join(parts), first, last)
    if ratio >= CLOSE_AT:
        return "CLOSE", where, f"{ratio:.2f}", text
    return "NOT_FOUND", "", f"{ratio:.2f}", text if ratio >= 0.6 else ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("quotes", help="CSV or XLSX with a quote column and a location column, or a folder of them")
    parser.add_argument("--transcripts")
    parser.add_argument("--responses")
    parser.add_argument("--pages")
    parser.add_argument("--id-col", help="ID column in --responses")
    parser.add_argument("--text-col", help="text column in --responses")
    parser.add_argument("--quote-col")
    parser.add_argument("--location-col")
    parser.add_argument("--out", help="where to write the checked rows (default: <input>_checked.csv)")
    parser.add_argument("--no-fail", action="store_true", help="exit 0 even when some quotes aren't FOUND")
    args = parser.parse_args(argv)

    rows = qa.read_many(args.quotes)
    if not rows:
        sys.exit(f"No rows in {args.quotes}")
    quote_col = qa.find_column(rows, QUOTE_COLUMNS, label="quote column", given=args.quote_col)
    loc_col = qa.find_column(rows, LOCATION_COLUMNS, required=False, label="location column", given=args.location_col)
    unit_col = qa.find_column(rows, qa.ID_COLUMNS, required=False)
    sources = load_corpus(args)

    counts, problems, out_rows = {}, [], []
    for i, row in enumerate(rows, start=2):
        result = check(row, quote_col, loc_col, sources, unit_col)
        status, found_at, similarity, nearest = result or ("NO_QUOTE", "", "", "")
        counts[status] = counts.get(status, 0) + 1
        out_rows.append({**row, "check_status": status, "found_at": found_at, "similarity": similarity,
                         "nearest_text": nearest})
        if status not in ("FOUND", "NO_QUOTE"):
            problems.append((i, status, row.get(loc_col, "") if loc_col else "", found_at, row.get(quote_col, "")))

    src = Path(args.quotes)
    out = Path(args.out) if args.out else src.with_name(src.stem + "_checked.csv") if src.is_file() else \
        src.parent / f"{src.name}_quotes_checked.csv"
    qa.write_table(out, out_rows)
    checked = sum(v for k, v in counts.items() if k != "NO_QUOTE")
    order = ["FOUND", "FOUND_ELSEWHERE", "WRONG_SPEAKER", "INTERVIEWER", "WRONG_SOURCE", "CLOSE", "NOT_FOUND", "NO_SOURCE"]
    print(f"Quotes checked: {checked}   " + "   ".join(f"{k}: {counts[k]}" for k in order if counts.get(k)))
    if counts.get("NO_QUOTE"):
        print(f"Rows without a quote (skipped): {counts['NO_QUOTE']}")
    for line, status, cited, found_at, quote in problems[:25]:
        short = quote if len(quote) <= 90 else quote[:87] + "..."
        print(f"  row {line}: {status:15} cited {cited or '-'}" + (f" -> {found_at}" if found_at else "") + f'  "{short}"')
    if len(problems) > 25:
        print(f"  ... {len(problems) - 25} more in {out}")
    print(f"Results: {out}")
    if problems and not args.no_fail:
        print("Not every quote is FOUND. Fix the quote or its location, then run this again before any readout.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
