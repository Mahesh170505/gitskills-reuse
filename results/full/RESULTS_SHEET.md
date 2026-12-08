# Results sheet: sample vs full dataset (2026-12-08)

**Use the full numbers.** Sample and full use the same code and definitions. An occurrence is one skill in one repo.
All results are associations, not causes.

| DATA | Sample | Full |
|---|---:|---:|
| Unique SKILL.md | 13,000 | 1,877,981 |
| Occurrences (skill-repo pairs) | 23,413 | 3,127,142 |
| Files | 29,786 | 3,797,117 |
| Repos | 11,841 | 282,200 |
| Max copy count | 132 | 951 |
| Duplicated share (1 − unique / files) | 56.4% | 50.5% |
| Truncated listings | 1,755 (13.5%) | 252,250 (13.4%) |
| Forks (status unknown) | 0 (37) | 3 (515) |
| N: RQ1 / RQ3 | 13,000 / 12,990 | 1,877,981 / 1,876,437 |
| N: RQ2, cutoff ≥2 / ≥3 | 13,000 / 11,641 | 1,877,981 / 1,705,357 |

| RQ1: concentration | Sample | Full |
|---|---:|---:|
| Never copied (1 repo): share of skills | 78.0% | 83.7% |
| … their share of occurrences | 43.3% | 50.3% |
| Top 10% of skills: share of occurrences | 42.6% | 42.2% |
| Top 1% of skills: share of occurrences | 18.8% | 21.4% |
| Gini (maximum possible) | 0.405 (0.445) | 0.377 (0.399) |
| Most-copied skill | shadcn, 132 repos | frontend-design, 951 repos |

| RQ2: widely copied vs never copied | Sample ≥2 | Full ≥2 | Sample ≥3 | Full ≥3 |
|---|---:|---:|---:|---:|
| Widely copied skills | 2,854 | 306,088 | 1,495 | 133,464 |
| Never-copied skills | 10,146 | 1,571,893 | 10,146 | 1,571,893 |
| Skill length, Cliff's δ | +0.052 (p = 2e-5) | +0.067 (p < 1e-300) | +0.090 (p = 2e-8) | +0.121 (p < 1e-300) |
| Description length, Cliff's δ | −0.066 (p = 4e-7) | −0.011 (p = 3e-20) | −0.076 (p = 3e-6) | −0.014 (p = 2e-16) |
| Bundles files, odds ratio | **0.73** (p = 4e-12) | **1.10** (p = 1e-132) | **0.70** (p = 3e-9) | **1.39** (p < 1e-300) |
| … excluding truncated listings | 0.74 (p = 2e-9) | 1.26 (p < 1e-300) | 0.66 (p = 8e-11) | 1.39 (p < 1e-300) |

All δ values are negligible (below 0.147). P-values have no Holm correction yet.

| RQ3: bundled scripts | Sample | Full |
|---|---:|---:|
| Bundles a script | 11.1% | 12.4% |
| Bundles nothing | 65.7% | 63.6% |
| In 2+ repos: script vs text-only | 17.0% vs 22.6% | 15.6% vs 16.4% |
| Cliff's δ, script vs text-only | −0.051 (p = 1e-5) | −0.004 (p = 1e-5) |
| … excluding truncated listings | −0.048 (p = 7e-5) | +0.009 (p = 3e-26) |
| Script skills missed by the dataset's `has_scripts` | 120 of 1,446 (8.3%) | 17,639 of 232,146 (7.6%) |

## Sensitivity: excluding truncated listings
- **RQ2:** no change in direction at either cutoff.
- **RQ3:** the tiny gap changes sign. In 2+ repos: 15.3% script vs 14.6% text-only, instead of 15.6% vs 16.4%. Both effects are negligible, so "reused about equally" holds, but don't claim either group is copied more.
- **RQ1:** not affected; it doesn't use folder listings.

## Flags: what changed from sample to full
1. **RQ2 bundled files reversed.** Widely copied skills bundle files *more* often, not less, at both cutoffs.
2. **RQ3's gap almost disappeared** (5.6 points to 0.7). "Reused about equally" still holds.
3. **RQ2's 90th-percentile cutoff moved from 3 to 2.** At ≥2, "widely copied" means every skill copied at all.
4. **Why: the sample is not random-like.** One bulk repo, `MikeCheng1208/BattleTree`, holds 6.3% of sample skills but 0.4% of full skills, because its indexed skills cluster at low hashes. Without them, the sample's duplicated share is 50.4% and its odds ratio (≥3) is 1.31, close to full.

The duplicated share on full data equals the dataset authors' 50.5%: same formula, same data. Our 56.4% came from the skewed sample.

## Sources
- Data, maximum Gini, flag 4: `results/full/sample_skew_check.txt`. Duplicated share: `results/full/duplication_share_full.txt`, `results/duplication_share_sample.txt`
- RQ1 full: `results/full/rq1/rq1_concentration_full.txt`. Sample: `results/rq1_concentration_sample.txt` on the RQ1 analysis branch
- Most-copied skills: first row of `results/copy_counts_sample.csv`; `results/full_run_log.md`
- RQ2 full and sample ≥2: `results/full/rq2/rq2_comparison_*.csv`. Sample ≥3: `results/rq2_comparison_sample.csv` on the RQ2 analysis branch
- RQ3 full: `results/full/rq3/rq3_summary_full.json`. Sample: `results/rq3_summary_sample.json` on the RQ3 analysis branch
