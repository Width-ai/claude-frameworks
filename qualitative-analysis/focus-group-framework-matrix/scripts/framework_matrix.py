# Shared module. Canonical copy: qualitative-analysis/focus-group-framework-matrix/scripts/framework_matrix.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""The framework method for focus groups: check the index, label each cell, render the matrix.

The framework-charter indexes every participant turn to the framework (index.csv: unit_id, source,
location, speaker, codes, stance, position, quote). Stance is agrees, disagrees, adds, or questions,
relative to what was said before on that theme. Position is an optional short label for the view
a speaker holds (such as "annual plan risky"), which separates sides when people disagree.

  check   Checks the index against the prepared transcripts: every row's speaker matches the
          speaker on its lines, no interviewer or UNKNOWN speakers, themes are in the framework,
          stances are valid, and how much of each group's participant talk is indexed.
  cells   Labels every group-by-theme cell and writes cells.csv for the charter to summarize:
            single voice  one participant spoke to the theme
            split         participants disagreed (a disagrees stance, or more than one position)
            majority      no one disagreed, and those still questioning the view are outnumbered
            consensus     two or more participants, and every turn agrees or adds
          It also flags a speaker who made more than half the turns on a theme (three turns or more),
          and notes when fewer than half of the group spoke to it.
  matrix  Renders the case-by-theme matrix (matrix.md and matrix.csv) from cells.csv once the charter
          has filled the summary and quotes columns. A label_override needs an override_reason.

Usage:
  python3 framework_matrix.py check --index analysis/index.csv --prepared prepared/ --framework analysis/codebook/codebook_v1.csv
  python3 framework_matrix.py cells --index analysis/index.csv --prepared prepared/ --out analysis/cells.csv
  python3 framework_matrix.py matrix --cells analysis/cells.csv --out outputs/matrix
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

STANCES = ("agrees", "disagrees", "adds", "questions")
LABELS = ("consensus", "majority", "split", "single voice")
CELL_FIELDS = ["group", "theme", "label", "speakers", "group_size", "turns", "dominant", "stances", "positions",
               "refs", "note", "summary", "quotes", "label_override", "override_reason"]


def load_index(path):
    rows = qa.read_many(path)
    if not rows:
        sys.exit(f"No rows in {path}")
    for r in rows:
        loc = qa.parse_location(r.get("location", ""))
        r["_group"] = r.get("source") or (loc[0] if loc else "")
        r["_line"] = loc[2] if loc else 0
        r["_themes"] = qa.split_codes(r.get("codes") or r.get("theme") or "")
        r["_stance"] = (r.get("stance") or "").strip().lower()
        r["_speaker"] = (r.get("speaker") or "").strip()
    return rows


def group_sizes(prepared):
    sizes = {}
    if prepared:
        for tid, lines in qa.load_transcripts(prepared).items():
            sizes[tid] = len({sp for sp, _ in lines.values() if sp and sp not in ("INT", "UNKNOWN") and not qa.is_interviewer(sp)})
    return sizes


def cmd_check(args):
    rows = load_index(args.index)
    corpus = qa.load_transcripts(args.prepared) if args.prepared else {}
    framework = set()
    if args.framework:
        framework = {qa.norm_code(r.get("code", "")) for r in qa.read_table(args.framework)}
    problems = []
    for i, r in enumerate(rows, start=2):
        sp = r["_speaker"]
        if not sp or sp == "UNKNOWN":
            problems.append(f"row {i}: no speaker label ({r.get('location', '')})")
        elif sp == "INT" or qa.is_interviewer(sp):
            problems.append(f"row {i}: indexes the moderator ({r.get('location', '')}); index participant turns only")
        if r["_stance"] not in STANCES:
            problems.append(f"row {i}: stance {r['_stance']!r} is not one of {', '.join(STANCES)}")
        if not r["_themes"]:
            problems.append(f"row {i}: no theme")
        elif framework:
            for t in r["_themes"]:
                if t not in framework:
                    problems.append(f"row {i}: theme {t!r} isn't in the framework")
        loc = qa.parse_location(r.get("location", ""))
        if corpus and loc:
            lines = corpus.get(loc[0])
            if lines is None:
                problems.append(f"row {i}: no prepared transcript {loc[0]}")
            else:
                said = {lines[n][0] for n in range(loc[2], loc[3] + 1) if n in lines}
                if not said:
                    problems.append(f"row {i}: lines {r['location']} don't exist")
                elif sp and sp not in said:
                    problems.append(f"row {i}: speaker {sp} but {r['location']} is {', '.join(sorted(said))}")
    print(f"Index rows: {len(rows)}   groups: {len({r['_group'] for r in rows})}")
    if corpus:
        for tid, lines in sorted(corpus.items()):
            talk = [n for n, (sp, _) in lines.items() if sp not in ("INT", "UNKNOWN") and not qa.is_interviewer(sp)]
            covered = set()
            for r in rows:
                loc = qa.parse_location(r.get("location", ""))
                if loc and loc[0] == tid:
                    covered.update(range(loc[2], loc[3] + 1))
            speakers = sorted({lines[n][0] for n in talk})
            unknown = sum(1 for sp, _ in lines.values() if sp == "UNKNOWN")
            pct = 100.0 * len(covered & set(talk)) / len(talk) if talk else 0.0
            print(f"  {tid}: {len(speakers)} participants ({', '.join(speakers)}), {pct:.0f}% of participant lines indexed"
                  + (f", {unknown} lines with no speaker label" if unknown else ""))
    for p in problems[:40]:
        print(f"  problem: {p}")
    if len(problems) > 40:
        print(f"  ... {len(problems) - 40} more")
    if not problems:
        print("  OK")
    return 1 if problems else 0


def label_cell(turns):
    speakers = {}
    for r in turns:
        speakers.setdefault(r["_speaker"], []).append(r)
    stances = [r["_stance"] for r in turns]
    positions = {}
    for sp, rs in speakers.items():
        last = [r.get("position", "").strip() for r in rs if r.get("position", "").strip()]
        if last:
            positions.setdefault(last[-1].lower(), set()).add(sp)
    if len(speakers) == 1:
        label = "single voice"
    elif "disagrees" in stances or len(positions) > 1:
        label = "split"
    elif "questions" in stances:
        # A speaker still questioning at their last turn on the theme counts against the view.
        doubters = {sp for sp, rs in speakers.items() if rs[-1]["_stance"] == "questions"}
        label = "majority" if len(speakers) - len(doubters) > len(doubters) else "split"
    else:
        label = "consensus"
    return label, speakers, positions


def cmd_cells(args):
    rows = load_index(args.index)
    sizes = group_sizes(args.prepared)
    cells = {}
    for r in rows:
        if r["_speaker"] in ("", "INT", "UNKNOWN") or qa.is_interviewer(r["_speaker"]):
            continue
        for t in r["_themes"]:
            cells.setdefault((r["_group"], t), []).append(r)
    out = []
    for (group, theme), turns in sorted(cells.items()):
        turns.sort(key=lambda r: r["_line"])
        label, speakers, positions = label_cell(turns)
        counts = {sp: len(rs) for sp, rs in speakers.items()}
        top = max(counts, key=counts.get)
        dominant = f"{top} made {counts[top]} of {len(turns)} turns" if len(turns) >= 3 and counts[top] > len(turns) / 2 else ""
        size = sizes.get(group, 0)
        note = f"{len(speakers)} of {size} participants spoke to this" if size and len(speakers) < size / 2 else ""
        stance_text = "; ".join(f"{sp}: {', '.join(dict.fromkeys(r['_stance'] for r in rs))}" for sp, rs in sorted(speakers.items()))
        position_text = " vs ".join(f"{p} ({len(s)}: {', '.join(sorted(s))})" for p, s in
                                    sorted(positions.items(), key=lambda kv: -len(kv[1])))
        refs = ", ".join(f"{r['_speaker']}:L{r['_line']:04d}" for r in turns)
        out.append({"group": group, "theme": theme, "label": label, "speakers": len(speakers), "group_size": size or "",
                    "turns": len(turns), "dominant": dominant, "stances": stance_text, "positions": position_text,
                    "refs": refs, "note": note, "summary": "", "quotes": "", "label_override": "", "override_reason": ""})
    qa.write_table(args.out, out, CELL_FIELDS)
    tally = {lab: sum(1 for o in out if o["label"] == lab) for lab in LABELS}
    print(f"{len(out)} cells: " + ", ".join(f"{n} {lab}" for lab, n in tally.items() if n))
    flagged = [o for o in out if o["dominant"]]
    for o in flagged:
        print(f"  flag: {o['group']} / {o['theme']}: {o['dominant']}")
    print(f"Wrote {args.out}. The charter fills summary and quotes in chart mode; a person reads every split and single-voice cell.")


def cmd_matrix(args):
    cells = qa.read_table(args.cells)
    problems = []
    for c in cells:
        if c.get("label_override") and not c.get("override_reason"):
            problems.append(f"{c['group']} / {c['theme']}: label_override without override_reason")
        if c.get("label_override") and c["label_override"] not in LABELS:
            problems.append(f"{c['group']} / {c['theme']}: label_override must be one of {', '.join(LABELS)}")
        if not c.get("summary"):
            problems.append(f"{c['group']} / {c['theme']}: no summary yet (run the charter in chart mode)")
    if problems:
        for p in problems[:30]:
            print(f"  problem: {p}")
        return 1
    groups = sorted({c["group"] for c in cells})
    themes = list(dict.fromkeys(c["theme"] for c in cells))
    grid = {(c["group"], c["theme"]): c for c in cells}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    md = ["| Group | " + " | ".join(t.replace("_", " ") for t in themes) + " |", "| :--- |" + " :--- |" * len(themes)]
    wide = []
    for g in groups:
        cols, row = [], {"group": g}
        for t in themes:
            c = grid.get((g, t))
            if not c:
                cols.append("not discussed")
                row[t] = "not discussed"
                continue
            label = c.get("label_override") or c["label"]
            flag = f" Flag: {c['dominant']}." if c.get("dominant") else ""
            note = f" ({c['note']})" if c.get("note") else ""
            text = f"**{label}**{note}. {c['summary'].strip()}{flag} Refs: {c['refs']}"
            if c.get("quotes"):
                text += f" Quotes: {c['quotes']}"
            cols.append(text.replace("|", "/").replace("\n", " "))
            row[t] = f"{label}{note}: {c['summary'].strip()}{flag} [{c['refs']}]"
        md.append(f"| {g} | " + " | ".join(cols) + " |")
        wide.append(row)
    (out.with_suffix(".md")).write_text("\n".join(md) + "\n", encoding="utf-8")
    qa.write_table(out.with_suffix(".csv"), wide, ["group"] + themes)
    to_read = [f"{c['group']} / {c['theme']}" for c in cells if (c.get("label_override") or c["label"]) in ("split", "single voice")]
    print(f"Wrote {out.with_suffix('.md')} and {out.with_suffix('.csv')}: {qa.plural(len(groups), 'group')} by "
          f"{qa.plural(len(themes), 'theme')}.")
    if to_read:
        print(f"Read these split and single-voice cells before reporting: {', '.join(to_read)}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check")
    p.add_argument("--index", required=True, help="index CSV, or a folder of them (one per group)")
    p.add_argument("--prepared")
    p.add_argument("--framework")
    p = sub.add_parser("cells")
    p.add_argument("--index", required=True, help="index CSV, or a folder of them (one per group)")
    p.add_argument("--prepared")
    p.add_argument("--out", default="analysis/cells.csv")
    p = sub.add_parser("matrix")
    p.add_argument("--cells", required=True)
    p.add_argument("--out", default="outputs/matrix")
    args = parser.parse_args(argv)
    return {"check": cmd_check, "cells": cmd_cells, "matrix": cmd_matrix}[args.command](args) or 0


if __name__ == "__main__":
    sys.exit(main())
