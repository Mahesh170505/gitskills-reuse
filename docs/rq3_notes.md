# RQ3 notes: bundled scripts

**RQ3.** How often do skills bundle executable scripts, and are those skills reused as widely as text-only skills?

## How to run

```bash
python tests/test_rq3_scripts.py      # known-answer tests
python tests/test_rq3_kappa.py
python src/rq3_scripts.py --label sample                                       # writes results/rq3_*_sample.*
python src/rq3_scripts.py --label full --parquet-dir data/full --out results/full/rq3
python src/rq3_kappa.py               # after the top-30 sheet is coded (docs/rq3_coding_guide.md)
```

The full run needs `data/full/artifacts/`, `data/full/artifact_siblings/` (Parquet mirror, pinned revision
`ebab174`) and `data/full/copy_counts_full.csv` from `src/build_copy_counts.py`. Copy counts always come from that
shared table.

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
- **Manual coding:** the 30 most-copied script-bundling skills are coded independently by two coders
  (`docs/rq3_coding_guide.md`), with Cohen's κ.

## Results (full data; see `results/full/rq3/`)

To be refreshed after the full re-run with the extended extension map. Numbers from the previous full run:

| | Full | Sample |
|---|---:|---:|
| Skills analysed | 1,876,437 | 12,990 |
| Bundle ≥1 script | 12.4% | 11.1% |
| Bundle nothing | 63.6% | 65.7% |
| Copied to 2+ repos: script vs text-only | 15.6% vs 16.4% | 17.0% vs 22.6% |
| Cliff's δ, script vs text-only | −0.004 (negligible) | −0.051 (negligible) |
| … excluding truncated listings | +0.009 (negligible) | −0.048 (negligible) |

**Reading:** script-bundling skills are reused about as widely as text-only skills. With 1.9M skills every p-value
is tiny, so the effect size carries the result; the sign even flips without truncated listings. Don't claim either
group is copied more. These are associations, not causes.

The sample's larger gap came from a sample skew (`results/full/sample_skew_check.txt`), so the sample's top-30
pattern (many security skills sharing one script) does **not** hold on full data. The full top 30 is led by
document, testing and skill-authoring skills whose names match a public vendor-published collection.

## Threats to validity

- Bundled files are recorded for one copy per skill, so labels describe that copy only.
- Classification is by file extension, without reading content: a `.py` file counts as a script whether or not it
  is ever run, and ambiguous extensions are mapped as `other` (`misc`). Unmapped extensions are reported in the summary.
- 13.4% of folder listings are truncated, so some script files may be missing; the sensitivity run addresses this.
- Copy count measures identical copies only; copies of a published collection count as reuse (Risk 3).
