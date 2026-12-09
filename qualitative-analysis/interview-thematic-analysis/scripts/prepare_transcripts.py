# Shared module. Canonical copy: qualitative-analysis/interview-thematic-analysis/scripts/prepare_transcripts.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Prepare transcripts for coding: line numbers, speaker labels, and personal-data flags.

  prepare  raw/ -> prepared/<ID>.txt, one numbered line per sentence group:
               L0142 | P03 | I couldn't get the export to work until IT gave me access.
           Reads .txt, .md, .docx, .vtt, and .srt. Speaker prefixes ("Interviewer:", "P3:",
           "Jane Doe:", "[00:01:22] Jane:") and VTT voice tags become the speaker column;
           timestamps are dropped. It also writes a flags file of emails, phone numbers, and
           likely names (including speaker names) for a person to review.
  table    For survey and feedback exports: copies a responses table to prepared/ and flags
           emails, phone numbers, and likely names in its text column for review.
  apply    Applies the flags a person approved (approve = yes) to the prepared copies (or, with
           --table, to a prepared responses table), and writes the name key only to a path
           outside the project folder.
  stats    Lines, words, and speakers per transcript, to pick varied transcripts for a codebook.

Never edits the raw files. The name key never goes inside the project folder.

Usage:
  python3 prepare_transcripts.py prepare raw/ --out prepared/ --flags analysis/pii_flags.csv [--group]
  python3 prepare_transcripts.py apply --prepared prepared/ --flags analysis/pii_flags.csv --key-out ~/keys/study-key.csv
  python3 prepare_transcripts.py table raw/responses.csv --out prepared/responses.csv --flags analysis/pii_flags.csv
  python3 prepare_transcripts.py apply --table prepared/responses.csv --flags analysis/pii_flags.csv --key-out ~/keys/study-key.csv
  python3 prepare_transcripts.py stats --prepared prepared/
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

MAX_LINE_CHARS = 240
TIMESTAMP = re.compile(r"^\s*\[?\(?\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\)?\]?\s*")
SPEAKER = re.compile(r"^\s*\[?(?P<sp>[A-Za-z][\w .'\-]{0,40}?)\]?\s*[:：]\s+(?P<text>.+)$")
VTT_VOICE = re.compile(r"<v\s+([^>]+)>(.*?)(?:</v>|$)")
FILE_ID = re.compile(r"(?i)(?:^|[^a-z])(p|participant|int|interview|fg|group|t|r)[-_ ]?(\d{1,3})(?![0-9])")
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")


def read_raw(path):
    """[(speaker or None, text)] turns from a raw transcript file."""
    ext = path.suffix.lower()
    if ext == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:tab/>", "\t", xml)
        text = html.unescape(re.sub(r"<[^>]+>", "", xml))
        lines = text.splitlines()
    else:
        lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    if ext in (".vtt", ".srt"):
        return cue_turns(lines)
    turns = []
    for line in lines:
        line = TIMESTAMP.sub("", line).strip()
        if not line or line.startswith("#") and ext == ".md":
            continue
        m = SPEAKER.match(line)
        if m and len(m.group("sp").split()) <= 4:
            turns.append([m.group("sp").strip(), m.group("text").strip()])
        elif turns:
            turns.append([turns[-1][0], line])
        else:
            turns.append([None, line])
    return turns


def cue_turns(lines):
    turns, last = [], None
    for line in lines:
        line = line.strip()
        if not line or line == "WEBVTT" or "-->" in line or line.isdigit() or line.startswith(("NOTE", "STYLE")):
            continue
        voice = VTT_VOICE.search(line)
        if voice:
            speaker, text = voice.group(1).strip(), voice.group(2).strip()
        else:
            m = SPEAKER.match(line)
            speaker, text = (m.group("sp").strip(), m.group("text").strip()) if m else (last, line)
        text = re.sub(r"<[^>]+>", "", text).strip()
        if not text:
            continue
        if turns and speaker == turns[-1][0]:
            turns[-1][1] += " " + text
        else:
            turns.append([speaker, text])
        last = speaker
    return turns


def split_line(text):
    """Sentence groups of up to MAX_LINE_CHARS, so a location points at a few sentences, not a whole turn."""
    out, current = [], ""
    for sentence in SENTENCE.split(text.strip()):
        if current and len(current) + len(sentence) + 1 > MAX_LINE_CHARS:
            out.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        out.append(current)
    return out


def transcript_id(path, used, prefix):
    m = FILE_ID.search(path.stem)
    if m and not prefix:
        kind = m.group(1).lower()
        letter = {"fg": "FG", "group": "FG", "t": "T", "r": "R"}.get(kind, "P")
        tid = f"{letter}{int(m.group(2)):02d}"
        if tid not in used:
            return tid
    n = 1
    while f"{prefix or 'T'}{n:02d}" in used:
        n += 1
    return f"{prefix or 'T'}{n:02d}"


def speaker_label(raw, tid, group, mapping):
    """INT for interviewers; the transcript ID for the one participant in an interview; S1, S2 ... in a group."""
    if raw is None:
        return "UNKNOWN"
    if qa.is_interviewer(raw):
        return "INT"
    if re.fullmatch(r"(?i)(?:p|participant|s|speaker|r|respondent)\s*\d{1,3}", raw.strip()):
        number = int(re.sub(r"\D", "", raw))
        return f"S{number}" if group else f"P{number:02d}"
    if raw not in mapping:
        mapping[raw] = f"S{len(mapping) + 1}" if group else tid
    return mapping[raw]


def cmd_prepare(args):
    raw_dir, out_dir = Path(args.raw), Path(args.out)
    files = sorted(p for p in raw_dir.iterdir() if p.suffix.lower() in (".txt", ".md", ".docx", ".vtt", ".srt"))
    if not files:
        sys.exit(f"No .txt, .md, .docx, .vtt, or .srt files in {raw_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    used, flags, stats = set(), [], []
    for path in files:
        tid = transcript_id(path, used, args.prefix)
        used.add(tid)
        mapping, lines, n = {}, [], 0
        for raw_speaker, text in read_raw(path):
            label = speaker_label(raw_speaker, tid, args.group, mapping)
            for chunk in split_line(text):
                n += 1
                lines.append(f"L{n:04d} | {label} | {chunk}")
                for kind, found in qa.find_pii(chunk):
                    flags.append({"transcript": tid, "line": f"L{n:04d}", "kind": kind, "found": found,
                                  "replace_with": {"email": "[email]", "phone": "[phone]"}.get(kind, "[name]"),
                                  "approve": "", "context": chunk[:160]})
        for raw_speaker, label in mapping.items():
            if not qa.is_interviewer(raw_speaker) and re.search(r"[A-Za-z]{2,}", raw_speaker):
                flags.append({"transcript": tid, "line": "speaker", "kind": "speaker name", "found": raw_speaker,
                              "replace_with": label, "approve": "", "context": f"speaker label in {path.name}"})
        header = [f"# transcript: {tid}", f"# source: {path.name}", "# format: line | speaker | text",
                  "# anonymized: no (run the apply command after reviewing the flags file)"]
        (out_dir / f"{tid}.txt").write_text("\n".join(header + lines) + "\n", encoding="utf-8")
        words = sum(len(l.split(" | ", 2)[-1].split()) for l in lines)
        stats.append((tid, path.name, n, words, len({l.split(" | ")[1] for l in lines})))
    if args.flags:
        qa.write_table(args.flags, flags, ["transcript", "line", "kind", "found", "replace_with", "approve", "context"])
    print(f"{'ID':6} {'source':32} {'lines':>6} {'words':>7} {'speakers':>8}")
    for tid, name, n, words, speakers in sorted(stats):
        print(f"{tid:6} {name[:32]:32} {n:>6} {words:>7} {speakers:>8}")
    print(f"\n{len(flags)} possible personal details flagged" + (f" in {args.flags}" if args.flags else "") +
          ". A person reviews each row and sets approve to yes or no, then runs the apply command.")


def cmd_table(args):
    rows = qa.read_table(args.table)
    if not rows:
        sys.exit(f"No rows in {args.table}")
    idc = qa.find_column(rows, qa.ID_COLUMNS, label="ID column", given=args.id_col)
    tc = qa.find_text_column(rows, args.text_col)
    flags = []
    for r in rows:
        for kind, found in qa.find_pii(r.get(tc, "")):
            flags.append({"transcript": r[idc], "line": tc, "kind": kind, "found": found,
                          "replace_with": {"email": "[email]", "phone": "[phone]"}.get(kind, "[name]"),
                          "approve": "", "context": r.get(tc, "")[:160]})
    qa.write_table(args.out, rows, list(rows[0].keys()))
    qa.write_table(args.flags, flags, ["transcript", "line", "kind", "found", "replace_with", "approve", "context"])
    print(f"Copied {len(rows)} rows to {args.out}. {len(flags)} possible personal details flagged in {args.flags}.")
    print("A person reviews each row and sets approve to yes or no, then runs: apply --table " + str(args.out))


def apply_table(args, approved, pending):
    rows = qa.read_table(args.table)
    idc = qa.find_column(rows, qa.ID_COLUMNS, label="ID column", given=getattr(args, "id_col", None))
    by_id = {r[idc]: r for r in rows}
    changed, key = 0, []
    for f in approved:
        row = by_id.get(f["transcript"])
        col = f["line"]
        if row and col in row and f["found"] in row[col]:
            row[col] = row[col].replace(f["found"], f["replace_with"])
            changed += 1
            key.append({"transcript": f["transcript"], "where": col, "kind": f["kind"], "original": f["found"],
                        "replacement": f["replace_with"]})
    qa.write_table(args.table, rows, list(rows[0].keys()))
    return changed, key


def cmd_apply(args):
    prepared = Path(args.table).parent if args.table else Path(args.prepared)
    project = prepared.resolve().parent
    if args.key_out:
        key_path = Path(args.key_out).expanduser().resolve()
        if project in key_path.parents or key_path.parent == project:
            sys.exit(f"Refusing to write the name key inside the project folder ({project}). "
                     "Give --key-out a path somewhere else, such as an encrypted drive.")
    rows = qa.read_table(args.flags)
    approved = [r for r in rows if r.get("approve", "").strip().lower() in ("yes", "y", "true", "x", "1")]
    pending = [r for r in rows if not r.get("approve", "").strip()]
    if args.table:
        changed, key = apply_table(args, approved, pending)
        if args.key_out and key:
            qa.write_table(key_path, key, ["transcript", "where", "kind", "original", "replacement"])
        print(f"Applied {len(approved)} approved flags ({changed} replacements) to {args.table}. "
              f"{len(pending)} flags still have no decision." + (f" Name key: {args.key_out}" if args.key_out and key else ""))
        return
    changed, key = 0, []
    for path in sorted(prepared.glob("*.txt")):
        tid, meta, _ = qa.read_prepared(path)
        mine = [r for r in approved if r["transcript"] == tid]
        if not mine:
            continue
        out = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            if raw.startswith("# anonymized:"):
                raw = "# anonymized: yes (approved flags applied)"
            elif raw.startswith("L"):
                num, sp, text = (raw.split(" | ", 2) + ["", ""])[:3]
                for r in mine:
                    if r["line"] == "speaker" and sp.strip() == r["found"]:
                        sp = r["replace_with"]
                    elif r["line"] in (num.strip(), "all") and r["found"] in text:
                        text = text.replace(r["found"], r["replace_with"])
                        changed += 1
                raw = f"{num} | {sp.strip()} | {text}"
            out.append(raw)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        key += [{"transcript": tid, "where": r["line"], "kind": r["kind"], "original": r["found"],
                 "replacement": r["replace_with"]} for r in mine]
    if args.key_out and key:
        qa.write_table(key_path, key, ["transcript", "where", "kind", "original", "replacement"])
    print(f"Applied {len(approved)} approved flags ({changed} replacements in text). {len(pending)} flags still have no decision."
          + (f" Name key: {args.key_out}" if args.key_out and key else ""))
    if pending:
        print("Review the rows with an empty approve column before coding starts.")


def cmd_stats(args):
    print(f"{'ID':6} {'lines':>6} {'words':>7}  speakers (lines)")
    for path in sorted(Path(args.prepared).glob("*.txt")):
        tid, meta, lines = qa.read_prepared(path)
        counts = {}
        for sp, _ in lines.values():
            counts[sp] = counts.get(sp, 0) + 1
        words = sum(len(t.split()) for _, t in lines.values())
        print(f"{tid:6} {len(lines):>6} {words:>7}  " + ", ".join(f"{s} ({n})" for s, n in sorted(counts.items(), key=lambda kv: -kv[1])))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("raw")
    p.add_argument("--out", default="prepared")
    p.add_argument("--flags", default="analysis/pii_flags.csv")
    p.add_argument("--group", action="store_true", help="focus groups: label participants S1, S2, ... in each transcript")
    p.add_argument("--prefix", help="ID prefix for every transcript, such as FG or P")
    p = sub.add_parser("table")
    p.add_argument("table")
    p.add_argument("--out", default="prepared/responses.csv")
    p.add_argument("--flags", default="analysis/pii_flags.csv")
    p.add_argument("--id-col")
    p.add_argument("--text-col")
    p = sub.add_parser("apply")
    p.add_argument("--prepared", default="prepared")
    p.add_argument("--table", help="a prepared responses table to apply the flags to, instead of transcripts")
    p.add_argument("--flags", default="analysis/pii_flags.csv")
    p.add_argument("--key-out", help="where to write the name key; must be outside the project folder")
    p = sub.add_parser("stats")
    p.add_argument("--prepared", default="prepared")
    args = parser.parse_args(argv)
    {"prepare": cmd_prepare, "table": cmd_table, "apply": cmd_apply, "stats": cmd_stats}[args.command](args)


if __name__ == "__main__":
    main()
