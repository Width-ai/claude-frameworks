# Shared module. Canonical copy: qualitative-analysis/voice-of-customer-synthesis/scripts/voc_digest.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Voice of the customer: normalize feedback, sample it for a taxonomy, and write the period digest.

  ingest        Reads exports dropped in the inbox (CSV, TSV, XLSX, JSON) or pulled from connectors and
                writes one items table: item_id, date, channel, customer_id, segment, text, source_file.
                Finds the columns by name, keeps the period you ask for (--since, --until), drops
                duplicates, masks emails and phone numbers in the text, and replaces email customer IDs
                with a stable hash so customers can be counted without storing who they are.
  draft-sample  For the first run: a random sample of the last 90 days of items, at most 500, to draft
                the taxonomy from. A person approves the taxonomy before any digest goes out.
  digest        Counts this period's coded items against the approved taxonomy: unique customers (or
                tickets when there are no customer IDs) per theme, the severity mix, the segment it
                concentrates in, and last period's number. A mover is a theme that rose by half and
                by at least ten. Codes not in the approved taxonomy go on a proposed list with examples
                and stay out of the counts. Quotes are stripped of personal data before they're written.

Usage:
  python3 voc_digest.py ingest inbox/ --since 2026-12-01 --until 2026-12-07 --out analysis/items_2026-w49.csv
  python3 voc_digest.py draft-sample --items analysis/items_all.csv --days 90 --max 500 --out analysis/taxonomy_sample.csv
  python3 voc_digest.py digest --coded analysis/coded/2026-w49.csv --items analysis/items_2026-w49.csv \\
      --taxonomy analysis/codebook/codebook_v4.csv --previous outputs/2026-w48/counts.csv --out outputs/2026-w49/
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

ID_COLS = ("item_id", "id", "ticket_id", "conversation_id", "review_id", "response_id", "case_id", "number")
DATE_COLS = ("date", "created_at", "created", "submitted_at", "timestamp", "review_date", "updated_at", "time")
TEXT_COLS = ("text", "body", "comment", "comments", "feedback", "review", "message", "description", "content",
             "response", "verbatim", "subject")
CUSTOMER_COLS = ("customer_id", "account_id", "account", "company", "organization", "org_id", "user_id", "email",
                 "requester", "customer")
SEGMENT_COLS = ("segment", "plan", "tier", "account_tier", "customer_segment", "market")
CHANNEL_COLS = ("channel", "source", "via")
SEVERITIES = ("blocking", "major", "minor", "none")
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d.%m.%Y", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%Y/%m/%d")


def parse_date(value):
    """A date from the common export formats: ISO (with or without a time), US dates, Unix seconds."""
    value = (value or "").strip()
    if not value:
        return None
    if re.fullmatch(r"\d{10}(\.\d+)?", value):
        return dt.datetime.fromtimestamp(float(value), dt.timezone.utc).date()
    candidates = dict.fromkeys([value, value.split("T")[0], re.sub(r"\s+\d{1,2}:\d{2}.*$", "", value)])
    for text in candidates:
        for fmt in DATE_FORMATS:
            try:
                return dt.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
    return None


def read_any(path):
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [])
        return [{str(k).strip(): ("" if v is None else str(v)).strip() for k, v in d.items()} for d in data if isinstance(d, dict)]
    return qa.read_table(path)


def customer_key(value):
    value = (value or "").strip()
    if qa.EMAIL.fullmatch(value) or "@" in value:
        return "cust_" + hashlib.sha1(value.lower().encode()).hexdigest()[:10]
    return value


def cmd_ingest(args):
    paths = []
    for p in map(Path, args.inputs):
        paths.extend(sorted(x for x in p.rglob("*") if x.suffix.lower() in (".csv", ".tsv", ".xlsx", ".json")) if p.is_dir() else [p])
    since = parse_date(args.since) if args.since else None
    until = parse_date(args.until) if args.until else None
    items, seen, skipped = [], set(), {"no text": 0, "no date": 0, "outside period": 0, "duplicate": 0}
    for path in paths:
        rows = read_any(path)
        if not rows:
            continue
        idc = qa.find_column(rows, ID_COLS, required=False)
        dc = qa.find_column(rows, DATE_COLS, required=False)
        tc = qa.find_column(rows, TEXT_COLS, required=False)
        cc = qa.find_column(rows, CUSTOMER_COLS, required=False)
        sc = qa.find_column(rows, SEGMENT_COLS, required=False)
        chc = qa.find_column(rows, CHANNEL_COLS, required=False)
        if not tc:
            print(f"skipped {path.name}: no text column (looked for {', '.join(TEXT_COLS[:6])} ...)", file=sys.stderr)
            continue
        for i, r in enumerate(rows, start=1):
            text = r.get(tc, "").strip()
            if not text:
                skipped["no text"] += 1
                continue
            date = parse_date(r.get(dc, "")) if dc else None
            if (since or until) and not date:
                skipped["no date"] += 1
                continue
            if date and ((since and date < since) or (until and date > until)):
                skipped["outside period"] += 1
                continue
            channel = (r.get(chc) if chc else "") or path.stem
            item_id = (r.get(idc) if idc else "") or f"{path.stem}-{i}"
            customer = customer_key(r.get(cc, "")) if cc else ""
            key = (channel, item_id)
            dup = (customer, qa.match_key(text)) if customer else None
            if key in seen or (dup and dup in seen):
                skipped["duplicate"] += 1
                continue
            seen.add(key)
            if dup:
                seen.add(dup)
            items.append({"item_id": f"{channel}:{item_id}" if ":" not in item_id else item_id,
                          "date": date.isoformat() if date else "", "channel": channel, "customer_id": customer,
                          "segment": r.get(sc, "") if sc else "", "text": qa.mask_pii(text), "source_file": path.name})
    qa.write_table(args.out, items, ["item_id", "date", "channel", "customer_id", "segment", "text", "source_file"])
    customers = len({i["customer_id"] for i in items if i["customer_id"]})
    print(f"{len(items)} items from {len(paths)} files ({customers} customers"
          f"{'; no customer IDs, so counts will be of tickets' if not customers else ''}). Skipped: "
          + ", ".join(f"{v} {k}" for k, v in skipped.items() if v))
    print(f"Wrote {args.out}")


def cmd_draft_sample(args):
    items = qa.read_table(args.items)
    dates = [parse_date(i.get("date")) for i in items]
    as_of = parse_date(args.as_of) if args.as_of else max((d for d in dates if d), default=dt.date.today())
    start = as_of - dt.timedelta(days=args.days)
    window = [i for i, d in zip(items, dates) if d and start < d <= as_of]
    picked = random.Random(args.seed).sample(window, min(args.max, len(window)))
    qa.write_table(args.out, picked)
    print(f"{len(window)} items in the {args.days} days to {as_of}; sampled {len(picked)} (at most {args.max})   seed {args.seed}")
    print(f"Wrote {args.out}. Draft the taxonomy from it; a person approves it before any digest goes out.")


def scrub(text):
    """Quotes leave the folder: mask emails, phones, and likely names."""
    text = qa.mask_pii(text)
    for kind, found in qa.find_pii(text):
        if kind == "name":
            text = text.replace(found, "[name]")
    return text


def cmd_digest(args):
    taxonomy = qa.read_table(args.taxonomy)
    approved, owners, proposed_in_book = {}, {}, set()
    for r in taxonomy:
        code = qa.norm_code(r.get("code", ""))
        status = (r.get("status") or "active").strip().lower()
        if status == "proposed":
            proposed_in_book.add(code)
        elif status != "retired":
            approved[code] = r
            owners[code] = r.get("owner_team", "")
    items = {i["item_id"]: i for i in qa.read_table(args.items)}
    coded = qa.read_table(args.coded)
    idc = qa.find_column(coded, qa.ID_COLUMNS, label="item ID column")
    cc = qa.find_column(coded, qa.CODES_COLUMNS, label="codes column")
    by_customers = sum(1 for i in items.values() if i.get("customer_id")) >= 0.8 * max(1, len(items))
    unit = "customers" if by_customers else "tickets"
    previous = {}
    if args.previous and Path(args.previous).exists():
        for r in qa.read_table(args.previous):
            try:
                previous[r["theme"]] = int(r["count"])
            except (KeyError, ValueError):
                pass
    stats, proposed = {}, {}
    missing = 0
    for r in coded:
        item = items.get(r[idc])
        if not item:
            missing += 1
            continue
        who = item.get("customer_id") if by_customers else item["item_id"]
        found = [(c, c in approved) for c in qa.split_codes(r.get(cc, ""))]
        found += [(c, False) for c in qa.split_codes(r.get("candidate_codes", "")) if c not in approved]
        for code, counted in found:
            target = stats if counted else proposed
            s = target.setdefault(code, {"who": set(), "items": 0, "severity": {}, "segments": {}, "quotes": []})
            s["who"].add(who)
            s["items"] += 1
            sev = (r.get("severity") or "none").strip().lower()
            s["severity"][sev] = s["severity"].get(sev, 0) + 1
            seg = item.get("segment") or "(no segment)"
            s["segments"].setdefault(seg, set()).add(who)
            quote = r.get("quote") or ""
            if quote and len(s["quotes"]) < 2:
                s["quotes"].append(scrub(quote))
    rows, lines = [], []
    for code, s in sorted(stats.items(), key=lambda kv: -len(kv[1]["who"])):
        count = len(s["who"])
        prev = previous.get(code)
        rise = count - (prev or 0)
        mover = rise >= 10 and (prev is None or prev == 0 or count >= 1.5 * prev)
        top_sev, top_n = max(s["severity"].items(), key=lambda kv: kv[1])
        sev_text = f"mostly {top_sev}" if top_n > s["items"] / 2 and top_sev != "none" else \
            "mixed severity (" + ", ".join(f"{k} {v}" for k, v in sorted(s["severity"].items(), key=lambda kv: -kv[1])) + ")"
        seg, members = max(s["segments"].items(), key=lambda kv: len(kv[1]))
        seg_text = f"concentrated in the {seg} segment" if len(members) >= 0.6 * count and count >= 5 and seg != "(no segment)" else ""
        trend = f"up from {prev}" if prev is not None and count > prev else (f"down from {prev}" if prev is not None and count < prev
                                                                            else ("same as last period" if prev is not None else "new this period"))
        parts = [f"{code.replace('_', ' ')}, {count} {unit} ({trend})", sev_text] + ([seg_text] if seg_text else [])
        line = ", ".join(parts)
        if owners.get(code):
            line += f". Owner: {owners[code]}"
        rows.append({"theme": code, "count": count, "unit": unit, "items": s["items"], "previous": "" if prev is None else prev,
                     "change": rise if prev is not None else "", "mover": "yes" if mover else "",
                     "severity": "; ".join(f"{k}={v}" for k, v in s["severity"].items()),
                     "top_segment": seg, "owner_team": owners.get(code, "")})
        lines.append((mover, line, s["quotes"]))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    qa.write_table(out / "counts.csv", rows, ["theme", "count", "unit", "items", "previous", "change", "mover", "severity",
                                              "top_segment", "owner_team"])
    prop_rows = [{"code": c, "count": len(s["who"]), "unit": unit, "examples": " | ".join(s["quotes"]),
                  "decision": "", "owner_team": ""} for c, s in sorted(proposed.items(), key=lambda kv: -len(kv[1]["who"]))]
    qa.write_table(out / "proposed_themes.csv", prop_rows, ["code", "count", "unit", "examples", "decision", "owner_team"])
    md = [f"# Feedback digest: {args.period or out.name}", "",
          f"{len(items)} items this period. Counts are unique {unit}, against the approved taxonomy "
          f"({Path(args.taxonomy).name}). Severity is reported separately from frequency.", ""]
    movers = [l for l in lines if l[0]]
    md += ["## Movers", ""] + ([f"- {l[1]}" for l in movers] or ["- No theme rose by half and by at least ten."]) + [""]
    md += ["## Top themes", ""]
    for _, line, quotes in lines[:args.top]:
        md.append(f"- {line}")
        md += [f'  - "{q}"' for q in quotes]
    md += ["", "## Proposed themes (not counted until the taxonomy owner approves them)", ""]
    md += [f"- {p['code'].replace('_', ' ')}: {p['count']} {unit}. Examples: {p['examples']}" for p in prop_rows] or ["- None."]
    if missing:
        md += ["", f"Note: {missing} coded rows had no matching item and were left out."]
    text = "\n".join(md) + "\n"
    leaks = [found for kind, found in qa.find_pii(text) if kind in ("email", "phone")]
    if leaks:
        sys.exit(f"Personal data in the digest ({len(leaks)} emails or phone numbers). Not written.")
    (out / "digest.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"Wrote {out / 'digest.md'}, {out / 'counts.csv'} and {out / 'proposed_themes.csv'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("ingest")
    p.add_argument("inputs", nargs="+")
    p.add_argument("--since")
    p.add_argument("--until")
    p.add_argument("--out", required=True)
    p = sub.add_parser("draft-sample")
    p.add_argument("--items", required=True)
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--max", type=int, default=500)
    p.add_argument("--as-of")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", default="analysis/taxonomy_sample.csv")
    p = sub.add_parser("digest")
    p.add_argument("--coded", required=True)
    p.add_argument("--items", required=True)
    p.add_argument("--taxonomy", required=True)
    p.add_argument("--previous", help="last period's counts.csv")
    p.add_argument("--period", help="label for the digest heading, such as 2026-W49")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    {"ingest": cmd_ingest, "draft-sample": cmd_draft_sample, "digest": cmd_digest}[args.command](args)


if __name__ == "__main__":
    main()
