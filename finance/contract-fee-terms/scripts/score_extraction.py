#!/usr/bin/env python3
"""Score drafted fee terms against back-filled (hand-entered) terms.

Usage:
    python3 score_extraction.py drafts.csv truth.csv [--key "Contract File"]
                                [--fields "Fee Type,Rate,..."] [--out mismatches.csv]

A field counts as:
  correct  - normalized values match
  flagged  - draft is blank and the row's Flags column is not empty (safe miss)
  missing  - draft is blank with no flag (unsafe miss)
  wrong    - draft has a value that does not match (the error that matters)
"""
import argparse
import csv
import re
import sys

DEFAULT_FIELDS = [
    "Account", "Fee Type", "Rate", "Basis", "Payment Terms",
    "Channel Partner", "Partner Split", "Business Line",
]
CRITICAL = {"Rate", "Partner Split", "Channel Partner"}


def norm(value: str) -> str:
    v = (value or "").strip().lower()
    v = v.replace("percent", "%")
    v = re.sub(r"\s*%\s*", "%", v)
    v = re.sub(r"(\d),(\d{3})", r"\1\2", v)        # 2,500 -> 2500
    v = re.sub(r"(\d+)\.0+(?=\D|$)", r"\1", v)      # 15.0% -> 15%
    v = re.sub(r"\b(llc|inc|corp|co|ltd)\.?", r"\1", v)
    v = re.sub(r"[\s,;.]+", " ", v).strip()
    return v


def load(path: str, key: str) -> dict:
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if rows and key not in rows[0]:
        sys.exit(f"{path}: key column '{key}' not found")
    return {r[key].strip(): r for r in rows if r.get(key, "").strip()}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("drafts")
    p.add_argument("truth")
    p.add_argument("--key", default="Contract File")
    p.add_argument("--fields", default=",".join(DEFAULT_FIELDS))
    p.add_argument("--out", default="mismatches.csv")
    a = p.parse_args()

    fields = [f.strip() for f in a.fields.split(",") if f.strip()]
    drafts, truth = load(a.drafts, a.key), load(a.truth, a.key)
    shared = sorted(set(drafts) & set(truth))
    if not shared:
        sys.exit("No contracts in common between the two files.")

    stats = {f: {"correct": 0, "flagged": 0, "missing": 0, "wrong": 0} for f in fields}
    mismatches = []
    for k in shared:
        d, t = drafts[k], truth[k]
        has_flag = bool((d.get("Flags") or "").strip())
        for f in fields:
            dv, tv = d.get(f, ""), t.get(f, "")
            if norm(dv) == norm(tv):
                stats[f]["correct"] += 1
                continue
            if not norm(dv):
                outcome = "flagged" if has_flag else "missing"
            else:
                outcome = "wrong"
            stats[f][outcome] += 1
            mismatches.append({
                a.key: k, "Field": f, "Outcome": outcome,
                "Draft": dv, "Truth": tv,
                "Cite": d.get(f"{f} Cite", ""), "Flags": d.get("Flags", ""),
            })

    n = len(shared)
    print(f"Contracts scored: {n}")
    only_d = sorted(set(drafts) - set(truth))
    only_t = sorted(set(truth) - set(drafts))
    if only_d:
        print(f"In drafts only (not scored): {len(only_d)}")
    if only_t:
        print(f"In truth only (not drafted): {len(only_t)}")
    print()
    print(f"{'Field':<18}{'Correct':>9}{'Flagged':>9}{'Missing':>9}{'Wrong':>7}")
    total_correct = 0
    critical_wrong = 0
    for f in fields:
        s = stats[f]
        total_correct += s["correct"]
        if f in CRITICAL:
            critical_wrong += s["wrong"]
        mark = " *" if f in CRITICAL else ""
        print(f"{f + mark:<18}{s['correct']:>9}{s['flagged']:>9}{s['missing']:>9}{s['wrong']:>7}")
    overall = total_correct / (n * len(fields))
    print()
    print(f"Overall correct: {overall:.1%}   (* critical fields)")
    print(f"Wrong values in critical fields: {critical_wrong}")
    passed = critical_wrong == 0 and overall >= 0.95
    print(f"Go-live bar (0 critical wrong, >=95% correct): {'PASS' if passed else 'NOT MET'}")

    if mismatches:
        with open(a.out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(mismatches[0].keys()))
            w.writeheader()
            w.writerows(mismatches)
        print(f"Mismatches written to {a.out}")


if __name__ == "__main__":
    main()
