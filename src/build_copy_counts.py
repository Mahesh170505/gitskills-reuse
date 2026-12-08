"""Build the copy-count table: one row per unique SKILL.md (file_sha).

copy_count = number of DISTINCT repositories holding an identical SKILL.md.
row_count  = number of raw (repo, path) rows, which is at least copy_count.
Columns rep_* and the skill properties come from the representative copy
(dedup_primary = 1) only. See docs/data_notes.md, sections 6 and 11.

After writing the CSV the script validates it (Task 7): no null hashes, every count at
least 1, totals match the raw data, and 3 hashes are re-counted from their raw rows.

Input is either the SQLite database (opened read-only through DuckDB's sqlite extension)
or a directory of the Hugging Face Parquet mirror, with one subfolder per table
(artifacts/, repos/). The SQL is the same for both.

Usage (from the repo root):
    python src/build_copy_counts.py                      # sample (SQLite)
    python src/build_copy_counts.py --dataset full --parquet-dir data/full \
        --out data/full/copy_counts_full.csv             # full (Parquet)

Add --validate-only to check an existing CSV without rebuilding it. The saved logs are
results/validation_log_sample.txt and results/validation_log_full.txt.
"""

import argparse
import resource
import sys
import time
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "sample" / "agent_skills_sample.db"

COLUMNS = {
    "file_sha": "VARCHAR",
    "copy_count": "BIGINT",
    "row_count": "BIGINT",
    "owner_count": "BIGINT",
    "rep_repo": "VARCHAR",
    "rep_path": "VARCHAR",
    "name": "VARCHAR",
    "location_class": "VARCHAR",
    "frontmatter_valid": "BIGINT",
    "has_scripts": "BIGINT",
    "has_references": "BIGINT",
    "sibling_count": "BIGINT",
    "composition_truncated": "BIGINT",
    "dataset": "VARCHAR",
}

BUILD_SQL = """
WITH counts AS (
    SELECT file_sha,
           COUNT(DISTINCT repo_full_name)                     AS copy_count,
           COUNT(*)                                           AS row_count,
           COUNT(DISTINCT split_part(repo_full_name, '/', 1)) AS owner_count
    FROM artifacts
    GROUP BY file_sha
)
SELECT c.file_sha, c.copy_count, c.row_count, c.owner_count,
       p.repo_full_name AS rep_repo, p.path AS rep_path,
       p.name, p.location_class, p.frontmatter_valid,
       p.has_scripts, p.has_references, p.sibling_count, p.composition_truncated,
       ? AS dataset
FROM counts c
LEFT JOIN artifacts p ON p.file_sha = c.file_sha AND p.dedup_primary = 1
ORDER BY c.copy_count DESC, c.file_sha
"""


def connect(db_path=None, parquet_dir=None):
    con = duckdb.connect()
    if parquet_dir is not None:
        # spill to the (git-ignored) data folder, not the current directory
        tmp = parquet_dir / "duckdb_tmp"
        con.execute(f"SET temp_directory = '{tmp}'")
        for table in ("artifacts", "repos"):
            files = parquet_dir / table / "*.parquet"
            con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet('{files}')")
        return con
    con.execute("INSTALL sqlite; LOAD sqlite;")
    con.execute(f"ATTACH '{db_path}' AS s (TYPE sqlite, READ_ONLY)")
    con.execute("USE s")
    return con


def one(con, sql, params=None):
    rows = con.execute(sql, params or []).fetchall()
    return rows[0] if rows else None


def peak_rss_mb():
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return rss / 1024 / 1024 if sys.platform == "darwin" else rss / 1024  # bytes vs KiB


def build(con, dataset, out_path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    con.execute("CREATE TEMP TABLE copy_counts AS " + BUILD_SQL, [dataset])
    con.execute(f"""COPY copy_counts TO '{out_path}' (HEADER, DELIMITER ',', QUOTE '"', ESCAPE '"')""")
    return one(con, "SELECT COUNT(*) FROM copy_counts")[0]


def validate(con, dataset, out_path):
    """Task 7 checks on the written CSV, against the raw artifacts table."""
    label = f"[{dataset}]"
    con.execute(
        "CREATE TEMP TABLE csv AS SELECT * FROM read_csv(?, header = true, quote = '\"', "
        "escape = '\"', columns = "
        + "{" + ", ".join(f"'{k}': '{v}'" for k, v in COLUMNS.items()) + "})",
        [str(out_path)],
    )
    raw_rows, raw_shas, raw_pairs = one(con, """
        SELECT COUNT(*), COUNT(DISTINCT file_sha),
               (SELECT COUNT(*) FROM (SELECT DISTINCT file_sha, repo_full_name FROM artifacts))
        FROM artifacts""")
    stats = one(con, """
        SELECT COUNT(*), COUNT(DISTINCT file_sha),
               SUM(CASE WHEN file_sha IS NULL OR file_sha = '' THEN 1 ELSE 0 END),
               MIN(copy_count), MAX(copy_count), SUM(copy_count), SUM(row_count),
               SUM(CASE WHEN row_count < copy_count THEN 1 ELSE 0 END),
               SUM(CASE WHEN owner_count < 1 OR owner_count > copy_count THEN 1 ELSE 0 END),
               SUM(CASE WHEN rep_repo IS NULL THEN 1 ELSE 0 END),
               SUM(CASE WHEN dataset <> ? THEN 1 ELSE 0 END)
        FROM csv""", [dataset])
    (n, n_distinct, null_sha, min_cc, max_cc, sum_cc, sum_rc,
     rc_lt_cc, bad_owner, no_rep, bad_label) = stats

    # copy counts recomputed a second way: count distinct (sha, repo) pairs per sha
    mismatched = one(con, """
        WITH pairs AS (SELECT DISTINCT file_sha, repo_full_name FROM artifacts),
        alt AS (SELECT file_sha, COUNT(*) AS cc FROM pairs GROUP BY file_sha)
        SELECT COUNT(*) FROM csv FULL JOIN alt USING (file_sha)
        WHERE csv.copy_count IS DISTINCT FROM alt.cc""")[0]
    rep_ok = one(con, """
        SELECT COUNT(*) FROM csv JOIN artifacts a
          ON a.repo_full_name = csv.rep_repo AND a.path = csv.rep_path
        WHERE a.file_sha = csv.file_sha AND a.dedup_primary = 1""")[0]

    checks = [
        ("rows = distinct file_sha in raw data", n == raw_shas, f"{n:,} vs {raw_shas:,}"),
        ("file_sha unique", n_distinct == n, f"{n_distinct:,} distinct of {n:,}"),
        ("no null/empty file_sha", null_sha == 0, f"{null_sha} null/empty"),
        ("every copy_count >= 1", min_cc >= 1, f"min {min_cc}, max {max_cc}"),
        ("row_count >= copy_count", rc_lt_cc == 0, f"{rc_lt_cc} violations"),
        ("1 <= owner_count <= copy_count", bad_owner == 0, f"{bad_owner} violations"),
        ("SUM(copy_count) = distinct (sha, repo) pairs", sum_cc == raw_pairs,
         f"{sum_cc:,} vs {raw_pairs:,}"),
        ("SUM(row_count) = raw rows", sum_rc == raw_rows, f"{sum_rc:,} vs {raw_rows:,}"),
        ("copy_count matches independent recount", mismatched == 0, f"{mismatched} mismatches"),
        ("every hash has a representative", no_rep == 0, f"{no_rep} missing"),
        ("rep_repo/rep_path point to the dedup_primary row", rep_ok == n, f"{rep_ok:,} of {n:,}"),
        (f"dataset label = '{dataset}'", bad_label == 0, f"{bad_label} wrong"),
    ]
    print(f"\n{label} VALIDATION ({out_path.relative_to(ROOT)})")
    for name, ok, detail in checks:
        print(f"  {'PASS' if ok else 'FAIL'}  {name:48} {detail}")
    print(f"\n{label} total occurrences (SUM copy_count, distinct repos) = {sum_cc:,}; "
          f"raw (repo, path) rows = {raw_rows:,}; unique skills = {n:,}")

    spot_check(con, label)
    return all(ok for _, ok, _ in checks)


def spot_check(con, label):
    """Show 3 hashes with their raw rows, re-counted in Python, for hand verification."""
    picks = [
        ("single copy", "copy_count = 1 AND row_count = 1"),
        ("same repo, several paths", "copy_count BETWEEN 2 AND 4 AND row_count > copy_count"),
        ("several repos, one path each", "copy_count BETWEEN 5 AND 8 AND row_count = copy_count"),
    ]
    for title, cond in picks:
        row = one(con, f"SELECT file_sha, copy_count, row_count, owner_count FROM csv "
                       f"WHERE {cond} ORDER BY file_sha LIMIT 1")
        if row is None:
            print(f"\n{label} spot check '{title}': no hash matches {cond}")
            continue
        sha, cc, rc, oc = row
        raw = con.execute(
            "SELECT repo_full_name, path, dedup_primary FROM artifacts WHERE file_sha = ? "
            "ORDER BY repo_full_name, path", [sha]).fetchall()
        paths_by_repo = defaultdict(list)
        for repo, path, _ in raw:
            paths_by_repo[repo].append(path)
        owners = {repo.split("/", 1)[0] for repo in paths_by_repo}
        ok = (len(paths_by_repo), len(raw), len(owners)) == (cc, rc, oc)
        print(f"\n{label} spot check '{title}': {sha}")
        print(f"  table: copy_count={cc} row_count={rc} owner_count={oc} | "
              f"raw recount: repos={len(paths_by_repo)} rows={len(raw)} owners={len(owners)} "
              f"-> {'MATCH' if ok else 'MISMATCH'}")
        for repo, path, primary in raw:
            print(f"    {'*' if primary else ' '} {repo}  {path}")
    print("  (* = representative, dedup_primary = 1)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--parquet-dir", type=Path, default=None,
                        help="read the Parquet mirror from this folder instead of --db")
    parser.add_argument("--dataset", choices=["sample", "full"], default="sample")
    parser.add_argument("--out", type=Path, default=None,
                        help="default: results/copy_counts_<dataset>.csv")
    parser.add_argument("--validate-only", action="store_true",
                        help="check the existing --out file instead of building it")
    args = parser.parse_args()
    if args.parquet_dir is not None:
        args.parquet_dir = args.parquet_dir.resolve()
        if not (args.parquet_dir / "artifacts").is_dir():
            sys.exit(f"No artifacts/ folder in {args.parquet_dir}")
    elif not args.db.exists():
        sys.exit(f"Database not found: {args.db}")
    out_path = (args.out or ROOT / "results" / f"copy_counts_{args.dataset}.csv").resolve()

    start = time.perf_counter()
    con = connect(args.db, args.parquet_dir)
    if args.validate_only:
        if not out_path.exists():
            sys.exit(f"Nothing to validate: {out_path} not found")
        print(f"[{args.dataset}] validating existing {out_path.relative_to(ROOT)} "
              f"({out_path.stat().st_size:,} bytes), not rebuilt")
    else:
        n = build(con, args.dataset, out_path)
        built = time.perf_counter() - start
        print(f"[{args.dataset}] wrote {n:,} rows to {out_path.relative_to(ROOT)} "
              f"in {built:.1f}s (peak RSS {peak_rss_mb():.0f} MB)")

    ok = validate(con, args.dataset, out_path)
    print(f"\n[{args.dataset}] total time {time.perf_counter() - start:.1f}s, "
          f"peak RSS {peak_rss_mb():.0f} MB, validation {'PASSED' if ok else 'FAILED'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
