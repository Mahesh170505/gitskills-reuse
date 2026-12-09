"""RQ2: which skill properties are associated with how widely a skill is reused?

Joins Mahesh's copy-count table (one row per unique SKILL.md, copy_count = distinct repos)
with the representative copy's properties from `artifacts` (dedup_primary = 1), then compares
"widely copied" (top 10% by copy_count) with "never copied" (copy_count = 1).

Properties: skill length (body_chars), description length, bundled files (sibling_count > 0).
See docs/data_notes.md sections 6 and 11: bundled files describe the representative copy only.

Usage (from the repo root):
    python src/rq2_features.py                                 # sample (SQLite)
    python src/rq2_features.py --dataset full --parquet-dir data/full \
        --copy-counts data/full/copy_counts_full.csv           # full (Parquet)
    python src/rq2_features.py --mock                          # synthetic data, for testing
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
DEFAULT_DB = ROOT / "data" / "sample" / "agent_skills_sample.db"
TOP_FRACTION = 0.10

PROPERTIES_SQL = """
SELECT file_sha, body_chars, LENGTH(description) AS description_length,
       frontmatter_valid, sibling_count, composition_truncated,
       CASE WHEN frontmatter_valid = 1 THEN 'ok'
            WHEN content LIKE '---%' THEN 'malformed'
            ELSE 'missing' END AS frontmatter_status
FROM artifacts
WHERE dedup_primary = 1
"""


def load_properties(db, parquet_dir):
    import duckdb

    con = duckdb.connect()
    if parquet_dir:
        glob = str(Path(parquet_dir) / "artifacts" / "*.parquet")
        con.execute(f"CREATE VIEW artifacts AS SELECT * FROM read_parquet('{glob}')")
    else:
        con.execute("INSTALL sqlite; LOAD sqlite")
        con.execute(f"ATTACH '{db}' AS s (TYPE sqlite, READ_ONLY); USE s")
    return con.execute(PROPERTIES_SQL).df()


def build_table(copy_counts, props):
    """Left-join on file_sha; every skill in the copy-count table must have a representative."""
    df = copy_counts[["file_sha", "copy_count"]].merge(props, on="file_sha", how="left", validate="1:1")
    assert df["frontmatter_status"].notna().all(), "skills without a representative row"
    df["has_bundled_files"] = np.where(df["sibling_count"].isna(), np.nan, df["sibling_count"] > 0)
    return df


def label_groups(df):
    """Return df with a 'group' column ('wide', 'never' or '') and the top-10% cutoff."""
    cutoff = float(df["copy_count"].quantile(1 - TOP_FRACTION))
    out = df.copy()
    out["group"] = np.where(out["copy_count"] == 1, "never", "")
    if cutoff <= 1:
        print(f"WARNING: top-10% cutoff is {cutoff:g}; 'wide' and 'never' overlap. Raise with team.")
    else:
        out.loc[out["copy_count"] >= cutoff, "group"] = "wide"
    return out, cutoff


def cliffs_delta(x, y):
    """Cliff's delta = 2U/(n1*n2) - 1, positive when x tends to be larger than y."""
    u = stats.mannwhitneyu(x, y, alternative="two-sided").statistic
    return 2 * u / (len(x) * len(y)) - 1


def compare_length(df, col):
    wide = df.loc[df["group"] == "wide", col].dropna()
    never = df.loc[df["group"] == "never", col].dropna()
    return {
        "property": col, "n_wide": len(wide), "n_never": len(never),
        "median_wide": wide.median(), "median_never": never.median(),
        "mean_wide": wide.mean(), "mean_never": never.mean(),
        "cliffs_delta": cliffs_delta(wide, never),
        "p_value": stats.mannwhitneyu(wide, never, alternative="two-sided").pvalue,
    }


def compare_bundled(df, name="has_bundled_files"):
    sub = df[df["group"].isin(["wide", "never"]) & df["has_bundled_files"].notna()]
    t = pd.crosstab(sub["group"], sub["has_bundled_files"].astype(bool)).reindex(
        index=["wide", "never"], columns=[True, False], fill_value=0)
    a, b = t.loc["wide", True], t.loc["wide", False]
    c, d = t.loc["never", True], t.loc["never", False]
    odds = ((a + 0.5) * (d + 0.5)) / ((b + 0.5) * (c + 0.5))  # +0.5 avoids zero cells
    return {
        "property": name, "n_wide": a + b, "n_never": c + d,
        "share_wide": a / (a + b), "share_never": c / (c + d),
        "odds_ratio": odds, "p_value": stats.chi2_contingency(t.values)[1],
    }


def mock_table(n=5000, seed=0):
    """Synthetic table with the real columns, so the pipeline can be tested offline."""
    rng = np.random.default_rng(seed)
    status = rng.choice(["ok", "missing", "malformed"], n, p=[0.9, 0.06, 0.04])
    desc = np.where(status == "ok", rng.lognormal(4, 0.5, n).astype(int), np.nan)
    return pd.DataFrame({
        "file_sha": [f"mock{i}" for i in range(n)],
        "copy_count": np.minimum(rng.zipf(1.8, n), 500),
        "body_chars": rng.lognormal(6, 1, n).astype(int),
        "description_length": desc,
        "frontmatter_valid": (status == "ok").astype(int),
        "sibling_count": rng.poisson(1.0, n).astype(float),
        "composition_truncated": (rng.random(n) < 0.13).astype(int),
        "frontmatter_status": status,
        "has_bundled_files": np.nan,
    }).assign(has_bundled_files=lambda d: d["sibling_count"] > 0)


def make_chart(df, label, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(7, 3.2))
    for ax, col, title in zip(axes, ["body_chars", "description_length"],
                              ["Skill length (chars)", "Description length (chars)"]):
        data = [df.loc[df["group"] == g, col].dropna().clip(lower=1) for g in ("never", "wide")]
        ax.boxplot(data, tick_labels=["never copied", "widely copied"], showfliers=False)
        ax.set_yscale("log")
        ax.set_title(title, fontsize=9)
    fig.suptitle(f"Data: {label}", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["sample", "full"], default="sample")
    ap.add_argument("--copy-counts", default=str(RESULTS / "copy_counts_sample.csv"))
    ap.add_argument("--db", default=str(DEFAULT_DB), help="sample SQLite file")
    ap.add_argument("--parquet-dir", help="full-dataset Parquet mirror (artifacts/ subfolder)")
    ap.add_argument("--mock", action="store_true", help="use synthetic data (label 'mock')")
    args = ap.parse_args()

    if args.mock:
        df, label = mock_table(), "mock"
    else:
        label = args.dataset
        cc = pd.read_csv(args.copy_counts)
        assert cc["file_sha"].notna().all() and cc["file_sha"].is_unique, "need one row per SKILL.md"
        assert (cc["copy_count"] >= 1).all(), "copy_count must be >= 1"
        df = build_table(cc, load_properties(args.db, args.parquet_dir))

    df, cutoff = label_groups(df)
    RESULTS.mkdir(exist_ok=True)
    print(f"[{label}] {len(df):,} unique skills; top-10% copy-count cutoff = {cutoff:g}")

    # Count, don't drop, skills with missing or malformed frontmatter.
    fm = df["frontmatter_status"].value_counts().rename_axis("frontmatter_status").reset_index(name="n")
    fm["share"] = fm["n"] / len(df)
    fm.insert(0, "data", label)
    fm.to_csv(RESULTS / f"rq2_frontmatter_{label}.csv", index=False)
    print(fm.to_string(index=False))

    groups = df["group"].value_counts().rename_axis("group").reset_index(name="n")
    print(groups.to_string(index=False))
    print(f"[{label}] skills with no description: {df['description_length'].isna().sum():,}; "
          f"no folder listing: {df['sibling_count'].isna().sum():,}")

    rows = [compare_length(df, "body_chars"), compare_length(df, "description_length"),
            compare_bundled(df)]
    # Sensitivity: truncated folder listings undercount bundled files.
    rows.append(compare_bundled(df[df["composition_truncated"] != 1], "has_bundled_files_excl_truncated"))
    res = pd.DataFrame(rows)
    res.insert(0, "data", label)
    res["top10_cutoff"] = cutoff
    res.to_csv(RESULTS / f"rq2_comparison_{label}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(res.to_string(index=False))

    make_chart(df, label, RESULTS / f"rq2_lengths_{label}.png")


if __name__ == "__main__":
    main()
