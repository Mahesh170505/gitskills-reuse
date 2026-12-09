"""RQ1 audit: are the most-copied skills deliberate reuse, and does RQ1 hold without bulk copies?

Risk 3 of our plan: a high copy count doesn't always mean many people chose to reuse a skill.
Copies can come from mirror/registry repos that collect thousands of skills, from published
skill packs installed as a whole, or from project templates that add a skill automatically.

What the script does:
  1. Labeling sheet for the top 50 skills by copy count, with signals that help judge each one
     (owners per copy, size of the repos holding it, how many holders are bulk repos, the most
     common folder it sits in, example repos). Labels are typed into docs/rq1_audit_labels.csv,
     which is created with empty labels on the first run and never overwritten.
  2. Bulk repos: the repos holding the most distinct skills (mirrors, registries, marketplaces).
  3. Bundles: groups of skills (copy count >= 10) found in exactly the same set of repos, i.e.
     copied together as one collection.
  4. Sensitivity: RQ1 metrics recomputed without bulk repos, without one bulk repo that skews the
     sample, and with skills labeled 'template' collapsed to a single copy.

Labels (one per top-50 skill, in the `label` column):
    reuse     copied by many independent owners into ordinary projects
    pack      copied as part of a published skill collection (still deliberate, reported apart)
    template  arrives automatically from a project generator or tool, not chosen by the owner
    unclear   can't tell
Unlabeled skills count as reuse. Only 'template' changes the numbers (copy count set to 1).

Every scenario keeps all skills and floors each copy count at 1: removing copies never removes a
skill, it only removes reuse. An occurrence is one skill in one repository.

Inputs (git-ignored, from the data team):
    data/full/copy_counts_full.csv.gz        one row per skill
    data/full/skill_repo_pairs_full.csv.gz   one row per file: file_sha, repo_full_name, path

Outputs (in results/):
    rq1_audit_top50_full.csv         labeling sheet with signals
    rq1_audit_bulk_repos_full.csv    repos with the most distinct skills
    rq1_audit_bundles_full.csv       skills copied together into identical repo sets
    rq1_audit_sensitivity_full.csv   RQ1 metrics per scenario
    rq1_audit_full.txt               summary
    rq1_audit_lorenz_full.png        Lorenz curves with and without bulk repos

Usage (from the repo root):
    python src/rq1_audit.py
"""

import argparse
import sys
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rq1_concentration import (ROOT, MAX_PLOT_POINTS, TOP_FRACTIONS, display,  # noqa: E402
                               lorenz, summarize)

TOP_N = 50
BULK_THRESHOLDS = (100, 1000)   # a repo holding at least this many distinct skills is "bulk"
SKEW_REPO = "MikeCheng1208/BattleTree"  # over-represented in the sample (results sheet, flag 4)
BUNDLE_MIN_COPIES = 10
BUNDLE_MIN_SKILLS = 5
LABELS = ("reuse", "pack", "template", "unclear")
CSV_OPTS = "header = true, quote = '\"', escape = '\"'"  # paths can contain commas


def max_gini(n, total):
    """Highest Gini possible when n skills share `total` occurrences and each has at least 1.

    Reached when n - 1 skills have one copy and one skill has the rest.
    """
    return (n - 1) * (total - n) / (n * total)


def load(con, counts_path, pairs_path):
    """Tables: c (one row per skill), p (distinct skill-repo pairs), r (distinct skills per repo)."""
    con.execute(f"""CREATE TABLE c AS SELECT file_sha, copy_count, owner_count, name
                    FROM read_csv('{counts_path}', {CSV_OPTS})""")
    con.execute(f"""CREATE TABLE p AS SELECT DISTINCT file_sha, repo_full_name
                    FROM read_csv('{pairs_path}', {CSV_OPTS})""")
    build_repo_sizes(con)


def build_repo_sizes(con):
    con.execute("CREATE TABLE r AS SELECT repo_full_name, COUNT(*) AS skills FROM p GROUP BY 1")


def check_inputs(con):
    """The pairs file must reproduce every copy count exactly."""
    n_skills, mismatched = con.execute("""
        WITH k AS (SELECT file_sha, COUNT(*) AS n FROM p GROUP BY 1)
        SELECT COUNT(*), SUM(CASE WHEN k.n IS DISTINCT FROM c.copy_count THEN 1 ELSE 0 END)
        FROM c FULL JOIN k USING (file_sha)""").fetchone()
    if mismatched:
        sys.exit(f"pairs file disagrees with copy counts for {mismatched:,} of {n_skills:,} skills")
    return n_skills


def scenario_counts(con, exclude_repos_sql=None, collapse_shas=()):
    """Copy count per skill after dropping some repos and collapsing some skills to one copy.

    exclude_repos_sql: a SELECT returning repo_full_name values to drop, or None.
    Every skill is kept, with its copy count floored at 1. Ordered by file_sha.
    """
    where = f"WHERE repo_full_name NOT IN ({exclude_repos_sql})" if exclude_repos_sql else ""
    df = con.execute(f"""
        WITH k AS (SELECT file_sha, COUNT(*) AS n FROM p {where} GROUP BY 1)
        SELECT c.file_sha, GREATEST(1, COALESCE(k.n, 0)) AS cc
        FROM c LEFT JOIN k USING (file_sha) ORDER BY c.file_sha""").df()
    if len(collapse_shas):
        df.loc[df["file_sha"].isin(set(collapse_shas)), "cc"] = 1
    return df["cc"].to_numpy()


def metrics_row(name, cc):
    s = summarize(cc)
    row = {
        "scenario": name,
        "skills": s["skills"],
        "occurrences": s["occurrences"],
        "max_copy_count": s["max"],
        "single_share_skills": s["single_share_skills"],
        "single_share_occurrences": s["single_share_occurrences"],
    }
    for f in TOP_FRACTIONS:
        row[f"top{f:.0%}_share"] = s[f"top{f:.0%}"][0]
    mg = max_gini(s["skills"], s["occurrences"])
    row.update(gini=s["gini"], max_gini=mg, gini_of_max=s["gini"] / mg if mg else float("nan"))
    return row


def plot_lorenz(curves, out_path):
    """Lorenz curves for several scenarios on one chart: (label, copy counts) pairs."""
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    styles = [("C0", "-"), ("C1", "--"), ("C2", ":")]
    for (label, cc), (color, ls) in zip(curves, styles):
        skills, occ = lorenz(cc)
        step = max(1, len(skills) // MAX_PLOT_POINTS)
        idx = np.unique(np.concatenate([np.arange(0, len(skills), step), [len(skills) - 1]]))
        s = summarize(cc)
        ax.plot(skills[idx], occ[idx], color=color, ls=ls, lw=2,
                label=f"{label} (Gini {s['gini']:.2f}, top 1% {s['top1%'][0]:.0%})")
    ax.plot([0, 1], [0, 1], color="grey", ls="-", lw=0.8, label="Perfect equality")
    ax.set_xlabel("Cumulative share of skills (least to most copied)")
    ax.set_ylabel("Cumulative share of occurrences")
    ax.set_title("RQ1: concentration with and without bulk repos (full)")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)


def top_sheet(con, pairs_path, bulk):
    """Top-N skills with signals for labeling."""
    con.execute(f"""CREATE TABLE top AS
        SELECT ROW_NUMBER() OVER (ORDER BY copy_count DESC, file_sha) AS rank, *
        FROM c ORDER BY copy_count DESC, file_sha LIMIT {TOP_N}""")
    sheet = con.execute(f"""
        SELECT t.rank, t.file_sha, t.name, t.copy_count, t.owner_count,
               ROUND(t.owner_count / t.copy_count, 3) AS owners_per_copy,
               MEDIAN(r.skills) AS median_holder_skills,
               SUM(CASE WHEN r.skills >= {bulk} THEN 1 ELSE 0 END) AS bulk_holders,
               ROUND(AVG(CASE WHEN r.skills >= {bulk} THEN 1.0 ELSE 0.0 END), 3) AS bulk_holder_share,
               string_agg(p.repo_full_name, ' ; ' ORDER BY r.skills, p.repo_full_name)
                   FILTER (WHERE r.skills < {bulk}) AS small_holders
        FROM top t JOIN p USING (file_sha) JOIN r USING (repo_full_name)
        GROUP BY ALL ORDER BY t.rank""").df()
    sheet["example_small_holders"] = (sheet.pop("small_holders").fillna("")
                                      .str.split(" ; ").str[:3].str.join(" ; "))
    sheet["same_name_in_top"] = sheet.groupby(sheet["name"].fillna(""))["rank"].transform("size")

    # most common parent folder, e.g. ".claude/skills" in ".claude/skills/pdf/SKILL.md"
    dirs = con.execute(f"""
        WITH f AS (
            SELECT file_sha,
                   COALESCE(NULLIF(regexp_extract(path, '((?:[^/]+/)?[^/]+)/[^/]+/SKILL\\.md$', 1), ''),
                            '(top level)') AS dir
            FROM read_csv('{pairs_path}', {CSV_OPTS})
            WHERE file_sha IN (SELECT file_sha FROM top)),
        d AS (SELECT file_sha, dir, COUNT(*) AS n FROM f GROUP BY file_sha, dir)
        SELECT file_sha, first(dir ORDER BY n DESC, dir) AS common_dir,  -- ties: alphabetical
               ROUND(MAX(n) / SUM(n), 3) AS common_dir_share
        FROM d GROUP BY file_sha""").df()
    sheet = sheet.merge(dirs, on="file_sha", how="left")
    return sheet


def read_or_create_labels(sheet, labels_path):
    """docs/rq1_audit_labels.csv holds the human labels; created blank, never overwritten."""
    if not labels_path.exists():
        blank = sheet[["rank", "file_sha", "name", "copy_count"]].assign(label="", note="")
        labels_path.parent.mkdir(parents=True, exist_ok=True)
        blank.to_csv(labels_path, index=False)
        return blank, True
    labels = pd.read_csv(labels_path, dtype={"file_sha": str, "label": str, "note": str}).fillna("")
    labels["label"] = labels["label"].str.strip().str.lower()
    bad = labels.loc[~labels["label"].isin(LABELS + ("",)), "label"].unique()
    if len(bad):
        sys.exit(f"unknown labels in {display(labels_path)}: {list(bad)}; use one of {LABELS}")
    missing = set(sheet["file_sha"]) - set(labels["file_sha"])
    if missing:
        sys.exit(f"{display(labels_path)} is missing {len(missing)} of the top {TOP_N} skills")
    return labels, False


def bulk_repos(con, limit=100):
    return con.execute(f"""
        SELECT r.repo_full_name, r.skills,
               ROUND(r.skills / (SELECT COUNT(*) FROM p), 5) AS share_of_occurrences,
               (SELECT COUNT(*) FROM top t JOIN p USING (file_sha)
                WHERE p.repo_full_name = r.repo_full_name) AS top_skills_held
        FROM r ORDER BY r.skills DESC, r.repo_full_name LIMIT {limit}""").df()


def bundles(con):
    """Skills whose sets of holding repos are identical, i.e. copied together as one collection."""
    con.execute(f"""CREATE TABLE sig AS
        SELECT p.file_sha, md5(string_agg(p.repo_full_name, '|' ORDER BY p.repo_full_name)) AS sig
        FROM p JOIN c USING (file_sha) WHERE c.copy_count >= {BUNDLE_MIN_COPIES} GROUP BY 1""")
    return con.execute(f"""
        WITH b AS (
            SELECT sig, COUNT(*) AS skills, ANY_VALUE(c.copy_count) AS copy_count,
                   string_agg(COALESCE(c.name, '(no name)'), ' ; ' ORDER BY c.name) AS names,
                   ANY_VALUE(sig.file_sha) AS one_sha
            FROM sig JOIN c USING (file_sha) GROUP BY sig
            HAVING COUNT(*) >= {BUNDLE_MIN_SKILLS})
        SELECT b.skills, b.copy_count, b.names,
               (SELECT string_agg(repo_full_name, ' ; ' ORDER BY repo_full_name)
                FROM (SELECT repo_full_name FROM p WHERE p.file_sha = b.one_sha
                      ORDER BY repo_full_name LIMIT 5)) AS example_repos
        FROM b ORDER BY b.skills DESC, b.copy_count DESC, b.names, b.sig""").df()


def report(sens, sheet, labels, created, bulk_df, bund, con):
    lab = labels.set_index("file_sha")["label"].replace("", "unlabeled")
    counts = lab.value_counts()
    bulk = BULK_THRESHOLDS[0]
    top_copies = int(sheet["copy_count"].sum())
    top_bulk = int(sheet["bulk_holders"].sum())
    lines = ["[full] RQ1 audit: is high copy count deliberate reuse?", ""]
    lines.append(f"[full] TOP {TOP_N} SKILLS ({top_copies:,} occurrences, "
                 f"{top_copies / sens.loc[0, 'occurrences']:.1%} of all)")
    lines.append(f"[full]   labels: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if created:
        lines.append(f"[full]   labels file created with empty labels: fill in docs/rq1_audit_labels.csv")
    lines.append(f"[full]   {top_bulk:,} of their {top_copies:,} copies ({top_bulk / top_copies:.1%}) "
                 f"sit in bulk repos (>= {bulk} skills)")
    lines.append(f"[full]   median owners per copy {sheet['owners_per_copy'].median():.2f} "
                 f"(1.00 = every copy has a different owner)")
    lines.append("")
    for t in BULK_THRESHOLDS:
        n, occ = con.execute(f"SELECT COUNT(*), SUM(skills) FROM r WHERE skills >= {t}").fetchone()
        total_repos = con.execute("SELECT COUNT(*) FROM r").fetchone()[0]
        lines.append(f"[full] BULK REPOS >= {t:,} skills: {n:,} of {total_repos:,} repos "
                     f"({n / total_repos:.1%}) hold {occ:,} occurrences "
                     f"({occ / sens.loc[0, 'occurrences']:.1%})")
    lines.append("[full]   largest: " + "; ".join(
        f"{r.repo_full_name} ({r.skills:,})" for r in bulk_df.head(5).itertuples()))
    lines.append("")
    lines.append(f"[full] BUNDLES (>= {BUNDLE_MIN_SKILLS} skills with copy count >= {BUNDLE_MIN_COPIES} "
                 f"in an identical repo set): {len(bund):,} bundles, {int(bund['skills'].sum()):,} skills")
    for b in bund.head(5).itertuples():
        first = b.names.split(" ; ")[:3]
        lines.append(f"[full]   {b.skills} skills x {b.copy_count} repos, e.g. {', '.join(first)}")
    lines += ["", "[full] SENSITIVITY (every skill kept, copy counts floored at 1)"]
    hdr = f"{'scenario':42} {'1-copy':>7} {'occ.':>6} {'top1%':>6} {'top10%':>7} {'Gini':>6} {'of max':>7} {'max cc':>7}"
    lines.append("[full] " + hdr)
    for r in sens.to_dict("records"):
        lines.append(f"[full] {r['scenario']:42} {r['single_share_skills']:7.1%} "
                     f"{r['single_share_occurrences']:6.1%} {r['top1%_share']:6.1%} "
                     f"{r['top10%_share']:7.1%} {r['gini']:6.3f} {r['gini_of_max']:7.0%} "
                     f"{r['max_copy_count']:7,}")
    lines += [
        "",
        "[full] Columns: 1-copy = share of skills never copied; occ. = their share of occurrences;",
        "[full]   top1%/top10% = share of occurrences held by the most-copied skills;",
        "[full]   of max = Gini as a share of the highest Gini possible with a floor of 1 copy.",
        "[full] Descriptive only. Bulk thresholds are a judgement call; both are reported.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--counts", type=Path, default=ROOT / "data/full/copy_counts_full.csv.gz")
    parser.add_argument("--pairs", type=Path, default=ROOT / "data/full/skill_repo_pairs_full.csv.gz")
    parser.add_argument("--labels", type=Path, default=ROOT / "docs/rq1_audit_labels.csv")
    args = parser.parse_args()
    for path in (args.counts, args.pairs):
        if not path.exists():
            sys.exit(f"missing input: {display(path)}")
    out = ROOT / "results"

    con = duckdb.connect()
    load(con, args.counts.resolve(), args.pairs.resolve())
    check_inputs(con)

    sheet = top_sheet(con, args.pairs.resolve(), BULK_THRESHOLDS[0])
    labels, created = read_or_create_labels(sheet, args.labels.resolve())
    sheet = sheet.merge(labels[["file_sha", "label", "note"]], on="file_sha", how="left")
    templates = sheet.loc[sheet["label"] == "template", "file_sha"].tolist()

    base = scenario_counts(con)
    expected = con.execute("SELECT copy_count FROM c ORDER BY file_sha").df()["copy_count"].to_numpy()
    assert np.array_equal(base, expected), "baseline must equal the copy-count table"

    scenarios = [("all copies (baseline)", base)]
    for t in BULK_THRESHOLDS:
        scenarios.append((f"without repos holding >= {t:,} skills",
                          scenario_counts(con, f"SELECT repo_full_name FROM r WHERE skills >= {t}")))
    scenarios.append((f"without {SKEW_REPO}",
                      scenario_counts(con, f"SELECT '{SKEW_REPO}'")))
    scenarios.append((f"top-{TOP_N} templates collapsed ({len(templates)})",
                      scenario_counts(con, collapse_shas=templates)))
    scenarios.append((f"no repos >= {BULK_THRESHOLDS[0]} + templates collapsed",
                      scenario_counts(con, f"SELECT repo_full_name FROM r WHERE skills >= {BULK_THRESHOLDS[0]}",
                                      templates)))
    sens = pd.DataFrame([metrics_row(name, cc) for name, cc in scenarios])

    bulk_df = bulk_repos(con)
    bund = bundles(con)

    text = report(sens, sheet, labels, created, bulk_df, bund, con)
    print(text, end="")
    files = {
        out / "rq1_audit_top50_full.csv": sheet,
        out / "rq1_audit_bulk_repos_full.csv": bulk_df,
        out / "rq1_audit_bundles_full.csv": bund,
        out / "rq1_audit_sensitivity_full.csv": sens,
    }
    for path, df in files.items():
        df.to_csv(path, index=False, float_format="%.6f")
    (out / "rq1_audit_full.txt").write_text(text)
    png = out / "rq1_audit_lorenz_full.png"
    plot_lorenz([("All repos", scenarios[0][1]),
                 (f"Without repos >= {BULK_THRESHOLDS[1]:,} skills", scenarios[2][1]),
                 (f"Without repos >= {BULK_THRESHOLDS[0]:,} skills", scenarios[1][1])], png)
    for path in [*files, out / "rq1_audit_full.txt", png]:
        print(f"[full] saved {display(path)}")
    if created:
        print(f"[full] created {display(args.labels)}: fill in the label column, then rerun")


if __name__ == "__main__":
    main()
