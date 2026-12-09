# Slide: Evaluation (Naraen, RQ2)

All numbers are from the **sample** (`python src/rq2_features.py`; `results/rq2_*_sample.*`). They are associations, not causes.

## Question
Which properties of a skill are associated with how widely it is reused?

## Data
- 13,000 unique SKILL.md files (one row per `file_sha`), with copy counts from Mahesh's table.
- Properties come from each skill's representative copy: skill length (`body_chars`), description length, and whether it bundles files (`sibling_count > 0`).
- **Widely copied** = copy count at or above the 90th percentile (**3** repos): 1,495 skills. **Never copied** = copy count 1: 10,146 skills. The other 1,359 skills (copy count 2) are left out of the comparison.

## Sanity checks
- Unique skills (13,000) and never-copied skills (10,146 = 78.0%) match RQ1's counts.
- Frontmatter is valid for 11,291 skills (86.9%), matching `docs/data_notes.md`. Missing (1,153) and malformed (556) frontmatter are counted, not dropped. 1,560 skills have no description and are left out of the description comparison only.
- The top-10% cutoff is 3, not 1, so the two groups don't overlap.
- 10 skills with no folder listing are left out of the bundled-files test. A rerun without truncated folder listings gives the same direction.
- Unit tests check Cliff's delta (+1, −1, 0 on known inputs), the group labels and the cutoff warning.

## Tests
- **Lengths:** medians and means side by side, Mann-Whitney U, and Cliff's delta = 2U/(n1·n2) − 1 (positive means widely copied skills are larger).
- **Bundled files:** chi-square test and odds ratio.
- **Why effect sizes:** with thousands of skills, even tiny differences get tiny p-values, so we judge the size of each difference, not the p-value. Holm correction across all properties comes after the midterm.

## Preliminary result
| Property | Widely copied | Never copied | Effect |
|---|---:|---:|---|
| Skill length, median chars | 5,343 | 4,455 | Cliff's δ = +0.09 (negligible) |
| Description length, median chars | 192 | 207 | Cliff's δ = −0.08 (negligible) |
| Bundles files | 28.0% | 35.9% | odds ratio 0.70 |

Widely copied skills are slightly longer, have slightly shorter descriptions, and bundle files a little less often. All three differences are small.

## Limits
- Bundled files are recorded for one copy per skill (`docs/data_notes.md`, section 11).
- Copy count is not the same as deliberate reuse: templates and scaffolding also create copies (Risk 3).
- Sample only. Full-dataset results come after the table is frozen.
