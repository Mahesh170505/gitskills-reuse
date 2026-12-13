# Full-dataset run log (Task 9, minimal)

The first run of `src/build_copy_counts.py` on the **full** GitSkills dataset, on 2026-11-10.
Every number below is a **full**-dataset number unless it is labeled otherwise.

## Input

| Item | Value |
|---|---|
| Source | Hugging Face Parquet mirror `mvaccargiu/gitskills`, revision `ebab17454a7c236f8f26b183567f1a126f42e3f8` |
| Tables downloaded | `artifacts` (31 files) and `repos` (1 file) only. `artifact_siblings` and `mining_runs` were not downloaded. |
| Download size | 6,468,877,464 bytes (6.47 GB, 6.3 GiB on disk) |
| Local path | `data/full/artifacts/*.parquet`, `data/full/repos/*.parquet` (git-ignored) |
| Download time | 264 s, with 0 failed files |
| Integrity | SHA-256 of all 32 files matches the Hugging Face LFS checksums (0 mismatches) |
| Schema | Same column names, order and types as the sample SQLite for every table (checked against the dataset card) |

## Command

```bash
/usr/bin/time -l python src/build_copy_counts.py --dataset full --parquet-dir data/full \
    --out data/full/copy_counts_full.csv
```

The script version is the one in the commit that adds this log. That commit adds the
`--parquet-dir` option; the SQL is unchanged from the sample run.

## Environment

Apple M1 Pro (8 cores), 16 GB RAM, macOS 27.0.1 (arm64), Python 3.14.4, DuckDB 2.0.0.
About 127 GB of disk was free before the download and 120 GB after.

## Run time and memory

| Measure | Value |
|---|---:|
| Build and write the CSV | 1.5 s |
| Build, write and validate (script total) | 2.6 s |
| Wall-clock time including Python start-up (`time -l` real) | 2.81 s |
| Peak resident memory (`time -l`) | 2,567,274,496 bytes (2.39 GiB) |
| Peak memory footprint (`time -l`) | 2,271,595,280 bytes (2.12 GiB) |
| DuckDB spill to disk | none (`data/full/duckdb_tmp` was not created) |

Batching (Task 11) is **not needed** for this step: peak memory is about 15% of RAM.

## Output

| Item | Value |
|---|---|
| File | `data/full/copy_counts_full.csv` (git-ignored, **not committed**) |
| Size | 303,038,860 bytes (303 MB). That is above GitHub's 100 MB per-file limit, so it can't be committed as-is. |
| Rows (unique skills) | 1,877,981 |
| Raw (repo, path) rows | 3,797,117 |
| Occurrences (SUM `copy_count`, distinct repos) | 3,127,142 |
| `copy_count` range | 1 to 951 |
| Most-copied skill | `5be498e2…` (`frontend-design`): 951 repos, 1,245 rows, 897 owners |

The row and unique-skill counts match the dataset README's full totals (3,797,117 files,
1,877,981 distinct contents).

## Validation (all PASS)

| Check | Result |
|---|---|
| Rows = distinct `file_sha` in raw data | 1,877,981 = 1,877,981 |
| `file_sha` unique, none null or empty | 0 duplicates, 0 null |
| Every `copy_count` ≥ 1 | min 1 |
| `row_count` ≥ `copy_count`; 1 ≤ `owner_count` ≤ `copy_count` | 0 violations |
| SUM(`copy_count`) = distinct (sha, repo) pairs | 3,127,142 = 3,127,142 |
| SUM(`row_count`) = raw rows | 3,797,117 = 3,797,117 |
| `copy_count` matches an independent recount | 0 mismatches |
| Every hash has its `dedup_primary = 1` representative | 1,877,981 of 1,877,981 |
| Spot checks (same 3 hashes as the sample run) | All MATCH, with the same counts as in the sample (1/1/1, 3/11/3, 7/7/6) |

## Failures

None. The download, build and validation all exited 0.

# Analysis runs on the full dataset, 2026-12-08

Same machine and environment as above, plus scipy 1.18.1. Teammates' scripts were run unmodified
from detached worktrees of their remote branches. Local paths in two copied outputs
(`rq1_concentration_full.txt`, `rq3_summary_full.json`) were then made relative to the repo root. Memory is from `/usr/bin/time -l`.

## RQ1 (2026-12-08)

| Item | Value |
|---|---|
| Code | RQ1 analysis branch at `7cfdb2f`, `src/rq1_concentration.py`; its 8 unit tests pass |
| Command | `python src/rq1_concentration.py --dataset full --input <repo>/data/full/copy_counts_full.csv` |
| Wall-clock time | 2.09 s |
| Peak resident memory | 839,696,384 bytes (0.78 GiB) |
| Output | Not kept here; the RQ1 pull request adds its own run as `results/rq1_*_full.*` |

## RQ2 (2026-12-08)

| Item | Cutoff >= 2 | Cutoff >= 3 |
|---|---|---|
| Code | RQ2 analysis branch at `4470561`, unmodified; its 4 unit tests pass | Same file, run through `src/run_rq2_cutoff.py`, which sets `TOP_FRACTION` to 0.05 in memory |
| Wall-clock time | 16.29 s | 16.47 s |
| Peak resident memory | 4,293,640,192 bytes (4.00 GiB) | 3,423,109,120 bytes (3.19 GiB) |
| Peak memory footprint | 5,687,497,888 bytes (5.30 GiB) | 5,173,662,472 bytes (4.82 GiB) |

Outputs are in `results/full/rq2/`. The run without truncated listings is the
`has_bundled_files_excl_truncated` row of each comparison file; the script applies it to the
bundled-files test only. The RQ2 script prints "top-10% cutoff" for both runs.

Runner check: on the sample with `TOP_FRACTION` 0.10, both CSVs are byte-identical to the
committed sample results.

## Duplication share (2026-12-08)

| Item | Value |
|---|---|
| Command | `python src/duplication_share.py --dataset full --input data/full/copy_counts_full.csv --reps 1000` |
| Wall-clock time | 22.02 s |
| Peak resident memory | 968,015,872 bytes (0.90 GiB) |
| Output | `results/full/duplication_share_full.txt` (moved there from `results/`) |

## Download of artifact_siblings (2026-12-08)

| Item | Value |
|---|---|
| Source | Hugging Face `mvaccargiu/gitskills`, revision `ebab17454a7c236f8f26b183567f1a126f42e3f8` (same as above) |
| Local path | `data/full/artifact_siblings/*.parquet` (git-ignored) |
| Files | 45 |
| Rows (counted with DuckDB) | 7,264,865, matching the dataset README |
| Size | 6,956,981,334 bytes (6.96 GB) |
| Time | 407 s, including the checksum pass |
| Integrity | SHA-256 and size of all 45 files match the Hugging Face LFS values; 0 rows without a matching `artifacts` row |

## RQ3 (2026-12-08)

| Item | Value |
|---|---|
| Code | RQ3 analysis branch at `f0ee3ca`, unmodified (the branch has no unit tests) |
| Command | `python src/rq3_scripts.py --label full --parquet-dir <repo>/data/full --copy-counts <repo>/data/full/copy_counts_full.csv --out <repo>/data/full/runs/rq3_full` |
| Wall-clock time | 112.8 s |
| Peak resident memory | 4.43 GiB |
| Peak memory footprint (sampled every 0.25 s) | 5.20 GiB, under the 12 GiB stop limit |
| Output | `results/full/rq3/`, plus `data/full/runs/rq3_full/rq3_skill_labels_full.csv` (113,406,171 bytes, **not committed**) |

The run without truncated listings is the "excl. truncated folders" row of `rq3_comparisons_full.csv`.

Sample baseline first: 2.35 s, 0.21 GiB peak resident memory. It matches the committed sample
results, apart from the order of tied extensions, rounding in the 16th digit of two p-values, and the run time.

## Sample checks (2026-12-08)

- `src/check_sample_skew.py` writes `results/full/sample_skew_check.txt`.
- RQ2 on the sample at cutoff >= 2: `src/run_rq2_cutoff.py` with `TOP_FRACTION` 0.20.

# Final full-data runs, 2026-12-12

All four final analysis branches (RQ1, RQ2, RQ3 and the RQ3 second-coder sheet) are merged into this
branch, so every script below is the final version in `src/`. Same machine and environment as above,
with the merged `requirements.txt` installed. All 6 test files pass. Times and memory are from `/usr/bin/time -l`.

| Step | Command | Wall-clock | Peak memory footprint | Result |
|---|---|---:|---:|---|
| RQ1 | `python src/rq1_concentration.py --dataset full --input data/full/copy_counts_full.csv.gz` | 2.4 s | 0.79 GB | Byte-identical to the committed `results/rq1_*_full.*` |
| RQ1 audit | `python src/rq1_audit.py` | 8.6 s | 2.78 GB | Byte-identical to the committed `results/rq1_audit_*` |
| RQ2 | `python src/rq2_features.py --dataset full --parquet-dir data/full --copy-counts data/full/copy_counts_full.csv --min-copies 2 3 --readability-fraction 1` | 2,960 s (49 min) | 13.59 GB | Readability now scored for all 1,290,115 English skills, not a 10% subsample; every other number is unchanged |
| RQ3 | `python src/rq3_scripts.py --label full --parquet-dir data/full` | 49 s | 6.44 GB | Final extension map: 232,805 script skills (was 232,146); unmapped files 0.7% (was 2.4%); the top 30 is unchanged |
| RQ3 coding | `python src/rq3_kappa.py --single-coder` | <1 s | – | Unchanged |

The RQ2 run needs most of a 16 GB machine's memory. The earlier RQ2 outputs from `src/run_rq2_cutoff.py`
(`results/full/rq2/*_cutoff_ge*`) and the wrapper script itself are removed: the final script's `--min-copies` option replaces them.
The Dec 8 entries above that mention `src/run_rq2_cutoff.py` record how those earlier runs were made.
`src/run_all.py` now runs every step in this log in order.

## Fresh-clone test (2026-12-12)

The branch was cloned into an empty folder with a new virtual environment built from `requirements.txt`.
The Parquet folders and the sample database were linked in, so all other inputs were rebuilt from scratch.

| Run | Time | Result |
|---|---:|---|
| `python src/run_all.py --dataset sample` | 50 s | All tests pass. Every committed sample result is reproduced; the only changes are the validation log's run-time line and the anti-aliasing of one PNG (committed with matplotlib 3.9.4, rebuilt with the pinned 3.11.2) |
| `python src/run_all.py --dataset full --readability-fraction 0.1` | 854 s | Parquet checksums verified. Every committed full result is reproduced except RQ2, which matches the RQ2 branch's 10% run byte for byte (the committed RQ2 files score all skills; see above). `copy_counts_full.csv` is byte-identical, and `skill_repo_pairs_full.csv.gz` has the same rows |
