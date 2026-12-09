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
| Check the schema and define the analysis population | Mahesh Ganesh | Midpoint |
| RQ1: Reuse concentration | Nishant Nambiar | Full results and audit (`results/rq1_*`) |
| RQ2: Skill properties and reuse | Naraen Gopalakrishnan | Midpoint (sample results in `results/rq2_*_sample.*`) |
| RQ3: Bundled scripts | Mohammed Maklai | Midpoint |
| Run final analyses on the full dataset | TBD | Not started |
| Write the paper and replication package | TBD | Not started |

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
Compares "widely copied" skills (copy count at or above the 90th percentile) with "never copied" skills (copy count 1) on skill length, description length and bundled files.
```bash
python tests/test_rq2_features.py   # sanity checks on small known inputs
python src/rq2_features.py          # sample; writes results/rq2_*_sample.*
```
It reads `results/copy_counts_sample.csv` (Mahesh's table) and `data/sample/agent_skills_sample.db`. For the full dataset, add `--dataset full --parquet-dir data/full --copy-counts data/full/copy_counts_full.csv`. Ties at the cutoff mean the widely-copied group can hold slightly more than 10% of skills. Results are associations, not causes.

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
