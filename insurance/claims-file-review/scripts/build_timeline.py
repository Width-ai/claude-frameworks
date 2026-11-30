"""Build a dated timeline of a claim from its documents.

Two sources:
  - checked facts (claim-data.checked.json from claims-data-extraction): labeled events such as
    the date of loss, the inspection, letters, deadlines, and payments, with their sources
  - every date mentioned in the documents, with the line it appears in. These are leads to read,
    not events: a date on a page can be a print date, a policy date, or part of a letterhead.

Also works out the days between key dates when the facts give them.

Usage:
  python3 build_timeline.py --workspace claim-workspace [--from 2026-01-01] [--to 2027-12-31]
Writes timeline.csv and timeline.md in the workspace.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402

FACT_LABELS = {
    "claim.date_of_loss": "Date of loss", "claim.date_reported": "Claim reported", "policy.period_start": "Policy period starts",
    "policy.period_end": "Policy period ends", "inspection.date": "Inspection", "proof_of_loss.date_signed": "Proof of loss signed",
    "invoice.date": "Invoice", "payment.date": "Payment", "letter.date": "Letter", "deadline": "Deadline",
}
INTERVALS = [("claim.date_of_loss", "claim.date_reported", "Loss to report"),
             ("claim.date_reported", "inspection.date", "Report to inspection"),
             ("claim.date_of_loss", "inspection.date", "Loss to inspection"),
             ("proof_of_loss.date_signed", "payment.date", "Proof of loss to payment"),
             ("claim.date_reported", "payment.date", "Report to payment")]


def fact_events(ws):
    path = ws.root / "claim-data.checked.json"
    if not path.exists():
        return [], {}
    data = json.loads(path.read_text(encoding="utf-8"))
    events, firsts = [], {}
    for f in data["facts"]:
        if f["field"] in FACT_LABELS and f["status"] in ("verified", "verified_ocr", "check") and f.get("normalized"):
            label = FACT_LABELS[f["field"]] + (f": {f['qualifier']}" if f.get("qualifier") else "")
            events.append({"date": f["normalized"], "kind": "fact", "event": label, "doc": f["doc"], "page": f["page"],
                           "text": cd.mask_sensitive(f.get("quote", ""))[:200], "status": f["status"]})
            if f["field"] not in firsts or f["normalized"] < firsts[f["field"]]["normalized"]:
                firsts[f["field"]] = f
    return events, firsts


def mention_events(ws, manifest):
    events, seen_lines = [], set()
    for rec in manifest["documents"]:
        if rec.get("status") != "ok" or not rec.get("text_path"):
            continue
        cls = rec.get("class")
        seen_dates = set()
        for page in cd.read_pages(ws.root, rec):
            for line in page["text"].splitlines():
                line = cd.norm_space(line)
                if not line:
                    continue
                for hit in cd.find_dates(line):
                    key = (hit["date"], rec["doc_id"])
                    line_key = (hit["date"], cd.match_key(line))
                    if key in seen_dates or line_key in seen_lines:
                        continue
                    seen_dates.add(key)
                    seen_lines.add(line_key)
                    events.append({"date": hit["date"], "kind": "mention", "event": f"{cls} {rec['name']}",
                                   "doc": rec["doc_id"], "page": page["page"], "text": cd.mask_sensitive(line)[:200], "status": ""})
    return events


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    parser.add_argument("--from", dest="start", help="ignore dates before this (default: a year before the date of loss)")
    parser.add_argument("--to", dest="end", help="ignore dates after this (default: two years after the date of loss)")
    args = parser.parse_args(argv)
    ws = cd.Workspace(args.workspace)
    if not ws.exists():
        raise SystemExit(f"No claim workspace at {ws.root}. Build one first with claims-document-pipeline.")
    manifest = ws.load()
    facts, firsts = fact_events(ws)
    loss = (firsts.get("claim.date_of_loss") or {}).get("normalized") or (manifest.get("loss_date") or {}).get("date")
    start, end = args.start, args.end
    if loss:
        day = dt.date.fromisoformat(loss)
        start = start or (day - dt.timedelta(days=365)).isoformat()
        end = end or (day + dt.timedelta(days=730)).isoformat()
    mentions = [e for e in mention_events(ws, manifest) if (not start or e["date"] >= start) and (not end or e["date"] <= end)]
    fact_keys = {(e["date"], e["doc"]) for e in facts}
    mentions = [e for e in mentions if (e["date"], e["doc"]) not in fact_keys]
    events = sorted(facts + mentions, key=lambda e: (e["date"], e["kind"] != "fact", e["doc"]))
    with open(ws.root / "timeline.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["date", "kind", "event", "doc", "page", "status", "text"])
        writer.writeheader()
        writer.writerows(events)
    out = ["# Claim timeline", "", f"Date of loss: {loss or 'not known'}. Window: {start or 'any'} to {end or 'any'}.", ""]
    if facts:
        out += ["## Key dates (checked facts)", "", "| Date | Event | Sources |", "|---|---|---|"]
        grouped = {}
        for e in (e for e in events if e["kind"] == "fact"):
            grouped.setdefault((e["date"], e["event"]), []).append(
                f"{e['doc']} p{e['page']}" + (" (OCR)" if e["status"] == "verified_ocr" else ""))
        out += [f"| {date} | {event.replace('|', '/')} | {', '.join(refs)} |" for (date, event), refs in grouped.items()]
        rows = []
        for a, b, label in INTERVALS:
            if a in firsts and b in firsts:
                days = (dt.date.fromisoformat(firsts[b]["normalized"]) - dt.date.fromisoformat(firsts[a]["normalized"])).days
                shown = cd.plural(days, "day") if days >= 0 else f"{days} days (the second date comes first)"
                rows.append(f"| {label} | {shown} | {firsts[a]['doc']} p{firsts[a]['page']}, {firsts[b]['doc']} p{firsts[b]['page']} |")
        if rows:
            out += ["", "## Days between key dates", "", "| Between | Days | Sources |", "|---|---|---|"] + rows
    else:
        out += ["No checked facts yet (claim-data.checked.json). Key dates below are only mentions; "
                "run claims-data-extraction for labeled, checked dates.", ""]
    out += ["", "## Every date mentioned in the documents", "",
            "Leads to read, not events. A date can be a print date, a policy date, or part of a letterhead.", "",
            "| Date | Source | Line |", "|---|---|---|"]
    out += [f"| {e['date']} | {e['doc']} p{e['page']} | {e['text'].replace('|', '/')} |" for e in events if e["kind"] == "mention"]
    (ws.root / "timeline.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{cd.plural(len(facts), 'key date')} from checked facts, {cd.plural(len(mentions), 'other date mention')}. "
          f"Timeline: {ws.root / 'timeline.md'}")


if __name__ == "__main__":
    main()
