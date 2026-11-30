"""Run the claims document pipeline: turn a folder of claim documents into a claim workspace.

Handles PDFs (text layer, OCR for scans, form fields, tables, and a class for every page so
packets split into their parts), estimates (Xactimate PDF reports, ESX files, XML, and CSV or
Excel exports), spreadsheets, photos and other images, emails with their attachments, and
Word, text, HTML, and ZIP files.

Usage:
  python3 run_pipeline.py CLAIM_FOLDER [MORE FILES ...] --workspace claim-workspace [options]

Options:
  --loss-date YYYY-MM-DD    the date of loss, used to flag photos dated before it. When it isn't
                            given, it's read from "Date of Loss" in the documents.
  --no-ocr                  skip OCR
  --max-ocr-pages N         OCR page limit for this run (default 60)
  --ocr-images auto|yes|no  OCR images to catch photos of documents (auto: 40 images or fewer)
  --force                   reprocess files that haven't changed

Run it again when new documents arrive. Unchanged files keep their IDs and results, and classes
recorded with `claimdocs.py relabel` are kept.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402
import estimate_parser as ep  # noqa: E402
import image_processor as ip  # noqa: E402
import spreadsheet_processor as sp  # noqa: E402

_LOSS_DATE = re.compile(r"date\s+of\s+(?:loss|accident|occurrence)\s*:?\s*(.{0,32})", re.I)


def process_esx(ws, rec, path, opts):
    rec["kind"] = "estimate_file"
    estimate = ep.inspect_esx(path, photo_dir=ws.sub(f"attachments/{rec['doc_id']}"))
    _save_estimate(ws, rec, estimate, rec["doc_id"])
    rec.update({"class": "estimate", "subtype": "xactimate_esx", "class_confidence": 0.95, "pages": None})
    rec["warnings"] += estimate["warnings"]
    if estimate.get("locked"):
        rec["status"] = "locked"
    photos = [Path(p) for p in estimate.get("photos", [])]
    rec["summary"] = ep.summarize(estimate) + (f"; {cd.plural(len(photos), 'photo')} inside" if photos else "")
    return photos


def process_xml(ws, rec, path, opts):
    estimate = ep.parse_xml_estimate(Path(path).read_text(encoding="utf-8", errors="replace"))
    if not estimate["lines"]:
        return cd.process_textdoc(ws, rec, path, opts)
    cd.process_textdoc(ws, rec, path, opts)
    rec.update({"class": "estimate", "subtype": "estimate_xml", "class_confidence": 0.8, "needs_review": False})
    _save_estimate(ws, rec, estimate, rec["doc_id"])
    rec["summary"] = ep.summarize(estimate)
    return []


def _save_estimate(ws, rec, estimate, stem):
    estimate.setdefault("source", rec["source"])
    estimate["doc_id"] = rec["doc_id"]
    out = ws.sub("estimates") / f"{stem}.json"
    out.write_text(json.dumps(estimate, indent=2, ensure_ascii=False), encoding="utf-8")
    if estimate.get("lines"):
        ep.write_lines_csv(estimate, ws.sub("estimates") / f"{stem}-lines.csv")
    rec.setdefault("estimates", [])
    if ws.rel(out) not in rec["estimates"]:
        rec["estimates"].append(ws.rel(out))


def parse_estimates(ws, manifest):
    """Parse every estimate document and every estimate part of a packet."""
    for rec in manifest["documents"]:
        if rec.get("status") != "ok":
            continue
        if rec.get("kind") in ("pdf", "image") and rec.get("text_path"):
            pages = cd.read_pages(ws.root, rec)
            if rec.get("class") == "estimate":
                numbers = [p["page"] for p in pages]
            else:
                numbers = [n for s in rec.get("segments", []) if s["class"] == "estimate"
                           for n in cd.parse_pages(s["pages"], len(pages))]
            if not numbers:
                continue
            estimate = ep.parse_estimate_pages([pages[n - 1]["text"] for n in numbers])
            for collection in ("lines", "room_totals", "other_totals", "summaries", "recap_by_category",
                               "recap_by_room", "unparsed_lines"):
                for item in estimate.get(collection, []):
                    if isinstance(item, dict) and item.get("page"):
                        item["page"] = numbers[item["page"] - 1]
            if estimate.get("line_item_totals") and estimate["line_item_totals"].get("page"):
                estimate["line_item_totals"]["page"] = numbers[estimate["line_item_totals"]["page"] - 1]
            estimate["pages"] = cd.page_spec(numbers)
            _save_estimate(ws, rec, estimate, rec["doc_id"])
            rec["summary"] = (rec.get("summary", "") + "; " + ep.summarize(estimate)).strip("; ")
        elif rec.get("kind") == "spreadsheet":
            for number, sheet in enumerate(rec.get("sheets", []), 1):
                if sheet["kind"] != "estimate_lines" or not sheet.get("table"):
                    continue
                rows = list(ep.csv.reader(open(ws.root / sheet["table"], newline="", encoding="utf-8")))
                estimate = ep.parse_table_rows(rows, "spreadsheet")
                estimate["sheet"] = sheet["name"]
                _save_estimate(ws, rec, estimate, f"{rec['doc_id']}-s{number}")


def find_loss_dates(ws, manifest):
    found = {}
    for rec in manifest["documents"]:
        if rec.get("status") != "ok" or not rec.get("text_path"):
            continue
        for page in cd.read_pages(ws.root, rec):
            for m in _LOSS_DATE.finditer(page["text"]):
                date = cd.parse_date(m.group(1))
                if date:
                    found.setdefault(date, []).append(f"{rec['doc_id']} p{page['page']}")
    return found


def estimate_section(ws, manifest):
    rows = ["| ID | Pages | Format | Lines | Rooms | Line items RCV | Summary RCV | Notes |", "|---|---|---|---|---|---|---|---|"]
    for rec in manifest["documents"]:
        for path in rec.get("estimates", []):
            est = json.loads((ws.root / path).read_text(encoding="utf-8"))
            lines = est.get("lines", [])
            rcv = sum(x.get("rcv") or 0 for x in lines)
            summary_rcv = next((s["values"].get("rcv") for s in est.get("summaries", []) if s["values"].get("rcv")), None)
            notes = "locked" if est.get("locked") else cd.plural(len(est.get("warnings", [])), "warning")
            rows.append(f"| {rec['doc_id']} | {est.get('pages', '')} | {est.get('format')} | {len(lines)} | "
                        f"{len({x.get('room') for x in lines if x.get('room')})} | {cd.fmt_money(rcv)} | "
                        f"{cd.fmt_money(summary_rcv)} | {notes} |")
    return rows if len(rows) > 2 else []


def sheet_section(manifest):
    rows = ["| ID | Sheet | Kind | Rows | Notes |", "|---|---|---|---|---|"]
    for rec in manifest["documents"]:
        for sheet in rec.get("sheets", []):
            notes = len(sheet["notes"]) + len(sheet["repeated_rows"]) + len(sheet["blank_cells"])
            rows.append(f"| {rec['doc_id']} | {sheet['name']} | {sheet['kind'].replace('_', ' ')} | {sheet['rows']} | "
                        f"{notes} to check (see manifest warnings) |" if notes else
                        f"| {rec['doc_id']} | {sheet['name']} | {sheet['kind'].replace('_', ' ')} | {sheet['rows']} | |")
    return rows if len(rows) > 2 else []


def photo_section(findings, loss_date):
    if not findings or not findings.get("photos"):
        return []
    out = [f"{findings['photos']} images. Contact sheets: {', '.join(findings['sheets']) or 'none'}. "
           "Captions go in photo-log.csv."]
    if findings["near_duplicates"]:
        out.append("- Look like the same shot: " + "; ".join(f"{a} and {b}" for a, b, _ in findings["near_duplicates"]))
    if findings["before_loss"]:
        out.append(f"- Dated before the date of loss ({loss_date}): " + "; ".join(f"{d} ({t})" for d, t in findings["before_loss"])
                   + ". Ask about them; camera clocks can be wrong.")
    if findings["no_date"]:
        out.append("- No EXIF date (common for screenshots and photos sent through messaging apps): " + ", ".join(findings["no_date"]))
    if "gps_spread_km" in findings:
        out.append(f"- GPS positions span {findings['gps_spread_km']} km.")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    parser.add_argument("--loss-date")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--max-ocr-pages", type=int, default=cd.MAX_OCR_PAGES)
    parser.add_argument("--ocr-images", choices=["auto", "yes", "no"], default="auto")
    parser.add_argument("--no-tables", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    handlers = cd.default_handlers()
    handlers.update({ext: ip.process_image for ext in ip.IMAGE_EXTS})
    handlers.update({ext: sp.process_spreadsheet for ext in sp.SHEET_EXTS})
    handlers.update({".esx": process_esx, ".xml": process_xml})
    opts = cd.Options(ocr=not args.no_ocr, max_ocr_pages=args.max_ocr_pages, tables=not args.no_tables, force=args.force)
    opts.extra["ocr_images"] = "no" if args.no_ocr else args.ocr_images
    opts.extra["image_count"] = sum(1 for p, _ in cd.iter_input_files(args.inputs, args.workspace)
                                    if p.suffix.lower() in ip.IMAGE_EXTS)

    ws = cd.Workspace(args.workspace)
    manifest = cd.build_workspace(args.inputs, args.workspace, handlers=handlers, opts=opts)
    parse_estimates(ws, manifest)

    dates = find_loss_dates(ws, manifest)
    loss_date, source = args.loss_date, "given"
    if not loss_date and dates:
        loss_date, source = max(dates, key=lambda d: len(dates[d])), "found"
    manifest["loss_date"] = {"date": loss_date, "source": source if loss_date else None,
                             "found": {d: refs for d, refs in sorted(dates.items())}}
    findings = ip.analyze_photos(ws, manifest, loss_date)
    manifest["photo_findings"] = findings

    sections = []
    if dates:
        body = [f"- {d}: {', '.join(refs)}" for d, refs in sorted(dates.items())]
        if len(dates) > 1:
            body.insert(0, "**The documents give more than one date of loss.** Check which is right.")
        sections.append(("Date of loss in the documents", body))
    for title, rows in (("Estimates", estimate_section(ws, manifest)), ("Spreadsheets", sheet_section(manifest)),
                        ("Photos", photo_section(findings, loss_date))):
        if rows:
            sections.append((title, rows))
    ws.save(manifest)
    index = cd.write_index(ws.root, manifest, sections)

    docs = manifest["documents"]
    review = [d["doc_id"] for d in docs if d.get("needs_review") and d.get("class_source") != "reviewed"]
    visual = [d["doc_id"] for d in docs if d.get("visual_review_pages")]
    problems = [d["doc_id"] for d in docs if d.get("status") in ("locked", "unreadable", "error", "not_processed", "skipped")]
    print(f"Workspace: {ws.root}  ({len(docs)} documents, {sum(d.get('pages') or 0 for d in docs)} pages)")
    print(f"Index: {index}")
    print(f"Date of loss: {loss_date or 'not found'}" + (f" ({source})" if loss_date else "")
          + (f"; {len(dates)} different dates in the documents" if len(dates) > 1 else ""))
    print(f"Class to confirm: {', '.join(review) or 'none'}")
    print(f"Pages to look at: {', '.join(visual) or 'none'}")
    print(f"Couldn't process: {', '.join(problems) or 'none'}")


if __name__ == "__main__":
    main()
