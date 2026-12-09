# Shared module. Canonical copy: qualitative-analysis/grounded-theory-coder/scripts/qda_export.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Export a codebook and coded segments for NVivo, ATLAS.ti, and MAXQDA.

  qdc       The codebook as a REFI-QDA codebook file (.qdc), the open exchange format NVivo, ATLAS.ti,
            MAXQDA and other QDA programs import. The parent column becomes the code hierarchy
            (categories and their codes); the definition, include and exclude rules, and example
            go in each code's description. GUIDs are stable, so re-exporting a new version keeps
            the same codes matched.
  codes     The same codebook as a flat CSV (code, parent, path, description) for tools or teams that
            import codes from a spreadsheet.
  segments  Every coded segment as one row per segment and code: document, start and end line, speaker,
            code, category, quote, coder, and codebook version. Use it to spot-check or recode in
            your QDA program; the line numbers match the prepared transcripts.

Usage:
  python3 qda_export.py qdc analysis/codebook/codebook_v3.csv --out outputs/codebook_v3.qdc
  python3 qda_export.py codes analysis/codebook/codebook_v3.csv --out outputs/codes_v3.csv
  python3 qda_export.py segments --coded analysis/coded/ --codebook analysis/codebook/codebook_v3.csv --out outputs/segments_v3.csv
"""
from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

NAMESPACE = uuid.UUID("6f1d2c3e-8a4b-4c5d-9e6f-7a8b9c0d1e2f")
PALETTE = ["#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F", "#EDC948", "#B07AA1", "#FF9DA7", "#9C755F", "#BAB0AC"]


def description(r):
    parts = [r.get("definition", "")]
    for label, col in (("Include", "include"), ("Exclude", "exclude"), ("Properties", "properties"), ("Dimensions", "dimensions")):
        if r.get(col):
            parts.append(f"{label}: {r[col]}")
    if r.get("example_quote"):
        parts.append(f'Example: "{r["example_quote"]}" ({r.get("example_location", "")})')
    return "\n".join(p for p in parts if p)


def load_tree(path):
    rows = [r for r in qa.read_table(path) if r.get("code") and (r.get("status") or "active").lower() != "retired"]
    by_code = {qa.norm_code(r["code"]): r for r in rows}
    children = {}
    for code, r in by_code.items():
        parent = qa.norm_code(r.get("parent", ""))
        children.setdefault(parent if parent and parent != code else "", []).append(code)
    # Parents named in the parent column but without their own row become categories.
    for parent in list(children):
        if parent and parent not in by_code:
            by_code[parent] = {"code": parent, "definition": "Category from the parent column."}
            children.setdefault("", []).append(parent)
    return by_code, children


def cmd_qdc(args):
    by_code, children = load_tree(args.codebook)
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             f'<CodeBook xmlns="urn:QDA-XML:codebook:1.0" origin={quoteattr(args.origin)}>', "  <Codes>"]
    color = {}

    def emit(code, depth, inherited):
        c = color.setdefault(code, inherited or PALETTE[len(color) % len(PALETTE)])
        guid = str(uuid.uuid5(NAMESPACE, code))
        pad = "  " * (depth + 2)
        lines.append(f'{pad}<Code guid="{guid}" name={quoteattr(code)} isCodable="true" color="{c}">')
        text = description(by_code[code])
        if text:
            lines.append(f"{pad}  <Description>{escape(text)}</Description>")
        for child in sorted(children.get(code, [])):
            emit(child, depth + 1, c)
        lines.append(f"{pad}</Code>")

    for code in sorted(children.get("", [])):
        emit(code, 0, None)
    lines += ["  </Codes>", "</CodeBook>"]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}: {len(by_code)} codes, {len(children.get('', []))} at the top level. "
          "Import it in NVivo, ATLAS.ti or MAXQDA as a REFI-QDA codebook (.qdc).")


def cmd_codes(args):
    by_code, children = load_tree(args.codebook)
    parent_of = {c: p for p, cs in children.items() for c in cs}

    def path(code):
        chain = [code]
        while parent_of.get(chain[-1]):
            chain.append(parent_of[chain[-1]])
        return "/".join(reversed(chain))

    rows = [{"code": c, "parent": parent_of.get(c, ""), "path": path(c), "description": description(by_code[c])}
            for c in sorted(by_code, key=path)]
    qa.write_table(args.out, rows, ["code", "parent", "path", "description"])
    print(f"Wrote {args.out}: {len(rows)} codes")


def cmd_segments(args):
    paths = sorted(Path(args.coded).glob("*.csv")) if Path(args.coded).is_dir() else [Path(args.coded)]
    parents = {}
    if args.codebook:
        for r in qa.read_table(args.codebook):
            if r.get("code"):
                parents[qa.norm_code(r["code"])] = qa.norm_code(r.get("parent", ""))
    out, unknown = [], set()
    for p in paths:
        for r in qa.read_table(p):
            loc = qa.parse_location(r.get("location", ""))
            for code in qa.split_codes(r.get("codes") or r.get("code") or ""):
                if parents and code not in parents:
                    unknown.add(code)
                out.append({"document": (loc[0] if loc else r.get("source", p.stem)),
                            "start_line": loc[2] if loc else "", "end_line": loc[3] if loc else "",
                            "speaker": r.get("speaker", ""), "code": code, "category": parents.get(code, ""),
                            "quote": r.get("quote", ""), "coder": r.get("coder", ""),
                            "codebook_version": r.get("codebook_version", "")})
    qa.write_table(args.out, out, ["document", "start_line", "end_line", "speaker", "code", "category", "quote", "coder",
                                   "codebook_version"])
    print(f"Wrote {args.out}: {len(out)} coded segments from {len(paths)} files")
    if unknown:
        print(f"warning: codes not in the codebook: {', '.join(sorted(unknown))}", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("qdc")
    p.add_argument("codebook")
    p.add_argument("--out", required=True)
    p.add_argument("--origin", default="qualitative-analysis skills")
    p = sub.add_parser("codes")
    p.add_argument("codebook")
    p.add_argument("--out", required=True)
    p = sub.add_parser("segments")
    p.add_argument("--coded", required=True)
    p.add_argument("--codebook")
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    {"qdc": cmd_qdc, "codes": cmd_codes, "segments": cmd_segments}[args.command](args)


if __name__ == "__main__":
    main()
