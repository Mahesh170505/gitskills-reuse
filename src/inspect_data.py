"""Inspect the GitSkills SAMPLE database (Tasks 3-5).

All numbers printed by this script are SAMPLE numbers.
Opens the SQLite file read-only through DuckDB's sqlite extension; nothing is written.

Usage (from the repo root):
    python src/inspect_data.py [path/to/agent_skills_sample.db]
"""

import hashlib
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "sample" / "agent_skills_sample.db"
TABLES = ["artifacts", "repos", "artifact_siblings", "mining_runs"]
LABEL = "[sample]"


def connect(db_path):
    con = duckdb.connect()
    con.execute("INSTALL sqlite; LOAD sqlite;")
    con.execute(f"ATTACH '{db_path}' AS s (TYPE sqlite, READ_ONLY)")
    con.execute("USE s")
    return con


def header(title):
    print(f"\n{'=' * 78}\n{LABEL} {title}\n{'=' * 78}")


def show(con, title, sql):
    print(f"\n-- {title}")
    print(con.sql(sql))


def first_row(con, sql, params=None):
    """Return the first row (or None), consuming the whole result (DuckDB 2.0 requires it)."""
    rows = con.execute(sql, params or []).fetchall()
    return rows[0] if rows else None


def short(value, n=45):
    text = repr(value)
    text = text.replace("\\n", " ")
    return text if len(text) <= n else text[: n - 3] + "..."


# ---------------------------------------------------------------- Task 3
def profile_tables(con):
    header("TASK 3: tables, row counts, columns (% null, example value)")
    for table in TABLES:
        n = first_row(con, f"SELECT COUNT(*) FROM {table}")[0]
        print(f"\n### {table}: {n:,} rows {LABEL}")
        cols = con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_catalog = 's' AND table_name = ? ORDER BY ordinal_position",
            [table],
        ).fetchall()
        print(f"{'column':28} {'type':8} {'%null':>7} {'%empty':>7}  example")
        for col, dtype in cols:
            q = f'"{col}"'
            empty = f"SUM(CASE WHEN CAST({q} AS VARCHAR) = '' THEN 1 ELSE 0 END)"
            nulls, empties = first_row(
                con, f"SELECT SUM(CASE WHEN {q} IS NULL THEN 1 ELSE 0 END), {empty} FROM {table}"
            )
            example = first_row(
                con, f"SELECT {q} FROM {table} WHERE {q} IS NOT NULL AND CAST({q} AS VARCHAR) <> '' LIMIT 1"
            )
            pct_null = 100.0 * (nulls or 0) / n if n else 0.0
            pct_empty = 100.0 * (empties or 0) / n if n else 0.0
            ex = short(example[0]) if example else "(none)"
            print(f"{col:28} {dtype:8} {pct_null:7.1f} {pct_empty:7.1f}  {ex}")


# ---------------------------------------------------------------- Task 4 facts
def git_blob_sha(text):
    data = text.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def data_notes_facts(con):
    header("TASK 4: facts for docs/data_notes.md")

    show(con, "sizes", """
        SELECT COUNT(*) AS occurrences,
               COUNT(DISTINCT file_sha) AS distinct_contents,
               COUNT(DISTINCT repo_full_name) AS repos_in_artifacts,
               (SELECT COUNT(*) FROM repos) AS repos_rows,
               SUM(CASE WHEN file_sha IS NULL THEN 1 ELSE 0 END) AS null_sha
        FROM artifacts""")

    show(con, "join integrity", """
        SELECT
          (SELECT COUNT(*) FROM (SELECT DISTINCT repo_full_name FROM artifacts) a
             LEFT JOIN repos r ON r.full_name = a.repo_full_name
             WHERE r.full_name IS NULL) AS artifact_repos_missing_in_repos,
          (SELECT COUNT(*) FROM artifact_siblings sb
             LEFT JOIN artifacts a ON a.repo_full_name = sb.repo_full_name
                                  AND a.path = sb.artifact_path
             WHERE a.path IS NULL) AS sibling_rows_without_artifact,
          (SELECT COUNT(*) FROM (SELECT file_sha FROM artifacts GROUP BY file_sha
             HAVING SUM(dedup_primary) <> 1)) AS groups_not_one_primary""")

    # Hash: recompute the git blob SHA-1 from the stored text of representatives.
    rows = con.execute(
        "SELECT file_sha, content FROM artifacts WHERE dedup_primary = 1 AND content IS NOT NULL"
    ).fetchall()
    match = sum(1 for sha, text in rows if git_blob_sha(text) == sha)
    print(f"\n-- hash check: sha1('blob <len>\\0' + utf8 bytes) == file_sha for "
          f"{match:,} of {len(rows):,} representatives with content {LABEL}")
    show(con, "content_sha_ok values on representatives",
         "SELECT content_sha_ok, COUNT(*) n FROM artifacts WHERE dedup_primary = 1 GROUP BY 1 ORDER BY 1")

    show(con, "same SKILL.md at several paths in one repo", """
        WITH per AS (
            SELECT file_sha, repo_full_name, COUNT(*) AS paths
            FROM artifacts GROUP BY file_sha, repo_full_name)
        SELECT SUM(CASE WHEN paths > 1 THEN 1 ELSE 0 END) AS repo_content_pairs_multi_path,
               COUNT(DISTINCT CASE WHEN paths > 1 THEN file_sha END) AS contents_affected,
               COUNT(DISTINCT CASE WHEN paths > 1 THEN repo_full_name END) AS repos_affected,
               SUM(paths - 1) AS extra_rows_vs_distinct_repos,
               MAX(paths) AS max_paths_one_repo
        FROM per""")

    show(con, "distinct repos vs raw rows", """
        SELECT COUNT(*) AS raw_rows,
               (SELECT SUM(n) FROM (SELECT COUNT(DISTINCT repo_full_name) n
                                    FROM artifacts GROUP BY file_sha)) AS sum_distinct_repo_counts
        FROM artifacts""")

    show(con, "bundled-file summary columns by dedup_primary", """
        SELECT dedup_primary, COUNT(*) AS rows,
               COUNT(sibling_count) AS sibling_count_nonnull,
               SUM(composition_fetched) AS composition_fetched,
               COUNT(content) AS content_nonnull
        FROM artifacts GROUP BY 1 ORDER BY 1""")

    show(con, "artifact_siblings rows by dedup_primary of the owning artifact", """
        SELECT a.dedup_primary, COUNT(*) AS sibling_rows,
               COUNT(DISTINCT a.repo_full_name || '/' || a.path) AS artifacts_with_siblings
        FROM artifact_siblings sb
        JOIN artifacts a ON a.repo_full_name = sb.repo_full_name AND a.path = sb.artifact_path
        GROUP BY 1 ORDER BY 1""")

    show(con, "artifact_siblings entry_type / skipped_reason",
         "SELECT entry_type, skipped_reason, COUNT(*) n FROM artifact_siblings GROUP BY ALL ORDER BY n DESC")

    show(con, "forks (repos.is_fork)",
         "SELECT is_fork, COUNT(*) n FROM repos GROUP BY 1 ORDER BY 1")

    show(con, "language: distinct values, null and empty", """
        SELECT COUNT(*) AS repos,
               COUNT(DISTINCT language) AS distinct_languages,
               SUM(CASE WHEN language IS NULL THEN 1 ELSE 0 END) AS null_language,
               SUM(CASE WHEN language = '' THEN 1 ELSE 0 END) AS empty_language,
               ROUND(100.0 * SUM(CASE WHEN language IS NULL OR language = '' THEN 1 ELSE 0 END)
                     / COUNT(*), 1) AS pct_missing
        FROM repos""")
    show(con, "language: top 15 by repos",
         "SELECT COALESCE(NULLIF(language, ''), '(missing)') AS language, COUNT(*) AS repos "
         "FROM repos GROUP BY 1 ORDER BY repos DESC LIMIT 15")

    show(con, "metadata_fetched (repos)",
         "SELECT metadata_fetched, COUNT(*) n FROM repos GROUP BY 1 ORDER BY 1")
    show(con, "location_class",
         "SELECT location_class, COUNT(*) n FROM artifacts GROUP BY 1 ORDER BY n DESC")
    show(con, "hash range", "SELECT MIN(file_sha) AS min_sha, MAX(file_sha) AS max_sha FROM artifacts")


# ---------------------------------------------------------------- Task 5
def bundled_files_question(con):
    header("TASK 5: can identical SKILL.md copies bundle different files?")

    show(con, "contents in >1 repo, and in how many repos bundled-file data exists", """
        WITH sib AS (
            SELECT DISTINCT repo_full_name, artifact_path FROM artifact_siblings),
        per_copy AS (
            SELECT a.file_sha, a.repo_full_name,
                   (s.artifact_path IS NOT NULL) AS has_sibling_rows,
                   (a.sibling_count IS NOT NULL) AS has_composition
            FROM artifacts a
            LEFT JOIN sib s ON s.repo_full_name = a.repo_full_name AND s.artifact_path = a.path),
        per_sha AS (
            SELECT file_sha,
                   COUNT(DISTINCT repo_full_name) AS copies,
                   COUNT(DISTINCT CASE WHEN has_sibling_rows THEN repo_full_name END)
                       AS repos_with_sibling_rows,
                   COUNT(DISTINCT CASE WHEN has_composition THEN repo_full_name END)
                       AS repos_with_composition
            FROM per_copy GROUP BY file_sha)
        SELECT COUNT(*) AS contents_in_2plus_repos,
               SUM(CASE WHEN repos_with_composition > 1 THEN 1 ELSE 0 END)
                   AS composition_in_2plus_repos,
               SUM(CASE WHEN repos_with_sibling_rows > 1 THEN 1 ELSE 0 END)
                   AS sibling_rows_in_2plus_repos,
               SUM(copies) AS occurrences_distinct_repo,
               SUM(repos_with_composition) AS occurrences_with_composition
        FROM per_sha WHERE copies > 1""")

    # The only groups where two copies can be compared: composition recorded in 2+ repos.
    print(f"\n-- groups with composition data in 2+ repos: per-copy comparison {LABEL}")
    con.sql("""
        WITH comp AS (SELECT * FROM artifacts WHERE sibling_count IS NOT NULL),
        multi AS (SELECT file_sha FROM comp GROUP BY file_sha
                  HAVING COUNT(DISTINCT repo_full_name) > 1),
        files AS (SELECT repo_full_name, artifact_path, COUNT(*) AS sibling_rows,
                         md5(STRING_AGG(entry_name || ':' || entry_sha, ',' ORDER BY entry_name))
                             AS fileset_md5
                  FROM artifact_siblings GROUP BY ALL)
        SELECT c.file_sha, c.repo_full_name, c.dedup_primary, c.sibling_count, c.sibling_bytes,
               c.has_scripts, c.composition_truncated,
               COALESCE(f.sibling_rows, 0) AS sibling_rows, LEFT(f.fileset_md5, 8) AS fileset
        FROM comp c JOIN multi USING (file_sha)
        LEFT JOIN files f ON f.repo_full_name = c.repo_full_name AND f.artifact_path = c.path
        ORDER BY c.file_sha, c.dedup_primary DESC""").show(max_rows=200, max_width=250)

    show(con, "of those groups: identical vs different composition", """
        WITH comp AS (SELECT * FROM artifacts WHERE sibling_count IS NOT NULL),
        files AS (SELECT repo_full_name, artifact_path,
                         md5(STRING_AGG(entry_name || ':' || entry_sha, ',' ORDER BY entry_name)) AS fs
                  FROM artifact_siblings GROUP BY ALL),
        g AS (SELECT c.file_sha,
                     COUNT(DISTINCT c.repo_full_name) AS repos,
                     COUNT(DISTINCT (c.sibling_count, c.sibling_bytes, c.has_scripts,
                                     COALESCE(f.fs, ''))) AS variants,
                     MAX(c.composition_truncated) AS any_truncated
              FROM comp c LEFT JOIN files f
                ON f.repo_full_name = c.repo_full_name AND f.artifact_path = c.path
              GROUP BY c.file_sha HAVING COUNT(DISTINCT c.repo_full_name) > 1)
        SELECT any_truncated, COUNT(*) AS groups,
               SUM(CASE WHEN variants = 1 THEN 1 ELSE 0 END) AS identical,
               SUM(CASE WHEN variants > 1 THEN 1 ELSE 0 END) AS different
        FROM g GROUP BY 1 ORDER BY 1""")

    # Examples: multi-repo contents whose representative bundles files.
    examples = con.execute("""
        WITH multi AS (
            SELECT file_sha, COUNT(DISTINCT repo_full_name) AS copies
            FROM artifacts GROUP BY file_sha HAVING COUNT(DISTINCT repo_full_name) > 1)
        SELECT m.file_sha, m.copies, a.repo_full_name, a.path, a.sibling_count, a.has_scripts
        FROM multi m JOIN artifacts a ON a.file_sha = m.file_sha AND a.dedup_primary = 1
        WHERE a.sibling_count BETWEEN 2 AND 6
        ORDER BY m.copies DESC, m.file_sha LIMIT 2""").fetchall()
    # Plus the comparable groups (no truncation) whose copies differ.
    differing = con.execute("""
        WITH comp AS (SELECT * FROM artifacts WHERE sibling_count IS NOT NULL)
        SELECT file_sha FROM comp GROUP BY file_sha
        HAVING COUNT(DISTINCT repo_full_name) > 1 AND MAX(composition_truncated) = 0
           AND COUNT(DISTINCT (sibling_count, sibling_bytes)) > 1
        ORDER BY file_sha""").fetchall()
    for (sha,) in [(e[0],) for e in examples] + differing:
        print(f"\n-- example {sha} {LABEL}")
        con.sql(f"""
            SELECT a.repo_full_name, a.path, a.dedup_primary, a.sibling_count,
                   COUNT(sb.entry_name) AS sibling_rows,
                   STRING_AGG(sb.entry_name, ', ' ORDER BY sb.entry_name) AS files
            FROM artifacts a
            LEFT JOIN artifact_siblings sb
                   ON sb.repo_full_name = a.repo_full_name AND sb.artifact_path = a.path
            WHERE a.file_sha = '{sha}'
            GROUP BY ALL ORDER BY a.dedup_primary DESC, a.sibling_count DESC NULLS LAST,
                     a.repo_full_name
            LIMIT 4""").show(max_width=250)
        n_repos, n_rows = first_row(con, "SELECT COUNT(DISTINCT repo_full_name), COUNT(*) "
                                         "FROM artifacts WHERE file_sha = ?", [sha])
        print(f"   ({n_repos} repos, {n_rows} (repo, path) rows in total)")


# ---------------------------------------------------------------- RQ columns / TO VERIFY items
CODE_EXTS = "('py','sh','bash','js','mjs','cjs','ts','rb','pl','ps1','go','rs')"


def rq_columns_and_checks(con):
    header("RQ columns and resolution of TO VERIFY items")

    show(con, "RQ2 columns: null rates among representatives", """
        SELECT COUNT(*) AS reps,
               ROUND(100 * AVG(CASE WHEN body_chars IS NULL THEN 1 ELSE 0 END), 1) AS body_null_pct,
               ROUND(100 * AVG(CASE WHEN description IS NULL THEN 1 ELSE 0 END), 1) AS desc_null_pct,
               ROUND(100 * AVG(CASE WHEN frontmatter_valid IS NULL THEN 1 ELSE 0 END), 1) AS fm_null_pct,
               SUM(frontmatter_valid) AS fm_valid,
               SUM(CASE WHEN sibling_count IS NULL THEN 1 ELSE 0 END) AS composition_missing,
               SUM(CASE WHEN frontmatter_valid = 0 AND description IS NOT NULL THEN 1 ELSE 0 END)
                   AS invalid_fm_with_description,
               SUM(has_scripts) AS has_scripts,
               SUM(composition_truncated) AS truncated
        FROM artifacts WHERE dedup_primary = 1""")

    show(con, "RQ3: top bundled-file extensions (representatives)", """
        SELECT COALESCE(NULLIF(regexp_extract(lower(sb.entry_name), '\\.([a-z0-9]+)$', 1), ''),
                        '(none)') AS ext, COUNT(*) AS files
        FROM artifact_siblings sb
        JOIN artifacts a ON a.repo_full_name = sb.repo_full_name AND a.path = sb.artifact_path
        WHERE a.dedup_primary = 1 AND sb.entry_type = 'file'
        GROUP BY ext ORDER BY files DESC LIMIT 10""")

    show(con, "has_scripts vs scripts/ dir vs code-extension files (representatives)", f"""
        WITH f AS (
            SELECT repo_full_name, artifact_path,
                   MAX(CASE WHEN entry_name = 'scripts' OR starts_with(entry_name, 'scripts/')
                       THEN 1 ELSE 0 END) AS scripts_dir,
                   MAX(CASE WHEN entry_type = 'file' AND
                       regexp_extract(lower(entry_name), '\\.([a-z0-9]+)$', 1) IN {CODE_EXTS}
                       THEN 1 ELSE 0 END) AS code_ext
            FROM artifact_siblings GROUP BY ALL)
        SELECT a.has_scripts, a.composition_truncated AS truncated,
               COALESCE(f.scripts_dir, 0) AS scripts_dir, COALESCE(f.code_ext, 0) AS code_ext,
               COUNT(*) AS n
        FROM artifacts a
        LEFT JOIN f ON f.repo_full_name = a.repo_full_name AND f.artifact_path = a.path
        WHERE a.dedup_primary = 1 AND a.sibling_count IS NOT NULL
        GROUP BY ALL ORDER BY ALL""")

    show(con, "has_references vs references/ dir (representatives)", """
        WITH f AS (
            SELECT repo_full_name, artifact_path,
                   MAX(CASE WHEN entry_name = 'references' OR starts_with(entry_name, 'references/')
                       THEN 1 ELSE 0 END) AS refs_dir
            FROM artifact_siblings GROUP BY ALL)
        SELECT a.has_references, a.composition_truncated AS truncated,
               COALESCE(f.refs_dir, 0) AS refs_dir, COUNT(*) AS n
        FROM artifacts a
        LEFT JOIN f ON f.repo_full_name = a.repo_full_name AND f.artifact_path = a.path
        WHERE a.dedup_primary = 1 AND a.sibling_count IS NOT NULL
        GROUP BY ALL ORDER BY ALL""")

    show(con, "sibling_count / sibling_bytes vs artifact_siblings (representatives)", """
        WITH t AS (
            SELECT repo_full_name, artifact_path,
                   SUM(CASE WHEN NOT contains(entry_name, '/') THEN 1 ELSE 0 END) AS top_level,
                   SUM(CASE WHEN entry_type = 'file' THEN 1 ELSE 0 END) AS files,
                   SUM(CASE WHEN entry_type = 'file' THEN entry_size ELSE 0 END) AS file_bytes
            FROM artifact_siblings GROUP BY ALL)
        SELECT a.composition_truncated AS truncated, COUNT(*) AS reps,
               SUM(CASE WHEN COALESCE(t.files, 0) = a.sibling_count THEN 1 ELSE 0 END)
                   AS count_eq_files_any_depth,
               SUM(CASE WHEN COALESCE(t.top_level, 0) = a.sibling_count THEN 1 ELSE 0 END)
                   AS count_eq_top_level_entries,
               SUM(CASE WHEN COALESCE(t.file_bytes, 0) = a.sibling_bytes THEN 1 ELSE 0 END)
                   AS bytes_eq_file_bytes
        FROM artifacts a
        LEFT JOIN t ON t.repo_full_name = a.repo_full_name AND t.artifact_path = a.path
        WHERE a.dedup_primary = 1 AND a.sibling_count IS NOT NULL
        GROUP BY 1 ORDER BY 1""")

    show(con, "non-representative rows with enrichment vs their representative", """
        SELECT COUNT(*) AS rows,
               SUM(CASE WHEN a.content = p.content THEN 1 ELSE 0 END) AS same_text,
               SUM(CASE WHEN a.body_chars = p.body_chars
                         AND a.frontmatter_valid IS NOT DISTINCT FROM p.frontmatter_valid
                        THEN 1 ELSE 0 END) AS same_parse,
               SUM(CASE WHEN a.sibling_count IS NOT DISTINCT FROM p.sibling_count
                         AND a.sibling_bytes IS NOT DISTINCT FROM p.sibling_bytes
                         AND a.composition_truncated IS NOT DISTINCT FROM p.composition_truncated
                        THEN 1 ELSE 0 END) AS same_composition,
               SUM(CASE WHEN a.repo_full_name = p.repo_full_name THEN 1 ELSE 0 END) AS same_repo,
               MIN(a.discovered_at)[:10] AS first_disc, MAX(a.discovered_at)[:10] AS last_disc,
               MIN(p.discovered_at)[:10] AS rep_first_disc, MAX(p.discovered_at)[:10] AS rep_last_disc
        FROM artifacts a JOIN artifacts p ON p.file_sha = a.file_sha AND p.dedup_primary = 1
        WHERE a.dedup_primary = 0 AND (a.content IS NOT NULL OR a.sibling_count IS NOT NULL)""")
    show(con, "...those whose composition differs", """
        SELECT a.file_sha, a.repo_full_name, a.sibling_count, a.composition_truncated,
               p.repo_full_name AS rep_repo, p.sibling_count AS rep_sibling_count,
               p.composition_truncated AS rep_truncated
        FROM artifacts a JOIN artifacts p ON p.file_sha = a.file_sha AND p.dedup_primary = 1
        WHERE a.dedup_primary = 0 AND a.sibling_count IS NOT NULL
          AND NOT (a.sibling_count IS NOT DISTINCT FROM p.sibling_count
                   AND a.sibling_bytes IS NOT DISTINCT FROM p.sibling_bytes
                   AND a.composition_truncated IS NOT DISTINCT FROM p.composition_truncated)""")

    show(con, "repos without metadata", """
        SELECT COUNT(*) AS repos,
               SUM(CASE WHEN owner IS NULL THEN 1 ELSE 0 END) AS null_owner,
               SUM(CASE WHEN COALESCE(language, created_at, pushed_at, license, description)
                        IS NOT NULL THEN 1 ELSE 0 END) AS any_other_field_set,
               (SELECT COUNT(*) FROM artifacts a JOIN repos r ON r.full_name = a.repo_full_name
                 WHERE r.stars IS NULL) AS artifact_rows,
               (SELECT SUM(a.dedup_primary) FROM artifacts a JOIN repos r
                   ON r.full_name = a.repo_full_name WHERE r.stars IS NULL) AS representatives
        FROM repos WHERE stars IS NULL""")

    show(con, "repo identity checks", """
        SELECT (SELECT COUNT(*) FROM (SELECT lower(full_name) FROM repos GROUP BY 1
                                      HAVING COUNT(*) > 1)) AS case_insensitive_dupes,
               (SELECT COUNT(*) FROM repos WHERE owner IS NOT NULL
                  AND owner <> split_part(full_name, '/', 1)) AS owner_mismatch""")


def main():
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB
    if not db_path.exists():
        sys.exit(f"Database not found: {db_path}")
    con = connect(db_path)
    # Print a path inside the repo, or just the file name, so saved output has no local folders.
    full_path = db_path.resolve()
    shown = full_path.relative_to(ROOT) if full_path.is_relative_to(ROOT) else db_path.name
    print(f"{LABEL} database: {shown}")
    profile_tables(con)
    data_notes_facts(con)
    bundled_files_question(con)
    rq_columns_and_checks(con)


if __name__ == "__main__":
    main()
