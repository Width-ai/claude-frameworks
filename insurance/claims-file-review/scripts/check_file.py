"""Check a claim file for missing documents and open problems.

Compares the documents in a claim workspace with a checklist of documents commonly requested for
the claim type, then gathers everything that needs attention: documents that couldn't be read,
classes not confirmed, pages to look at, duplicates, sensitive numbers, more than one date of
loss, photos dated before the loss, and the results of the other claims skills when they're in
the workspace (fact conflicts from claims-data-extraction, math problems from
xactimate-estimate-review).

The checklists are a starting point, not a rule: what a claim needs depends on the policy, the
carrier's guidelines, and the state. Add items with --require, or edit CHECKLISTS.

Usage:
  python3 check_file.py types
  python3 check_file.py --workspace claim-workspace --type property-water [--require "Plumber invoice=invoice:plumb"]
Writes file-check.json and file-check.md in the workspace.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402

CORE, IF_APPLICABLE = "core", "if applicable"
# (label, accepted classes ("class" or "class:subtype"), level, text pattern the document must contain or None)
PROPERTY = [
    ("Loss notice (FNOL)", ["fnol"], CORE, None),
    ("Declarations page", ["declarations_page"], CORE, None),
    ("Policy forms and endorsements (the full policy)", ["policy_form"], CORE, None),
    ("Photos of the damage", ["photo", "photo_report"], CORE, None),
    ("Repair estimate", ["estimate"], CORE, None),
    ("Proof of loss", ["proof_of_loss"], IF_APPLICABLE, None),
    ("Payment records", ["payment_record"], IF_APPLICABLE, None),
    ("Letters to or from the insured", ["correspondence", "coverage_letter"], IF_APPLICABLE, None),
]
CHECKLISTS = {
    "property-water": PROPERTY + [
        ("Mitigation invoice", ["invoice:mitigation_invoice", "invoice"], CORE, r"mitigation|extraction|dry|dehumid|air mover"),
        ("Drying logs and moisture readings", ["mitigation_records"], CORE, None),
        ("Plumber's invoice or report on the cause", ["invoice", "expert_report"], IF_APPLICABLE, r"plumb|supply line|leak|pipe"),
        ("Contents inventory", ["contents_inventory"], IF_APPLICABLE, None),
        ("Additional living expense receipts", ["receipt", "invoice"], IF_APPLICABLE, r"hotel|lodging|motel|suites|rent|meal"),
    ],
    "property-fire": PROPERTY + [
        ("Fire department report", ["incident_report:fire_report", "incident_report"], CORE, r"fire"),
        ("Cause and origin report", ["expert_report"], IF_APPLICABLE, None),
        ("Contents inventory", ["contents_inventory"], CORE, None),
        ("Additional living expense receipts", ["receipt", "invoice"], IF_APPLICABLE, r"hotel|lodging|motel|suites|rent|meal"),
    ],
    "property-wind-hail": PROPERTY + [
        ("Roof measurements or diagram", ["estimate", "expert_report", "photo_report"], CORE, r"roof|squares|pitch|ridge|eave"),
        ("Weather or hail report", ["expert_report", "correspondence"], IF_APPLICABLE, r"hail|wind|weather|storm"),
        ("Engineer report", ["expert_report"], IF_APPLICABLE, None),
    ],
    "property-theft": PROPERTY + [
        ("Police report", ["incident_report:police_report", "incident_report"], CORE, None),
        ("Contents inventory", ["contents_inventory"], CORE, None),
        ("Proof of ownership (receipts or photos)", ["receipt", "invoice", "photo"], CORE, None),
    ],
    "auto-physical-damage": [
        ("Loss notice (FNOL)", ["fnol"], CORE, None),
        ("Declarations page", ["declarations_page"], CORE, None),
        ("Vehicle repair estimate", ["estimate:vehicle_estimate", "estimate"], CORE, None),
        ("Photos of the vehicle", ["photo", "photo_report"], CORE, None),
        ("Police or crash report", ["incident_report"], IF_APPLICABLE, None),
        ("Total loss valuation", ["valuation_report"], IF_APPLICABLE, None),
        ("Towing, storage, or rental invoices", ["invoice", "receipt"], IF_APPLICABLE, r"tow|storage|rental"),
        ("Payment records", ["payment_record"], IF_APPLICABLE, None),
    ],
    "auto-injury": [
        ("Loss notice (FNOL)", ["fnol"], CORE, None),
        ("Declarations page", ["declarations_page"], CORE, None),
        ("Police or crash report", ["incident_report"], CORE, None),
        ("Medical records", ["medical"], CORE, None),
        ("Medical bills", ["medical:medical_bill", "medical"], CORE, r"bill|charges|amount|balance"),
        ("Recorded statements", ["statement"], IF_APPLICABLE, None),
        ("Attorney letter of representation", ["correspondence"], IF_APPLICABLE, r"represent|attorney|law (?:firm|office)"),
        ("Photos", ["photo", "photo_report"], IF_APPLICABLE, None),
    ],
    "general-liability": [
        ("Notice of occurrence or claim", ["fnol"], CORE, None),
        ("Declarations page", ["declarations_page"], CORE, None),
        ("Policy forms and endorsements", ["policy_form"], CORE, None),
        ("Incident report", ["incident_report"], IF_APPLICABLE, None),
        ("Statements", ["statement"], IF_APPLICABLE, None),
        ("Photos", ["photo", "photo_report"], IF_APPLICABLE, None),
        ("Expert report", ["expert_report"], IF_APPLICABLE, None),
        ("Demand letter", ["correspondence"], IF_APPLICABLE, r"demand"),
    ],
}
CHECKLISTS["property"] = PROPERTY


def _parts(rec):
    """(class, subtype, page numbers or None) for a document and each part of a packet."""
    parts = [(rec.get("class"), rec.get("subtype"), None)]
    for seg in rec.get("segments", []):
        parts.append((seg["class"], seg.get("subtype"), cd.parse_pages(seg["pages"])))
    return parts


def _text(ws, rec, pages=None):
    return "\n".join(p["text"] for p in cd.read_pages(ws.root, rec) if pages is None or p["page"] in pages)


def check_items(ws, docs, items):
    results = []
    for label, accepted, level, pattern in items:
        hits = []
        for rec in docs:
            if rec.get("status") not in ("ok", "locked"):
                continue
            for cls, subtype, pages in _parts(rec):
                ok = any(a == cls or a == f"{cls}:{subtype}" for a in accepted)
                if ok and pattern and not re.search(pattern, _text(ws, rec, pages) + " " + rec["name"], re.I):
                    ok = False
                if ok:
                    hits.append(rec["doc_id"] + (f" p{cd.page_spec(pages)}" if pages else ""))
                    break
        results.append({"item": label, "level": level, "found": hits})
    return results


def health(ws, manifest):
    docs, out = manifest["documents"], []

    def add(kind, text):
        out.append({"kind": kind, "text": text})

    for d in docs:
        if d.get("status") in ("locked", "unreadable", "error", "not_processed", "skipped"):
            add("unreadable", f"{d['doc_id']} {d['name']}: {d['status']}. {' '.join(d.get('warnings', [])[:2])}")
        if d.get("needs_review") and d.get("class_source") != "reviewed" and d.get("status") == "ok":
            add("class", f"{d['doc_id']} {d['name']}: class {d.get('class')} not confirmed (confidence {d.get('class_confidence')}).")
        if d.get("visual_review_pages"):
            add("look", f"{d['doc_id']} pages {cd.page_spec(d['visual_review_pages'])}: no text layer or weak OCR.")
        if d.get("ocr_skipped_pages"):
            add("look", f"{d['doc_id']} pages {cd.page_spec(d['ocr_skipped_pages'])}: OCR stopped at the page limit.")
        if d.get("status") == "duplicate":
            add("duplicate", f"{d['doc_id']} {d['name']} is the same file as {d['duplicate_of']}.")
        if d.get("sensitive_pages"):
            add("sensitive", f"{d['doc_id']} page {cd.page_spec(d['sensitive_pages'])} holds a Social Security, card, or account number.")
        for w in d.get("warnings", []):
            if w.startswith("Sheet "):
                add("spreadsheet", f"{d['doc_id']} {w}")
    loss = manifest.get("loss_date") or {}
    if len(loss.get("found") or {}) > 1:
        add("conflict", "More than one date of loss in the documents: " +
            "; ".join(f"{d} ({', '.join(r)})" for d, r in loss["found"].items()))
    photos = manifest.get("photo_findings") or {}
    for doc_id, taken in photos.get("before_loss", []):
        add("photo", f"{doc_id} is dated {taken}, before the date of loss {loss.get('date')}.")
    for a, b, _ in photos.get("near_duplicates", []):
        add("photo", f"{a} and {b} look like the same shot.")
    facts = ws.root / "claim-data.checked.json"
    if facts.exists():
        data = json.loads(facts.read_text(encoding="utf-8"))
        bad = [f for f in data["facts"] if f["status"] not in ("verified", "verified_ocr", "check")]
        if bad:
            add("facts", f"{len(bad)} extracted facts failed their check (see extraction-report.md).")
        for x in data.get("findings", []):
            if x["kind"].endswith("problem") or x["kind"] == "conflict":
                add("conflict", x["text"] + f" [{', '.join(x['sources'])}]")
        for m in data.get("missing_core", []):
            add("facts", f"No checked fact for {m.replace('|', ' or ')}.")
    for path in sorted((ws.root / "estimate-review").glob("*-review.json")) if (ws.root / "estimate-review").exists() else []:
        review = json.loads(path.read_text(encoding="utf-8"))
        bad = [c for c in review["checks"] if not c["ok"]]
        if bad:
            add("estimate", f"{review.get('doc_id') or path.stem}: {len(bad)} math checks don't match (" +
                "; ".join(f"{c['check']}: off by {cd.fmt_money(c['difference'])}" for c in bad[:3]) + ").")
        for f in review["flags"]:
            if f["kind"] != "op_rates":
                add("estimate", f"{review.get('doc_id') or path.stem}: {f['text']}")
    return out


def to_markdown(claim_type, results, issues, manifest):
    docs = manifest["documents"]
    out = [f"# Claim file check: {claim_type}", "",
           f"{cd.plural(len(docs), 'document')} in the workspace. The checklist lists documents commonly requested for this kind "
           "of claim; the policy, the carrier's guidelines, and the state decide what's actually required.", "",
           "## Documents", "", "| Document | Level | Found |", "|---|---|---|"]
    for r in results:
        found = ", ".join(r["found"]) if r["found"] else ("**missing**" if r["level"] == CORE else "not in the file")
        out.append(f"| {r['item']} | {r['level']} | {found} |")
    if issues:
        groups = {"unreadable": "Couldn't be read", "conflict": "Conflicts", "estimate": "Estimate checks",
                  "facts": "Extracted facts", "class": "Classes to confirm", "look": "Pages to look at",
                  "photo": "Photos", "spreadsheet": "Spreadsheets", "duplicate": "Duplicates", "sensitive": "Sensitive numbers"}
        for kind, title in groups.items():
            items = [i["text"] for i in issues if i["kind"] == kind]
            if items:
                out += ["", f"## {title}", ""] + [f"- {t}" for t in items]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", nargs="?", choices=["types"])
    parser.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    parser.add_argument("--type", default="property", choices=sorted(CHECKLISTS))
    parser.add_argument("--require", action="append", default=[],
                        help='extra item: "Label=class[,class...][:text pattern]", such as "Roofer invoice=invoice:roof"')
    args = parser.parse_args(argv)
    if args.command == "types":
        for name, items in sorted(CHECKLISTS.items()):
            print(f"{name}: " + "; ".join(f"{label} ({level})" for label, _, level, _ in items))
        return
    ws = cd.Workspace(args.workspace)
    if not ws.exists():
        raise SystemExit(f"No claim workspace at {ws.root}. Build one first with claims-document-pipeline.")
    manifest = ws.load()
    items = list(CHECKLISTS[args.type])
    for spec in args.require:
        label, _, rest = spec.partition("=")
        classes, _, pattern = rest.partition(":")
        items.append((label.strip(), [c.strip() for c in classes.split(",") if c.strip()], CORE, pattern or None))
    results = check_items(ws, manifest["documents"], items)
    issues = health(ws, manifest)
    (ws.root / "file-check.json").write_text(json.dumps({"type": args.type, "items": results, "issues": issues}, indent=2), encoding="utf-8")
    (ws.root / "file-check.md").write_text(to_markdown(args.type, results, issues, manifest), encoding="utf-8")
    missing = [r["item"] for r in results if not r["found"] and r["level"] == CORE]
    print(f"Missing core documents: {', '.join(missing) or 'none'}. {cd.plural(len(issues), 'item')} to look at. "
          f"Report: {ws.root / 'file-check.md'}")


if __name__ == "__main__":
    main()
