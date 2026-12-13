# RQ3 notes: bundled scripts

**RQ3.** How often do skills bundle executable scripts, and are those skills reused as widely as text-only skills?

## How to run

```bash
python tests/test_rq3_scripts.py      # known-answer tests
python tests/test_rq3_kappa.py
python src/rq3_scripts.py --label sample                                       # writes results/rq3_*_sample.*
python src/fetch_rq3_parquet.py --out data/full_rq3                          # ~340 MB, needed columns only
python src/rq3_scripts.py --label full --parquet-dir data/full_rq3 \
    --copy-counts data/full/copy_counts_full.csv.gz --out results/full/rq3     # about 25 s
python src/rq3_kappa.py --single-coder  # category table from the coded top-30 sheet
```

The full run needs the `artifacts` and `artifact_siblings` tables of the Parquet mirror (pinned revision
`ebab174`) and the shared copy-count table from `src/build_copy_counts.py`. The whole mirror is about 13 GB;
`src/fetch_rq3_parquet.py` streams only the columns RQ3 reads (bundled file contents cut to 2 characters), and
`--parquet-dir data/full` works the same with the whole mirror. `rq3_skill_labels_full.csv` (113 MB) is git-ignored.

## Method

- **Unit:** one row per unique SKILL.md, labelled from the representative copy's folder (`dedup_primary = 1`).
- **Extension map** (`docs/extension_map.csv`): every bundled file is a **script**, **documentation** or **other**,
  with a finer `kind`. An extensionless file whose first line starts with `#!` is a script. Files are never run.
- **Labels:** `scripts` (≥1 script file), `docs_only` (only documentation), `other_no_scripts`, `none` (no bundled
  files). **Text-only** = any skill without scripts.
- **Tests:** two-sided Mann-Whitney U on copy counts with Cliff's delta, δ = 2U/(n1·n2) − 1 (positive: script
  skills are copied more), magnitude per Romano et al. (2006). Holm correction across the four comparisons.
  The median copy count is 1 in every group, so the share copied to 2+ repos is reported as well.
- **Sensitivity:** the main comparison is repeated without truncated folder listings.
- **Manual coding:** the 30 most-copied script-bundling skills are coded into one category each
  (`docs/rq3_coding_guide.md`). One coder, starting from AI-drafted codes based on the script names;
  no inter-rater agreement is reported.

## Results (full data; see `results/full/rq3/`)

Full run with the extended extension map (`results/full/rq3/rq3_summary_full.json`):

| | Full | Sample |
|---|---:|---:|
| Skills analysed (listing fetched) | 1,876,437 | 12,990 |
| Bundled files classified | 5,858,945 (0.7% unmapped) | |
| Bundle ≥1 script | 12.4% (232,805) | 11.1% |
| Bundle nothing | 63.6% | 65.7% |
| Docs only / other files | 13.3% / 10.7% | 12.0% / 11.2% |
| Copied to 2+ repos: script vs text-only | 15.6% vs 16.4% | 17.0% vs 22.6% |
| Cliff's δ, script vs text-only | −0.004 (negligible) | −0.051 (negligible) |
| … excluding truncated listings | +0.009 (negligible) | −0.048 (negligible) |

**Reading:** script-bundling skills are reused about as widely as text-only skills. With 1.9M skills every p-value
is tiny, so the effect size carries the result; the sign even flips without truncated listings. Don't claim either
group is copied more. These are associations, not causes.

The sample's larger gap came from a sample skew (`results/full/sample_skew_check.txt`), so the sample's top-30
pattern (many security skills sharing one script) does **not** hold on full data. The full top 30 is led by
document, testing and skill-authoring skills whose names match a public vendor-published collection.

The extended map moved 659 skills into `scripts` (232,146 before); every comparison keeps the same sign and stays
negligible. All four comparisons stay negligible after Holm (|δ| ≤ 0.009); the extended map left the top 30 unchanged.

**Top-30 categories** (`results/full/rq3/rq3_top30_categories_full.csv`, 11,466 occurrences in all): document
processing 9, skill authoring 7, design 6, code checks 3, workflow helpers 3, testing 2. Names that recur with
different hashes (pdf, docx, xlsx, pptx, skill-creator, mcp-builder) are versions of the same published skills.

## Threats to validity

- Bundled files are recorded for one copy per skill, so labels describe that copy only.
- Classification is by file extension, without reading content: a `.py` file counts as a script whether or not it
  is ever run, and ambiguous extensions are mapped as `other` (`misc`). Unmapped extensions are reported in the summary.
- 13.4% of folder listings are truncated, so some script files may be missing; the sensitivity run addresses this.
- Copy count measures identical copies only; copies of a published collection count as reuse (Risk 3).
