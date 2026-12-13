"""Data counts for sample vs full, and a check of how one bulk repository skews the sample.

The sample is the 13,000 lowest file_sha values. That is only random-like if no repository's
indexed skills cluster at low hashes. This script tests it for MikeCheng1208/BattleTree by
recomputing key figures with and without the skills that repository holds.

Usage (from the repo root; needs data/full/ and results/copy_counts_sample.csv):
    python src/check_sample_skew.py        # writes results/full/sample_skew_check.txt
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
BULK_REPO = "MikeCheng1208/BattleTree"
OUT = ROOT / "results" / "full" / "sample_skew_check.txt"


def main():
    con = duckdb.connect()
    for name in ("artifacts", "repos"):
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{ROOT}/data/full/{name}/*.parquet')")
    for name, path in (("smp", "results/copy_counts_sample.csv"), ("ful", "data/full/copy_counts_full.csv")):
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{ROOT}/{path}', header = true, "
                    "quote = '\"', escape = '\"')")
    con.execute("CREATE TABLE bulk AS SELECT DISTINCT file_sha FROM artifacts WHERE repo_full_name = ?",
                [BULK_REPO])

    def row(sql):
        return con.execute(sql).fetchall()[0]

    lines = ["DATA COUNTS"]
    for label, t in (("sample", "smp"), ("full", "ful")):
        n, occ, files, top, trunc, listed, ge2, ge3 = row(f"""
            SELECT COUNT(*), SUM(copy_count), SUM(row_count), MAX(copy_count),
                   SUM(composition_truncated), COUNT(composition_truncated),
                   SUM((copy_count >= 2)::INT), SUM((copy_count >= 3)::INT) FROM {t}""")
        repos, forks, unknown = row(f"""
            SELECT COUNT(*), COUNT(*) FILTER (is_fork = 1), COUNT(*) FILTER (is_fork IS NULL) FROM repos
            WHERE full_name IN (SELECT repo_full_name FROM artifacts WHERE file_sha IN (SELECT file_sha FROM {t}))""")
        lines += [f"[{label}] skills {n:,}; occurrences {occ:,}; files {files:,}; repos {repos:,}; "
                  f"max copy_count {top}",
                  f"[{label}] copy_count >= 2: {ge2:,}; >= 3: {ge3:,}; duplicated share {1 - n / files:.1%}; "
                  f"max possible Gini (every skill has >= 1 copy) {1 - n / occ:.3f}",
                  f"[{label}] truncated listings {int(trunc):,} of {listed:,} ({trunc / listed:.1%}); "
                  f"forks {forks}; fork status unknown {unknown}"]

    joined, differ = row("""
        SELECT COUNT(*), COUNT(*) FILTER (s.copy_count <> f.copy_count OR s.row_count <> f.row_count
               OR s.sibling_count IS DISTINCT FROM f.sibling_count) FROM smp s JOIN ful f USING (file_sha)""")
    total, low, in_sample = row("""SELECT COUNT(*), COUNT(*) FILTER (file_sha < '01'),
        COUNT(*) FILTER (file_sha IN (SELECT file_sha FROM smp)) FROM bulk""")
    lines += ["", "SAMPLE SKEW",
              f"Sample skills found in the full table: {joined:,}; with different counts: {differ}",
              f"{BULK_REPO} holds {total:,} distinct skills. Hash prefix 00 has {low:,} of them "
              f"(about {total / 256:.0f} expected if hashes were spread evenly).",
              f"It holds {in_sample:,} of the {joined:,} sample skills ({in_sample / joined:.1%}) "
              f"and {total / row('SELECT COUNT(*) FROM ful')[0]:.1%} of full skills.", "",
              f"{'':34}{'skills':>10}{'1 copy':>8}{'>=3':>7}{'dup.':>7}  odds ratio, bundles files (>=3 vs 1 copy)"]
    for label, t in (("sample", "smp"), ("full", "ful")):
        for what, cond in (("all skills", "TRUE"), ("without its skills", "file_sha NOT IN (SELECT file_sha FROM bulk)")):
            n, single, ge3, dup, p, q = row(f"""
                SELECT COUNT(*), AVG((copy_count = 1)::INT), AVG((copy_count >= 3)::INT),
                       1 - COUNT(*) / SUM(row_count),
                       AVG((sibling_count > 0)::INT) FILTER (copy_count >= 3),
                       AVG((sibling_count > 0)::INT) FILTER (copy_count = 1) FROM {t} WHERE {cond}""")
            lines.append(f"[{label}] {what:25}{n:>10,}{single:>8.1%}{ge3:>7.1%}{dup:>7.1%}  "
                         f"{p / (1 - p) / (q / (1 - q)):.2f}")
    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
