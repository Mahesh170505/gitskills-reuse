"""RQ1: how concentrated is the reuse of agent skills?

Reads the copy-count table built by src/build_copy_counts.py (one row per unique SKILL.md,
copy_count = number of distinct repositories holding it) and reports:

  - the copy-count distribution (summary statistics and a full frequency table)
  - the share of skills with exactly one copy, and the share of occurrences they hold
  - the share of occurrences held by the top 1% and top 10% of skills
  - the Gini coefficient of copy counts

An occurrence is one skill in one repository, so total occurrences = SUM(copy_count).
These are descriptive statistics, not causal estimates.

Outputs (in results/):
    rq1_concentration_<dataset>.txt   summary
    rq1_distribution_<dataset>.csv    skills and occurrences per copy count
    rq1_concentration_<dataset>.png   Lorenz curve and copy-count distribution

Usage (from the repo root):
    python src/rq1_concentration.py                    # sample
    python src/rq1_concentration.py --dataset full --input data/full/copy_counts_full.csv
"""

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TOP_FRACTIONS = (0.01, 0.10)
MAX_PLOT_POINTS = 5_000  # the Lorenz curve is thinned to this many points for plotting


def gini(values):
    """Gini coefficient: 0 = every skill copied equally, near 1 = one skill holds everything.

    G = sum_i (2i - n - 1) x_i / (n * sum x), with x sorted ascending and i = 1..n.
    """
    x = np.sort(np.asarray(values, dtype=float))
    n = len(x)
    if n == 0 or x.sum() == 0:
        raise ValueError("gini needs at least one positive value")
    i = np.arange(1, n + 1)
    return float(((2 * i - n - 1) * x).sum() / (n * x.sum()))


def top_share(values, fraction):
    """Share of the total held by the top `fraction` of items, with k = ceil(fraction * n).

    The sum of the k largest values doesn't depend on how ties at the cutoff are broken.
    Returns (share, k, smallest value inside the top k).
    """
    x = np.sort(np.asarray(values, dtype=float))[::-1]
    k = max(1, math.ceil(fraction * len(x)))
    return float(x[:k].sum() / x.sum()), k, x[k - 1]


def lorenz(values):
    """Lorenz curve points: cumulative share of skills vs cumulative share of occurrences."""
    x = np.sort(np.asarray(values, dtype=float))
    skills = np.arange(0, len(x) + 1) / len(x)
    occurrences = np.concatenate([[0.0], np.cumsum(x) / x.sum()])
    return skills, occurrences


def distribution(copy_count):
    """One row per copy-count value: how many skills have it and how many occurrences they hold."""
    d = (pd.Series(copy_count, name="copy_count").value_counts().sort_index()
         .rename("skills").reset_index())
    d["share_of_skills"] = d["skills"] / d["skills"].sum()
    d["occurrences"] = d["copy_count"] * d["skills"]
    d["share_of_occurrences"] = d["occurrences"] / d["occurrences"].sum()
    # share of skills copied into at least this many repos (the CCDF)
    d["share_of_skills_at_least"] = d["skills"][::-1].cumsum()[::-1] / d["skills"].sum()
    return d


def summarize(copy_count):
    cc = np.asarray(copy_count)
    single = cc == 1
    s = {
        "skills": len(cc),
        "occurrences": int(cc.sum()),
        "mean": float(cc.mean()),
        "median": float(np.median(cc)),
        "p90": float(np.percentile(cc, 90)),
        "p99": float(np.percentile(cc, 99)),
        "max": int(cc.max()),
        "single_skills": int(single.sum()),
        "single_share_skills": float(single.mean()),
        "single_share_occurrences": float(cc[single].sum() / cc.sum()),
        "gini": gini(cc),
    }
    for f in TOP_FRACTIONS:
        share, k, cutoff = top_share(cc, f)
        s[f"top{f:.0%}"] = (share, k, int(cutoff))
    return s


def report(s, label, in_path):
    lines = [
        f"{label} RQ1: concentration of skill reuse",
        f"{label} input: {display(in_path)}",
        f"{label} unique skills = {s['skills']:,}; occurrences (SUM copy_count, distinct repos) "
        f"= {s['occurrences']:,}",
        "",
        f"{label} copy count: mean {s['mean']:.2f}, median {s['median']:.0f}, "
        f"90th percentile {s['p90']:.0f}, 99th percentile {s['p99']:.0f}, max {s['max']:,}",
        f"{label} single-copy skills: {s['single_skills']:,} of {s['skills']:,} "
        f"= {s['single_share_skills']:.1%} of skills, holding "
        f"{s['single_share_occurrences']:.1%} of occurrences",
    ]
    for f in TOP_FRACTIONS:
        share, k, cutoff = s[f"top{f:.0%}"]
        lines.append(f"{label} top {f:.0%} of skills ({k:,} skills, copy count >= {cutoff:,}) "
                     f"hold {share:.1%} of occurrences")
    lines += [
        f"{label} Gini coefficient of copy counts: {s['gini']:.3f}",
        "",
        f"{label} Notes: an occurrence is one skill in one repository. Copy counts are lower bounds",
        f"{label}   (GitHub code search covers default branches only and misses most forks; see",
        f"{label}   docs/data_notes.md section 10). Identical files can also come from shared templates",
        f"{label}   or scaffolding tools rather than deliberate reuse (Risk 3).",
    ]
    return "\n".join(lines) + "\n"


def plot(copy_count, dist, s, label, out_path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    skills, occ = lorenz(copy_count)
    step = max(1, len(skills) // MAX_PLOT_POINTS)
    idx = np.unique(np.concatenate([np.arange(0, len(skills), step), [len(skills) - 1]]))
    ax1.plot(skills[idx], occ[idx], color="C0", lw=2, label="Observed")
    ax1.plot([0, 1], [0, 1], color="grey", ls="--", lw=1, label="Perfect equality")
    ax1.set_xlabel("Cumulative share of skills (least to most copied)")
    ax1.set_ylabel("Cumulative share of occurrences")
    ax1.set_title(f"Lorenz curve (Gini = {s['gini']:.2f})")
    ax1.set_xlim(0, 1)
    ax1.set_ylim(0, 1)
    ax1.legend(loc="upper left", frameon=False)

    ax2.loglog(dist["copy_count"], dist["share_of_skills_at_least"], "o", ms=3, color="C0")
    ax2.set_xlabel("Copy count (distinct repositories)")
    ax2.set_ylabel("Share of skills with at least this many copies")
    ax2.set_title("Copy-count distribution (log-log)")
    ax2.grid(True, which="major", alpha=0.3)

    fig.suptitle(f"RQ1: reuse concentration ({label.strip('[]')}, "
                 f"{s['skills']:,} unique skills)")
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def display(path):
    """Path relative to the repo root when possible, so output doesn't leak local folders."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", choices=["sample", "full"], default="sample")
    parser.add_argument("--input", type=Path, default=None,
                        help="default: results/copy_counts_<dataset>.csv")
    args = parser.parse_args()
    label = f"[{args.dataset}]"
    in_path = (args.input or ROOT / "results" / f"copy_counts_{args.dataset}.csv").resolve()
    out_dir = ROOT / "results"

    df = pd.read_csv(in_path, dtype={"file_sha": str}, usecols=["file_sha", "copy_count", "dataset"])
    assert (df["dataset"] == args.dataset).all(), "dataset label mismatch"
    assert df["file_sha"].is_unique, "copy-count table must have one row per file_sha"
    assert (df["copy_count"] >= 1).all(), "every copy_count must be at least 1"
    cc = df["copy_count"].to_numpy()

    s = summarize(cc)
    dist = distribution(cc)
    assert dist["skills"].sum() == s["skills"] and dist["occurrences"].sum() == s["occurrences"]

    text = report(s, label, in_path)
    print(text, end="")
    txt_path = out_dir / f"rq1_concentration_{args.dataset}.txt"
    csv_path = out_dir / f"rq1_distribution_{args.dataset}.csv"
    png_path = out_dir / f"rq1_concentration_{args.dataset}.png"
    txt_path.write_text(text)
    dist.to_csv(csv_path, index=False, float_format="%.6f")
    plot(cc, dist, s, label, png_path)
    for p in (txt_path, csv_path, png_path):
        print(f"{label} saved {display(p)}")


if __name__ == "__main__":
    main()
