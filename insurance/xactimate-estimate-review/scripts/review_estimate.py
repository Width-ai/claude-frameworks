"""Check an estimate's math and flag line items to look at.

Input: an estimate JSON written by estimate_parser.py (a claim workspace keeps them in
estimates/), or an estimate file (PDF, ESX, XML, CSV, XLSX), which is parsed first.

Math (every number is recomputed here, nothing is taken on trust):
  - each line: quantity x unit price (or remove + replace) + tax + O&P = RCV; RCV - depreciation = ACV
  - each room's totals, the line item totals, and each coverage summary
  - the recap by category against the line items
Flags (things to look at, not errors or conclusions):
  - lines that look duplicated, removals with no matching replacement, depreciation on lines that
    look like labor or services, non-recoverable depreciation, zero quantities or prices,
    O&P that's absent or its rates, and lines whose columns were matched by position
  - parse gaps: missing line numbers and lines that couldn't be read

Usage:
  python3 review_estimate.py ESTIMATE.json|FILE [--name "Carrier estimate"] [--out-dir estimate-review]
  python3 review_estimate.py --workspace claim-workspace --doc D001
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

TOTAL_TOLERANCE = 0.02
LABOR_LIKE = re.compile(
    r"\b(?:tear out|remove|detach\s*&\s*reset|haul|dumpster|debris|clean(?:ing)?|mask(?:ing)?|protect|labor|"
    r"supervision|permit|air mover|dehumidifier|air scrubber|equipment|extraction|monitor(?:ing)?|"
    r"content(?:s)? manipulation|set ?up|take down|negative air|containment|antimicrobial|fee|dry(?:ing)?)\b", re.I)
SKIP_LABOR = re.compile(r"^\s*R\s*&\s*R\b|\bR&R\b", re.I)
TAX_KEYS = ("material_sales_tax", "sales_tax", "cleaning_tax", "other_tax")


def line_tolerance(qty):
    """Unit prices print rounded to the cent, so quantity x price can drift by half a cent per unit."""
    return round(max(TOTAL_TOLERANCE, abs(qty or 0) * 0.005 + 0.01), 2)


def load_estimate(path=None, workspace=None, doc=None):
    if workspace:
        ws = cd.Workspace(workspace)
        rec = ws.document(ws.load(), doc)
        paths = rec.get("estimates") or []
        if not paths:
            raise SystemExit(f"{doc} has no parsed estimate. Run run_pipeline.py, or estimate_parser.py --workspace {workspace} --doc {doc}.")
        estimate = json.loads((ws.root / paths[0]).read_text(encoding="utf-8"))
        estimate.setdefault("doc_id", doc)
        return estimate, f"{doc} {Path(rec['name']).stem}"
    path = Path(path)
    if path.suffix.lower() == ".json":
        estimate = json.loads(path.read_text(encoding="utf-8"))
        return estimate, Path(estimate.get("source") or path).stem
    return ep.parse_file(path), path.stem


def _check(checks, name, stated, computed, where, tolerance=TOTAL_TOLERANCE, note=""):
    if stated is None or computed is None:
        return
    diff = round(stated - computed, 2)
    checks.append({"check": name, "stated": stated, "computed": round(computed, 2), "difference": diff,
                   "ok": abs(diff) <= tolerance, "where": where, "note": note})


def review(estimate):
    lines = estimate.get("lines", [])
    checks, flags = [], []

    def flag(kind, text, nums=None):
        flags.append({"kind": kind, "text": text, "lines": nums or []})

    sums = {k: 0.0 for k in ("base", "printed_base", "tax", "op", "rcv", "deprec", "acv", "recoverable", "nonrecoverable")}
    for x in lines:
        qty = x.get("qty") or 0
        price = (x.get("remove") or 0) + (x.get("replace") or 0) if ("remove" in x or "replace" in x) else (x.get("unit_price") or 0)
        base = round(qty * price, 2)
        tax, op, rcv, dep = x.get("tax") or 0, x.get("op") or 0, x.get("rcv"), x.get("deprec") or 0
        where = f"line {x['num']}" + (f" (p{x['page']})" if x.get("page") else "")
        if rcv is not None and (price or x.get("unit_price") is not None):
            _check(checks, f"Line {x['num']} RCV = qty x price + tax + O&P", rcv, base + tax + op, where, line_tolerance(qty))
        if rcv is not None and x.get("acv") is not None:
            _check(checks, f"Line {x['num']} ACV = RCV - depreciation", x["acv"], rcv - dep, where)
            if dep > rcv + TOTAL_TOLERANCE:
                flag("depreciation_over_rcv", f"Line {x['num']}: depreciation {cd.fmt_money(dep)} is more than its RCV {cd.fmt_money(rcv)}.", [x["num"]])
        sums["base"] += base
        sums["printed_base"] += (rcv or 0) - tax - op
        for key, value in (("tax", tax), ("op", op), ("rcv", rcv or 0), ("deprec", dep), ("acv", x.get("acv") or 0)):
            sums[key] += value
        if x.get("deprec_type") == "non-recoverable":
            sums["nonrecoverable"] += dep
        else:
            sums["recoverable"] += dep
    sums = {k: round(v, 2) for k, v in sums.items()}

    rooms = {}
    for x in lines:
        rooms.setdefault(cd.match_key(x.get("room") or ""), []).append(x)
    for total in estimate.get("room_totals", []):
        members = rooms.get(cd.match_key(total.get("name") or ""))
        if not members:
            flag("room_total_unmatched", f"Totals line for {total.get('name')} (p{total.get('page')}) doesn't match any room's lines.")
            continue
        for col in ("tax", "op", "rcv", "deprec", "acv"):
            if col in total:
                _check(checks, f"Room {total['name']}: {col.upper()} total", total[col],
                       sum(m.get(col) or 0 for m in members), f"p{total.get('page')}")
    lit = estimate.get("line_item_totals")
    if lit:
        for col, key in (("tax", "tax"), ("op", "op"), ("rcv", "rcv"), ("deprec", "deprec"), ("acv", "acv")):
            if col in lit:
                _check(checks, f"Line item totals: {col.upper()}", lit[col], sums[key], f"p{lit.get('page')}")

    summaries = estimate.get("summaries", [])
    for s in summaries:
        v, where = s.get("values", {}), f"summary {s.get('coverage') or ''} p{s.get('page')}".replace("  ", " ")
        taxes = sum(v.get(k) or 0 for k in TAX_KEYS)
        op = v.get("op") if v.get("op") is not None else (v.get("overhead") or 0) + (v.get("profit") or 0)
        if v.get("line_item_total") is not None and v.get("rcv") is not None:
            _check(checks, "Summary: line item total + taxes + O&P = RCV", v["rcv"], v["line_item_total"] + taxes + op, where)
        if v.get("rcv") is not None and v.get("acv") is not None:
            dep = (v.get("depreciation") or 0) + (v.get("nonrecoverable_depreciation") or 0)
            _check(checks, "Summary: RCV - depreciation = ACV", v["acv"], v["rcv"] - dep, where)
        if v.get("acv") is not None and v.get("net_claim") is not None:
            less = sum(v.get(k) or 0 for k in ("deductible", "prior_payments", "over_limits"))
            _check(checks, "Summary: ACV - deductible - prior payments = net claim", v["net_claim"], v["acv"] - less, where)
        if v.get("net_claim") is not None and v.get("net_if_recovered") is not None:
            _check(checks, "Summary: net claim + recoverable depreciation = net if recovered", v["net_if_recovered"],
                   v["net_claim"] + (v.get("recoverable_depreciation") or 0), where)
    if len(summaries) == 1:
        v, where = summaries[0]["values"], f"summary p{summaries[0].get('page')}"
        _check(checks, "Summary RCV = sum of line RCV", v.get("rcv"), sums["rcv"], where)
        _check(checks, "Summary taxes = sum of line tax", sum(v.get(k) or 0 for k in TAX_KEYS) or None, sums["tax"], where)
        op = v.get("op") if v.get("op") is not None else ((v.get("overhead") or 0) + (v.get("profit") or 0) or None)
        _check(checks, "Summary O&P = sum of line O&P", op, sums["op"], where)
        dep = (v.get("depreciation") or 0) + (v.get("nonrecoverable_depreciation") or 0)
        _check(checks, "Summary depreciation = sum of line depreciation", dep if v.get("depreciation") is not None else None, sums["deprec"], where)
        _check(checks, "Summary recoverable depreciation = sum of recoverable line depreciation", v.get("recoverable_depreciation"),
               sums["recoverable"], where)
        if v.get("line_item_total") is not None:
            _check(checks, "Summary line item total = sum of qty x price", v["line_item_total"], sums["base"], where,
                   note="If this differs but the next check matches, a line's RCV doesn't match its own quantity and price.")
            _check(checks, "Summary line item total = sum of printed RCV - tax - O&P", v["line_item_total"], sums["printed_base"], where)
    elif len(summaries) > 1:
        _check(checks, "Sum of coverage summaries' RCV = sum of line RCV", sum(s["values"].get("rcv") or 0 for s in summaries),
               sums["rcv"], "summaries")
    recap = [r for r in estimate.get("recap_by_category", []) if not re.match(r"(?i)(?:sub)?total|o&p|material sales tax|tax", r["name"])]
    subtotal = next((r["amount"] for r in estimate.get("recap_by_category", []) if r["name"].lower().startswith("subtotal")), None)
    if recap:
        _check(checks, "Recap by category = sum of qty x price", subtotal if subtotal is not None else sum(r["amount"] for r in recap),
               sums["base"], f"recap p{recap[0].get('page')}")

    # Flags
    seen = {}
    for x in lines:
        key = (cd.match_key(x.get("room") or ""), cd.match_key(x["description"]), x.get("qty"), x.get("unit"))
        if key in seen:
            flag("possible_duplicate", f"Lines {seen[key]} and {x['num']} have the same room, description, and quantity: "
                 f"{x['description']} ({x.get('qty')} {x.get('unit')}).", [seen[key], x["num"]])
        else:
            seen[key] = x["num"]
    for x in lines:
        m = re.match(r"^\s*remove\s+(.+)$", x["description"], re.I)
        if not m:
            continue
        target = cd.match_key(m.group(1))
        same_room = [y for y in rooms.get(cd.match_key(x.get("room") or ""), []) if y is not x]
        found = any(cd.match_key(re.sub(r"(?i)^\s*(?:r\s*&\s*r|replace)\s+", "", y["description"])) == target
                    or (not re.match(r"(?i)^\s*remove\b", y["description"]) and cd.fuzzy_find(m.group(1), y["description"]) >= 0.85)
                    for y in same_room)
        if not found:
            flag("removal_without_replacement", f"Line {x['num']} removes {m.group(1)} in {x.get('room') or 'an unnamed room'}, "
                 "and no line in that room replaces it. It may be intended (not damaged, or tear-out only); check the scope.", [x["num"]])
    labor = [x for x in lines if (x.get("deprec") or 0) > 0 and LABOR_LIKE.search(x["description"]) and not SKIP_LABOR.search(x["description"])]
    if labor:
        flag("depreciation_on_labor", "Depreciation on lines that look like labor or services: " +
             "; ".join(f"line {x['num']} {x['description']} ({cd.fmt_money(x['deprec'])})" for x in labor) +
             ". Whether labor can be depreciated depends on the state and the policy.", [x["num"] for x in labor])
    nonrec = [x for x in lines if x.get("deprec_type") == "non-recoverable" and (x.get("deprec") or 0) > 0]
    if nonrec:
        flag("non_recoverable_depreciation", "Non-recoverable depreciation (in angle brackets): " +
             "; ".join(f"line {x['num']} {x['description']} ({cd.fmt_money(x['deprec'])})" for x in nonrec) +
             f". Total {cd.fmt_money(sums['nonrecoverable'])}.", [x["num"] for x in nonrec])
    unmarked = [x["num"] for x in lines if x.get("deprec_type") == "unmarked"]
    if unmarked:
        flag("depreciation_unmarked", f"Depreciation without ( ) or < > on lines {cd.page_spec(unmarked)}, so it's not clear if it's recoverable.", unmarked)
    zero = [x["num"] for x in lines if not x.get("qty") or (x.get("rcv") or 0) == 0]
    if zero:
        flag("zero_amount", f"Zero quantity or zero RCV on lines {cd.page_spec(zero)}.", zero)
    guessed = [x["num"] for x in lines if x.get("column_fit") == "guessed"]
    if guessed:
        flag("columns_guessed", f"Columns were matched by position on lines {cd.page_spec(guessed)}. Check them against the page.", guessed)
    trades = [r["name"] for r in recap]
    v = summaries[0]["values"] if summaries else {}
    if not sums["op"] and not (v.get("op") or v.get("overhead") or v.get("profit")):
        flag("no_op", f"No overhead and profit on this estimate{f', across {len(trades)} trade categories' if trades else ''}. "
             "Whether a general contractor is reasonably needed is a judgment for the adjuster and the policy; note it either way.")
    elif v.get("line_item_total"):
        parts = [f"{name} {v[key] / v['line_item_total'] * 100:.1f}% of the line item total" for key, name in
                 (("overhead", "overhead"), ("profit", "profit"), ("op", "O&P")) if v.get(key)]
        if parts:
            flag("op_rates", "O&P rates: " + ", ".join(parts) + ".")

    parse = {"lines": len(lines), "missing_line_numbers": estimate.get("missing_line_numbers", []),
             "unparsed_lines": estimate.get("unparsed_lines", []), "columns_guessed": guessed,
             "warnings": estimate.get("warnings", []), "locked": bool(estimate.get("locked"))}
    by_room = {}
    for x in lines:
        r = by_room.setdefault(x.get("room") or "(no room)", {"lines": 0, "rcv": 0.0, "deprec": 0.0, "acv": 0.0})
        r["lines"] += 1
        for k in ("rcv", "deprec", "acv"):
            r[k] = round(r[k] + (x.get(k) or 0), 2)
    return {"source": estimate.get("source"), "doc_id": estimate.get("doc_id"), "format": estimate.get("format"),
            "header": estimate.get("header", {}), "parse": parse, "totals": sums, "by_room": by_room,
            "checks": checks, "flags": flags}


def to_markdown(result, name):
    checks, bad = result["checks"], [c for c in result["checks"] if not c["ok"]]
    t, p = result["totals"], result["parse"]
    out = [f"# Estimate review: {name}", "",
           f"Source: {result.get('source')} ({result.get('format')}). {cd.plural(p['lines'], 'line item')}, "
           f"{cd.plural(len(result['by_room']), 'room')}.", ""]
    out += ["## Parse check", ""]
    if p["locked"]:
        out.append("- The estimate data is locked. Nothing below could be checked. Ask for the PDF estimate report or an XML export.")
    issues = []
    if p["missing_line_numbers"]:
        issues.append(f"- Line numbers not read: {cd.page_spec(p['missing_line_numbers'])}. Read them on the page; totals below leave them out.")
    if p["unparsed_lines"]:
        issues += [f"- Couldn't read p{u['page']}: `{u['text']}`" for u in p["unparsed_lines"][:15]]
    if p["columns_guessed"]:
        issues.append(f"- Columns matched by position on lines {cd.page_spec(p['columns_guessed'])}.")
    out += issues or ["- Every numbered line was read, and every column matched the header."]
    out += ["", "## Math", "", f"{len(checks) - len(bad)} of {len(checks)} checks match."]
    if bad:
        out += ["", "| Check | Stated | Computed | Difference | Where |", "|---|---|---|---|---|"]
        out += [f"| {c['check']} | {cd.fmt_money(c['stated'])} | {cd.fmt_money(c['computed'])} | {cd.fmt_money(c['difference'])} | {c['where']} |"
                for c in bad]
        notes = {c["note"] for c in bad if c["note"]}
        out += [""] + [f"{n}" for n in notes]
    out += ["", "## Totals from the line items", "",
            f"| RCV | Depreciation | Recoverable | Non-recoverable | ACV | Tax | O&P |", "|---|---|---|---|---|---|---|",
            f"| {cd.fmt_money(t['rcv'])} | {cd.fmt_money(t['deprec'])} | {cd.fmt_money(t['recoverable'])} | "
            f"{cd.fmt_money(t['nonrecoverable'])} | {cd.fmt_money(t['acv'])} | {cd.fmt_money(t['tax'])} | {cd.fmt_money(t['op'])} |",
            "", "| Room | Lines | RCV | Depreciation | ACV |", "|---|---|---|---|---|"]
    out += [f"| {room} | {r['lines']} | {cd.fmt_money(r['rcv'])} | {cd.fmt_money(r['deprec'])} | {cd.fmt_money(r['acv'])} |"
            for room, r in result["by_room"].items()]
    if result["flags"]:
        out += ["", "## Lines to look at", ""] + [f"- {f['text']}" for f in result["flags"]]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("estimate", nargs="?", help="estimate JSON, or an estimate file to parse")
    parser.add_argument("--workspace")
    parser.add_argument("--doc")
    parser.add_argument("--name", help="what to call this estimate in the report")
    parser.add_argument("--out-dir", help="default: estimate-review/ in the workspace, or next to the input")
    args = parser.parse_args(argv)
    if not args.estimate and not (args.workspace and args.doc):
        parser.error("give an estimate, or --workspace and --doc")
    estimate, default_name = load_estimate(args.estimate, args.workspace, args.doc)
    name = args.name or default_name
    result = review(estimate)
    out_dir = Path(args.out_dir or (Path(args.workspace) / "estimate-review" if args.workspace else Path(args.estimate).parent / "estimate-review"))
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = cd.safe_name(args.doc or Path(args.estimate).stem).replace(" ", "_")
    (out_dir / f"{stem}-review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"{stem}-review.md").write_text(to_markdown(result, name), encoding="utf-8")
    bad = sum(1 for c in result["checks"] if not c["ok"])
    print(f"{name}: {result['parse']['lines']} lines, {len(result['checks']) - bad}/{len(result['checks'])} math checks match, "
          f"{len(result['flags'])} flags. Report: {out_dir / (stem + '-review.md')}")


if __name__ == "__main__":
    main()
