# Shared module. Canonical copy: qualitative-analysis/interview-thematic-analysis/scripts/codebook.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Codebook versions, checks, and the change log.

A codebook is a CSV with one row per code: code, definition, include, exclude, example_quote,
example_location. Optional columns: parent (theme or category), status (active, proposed,
retired), owner_team, properties, dimensions, notes. Versions live in one folder as
codebook_v1.csv, codebook_v2.csv, ... with a changelog.md beside them. Nothing is overwritten:
every change is a new version with a dated reason.

  check     Checks a codebook: required columns, unique snake_case codes, one-line definitions,
            include and exclude rules on every code, example quotes with locations, and the
            number of codes (--min, --max). --require-other for surveys, --require-owner for a
            feedback taxonomy.
  latest    Prints the newest version and whether the change log records it. Coders always use
            this version; most first-run problems come from reading an older one.
  diff      Lists what changed between two versions.
  record    Writes a change-log entry for the newest version (a person edited and saved it as a new
            version): the date, who decided, the reason, and the diff from the previous version.
  apply     Builds the next version from the rows of a proposals file a person marked accept, records
            them, and lists the sources to re-code. Merged and renamed codes are relabeled in the
            coded files (--no-relabel to skip); splits, redefinitions and retirements need re-coding.

Usage:
  python3 codebook.py check analysis/codebook/codebook_v1.csv [--min 8 --max 20 --require-other]
  python3 codebook.py latest analysis/codebook/
  python3 codebook.py diff analysis/codebook/codebook_v1.csv analysis/codebook/codebook_v2.csv
  python3 codebook.py record analysis/codebook/ --by "A. Researcher" --reason "Merged two overlapping codes after the first three transcripts"
  python3 codebook.py apply analysis/codebook/ --proposals analysis/proposals_round1.csv --coded analysis/coded/ --by "A. Researcher"
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

REQUIRED = ["code", "definition", "include", "exclude", "example_quote", "example_location"]
OPTIONAL = ["parent", "status", "owner_team", "properties", "dimensions", "notes"]
VERSION = re.compile(r"codebook_v(\d+)\.csv$")
CHANGES = ("add", "merge", "split", "rename", "redefine", "retire")
ACCEPT = ("accept", "accepted", "yes", "y", "approve", "approved")


def load(path):
    rows = qa.read_table(path)
    for r in rows:
        r["code"] = qa.norm_code(r.get("code", ""))
    return rows


def versions(folder):
    found = []
    for path in Path(folder).glob("codebook_v*.csv"):
        m = VERSION.search(path.name)
        if m:
            found.append((int(m.group(1)), path))
    return sorted(found)


def changelog_versions(folder):
    log = Path(folder) / "changelog.md"
    if not log.exists():
        return set()
    return {int(m.group(1)) for m in re.finditer(r"(?m)^## v(\d+)\b", log.read_text(encoding="utf-8"))}


def issues(rows, args):
    problems, warnings = [], []
    if not rows:
        return ["the codebook has no rows"], []
    header = list(rows[0].keys())
    missing = [c for c in REQUIRED if c not in [h.lower() for h in header]]
    if missing:
        problems.append(f"missing columns: {', '.join(missing)}")
    seen = {}
    active = [r for r in rows if (r.get("status") or "active").lower() not in ("retired", "proposed")]
    for i, r in enumerate(rows, start=2):
        code = r.get("code", "")
        if not code:
            problems.append(f"row {i}: no code")
            continue
        if code in seen:
            problems.append(f"row {i}: {code} repeats row {seen[code]}")
        seen[code] = i
        if (r.get("status") or "active").lower() in ("retired",):
            continue
        definition = r.get("definition", "")
        if not definition:
            problems.append(f"{code}: no definition")
        elif "\n" in definition or len(definition) > 220:
            warnings.append(f"{code}: the definition should be one line (it is {len(definition)} characters)")
        for col in ("include", "exclude"):
            if not r.get(col):
                problems.append(f"{code}: no {col} rule")
        if not r.get("example_quote"):
            warnings.append(f"{code}: no example quote yet")
        elif not r.get("example_location"):
            problems.append(f"{code}: the example quote has no location")
        if args.require_owner and not r.get("owner_team"):
            problems.append(f"{code}: no owner_team")
    if args.require_other and "other" not in seen:
        problems.append("no 'other' code to catch responses that fit no code")
    if args.min and len(active) < args.min:
        warnings.append(f"{len(active)} active codes, fewer than {args.min}")
    if args.max and len(active) > args.max:
        warnings.append(f"{len(active)} active codes, more than {args.max}: merge codes or move detail into sub-codes")
    vague = [r["code"] for r in active if len(r.get("definition", "").split()) < 5]
    if vague:
        warnings.append(f"very short definitions (a second coder can't apply these alike): {', '.join(vague)}")
    return problems, warnings


def cmd_check(args):
    rows = load(args.codebook)
    problems, warnings = issues(rows, args)
    active = [r for r in rows if (r.get("status") or "active").lower() not in ("retired", "proposed")]
    print(f"{args.codebook}: {len(active)} active codes" + (f", {len(rows) - len(active)} proposed or retired" if len(rows) > len(active) else ""))
    for p in problems:
        print(f"  problem: {p}")
    for w in warnings:
        print(f"  warning: {w}")
    if not problems and not warnings:
        print("  OK")
    return 1 if problems else 0


def cmd_latest(args):
    found = versions(args.folder)
    if not found:
        sys.exit(f"No codebook_vN.csv files in {args.folder}")
    n, path = found[-1]
    recorded = changelog_versions(args.folder)
    print(path)
    if n not in recorded:
        print(f"warning: v{n} has no entry in {Path(args.folder) / 'changelog.md'}. Record who approved it and why "
              f"(codebook.py record) before coding with it.", file=sys.stderr)
        return 2
    return 0


def diff_rows(old, new):
    o = {r["code"]: r for r in old}
    n = {r["code"]: r for r in new}
    lines = [f"added: {c}" for c in n if c not in o]
    lines += [f"removed: {c}" for c in o if c not in n]
    for c in n:
        if c in o:
            changed = [col for col in ("definition", "include", "exclude", "parent", "status", "owner_team")
                       if (o[c].get(col) or "") != (n[c].get(col) or "")]
            if changed:
                lines.append(f"changed: {c} ({', '.join(changed)})")
    return lines


def cmd_diff(args):
    lines = diff_rows(load(args.old), load(args.new))
    print("\n".join(lines) if lines else "No changes to codes, definitions, or rules.")


def write_entry(folder, version, by, reason, lines):
    log = Path(folder) / "changelog.md"
    head = "" if log.exists() else "# Codebook change log\n\nOne entry per version. Newest last.\n"
    entry = [f"\n## v{version} ({dt.date.today().isoformat()})", "", f"Decided by: {by}", f"Reason: {reason}", ""]
    entry += [f"- {line}" for line in lines] or ["- no changes to codes or rules"]
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(head + "\n".join(entry) + "\n")
    return log


def cmd_record(args):
    found = versions(args.folder)
    if not found:
        sys.exit(f"No codebook_vN.csv files in {args.folder}")
    n, path = found[-1]
    if n in changelog_versions(args.folder):
        sys.exit(f"v{n} is already in the change log. Save edits as codebook_v{n + 1}.csv, then record that.")
    if not args.reason.strip() or not args.by.strip():
        sys.exit("Every version needs who decided (--by) and why (--reason).")
    lines = diff_rows(load(found[-2][1]), load(path)) if len(found) > 1 else [f"first version: {len(load(path))} codes"]
    log = write_entry(args.folder, n, args.by, args.reason, lines)
    print(f"Recorded v{n} in {log}:")
    for line in lines:
        print(f"  {line}")


def cmd_apply(args):
    found = versions(args.folder)
    if not found:
        sys.exit(f"No codebook_vN.csv files in {args.folder}")
    n, path = found[-1]
    book = load(path)
    fields = list(book[0].keys()) if book else list(REQUIRED)
    by_code = {r["code"]: r for r in book}
    proposals = qa.read_table(args.proposals)
    undecided = [p for p in proposals if not (p.get("decision") or "").strip()]
    if undecided and not args.allow_undecided:
        sys.exit(f"{len(undecided)} proposals have no decision. A person marks each one accept or reject first.")
    accepted = [p for p in proposals if (p.get("decision") or "").strip().lower() in ACCEPT]
    if not accepted:
        sys.exit("No accepted proposals, so there is no new version to make.")
    lines, relabel, recode = [], {}, set()
    groups = {}
    for p in accepted:
        change = (p.get("change") or "").strip().lower()
        if change not in CHANGES:
            sys.exit(f"Unknown change {change!r}. Use one of: {', '.join(CHANGES)}")
        groups.setdefault((change, ";".join(qa.split_codes(p.get("codes", "")))), []).append(p)

    def new_row(p, code):
        row = {f: "" for f in fields}
        row.update({"code": code, "definition": p.get("definition", ""), "include": p.get("include", ""),
                    "exclude": p.get("exclude", ""), "example_quote": p.get("example_quote", ""),
                    "example_location": p.get("example_location", "") or (p.get("evidence", "").split(";")[0].strip())})
        for extra in ("parent", "owner_team", "properties", "dimensions"):
            if p.get(extra):
                if extra not in fields:
                    fields.append(extra)
                row[extra] = p[extra]
        return row

    for (change, codes_key), rows in groups.items():
        old = [c for c in codes_key.split(";") if c]
        for c in old:
            if c not in by_code:
                sys.exit(f"{change}: code {c!r} isn't in {path.name}")
        if change == "add":
            for p in rows:
                code = qa.norm_code(p.get("proposed", ""))
                if code in by_code:
                    sys.exit(f"add: {code} already exists")
                by_code[code] = new_row(p, code)
                lines.append(f"added: {code}")
        elif change == "retire":
            for c in old:
                by_code.pop(c)
                recode.add(c)
            lines.append(f"retired: {', '.join(old)}")
        elif change == "redefine":
            # Rules change the coding, so the code is re-coded; parent, properties and dimensions
            # (axial coding) only change where the code sits, so they don't.
            p = rows[0]
            for c in old:
                ruled = [col for col in ("definition", "include", "exclude") if p.get(col)]
                placed = [col for col in ("parent", "properties", "dimensions", "owner_team") if p.get(col)]
                for col in ruled + placed:
                    if col not in fields:
                        fields.append(col)
                    by_code[c][col] = p[col]
                if ruled:
                    recode.add(c)
                lines.append(f"redefined: {c} ({', '.join(ruled + placed) or 'no fields given'})")
        elif change in ("rename", "merge"):
            p = rows[0]
            target = qa.norm_code(p.get("proposed", "")) or old[0]
            base = dict(by_code[old[0]])
            for c in old:
                by_code.pop(c)
                if c != target:
                    relabel[c] = target
            merged = new_row(p, target) if p.get("definition") else {**base, "code": target}
            for col in ("example_quote", "example_location", "parent", "owner_team"):
                if col in merged and not merged.get(col):
                    merged[col] = base.get(col, "")
            by_code[target] = merged
            lines.append(f"{'renamed' if change == 'rename' else 'merged'}: {', '.join(old)} -> {target}")
        elif change == "split":
            source = old[0]
            parent = by_code.pop(source)
            made = []
            for p in rows:
                code = qa.norm_code(p.get("proposed", ""))
                row = new_row(p, code)
                if "parent" in fields and not row.get("parent"):
                    row["parent"] = parent.get("parent", "")
                by_code[code] = row
                made.append(code)
            recode.add(source)
            lines.append(f"split: {source} -> {', '.join(made)}")
    reason = args.reason or "; ".join(sorted({(p.get("rationale") or "").strip() for p in accepted if p.get("rationale")}))[:400]
    out = Path(args.folder) / f"codebook_v{n + 1}.csv"
    qa.write_table(out, list(by_code.values()), fields)
    log = write_entry(args.folder, n + 1, args.by, reason or "accepted proposals", lines)
    print(f"Wrote {out} ({len(by_code)} codes) and recorded it in {log}:")
    for line in lines:
        print(f"  {line}")
    rejected = len(proposals) - len(accepted) - len(undecided)
    print(f"{len(accepted)} accepted, {rejected} rejected" + (f", {len(undecided)} undecided" if undecided else ""))

    if args.coded:
        paths = sorted(Path(args.coded).glob("*.csv")) if Path(args.coded).is_dir() else [Path(args.coded)]
        affected = {}
        for cp in paths:
            rows = qa.read_table(cp)
            if not rows:
                continue
            cc = qa.find_column(rows, qa.CODES_COLUMNS, required=False)
            if not cc:
                continue
            hits = [r for r in rows if set(qa.split_codes(r.get(cc, ""))) & (recode | set(relabel))]
            needs = {r.get("source") or cp.stem for r in rows if set(qa.split_codes(r.get(cc, ""))) & recode}
            if needs:
                affected[cp.name] = sorted(needs)
            if not args.no_relabel and relabel and hits:
                for r in rows:
                    codes = [relabel.get(c, c) for c in qa.split_codes(r.get(cc, ""))]
                    r[cc] = "; ".join(dict.fromkeys(codes))
                    if "codebook_version" in r:
                        r["codebook_version"] = f"v{n + 1}"
                qa.write_table(cp, rows, list(rows[0].keys()))
        if relabel:
            mapping = ", ".join(f"{a} -> {b}" for a, b in relabel.items())
            print(f"Relabeled in the coded files (no re-coding needed): {mapping}" if not args.no_relabel else
                  f"Merged or renamed ({mapping}): relabel the coded files before counting.")
        if affected:
            print("Re-code these sources with v%d (they use split, redefined, or retired codes):" % (n + 1))
            for name, sources in affected.items():
                print(f"  {name}: {', '.join(sources)}")
        elif recode:
            print("No coded units use the split, redefined, or retired codes.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check")
    p.add_argument("codebook")
    p.add_argument("--min", type=int)
    p.add_argument("--max", type=int)
    p.add_argument("--require-other", action="store_true")
    p.add_argument("--require-owner", action="store_true")
    p = sub.add_parser("latest")
    p.add_argument("folder")
    p = sub.add_parser("diff")
    p.add_argument("old")
    p.add_argument("new")
    p = sub.add_parser("record")
    p.add_argument("folder")
    p.add_argument("--by", required=True)
    p.add_argument("--reason", required=True)
    p = sub.add_parser("apply")
    p.add_argument("folder")
    p.add_argument("--proposals", required=True)
    p.add_argument("--by", required=True, help="the person who marked the decisions")
    p.add_argument("--reason")
    p.add_argument("--coded", help="coded CSV or folder, to list what needs re-coding")
    p.add_argument("--no-relabel", action="store_true", help="don't rewrite merged and renamed codes in the coded files")
    p.add_argument("--allow-undecided", action="store_true")
    args = parser.parse_args(argv)
    return {"check": cmd_check, "latest": cmd_latest, "diff": cmd_diff, "record": cmd_record,
            "apply": cmd_apply}[args.command](args) or 0


if __name__ == "__main__":
    sys.exit(main())
