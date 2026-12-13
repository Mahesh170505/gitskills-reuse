# GitSkills Reuse

MSR 2027 Mining Challenge project studying how agent skills are reused across GitHub repositories.

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
git clone https://github.com/giuseppedestefanis/gitskills-sample data/sample
unzip data/sample/agent_skills_sample.zip -d data/sample
```

The `data/` folder is not committed to Git.

For the full dataset (about 13.4 GB), download the pinned Parquet revision. Every file is checked against its published SHA-256:
```bash
python src/download_full.py          # writes data/full/artifacts/, repos/, artifact_siblings/
```

## Reproducing all results
One script rebuilds every table, figure and log in `results/` from the raw data, running the unit tests first and stopping at the first failure:
```bash
python src/run_all.py --dataset sample   # about 1 minute
python src/run_all.py --dataset full     # about 1 hour (RQ2 readability alone ~50 min, ~14 GB RAM); run the sample first
```
Afterwards `git status` lists any committed result that did not reproduce; only the run-time line of the validation logs is expected to change. `python src/run_all.py --list` prints every step. The full run also writes the large shared inputs to `data/full/`: `copy_counts_full.csv`, its `.gz` copy and `skill_repo_pairs_full.csv.gz`. Data notes: `docs/data_notes.md`. Sample vs full numbers: `results/full/RESULTS_SHEET.md`.

## Structure
- `src/`: analysis scripts (`run_all.py` runs every step)
- `tests/`: unit tests with known answers
- `results/`: tables, figures and logs (`results/full/` for the full dataset)
- `docs/`: data notes, coding sheets and guides, and drafts of the paper's method and results sections
- `paper/`: final paper files

## Project Goal
Study how concentrated agent skill reuse is, which skill properties are associated with reuse, and how often copied skills bundle executable scripts.

## Research Questions
1. How concentrated is the reuse of agent skills?
2. Which properties of a skill are associated with how widely it is reused?
3. How often do skills bundle executable scripts, and are they reused as widely as text-only skills?

## Expected Outputs
- Reproducible analysis code in `src/`, with unit tests in `tests/`
- Tables and figures in `results/`
- CS 520 final report: research-paper format, at most 10 pages excluding references and appendices, with a contributions appendix
- Optional MSR 2027 Mining Challenge paper: 4 pages plus 1 page of references, double-anonymous

## Tasks and Owners
| Task | Owner | Status |
|---|---|---|
| Check the schema and define the analysis population | Data pipeline | Done: copy-count table, 12 validation checks, full-dataset runs, results sheet; Section 3.1 drafted |
| RQ1: Reuse concentration | RQ1 analysis | Done on full data: concentration + copy-count audit; Sections 3.2 and 4.1 drafted |
| RQ2: Skill properties and reuse | RQ2 analysis | Done on full data: length, description, structure, readability, bundled files, Holm; Sections 3.3 and 4.2 drafted |
| RQ3: Bundled scripts | RQ3 analysis | Done on full data: script share, reuse comparison with Holm, top-30 categories (single coder); Sections 3.4 and 4.3 drafted |
| Run final analyses on the full dataset | Data pipeline | Done for RQ1 to RQ3 |
| Write the report and replication package | All | Replication package done (`src/run_all.py`, fresh-clone test in `results/full_run_log.md`). Report: method and results sections drafted in `docs/`; Introduction, Related Work, Discussion, Conclusion and editing to do |

## Running RQ1 (reuse concentration)
Measures how unevenly copies are spread across skills: the share of skills never copied, the share of occurrences held by the top 1% and 10% of skills, the Gini coefficient and the Lorenz curve. An occurrence is one skill in one repository.
```bash
python tests/test_rq1_concentration.py   # known-answer tests for the metrics
python tests/test_rq1_audit.py           # tests for the audit recomputation
python src/rq1_concentration.py          # sample; writes results/rq1_*_sample.*
python src/rq1_concentration.py --dataset full --input data/full/copy_counts_full.csv.gz
python src/rq1_audit.py                  # full; writes results/rq1_audit_*
```
The full runs need two files in `data/full/`, `copy_counts_full.csv.gz` and `skill_repo_pairs_full.csv.gz`, which `src/run_all.py --dataset full` builds. The audit checks whether high copy counts reflect deliberate reuse (Risk 3). It builds a labeling sheet for the top 50 skills (labels in `docs/rq1_audit_labels.csv`) and recomputes the metrics without bulk repos (repos holding at least 100 or 1,000 skills) and with skills labeled `template` collapsed to one copy. Results are descriptive, not causal.

## Running RQ2 (skill properties)
Compares "widely copied" skills (copy count at or above a cutoff) with "never copied" skills (copy count 1) on skill length, description length, heading / list-item / code-block counts, Flesch Reading Ease (prose only, code stripped, English skills only) and bundled files. Each property gets a Mann-Whitney U test with Cliff's delta (bundled files: chi-square test with an odds ratio), and p-values are Holm-adjusted across the properties tested at one cutoff.
```bash
python tests/test_rq2_features.py                       # sanity checks on small known inputs
python src/rq2_features.py --min-copies 2 3             # sample; writes results/rq2_*_sample*
```
It reads `results/copy_counts_sample.csv` and `data/sample/agent_skills_sample.db`. For the full dataset, `--parquet-dir` is the folder that contains `artifacts/` (`data/full` after `src/download_full.py`). The copy-count table may be plain or gzipped:
```bash
python src/rq2_features.py --dataset full --parquet-dir data/full \
    --copy-counts data/full/copy_counts_full.csv.gz --min-copies 2 3 \
    --readability-fraction 1 --out-dir results/full/rq2
```
`--readability-fraction` scores that share of skills for readability, chosen by hash prefix so reruns pick the same skills (1 scores all, about an hour on the full data; 0.1 scores about 130,000 skills in a few minutes). The committed results score all skills: a fraction below 1 keeps the lowest hashes, where bulk repos can cluster (`results/full/sample_skew_check.txt`). Without `--min-copies` the cutoff is the 90th percentile of copy counts. Ties at the cutoff mean the widely-copied group can hold slightly more than its nominal share. Full-dataset results and the paper's RQ2 sections are in `results/full/rq2/` and `docs/rq2_*`. Results are associations, not causes.

## Running RQ3 (bundled scripts)
Labels each unique skill by the files bundled next to it (scripts, docs only, other files, nothing), classifying files by extension with `docs/extension_map.csv`. An extensionless file starting with `#!` counts as a script; bundled files are never run. Copy counts of script-bundling and text-only skills are compared with a Mann-Whitney U test and Cliff's delta, Holm-adjusted across four comparisons, with a sensitivity run that excludes truncated folder listings. The 30 most-copied script-bundling skills are coded by the job their scripts do (`docs/rq3_coding_guide.md`, `docs/rq3_top30_coding_full.csv`).
```bash
python tests/test_rq3_scripts.py && python tests/test_rq3_kappa.py
python src/rq3_scripts.py --label sample                 # writes results/rq3_*_sample.*
python src/rq3_scripts.py --label full --parquet-dir data/full \
    --copy-counts data/full/copy_counts_full.csv.gz --out results/full/rq3
python src/rq3_kappa.py --single-coder                   # top-30 category table
```
Without the full mirror, `python src/fetch_rq3_parquet.py --out data/full_rq3` streams only the columns RQ3 reads (about 340 MB, bundled file contents cut to 2 characters); then pass `--parquet-dir data/full_rq3`. The full run takes under a minute. `results/full/rq3/rq3_skill_labels_full.csv` (113 MB) is git-ignored. Details: `docs/rq3_notes.md`. Results are associations, not causes.

## Working in This Repo
1. Update your local copy: `git checkout main`, then `git pull`
2. Create a branch: `git checkout -b your-name/task-name`
3. Develop on the sample first, then commit your changes and push the branch
4. Open a pull request and get one teammate to review it before merging

## Repo Rules
- Never commit anything from `data/` or any database files
- Don't commit directly to `main`
- Keep paths relative so scripts run on everyone's machine
- If you add a package, update `requirements.txt` with `pip freeze > requirements.txt`
- Don't add names or other identifying details to the paper or replication package, as review is double-anonymous

## Deadlines
| Milestone | Date |
|---|---|
| CS 520 mid-point check-in | Nov 12, 2026 |
| CS 520 final | Dec 15, 2026 |
| MSR abstract | Dec 18, 2026 (AoE) |
| MSR paper | Dec 23, 2026 (AoE) |
