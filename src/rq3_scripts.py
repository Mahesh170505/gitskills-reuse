"""RQ3: How often do skills bundle executable scripts, and are they reused as widely
as text-only skills?

Unit of analysis: one row per unique SKILL.md (the dataset's representative row,
dedup_primary = 1). Bundled files are only recorded for that representative, so a
skill's label describes the representative's folder (docs/data_notes.md, sections 6 and 11).

Copy counts come from the shared copy-count table (src/build_copy_counts.py), never
recomputed here:
    sample: results/copy_counts_sample.csv (committed)
    full:   data/full/copy_counts_full.csv (too big for Git; build it with build_copy_counts.py)

Usage (from the repo root):
    python src/rq3_scripts.py --label sample
    python src/rq3_scripts.py --label full --parquet-dir data/full --out results/full/rq3

The sample is read from the SQLite file with Python's built-in sqlite3. The full dataset is
read from the Hugging Face Parquet mirror with DuckDB; it needs the artifacts/ and
artifact_siblings/ folders. The SQL is the same for both.

Outputs (in --out, <label> = sample or full):
    rq3_table_<label>.csv              report table: skills, share and reuse per label
    rq3_share_copied_<label>.png       report figure: share copied to 2+ repos per label
    rq3_comparisons_<label>.csv        Mann-Whitney U, Cliff's delta, Holm-adjusted p
    rq3_summary_<label>.json           all headline numbers
    rq3_extension_counts_<label>.csv   every bundled-file extension with its count
    rq3_top30_script_skills_<label>.csv  most-copied script-bundling skills (manual coding)
    rq3_skill_labels_<label>.csv       one label per skill (large on full data)

This script only reads file names and the first two characters of each file. It never
runs any bundled file.
"""
import argparse
import json
import os
import sqlite3
import sys
import time

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LABELS = ["scripts", "docs_only", "other_no_scripts", "none"]
LABEL_NAMES = {"scripts": "Scripts", "docs_only": "Docs only",
               "other_no_scripts": "Other files", "none": "Nothing"}


# ---------------------------------------------------------------- statistics
def mann_whitney_u(a, b):
    """Two-sided Mann-Whitney U. Returns (U for group a, p-value)."""
    res = mannwhitneyu(a, b, alternative="two-sided")
    return float(res.statistic), float(res.pvalue)


def cliffs_delta(a, b):
    """Cliff's delta via U: 2U/(n1*n2) - 1. Positive means a tends to be larger."""
    u, _ = mann_whitney_u(a, b)
    return 2 * u / (len(a) * len(b)) - 1


def magnitude(d):
    """Romano et al. (2006) thresholds for |Cliff's delta|."""
    d = abs(d)
    return "negligible" if d < 0.147 else "small" if d < 0.33 else "medium" if d < 0.474 else "large"


def holm(pvalues):
    """Holm-Bonferroni adjusted p-values, in the input order."""
    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    order = np.argsort(p)
    adjusted = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p[i]))
        adjusted[i] = running
    return adjusted.tolist()


# ---------------------------------------------------------------- labels
def load_extension_map(path):
    m = pd.read_csv(path, dtype=str)
    return {r.extension: (r.category, r.kind) for r in m.itertuples()}


def classify_file(name, first_chars, ext_map):
    """Return (extension_key, category, kind) for one bundled file."""
    ext = os.path.splitext(os.path.basename(name))[1].lower()
    if not ext:  # no extension (includes dotfiles like .gitignore)
        is_shebang = isinstance(first_chars, str) and first_chars.startswith("#!")
        ext = "(shebang)" if is_shebang else "(none)"
    cat, kind = ext_map.get(ext, ("other", "unmapped"))
    return ext, cat, kind


def label_skills(n_files, n_script, n_doc):
    """Label each skill from its counts of bundled files, script files and doc files."""
    n_files, n_script, n_doc = (np.asarray(x) for x in (n_files, n_script, n_doc))
    return np.select(
        [n_script > 0, n_files == 0, n_doc == n_files],
        ["scripts", "none", "docs_only"],
        default="other_no_scripts")  # assets, config etc., possibly mixed with docs


# ---------------------------------------------------------------- data access
def connect(db_path=None, parquet_dir=None):
    """Return a function that runs one SQL query and gives back a pandas DataFrame."""
    if parquet_dir:
        import duckdb
        con = duckdb.connect()
        tmp = os.path.join(parquet_dir, "duckdb_tmp").replace(os.sep, "/")
        con.execute(f"SET temp_directory = '{tmp}'")
        for table in ("artifacts", "artifact_siblings"):
            folder = os.path.join(parquet_dir, table)
            if not os.path.isdir(folder):
                sys.exit(f"Missing {folder}: download the {table} Parquet files first.")
            files = os.path.join(folder, "*.parquet").replace(os.sep, "/")
            con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{files}')")
        return lambda sql: con.execute(sql).df()
    if not os.path.exists(db_path):
        sys.exit(f"Database not found: {db_path}")
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)  # read-only
    return lambda sql: pd.read_sql(sql, con)


def display_path(path):
    """Repo-relative path for the summary, so no machine-specific path is written."""
    rel = os.path.relpath(os.path.abspath(path), REPO)
    return (os.path.basename(path) if rel.startswith("..") else rel).replace(os.sep, "/")


# ---------------------------------------------------------------- outputs
def compare(df, a_mask, b_mask, name):
    a, b = df.loc[a_mask, "copy_count"], df.loc[b_mask, "copy_count"]
    u, p = mann_whitney_u(a, b)
    d = 2 * u / (len(a) * len(b)) - 1  # Cliff's delta from the same U
    return {"comparison": name, "n_a": len(a), "n_b": len(b),
            "median_a": float(a.median()), "median_b": float(b.median()),
            "mean_a": round(float(a.mean()), 3), "mean_b": round(float(b.mean()), 3),
            "share_copied_a": round(float((a > 1).mean()), 4),
            "share_copied_b": round(float((b > 1).mean()), 4),
            "U": u, "p_value": p, "cliffs_delta": round(d, 4), "magnitude": magnitude(d)}


def report_table(analysed):
    """One row per label: how many skills, and how widely they are reused."""
    rows = []
    n = len(analysed)
    for lab in LABELS:
        cc = analysed.loc[analysed.rq3_label == lab, "copy_count"]
        rows.append({"label": LABEL_NAMES[lab], "skills": len(cc),
                     "share_of_skills": round(len(cc) / n, 4),
                     "share_copied_2plus": round(float((cc > 1).mean()), 4),
                     "mean_copy_count": round(float(cc.mean()), 3),
                     "occurrences": int(cc.sum())})
    return pd.DataFrame(rows)


def plot_share_copied(table, label, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = table.iloc[::-1]  # first label at the top
    fig, ax = plt.subplots(figsize=(5.0, 2.4), dpi=200)
    colors = ["#E0761F" if x == "Scripts" else "#2B3A5C" for x in t.label]
    ax.barh(t.label, t.share_copied_2plus * 100, color=colors, height=0.6)
    for y, (v, n) in enumerate(zip(t.share_copied_2plus, t.skills)):
        ax.text(v * 100 + 0.3, y, f"{v * 100:.1f}%  (n = {n:,})", va="center", fontsize=8)
    ax.set_xlabel(f"Skills copied to 2+ repositories (%), {label} data", fontsize=8)
    ax.set_xlim(0, max(t.share_copied_2plus) * 100 * 1.5)
    ax.tick_params(labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, choices=["sample", "full"])
    ap.add_argument("--db", default=os.path.join(REPO, "data", "sample", "agent_skills_sample.db"),
                    help="SQLite file (sample)")
    ap.add_argument("--parquet-dir", help="Parquet mirror folder (full); used instead of --db")
    ap.add_argument("--copy-counts", help="copy-count table (default depends on --label)")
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
    out = lambda name: os.path.join(args.out, f"{name}_{args.label}")  # noqa: E731

    # 1. One row per unique SKILL.md (the representative).
    skills = query(
        """SELECT file_sha, repo_full_name, path, name, composition_fetched,
                  composition_truncated, has_scripts AS dataset_has_scripts
           FROM artifacts WHERE dedup_primary = 1""")

    # 2. Copy counts from the shared table (one row per file_sha).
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

    inv = (files.groupby(["ext", "category", "kind"]).size().rename("n_files").reset_index()
           .sort_values(["n_files", "ext"], ascending=[False, True]))
    inv.to_csv(out("rq3_extension_counts") + ".csv", index=False)

    # 4. Per-skill label.
    files["is_script"] = files.category == "script"
    files["is_doc"] = files.category == "documentation"
    per = files.groupby(["repo_full_name", "path"]).agg(
        n_files=("ext", "size"), n_script=("is_script", "sum"), n_doc=("is_doc", "sum"),
    ).reset_index()
    # First 10 script file names per skill, for the top-30 list.
    script_names = (files[files.is_script].groupby(["repo_full_name", "path"])
                    .entry_name.apply(lambda s: "; ".join(sorted(s)[:10])).rename("script_files"))
    per = per.merge(script_names, on=["repo_full_name", "path"], how="left")
    skills = skills.merge(per, on=["repo_full_name", "path"], how="left")
    for col in ["n_files", "n_script", "n_doc"]:
        skills[col] = skills[col].fillna(0).astype(int)
    skills["rq3_label"] = label_skills(skills.n_files, skills.n_script, skills.n_doc)
    skills["text_only"] = skills.rq3_label != "scripts"

    # Folder listing never fetched -> the skill can't be labelled. Report and drop.
    n_unfetched = int((skills.composition_fetched != 1).sum())
    analysed = skills[skills.composition_fetched == 1].copy()
    clean = analysed[analysed.composition_truncated == 0]

    # 5. Comparisons, plus a sensitivity run without truncated listings. Holm across all four.
    a = analysed
    comps = [
        compare(a, a.rq3_label == "scripts", a.text_only, "scripts vs text-only (all)"),
        compare(clean, clean.rq3_label == "scripts", clean.text_only,
                "scripts vs text-only (excl. truncated folders)"),
        compare(a, a.rq3_label == "scripts", a.rq3_label == "docs_only", "scripts vs docs-only"),
        compare(a, a.rq3_label == "scripts", a.rq3_label == "none", "scripts vs no bundled files"),
    ]
    for c, p_adj in zip(comps, holm([c["p_value"] for c in comps])):
        c["p_holm"] = p_adj
    pd.DataFrame(comps).to_csv(out("rq3_comparisons") + ".csv", index=False)

    # 6. Report table and figure.
    table = report_table(analysed)
    table.to_csv(out("rq3_table") + ".csv", index=False)
    plot_share_copied(table, args.label, out("rq3_share_copied") + ".png")

    # 7. Top 30 most-copied script-bundling skills, for manual coding.
    top = (analysed[analysed.rq3_label == "scripts"]
           .sort_values(["copy_count", "file_sha"], ascending=[False, True]).head(30)
           [["file_sha", "name", "copy_count", "repo_full_name", "path", "n_script",
             "composition_truncated", "script_files"]])
    top.to_csv(out("rq3_top30_script_skills") + ".csv", index=False)

    analysed[["file_sha", "copy_count", "rq3_label", "n_files", "n_script", "n_doc",
              "composition_truncated", "dataset_has_scripts"]].to_csv(
        out("rq3_skill_labels") + ".csv", index=False)

    # 8. Summary.
    counts = analysed.rq3_label.value_counts().to_dict()
    n = len(analysed)
    agree = pd.crosstab(analysed.rq3_label == "scripts", analysed.dataset_has_scripts == 1)
    unmapped = inv[inv.kind == "unmapped"]
    summary = {
        "dataset": args.label,
        "copy_counts_source": display_path(args.copy_counts),
        "input": "parquet" if args.parquet_dir else "sqlite",
        "unique_skills_total": len(skills),
        "unique_skills_unfetched_listing_dropped": n_unfetched,
        "unique_skills_analysed": n,
        "truncated_listing": int((analysed.composition_truncated == 1).sum()),
        "label_counts": {lab: int(counts.get(lab, 0)) for lab in LABELS},
        "share_bundling_scripts": round(counts.get("scripts", 0) / n, 4),
        "share_bundling_scripts_excl_truncated":
            round(float((clean.rq3_label == "scripts").mean()), 4),
        "occurrence_weighted_share_scripts":
            round(float(analysed.loc[analysed.rq3_label == "scripts", "copy_count"].sum()
                        / analysed.copy_count.sum()), 4),
        "bundled_files": int(len(files)),
        "unmapped_files": int(unmapped.n_files.sum()),
        "unmapped_share_of_files": round(float(unmapped.n_files.sum() / max(len(files), 1)), 4),
        "unmapped_extensions_top50": dict(zip(unmapped.ext.head(50), unmapped.n_files.head(50).astype(int))),
        "agreement_with_dataset_has_scripts": {
            f"ours={i} dataset={j}": int(agree.loc[i, j])
            for i in agree.index for j in agree.columns},
        "comparisons": comps,
    }
    with open(out("rq3_summary") + ".json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(json.dumps({k: v for k, v in summary.items() if k != "unmapped_extensions_top50"},
                     indent=2, default=str))
    print(f"\n[{args.label}] done in {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    main()
