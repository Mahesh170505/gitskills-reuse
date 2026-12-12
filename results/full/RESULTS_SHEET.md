# Results sheet: sample vs full dataset (updated 2026-12-12)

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
| Without repos holding ≥100 skills: never copied / top 1% / Gini | – | 94.3% / 12.2% / 0.172 |
| Repos holding ≥100 skills: share of repos / of occurrences | – | 1.0% / 50.0% |
| Top-50 skills labelled (pack / reuse / unclear / template) | – | 35 / 12 / 2 / 1 |

| RQ2: widely copied vs never copied | Sample ≥2 | Full ≥2 | Sample ≥3 | Full ≥3 |
|---|---:|---:|---:|---:|
| Widely copied skills | 2,854 | 306,088 | 1,495 | 133,464 |
| Never-copied skills | 10,146 | 1,571,893 | 10,146 | 1,571,893 |
| Skill length, Cliff's δ | +0.052 | +0.067 | +0.090 | +0.121 |
| Description length, Cliff's δ | −0.066 | −0.011 | −0.076 | −0.014 |
| Headings, Cliff's δ | **+0.151 small** | +0.144 | **+0.190 small** | **+0.182 small** |
| List items, Cliff's δ | +0.067 | +0.096 | +0.039 | +0.053 |
| Code blocks, Cliff's δ | +0.106 | +0.055 | **+0.208 small** | **+0.163 small** |
| Readability (Flesch), Cliff's δ | **−0.192 small** | **−0.211 small** | −0.139 | −0.102 |
| … median, widely vs never copied | 43.1 vs 48.7 | 42.5 vs 48.4 | 44.3 vs 48.7 | 45.4 vs 48.4 |
| Bundles files, odds ratio (share, widely vs never) | **0.73** (28.9% vs 35.9%) | **1.10** (38.3% vs 36.0%) | **0.70** (28.0% vs 35.9%) | **1.39** (43.9% vs 36.0%) |
| … excluding truncated listings | 0.74 (30.1% vs 36.8%) | 1.26 (42.2% vs 36.7%) | 0.66 (27.8% vs 36.8%) | 1.39 (44.7% vs 36.7%) |

Unmarked δ values are negligible (|δ| < 0.147). P-values are Holm-corrected across the seven properties at each cutoff; every full-data p is below 1e-15, and every sample p is below 0.02.
Readability is scored for every English skill: 1,290,115 of 1,877,981 on the full data (90,057 widely and 1,078,726 never copied at ≥3).

| RQ3: bundled scripts | Sample | Full |
|---|---:|---:|
| Bundles a script | 11.1% | 12.4% |
| Bundles nothing | 65.7% | 63.6% |
| In 2+ repos: script vs text-only | 17.0% vs 22.6% | 15.6% vs 16.4% |
| Cliff's δ, script vs text-only (Holm p) | −0.051 (p = 4e-5) | −0.004 (p = 2e-5) |
| … excluding truncated listings | −0.048 (p = 1e-4) | +0.009 (p = 3e-25) |
| Script skills missed by the dataset's `has_scripts` | 120 of 1,446 (8.3%) | 18,298 of 232,805 (7.9%) |
| Top 30 script skills by category (single coder) | – | DOC 9, SKILLDEV 7, DESIGN 6, CHECK 3, WORKFLOW 3, TEST 2 |

## Sensitivity: excluding truncated listings
- **RQ2:** bundled files keep their direction at both cutoffs. The other properties don't use folder listings.
- **RQ3:** the tiny gap changes sign. In 2+ repos: 15.3% script vs 14.6% text-only, instead of 15.6% vs 16.4%. Both effects are negligible, so "reused about equally" holds, but don't claim either group is copied more.
- **RQ1:** not affected; it doesn't use folder listings.

## Readability: all skills vs the 10% subsample
The RQ2 branch first scored readability on a 10% subsample (`--readability-fraction 0.1`), which keeps the lowest hashes. Scoring every skill changes only the readability row: at ≥3, δ −0.120 becomes −0.102 (still negligible) and the median of widely copied skills 44.9 becomes 45.4; at ≥2, δ −0.215 becomes −0.211 (still small). Every other RQ2 number is identical, and no conclusion changes.

## Flags: what changed from sample to full
1. **RQ2 bundled files reversed.** Widely copied skills bundle files *more* often, not less, at both cutoffs.
2. **RQ3's gap almost disappeared** (5.6 points to 0.7). "Reused about equally" still holds.
3. **RQ2's 90th-percentile cutoff moved from 3 to 2.** At ≥2, "widely copied" means every skill copied at all.
4. **Why: the sample is not random-like.** One bulk repo, `MikeCheng1208/BattleTree`, holds 6.3% of sample skills but 0.4% of full skills, because its indexed skills cluster at low hashes. Without them, the sample's duplicated share is 50.4% and its odds ratio (≥3) is 1.31, close to full.

The duplicated share on full data equals the dataset authors' 50.5%: same formula, same data. Our 56.4% came from the skewed sample.

## Sources
- Data, maximum Gini, flag 4: `results/full/sample_skew_check.txt`. Duplicated share: `results/full/duplication_share_full.txt`, `results/duplication_share_sample.txt`
- RQ1: `results/rq1_concentration_full.txt`, `results/rq1_concentration_sample.txt`; audit rows: `results/rq1_audit_full.txt`
- Most-copied skills: first row of `results/copy_counts_sample.csv`; `results/full_run_log.md`
- RQ2: `results/full/rq2/rq2_comparison_full_ge2.csv`, `..._ge3.csv`, `results/full/rq2/rq2_summary_full.txt`; sample: `results/rq2_comparison_sample_ge2.csv`, `..._ge3.csv`
- RQ3: `results/full/rq3/rq3_summary_full.json`, `rq3_comparisons_full.csv`, `rq3_coding_full.txt`; sample: `results/rq3_summary_sample.json`, `results/rq3_comparisons_sample.csv`
- Everything above is rebuilt by `python src/run_all.py` (see README).
