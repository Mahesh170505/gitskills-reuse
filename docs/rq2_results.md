# RQ2 Results

**Research question.** Which properties of a skill are associated with how widely it is reused?

> Anonymous draft for the paper. Every number is labelled **sample** (13,000 unique skills) or **full** (1,877,981 unique skills). All claims are associations, not causes.
>
> Source: `src/rq2_features.py`. Tables: `results/full/rq2/` (full) and `results/rq2_*` (sample).

---

## Summary

| Property | Direction (widely copied vs never copied) | Effect size | Data |
|---|---|---|---|
| Skill length | Slightly longer | +0.12, negligible | full |
| Description length | Barely shorter | -0.01, negligible | full |
| Heading count | More headings | +0.19, small | sample |
| Code-block count | More code blocks | +0.21, small | sample |
| List-item count | About the same | +0.04, negligible | sample |
| Readability (Flesch) | Slightly harder to read | -0.14, negligible | sample |
| Bundles files | More likely to bundle files | OR 1.39, modest | full |

**Bottom line:** no single surface property separates widely copied skills from never-copied ones by more than a small margin. Reuse is not explained by any one property we measured.

---

## Method

1. **Unit.** One row per unique `SKILL.md`, identified by content hash.
2. **Outcome.** Copy count, the number of distinct repositories holding a byte-identical file, taken from the copy-count table.
3. **Groups.** *Widely copied* skills have a copy count at or above a cutoff; *never copied* skills have a copy count of exactly one. The 90th-percentile cutoff is 3 copies on the sample and 2 on the full dataset, so we report both a `>=2` and a `>=3` cutoff.
4. **Properties measured** (on each skill's representative copy):
   - body length in characters
   - description length
   - number of Markdown headings, list items and fenced code blocks
   - Flesch Reading Ease (code blocks removed first; scored only for skills that pass an English check)
   - whether the skill bundles any files
5. **Tests.**
   - Lengths, structure counts and readability: Mann-Whitney U with Cliff's delta, `2U / (n1 * n2) - 1`.
   - Bundled files (binary): chi-square with an odds ratio.
   - P-values are Holm-corrected across the family of properties at each cutoff.
6. **Reading the results.** With over a million skills almost any difference is statistically significant, so we judge effect sizes, not p-values. Following Romano et al., we call `|delta|` below 0.147 negligible and below 0.33 small.

---

## Results

### Length and description

Widely copied skills are slightly longer than never-copied ones, and the gap grows with the cutoff, but it stays negligible.

| Measure (full data) | Widely copied | Never copied | Cliff's delta |
|---|---:|---:|---:|
| Median body length, `>=2` | 4,903 | 4,548 | +0.067 |
| Median body length, `>=3` | 5,896 | 4,548 | +0.121 |
| Median description, `>=3` | 202 | 208 | -0.014 |

Description length barely differs and points the other way. Every p-value is below 0.001 after Holm correction.

### Structure (sample; full run pending)

Widely copied skills carry more headings and more code blocks. This is the clearest signal in RQ2, though still a small effect, and it awaits confirmation on the full dataset.

| Measure (sample, `>=3`) | Widely copied | Never copied | Cliff's delta | Effect |
|---|---:|---:|---:|---|
| Median heading count | 13 | 10 | +0.19 | small |
| Median code-block count | 4 | 1 | +0.21 | small |
| Median list-item count | 22 | 21 | +0.04 | negligible |

### Readability (sample; full run pending)

Widely copied skills are slightly harder to read: median Flesch Reading Ease 44.3 vs 48.7 (delta -0.14, negligible). Readability was scored for 8,927 of the 13,000 sample skills; the rest were non-English or too short.

The direction fits the structure result, since longer, more code-heavy skills score lower on a prose readability formula, but the effect is negligible, and the formula's fit to technical content is itself a threat to validity (see below).

### Bundled files: reversed from the sample

On the sample, widely copied skills bundle files **less** often than never-copied ones (odds ratio 0.70 at `>=3`). On the full dataset the association **reverses**: widely copied skills bundle files **more** often.

| Cutoff (full data) | Widely copied bundle files | Never copied bundle files | Odds ratio |
|---|---:|---:|---:|
| `>=2` | 38.3% | 36.0% | 1.10 |
| `>=3` | 43.9% | 36.0% | 1.39 |
| `>=3`, excluding truncated listings | 44.7% | 36.7% | 1.39 |

The sample reversal is an artefact of one bulk repository that is over-represented at low content hashes. On the full dataset the effect is stable and modest.

### Front matter

We count rather than drop skills with missing or malformed YAML front matter.

| Front matter | Full | Sample |
|---|---:|---:|
| Valid | 86.6% | 86.9% |
| Missing | 9.2% | 8.9% |
| Malformed | 4.3% | 4.3% |

Skills with no description are excluded from the description comparison only.

---

## Takeaway

No single surface property separates widely copied skills from never-copied ones by more than a small margin. Widely copied skills tend to be a little longer, more structured (more headings and code blocks), slightly harder to read, and somewhat more likely to bundle files, but each association is small or negligible. Reuse is not explained by any one property we measured.

---

## Threats to validity

1. **Readability formula.** Flesch Reading Ease was designed for ordinary English prose, not for technical instructions aimed at an AI agent. We strip code blocks and score English skills only, but inline jargon, file paths and command names remain, the English filter is a heuristic, and a "readable" score may not reflect how usable a skill is for an agent. We treat readability as indicative only.
2. **One copy per skill.** Bundled-file and structure properties come from each skill's single representative copy. The dataset does not record whether other copies bundle the same files, so these properties describe one copy per unique skill, not every occurrence.
3. **Copy count is not deliberate reuse.** Identical files also arise from templates and scaffolding tools, which inflate copy counts without reflecting a choice to reuse a skill.
4. **Sample skew.** The sample is drawn by lowest content hash and is over-weighted toward one bulk repository, which reversed the bundled-files direction. Full-dataset numbers are the ones to report.
5. **Coverage.** GitHub code search indexes default branches only, misses most forks, and skips very large files, so every count is a lower bound.
6. **Pending.** Structure and readability are reported on the sample. The full-dataset run and its Holm-corrected p-values are still to be produced.
