# 3.1 Data and Pipeline

> Draft of the paper's Section 3.1 (owner: data pipeline). Anonymous, full-dataset numbers. Sections 3.2 to 4.3
> refer to it for the copy-count table, the representative copy, truncated folder listings and the sample skew.
> Every number is from a committed output; the sources are listed at the end. Code: `src/build_copy_counts.py`,
> `src/run_all.py`.

**Dataset.** We use GitSkills [dataset paper], which records the SKILL.md files publicly visible on GitHub in July 2026: 3,797,117 files in 282,200 repositories, grouped by content hash into 1,877,981 distinct skills. We read its Parquet mirror at a pinned revision and check every file against its published SHA-256 checksum. We developed and tested every analysis on the dataset's 13,000-skill SQLite sample, then ran it unchanged on the full data. All reported numbers are full-data numbers.

**Skills, occurrences and copy counts.** A *skill* is one distinct SKILL.md content, identified by its Git blob hash; recomputing the hash from the stored text matches for 1,877,939 of 1,877,981 skills. An *occurrence* is one skill in one repository. A skill's *copy count* is the number of distinct repositories that hold a byte-identical file. We count repositories rather than files because 193,594 skills appear at several paths within the same repository, which would otherwise add 669,975 copies. This gives 3,127,142 occurrences. Copy counts range from 1 to 951; 83.7% of skills have a copy count of 1, which we call *never copied*. One table, built once and shared by all three research questions, holds each skill's copy count and the properties of its representative copy, so every RQ uses the same definitions.

**Representative copy.** The dataset stores the full text, the parsed front matter and the folder listing for one copy of each skill, which it marks as the representative. All skill properties in RQ2 and RQ3 describe that copy. Identical SKILL.md files usually, but not always, bundle the same files: where two untruncated listings of the same skill could be compared, 152 of 1,032 differed. The listing is missing for 1,544 skills and truncated for 252,250 (13.4%), which undercounts bundled files. We therefore repeat every bundled-file test without truncated listings.

**Validation.** Twelve automated checks compare the table with the raw data. These include an independent recount of every copy count and the totals of rows and occurrences, and all twelve pass. Unit tests with hand-computed answers cover the table builder and each RQ's metrics. A single script rebuilds every result from the raw data. From a fresh clone it reproduces the committed sample results exactly; the full results are reproduced the same way.

**The sample is not representative.** Sample skills are those with the lowest hashes, and one bulk repository's skills cluster at low hashes. That repository holds 6.3% of sample skills but only 0.4% of all skills. It moves the sample's duplicated share from 50.4% to 56.4% and reverses RQ2's bundled-files result: without its skills the sample's odds ratio is 1.31, close to the full data's 1.39, instead of 0.70. We report the full data only. The full duplicated share, 1 − distinct skills / files = 50.5%, equals the dataset authors' figure.

**Limitations of the data.** Code search indexes only default branches and almost no forks: 3 of 282,200 repositories are forks, and the fork status of 515 is unknown. Copying by forking is therefore absent, and every count is a lower bound. A renamed repository can appear under two names; merging the 241 cases we detected would remove at most 436 of 3,127,142 occurrences, so we leave them as is. Identical copies include templates and bulk collections as well as deliberate reuse; Section 3.2 measures how much they matter.

---

**Sources (all relative to the repo root).**

| Claim | File |
|---|---|
| 3,797,117 files, 282,200 repos, 1,877,981 skills, 3,127,142 occurrences, max 951, 13.4% truncated, forks 3 / unknown 515 | `results/full/sample_skew_check.txt` |
| 83.7% never copied | `results/rq1_concentration_full.txt` |
| Hash check 1,877,939 of 1,877,981; 193,594 skills at several paths; 669,975 extra rows; 1,544 without listing; 152 of 1,032 | `results/full/data_notes_numbers.txt`, `docs/data_notes.md` §4–6, §11 |
| 241 renamed groups, 436 occurrences | `docs/data_notes.md` §5 |
| 12 checks pass | `results/validation_log_full.txt` |
| Sample skew (6.3% / 0.4%, 56.4% / 50.4%, odds ratios 0.70 / 1.31 / 1.39) | `results/full/sample_skew_check.txt` |
| 50.5% duplicated share | `results/full/duplication_share_full.txt` |
| Checksums and pinned revision | `src/download_full.py`, `results/full_run_log.md` |
