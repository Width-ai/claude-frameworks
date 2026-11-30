"""Draft and check claim facts against the documents in a claim workspace.

A fact is one value from one document: a field name, the value, the document ID, the page, and
an exact quote from that page. `check` confirms each quote is on its page and each value is in
its quote, then checks the facts against each other: one value per field, dates in a sensible
order, the date of loss inside the policy period, and estimate amounts that add up.

Commands:
  python3 claim_facts.py fields
      list the fields, their types, and which ones need a qualifier
  python3 claim_facts.py draft --workspace claim-workspace [--out claim-data.json]
      find labeled values (Policy Number:, Date of Loss:, coverage limits, deductibles,
      estimate summaries, amounts claimed and due, deadlines in letters) and write them as
      draft facts for review. A draft is a starting point, not an answer.
  python3 claim_facts.py check --workspace claim-workspace [--facts claim-data.json]
      check every fact; writes claim-data.checked.json, claim-data.csv, and extraction-report.md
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

# field: (type, label, more than one allowed, qualifier required)
FIELDS = {
    "claim.number": ("id", "Claim number", False, False),
    "claim.carrier": ("text", "Insurance company", False, False),
    "claim.date_of_loss": ("date", "Date of loss", False, False),
    "claim.date_reported": ("date", "Date reported", False, False),
    "claim.type_of_loss": ("text", "Type of loss, as stated", True, False),
    "claim.cause_of_loss": ("text", "Cause of loss, as stated", True, False),
    "claim.loss_description": ("text", "Description of the loss, as stated", True, False),
    "claim.loss_location": ("text", "Loss location", False, False),
    "policy.number": ("id", "Policy number", False, False),
    "policy.form": ("text", "Policy form", True, False),
    "policy.period_start": ("date", "Policy period start", False, False),
    "policy.period_end": ("date", "Policy period end", False, False),
    "policy.named_insured": ("text", "Named insured", True, False),
    "policy.insured_location": ("text", "Insured location", False, False),
    "policy.mortgagee": ("text", "Mortgagee or loss payee", True, False),
    "policy.endorsement": ("text", "Endorsements listed", True, False),
    "coverage.limit": ("money", "Coverage limit (qualifier: the coverage, as named)", True, True),
    "coverage.deductible": ("money_or_percent", "Deductible (qualifier: the peril, or all perils)", True, True),
    "party": ("text", "Person or company (qualifier: their role)", True, True),
    "inspection.date": ("date", "Inspection date", True, False),
    "estimate.rcv": ("money", "Estimate replacement cost value (qualifier: whose estimate)", True, True),
    "estimate.acv": ("money", "Estimate actual cash value (qualifier: whose estimate)", True, True),
    "estimate.depreciation": ("money", "Estimate depreciation (qualifier: whose estimate)", True, True),
    "estimate.recoverable_depreciation": ("money", "Estimate recoverable depreciation (qualifier: whose estimate)", True, True),
    "estimate.deductible": ("money", "Deductible applied in an estimate (qualifier: whose estimate)", True, True),
    "estimate.net_claim": ("money", "Estimate net claim (qualifier: whose estimate)", True, True),
    "invoice.total": ("money", "Invoice total (qualifier: vendor and invoice number)", True, True),
    "invoice.date": ("date", "Invoice date (qualifier: vendor and invoice number)", True, True),
    "proof_of_loss.whole_loss": ("money", "Proof of loss: whole loss and damage", False, False),
    "proof_of_loss.amount_claimed": ("money", "Proof of loss: amount claimed", False, False),
    "proof_of_loss.date_signed": ("date", "Proof of loss: date signed or sworn", False, False),
    "payment.amount": ("money", "Payment amount (qualifier: payee or coverage, and check number)", True, True),
    "payment.date": ("date", "Payment date (qualifier: the same as its amount)", True, True),
    "contents.amount_claimed": ("money", "Contents amount claimed", True, False),
    "letter.date": ("date", "Letter date (qualifier: which letter)", True, True),
    "deadline": ("date", "Deadline stated in a document (qualifier: what is due)", True, True),
    "vehicle.vin": ("id", "Vehicle VIN", True, False),
    "vehicle.description": ("text", "Vehicle year, make, and model", True, False),
    "injury.reported": ("text", "Injury as reported (only what the document says)", True, False),
}
CORE = ["claim.number", "policy.number", "claim.date_of_loss", "policy.period_start", "policy.period_end",
        "coverage.limit", "coverage.deductible", "claim.type_of_loss|claim.cause_of_loss"]
DATE = r"(\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2}|[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4})"
MONEY = r"(\$\s?[\d,]+(?:\.\d{2})?)"
ID = r"([A-Z0-9][A-Z0-9-]{3,}[A-Z0-9])"

DRAFT_PATTERNS = [  # (field, regex on one line, value group, qualifier group or fixed text, document classes or None)
    ("claim.number", rf"claim\s*(?:number|no\.?|#)\s*:?\s*{ID}", 1, None, None),
    ("policy.number", rf"policy\s*(?:number|no\.?|#)\s*:?\s*{ID}", 1, None, None),
    ("claim.date_of_loss", rf"date\s+of\s+loss\s*:?\s*{DATE}", 1, None, None),
    ("claim.date_reported", rf"date\s+reported\s*:?\s*{DATE}", 1, None, None),
    ("policy.period_start", rf"policy\s+period\s*:?\s*{DATE}\s*(?:to|-|through|thru)\s*{DATE}", 1, None, None),
    ("policy.period_end", rf"policy\s+period\s*:?\s*{DATE}\s*(?:to|-|through|thru)\s*{DATE}", 2, None, None),
    ("claim.type_of_loss", r"type\s+of\s+loss\s*:?\s*(.+?)(?:\s{2,}|\s+date\b|$)", 1, None, None),
    ("claim.cause_of_loss", r"cause\s+of\s+loss\s*:?\s*(.+?)$", 1, None, None),
    ("claim.loss_location", r"loss\s+location\s*:?\s*(.+?)$", 1, None, None),
    ("policy.named_insured", r"named\s+insured\s*:?\s*(.+?)$", 1, None, ["declarations_page"]),
    ("policy.insured_location", r"(?:residence\s+premises|insured\s+location|described\s+location)\s*:?\s*(.+?)$", 1, None, None),
    ("policy.mortgagee", r"mortgagee\s*:?\s*(.+?)$", 1, None, ["declarations_page"]),
    ("policy.endorsement", r"forms?\s+and\s+endorsements\s*:?\s*(.+?)$", 1, None, ["declarations_page"]),
    ("coverage.limit", rf"(Coverage\s+[A-F]\b[^$\n]{{0,40}}?)[\s.]*{MONEY}", 2, 1, ["declarations_page"]),
    ("proof_of_loss.whole_loss", rf"whole\s+loss\s+and\s+damage\s*:?\s*{MONEY}", 1, None, None),
    ("proof_of_loss.amount_claimed", rf"amount\s+claimed\s*:?\s*{MONEY}", 1, None, ["proof_of_loss"]),
    ("proof_of_loss.date_signed", rf"sworn\s+(?:to\s+)?before\s+me\s+(?:on|this)?\s*{DATE}", 1, None, ["proof_of_loss"]),
    ("invoice.total", rf"(?:amount|balance|total)\s+due\b[\s.:]*{MONEY}", 1, "doc", ["invoice", "packet"]),
    ("deadline", rf"\bby\s+{DATE}", 1, "line", ["coverage_letter", "correspondence"]),
]
ESTIMATE_KEYS = {"rcv": "estimate.rcv", "acv": "estimate.acv", "depreciation": "estimate.depreciation",
                 "recoverable_depreciation": "estimate.recoverable_depreciation",
                 "deductible": "estimate.deductible", "net_claim": "estimate.net_claim"}


def _field_spec(field):
    if field in FIELDS:
        return FIELDS[field]
    if field.startswith("other."):
        return ("text", field[6:].replace("_", " "), True, False)
    return None


def _clean(value):
    return re.sub(r"\s*\.{3,}\s*", " ", cd.norm_space(value)).strip(" .:-")


def draft(ws):
    manifest = ws.load()
    facts, seen = [], set()

    def add(field, value, rec, page, quote, qualifier=None):
        key = (field, cd.match_key(qualifier or ""), cd.match_key(str(value)), rec["doc_id"])
        if key in seen or not str(value).strip():
            return
        seen.add(key)
        fact = {"field": field, "value": value, "doc": rec["doc_id"], "page": page, "quote": quote, "status": "draft"}
        if qualifier:
            fact["qualifier"] = qualifier
        facts.append(fact)

    for rec in manifest["documents"]:
        if rec.get("status") != "ok" or not rec.get("text_path"):
            continue
        classes = {rec.get("class")} | {s["class"] for s in rec.get("segments", [])}
        for page in cd.read_pages(ws.root, rec):
            for line in page["text"].splitlines():
                line = cd.norm_space(line)
                if not line:
                    continue
                for field, pattern, group, qual, only in DRAFT_PATTERNS:
                    if only and not classes & set(only):
                        continue
                    for m in re.finditer(pattern, line, re.I):
                        qualifier = None
                        if isinstance(qual, int):
                            qualifier = _clean(m.group(qual))
                        elif qual == "doc":
                            qualifier = f"{rec['doc_id']} {Path(rec['name']).stem}"
                        elif qual == "line":
                            qualifier = line[:120]
                        add(field, _clean(m.group(group)), rec, page["page"], line, qualifier)
                if re.search(r"\bdeductible", line, re.I) and "declarations_page" in classes:
                    tail = re.split(r"deductibles?\s*:?", line, maxsplit=1, flags=re.I)[-1]
                    for m in re.finditer(r"([A-Za-z][A-Za-z /&-]{2,30}?)\s+(\$\s?[\d,]+(?:\.\d{2})?|\d+(?:\.\d+)?%(?:\s+of\s+[A-Za-z ]+?(?=\s{2,}|$))?)", tail):
                        add("coverage.deductible", m.group(2).strip(), rec, page["page"], line, _clean(m.group(1)))
        for path in rec.get("estimates", []):
            estimate = json.loads((ws.root / path).read_text(encoding="utf-8"))
            for summary in estimate.get("summaries", []):
                for label, amount in summary.get("raw", []):
                    key = _summary_key(label)
                    if key in ESTIMATE_KEYS:
                        qualifier = f"{rec['doc_id']} {Path(rec['name']).stem}" + (f", {summary['coverage']}" if summary.get("coverage") else "")
                        add(ESTIMATE_KEYS[key], amount.strip("()<>$ "), rec, summary["page"], f"{label} {amount}", qualifier)
    return {"workspace": str(ws.root), "created": cd.now_iso(), "facts": facts, "not_found": [],
            "note": "Draft facts found by labels. Review each one, fix qualifiers, delete wrong ones, and add the rest."}


def _summary_key(label):
    norm = cd.norm_space(label).lower()
    for prefix, key in (("total recoverable depreciation", "recoverable_depreciation"),
                        ("net claim if", None), ("replacement cost value", "rcv"), ("actual cash value", "acv"),
                        ("less non", None), ("less depreciation", "depreciation"), ("less deductible", "deductible"),
                        ("net claim", "net_claim")):
        if norm.startswith(prefix):
            return key
    return None


# ---------------------------------------------------------------- check

def normalize(kind, value):
    """(normalized value, error)."""
    text = str(value if value is not None else "").strip()
    if not text:
        return None, "empty value"
    if kind == "date":
        iso = cd.parse_date(text)
        return (iso, None) if iso else (None, "not a date")
    if kind == "money":
        number = cd.parse_money(text.replace("$", "").strip())
        return (number, None) if number is not None else (None, "not an amount")
    if kind == "money_or_percent":
        pct = re.match(r"^\s*(\d+(?:\.\d+)?)\s*%", text)
        if pct:
            return f"{float(pct.group(1)):g}%", None
        number = cd.parse_money(text.replace("$", "").strip())
        return (number, None) if number is not None else (None, "not an amount or a percentage")
    if kind == "id":
        return re.sub(r"[^A-Z0-9]", "", text.upper()), None
    return cd.norm_space(text), None


def value_in_quote(kind, normalized, raw, quote):
    if kind == "date":
        return any(d["date"] == normalized for d in cd.find_dates(quote))
    if kind in ("money", "money_or_percent") and isinstance(normalized, float):
        tokens = re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", quote)
        return any(abs(cd.parse_money(t) - normalized) < 0.005 for t in tokens if cd.parse_money(t) is not None)
    if kind == "money_or_percent":
        return normalized.rstrip("%") in [f"{float(p):g}" for p in re.findall(r"(\d+(?:\.\d+)?)\s*%", quote)]
    if kind == "id":
        return normalized in re.sub(r"[^A-Z0-9]", "", quote.upper())
    key = cd.match_key(raw)
    return bool(key) and (key in cd.match_key(quote) or cd.fuzzy_find(raw, quote) >= 0.9)


ADVICE = {
    "verified": "",
    "verified_ocr": "Found in OCR text. Look at the page image to confirm the characters.",
    "check": "The quote is close to the page text but not exact (often OCR). Confirm on the page.",
    "quote_not_found": "The quote isn't on that page. Find the right page with claimdocs.py find, or fix the quote.",
    "value_not_in_quote": "The value isn't in the quote. Quote the words that hold the value, or correct the value.",
    "page_missing": "That page doesn't exist in the document's text.",
    "doc_missing": "No document with that ID in the workspace.",
    "bad_value": "The value isn't the right type for this field.",
    "unknown_field": "Not a known field. Use one from `claim_facts.py fields`, or name it other.<name>.",
    "no_source": "Every fact needs a doc, a page, and a quote.",
    "no_qualifier": "This field needs a qualifier (which coverage, whose estimate, which payment, ...).",
}


def check(ws, facts_doc):
    manifest = ws.load()
    docs = {d["doc_id"]: d for d in manifest["documents"]}
    checked = []
    for i, fact in enumerate(facts_doc.get("facts", []), 1):
        f = dict(fact)
        f["id"] = f.get("id") or f"F{i:03d}"
        spec = _field_spec(f.get("field", ""))
        if spec is None:
            f["status"] = "unknown_field"
        elif not (f.get("doc") and f.get("page") is not None and f.get("quote")):
            f["status"] = "no_source"
        elif spec[3] and not f.get("qualifier"):
            f["status"] = "no_qualifier"
        elif f["doc"] not in docs:
            f["status"] = "doc_missing"
        else:
            normalized, error = normalize(spec[0], f.get("value"))
            f["normalized"] = normalized
            if error:
                f["status"], f["detail"] = "bad_value", error
            else:
                where, ratio = cd.quote_check(ws.root, docs[f["doc"]], f["page"], f["quote"])
                f["quote_match"] = ratio
                if where == "page_missing":
                    f["status"] = "page_missing"
                elif where == "not_found":
                    f["status"] = "quote_not_found"
                elif not value_in_quote(spec[0], normalized, str(f.get("value")), f["quote"]):
                    f["status"] = "value_not_in_quote"
                else:
                    f["status"] = {"found": "verified", "found_ocr": "verified_ocr", "close_match": "check"}.get(where, "verified")
        f["advice"] = ADVICE.get(f["status"], "")
        if f["status"] in ("verified_ocr", "check") and f.get("doc") in docs:
            images = [i for i in docs[f["doc"]].get("page_images", []) if f"-p{int(f['page']):03d}" in i] if str(f["page"]).isdigit() else []
            if images:
                f["advice"] += f" Page image: {images[0]}"
        checked.append(f)
    good = [f for f in checked if f["status"] in ("verified", "verified_ocr", "check")]
    findings = cross_checks(good)
    present = {f["field"] for f in good}
    searched = set(facts_doc.get("not_found", []))
    missing = [c for c in CORE if not any(x in present for x in c.split("|"))]
    return {"workspace": str(ws.root), "checked": cd.now_iso(), "facts": checked, "findings": findings,
            "missing_core": [m for m in missing if not any(x in searched for x in m.split("|"))],
            "not_in_documents": sorted(searched)}


def _groups(facts, field):
    out = {}
    for f in facts:
        if f["field"] == field:
            out.setdefault(cd.match_key(f.get("qualifier", "")), []).append(f)
    return out


def _src(f):
    return f"{f['doc']} p{f['page']}"


def cross_checks(facts):
    findings = []

    def add(kind, text, refs):
        findings.append({"kind": kind, "text": text, "sources": refs})

    by_field = {}
    for f in facts:
        by_field.setdefault((f["field"], cd.match_key(f.get("qualifier", ""))), []).append(f)
    for (field, qual), group in by_field.items():
        multiple = _field_spec(field)[2]
        values = {}
        for f in group:
            values.setdefault(str(f["normalized"]), []).append(f)
        if len(values) > 1 and (not multiple or qual):
            label = field + (f" [{group[0].get('qualifier')}]" if qual else "")
            add("conflict", f"{label} has {len(values)} different values: " +
                "; ".join(f"{v} ({', '.join(_src(x) for x in fs)})" for v, fs in values.items()),
                [_src(x) for x in group])

    def first(field):
        hits = [f for f in facts if f["field"] == field]
        return hits[0] if hits else None

    loss, start, end = first("claim.date_of_loss"), first("policy.period_start"), first("policy.period_end")
    if loss and start and end:
        inside = start["normalized"] <= loss["normalized"] <= end["normalized"]
        add("date" if inside else "date_problem",
            f"Date of loss {loss['normalized']} is {'inside' if inside else 'OUTSIDE'} the policy period "
            f"{start['normalized']} to {end['normalized']}.", [_src(loss), _src(start), _src(end)])
    if loss:
        for field, label in (("claim.date_reported", "reported"), ("inspection.date", "inspected"),
                             ("proof_of_loss.date_signed", "proof of loss signed"), ("payment.date", "paid"),
                             ("invoice.date", "invoice dated")):
            for f in (x for x in facts if x["field"] == field):
                days = (dt.date.fromisoformat(f["normalized"]) - dt.date.fromisoformat(loss["normalized"])).days
                kind = "date_problem" if days < 0 else "date"
                add(kind, f"{label.capitalize()} {f['normalized']}: {cd.plural(abs(days), 'day')} {'after' if days >= 0 else 'BEFORE'} the date of loss"
                    + (f" ({f.get('qualifier')})" if f.get("qualifier") else "") + ".", [_src(f), _src(loss)])
    estimates = {}
    for f in facts:
        if f["field"].startswith("estimate."):
            estimates.setdefault(cd.match_key(f.get("qualifier", "")), {})[f["field"][9:]] = f
    for qual, vals in estimates.items():
        name = next(iter(vals.values())).get("qualifier", "")
        if {"rcv", "depreciation", "acv"} <= vals.keys():
            diff = round(vals["rcv"]["normalized"] - vals["depreciation"]["normalized"] - vals["acv"]["normalized"], 2)
            add("amount" if abs(diff) < 0.02 else "amount_problem",
                f"{name}: RCV minus depreciation {'equals' if abs(diff) < 0.02 else 'does NOT equal'} ACV"
                + (f" (off by {cd.fmt_money(diff)})" if abs(diff) >= 0.02 else "") + ".",
                [_src(vals[k]) for k in ("rcv", "depreciation", "acv")])
        if {"acv", "deductible", "net_claim"} <= vals.keys():
            diff = round(vals["acv"]["normalized"] - vals["deductible"]["normalized"] - vals["net_claim"]["normalized"], 2)
            add("amount" if abs(diff) < 0.02 else "amount_problem",
                f"{name}: ACV minus deductible {'equals' if abs(diff) < 0.02 else 'does NOT equal'} the net claim"
                + (f" (off by {cd.fmt_money(diff)}; prior payments or limits may explain it)" if abs(diff) >= 0.02 else "") + ".",
                [_src(vals[k]) for k in ("acv", "deductible", "net_claim")])
    deductibles = [f for f in facts if f["field"] == "coverage.deductible"]
    limits = [f for f in facts if f["field"] == "coverage.limit"]
    dwelling = next((f for f in limits if re.search(r"\b(?:a|dwelling)\b", cd.match_key(f.get("qualifier", "")))), None)
    for d in deductibles:
        if isinstance(d["normalized"], str) and d["normalized"].endswith("%") and dwelling:
            amount = round(float(d["normalized"][:-1]) / 100 * dwelling["normalized"], 2)
            add("amount", f"{d.get('qualifier')} deductible of {d['normalized']}: {cd.fmt_money(amount)} if it's figured on "
                f"{dwelling.get('qualifier')} ({cd.fmt_money(dwelling['normalized'])}). Confirm the base in the policy.",
                [_src(d), _src(dwelling)])
    for qual, vals in estimates.items():
        if "deductible" in vals:
            stated = {f["normalized"] for f in deductibles if isinstance(f["normalized"], float)}
            applied = vals["deductible"]["normalized"]
            if stated and applied not in stated and applied > 0:
                add("amount_problem", f"{vals['deductible'].get('qualifier')} applies a deductible of {cd.fmt_money(applied)}; "
                    f"the dollar deductibles found are {', '.join(cd.fmt_money(s) for s in sorted(stated))}. Check which applies.",
                    [_src(vals["deductible"])] + [_src(f) for f in deductibles])
        if "rcv" in vals and dwelling and vals["rcv"]["normalized"] > dwelling["normalized"]:
            add("amount_problem", f"{vals['rcv'].get('qualifier')} RCV {cd.fmt_money(vals['rcv']['normalized'])} is more than "
                f"{dwelling.get('qualifier')} {cd.fmt_money(dwelling['normalized'])}.", [_src(vals["rcv"]), _src(dwelling)])
    whole, claimed = first("proof_of_loss.whole_loss"), first("proof_of_loss.amount_claimed")
    if whole and claimed:
        add("amount", f"Proof of loss: whole loss {cd.fmt_money(whole['normalized'])}, amount claimed "
            f"{cd.fmt_money(claimed['normalized'])}, a difference of {cd.fmt_money(round(whole['normalized'] - claimed['normalized'], 2))}.",
            [_src(whole), _src(claimed)])
    payments = [f for f in facts if f["field"] == "payment.amount"]
    if payments:
        add("amount", f"{len(payments)} payments found, totaling {cd.fmt_money(round(sum(p['normalized'] for p in payments), 2))}.",
            [_src(p) for p in payments])
    return findings


def write_outputs(ws, result, out_dir):
    out_dir = Path(out_dir)
    (out_dir / "claim-data.checked.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    with open(out_dir / "claim-data.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "field", "qualifier", "value", "normalized", "doc", "page", "status", "quote"])
        for f in result["facts"]:
            writer.writerow([f["id"], f.get("field"), f.get("qualifier", ""), cd.mask_sensitive(str(f.get("value", ""))),
                             f.get("normalized", ""), f.get("doc"), f.get("page"), f["status"], cd.mask_sensitive(f.get("quote", ""))])
    facts = result["facts"]
    counts = {}
    for f in facts:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    lines = ["# Claim facts check", "", f"Checked {result['checked']} against {result['workspace']}.", "",
             "| Status | Facts |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(counts.items())]
    lines += ["", "## Facts", "", "| ID | Field | Qualifier | Value | Source | Status |", "|---|---|---|---|---|---|"]
    for f in facts:
        value = cd.mask_sensitive(str(f.get("value", ""))).replace("|", "/")
        lines.append(f"| {f['id']} | {f.get('field')} | {str(f.get('qualifier', '')).replace('|', '/')[:60]} | {value[:80]} | "
                     f"{f.get('doc')} p{f.get('page')} | {f['status']} |")
    problems = [x for x in result["findings"] if x["kind"].endswith("problem") or x["kind"] == "conflict"]
    notes = [x for x in result["findings"] if x not in problems]
    if problems:
        lines += ["", "## Conflicts and problems", ""] + [f"- {x['text']} [{', '.join(x['sources'])}]" for x in problems]
    if notes:
        lines += ["", "## Date and amount checks", ""] + [f"- {x['text']} [{', '.join(x['sources'])}]" for x in notes]
    attention = [f for f in facts if f["status"] not in ("verified",)]
    if attention:
        lines += ["", "## Needs attention", ""]
        lines += [f"- {f['id']} {f.get('field')} = {cd.mask_sensitive(str(f.get('value')))} ({f.get('doc')} p{f.get('page')}): "
                  f"{f['status']}. {f['advice']}" for f in attention]
    if result["missing_core"]:
        lines += ["", "## Core fields with no fact", "",
                  "Find these, or list them under not_found in the facts file if the documents don't have them:", ""]
        lines += [f"- {m.replace('|', ' or ')}" for m in result["missing_core"]]
    if result["not_in_documents"]:
        lines += ["", "## Searched for and not in the documents", ""] + [f"- {m}" for m in result["not_in_documents"]]
    (out_dir / "extraction-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fields")
    p = sub.add_parser("draft")
    p.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    p.add_argument("--out")
    p = sub.add_parser("check")
    p.add_argument("--workspace", default=cd.DEFAULT_WORKSPACE)
    p.add_argument("--facts")
    args = parser.parse_args(argv)
    if args.command == "fields":
        for name, (kind, label, many, qual) in FIELDS.items():
            print(f"{name:36} {kind:17} {'many' if many else 'one ':5} {'qualifier' if qual else '         '}  {label}")
        print("other.<name>                         text              many         Anything else worth keeping")
        return
    ws = cd.Workspace(args.workspace)
    if not ws.exists():
        raise SystemExit(f"No claim workspace at {ws.root}. Build one first (claimdocs.py inventory or run_pipeline.py).")
    if args.command == "draft":
        out = Path(args.out or ws.root / "claim-data.json")
        if out.exists():
            raise SystemExit(f"{out} already exists. Pass --out to write the draft somewhere else.")
        data = draft(ws)
        out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{len(data['facts'])} draft facts in {out}. Review them before checking.")
        return
    facts_path = Path(args.facts or ws.root / "claim-data.json")
    result = check(ws, json.loads(facts_path.read_text(encoding="utf-8")))
    counts = write_outputs(ws, result, facts_path.parent)
    problems = sum(1 for x in result["findings"] if x["kind"].endswith("problem") or x["kind"] == "conflict")
    print("Facts: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())) + f". Conflicts and problems: {problems}. "
          f"Report: {facts_path.parent / 'extraction-report.md'}")


if __name__ == "__main__":
    main()
