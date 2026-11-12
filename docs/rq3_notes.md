# RQ3 notes (sample), Mohammed

All numbers below are from `src/rq3_scripts.py` on the **sample** (`results/rq3_*_sample.*`).
Copy counts come from Mahesh's table, `results/copy_counts_sample.csv` (`src/build_copy_counts.py`).

Run: `python src/rq3_scripts.py --label sample`
Full dataset: `python src/rq3_scripts.py --label full --parquet-dir data/full`. This needs the `artifacts/` and
`artifact_siblings/` Parquet folders plus `data/full/copy_counts_full.csv`. Mahesh's full run so far downloaded
`artifacts/` and `repos/` only, so `artifact_siblings/` still has to be downloaded.

## Data findings the team needs to know

1. **Bundled files are recorded only for the representative copy** (agrees with `docs/data_notes.md` §6 and §11).
   RQ3 labels each skill by its representative's folder. This goes in threats to validity.
2. **The sample is SQLite; the full mirror is Parquet.** The script reads either one.
3. **Occurrences = 23,413 in the sample, not 29,786 rows.** The same SKILL.md can sit at several paths in one repo
   (`docs/data_notes.md` §5). Mahesh's table counts distinct repos, matching our rule.
4. **The folder listing is truncated for 1,755 of 13,000 skills (13.5%)** (`composition_truncated = 1`, folders above
   the listing cap). Most of these sit at `location_class = other`, often whole-repo folders. RQ3 reports a sensitivity run without them.
   10 skills have no listing at all and are dropped.
5. **The dataset's own `has_scripts` flag is not a "scripts/ folder" flag, and we don't use it.** It agrees with our
   extension-based label on 12,870 of 12,990 skills. It is never 1 when we say "no scripts", and it misses 120 skills where we found scripts.

## RQ3 method

- `docs/extension_map.csv` puts each extension into **script**, **documentation** or **other**, with a finer `kind`
  (interpreted, source, notebook, query, binary_executable / doc / config, data, template, asset, archive).
  An extensionless file whose first line starts with `#!` counts as a script. 52 rare extensions (321 files, 0.8%) are unmapped and count as other.
- Skill labels: `scripts` (≥1 script file), `docs_only` (only documentation files), `other_no_scripts`,
  `none` (no bundled files). **Text-only = any skill without scripts.**
- Test: two-sided Mann-Whitney U on copy counts, with Cliff's delta = 2U/(n1·n2) − 1 (positive means script skills are copied more).
  The script uses `src/stats_utils.py` once Nishant's version exists. Until then it uses a scipy fallback.

## Preliminary results (sample)

| | Skills | Share |
|---|---:|---:|
| Bundles ≥1 script | 1,446 | **11.1%** (12.1% excl. truncated) |
| Documentation only | 1,556 | 12.0% |
| Other files, no scripts | 1,458 | 11.2% |
| No bundled files | 8,530 | 65.7% |

| Comparison | Copied ≥2 repos | Cliff's δ | p |
|---|---:|---:|---:|
| Scripts (n=1,446) vs text-only (n=11,544) | 17.0% vs 22.6% | −0.05 (negligible) | 1.3e-5 |
| Same, excl. truncated folders | 17.0% vs 22.0% | −0.05 (negligible) | 6.5e-5 |
| Scripts vs docs-only | 17.0% vs 16.5% | +0.01 (negligible) | 0.68 |

**Reading:** the median copy count is 1 in every group, so the medians can't separate the groups. Report the share copied at least once.
Script-bundling skills are copied about as often as text-only skills. The small gap comes from skills with *no* bundled files,
which are copied slightly more often. The difference is statistically significant but negligible in size. These are associations, not causes.

**Top 30 (results/rq3_top30_script_skills_sample.csv):** led by caveman-compress (81 repos), security-ownership-map (72),
confluence-expert (54) and docx-official (48). Nine of the 30 are security skills that each ship a single `scripts/agent.py`.
They look like one generated collection, so flag them for the Risk 3 template/scaffolding labeling. *Never run these scripts.*
