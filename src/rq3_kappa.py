"""RQ3: agreement between two coders on the top-30 script-bundling skills.

Reads the coding sheet (columns coder_a, coder_b, final; see docs/rq3_coding_guide.md) and
writes Cohen's kappa, percent agreement, the confusion table and the category counts.

Usage (from the repo root):
    python src/rq3_kappa.py
    python src/rq3_kappa.py --sheet docs/rq3_top30_coding_full.csv --out results/full/rq3
"""
import argparse
import os
import sys

import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODES = ["DOC", "TEST", "DESIGN", "SKILLDEV", "CHECK", "WORKFLOW", "OTHER"]


def cohens_kappa(a, b):
    """Cohen's kappa for two equal-length lists of nominal codes."""
    a, b = list(a), list(b)
    if len(a) != len(b) or not a:
        raise ValueError("need two non-empty lists of the same length")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    labels = set(a) | set(b)
    expected = sum((a.count(c) / n) * (b.count(c) / n) for c in labels)
    if expected == 1:  # both coders used one identical code throughout
        return 1.0
    return (observed - expected) / (1 - expected)


def landis_koch(k):
    for limit, name in [(0.0, "poor"), (0.2, "slight"), (0.4, "fair"), (0.6, "moderate"),
                        (0.8, "substantial"), (1.01, "almost perfect")]:
        if k <= limit:
            return name
    return "almost perfect"


def single(df, out):
    """One coder only: no agreement statistic, categories come from coder_a."""
    if (df.coder_a == "").any():
        sys.exit(f"{int((df.coder_a == '').sum())} of {len(df)} rows lack coder_a.")
    bad = sorted(set(df.coder_a) - set(CODES))
    if bad:
        sys.exit(f"Unknown codes {bad}; allowed: {CODES}")
    counts = (df.groupby("coder_a").agg(skills=("name", "size"),
                                        occurrences=("copy_count", lambda s: s.astype(int).sum()))
              .reindex(CODES, fill_value=0).reset_index().rename(columns={"coder_a": "category"}))
    os.makedirs(out, exist_ok=True)
    counts.to_csv(os.path.join(out, "rq3_top30_categories_full.csv"), index=False)
    text = "\n".join([f"Skills coded: {len(df)}",
                      "Single coder (coder_a); no inter-rater agreement computed.",
                      "", "Categories:", counts.to_string(index=False)])
    with open(os.path.join(out, "rq3_coding_full.txt"), "w") as f:
        f.write(text + "\n")
    print(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default=os.path.join(REPO, "docs", "rq3_top30_coding_full.csv"))
    ap.add_argument("--out", default=os.path.join(REPO, "results", "full", "rq3"))
    ap.add_argument("--single-coder", action="store_true",
                    help="only coder_a is filled: skip kappa and count categories from coder_a")
    args = ap.parse_args()

    df = pd.read_csv(args.sheet, dtype=str, keep_default_na=False)
    for col in ("coder_a", "coder_b", "final"):
        df[col] = df[col].str.strip().str.upper()
    if args.single_coder:
        single(df, args.out)
        return
    missing = df[(df.coder_a == "") | (df.coder_b == "")]
    if len(missing):
        sys.exit(f"{len(missing)} of {len(df)} rows still lack coder_a or coder_b. "
                 "Fill both columns first (docs/rq3_coding_guide.md).")
    bad = sorted((set(df.coder_a) | set(df.coder_b) | set(df.final) - {""}) - set(CODES))
    if bad:
        sys.exit(f"Unknown codes {bad}; allowed: {CODES}")

    k = cohens_kappa(df.coder_a, df.coder_b)
    agree = (df.coder_a == df.coder_b).mean()
    confusion = pd.crosstab(df.coder_a, df.coder_b).reindex(index=CODES, columns=CODES, fill_value=0)
    lines = [f"Skills coded: {len(df)}",
             f"Percent agreement: {agree:.1%}",
             f"Cohen's kappa: {k:.3f} ({landis_koch(k)}, Landis and Koch)",
             f"Disagreements: {int((df.coder_a != df.coder_b).sum())}",
             "", "Confusion table (rows coder_a, columns coder_b):", confusion.to_string()]

    os.makedirs(args.out, exist_ok=True)
    if (df.final == "").any():
        lines += ["", "final is not filled for every row yet: category counts skipped."]
    else:
        counts = (df.groupby("final").agg(skills=("name", "size"),
                                         occurrences=("copy_count", lambda s: s.astype(int).sum()))
                  .reindex(CODES, fill_value=0).reset_index().rename(columns={"final": "category"}))
        counts.to_csv(os.path.join(args.out, "rq3_top30_categories_full.csv"), index=False)
        lines += ["", "Final categories:", counts.to_string(index=False)]

    text = "\n".join(lines)
    with open(os.path.join(args.out, "rq3_kappa_full.txt"), "w") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
