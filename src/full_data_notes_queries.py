"""Compute every number in docs/data_notes.md on the sample and on the full dataset.

The same SQL runs on both inputs, so the sample column can be checked against
src/inspect_data.py. Section numbers match docs/data_notes.md.

Input:  data/sample/agent_skills_sample.db (SQLite, opened read-only)
        data/full/{artifacts,repos,artifact_siblings}/*.parquet
        mining_runs is not part of the local full copy, so its full row count is blank.
Output: results/full/data_notes_numbers.txt

Usage (from the repo root):
    python src/full_data_notes_queries.py                # about 1 minute, 8 GB of memory
    python src/full_data_notes_queries.py --skip-hash    # skip recomputing every SHA-1
"""

import argparse
import hashlib
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DB = ROOT / "data" / "sample" / "agent_skills_sample.db"
FULL_DIR = ROOT / "data" / "full"
OUT = ROOT / "results" / "full" / "data_notes_numbers.txt"
TABLES = ("artifacts", "repos", "artifact_siblings")

# Same list as src/inspect_data.py
CODE_EXTS = "('py','sh','bash','js','mjs','cjs','ts','rb','pl','ps1','go','rs')"
# Rules inferred from the full data (data_notes.md, "RQ3")
HAS_SCRIPTS_RE = r"\.(py|sh|js|ts|ps1|rb|bash|pl)$"
HAS_REFERENCES_RE = r"[^/.][^/]*\.(md|txt)$"


def connect(which):
    con = duckdb.connect()
    con.execute(f"SET temp_directory = '{FULL_DIR / 'duckdb_tmp'}'")
    if which == "sample":
        con.execute("INSTALL sqlite; LOAD sqlite")
        con.execute(f"ATTACH '{SAMPLE_DB}' AS s (TYPE sqlite, READ_ONLY)")
        for t in TABLES + ("mining_runs",):
            con.execute(f"CREATE VIEW {t} AS SELECT * FROM s.{t}")
    else:
        for t in TABLES:
            con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{FULL_DIR / t}/*.parquet')")
    # One row per bundled-file folder, reused by several queries.
    con.execute(f"""
        CREATE TEMP TABLE folders AS
        SELECT repo_full_name, artifact_path AS path, COUNT(*) AS sibling_rows,
               COUNT(*) FILTER (entry_type = 'file') AS files,
               COALESCE(SUM(entry_size) FILTER (entry_type = 'file'), 0) AS file_bytes,
               BOOL_OR(entry_name = 'scripts' OR starts_with(entry_name, 'scripts/')) AS scripts_dir,
               BOOL_OR(entry_name = 'references' OR starts_with(entry_name, 'references/')) AS refs_dir,
               BOOL_OR(entry_type = 'file' AND
                       regexp_extract(lower(entry_name), '\\.([a-z0-9]+)$', 1) IN {CODE_EXTS}) AS code_ext,
               BOOL_OR(entry_type = 'file' AND regexp_matches(lower(entry_name), '{HAS_SCRIPTS_RE}'))
                   AS scripts_rule,
               BOOL_OR(entry_type = 'file' AND regexp_matches(lower(entry_name), '{HAS_REFERENCES_RE}'))
                   AS refs_rule,
               md5(STRING_AGG(entry_name || ':' || entry_sha, ',' ORDER BY entry_name)) AS fileset
        FROM artifact_siblings GROUP BY ALL""")
    con.execute("""
        CREATE TEMP TABLE pairs AS
        SELECT file_sha, repo_full_name, COUNT(*) AS paths,
               BOOL_OR(sibling_count IS NOT NULL) AS has_composition
        FROM artifacts GROUP BY ALL""")
    con.execute("""
        CREATE TEMP TABLE reps AS
        SELECT a.* EXCLUDE (content), f.* EXCLUDE (repo_full_name, path)
        FROM artifacts a LEFT JOIN folders f USING (repo_full_name, path) WHERE dedup_primary = 1""")
    # Groups where two copies can be compared: composition recorded in 2+ repos.
    con.execute("""
        CREATE TEMP TABLE comparable AS
        SELECT a.file_sha, MAX(a.composition_truncated) AS truncated,
               COUNT(DISTINCT (a.sibling_count, a.sibling_bytes, a.has_scripts, COALESCE(f.fileset, '')))
                   AS variants,
               COUNT(DISTINCT a.repo_full_name) FILTER (f.sibling_rows IS NOT NULL) AS repos_with_rows,
               BOOL_AND(split_part(a.repo_full_name, '/', 1) = 'majiayu000') AS one_mirror_account
        FROM artifacts a LEFT JOIN folders f USING (repo_full_name, path)
        WHERE a.sibling_count IS NOT NULL
        GROUP BY a.file_sha HAVING COUNT(DISTINCT a.repo_full_name) > 1""")
    return con


# (section, SQL returning exactly one row; column aliases become the labels)
ONE_ROW = [
    ("RQ2 columns, representatives", """
        SELECT COUNT(*) AS "representatives",
               100 * AVG((body_chars IS NULL)::INT) AS "% null body_chars",
               100 * AVG((description IS NULL)::INT) AS "% null description",
               100 * AVG((frontmatter_valid IS NULL)::INT) AS "% null frontmatter_valid",
               SUM(frontmatter_valid) AS "frontmatter_valid = 1",
               COUNT(*) FILTER (sibling_count IS NULL) AS "no composition",
               100 * AVG((sibling_count IS NULL)::INT) AS "% no composition",
               COUNT(*) FILTER (frontmatter_valid = 0 AND description IS NOT NULL)
                   AS "description set, frontmatter invalid"
        FROM reps"""),
    ("RQ3 has_scripts / has_references, representatives", """
        SELECT SUM(has_scripts) AS "has_scripts = 1",
               COUNT(*) FILTER (has_scripts = 1 AND NOT COALESCE(code_ext, FALSE))
                   AS "flagged without a code-extension file",
               COUNT(*) FILTER (has_scripts = 1 AND composition_truncated = 0
                                AND NOT COALESCE(scripts_dir, FALSE)) AS "flagged, untruncated, no scripts/ dir",
               COUNT(*) FILTER (has_scripts = 0 AND composition_truncated = 0 AND code_ext)
                   AS "code-extension file, untruncated, not flagged",
               COUNT(*) FILTER (has_references = 1 AND composition_truncated = 0
                                AND NOT COALESCE(refs_dir, FALSE)) AS "has_references, untruncated, no references/ dir",
               COUNT(*) FILTER (has_scripts IS NOT NULL) AS "folders tested against the rules",
               COUNT(*) FILTER (has_scripts <> COALESCE(scripts_rule, FALSE)::INT)
                   AS "has_scripts differs from 8-extension rule",
               COUNT(*) FILTER (has_references <> COALESCE(refs_rule, FALSE)::INT)
                   AS "has_references differs from md/txt rule"
        FROM reps"""),
    ("2 repos without metadata", """
        SELECT COUNT(*) AS "repos without metadata",
               COUNT(*) FILTER (COALESCE(language, created_at, pushed_at, license, description) IS NOT NULL
                                OR forks IS NOT NULL OR is_fork IS NOT NULL) AS "... with any other field set",
               COUNT(*) FILTER (owner IS NULL) AS "... with null owner",
               (SELECT COUNT(*) FROM repos WHERE metadata_fetched IS DISTINCT FROM 1)
                   AS "repos with metadata_fetched <> 1",
               (SELECT COUNT(*) FROM artifacts a JOIN repos r ON r.full_name = a.repo_full_name
                WHERE r.stars IS NULL) AS "their artifacts rows",
               (SELECT SUM(a.dedup_primary) FROM artifacts a JOIN repos r ON r.full_name = a.repo_full_name
                WHERE r.stars IS NULL) AS "their representatives"
        FROM repos WHERE stars IS NULL"""),
    ("3 join integrity", """
        SELECT (SELECT COUNT(*) FROM artifacts a ANTI JOIN repos r ON r.full_name = a.repo_full_name)
                   AS "artifacts rows without a repos row",
               (SELECT COUNT(*) FROM artifact_siblings s ANTI JOIN artifacts a
                  ON a.repo_full_name = s.repo_full_name AND a.path = s.artifact_path)
                   AS "sibling rows without an artifacts row" """),
    ("4 hash", """
        SELECT COUNT(DISTINCT file_sha) AS "distinct file_sha",
               COUNT(*) FILTER (file_sha IS NULL) AS "null file_sha",
               (SELECT COUNT(*) FROM (SELECT file_sha FROM artifacts GROUP BY 1 HAVING SUM(dedup_primary) <> 1))
                   AS "hashes without exactly one representative",
               COUNT(*) FILTER (dedup_primary = 1 AND content_sha_ok = 1) AS "content_sha_ok = 1",
               COUNT(*) FILTER (dedup_primary = 1 AND content_sha_ok = 2) AS "content_sha_ok = 2",
               COUNT(*) FILTER (dedup_primary = 1 AND COALESCE(content_sha_ok, 0) NOT IN (1, 2))
                   AS "content_sha_ok other"
        FROM artifacts"""),
    ("5 repository ID", """
        SELECT (SELECT COUNT(*) FROM repos WHERE owner <> split_part(full_name, '/', 1)) AS "owner mismatches",
               (SELECT COUNT(*) FROM (SELECT 1 FROM repos GROUP BY lower(full_name) HAVING COUNT(*) > 1))
                   AS "names differing only in case",
               COUNT(DISTINCT file_sha) FILTER (paths > 1) AS "hashes at several paths in one repo",
               COUNT(DISTINCT repo_full_name) FILTER (paths > 1) AS "repos affected",
               COUNT(*) FILTER (paths > 1) AS "(hash, repo) pairs affected",
               MAX(paths) AS "max paths in one repo",
               SUM(paths) AS "raw rows", COUNT(*) AS "sum of distinct-repo counts",
               SUM(paths - 1) AS "extra rows"
        FROM pairs"""),
    # Identical creation and last-push times (to the second) mean one repo listed under two names.
    # This is a lower bound: a push between the two metadata fetches hides a pair.
    ("5 one repo under several names", """
        WITH same AS (SELECT LIST(full_name) AS names FROM repos WHERE created_at IS NOT NULL
                      GROUP BY created_at, pushed_at HAVING COUNT(*) > 1),
        alias AS (SELECT UNNEST(names) AS name, names[1] AS canonical FROM same),
        extra AS (SELECT COUNT(*) - COUNT(DISTINCT COALESCE(canonical, repo_full_name)) AS n
                  FROM pairs LEFT JOIN alias ON name = repo_full_name GROUP BY file_sha)
        SELECT (SELECT COUNT(*) FROM same) AS "groups with the same created_at and pushed_at",
               (SELECT COUNT(*) FROM alias) AS "repo names in those groups",
               COUNT(*) FILTER (n > 0) AS "skills whose copy_count is inflated",
               SUM(n) AS "extra occurrences"
        FROM extra"""),
    ("6 bundled files", """
        SELECT (SELECT COUNT(sibling_count) FROM reps) AS "representatives with composition",
               (SELECT COUNT(*) FROM artifacts WHERE dedup_primary = 0) AS "non-representative rows",
               (SELECT COUNT(*) FROM artifacts WHERE dedup_primary = 0 AND sibling_count IS NOT NULL)
                   AS "... with composition",
               (SELECT COUNT(*) FROM artifacts WHERE dedup_primary = 0 AND content IS NOT NULL)
                   AS "... with text",
               (SELECT SUM(sibling_rows) FROM reps) AS "sibling rows, representatives",
               SUM(sibling_rows) - (SELECT SUM(sibling_rows) FROM reps) AS "sibling rows, non-representatives",
               COUNT(*) - (SELECT COUNT(sibling_rows) FROM reps) AS "non-representative files with sibling rows",
               (SELECT COUNT(*) FROM artifact_siblings WHERE contains(entry_name, '/')) AS "nested entry names",
               (SELECT COUNT(*) FROM reps WHERE composition_truncated = 0) AS "untruncated representatives",
               (SELECT COUNT(*) FROM reps WHERE composition_truncated = 0
                  AND COALESCE(files, 0) = sibling_count) AS "... sibling_count = files",
               (SELECT COUNT(*) FROM reps WHERE composition_truncated = 0
                  AND COALESCE(file_bytes, 0) = sibling_bytes) AS "... sibling_bytes = file bytes",
               (SELECT COUNT(*) FROM reps WHERE sibling_count = 0) AS "representatives bundling nothing"
        FROM folders"""),
    ("6 enriched non-representative rows vs their representative", """
        SELECT COUNT(*) AS "rows", COUNT(*) FILTER (a.content = p.content) AS "same text",
               COUNT(*) FILTER (a.body_chars = p.body_chars
                   AND a.frontmatter_valid IS NOT DISTINCT FROM p.frontmatter_valid) AS "same parse",
               COUNT(*) FILTER (a.sibling_count IS NOT DISTINCT FROM p.sibling_count
                   AND a.sibling_bytes IS NOT DISTINCT FROM p.sibling_bytes
                   AND a.composition_truncated IS NOT DISTINCT FROM p.composition_truncated)
                   AS "same composition",
               MIN(a.discovered_at)[:10] AS "first discovered", MAX(a.discovered_at)[:10] AS "last discovered",
               MIN(p.discovered_at)[:10] AS "representative first discovered",
               MAX(p.discovered_at)[:10] AS "representative last discovered"
        FROM (SELECT * FROM artifacts WHERE dedup_primary = 0
              AND (content IS NOT NULL OR sibling_count IS NOT NULL)) a
        JOIN (SELECT * FROM artifacts WHERE dedup_primary = 1) p USING (file_sha)"""),
    ("7 forks, 8 language", """
        SELECT COUNT(*) AS "repos", COUNT(*) FILTER (is_fork = 1) AS "forks",
               COUNT(*) FILTER (is_fork = 0) AS "non-forks", COUNT(*) FILTER (is_fork IS NULL) AS "fork unknown",
               COUNT(DISTINCT NULLIF(language, '')) AS "named languages",
               COUNT(*) FILTER (language IS NULL) AS "null language",
               COUNT(*) FILTER (language = '') AS "empty language",
               100 * AVG((COALESCE(language, '') = '')::INT) AS "% language missing"
        FROM repos"""),
    ("9 sample", """
        SELECT MIN(file_sha)[:8] AS "lowest hash", MAX(file_sha)[:8] AS "highest hash",
               COUNT(*) / COUNT(DISTINCT file_sha) AS "rows per content"
        FROM artifacts"""),
    ("11 can copies bundle different files?", """
        SELECT COUNT(*) AS "hashes in 2+ repos",
               (SELECT COUNT(*) FROM comparable) AS "... composition in 2+ repos",
               (SELECT COUNT(*) FROM comparable WHERE repos_with_rows > 1) AS "... sibling rows in 2+ repos",
               (SELECT COUNT(*) FROM reps WHERE composition_truncated = 1) AS "truncated listings",
               SUM(copies) AS "copies in those groups", SUM(with_composition) AS "... with composition",
               100.0 * SUM(with_composition) / SUM(copies) AS "... % with composition",
               (SELECT COUNT(*) FROM comparable WHERE one_mirror_account) AS "comparable: majiayu000 mirror pairs",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 1) AS "comparable: a listing is truncated",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 0) AS "comparable: untruncated",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 0 AND variants = 1) AS "untruncated: identical",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 0 AND variants > 1) AS "untruncated: different",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 0 AND NOT one_mirror_account)
                   AS "untruncated, not majiayu000",
               (SELECT COUNT(*) FROM comparable WHERE truncated = 0 AND NOT one_mirror_account AND variants > 1)
                   AS "untruncated, not majiayu000: different"
        FROM (SELECT COUNT(*) AS copies, COUNT(*) FILTER (has_composition) AS with_composition
              FROM pairs GROUP BY file_sha HAVING COUNT(*) > 1)"""),
]

# (section, SQL returning (label, count) rows, rows to show)
BREAKDOWNS = [
    ("RQ3 top extensions, representatives", """
        SELECT regexp_extract(lower(entry_name), '\\.([a-z0-9]+)$', 1), COUNT(*)
        FROM artifact_siblings s SEMI JOIN reps r
          ON r.repo_full_name = s.repo_full_name AND r.path = s.artifact_path
        WHERE entry_type = 'file' GROUP BY 1""", 8),
    ("2 location_class", "SELECT location_class, COUNT(*) FROM artifacts GROUP BY 1", 5),
    ("2 entry_type", "SELECT entry_type, COUNT(*) FROM artifact_siblings GROUP BY 1", 5),
    ("2 skipped_reason", "SELECT COALESCE(skipped_reason, '(null)'), COUNT(*) FROM artifact_siblings GROUP BY 1", 5),
    ("2 commit author type, rows with history",
     "SELECT COALESCE(NULLIF(first_commit_author_type, ''), '(empty)'), COUNT(*) FROM artifacts "
     "WHERE first_commit_at IS NOT NULL GROUP BY 1", 5),
    ("8 languages", "SELECT COALESCE(NULLIF(language, ''), '(missing)'), COUNT(*) FROM repos GROUP BY 1", 16),
]


def fmt(v):
    if v is None:
        return "-"
    if isinstance(v, str):
        return v
    return f"{v:,.2f}" if isinstance(v, float) else f"{int(v):,}"


def null_rates(con, table):
    cols = [r[0] for r in con.execute(f"DESCRIBE {table}").fetchall()]
    parts = []
    for c in cols:
        parts.append(f'100 * AVG(("{c}" IS NULL)::INT)')
        parts.append(f"100 * AVG((CAST(\"{c}\" AS VARCHAR) IS NOT DISTINCT FROM '')::INT)" if c != "content" else "0.0")
    row = con.execute(f"SELECT COUNT(*), {', '.join(parts)} FROM {table}").fetchall()[0]
    return row[0], {c: (row[1 + 2 * i], row[2 + 2 * i]) for i, c in enumerate(cols)}


def hash_check(con, which):
    """Recompute the git blob SHA-1 of every representative's text."""
    sources = (["artifacts"] if which == "sample" else
               [f"read_parquet('{p}')" for p in sorted((FULL_DIR / "artifacts").glob("*.parquet"))])
    total = match = 0
    for src in sources:
        rows = con.execute(f"SELECT file_sha, content FROM {src} "
                           "WHERE dedup_primary = 1 AND content IS NOT NULL").fetchall()
        for sha, text in rows:
            data = text.encode("utf-8")
            match += hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == sha
        total += len(rows)
    return match, total


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-hash", action="store_true")
    args = parser.parse_args()
    start = time.perf_counter()
    cons = {w: connect(w) for w in ("sample", "full")}
    lines = ["Numbers for docs/data_notes.md (src/full_data_notes_queries.py)",
             f"{'':58}{'sample':>16}{'full':>16}"]

    def add(label, a, b):
        lines.append(f"  {label:56}{fmt(a):>16}{fmt(b):>16}")

    for table in TABLES:
        (n_s, s), (n_f, f) = (null_rates(cons[w], table) for w in ("sample", "full"))
        lines.append(f"\n## 2 {table}: rows, then % null (and % empty string if any)")
        add("rows", n_s, n_f)
        for c in s:
            add(c, float(s[c][0]), float(f[c][0]))
            if s[c][1] or f[c][1]:
                add(f"{c} (empty)", float(s[c][1]), float(f[c][1]))
    lines.append("\n## 2 mining_runs")
    add("rows", cons["sample"].execute("SELECT COUNT(*) FROM mining_runs").fetchall()[0][0], None)

    for title, sql in ONE_ROW:
        got = {}
        for w, con in cons.items():
            cur = con.execute(sql)
            names = [d[0] for d in cur.description]
            got[w] = cur.fetchall()[0]
        lines.append(f"\n## {title}")
        for i, name in enumerate(names):
            add(name, got["sample"][i], got["full"][i])

    for title, sql, k in BREAKDOWNS:
        s, f = ({r[0]: r[1] for r in cons[w].execute(sql).fetchall() if r[0] != ""} for w in ("sample", "full"))
        lines.append(f"\n## {title}")
        shown = sorted(f, key=lambda x: -f[x])[:k]
        shown += [x for x in sorted(s, key=lambda x: -s[x])[:k] if x not in shown]
        for label in shown:
            add(label, s.get(label, 0), f.get(label, 0))

    if not args.skip_hash:
        (m_s, n_s), (m_f, n_f) = (hash_check(cons[w], w) for w in ("sample", "full"))
        lines.append("\n## 4 recomputed git blob SHA-1 = file_sha")
        add("match", m_s, m_f)
        add("representatives with text", n_s, n_f)

    text = "\n".join(lines) + "\n"
    print(text, end="")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"\nsaved {OUT.relative_to(ROOT)} in {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    main()
