# Data notes: GitSkills

A guide to the dataset for building analyses. Every number here is from the **sample** and
was produced by [`src/inspect_data.py`](../src/inspect_data.py) (run `python src/inspect_data.py`).
Items marked **TO VERIFY** are not confirmed yet.

## Which columns for which RQ

These queries assume you are connected as in §1.

**RQ1, concentration (Nishant).** Use the copy-count table `results/copy_counts_sample.csv`
(built by `src/build_copy_counts.py`). It has one row per unique SKILL.md, and
`copy_count` = number of distinct repos holding it. Don't count rows of `artifacts`; see §5.
Pass `quote` and `escape` as shown: some skill names contain `"`, and DuckDB's auto-detection
misreads them. pandas `read_csv` works with its defaults.

```sql
SELECT copy_count, COUNT(*) AS skills
FROM read_csv('results/copy_counts_sample.csv', quote = '"', escape = '"')
GROUP BY copy_count ORDER BY copy_count;
```

**RQ2, skill properties (Naraen).** All of these are on `artifacts` and are **filled only for
representative rows (`dedup_primary = 1`)**. The other copies are NULL, which is why §2 shows
about 56% null. **Always filter `dedup_primary = 1`** (13,000 rows, one per skill, sample).

| Property | Column | % null among representatives (sample) |
|---|---|---:|
| Skill length | `body_chars` (body characters after front matter) | 0.0 |
| Description length | `LENGTH(description)`. There is no stored length column. | 12.0 |
| Front-matter validity | `frontmatter_valid` (1 for 11,291 of 13,000) | 0.0 |
| Bundled files | `sibling_count`, `sibling_bytes`, `has_scripts`, `has_references` | 0.08 (10 skills) |

`description` can be set even when `frontmatter_valid = 0`, for 149 skills (sample). Decide
whether to require valid front matter.

```sql
SELECT a.file_sha, c.copy_count, a.body_chars, LENGTH(a.description) AS description_chars,
       a.frontmatter_valid, a.sibling_count, a.has_scripts
FROM artifacts a
JOIN read_csv('results/copy_counts_sample.csv', quote = '"', escape = '"') c USING (file_sha)
WHERE a.dedup_primary = 1;
```

**RQ3, scripts (Mohammed).** Use `artifacts.has_scripts` (1 for 1,326 of 13,000
representatives, sample). For your own rule, use `artifact_siblings` and take the file
extension from `entry_name` where `entry_type = 'file'`. The top extensions among
representatives are `md` 19,249, `py` 4,261, `json` 2,657, `js` 963, `ts` 926 and `sh` 915
(sample).

**Limitation:** bundled files are recorded for the representative copy only (§6, §11). Results
describe one copy per unique skill, not every copy.

```sql
SELECT regexp_extract(lower(sb.entry_name), '\.([a-z0-9]+)$', 1) AS ext, COUNT(*) AS files
FROM artifact_siblings sb
JOIN artifacts a ON a.repo_full_name = sb.repo_full_name AND a.path = sb.artifact_path
WHERE a.dedup_primary = 1 AND sb.entry_type = 'file'
GROUP BY ext ORDER BY files DESC;
```

**TO VERIFY (unresolved): the exact rule behind `has_scripts`.** It isn't documented.
In the sample:
- Every flagged folder contains a code-extension file (`py`, `sh`, `js`, `ts`, `go`, `rs`, …).
- 329 flagged, untruncated folders have no `scripts/` directory.
- 55 untruncated folders that contain code-extension files are **not** flagged.

`has_references` is not simply "has a `references/` dir" either: 1,112 untruncated folders
are flagged without one. Define your own rule from `artifact_siblings` if precision matters.

## 1. Opening the data

The sample is one **SQLite** file (not Parquet): `data/sample/agent_skills_sample.db` (277 MB,
not in Git; see the README for setup). Open it **read-only** with DuckDB's `sqlite` extension:

```python
import duckdb
con = duckdb.connect(); con.execute("INSTALL sqlite; LOAD sqlite; ATTACH 'data/sample/agent_skills_sample.db' AS s (TYPE sqlite, READ_ONLY); USE s")
con.sql("SELECT location_class, COUNT(*) FROM artifacts GROUP BY 1").show()
```

DuckDB 2.0 note: read results fully (`fetchall()`, `.show()`, `.df()`). If you leave a
result from `execute()` partly read (for example after `fetchone()`), the next query fails
with "connection has an unfinished result".

## 2. Tables

| Table | One row is | Rows (sample) |
|---|---|---:|
| `artifacts` | one SKILL.md file at one `(repo_full_name, path)` | 29,786 |
| `repos` | one repository | 11,841 |
| `artifact_siblings` | one file or folder bundled next to a **representative** SKILL.md | 47,829 |
| `mining_runs` | one collection run (provenance only) | 7 |

### `artifacts` (primary key `repo_full_name, path`)

| Column | Type | Meaning | % null (sample) |
|---|---|---|---:|
| `repo_full_name` | VARCHAR | `owner/name` of the repo; joins to `repos.full_name` | 0.0 |
| `path` | VARCHAR | path of the file in the repo | 0.0 |
| `filename` | VARCHAR | exact basename (`SKILL.md`, `skill.md`, …) | 0.0 |
| `location_class` | VARCHAR | `skills-dir` 14,882 / `other` 12,539 / `canonical` 2,365 | 0.0 |
| `file_sha` | VARCHAR | git blob SHA-1 of the file (see §4) | 0.0 |
| `discovered_at` | VARCHAR | ISO timestamp the file was found | 0.0 |
| `dedup_primary` | BIGINT | 1 = the single representative of its `file_sha` group | 0.0 |
| `content` | VARCHAR | full text (representatives only) | 56.3 |
| `content_fetched` | BIGINT | bookkeeping | 0.0 |
| `content_sha_ok` | BIGINT | 1 = text matches hash; 2 = repaired via blob API | 56.3 |
| `frontmatter_valid` | BIGINT | YAML front matter parsed (representatives only) | 56.3 |
| `name`, `description` | VARCHAR | from front matter | 61.9, 61.5 |
| `body_chars` | BIGINT | body length | 56.3 |
| `sibling_count`, `sibling_bytes` | BIGINT | folder composition summary (representatives only) | 56.3 |
| `has_scripts`, `has_references` | BIGINT | 0/1 flags (representatives only) | 56.3 |
| `composition_fetched`, `composition_truncated` | BIGINT | bookkeeping; truncated = 1 if folder exceeded listing cap | 0.0, 56.3 |
| `history_fetched` | BIGINT | 1 = commit history collected for this row | 0.0 |
| `first_commit_at`, `last_commit_at`, `commit_count` | VARCHAR, VARCHAR, BIGINT | history of the file at its current path | 89.9 |
| `first_/last_commit_author` | VARCHAR | anonymised author code (bots keep login) | 89.9 |
| `first_/last_commit_author_type` | VARCHAR | `User` / `Bot` / `Organization` / empty (1.5% empty) | 89.9 |
| `first_/last_commit_message` | VARCHAR | masked commit message | 89.9 |

The 56.3% nulls are the 16,786 non-representative rows, since enrichment exists only for
representatives. History is a sample of rows, hence 89.9% null.

### `repos` (primary key `full_name`)

| Column | Type | Meaning | % null (sample) |
|---|---|---|---:|
| `full_name` | VARCHAR | `owner/name` | 0.0 |
| `owner` | VARCHAR | account name | 0.0 |
| `stars`, `forks` | BIGINT | star count; **number of forks of this repo** (not fork status) | 0.3 |
| `is_fork` | BIGINT | 1 if this repo is itself a fork | 0.3 |
| `language` | VARCHAR | GitHub primary language (see §8) | 0.3 (+5.8% empty string) |
| `license` | VARCHAR | license key | 0.3 (+53.2% empty string) |
| `description` | VARCHAR | masked description | 40.1 |
| `created_at`, `pushed_at` | VARCHAR | ISO timestamps | 0.3 |
| `metadata_fetched` | BIGINT | 1 for all rows | 0.0 |

The same 37 repos (0.3%) have only `full_name` and `owner`, with every other field NULL,
although `metadata_fetched = 1`. They hold 67 `artifacts` rows and 5 representatives (sample).
**TO VERIFY (unresolved):** the dataset doesn't record why. Deleted, private or renamed by
fetch time is plausible but unconfirmed. Treat their stars, language and fork status as
unknown, not zero.

### `artifact_siblings` (primary key `repo_full_name, artifact_path, entry_name`)

| Column | Type | Meaning | % null (sample) |
|---|---|---|---:|
| `repo_full_name`, `artifact_path` | VARCHAR | the SKILL.md this entry belongs to | 0.0 |
| `entry_name` | VARCHAR | path relative to the skill folder (e.g. `scripts/run.py`) | 0.0 |
| `entry_type` | VARCHAR | `file` 39,046 / `dir` 8,783 | 0.0 |
| `entry_size`, `entry_sha` | BIGINT, VARCHAR | size in bytes, git hash | 0.0 |
| `content` | VARCHAR | text of text files up to 100 KB | 53.4 |
| `content_fetched` | BIGINT | bookkeeping | 0.0 |
| `skipped_reason` | VARCHAR | why content was skipped | 100.0 (never set in sample) |

### `mining_runs`
`run_id`, `artifact_type`, `query` (e.g. `filename:SKILL.md`), `started_at`, `finished_at`,
`discovered`, `note`. This table is provenance only and isn't needed for analysis.

## 3. Join keys

| From | To | Key |
|---|---|---|
| `artifacts.repo_full_name` | `repos.full_name` | repo name (0 unmatched, sample) |
| `artifact_siblings.(repo_full_name, artifact_path)` | `artifacts.(repo_full_name, path)` | file location (0 unmatched, sample) |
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
- Checked: recomputing the hash from `content` matches `file_sha` for 13,000 of 13,000
  representatives (sample). `content_sha_ok` is 1 for 12,849 and 2 (repaired) for 151.
- 13,000 distinct hashes, 0 null (sample). Each hash has exactly one row with `dedup_primary = 1`.

## 5. Repository ID

- A repo is identified by `artifacts.repo_full_name` = `repos.full_name` (`owner/name`).
  There is no numeric ID. `owner` always equals the part of `full_name` before the `/`
  (0 mismatches), and no two repos differ only in letter case (0, sample).
  **TO VERIFY (unresolved):** the dataset can't show whether a renamed or transferred repo
  could appear under two names. Without a stable ID this can't be checked.
- **One repo can hold the same SKILL.md at several paths.** In the sample this affects 1,708
  hashes, 869 repos and 3,067 (hash, repo) pairs, with up to 96 paths in one repo.
- Consequence: raw rows = 29,786, but the sum of distinct-repo counts per hash = 23,413
  (sample), so there are 6,373 extra rows. **For copy counts use
  `COUNT(DISTINCT repo_full_name)`, not `COUNT(*)`.**

## 6. Bundled files

- Bundled files are stored in two places. Summary columns on `artifacts` (`sibling_count`,
  `sibling_bytes`, `has_scripts`, `has_references`, `composition_truncated`) and one row per
  entry in `artifact_siblings`.
- **Recorded only for the representative copy (`dedup_primary = 1`).** In the sample,
  composition exists for 12,990 of 13,000 representatives and only 16 of 16,786
  non-representative rows. `artifact_siblings` has 47,816 rows for representatives and 13 rows
  (4 files) for non-representatives.
- **Resolved:** the 16 non-representative rows carry text and parse results identical to
  their representative (16 of 16 match). Composition matches for 14 of 16. The exceptions
  are `0043c940…`, which has a different file count (§11), and `014e4053…`, which differs
  only in `composition_truncated`. All 16 were discovered on Jul 12–14, before their representatives
  (Jul 20). That suggests left-over enrichment from an earlier pass, but the dataset doesn't
  say so. Filtering `dedup_primary = 1` excludes them, so nothing is double-counted.
- `artifact_siblings` lists nested entries and folders: 37,565 of 47,829 `entry_name`s
  contain `/`, and 8,783 rows are `dir`.
- **Resolved:** `sibling_count` = number of **files** at any depth (`entry_type = 'file'`),
  and `sibling_bytes` = sum of their `entry_size`. Both match for 11,235 of 11,235
  untruncated representatives (sample). Folders are not counted.
- 8,530 of 13,000 representatives bundle nothing (`sibling_count = 0`, sample).

## 7. Forks

- Use `repos.is_fork`. Don't use `repos.forks`, which is the number of forks a repo has.
- Sample: 0 forks, 11,804 non-forks, 37 null. The README reports only 3 forks in the full
  dataset, because GitHub code search indexes a fork only when it has more stars than its
  parent.
- **Fork-based copying can't be studied with this data.** Copies made by forking are mostly
  absent, not labelled.

## 8. Language field

- `repos.language` is GitHub's primary language of the **repository**, not of the skill.
- Sample: 101 named languages. Missing for 728 of 11,841 repos (6.1%): 37 null and 691 empty
  string. Treat `NULL` and `''` the same.

| Language | Repos (sample) | | Language | Repos (sample) |
|---|---:|---|---|---:|
| Python | 3,862 | | Go | 268 |
| TypeScript | 2,706 | | C# | 207 |
| JavaScript | 1,186 | | Java | 102 |
| Shell | 876 | | PowerShell | 97 |
| (missing) | 728 | | Dart | 85 |
| HTML | 549 | | Lua | 69 |
| Rust | 311 | | Jupyter Notebook | 64 |

## 9. About the sample

- The sample is the **13,000 distinct contents with the lowest `file_sha`**, plus **every**
  row the full dataset holds about them: all copies, their repos, bundled files and history
  (dataset README). The hash range is `00000818…` to `01b3e787…` (sample).
- **Copy counts are therefore complete**: no copies outside the sample are missing.
- Hash order is effectively random, so this is a random-like sample of **skills**, not of
  repos or rows. Repo-level statistics are biased toward repos that hold sampled skills.
- Expect noise in occurrence-weighted figures. There are 2.29 rows per content in the sample
  against 2.02 in the full dataset (README totals: 3,797,117 / 1,877,981).

## 10. Known limits

- GitHub code search covers **default branches only**, **files under 384 KB**, recently
  active repos with fewer than 500k files, and **most forks are missing**. Every count is a
  **lower bound**.
- The data is a snapshot from July 2026.
- History follows the file's current path, so renames reset `first_commit_at`.
- Composition and history describe the representative's repo only (§6, §11).
- Some skills are symlinks whose content is a path, not instructions.

## 11. Can identical SKILL.md copies bundle different files?

**This can't be determined from this dataset.** Bundled files are recorded for the
representative copy only.

| Measure (sample) | Value |
|---|---:|
| Hashes present in 2+ repos | 2,854 |
| …with composition data in 2+ repos | 12 (0.4%) |
| …with `artifact_siblings` rows in 2+ repos | 4 |
| Representatives whose listing is truncated (`composition_truncated = 1`) | 1,755 of 12,990 |
| Copies in those 2,854 groups (distinct repos) | 13,267 |
| …with composition data | 2,862 (21.6%) |

The 12 comparable groups are not representative. Seven are mirror pairs owned by one account
(`majiayu000/claude-skill-registry` and `…-data`), and 8 have a truncated listing. Of the 4
groups without truncation, 3 have identical composition and 1 differs.

Examples (sample):

| Hash | Repos | What is recorded |
|---|---:|---|
| `006370aed1d3dfba12470bf51af6bafb49baa91e` (confluence-expert) | 54 | Representative `ASoudy/AGS` has 7 sibling rows (`references/*.md`, `scripts/*.py`). The other 53 repos have nothing. |
| `002d83be164f4334ecf5e57cc1226c54287cd7aa` (matchms) | 51 | Representative `fabioeducacross/DesignSystem-Vuexy` has 5 sibling rows (`references/*.md`). The other 50 have nothing. |
| `0043c940d2437438935ae52def7383df2cd271d2` (compliance-manager) | 3 | `thefixer3x/onasis-gateway` bundles `agents/openai.yaml`. `MikeCheng1208/BattleTree` has the same SKILL.md with **0** bundled files. The third repo has no data. |

Implication: `has_scripts` and other bundled-file properties describe **one copy per
skill**. An analysis of bundled scripts must be framed per unique skill, using the
representative's folder. It must not claim that all copies bundle the same files.
