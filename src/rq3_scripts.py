"""RQ3: How often do skills bundle executable scripts, and are they reused as widely
as text-only skills?

Unit of analysis: one row per unique SKILL.md (the dataset's representative row,
dedup_primary = 1). Bundled files are only recorded for that representative, so a
skill's label describes the representative's folder (see "Threats" in the summary).

Copy counts come from Mahesh's table (src/build_copy_counts.py), never recomputed here:
    sample: results/copy_counts_sample.csv (committed)
    full:   data/full/copy_counts_full.csv (too big for Git; build it with build_copy_counts.py)

Usage (from the repo root):
    python src/rq3_scripts.py --label sample
    python src/rq3_scripts.py --label full --parquet-dir data/full

The sample is read from the SQLite file with Python's built-in sqlite3. The full dataset is
read from the Hugging Face Parquet mirror with DuckDB; it needs the artifacts/ and
artifact_siblings/ folders. The SQL is the same for both.

This script only reads file names and sizes. It never runs any bundled file.
"""
import argparse
import json
import os
import sqlite3
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

# ---------------------------------------------------------------- stats helpers
# Prefer Nishant's shared module; fall back to a local copy so this runs on its own.
try:
    sys.path.insert(0, HERE)
    from stats_utils import mann_whitney_u, cliffs_delta  # noqa: F401
    STATS_SOURCE = "src/stats_utils.py"
except ImportError:
    from scipy.stats import mannwhitneyu

    def mann_whitney_u(a, b):
        """Two-sided Mann-Whitney U. Returns (U for group a, p-value)."""
        res = mannwhitneyu(a, b, alternative="two-sided")
        return float(res.statistic), float(res.pvalue)

    def cliffs_delta(a, b):
        """Cliff's delta via U: 2U/(n1*n2) - 1. Positive means a tends to be larger."""
        u, _ = mann_whitney_u(a, b)
        return 2 * u / (len(a) * len(b)) - 1

    STATS_SOURCE = "local fallback (scipy)"


def magnitude(d):
    """Romano et al. (2006) thresholds for |Cliff's delta|."""
    d = abs(d)
    return "negligible" if d < 0.147 else "small" if d < 0.33 else "medium" if d < 0.474 else "large"


# ---------------------------------------------------------------- extension map
def load_extension_map(path):
    m = pd.read_csv(path, dtype=str)
    return {r.extension: (r.category, r.kind) for r in m.itertuples()}


def classify_file(name, content, ext_map):
    """Return (extension_key, category, kind) for one bundled file."""
    base = os.path.basename(name)
    stem, ext = os.path.splitext(base)
    ext = ext.lower()
    if not ext:  # no extension (includes dotfiles like .gitignore)
        if isinstance(content, str) and content.startswith("#!"):
            ext = "(shebang)"
        else:
            ext = "(none)"
    cat, kind = ext_map.get(ext, ("other", "unmapped"))
    return ext, cat, kind


# ---------------------------------------------------------------- data access
def connect(db_path=None, parquet_dir=None):
    """Return a function that runs one SQL query and gives back a pandas DataFrame."""
    if parquet_dir:
        import duckdb
        con = duckdb.connect()
        con.execute(f"SET temp_directory = '{os.path.join(parquet_dir, 'duckdb_tmp')}'")
        for table in ("artifacts", "artifact_siblings"):
            folder = os.path.join(parquet_dir, table)
            if not os.path.isdir(folder):
                sys.exit(f"Missing {folder}: download the {table} Parquet files first.")
            con.execute(f"CREATE VIEW {table} AS SELECT * FROM "
                        f"read_parquet('{os.path.join(folder, '*.parquet').replace(os.sep, '/')}')")
        return lambda sql: con.execute(sql).df()
    if not os.path.exists(db_path):
        sys.exit(f"Database not found: {db_path}")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)  # read-only
    return lambda sql: pd.read_sql(sql, con)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, choices=["sample", "full"])
    ap.add_argument("--db", default=os.path.join(REPO, "data", "sample", "agent_skills_sample.db"),
                    help="SQLite file (sample)")
    ap.add_argument("--parquet-dir", help="Parquet mirror folder (full); used instead of --db")
    ap.add_argument("--copy-counts", help="Mahesh's table (default depends on --label)")
    ap.add_argument("--ext-map", default=os.path.join(REPO, "docs", "extension_map.csv"))
    ap.add_argument("--out", default=os.path.join(REPO, "results"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.copy_counts is None:
        args.copy_counts = (os.path.join(REPO, "results", "copy_counts_sample.csv")
                            if args.label == "sample"
                            else os.path.join(REPO, "data", "full", "copy_counts_full.csv"))
    if not os.path.exists(args.copy_counts):
        sys.exit(f"Copy-count table not found: {args.copy_counts}. "
                 "Run src/build_copy_counts.py first (see docs/data_notes.md).")
    start = time.perf_counter()
    query = connect(args.db, args.parquet_dir)
    ext_map = load_extension_map(args.ext_map)

    # 1. One row per unique SKILL.md (the representative).
    skills = query(
        """SELECT file_sha, repo_full_name, path, name, composition_fetched,
                  composition_truncated, has_scripts AS dataset_has_scripts
           FROM artifacts WHERE dedup_primary = 1""")

    # 2. Copy counts from Mahesh's table (one row per file_sha).
    cc = pd.read_csv(args.copy_counts, usecols=["file_sha", "copy_count"])
    skills = skills.merge(cc, on="file_sha", how="left", validate="one_to_one")
    assert skills.copy_count.notna().all() and (skills.copy_count >= 1).all(), \
        "copy-count table doesn't cover every skill: is it from the same dataset?"

    # 3. Classify every bundled file (files only; directories are skipped).
    # Only the first 2 characters of each file are read, to spot a "#!" line.
    files = query(
        """SELECT repo_full_name, artifact_path AS path, entry_name,
                  substr(content, 1, 2) AS first_chars
           FROM artifact_siblings WHERE entry_type = 'file'""")
    cls = [classify_file(n, c, ext_map) for n, c in zip(files.entry_name, files.first_chars)]
    files["ext"], files["category"], files["kind"] = zip(*cls) if cls else ([], [], [])
    files = files.drop(columns="first_chars")

    # Extension inventory (task: list every bundled file extension with its count).
    inv = (files.groupby(["ext", "category", "kind"]).size().rename("n_files").reset_index()
           .sort_values("n_files", ascending=False))
    inv.to_csv(os.path.join(args.out, f"rq3_extension_counts_{args.label}.csv"), index=False)

    # 4. Per-skill label.
    per = files.groupby(["repo_full_name", "path"]).agg(
        n_files=("ext", "size"),
        n_script=("category", lambda s: (s == "script").sum()),
        n_doc=("category", lambda s: (s == "documentation").sum()),
    ).reset_index()
    # First 10 script file names per skill, for the top-30 list.
    script_names = (files[files.category == "script"].groupby(["repo_full_name", "path"])
                    .entry_name.apply(lambda s: "; ".join(sorted(s)[:10])).rename("script_files"))
    per = per.merge(
        script_names, on=["repo_full_name", "path"], how="left")
    skills = skills.merge(per, on=["repo_full_name", "path"], how="left")
    for col in ["n_files", "n_script", "n_doc"]:
        skills[col] = skills[col].fillna(0).astype(int)

    def label(r):
        if r.n_script > 0:
            return "scripts"
        if r.n_doc > 0 and r.n_doc == r.n_files:
            return "docs_only"
        if r.n_files == 0:
            return "none"
        return "other_no_scripts"  # e.g. assets/config, maybe mixed with docs
    skills["rq3_label"] = skills.apply(label, axis=1)
    skills["text_only"] = skills.rq3_label != "scripts"

    # Folder listing never fetched -> we cannot label it. Report and drop.
    n_unfetched = int((skills.composition_fetched != 1).sum())
    analysed = skills[skills.composition_fetched == 1].copy()

    # 5. Comparisons: scripts vs text-only, plus a sensitivity run without truncated folders.
    def compare(df, a_mask, b_mask, name):
        a, b = df.loc[a_mask, "copy_count"], df.loc[b_mask, "copy_count"]
        u, p = mann_whitney_u(a, b)
        d = cliffs_delta(a, b)
        return {"comparison": name, "n_a": len(a), "n_b": len(b),
                "median_a": float(a.median()), "median_b": float(b.median()),
                "mean_a": round(float(a.mean()), 3), "mean_b": round(float(b.mean()), 3),
                "share_copied_a": round(float((a > 1).mean()), 4),
                "share_copied_b": round(float((b > 1).mean()), 4),
                "U": u, "p_value": p, "cliffs_delta": round(d, 4),
                "magnitude": magnitude(d)}

    full = analysed
    clean = analysed[analysed.composition_truncated == 0]
    comps = [
        compare(full, full.rq3_label == "scripts", full.text_only, "scripts vs text-only (all)"),
        compare(clean, clean.rq3_label == "scripts", clean.text_only,
                "scripts vs text-only (excl. truncated folders)"),
        compare(full, full.rq3_label == "scripts", full.rq3_label == "docs_only",
                "scripts vs docs-only"),
        compare(full, full.rq3_label == "scripts", full.rq3_label == "none",
                "scripts vs no bundled files"),
    ]
    comps_df = pd.DataFrame(comps)
    comps_df.to_csv(os.path.join(args.out, f"rq3_comparisons_{args.label}.csv"), index=False)

    # 6. Top 30 most-copied script-bundling skills (for manual categorisation later).
    top = (analysed[analysed.rq3_label == "scripts"]
           .sort_values(["copy_count", "file_sha"], ascending=[False, True]).head(30)
           [["file_sha", "name", "copy_count", "repo_full_name", "path", "n_script",
             "composition_truncated", "script_files"]])
    top.to_csv(os.path.join(args.out, f"rq3_top30_script_skills_{args.label}.csv"), index=False)

    analysed[["file_sha", "copy_count", "rq3_label", "n_files", "n_script", "n_doc",
              "composition_truncated", "dataset_has_scripts"]].to_csv(
        os.path.join(args.out, f"rq3_skill_labels_{args.label}.csv"), index=False)

    # 7. Summary.
    counts = analysed.rq3_label.value_counts().to_dict()
    n = len(analysed)
    agree = pd.crosstab(analysed.rq3_label == "scripts", analysed.dataset_has_scripts == 1)
    summary = {
        "dataset": args.label,
        "copy_counts_source": os.path.relpath(args.copy_counts, REPO).replace(os.sep, "/"),
        "input": "parquet" if args.parquet_dir else "sqlite",
        "run_seconds": round(time.perf_counter() - start, 1),
        "stats_source": STATS_SOURCE,
        "unique_skills_total": len(skills),
        "unique_skills_unfetched_listing_dropped": n_unfetched,
        "unique_skills_analysed": n,
        "truncated_listing": int((analysed.composition_truncated == 1).sum()),
        "label_counts": counts,
        "share_bundling_scripts": round(counts.get("scripts", 0) / n, 4),
        "share_bundling_scripts_excl_truncated":
            round(float((clean.rq3_label == "scripts").mean()), 4),
        "occurrence_weighted_share_scripts":
            round(float(analysed.loc[analysed.rq3_label == "scripts", "copy_count"].sum()
                        / analysed.copy_count.sum()), 4),
        "unmapped_extensions": inv.loc[inv.kind == "unmapped", "ext"].tolist(),
        "agreement_with_dataset_has_scripts": {
            f"ours={i} dataset={j}": int(agree.loc[i, j])
            for i in agree.index for j in agree.columns},
        "comparisons": comps,
    }
    with open(os.path.join(args.out, f"rq3_summary_{args.label}.json"), "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "unmapped_extensions"},
                     indent=2, default=str))


if __name__ == "__main__":
    main()
