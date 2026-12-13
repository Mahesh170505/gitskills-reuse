### 3.4 RQ3: Bundled scripts

**Unit and labels.** We analyse one row per unique SKILL.md. The dataset lists the files bundled next to a skill
(its folder listing) for one representative copy of each SKILL.md, so a skill's label describes that copy. We drop
1,544 skills whose listing was never fetched, leaving 1,876,437 skills. Every bundled file is classified as a
*script*, *documentation* or *other* by its extension, using a hand-built map of known extensions
(`docs/extension_map.csv`). A file without an extension counts as a script if it starts with `#!`. We read only file
names and the first two characters of each file, and never run any bundled file. Each skill then gets one label:
*scripts* (at least one script file), *docs only* (only documentation files), *other files* (no scripts, at least one
non-documentation file) or *nothing* (no bundled files). A skill is *text-only* if it has no script.

**Comparisons.** We compare copy counts (Section 3.1) between script-bundling and text-only skills with a two-sided
Mann-Whitney U test and Cliff's δ (positive: script-bundling skills are copied more), interpreted with Romano et
al.'s thresholds. We also compare scripts against docs-only skills and against skills with nothing bundled, and
apply the Holm correction across the four tests. Because the median copy count is 1 in every group, we also report
the share of each group copied to two or more repositories. With 1.9 million skills even tiny differences are
significant, so we interpret the effect size, not the p-value.

**Sensitivity.** 13.4% of folder listings (252,250 skills) are truncated in the dataset, so some scripts may be
missing. We repeat the main comparison without truncated listings.

**Manual coding.** To see what the most reused scripts do, we coded the 30 most-copied script-bundling skills into
one of seven categories by the main job of their scripts (document processing, testing, design, skill authoring,
code checks, workflow helpers, other; `docs/rq3_coding_guide.md`). One author coded them, starting from codes an AI
assistant drafted from the script names. We report category counts only, with no inter-rater agreement.
