# Data notes: GitSkills

A guide to the dataset for building analyses. Numbers are given for both datasets, written
**sample | full**. **Report the full numbers.** The sample is for developing code, and it is
skewed (§9).

Unless another file is cited, both values come from
[`src/full_data_notes_queries.py`](../src/full_data_notes_queries.py), which runs the same SQL
on both datasets and writes
[`results/full/data_notes_numbers.txt`](../results/full/data_notes_numbers.txt).
[`src/inspect_data.py`](../src/inspect_data.py) is the original sample-only profile.
Items marked **TO VERIFY** are not confirmed yet.

## Which columns for which RQ

These queries assume you are connected as in §1. They use the sample's copy-count table. For the
full data, replace `results/copy_counts_sample.csv` with `data/full/copy_counts_full.csv`.

**RQ1, concentration (Nishant).** Use the copy-count table: `results/copy_counts_sample.csv`
or `data/full/copy_counts_full.csv` (303 MB, not in Git), both built by
`src/build_copy_counts.py`. It has one row per unique SKILL.md, and
`copy_count` = number of distinct repos holding it. Don't count rows of `artifacts`; see §5.
Pass `quote` and `escape` as shown for both files: some skill names contain `"`, and DuckDB's auto-detection
misreads them. pandas `read_csv` works with its defaults.

```sql
SELECT copy_count, COUNT(*) AS skills
FROM read_csv('results/copy_counts_sample.csv', quote = '"', escape = '"')
GROUP BY copy_count ORDER BY copy_count;
```

**RQ2, skill properties (Naraen).** All of these are on `artifacts` and are **filled only for
representative rows (`dedup_primary = 1`)**. The other copies are NULL, which is why §2 shows
about 56% | 50% null. **Always filter `dedup_primary = 1`** (13,000 | 1,877,981 rows, one per
skill).

| Property | Column | % null among representatives (sample \| full) |
|---|---|---:|
| Skill length | `body_chars` (body characters after front matter) | 0.0 \| 0.0 |
| Description length | `LENGTH(description)`. There is no stored length column. | 12.0 \| 12.2 |
| Front-matter validity | `frontmatter_valid` (1 for 11,291 of 13,000 \| 1,625,701 of 1,877,981) | 0.0 \| 0.0 |
| Bundled files | `sibling_count`, `sibling_bytes`, `has_scripts`, `has_references` | 0.08 (10 skills) \| 0.08 (1,544 skills) |

`description` can be set even when `frontmatter_valid = 0`, for 149 | 23,639 skills. Decide
whether to require valid front matter.

```sql
SELECT a.file_sha, c.copy_count, a.body_chars, LENGTH(a.description) AS description_chars,
       a.frontmatter_valid, a.sibling_count, a.has_scripts
FROM artifacts a
JOIN read_csv('results/copy_counts_sample.csv', quote = '"', escape = '"') c USING (file_sha)
WHERE a.dedup_primary = 1;
```

**RQ3, scripts (Mohammed).** Use `artifact_siblings` and take the file extension from
`entry_name` where `entry_type = 'file'`. The dataset's own flag, `artifacts.has_scripts` (1 for
1,326 | 214,507 representatives), covers only 8 extensions (see below). The most common
extensions among representatives:

| Extension | Sample | Full | | Extension | Sample | Full |
|---|---:|---:|---|---|---:|---:|
| `md` | 19,249 | 2,801,901 | | `sh` | 915 | 141,078 |
| `py` | 4,261 | 618,987 | | `js` | 963 | 138,419 |
| `json` | 2,657 | 370,873 | | `yaml` | 744 | 137,258 |
| `ts` | 926 | 234,442 | | `mdx` | 991 | 27,667 |

**Limitation:** bundled files are recorded for the representative copy only (§6, §11). Results
describe one copy per unique skill, not every copy.

```sql
SELECT regexp_extract(lower(sb.entry_name), '\.([a-z0-9]+)$', 1) AS ext, COUNT(*) AS files
FROM artifact_siblings sb
JOIN artifacts a ON a.repo_full_name = sb.repo_full_name AND a.path = sb.artifact_path
WHERE a.dedup_primary = 1 AND sb.entry_type = 'file'
GROUP BY ext ORDER BY files DESC;
```

**Resolved on the full data: the rules behind `has_scripts` and `has_references`.** The dataset
doesn't document them, but these two rules match the flags for every representative with a
listing (0 mismatches in 12,990 | 1,876,437):
- `has_scripts = 1` if the folder bundles, at any depth, a file ending in `.py`, `.sh`, `.js`,
  `.ts`, `.ps1`, `.rb`, `.bash` or `.pl`.
- `has_references = 1` if it bundles, at any depth, a file ending in `.md` or `.txt`. A file
  named only `.md` doesn't count.

Neither flag depends on a `scripts/` or `references/` folder:
- 329 | 54,251 untruncated folders have `has_scripts = 1` without a `scripts/` directory.
- 1,112 | 184,542 have `has_references = 1` without a `references/` directory.
- 55 | 8,961 untruncated folders contain other code files (`mjs`, `cjs`, `go`, `rs`) but are
  **not** flagged.

**What `has_scripts` misses.** RQ3 uses its own, wider extension map. The flag misses 120 of
1,446 | 17,639 of 232,146 skills that the map labels as bundling a script (8.3% | 7.6%), and
never flags a skill the map doesn't. Source: `results/full/rq3/rq3_summary_full.json`; sample
values are in `results/full/RESULTS_SHEET.md`.

**Open: unmapped extensions.** RQ3's map was written from the sample. It doesn't cover 139,418 of
5,858,945 bundled files in the full data (2.4%, 3,365 extensions), which count as "other". They
include some code files such as `.dart` and `.h`. Source:
`results/full/rq3/rq3_extension_counts_full.csv`.

## 1. Opening the data

**Sample:** one **SQLite** file, `data/sample/agent_skills_sample.db` (277 MB, not in Git; see the
README for setup). Open it **read-only** with DuckDB's `sqlite` extension:

```python
import duckdb
con = duckdb.connect(); con.execute("INSTALL sqlite; LOAD sqlite; ATTACH 'data/sample/agent_skills_sample.db' AS s (TYPE sqlite, READ_ONLY); USE s")
con.sql("SELECT location_class, COUNT(*) FROM artifacts GROUP BY 1").show()
```

**Full:** **Parquet** files in `data/full/<table>/` (13.4 GB, not in Git). The source, revision
and checksums are in [`results/full_run_log.md`](../results/full_run_log.md). Create one view per
table, and the queries in this file run unchanged:

```python
import duckdb
con = duckdb.connect()
for t in ("artifacts", "repos", "artifact_siblings"):
    con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('data/full/{t}/*.parquet')")
con.sql("SELECT location_class, COUNT(*) FROM artifacts GROUP BY 1").show()
```

DuckDB 2.0 note: read results fully (`fetchall()`, `.show()`, `.df()`). If you leave a
result from `execute()` partly read (for example after `fetchone()`), the next query fails
with "connection has an unfinished result".

## 2. Tables

| Table | One row is | Rows (sample) | Rows (full) |
|---|---|---:|---:|
| `artifacts` | one SKILL.md file at one `(repo_full_name, path)` | 29,786 | 3,797,117 |
| `repos` | one repository | 11,841 | 282,200 |
| `artifact_siblings` | one file or folder bundled next to a SKILL.md, almost always the **representative** (§6) | 47,829 | 7,264,865 |
| `mining_runs` | one collection run (provenance only) | 7 | not downloaded |

### `artifacts` (primary key `repo_full_name, path`)

| Column | Type | Meaning | % null (sample) | % null (full) |
|---|---|---|---:|---:|
| `repo_full_name` | VARCHAR | `owner/name` of the repo; joins to `repos.full_name` | 0.0 | 0.0 |
| `path` | VARCHAR | path of the file in the repo | 0.0 | 0.0 |
| `filename` | VARCHAR | exact basename (`SKILL.md`, `skill.md`, …) | 0.0 | 0.0 |
| `location_class` | VARCHAR | sample: `skills-dir` 14,882 / `other` 12,539 / `canonical` 2,365; full: 2,102,053 / 1,321,412 / 373,652 | 0.0 | 0.0 |
| `file_sha` | VARCHAR | git blob SHA-1 of the file (see §4) | 0.0 | 0.0 |
| `discovered_at` | VARCHAR | ISO timestamp the file was found | 0.0 | 0.0 |
| `dedup_primary` | BIGINT | 1 = the single representative of its `file_sha` group | 0.0 | 0.0 |
| `content` | VARCHAR | full text (representatives only) | 56.3 | 50.5 |
| `content_fetched` | BIGINT | bookkeeping | 0.0 | 0.0 |
| `content_sha_ok` | BIGINT | 1 = text matches hash; 2 = repaired via blob API; 0 = doesn't match (§4) | 56.3 | 50.5 |
| `frontmatter_valid` | BIGINT | YAML front matter parsed (representatives only) | 56.3 | 50.5 |
| `name`, `description` | VARCHAR | from front matter | 61.9, 61.5 | 56.9, 56.5 |
| `body_chars` | BIGINT | body length | 56.3 | 50.5 |
| `sibling_count`, `sibling_bytes` | BIGINT | folder composition summary (representatives only) | 56.3 | 50.5 |
| `has_scripts`, `has_references` | BIGINT | 0/1 flags (representatives only) | 56.3 | 50.5 |
| `composition_fetched`, `composition_truncated` | BIGINT | bookkeeping; truncated = 1 if folder exceeded listing cap | 0.0, 56.3 | 0.0, 50.5 |
| `history_fetched` | BIGINT | 1 = commit history collected for this row | 0.0 | 0.0 |
| `first_commit_at`, `last_commit_at`, `commit_count` | VARCHAR, VARCHAR, BIGINT | history of the file at its current path | 89.9 | 87.9 |
| `first_/last_commit_author` | VARCHAR | anonymised author code (bots keep login) | 89.9 | 87.9 |
| `first_/last_commit_author_type` | VARCHAR | `User` / `Bot` / `Organization` / empty string (1.5% \| 1.7% of all rows) | 89.9 | 87.9 |
| `first_/last_commit_message` | VARCHAR | masked commit message | 89.9 | 87.9 |

The 56.3% | 50.5% nulls are the 16,786 | 1,919,136 non-representative rows, since enrichment
exists almost only for representatives (§6). History is a sample of rows, hence 89.9% | 87.9%
null.

### `repos` (primary key `full_name`)

| Column | Type | Meaning | % null (sample) | % null (full) |
|---|---|---|---:|---:|
| `full_name` | VARCHAR | `owner/name` | 0.0 | 0.0 |
| `owner` | VARCHAR | account name | 0.0 | 0.0 |
| `stars`, `forks` | BIGINT | star count; **number of forks of this repo** (not fork status) | 0.3 | 0.2 |
| `is_fork` | BIGINT | 1 if this repo is itself a fork | 0.3 | 0.2 |
| `language` | VARCHAR | GitHub primary language (see §8) | 0.3 (+5.8% empty string) | 0.2 (+10.5% empty string) |
| `license` | VARCHAR | license key | 0.3 (+53.2% empty string) | 0.2 (+55.4% empty string) |
| `description` | VARCHAR | masked description | 40.1 | 40.1 |
| `created_at`, `pushed_at` | VARCHAR | ISO timestamps | 0.3 | 0.2 |
| `metadata_fetched` | BIGINT | 1 for all rows | 0.0 | 0.0 |

37 | 515 repos (0.3% | 0.2%) have only `full_name` and `owner`, with every other field NULL,
although `metadata_fetched = 1`. They hold 67 | 7,525 `artifacts` rows and 5 | 787
representatives.
**TO VERIFY (unresolved):** why these repos have no metadata. The full data shows the same
pattern but has no field that records a reason. Deleted or private by fetch time is plausible
but unconfirmed; checking would mean querying GitHub. Treat their stars, language and fork
status as unknown, not zero.

### `artifact_siblings` (primary key `repo_full_name, artifact_path, entry_name`)

| Column | Type | Meaning | % null (sample) | % null (full) |
|---|---|---|---:|---:|
| `repo_full_name`, `artifact_path` | VARCHAR | the SKILL.md this entry belongs to | 0.0 | 0.0 |
| `entry_name` | VARCHAR | path relative to the skill folder (e.g. `scripts/run.py`) | 0.0 | 0.0 |
| `entry_type` | VARCHAR | sample: `file` 39,046 / `dir` 8,783; full: 5,858,945 / 1,405,920 | 0.0 | 0.0 |
| `entry_size`, `entry_sha` | BIGINT, VARCHAR | size in bytes, git hash | 0.0 | 0.0 |
| `content` | VARCHAR | text of text files up to 100 KB | 53.4 | 51.9 |
| `content_fetched` | BIGINT | bookkeeping | 0.0 | 0.0 |
| `skipped_reason` | VARCHAR | why content was skipped | 100.0 (never set) | 100.0 (never set) |

### `mining_runs`
`run_id`, `artifact_type`, `query` (e.g. `filename:SKILL.md`), `started_at`, `finished_at`,
`discovered`, `note`. This table is provenance only and isn't needed for analysis,
so it wasn't downloaded for the full data.

## 3. Join keys

| From | To | Key |
|---|---|---|
| `artifacts.repo_full_name` | `repos.full_name` | repo name (0 \| 0 unmatched) |
| `artifact_siblings.(repo_full_name, artifact_path)` | `artifacts.(repo_full_name, path)` | file location (0 \| 0 unmatched) |
| `artifacts.file_sha` | `artifacts.file_sha` | groups identical copies |

```sql
-- each representative skill with its repo's language and its bundled files
SELECT a.file_sha, a.repo_full_name, r.language, sb.entry_name, sb.entry_type
FROM artifacts a
JOIN repos r              ON r.full_name = a.repo_full_name
LEFT JOIN artifact_siblings sb ON sb.repo_full_name = a.repo_full_name
                              AND sb.artifact_path  = a.path
WHERE a.dedup_primary = 1;
```

## 4. SKILL.md hash

- The column is `artifacts.file_sha`. It is the **git blob SHA-1 of the exact bytes**:
  `sha1("blob <len>\0" + bytes)`. It is **not normalized**, so a whitespace or line-ending
  change gives a new hash.
- Checked: recomputing the hash from `content` matches `file_sha` for 13,000 of 13,000 |
  1,877,939 of 1,877,981 representatives. The dataset already marks the 42 mismatches in the
  full data: `content_sha_ok` is 1 for 12,849 | 1,851,135, 2 (repaired) for 151 | 26,804 and 0
  for 0 | 42. The stored text of those 42 is not the exact file. Copy counts use `file_sha`, so
  they aren't affected.
- 13,000 | 1,877,981 distinct hashes, 0 | 0 null. Each hash has exactly one row with
  `dedup_primary = 1`.

## 5. Repository ID

- A repo is identified by `artifacts.repo_full_name` = `repos.full_name` (`owner/name`).
  There is no numeric ID. `owner` always equals the part of `full_name` before the `/`
  (0 | 0 mismatches).
- **Resolved on the full data: one repo can appear under two names**, after a rename or transfer.
  - 8 | 241 groups of names (16 | 484 names) share the same `created_at` and `pushed_at` to the
    second, for example `yezhang/drawjs` and `yezhang/novadraw`.
  - 0 | 9 pairs of names differ only in letter case. GitHub names ignore case, so each pair is
    one repo.
  - **The effect on copy counts is very small.** Merging the 241 groups would remove 4 | 436 of
    the 23,413 | 3,127,142 occurrences, from 4 | 435 skills. We don't merge them. This is a
    lower bound: a push between the two metadata fetches hides a pair.
- **One repo can hold the same SKILL.md at several paths.** This affects 1,708 | 193,594 hashes,
  869 | 18,289 repos and 3,067 | 330,072 (hash, repo) pairs, with up to 96 | 981 paths in one
  repo.
- Consequence: raw rows = 29,786 | 3,797,117, but the sum of distinct-repo counts per hash =
  23,413 | 3,127,142, so there are 6,373 | 669,975 extra rows. **For copy counts use
  `COUNT(DISTINCT repo_full_name)`, not `COUNT(*)`.**

## 6. Bundled files

- Bundled files are stored in two places. Summary columns on `artifacts` (`sibling_count`,
  `sibling_bytes`, `has_scripts`, `has_references`, `composition_truncated`) and one row per
  entry in `artifact_siblings`.
- **Recorded almost only for the representative copy (`dedup_primary = 1`).** Composition exists
  for 12,990 of 13,000 | 1,876,437 of 1,877,981 representatives, but only 16 of 16,786 |
  2,360 of 1,919,136 non-representative rows. `artifact_siblings` has 47,816 | 7,260,037 rows for
  representatives and 13 | 4,828 rows (4 | 661 skill files) for non-representatives.
- **Non-representative rows with enrichment:** 16 | 2,363 rows have text or composition. All
  16 | 2,348 that have text match their representative's text and parse results. Composition
  matches for 14 | 1,917. All were discovered on Jul 12–14 | Jul 9–14, before their
  representatives (Jul 20). That suggests left-over enrichment from an earlier pass, but the
  dataset doesn't say so. Filtering `dedup_primary = 1` excludes them, so nothing is
  double-counted.
- `artifact_siblings` lists nested entries and folders: 37,565 of 47,829 | 5,590,354 of 7,264,865
  `entry_name`s contain `/`, and 8,783 | 1,405,920 rows are `dir`.
- **Resolved:** `sibling_count` = number of **files** at any depth (`entry_type = 'file'`),
  and `sibling_bytes` = sum of their `entry_size`. Both match for every untruncated
  representative (11,235 | 1,624,187). Folders are not counted.
- 8,530 | 1,194,164 representatives bundle nothing (`sibling_count = 0`).
- **Truncated listings:** 1,755 of 12,990 (13.5%) | 252,250 of 1,876,437 (13.4%) representatives
  have `composition_truncated = 1`, so their bundled files are undercounted. Excluding them
  doesn't change RQ2's directions. In RQ3 the tiny gap changes sign but stays negligible
  (`results/full/RESULTS_SHEET.md`).

## 7. Forks

- Use `repos.is_fork`. Don't use `repos.forks`, which is the number of forks a repo has.
- 0 | 3 forks, 11,804 | 281,682 non-forks and 37 | 515 unknown, out of 11,841 | 282,200 repos.
  The dataset README gives the reason: GitHub code search indexes a fork only when it has more
  stars than its parent.
- The pipeline doesn't filter forks. With 3 in the full data, filtering would change almost
  nothing.
- **Fork-based copying can't be studied with this data.** Copies made by forking are mostly
  absent, not labelled.

## 8. Language field

- `repos.language` is GitHub's primary language of the **repository**, not of the skill.
- 101 | 296 named languages. Missing for 728 of 11,841 (6.1%) | 30,116 of 282,200 (10.7%) repos:
  37 | 515 null and 691 | 29,601 empty string. Treat `NULL` and `''` the same.

| Language | Repos (sample) | Repos (full) | | Language | Repos (sample) | Repos (full) |
|---|---:|---:|---|---|---:|---:|
| Python | 3,862 | 71,801 | | Go | 268 | 8,094 |
| TypeScript | 2,706 | 67,104 | | C# | 207 | 5,168 |
| JavaScript | 1,186 | 23,938 | | Java | 102 | 3,172 |
| Shell | 876 | 19,780 | | PowerShell | 97 | 2,136 |
| (missing) | 728 | 30,116 | | Dart | 85 | 2,047 |
| HTML | 549 | 12,187 | | Lua | 69 | 1,642 |
| Rust | 311 | 8,371 | | Jupyter Notebook | 64 | 1,717 |

These are the sample's top languages. The full data's top 16 also includes PHP (3,115), C++
(2,022), Swift (1,947) and Kotlin (1,940).

## 9. About the sample: it is not random-like

**Don't report sample results as estimates for the full dataset.** Use the sample to develop and
test code.

- The sample is the **13,000 distinct contents with the lowest `file_sha`**, plus **every**
  row the full dataset holds about them: all copies, their repos, bundled files and history
  (dataset README). The hash range is `00000818…` to `01b3e787…`.
- **Copy counts are complete.** All 13,000 skills have the same copy count, row count and
  bundled-file count in the full table.
- **The choice of skills is skewed.** Taking the lowest hashes would be close to random if every
  repo's skills were spread evenly over the hash range. One bulk repo's are not.
  `MikeCheng1208/BattleTree` has 6,750 skills in the dataset, and 702 of them have hashes starting
  with `00`, where about 26 would be expected. It holds **6.3% of sample skills but 0.4% of full
  skills**. Why its skills cluster at low hashes is not known.
- **This changes results:**

| | Sample | Sample without its skills | Full |
|---|---:|---:|---:|
| Skills in one repo only | 78.0% | 83.2% | 83.7% |
| Skills in 3+ repos | 11.5% | 7.1% | 7.1% |
| Duplicated share (1 − contents / rows) | 56.4% | 50.4% | 50.5% |
| RQ2: odds ratio for bundling files, 3+ repos vs 1 repo | **0.70** | **1.31** | **1.39** |

- **It reverses RQ2's bundled-files result.** In the sample, widely copied skills bundle files
  *less* often than never-copied ones. In the full data they bundle files *more* often.
- Rows per content are 2.29 | 2.02.
- Confidence intervals computed on the sample don't cover this, because they assume random
  sampling of skills.

Source: `results/full/sample_skew_check.txt`, written by `src/check_sample_skew.py`.

## 10. Known limits

- GitHub code search covers **default branches only**, **files under 384 KB**, recently
  active repos with fewer than 500k files, and **most forks are missing**. Every count is a
  **lower bound**.
- The data is a snapshot from July 2026.
- History follows the file's current path, so renames reset `first_commit_at`.
- Composition and history describe the representative's repo only (§6, §11).
- Some skills are symlinks whose content is a path, not instructions.

## 11. Can identical SKILL.md copies bundle different files?

**Sometimes, but the dataset can't show how often.** Bundled files are recorded for the
representative copy only, with few exceptions. The full data has enough exceptions to show that
identical SKILL.md files can sit next to different files.

| Measure | Sample | Full |
|---|---:|---:|
| Hashes present in 2+ repos | 2,854 | 306,088 |
| …with composition data in 2+ repos | 12 (0.4%) | 1,834 (0.6%) |
| …with `artifact_siblings` rows in 2+ repos | 4 | 500 |
| Copies in the 2+ repo groups (distinct repos) | 13,267 | 1,555,249 |
| …with composition data | 2,862 (21.6%) | 307,565 (19.8%) |
| Comparable groups (composition in 2+ repos) without truncation | 4 | 1,032 |
| …identical composition | 3 | 880 |
| …different composition | 1 | 152 (14.7%) |

**Don't generalize the 14.7%.** The comparable groups are 0.6% of copied skills and weren't chosen
at random. 7 of 12 | 545 of 1,834 are mirror pairs owned by one account
(`majiayu000/claude-skill-registry` and `…-data`), and 8 | 802 have a truncated listing. The
mirror pairs barely affect the untruncated groups: 1 of the 1,032 is one.

Examples (from the sample; the full data holds the same rows for these skills):

| Hash | Repos | What is recorded |
|---|---:|---|
| `006370aed1d3dfba12470bf51af6bafb49baa91e` (confluence-expert) | 54 | Representative `ASoudy/AGS` has 7 sibling rows (`references/*.md`, `scripts/*.py`). The other 53 repos have nothing. |
| `002d83be164f4334ecf5e57cc1226c54287cd7aa` (matchms) | 51 | Representative `fabioeducacross/DesignSystem-Vuexy` has 5 sibling rows (`references/*.md`). The other 50 have nothing. |
| `0043c940d2437438935ae52def7383df2cd271d2` (compliance-manager) | 3 | `thefixer3x/onasis-gateway` bundles `agents/openai.yaml`. `MikeCheng1208/BattleTree` has the same SKILL.md with **0** bundled files. The third repo has no data. |

Implication: `has_scripts` and other bundled-file properties describe **one copy per
skill**. An analysis of bundled scripts must be framed per unique skill, using the
representative's folder. It must not claim that all copies bundle the same files.
