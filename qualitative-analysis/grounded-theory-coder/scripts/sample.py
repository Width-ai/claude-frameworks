# Shared module. Canonical copy: qualitative-analysis/survey-open-end-coder/scripts/sample.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Reproducible samples and batches for codebook drafting, parallel coding, and checks.

  draft        Random sample of responses for drafting a codebook: 10% of the answered responses,
               at least 100 and at most 300 (all of them when there are fewer than 100).
  batches      Splits answered responses into batch files of 200 rows, one per coder agent.
               Blank answers go to blank.csv and stay out of every base.
  holdout      Blind sample for a second coder: 30 units or 10%, whichever is larger (or --rate,
               such as 0.25 for a 20 to 30% reliability check), spread across sources. Writes the
               unit text only, never the first coder's codes.
  transcripts  Picks varied transcripts for drafting a codebook (three by default): spread by length,
               and by participant attributes when a participants table is given.
  groups       Batches of transcripts, three to five at a time, for grounded theory rounds.
  cells        Sample of comparison-table cells (10%, at least 10) for a person to check against the page.

Every command takes --seed (default 7) and prints it, so the sample can be redrawn and reported.

Usage:
  python3 sample.py draft --responses raw/responses.csv --out analysis/draft_sample.csv
  python3 sample.py batches --responses raw/responses.csv --size 200 --out-dir analysis/batches/
  python3 sample.py holdout --coded analysis/coded/ --responses raw/responses.csv --out analysis/holdout.csv
  python3 sample.py holdout --coded analysis/coded/ --transcripts prepared/ --rate 0.25 --out analysis/holdout.csv
  python3 sample.py transcripts --prepared prepared/ --k 3 [--participants raw/participants.csv --by role,plan]
  python3 sample.py groups --prepared prepared/ --size 4 --out analysis/batches.csv
  python3 sample.py cells --coded analysis/coded_documents.csv --out analysis/page_checks.csv
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402


def answered(rows, tc):
    keep, blank = [], []
    for r in rows:
        text = (r.get(tc) or "").strip()
        (keep if qa.is_answered(text) else blank).append(r)
    return keep, blank


def cmd_draft(args):
    rows = qa.read_table(args.responses)
    idc = qa.find_column(rows, qa.ID_COLUMNS, label="ID column", given=args.id_col)
    tc = qa.find_text_column(rows, args.text_col)
    keep, blank = answered(rows, tc)
    n = len(keep) if len(keep) <= args.min else min(args.max, max(args.min, round(args.rate * len(keep))))
    picked = random.Random(args.seed).sample(keep, n)
    picked.sort(key=lambda r: r[idc])
    qa.write_table(args.out, picked)
    print(f"Responses: {len(rows)}   answered: {len(keep)}   blank or no answer: {len(blank)}")
    print(f"Draft sample: {n} responses ({args.rate:.0%} of answered, kept between {args.min} and {args.max})   seed {args.seed}")
    print(f"Wrote {args.out}")


def cmd_batches(args):
    rows = qa.read_table(args.responses)
    qa.find_column(rows, qa.ID_COLUMNS, label="ID column", given=args.id_col)
    tc = qa.find_text_column(rows, args.text_col)
    keep, blank = answered(rows, tc)
    out = Path(args.out_dir)
    count = math.ceil(len(keep) / args.size)
    for i in range(count):
        qa.write_table(out / f"batch_{i + 1:03d}.csv", keep[i * args.size:(i + 1) * args.size])
    if blank:
        qa.write_table(out / "blank.csv", blank)
    print(f"{len(keep)} answered responses in {qa.plural(count, 'batch', 'batches')} of up to {args.size} in {out}/"
          + (f"; {len(blank)} blank answers in {out / 'blank.csv'} (left out of every base)" if blank else ""))


def unit_texts(args):
    """{unit id: (source, location, speaker, text)} for the units in the coded files."""
    rows = []
    paths = sorted(Path(args.coded).glob("*.csv")) if Path(args.coded).is_dir() else [Path(args.coded)]
    for path in paths:
        rows.extend(qa.read_table(path))
    if not rows:
        sys.exit(f"No coded rows in {args.coded}")
    idc = qa.find_column(rows, qa.ID_COLUMNS, label="unit ID column")
    texts = {}
    if args.responses:
        corpus = qa.load_responses(args.responses, args.id_col, args.text_col)
        for r in rows:
            uid = r[idc]
            if uid in corpus:
                texts[uid] = (r.get("source", "") or uid, r.get("location", "") or uid, "", corpus[uid][1][1])
    elif args.transcripts:
        corpus = qa.load_transcripts(args.transcripts)
        for r in rows:
            loc = qa.parse_location(r.get("location", ""))
            if not loc or loc[0] not in corpus:
                continue
            lines = corpus[loc[0]]
            picked = [lines[n] for n in range(loc[2], loc[3] + 1) if n in lines]
            speakers = sorted({sp for sp, _ in picked})
            texts[r[idc]] = (loc[0], r["location"], "; ".join(speakers), " ".join(t for _, t in picked))
    else:
        sys.exit("Give --responses or --transcripts so the sample carries the unit text.")
    return texts


def cmd_holdout(args):
    texts = unit_texts(args)
    total = len(texts)
    n = min(total, max(args.min, math.ceil(args.rate * total)))
    rng = random.Random(args.seed)
    by_source = {}
    for uid, value in texts.items():
        by_source.setdefault(value[0], []).append(uid)
    picked = []
    # Proportional allocation by source, so every transcript or batch is represented.
    for source, uids in sorted(by_source.items()):
        take = max(1, round(n * len(uids) / total)) if n < total else len(uids)
        picked.extend(rng.sample(sorted(uids), min(take, len(uids))))
    rng.shuffle(picked)
    picked = sorted(picked[:n]) if len(picked) > n else sorted(picked)
    rows = [{"unit_id": u, "source": texts[u][0], "location": texts[u][1], "speaker": texts[u][2], "text": texts[u][3]}
            for u in picked]
    qa.write_table(args.out, rows, ["unit_id", "source", "location", "speaker", "text"])
    print(f"Held-out sample: {len(rows)} of {total} units ({len(rows) / total:.0%}; target {n}: "
          f"at least {args.min} or {args.rate:.0%})   seed {args.seed}")
    print(f"Wrote {args.out} with unit text only. Give the second coder this file and the codebook, nothing else.")


def cmd_transcripts(args):
    stats = []
    for path in sorted(Path(args.prepared).glob("*.txt")):
        tid, _, lines = qa.read_prepared(path)
        words = sum(len(t.split()) for sp, t in lines.values() if not qa.is_interviewer(sp) and sp != "INT")
        stats.append((tid, words))
    if not stats:
        sys.exit(f"No prepared transcripts in {args.prepared}")
    attrs = {}
    by = [b.strip() for b in (args.by or "").split(",") if b.strip()]
    if args.participants:
        prow = qa.read_table(args.participants)
        idc = qa.find_column(prow, ("transcript", "participant", "participant_id", "id"), label="participant ID column")
        for r in prow:
            attrs[r[idc]] = tuple(r.get(b, "") for b in by)
    k = min(args.k, len(stats))
    ordered = sorted(stats, key=lambda s: s[1])
    if attrs and by:
        # Greedy: start near the median length, then add whichever transcript brings the most attribute
        # values not yet covered, breaking ties by distance in length from the ones already picked.
        picks = [ordered[len(ordered) // 2]]
        while len(picks) < k:
            seen = {v for tid, _ in picks for v in zip(by, attrs.get(tid, ()))}
            rest = [s for s in ordered if s not in picks]
            picks.append(max(rest, key=lambda s: (len(set(zip(by, attrs.get(s[0], ()))) - seen),
                                                   min(abs(s[1] - p[1]) for p in picks))))
    else:
        # Length quantiles: short, middle and long transcripts rather than three of a kind.
        picks = list(dict.fromkeys(ordered[round(i * (len(ordered) - 1) / max(1, k - 1))] for i in range(k)))
        rng = random.Random(args.seed)
        while len(picks) < k:
            cand = rng.choice(ordered)
            if cand not in picks:
                picks.append(cand)
    print(f"Varied transcripts for the codebook draft ({k} of {len(stats)}; participant words: "
          f"min {ordered[0][1]}, median {ordered[len(ordered) // 2][1]}, max {ordered[-1][1]}):")
    for tid, words in sorted(picks, key=lambda s: s[1]):
        extra = ", ".join(f"{b}={v}" for b, v in zip(by, attrs.get(tid, ()))) if attrs else ""
        print(f"  {tid}  {words} participant words" + (f"  ({extra})" if extra else ""))


def cmd_groups(args):
    ids = [qa.read_prepared(p)[0] for p in sorted(Path(args.prepared).glob("*.txt"))]
    if args.order:
        wanted = [line.strip() for line in Path(args.order).read_text(encoding="utf-8").splitlines() if line.strip()]
        ids = [i for i in wanted if i in ids] + [i for i in ids if i not in wanted]
    if not ids:
        sys.exit(f"No prepared transcripts in {args.prepared}")
    size = max(3, min(5, args.size))
    batches = [ids[i:i + size] for i in range(0, len(ids), size)]
    if len(batches) > 1 and len(batches[-1]) < 3:
        tail = batches.pop()
        for j, tid in enumerate(tail):
            batches[-(j % len(batches)) - 1].append(tid)
    rows = [{"batch": i + 1, "transcript": t} for i, b in enumerate(batches) for t in b]
    if args.out:
        qa.write_table(args.out, rows, ["batch", "transcript"])
    for i, b in enumerate(batches, start=1):
        print(f"  batch {i}: {', '.join(b)}")
    print(f"{qa.plural(len(ids), 'transcript')} in {qa.plural(len(batches), 'batch', 'batches')} of three to five"
          + (f". Wrote {args.out}" if args.out else ""))


def cmd_cells(args):
    rows = qa.read_table(args.coded)
    cells = [r for r in rows if r.get("doc_id") and r.get("category")]
    if not cells:
        sys.exit("Expected rows with doc_id and category columns (the merged document coding).")
    n = min(len(cells), max(args.min, math.ceil(args.rate * len(cells))))
    picked = random.Random(args.seed).sample(cells, n)
    picked.sort(key=lambda r: (r["doc_id"], r["category"]))
    out = [{"doc_id": r["doc_id"], "category": r["category"], "strength": r.get("strength", ""),
            "page_ref": r.get("page_ref", ""), "excerpt": r.get("excerpt", ""), "checked_by": "", "result": "", "note": ""}
           for r in picked]
    qa.write_table(args.out, out, ["doc_id", "category", "strength", "page_ref", "excerpt", "checked_by", "result", "note"])
    print(f"Page checks: {n} of {len(cells)} cells (10%, at least {args.min})   seed {args.seed}")
    print(f"Wrote {args.out}. A person opens each page, fills result (correct, wrong strength, wrong page, missed) and initials.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, corpus=True):
        p.add_argument("--seed", type=int, default=7)
        if corpus:
            p.add_argument("--id-col")
            p.add_argument("--text-col")

    p = sub.add_parser("draft"); common(p)
    p.add_argument("--responses", required=True)
    p.add_argument("--out", default="analysis/draft_sample.csv")
    p.add_argument("--rate", type=float, default=0.10)
    p.add_argument("--min", type=int, default=100)
    p.add_argument("--max", type=int, default=300)
    p = sub.add_parser("batches"); common(p)
    p.add_argument("--responses", required=True)
    p.add_argument("--size", type=int, default=200)
    p.add_argument("--out-dir", default="analysis/batches")
    p = sub.add_parser("holdout"); common(p)
    p.add_argument("--coded", required=True, help="coded CSV or a folder of them")
    p.add_argument("--responses")
    p.add_argument("--transcripts")
    p.add_argument("--rate", type=float, default=0.10)
    p.add_argument("--min", type=int, default=30)
    p.add_argument("--out", default="analysis/holdout.csv")
    p = sub.add_parser("transcripts"); common(p, corpus=False)
    p.add_argument("--prepared", default="prepared")
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--participants")
    p.add_argument("--by")
    p = sub.add_parser("groups"); common(p, corpus=False)
    p.add_argument("--prepared", default="prepared")
    p.add_argument("--size", type=int, default=4)
    p.add_argument("--order", help="text file with one transcript ID per line, in the order to code them")
    p.add_argument("--out")
    p = sub.add_parser("cells"); common(p, corpus=False)
    p.add_argument("--coded", required=True)
    p.add_argument("--rate", type=float, default=0.10)
    p.add_argument("--min", type=int, default=10)
    p.add_argument("--out", default="analysis/page_checks.csv")
    args = parser.parse_args(argv)
    {"draft": cmd_draft, "batches": cmd_batches, "holdout": cmd_holdout, "transcripts": cmd_transcripts,
     "groups": cmd_groups, "cells": cmd_cells}[args.command](args)


if __name__ == "__main__":
    main()
