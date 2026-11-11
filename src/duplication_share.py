"""Task 8: share of duplicated SKILL.md files, compared with the plan's "about half".

Reads the copy-count table built by src/build_copy_counts.py and reports three measures,
each with a 95% confidence interval:

  (a) preprint definition: 1 - distinct contents / raw (repo, path) rows
  (b) share of occurrences (distinct hash + repo) that belong to skills with copy_count > 1
  (c) share of unique skills with copy_count > 1

CI for (c): Wilson score interval (binomial). CIs for (a) and (b): percentile bootstrap,
resampling skills (rows of the table) with replacement. Skills are the sampling unit,
because the sample is a random-like draw of skills with all of their copies.

Usage (from the repo root):
    python src/duplication_share.py                    # sample
    python src/duplication_share.py --dataset full
"""

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PLAN_FIGURE = 0.50       # the plan's "about half"
PREPRINT_FIGURE = 0.505  # preprint / dataset README: 50.5% of files are copies (full data)
SEED = 520
Z = 1.959964             # 95% two-sided


def wilson(k, n, z=Z):
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def measures(copy_count, row_count):
    n_skills = len(copy_count)
    dup = copy_count > 1
    a = 1 - n_skills / row_count.sum()
    b = copy_count[dup].sum() / copy_count.sum()
    c = dup.mean()
    return a, b, c


def bootstrap(copy_count, row_count, reps, seed):
    rng = np.random.default_rng(seed)
    n = len(copy_count)
    a_s = np.empty(reps)
    b_s = np.empty(reps)
    for i in range(reps):
        idx = rng.integers(0, n, n)
        cc, rc = copy_count[idx], row_count[idx]
        a_s[i] = 1 - n / rc.sum()
        b_s[i] = cc[cc > 1].sum() / cc.sum()
    return np.percentile(a_s, [2.5, 97.5]), np.percentile(b_s, [2.5, 97.5])


def compare(lo, hi, ref):
    if lo <= ref <= hi:
        return f"consistent with {ref:.1%} (inside CI)"
    return f"{'above' if lo > ref else 'below'} {ref:.1%} (CI excludes it)"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", choices=["sample", "full"], default="sample")
    parser.add_argument("--input", type=Path, default=None,
                        help="default: results/copy_counts_<dataset>.csv")
    parser.add_argument("--reps", type=int, default=10_000)
    args = parser.parse_args()
    label = f"[{args.dataset}]"
    in_path = (args.input or ROOT / "results" / f"copy_counts_{args.dataset}.csv").resolve()
    out_path = ROOT / "results" / f"duplication_share_{args.dataset}.txt"

    df = pd.read_csv(in_path, dtype={"file_sha": str})
    assert (df["dataset"] == args.dataset).all(), "dataset label mismatch"
    cc = df["copy_count"].to_numpy()
    rc = df["row_count"].to_numpy()
    n_skills, n_rows, n_occ = len(df), int(rc.sum()), int(cc.sum())
    n_dup = int((cc > 1).sum())
    a, b, c = measures(cc, rc)
    (a_lo, a_hi), (b_lo, b_hi) = bootstrap(cc, rc, args.reps, SEED)
    c_lo, c_hi = wilson(n_dup, n_skills)

    lines = [
        f"{label} Task 8: duplication share vs the plan's 'about half'",
        f"{label} input: {in_path.relative_to(ROOT)}",
        f"{label} unique skills = {n_skills:,}; raw (repo, path) rows = {n_rows:,}; "
        f"occurrences (distinct hash+repo) = {n_occ:,}; skills with copy_count > 1 = {n_dup:,}",
        f"{label} 95% CIs: (a),(b) percentile bootstrap over skills, {args.reps:,} reps, "
        f"seed {SEED}; (c) Wilson binomial",
        "",
        f"{'measure':65} {'value':>7}  {'95% CI':>17}  vs 'about half' (50%)",
    ]
    rows = [
        ("(a) preprint def.: 1 - distinct contents / rows", a, a_lo, a_hi,
         f"{a_rows_detail(n_skills, n_rows)}"),
        ("(b) share of occurrences in skills with copy_count > 1", b, b_lo, b_hi,
         f"{n_occ - int(cc[cc == 1].sum()):,} / {n_occ:,}"),
        ("(c) share of unique skills with copy_count > 1", c, c_lo, c_hi,
         f"{n_dup:,} / {n_skills:,}"),
    ]
    for name, val, lo, hi, detail in rows:
        lines.append(f"{label} {name:56} {val:7.1%}  [{lo:6.1%}, {hi:6.1%}]  "
                     f"{compare(lo, hi, PLAN_FIGURE)}   ({detail})")
    lines += [
        "",
        f"{label} (a) vs the preprint's full-data figure ({PREPRINT_FIGURE:.1%}): "
        f"{compare(a_lo, a_hi, PREPRINT_FIGURE)}",
        f"{label} Notes: (a) counts raw (repo, path) rows and treats every row beyond the first "
        "of each content as a copy;",
        f"{label}   (b) counts each repo once per skill and includes the first copy of every "
        "duplicated skill;",
        f"{label}   (c) weights every unique skill equally. These are descriptive shares, "
        "not causal estimates.",
        f"{label} Caution: if the sample CI for (a) excludes the full-data figure, either the bootstrap "
        "understates",
        f"{label}   uncertainty (a few heavily copied skills dominate (a) and (b)) or the sample differs "
        "from the full data;",
        f"{label}   compare against the full-data run before reporting (a)/(b) as population values.",
    ]
    text = "\n".join(lines) + "\n"
    print(text, end="")
    out_path.write_text(text)
    print(f"{label} saved to {out_path.relative_to(ROOT)}")


def a_rows_detail(n_skills, n_rows):
    return f"1 - {n_skills:,} / {n_rows:,}"


if __name__ == "__main__":
    main()
