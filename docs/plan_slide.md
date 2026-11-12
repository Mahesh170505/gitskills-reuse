# Slide 4: The Plan (Mohammed)

## Timeline
| Week | Milestone |
|---|---|
| Nov 12–17 | TA check-in · copy-count table v1 frozen on sample (Mahesh) |
| Nov 18–24 | Full-dataset run (41 GB SQLite) · RQ1–3 re-run on full |
| Nov 25–Dec 1 | RQ2 readability + structure, Holm · RQ1 template labeling · RQ3 top-30 categories + Cohen's κ |
| Dec 2–8 | Results sections drafted · `run_all.py` + fresh-clone test |
| Dec 9–15 | Edit, check every number against results/ · **submit Dec 15** |
| After | MSR abstract Dec 18 · paper Dec 23 (AoE) |

## Who does what
- **Mahesh**: data pipeline, copy-count table, full-dataset runs, Data/Pipeline sections
- **Nishant**: RQ1 concentration, shared stats module, template audit, final editing + submission
- **Naraen**: RQ2 skill properties, readability/structure, Holm correction
- **Mohammed**: RQ3 scripts, extension map, script categorization, timeline tracking

## Risks: status
1. **Memory**: did not come up. Copy counts on the full dataset (6.5 GB Parquet) ran in about 3 s at 2.4 GB peak memory on a 16 GB laptop, so batching isn't needed (`results/full_run_log.md`).
2. **Schema**: **came up.** The sample is SQLite, not Parquet. Bundled files are recorded only for one copy. 13.5% of folder listings are truncated. Metric definitions adjusted, and a sensitivity run excludes truncated folders.
3. **Copy count ≠ reuse**: **came up.** 9 of RQ3's top 30 look like one generated collection. We'll label templates/scaffolding and re-run without them.
4. **Readability**: not reached yet (RQ2, after midterm). Plan unchanged.
