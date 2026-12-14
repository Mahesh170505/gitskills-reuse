# 4.2 RQ2: Which Skill Properties Are Associated with Reuse?

> Draft of the paper's Section 4.2 (owner: RQ2). Anonymous, full-dataset numbers. Paste into
> the report and renumber Table 3 / Figure 3 if the surrounding sections shift. Table and figure
> files: `results/full/rq2/`.

**Answer:** no single surface property separates widely copied skills from never-copied ones by more than a small margin; the strongest signals are structural, in that widely copied skills carry more headings and code blocks, but even these are small effects, and reuse is not explained by any one property we measured.

## Setup

We take one row per unique skill and attach the copy count from the copy-count table (Section 3.1). We compare two groups: **widely copied** skills, with a copy count of at least 3 (133,464 skills), and **never copied** skills, with a copy count of exactly 1 (1,571,893 skills). The 90th percentile of copy counts is 2 on the full data, so a strict top-10% cutoff would label every skill copied even once as widely copied; we therefore use a copy count of at least 3 as the primary cutoff, which contrasts clearly reused skills with never-copied ones, and report the at-least-2 cutoff alongside as a sensitivity check. The 172,624 skills copied exactly twice fall between the groups and are excluded from the primary comparison.

For each skill we measure seven properties of its representative copy: body length, description length, the counts of Markdown headings, list items and fenced code blocks, a Flesch Reading Ease score, and whether the skill bundles any files. Code blocks are removed before the readability score, which is reported only for skills whose prose passes an English check (1,290,115 skills). We compare the numeric properties with the Mann-Whitney U test and Cliff's delta, and the binary bundled-files property with a chi-square test and an odds ratio. Because we test seven properties, p-values are Holm-corrected across the family at each cutoff. With over a million skills almost any difference is significant, so we interpret effect sizes, calling an absolute Cliff's delta below 0.147 negligible and below 0.33 small (Romano et al.).

## Results

Widely copied skills are more structured. They carry more headings (median 13 vs 10, delta +0.18) and more code blocks (median 3 vs 2, delta +0.16), both small effects and the clearest signals in RQ2. They are slightly longer (median 5,896 vs 4,548 characters, delta +0.12), but length, list-item count and description length are all negligible, and description length even points the other way (median 202 vs 208, delta -0.01). Widely copied skills are also slightly harder to read, with a median Flesch Reading Ease of 45.4 vs 48.4 (delta -0.10, negligible at this cutoff, and -0.21, small, at the at-least-2 cutoff). Every p-value is below 0.001 after Holm correction; the full comparison is in Table 3.

**Table 3. RQ2 property comparison (full dataset, widely copied = copy count at least 3, n = 133,464; never copied, n = 1,571,893). All Holm-corrected p-values are below 0.001.**

| Property | Median, widely copied | Median, never copied | Effect size | Magnitude |
|---|---:|---:|---:|---|
| Heading count | 13 | 10 | delta +0.18 | small |
| Code-block count | 3 | 2 | delta +0.16 | small |
| Skill length (chars) | 5,896 | 4,548 | delta +0.12 | negligible |
| List-item count | 22 | 21 | delta +0.05 | negligible |
| Description length (chars) | 202 | 208 | delta -0.01 | negligible |
| Readability (Flesch) | 45.4 | 48.4 | delta -0.10 | negligible |
| Bundles files | 43.9% | 36.0% | odds ratio 1.39 | modest |

The bundled-files association reverses between the sample and the full data. On the sample, widely copied skills bundle files less often than never-copied ones (odds ratio 0.70); on the full data they bundle them more often (43.9% vs 36.0%, odds ratio 1.39). Excluding skills whose folder listing is truncated leaves the direction unchanged (44.7% vs 36.7%, odds ratio 1.39). The sample result was driven by one over-represented repository (Section 3.1); the full-data effect is stable but modest. Figure 3 shows the distributions of the six numeric properties for the two groups; the heading and code-block panels separate the groups most clearly, while the length, description and readability panels overlap.

**Figure 3. Distributions of the six numeric properties for widely copied and never-copied skills (full dataset, copy count at least 3): skill length, heading count, code-block count, description length, list-item count and Flesch Reading Ease. Skill length and description length are on a log scale.** (`results/full/rq2/rq2_lengths_full_ge3.png`)

We count rather than drop skills with imperfect front matter: 86.6% of skills have valid YAML front matter, 9.2% have none, and 4.3% are malformed. Skills with no description (228,641) are excluded from the description comparison only, and skills with no folder listing (1,544) from the bundled-files comparison only.

## Interpretation

Widely copied skills look slightly more developed than never-copied ones: a little longer, more structured, bundling files somewhat more often, and marginally harder to read as prose. But no property reaches even a medium effect, and most are negligible, so none of these surface features predicts reuse on its own. This fits RQ1, where reuse is concentrated in a small set of skills that mostly spread as published collections rather than on the strength of any single property.

## Threats to validity (RQ2)

- **Readability formula (construct).** Flesch Reading Ease was designed for ordinary English prose, not for technical instructions aimed at an agent. We strip code blocks and score English skills only, but inline jargon, file paths and command names remain, the English filter is a heuristic, and a readable score may not reflect how usable a skill is for an agent. We treat readability as indicative only.
- **One copy per skill (construct).** Bundled-file and structure properties come from each skill's single representative copy. The dataset does not record whether other copies bundle the same files, so these properties describe one copy per unique skill, not every occurrence.
- **Copy count is not deliberate reuse (construct).** Identical files also arise from templates and scaffolding tools, which inflate copy counts without reflecting a choice to reuse a skill.
- **Cutoff choice (internal).** The at-least-3 cutoff is a judgement call, made because the 90th percentile is 2. Every effect has the same direction at the at-least-2 cutoff, so the finding does not depend on the choice.
- **Coverage (external).** GitHub code search indexes default branches only, misses most forks, and skips very large files, so every count is a lower bound.
