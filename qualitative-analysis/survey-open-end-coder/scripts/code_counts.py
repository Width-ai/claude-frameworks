# Shared module. Canonical copy: qualitative-analysis/interview-thematic-analysis/scripts/code_counts.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Counts that hold up: theme support across participants, and respondent percentages with a base.

  themes  For each candidate theme (themes.csv: theme, codes, disconfirming), counts the participants
          and segments behind it from the coded files. A theme with quotes from fewer than two
          participants is labeled single-case and kept out of the headline findings. Flags themes
          with no disconfirming cases recorded.
  counts  Percent of respondents (not of mentions) with each code, overall and by a segment column,
          always with the base. A group under --min-base answers is reported as too few to compare,
          not ranked. Refuses to run until agreement.json shows a mean kappa of 0.70 or more, unless
          --accept-low records the researcher's written acceptance of a lower figure.

Usage:
  python3 code_counts.py themes --themes analysis/themes.csv --coded analysis/coded/ [--quotes analysis/quotes_checked.csv]
  python3 code_counts.py counts --coded analysis/coded/ --responses raw/responses.csv --by segment \\
      --agreement analysis/agreement/agreement.json --out outputs/counts.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402


def coded_rows(path):
    paths = sorted(Path(path).glob("*.csv")) if Path(path).is_dir() else [Path(path)]
    rows = []
    for p in paths:
        for r in qa.read_table(p):
            r.setdefault("_file", p.stem)
            rows.append(r)
    if not rows:
        sys.exit(f"No coded rows in {path}")
    return rows


def participant(row):
    """Who said it: the speaker label for group transcripts (FG01:S2), else the transcript or response ID."""
    loc = qa.parse_location(row.get("location", ""))
    source = row.get("source") or (loc[0] if loc else "") or row.get("_file", "")
    speaker = (row.get("speaker") or "").strip()
    if speaker and not qa.is_interviewer(speaker) and speaker not in ("INT", source) and speaker.startswith("S"):
        return f"{source}:{speaker}"
    return source


def cmd_themes(args):
    themes = qa.read_table(args.themes)
    tcol = qa.find_column(themes, ("theme", "name"), label="theme column")
    ccol = qa.find_column(themes, ("codes", "code"), label="codes column")
    rows = coded_rows(args.coded)
    cc = qa.find_column(rows, qa.CODES_COLUMNS, label="codes column")
    verified = {}
    if args.quotes:
        for q in qa.read_table(args.quotes):
            verified.setdefault(q.get("theme", ""), []).append(q.get("check_status", ""))
    out = []
    print(f"{'theme':40} {'participants':>12} {'segments':>8}  label")
    for t in themes:
        codes = set(qa.split_codes(t.get(ccol, "")))
        hits = [r for r in rows if codes & set(qa.split_codes(r.get(cc, "")))]
        people = sorted({participant(r) for r in hits} - {""})
        label = "supported" if len(people) >= 2 else ("single-case" if people else "no support")
        disconfirming = (t.get("disconfirming") or "").strip()
        notes = []
        if not disconfirming:
            notes.append("no disconfirming cases recorded")
        statuses = verified.get(t[tcol], [])
        if args.quotes and (not statuses or any(s != "FOUND" for s in statuses)):
            notes.append("quotes not all FOUND" if statuses else "no checked quotes")
        out.append({"theme": t[tcol], "codes": "; ".join(sorted(codes)), "participants": len(people),
                    "who": "; ".join(people), "segments": len(hits), "label": label, "notes": "; ".join(notes)})
        print(f"{t[tcol][:40]:40} {len(people):>12} {len(hits):>8}  {label}" + (f"  ({'; '.join(notes)})" if notes else ""))
    if args.out:
        qa.write_table(args.out, out, ["theme", "codes", "participants", "who", "segments", "label", "notes"])
        print(f"Wrote {args.out}")
    single = [o["theme"] for o in out if o["label"] != "supported"]
    if single:
        print(f"Keep out of the headline findings (fewer than two participants): {', '.join(single)}")


def cmd_counts(args):
    allowed_note = ""
    if args.accept_low:
        allowed_note = f"Reported below the 0.70 kappa gate on the researcher's written acceptance: {args.accept_low}"
    else:
        if not args.agreement or not Path(args.agreement).exists():
            sys.exit("No agreement check found. Run agreement.py with --out on a blind second-coder sample first "
                     "(or pass --accept-low with the researcher's written reason).")
        summary = json.loads(Path(args.agreement).read_text(encoding="utf-8"))
        if not summary.get("counts_allowed"):
            sys.exit(f"Mean kappa is {summary.get('mean_kappa')}, under 0.70: no counts until the codebook is tightened "
                     "and re-checked, or the researcher accepts a lower figure in writing (--accept-low).")
        allowed_note = f"Agreement: mean kappa {summary['mean_kappa']} ({summary['band']}) on {summary['units']} units"
    rows = coded_rows(args.coded)
    idc = qa.find_column(rows, qa.ID_COLUMNS, label="ID column")
    coded = qa.coded_sets(rows, idc)
    low = {r[idc] for r in rows if (r.get("confidence") or "").lower() == "low"}
    resp = qa.read_table(args.responses)
    ridc = qa.find_column(resp, qa.ID_COLUMNS, label="ID column", given=args.id_col)
    tc = qa.find_text_column(resp, args.text_col)
    base_rows = [r for r in resp if qa.is_answered(r.get(tc, ""))]
    missing = [r[ridc] for r in base_rows if r[ridc] not in coded]
    if missing:
        print(f"warning: {len(missing)} answered responses have no coded row (first: {', '.join(missing[:5])}). "
              "They count in the base as coded with nothing.", file=sys.stderr)
    groups = {"All respondents": base_rows}
    if args.by:
        bc = qa.find_column(resp, (args.by.lower(),), label="segment column", given=args.by)
        for r in base_rows:
            groups.setdefault(r.get(bc) or "(blank)", []).append(r)
    codes = sorted({c for s in coded.values() for c in s})
    out = []
    print(allowed_note)
    print(f"Percent of respondents with each code. Base: respondents who answered ({len(resp) - len(base_rows)} blank or "
          "non-answers left out). A respondent can have several codes, so columns don't sum to 100.")
    for name, members in groups.items():
        base = len(members)
        ids = [m[ridc] for m in members]
        if base < args.min_base and name != "All respondents":
            print(f"\n{name} (n = {base}): too few answers to compare (under {args.min_base}); not ranked.")
            out.append({"group": name, "base": base, "code": "", "respondents": "", "percent": "", "note": "too few to compare"})
            continue
        print(f"\n{name} (n = {base})")
        ranked = sorted(codes, key=lambda c: -sum(c in coded.get(i, set()) for i in ids))
        for code in ranked:
            k = sum(code in coded.get(i, set()) for i in ids)
            if not k:
                continue
            pct = 100.0 * k / base
            out.append({"group": name, "base": base, "code": code, "respondents": k, "percent": round(pct, 1), "note": ""})
            print(f"  {code:32} {pct:5.1f}%  ({k} of {base})")
        unc = sum(1 for i in ids if not coded.get(i))
        lows = sum(1 for i in ids if i in low)
        print(f"  no code: {unc}   low confidence (read before reporting): {lows}")
    if args.out:
        qa.write_table(args.out, out, ["group", "base", "code", "respondents", "percent", "note"])
        print(f"\nWrote {args.out}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("themes")
    p.add_argument("--themes", required=True)
    p.add_argument("--coded", required=True)
    p.add_argument("--quotes", help="checked quotes file with a theme column (verify_quotes.py output)")
    p.add_argument("--out")
    p = sub.add_parser("counts")
    p.add_argument("--coded", required=True)
    p.add_argument("--responses", required=True)
    p.add_argument("--id-col")
    p.add_argument("--text-col")
    p.add_argument("--by", help="segment column in the responses table, such as segment or nps_group")
    p.add_argument("--min-base", type=int, default=30)
    p.add_argument("--agreement", default="analysis/agreement/agreement.json")
    p.add_argument("--accept-low", help="the researcher's written reason for reporting below the 0.70 gate")
    p.add_argument("--out")
    args = parser.parse_args(argv)
    {"themes": cmd_themes, "counts": cmd_counts}[args.command](args)


if __name__ == "__main__":
    main()
