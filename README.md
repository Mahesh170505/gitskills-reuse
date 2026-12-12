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

## Structure
- `notebooks/`: exploration
- `src/`: analysis scripts
- `results/`: tables and figures
- `paper/`: paper files

## Project Goal
Study how concentrated agent skill reuse is, which skill properties are associated with reuse, and how often copied skills bundle executable scripts.

## Research Questions
1. How concentrated is the reuse of agent skills?
2. Which properties of a skill are associated with how widely it is reused?
3. How often do skills bundle executable scripts, and are they reused as widely as text-only skills?

## Expected Outputs
- Reproducible analysis code in `src/` or `notebooks/`
- Tables and figures in `results/`
- A paper in `paper/` using the IEEE conference template: 4 pages plus 1 page of references, with an ethics section before the conclusion

## Tasks and Owners
| Task | Owner | Status |
|---|---|---|
| Check the schema and define the analysis population | Data pipeline | Done: copy-count table, 12 validation checks, full-dataset runs, results sheet |
| RQ1: Reuse concentration | RQ1 analysis | Done on full data: concentration + copy-count audit; Sections 3.2 and 4.1 drafted |
| RQ2: Skill properties and reuse | RQ2 analysis | Done on full data: length, description, structure, readability, bundled files, Holm; Sections 3.3 and 4.2 drafted. Open: top-30 coding (needs RQ3 categories) |
| RQ3: Bundled scripts | RQ3 analysis | Analysis done on full data; top-30 categorization and Sections 3.4 and 4.3 in progress |
| Run final analyses on the full dataset | Data pipeline | Done for RQ1 to RQ3 |
| Write the paper and replication package | All | In progress (RQ sections drafting; Introduction, Conclusion, References, editing to do) |

## Running RQ1 (reuse concentration)
Measures how unevenly copies are spread across skills: the share of skills never copied, the share of occurrences held by the top 1% and 10% of skills, the Gini coefficient and the Lorenz curve. An occurrence is one skill in one repository.
```bash
python tests/test_rq1_concentration.py   # known-answer tests for the metrics
python tests/test_rq1_audit.py           # tests for the audit recomputation
python src/rq1_concentration.py          # sample; writes results/rq1_*_sample.*
python src/rq1_concentration.py --dataset full --input data/full/copy_counts_full.csv.gz
python src/rq1_audit.py                  # full; writes results/rq1_audit_*
```
The full runs need two files from the data team in `data/full/`: `copy_counts_full.csv.gz` and `skill_repo_pairs_full.csv.gz`. The audit checks whether high copy counts reflect deliberate reuse (Risk 3). It builds a labeling sheet for the top 50 skills (labels in `docs/rq1_audit_labels.csv`) and recomputes the metrics without bulk repos (repos holding at least 100 or 1,000 skills) and with skills labeled `template` collapsed to one copy. Results are descriptive, not causal.

## Running RQ2 (skill properties)
Compares "widely copied" skills (copy count at or above a cutoff) with "never copied" skills (copy count 1) on skill length, description length, heading / list-item / code-block counts, Flesch Reading Ease (prose only, code stripped, English skills only) and bundled files. Each property gets a Mann-Whitney U test with Cliff's delta (bundled files: chi-square test with an odds ratio), and p-values are Holm-adjusted across the properties tested at one cutoff.
```bash
python tests/test_rq2_features.py                       # sanity checks on small known inputs
python src/rq2_features.py --min-copies 2 3             # sample; writes results/rq2_*_sample*
```
It reads `results/copy_counts_sample.csv` and `data/sample/agent_skills_sample.db`. For the full dataset, download the `data/artifacts/` Parquet of the Hugging Face mirror (`mvaccargiu/gitskills`, revision `ebab174`) into `data/full/` and point `--parquet-dir` at the folder that contains the `artifacts/` subfolder (the mirror nests it under `data/`, so the path is `data/full/data`). The copy-count table may be plain or gzipped:
```bash
python src/rq2_features.py --dataset full --parquet-dir data/full/data \
    --copy-counts data/full/copy_counts_full.csv.gz --min-copies 2 3 \
    --readability-fraction 0.1 --out-dir results/full/rq2
```
`--readability-fraction` scores that share of skills for readability, chosen by hash prefix so reruns pick the same skills (1 scores all, about 80 minutes on the full data; 0.1 scores about 130,000 skills in a few minutes). Without `--min-copies` the cutoff is the 90th percentile of copy counts. Ties at the cutoff mean the widely-copied group can hold slightly more than its nominal share. Full-dataset results and the paper's RQ2 sections are in `results/full/rq2/` and `docs/rq2_*`. Results are associations, not causes.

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
