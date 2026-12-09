# RQ2 Results (draft for the paper)

**RQ2. Which properties of a skill are associated with how widely it is reused?**

Anonymous draft. Every number is labelled *sample* (13,000 unique skills) or *full*
(1,877,981 unique skills). All claims are associations, not causes. Produced by
`src/rq2_features.py`; tables in `results/full/rq2/` (full) and `results/rq2_*` (sample).

## Method

We take one row per unique `SKILL.md` (identified by content hash) and attach its copy
count — the number of distinct repositories holding a byte-identical file — from the
copy-count table. For each skill we measure seven properties of its representative copy:
body length in characters, description length, the number of Markdown headings, list items
and fenced code blocks in the body, a Flesch Reading Ease score, and whether the skill
bundles any files. Code blocks are removed before the readability score is computed, and the
score is reported only for skills whose prose passes a simple English check (mostly ASCII
letters and a normal share of English function words); skills that fail it are left out of
that property only.

We compare two groups: **widely copied** skills, whose copy count is at least a cutoff, and
**never copied** skills, with a copy count of exactly one. The 90th-percentile cutoff is
three copies on the sample and two on the full dataset, so we report both a `>=2` and a `>=3`
cutoff for comparability. Lengths, structure counts and readability are compared with the
Mann-Whitney U test and Cliff's delta (`2U / (n1 * n2) - 1`); bundled files, a binary
property, with a chi-square test and an odds ratio. Because we test many properties, p-values
are Holm-corrected across the family of properties at each cutoff. With more than a million
skills, almost any difference is statistically significant, so we read the effect sizes, not
the p-values. We label |delta| below 0.147 negligible, below 0.33 small, following Romano et
al.

## Results

**Length and description.** Widely copied skills are slightly longer than never-copied ones,
and the gap grows with the cutoff, but it stays negligible: on the full dataset the median
body is 4,903 vs 4,548 characters at `>=2` (delta +0.067) and 5,896 vs 4,548 at `>=3` (delta
+0.121). Description length barely differs and points the other way (median 202 vs 208 at
`>=3`, delta −0.014, negligible). Every p-value is below 0.001 after Holm correction.

**Structure (sample; full run pending).** Widely copied skills carry more headings and more
code blocks. On the sample at `>=3` the median heading count is 13 vs 10 (delta +0.19, small)
and the median code-block count is 4 vs 1 (delta +0.21, small); list items barely differ
(delta +0.04, negligible). This is the clearest signal in RQ2, though still a small effect,
and it awaits confirmation on the full dataset.

**Readability (sample; full run pending).** Widely copied skills are slightly *harder* to
read: on the sample at `>=3` the median Flesch Reading Ease is 44.3 vs 48.7 (delta −0.14,
negligible). Readability was scored for 8,927 of the 13,000 sample skills; the rest were
non-English or too short. The direction fits the structure result — longer, more code-heavy
skills score lower on a prose readability formula — but the effect is negligible and the
formula's fit to technical content is itself a threat to validity (below).

**Bundled files — reversed from the sample.** On the sample, widely copied skills bundle
files *less* often than never-copied ones (odds ratio 0.70 at `>=3`). On the full dataset the
association **reverses**: widely copied skills bundle files *more* often — odds ratio 1.10 at
`>=2` and 1.39 at `>=3` (38.3% and 43.9% bundling files, vs 36.0% of never-copied skills).
Excluding skills whose folder listing was truncated leaves the direction unchanged (1.26 and
1.39). The sample reversal is an artefact of one bulk repository that is over-represented at
low content hashes; on the full dataset the effect is stable and modest.

**Front matter.** We count rather than drop skills with missing or malformed YAML front
matter: on the full dataset 86.6% are valid, 9.2% have no front matter, and 4.3% are
malformed (sample: 86.9% / 8.9% / 4.3%). Skills with no description are excluded from the
description comparison only.

## Takeaway

No single surface property separates widely copied skills from never-copied ones by more than
a small margin. Widely copied skills tend to be a little longer, more structured (more
headings and code blocks), slightly harder to read, and somewhat more likely to bundle files,
but each association is small or negligible. Reuse is not explained by any one property we
measured.

## Threats to validity

- **Readability formula.** Flesch Reading Ease was designed for ordinary English prose, not
  for technical instructions aimed at an AI agent. We strip code blocks and score English
  skills only, but inline jargon, file paths and command names remain, the English filter is a
  heuristic, and a "readable" score may not reflect how usable a skill is for an agent. We
  therefore treat readability as indicative only.
- **One copy per skill.** Bundled-file and structure properties come from each skill's single
  representative copy. The dataset does not record whether other copies bundle the same files,
  so these properties describe one copy per unique skill, not every occurrence.
- **Copy count is not deliberate reuse.** Identical files also arise from templates and
  scaffolding tools, which inflate copy counts without reflecting a choice to reuse a skill.
- **Sample skew.** The sample is drawn by lowest content hash and is over-weighted toward one
  bulk repository, which reversed the bundled-files direction. Full-dataset numbers are the
  ones to report.
- **Coverage.** GitHub code search indexes default branches only, misses most forks, and skips
  very large files, so every count is a lower bound.
- **Pending.** Structure and readability are reported on the sample; the full-dataset run and
  its Holm-corrected p-values are still to be produced.
