"""Compare two estimates line by line, such as a carrier estimate and a contractor's.

Lines are matched by room and description: exact matches first, then close descriptions in the
same room, then the same description in a different room (noted). Each matched pair shows the
quantity, unit price, and RCV on both sides. The report breaks the total difference into its
parts, which add up exactly: lines only in A, lines only in B, quantity differences, unit price
differences, and tax and O&P.

Usage:
  python3 compare_estimates.py A B [--a-label Carrier --b-label Contractor] [--out-dir estimate-review]
  python3 compare_estimates.py --workspace claim-workspace --a D001 --b D002 [--a-label ... --b-label ...]
A and B are estimate JSON files or estimate files (PDF, ESX, XML, CSV, XLSX).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claimdocs as cd  # noqa: E402
from review_estimate import load_estimate  # noqa: E402

FUZZY_MATCH = 0.88


def _key(text):
    return cd.match_key(text or "")


def match_lines(a_lines, b_lines):
    pairs, used_b = [], set()
    remaining = list(range(len(a_lines)))

    def take(test, note=""):
        nonlocal remaining
        left = []
        for i in remaining:
            a = a_lines[i]
            best, best_score = None, 0
            for j, b in enumerate(b_lines):
                if j in used_b:
                    continue
                score = test(a, b)
                if score > best_score:
                    best, best_score = j, score
            if best is None:
                left.append(i)
            else:
                used_b.add(best)
                pairs.append((i, best, note))
        remaining = left

    take(lambda a, b: 1 if _key(a.get("room")) == _key(b.get("room")) and _key(a["description"]) == _key(b["description"]) else 0)
    take(lambda a, b: (lambda r: r if r >= FUZZY_MATCH else 0)(cd.fuzzy_find(a["description"], b["description"]))
         if _key(a.get("room")) == _key(b.get("room")) else 0, "close description")
    take(lambda a, b: 1 if _key(a["description"]) == _key(b["description"]) else 0, "different room")
    only_a = remaining
    only_b = [j for j in range(len(b_lines)) if j not in used_b]
    return pairs, only_a, only_b


def _price(x):
    if "remove" in x or "replace" in x:
        return round((x.get("remove") or 0) + (x.get("replace") or 0), 2)
    return x.get("unit_price") or 0


def compare(a, b):
    a_lines, b_lines = a.get("lines", []), b.get("lines", [])
    pairs, only_a, only_b = match_lines(a_lines, b_lines)
    rows, parts = [], {"only_a": 0.0, "only_b": 0.0, "quantity": 0.0, "unit_price": 0.0, "tax_and_op": 0.0}
    for i, j, note in pairs:
        x, y = a_lines[i], b_lines[j]
        qa, qb, pa, pb = x.get("qty") or 0, y.get("qty") or 0, _price(x), _price(y)
        ra, rb = x.get("rcv") or 0, y.get("rcv") or 0
        quantity_part = round((qb - qa) * pa, 2)
        price_part = round((pb - pa) * qb, 2)
        rest = round((rb - ra) - quantity_part - price_part, 2)
        parts["quantity"] += quantity_part
        parts["unit_price"] += price_part
        parts["tax_and_op"] += rest
        reasons = []
        if abs(qb - qa) > 0.001:
            reasons.append("quantity")
        if abs(pb - pa) > 0.005:
            reasons.append("unit price")
        if x.get("unit") != y.get("unit"):
            reasons.append(f"unit {x.get('unit')} vs {y.get('unit')}")
        if not reasons and abs(rb - ra) > 0.02:
            reasons.append("tax or O&P")
        rows.append({"status": "matched" + (f" ({note})" if note else ""), "room_a": x.get("room"), "room_b": y.get("room"),
                     "line_a": x["num"], "line_b": y["num"], "description_a": x["description"], "description_b": y["description"],
                     "qty_a": qa, "qty_b": qb, "unit": y.get("unit") or x.get("unit"), "price_a": pa, "price_b": pb,
                     "rcv_a": ra, "rcv_b": rb, "difference": round(rb - ra, 2), "why": ", ".join(reasons)})
    for i in only_a:
        x = a_lines[i]
        parts["only_a"] -= x.get("rcv") or 0
        rows.append({"status": "only in A", "room_a": x.get("room"), "line_a": x["num"], "description_a": x["description"],
                     "qty_a": x.get("qty"), "unit": x.get("unit"), "price_a": _price(x), "rcv_a": x.get("rcv") or 0,
                     "difference": -round(x.get("rcv") or 0, 2)})
    for j in only_b:
        y = b_lines[j]
        parts["only_b"] += y.get("rcv") or 0
        rows.append({"status": "only in B", "room_b": y.get("room"), "line_b": y["num"], "description_b": y["description"],
                     "qty_b": y.get("qty"), "unit": y.get("unit"), "price_b": _price(y), "rcv_b": y.get("rcv") or 0,
                     "difference": round(y.get("rcv") or 0, 2)})
    totals = {side: {k: round(sum(x.get(k) or 0 for x in est.get("lines", [])), 2) for k in ("rcv", "tax", "op", "deprec", "acv")}
              for side, est in (("a", a), ("b", b))}
    rooms = {}
    for side, est in (("a", a), ("b", b)):
        for x in est.get("lines", []):
            r = rooms.setdefault(x.get("room") or "(no room)", {"a": 0.0, "b": 0.0})
            r[side] = round(r[side] + (x.get("rcv") or 0), 2)
    return {"rows": rows, "parts": {k: round(v, 2) for k, v in parts.items()}, "totals": totals, "rooms": rooms,
            "difference": round(totals["b"]["rcv"] - totals["a"]["rcv"], 2), "matched": len(pairs),
            "only_a": len(only_a), "only_b": len(only_b)}


def to_markdown(result, la, lb, a_src, b_src):
    ta, tb, p = result["totals"]["a"], result["totals"]["b"], result["parts"]
    out = [f"# Estimate comparison: {la} (A) and {lb} (B)", "", f"A: {a_src}", f"B: {b_src}", "",
           "| | A | B | B minus A |", "|---|---|---|---|"]
    for key, name in (("rcv", "RCV"), ("deprec", "Depreciation"), ("acv", "ACV"), ("tax", "Tax"), ("op", "O&P")):
        out.append(f"| {name} | {cd.fmt_money(ta[key])} | {cd.fmt_money(tb[key])} | {cd.fmt_money(round(tb[key] - ta[key], 2))} |")
    out += ["", f"{result['matched']} lines matched, {result['only_a']} only in A, {result['only_b']} only in B.", "",
            "## Where the RCV difference comes from", "", "| Part | Amount |", "|---|---|",
            f"| Lines only in B | {cd.fmt_money(p['only_b'])} |", f"| Lines only in A | {cd.fmt_money(p['only_a'])} |",
            f"| Quantity differences on matched lines | {cd.fmt_money(p['quantity'])} |",
            f"| Unit price differences on matched lines | {cd.fmt_money(p['unit_price'])} |",
            f"| Tax and O&P on matched lines | {cd.fmt_money(p['tax_and_op'])} |",
            f"| **Total** | **{cd.fmt_money(round(sum(p.values()), 2))}** (RCV difference {cd.fmt_money(result['difference'])}) |",
            "", "## By room", "", "| Room | A | B | B minus A |", "|---|---|---|---|"]
    out += [f"| {room} | {cd.fmt_money(r['a'])} | {cd.fmt_money(r['b'])} | {cd.fmt_money(round(r['b'] - r['a'], 2))} |"
            for room, r in result["rooms"].items()]
    rows = result["rows"]
    only_b = [r for r in rows if r["status"] == "only in B"]
    only_a = [r for r in rows if r["status"] == "only in A"]
    changed = sorted([r for r in rows if r["status"].startswith("matched") and abs(r["difference"]) > 0.02],
                     key=lambda r: -abs(r["difference"]))
    if only_b:
        out += ["", "## Only in B", "", "| Room | Line | Description | Qty | RCV |", "|---|---|---|---|---|"]
        out += [f"| {r.get('room_b')} | {r['line_b']} | {r['description_b']} | {r.get('qty_b')} {r.get('unit') or ''} | {cd.fmt_money(r['rcv_b'])} |" for r in only_b]
    if only_a:
        out += ["", "## Only in A", "", "| Room | Line | Description | Qty | RCV |", "|---|---|---|---|---|"]
        out += [f"| {r.get('room_a')} | {r['line_a']} | {r['description_a']} | {r.get('qty_a')} {r.get('unit') or ''} | {cd.fmt_money(r['rcv_a'])} |" for r in only_a]
    if changed:
        out += ["", "## Matched lines that differ", "", "| Room | Lines A/B | Description | Qty A / B | Price A / B | RCV A / B | Why |",
                "|---|---|---|---|---|---|---|"]
        out += [f"| {r.get('room_b') or r.get('room_a')} | {r['line_a']}/{r['line_b']} | {r['description_b']} | {r['qty_a']} / {r['qty_b']} {r.get('unit') or ''} | "
                f"{cd.fmt_money(r['price_a'])} / {cd.fmt_money(r['price_b'])} | {cd.fmt_money(r['rcv_a'])} / {cd.fmt_money(r['rcv_b'])} | {r['why']} |"
                for r in changed]
    notes = [r for r in rows if "(" in r["status"]]
    if notes:
        out += ["", "Matched with a note (check these pairs):", ""]
        out += [f"- A line {r['line_a']} \"{r['description_a']}\" ({r.get('room_a')}) with B line {r['line_b']} "
                f"\"{r['description_b']}\" ({r.get('room_b')}): {r['status'][9:-1]}" for r in notes]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--workspace")
    parser.add_argument("--a")
    parser.add_argument("--b")
    parser.add_argument("--a-label", default="A")
    parser.add_argument("--b-label", default="B")
    parser.add_argument("--out-dir")
    args = parser.parse_args(argv)
    if args.workspace and args.a and args.b:
        (a, a_name), (b, b_name) = load_estimate(workspace=args.workspace, doc=args.a), load_estimate(workspace=args.workspace, doc=args.b)
        stem, out_dir = f"{args.a}-vs-{args.b}", Path(args.out_dir or Path(args.workspace) / "estimate-review")
    elif len(args.files) == 2:
        (a, a_name), (b, b_name) = load_estimate(args.files[0]), load_estimate(args.files[1])
        stem = f"{cd.safe_name(Path(args.files[0]).stem)}-vs-{cd.safe_name(Path(args.files[1]).stem)}".replace(" ", "_")
        out_dir = Path(args.out_dir or Path(args.files[0]).parent / "estimate-review")
    else:
        parser.error("give two estimates, or --workspace with --a and --b")
    for est, name in ((a, a_name), (b, b_name)):
        if est.get("locked") or not est.get("lines"):
            raise SystemExit(f"{name} has no readable line items. " + " ".join(est.get("warnings", [])))
    result = compare(a, b)
    out_dir.mkdir(parents=True, exist_ok=True)
    fields = ["status", "room_a", "line_a", "description_a", "qty_a", "price_a", "rcv_a", "room_b", "line_b",
              "description_b", "qty_b", "price_b", "rcv_b", "unit", "difference", "why"]
    with open(out_dir / f"{stem}.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result["rows"])
    (out_dir / f"{stem}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out_dir / f"{stem}.md").write_text(to_markdown(result, args.a_label, args.b_label, a_name, b_name), encoding="utf-8")
    print(f"{args.a_label} RCV {cd.fmt_money(result['totals']['a']['rcv'])}, {args.b_label} RCV "
          f"{cd.fmt_money(result['totals']['b']['rcv'])}, difference {cd.fmt_money(result['difference'])}. "
          f"{result['matched']} matched, {result['only_a']} only in A, {result['only_b']} only in B. Report: {out_dir / (stem + '.md')}")


if __name__ == "__main__":
    main()
