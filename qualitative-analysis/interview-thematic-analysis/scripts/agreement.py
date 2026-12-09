# Shared module. Canonical copy: qualitative-analysis/survey-open-end-coder/scripts/agreement.py
# Edit only that copy, then run `python3 scripts/sync_shared.py` from the repo root.
"""Inter-coder agreement between a reference coder and a second coder, code by code.

Each file has one row per unit (codes joined with ; or |), one row per unit and code, or one
0/1 column per code. Units missing from either file are left out and listed. Every unit is a
yes or no decision for every code, so 10 units and 5 codes make 50 decisions.

Reports, per code: how often each coder applied it, percent agreement, and Cohen's kappa.
Then the mean kappa across codes, Krippendorff's alpha (nominal, pooled over every decision),
misses (the reference applied a code and the other coder didn't) and misfires (the other coder
applied a code the reference didn't), and a band: strong (0.80 and up), substantial (0.60 to
0.79), moderate (0.40 to 0.59), or weak.

The first file is the reference: the person, or the first coder in a reliability check.

Usage:
  python3 agreement.py human.csv claude.csv
  python3 agreement.py analysis/coded/first.csv analysis/coded/second.csv --codebook analysis/codebook/codebook_v3.csv \\
      --out analysis/agreement/ [--text-from raw/responses.csv]

--out writes per_code.csv, disagreements.csv (one row per miss or misfire, to read code by code)
and agreement.json (the summary code_counts.py checks before it reports any counts).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_common as qa  # noqa: E402

COUNTS_GATE = 0.70   # no counts reported below this mean kappa without the researcher's written acceptance
CODE_FLOOR = 0.60    # codes under this get a tighter definition and a re-run


def band(value):
    if value is None:
        return "n/a"
    if value >= 0.80:
        return "strong"
    if value >= 0.60:
        return "substantial"
    if value >= 0.40:
        return "moderate"
    return "weak"


def cohen_kappa(a, b):
    """Kappa for two lists of 0/1 decisions. None when chance agreement is 1 (neither coder varied)."""
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    if pe >= 1.0:
        return None
    return (po - pe) / (1 - pe)


def krippendorff_nominal(pairs):
    """Alpha for two coders, nominal values, every unit coded by both (pairs of values)."""
    n = 2 * len(pairs)
    if n < 2:
        return None
    totals = {}
    disagree = 0
    for x, y in pairs:
        totals[x] = totals.get(x, 0) + 1
        totals[y] = totals.get(y, 0) + 1
        if x != y:
            disagree += 2          # o_xy and o_yx each gain 1
    expected = sum(totals[c] * totals[k] for c in totals for k in totals if c != k)
    if expected == 0:
        return None
    return 1 - (n - 1) * disagree / expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("reference", help="CSV or folder of CSVs")
    parser.add_argument("other", help="CSV or folder of CSVs")
    parser.add_argument("--id-col")
    parser.add_argument("--codes-col")
    parser.add_argument("--codebook", help="codebook CSV: compare on its codes, including ones neither coder used")
    parser.add_argument("--out", help="folder for per_code.csv, disagreements.csv and agreement.json")
    parser.add_argument("--text-from", help="table of unit texts (ID and text columns) to put in disagreements.csv")
    args = parser.parse_args(argv)

    ref_rows, oth_rows = qa.read_many(args.reference), qa.read_many(args.other)
    ref = qa.coded_sets(ref_rows, args.id_col, args.codes_col)
    oth = qa.coded_sets(oth_rows, args.id_col, args.codes_col)
    units = sorted(set(ref) & set(oth))
    if not units:
        sys.exit("The two files share no unit IDs. Check that both use the same ID column and the same units.")
    if args.codebook:
        book = qa.read_table(args.codebook)
        ccol = qa.find_column(book, ("code",), label="code column")
        codes = sorted({qa.norm_code(r[ccol]) for r in book if r.get(ccol)})
        stray = sorted({c for u in units for c in ref[u] | oth[u]} - set(codes))
    else:
        codes = sorted({c for u in units for c in ref[u] | oth[u]})
        stray = []

    rows, kappas, pairs = [], [], []
    misses = misfires = 0
    disagreements = []
    for code in codes:
        a = [int(code in ref[u]) for u in units]
        b = [int(code in oth[u]) for u in units]
        k = cohen_kappa(a, b)
        agree = 100.0 * sum(x == y for x, y in zip(a, b)) / len(units)
        miss = sum(x and not y for x, y in zip(a, b))
        misfire = sum(y and not x for x, y in zip(a, b))
        misses += miss
        misfires += misfire
        pairs.extend(zip(a, b))
        if k is not None:
            kappas.append(k)
        rows.append({"code": code, "n_ref": sum(a), "n_oth": sum(b), "agree_pct": round(agree, 1),
                     "kappa": None if k is None else round(k, 3), "misses": miss, "misfires": misfire})
        for u, x, y in zip(units, a, b):
            if x != y:
                disagreements.append({"unit_id": u, "code": code, "kind": "miss" if x else "misfire",
                                      "reference_codes": "; ".join(sorted(ref[u])), "other_codes": "; ".join(sorted(oth[u]))})

    mean = sum(kappas) / len(kappas) if kappas else None
    alpha = krippendorff_nominal(pairs)
    decisions = len(units) * len(codes)

    print(f"Segments compared: {len(units)}   Codes: {len(codes)}")
    print(f"{'code':<32} {'n_ref':>5} {'n_oth':>5} {'agree%':>7} {'kappa':>7}")
    for r in rows:
        kappa = f"{r['kappa']:>7.3f}" if r["kappa"] is not None else f"{'n/a':>7}"
        print(f"{r['code']:<32} {r['n_ref']:>5} {r['n_oth']:>5} {r['agree_pct']:>7.1f} {kappa}")
    print(f"Mean Cohen's kappa across codes: {mean:.3f}" if mean is not None else "Mean Cohen's kappa across codes: n/a")
    print(f"Krippendorff's alpha (nominal, pooled): {alpha:.3f}" if alpha is not None else
          "Krippendorff's alpha (nominal, pooled): n/a")
    print(f"Misses: {misses}   Misfires: {misfires}   Decisions: {decisions}")
    print(f"Band: {band(mean)}")

    undefined = [r["code"] for r in rows if r["kappa"] is None]
    low = [r for r in rows if r["kappa"] is not None and r["kappa"] < CODE_FLOOR]
    only_ref, only_oth = sorted(set(ref) - set(oth)), sorted(set(oth) - set(ref))
    if undefined:
        print(f"Kappa is undefined (neither coder varied) and left out of the mean for: {', '.join(undefined)}")
    if low:
        print("Codes under 0.60 (tighten the definition and re-run): " +
              ", ".join(f"{r['code']} ({r['kappa']:.3f})" for r in low))
    if mean is not None and mean < COUNTS_GATE:
        print("Counts on hold: mean kappa is under 0.70. Tighten the codebook and re-run, or record the "
              "researcher's written acceptance of a lower figure in the decisions file.")
    if only_ref or only_oth:
        print(f"Left out: {len(only_ref)} units only in {Path(args.reference).name}, "
              f"{len(only_oth)} only in {Path(args.other).name} (expected when one coder coded a sample)")
    if stray:
        print(f"Codes used but not in the codebook (left out): {', '.join(stray)}")
    if args.out and len(units) < 30:
        print(f"Note: {len(units)} units is a small sample. Use at least 30, or 10%, whichever is larger, for a reported figure.")

    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        texts = {}
        if args.text_from:
            trows = qa.read_table(args.text_from)
            idc = qa.find_column(trows, qa.ID_COLUMNS, label="ID column")
            tc = qa.find_text_column(trows)
            texts = {r[idc]: r.get(tc, "") for r in trows}
        for d in disagreements:
            d["text"] = texts.get(d["unit_id"], "")
        disagreements.sort(key=lambda d: (d["code"], d["kind"], d["unit_id"]))
        qa.write_table(out / "per_code.csv", rows, ["code", "n_ref", "n_oth", "agree_pct", "kappa", "misses", "misfires"])
        qa.write_table(out / "disagreements.csv", disagreements,
                       ["code", "kind", "unit_id", "reference_codes", "other_codes", "text"])
        summary = {"date": dt.date.today().isoformat(), "reference": str(args.reference), "other": str(args.other),
                   "units": len(units), "codes": len(codes), "decisions": decisions,
                   "mean_kappa": None if mean is None else round(mean, 3),
                   "alpha_nominal_pooled": None if alpha is None else round(alpha, 3),
                   "misses": misses, "misfires": misfires, "band": band(mean),
                   "codes_under_0_60": [r["code"] for r in low], "kappa_undefined": undefined,
                   "counts_allowed": mean is not None and mean >= COUNTS_GATE, "per_code": rows}
        (out / "agreement.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {out / 'per_code.csv'}, {out / 'disagreements.csv'} and {out / 'agreement.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
