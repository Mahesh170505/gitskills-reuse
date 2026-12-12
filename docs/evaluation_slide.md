# Evaluation Slide: RQ2 (Skill Properties)

**Question:** Which properties of a skill are associated with how widely it is reused?

> Numbers below are from the **sample** (13,000 skills), used for the midterm. The full-dataset
> update is at the bottom. All claims are associations, not causes.

---

## The two groups

| Group | Definition | Skills |
|---|---|---:|
| Widely copied | Copy count at or above the 90th percentile (3+ repos) | 1,495 |
| Never copied | Copy count of 1 | 10,146 |

Skills copied exactly twice (1,359) sit between the groups and are left out of the comparison.

## Properties and tests

| Property | Test |
|---|---|
| Skill length, description length | Mann-Whitney U with Cliff's delta |
| Bundles files (yes / no) | Chi-square with an odds ratio |

**Why effect sizes:** with this many skills, even tiny differences come out statistically
significant, so we judge the size of each difference (Cliff's delta), not the p-value.

## Sanity checks

1. Unique skills (13,000) and never-copied skills (78.0%) match RQ1's counts.
2. Front matter is valid for 86.9% of skills. Missing (1,153) and malformed (556) are counted, not dropped.
3. The 90th-percentile cutoff is 3, not 1, so the two groups do not overlap.
4. Rerunning the bundled-files test without truncated folder listings gives the same direction.
5. Unit tests cover Cliff's delta (+1, -1, 0 on known inputs), the group labels and the cutoff warning.

## Result (sample)

| Property | Widely copied | Never copied | Effect |
|---|---:|---:|---|
| Skill length (median chars) | 5,343 | 4,455 | delta +0.09, negligible |
| Description length (median chars) | 192 | 207 | delta -0.08, negligible |
| Bundles files | 28.0% | 35.9% | odds ratio 0.70 |

Widely copied skills are slightly longer, have slightly shorter descriptions, and bundle files
a little less often. All three differences are small.

## Limits

- Bundled files are recorded for one copy per skill.
- A copy is not always deliberate reuse: templates and scaffolding create copies too.
- Sample only, so the full dataset is what to report.

---

## Update: full dataset

Two things changed on the full data (1,877,981 skills), so use these for the final report:

1. **Bundled files reversed.** Widely copied skills bundle files **more** often, not less
   (odds ratio 1.39 at 3+ repos). The sample result (0.70) came from one over-represented repository.
2. **New measures added.** Headings, list items, code blocks, Flesch readability and a Holm
   correction are in `docs/rq2_results.md`.
