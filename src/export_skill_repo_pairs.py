"""Export every (skill, repo, path) row of the full dataset, for the RQ1 audit.

One row per SKILL.md file: file_sha, repo_full_name, path. A repo that holds the same skill at
several paths appears once per path, so count DISTINCT repo_full_name to get copy counts.
Rows are sorted, so reruns give the same rows in the same order.

The export is checked against the copy-count table: every skill's number of distinct repos must
equal its copy_count.

Usage (from the repo root, after src/build_copy_counts.py --dataset full):
    python src/export_skill_repo_pairs.py
"""
import argparse
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--parquet-dir", type=Path, default=ROOT / "data" / "full")
    parser.add_argument("--counts", type=Path, default=ROOT / "data" / "full" / "copy_counts_full.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "full" / "skill_repo_pairs_full.csv.gz")
    args = parser.parse_args()

    glob = (args.parquet_dir.resolve() / "artifacts" / "*.parquet").as_posix()
    con = duckdb.connect()
    con.execute(f"""COPY (SELECT DISTINCT file_sha, repo_full_name, path FROM read_parquet('{glob}')
                          ORDER BY file_sha, repo_full_name, path)
                    TO '{args.out.resolve().as_posix()}' (HEADER, COMPRESSION gzip)""")
    rows, skills = con.execute(f"""SELECT COUNT(*), COUNT(DISTINCT file_sha)
        FROM read_csv('{args.out.resolve().as_posix()}', header = true, quote = '"', escape = '"')""").fetchall()[0]
    compared, mismatches = con.execute(f"""
        WITH p AS (SELECT file_sha, COUNT(DISTINCT repo_full_name) AS n
                   FROM read_csv('{args.out.resolve().as_posix()}', header = true, quote = '"', escape = '"')
                   GROUP BY 1)
        SELECT COUNT(*), COUNT(*) FILTER (p.n IS DISTINCT FROM c.copy_count)
        FROM p FULL JOIN read_csv('{args.counts.resolve().as_posix()}', header = true,
                                  quote = '"', escape = '"') c USING (file_sha)""").fetchall()[0]
    print(f"[full] wrote {rows:,} rows for {skills:,} skills; "
          f"copy_count mismatches: {mismatches:,} of {compared:,}")
    sys.exit(1 if mismatches else 0)


if __name__ == "__main__":
    main()
