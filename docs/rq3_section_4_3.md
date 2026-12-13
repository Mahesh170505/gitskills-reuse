### 4.3 RQ3: Bundled scripts

**How often skills bundle scripts.** Of 1,876,437 skills, 232,805 (12.4%) bundle at least one script, 13.3% bundle
only documentation, 10.7% bundle other files and 63.6% bundle nothing (Table X). We classified 5,858,945 bundled
files; 27% are scripts, mostly Python, TypeScript, shell and JavaScript files. Only 0.7%
of files have an extension our map does not cover. Without truncated listings the share bundling scripts is 13.3%.

**Table X.** Skills by bundled content (full data; `results/full/rq3/rq3_table_full.csv`).

| Label | Skills | Share of skills | Copied to 2+ repos | Mean copy count |
|---|---:|---:|---:|---:|
| Scripts | 232,805 | 12.4% | 15.6% | 1.79 |
| Docs only | 249,621 | 13.3% | 16.1% | 1.77 |
| Other files | 199,847 | 10.7% | 20.3% | 1.84 |
| Nothing | 1,194,164 | 63.6% | 15.8% | 1.59 |

**Are they reused as widely?** Yes. 15.6% of script-bundling skills are copied to two or more repositories, against
16.4% of text-only skills, and every effect is negligible (Table Y). The sign of δ even flips when truncated listings
are removed (−0.004 to +0.009). Script-bundling skills are therefore reused about as widely as text-only skills,
neither more nor less.

**Table Y.** Copy counts compared (Mann-Whitney U, Holm-adjusted; `results/full/rq3/rq3_comparisons_full.csv`).

| Comparison | n (a / b) | Copied 2+ (a / b) | Cliff's δ | p (Holm) |
|---|---:|---:|---:|---:|
| Scripts vs text-only | 232,805 / 1,643,632 | 15.6% / 16.4% | −0.004 (negligible) | < 0.001 |
| … excluding truncated listings | 216,743 / 1,407,444 | 15.3% / 14.6% | +0.009 (negligible) | < 0.001 |
| Scripts vs docs only | 232,805 / 249,621 | 15.6% / 16.1% | −0.003 (negligible) | 0.002 |
| Scripts vs nothing bundled | 232,805 / 1,194,164 | 15.6% / 15.8% | +0.003 (negligible) | 0.002 |

**What the most reused scripts do.** The 30 most-copied script-bundling skills account for 11,466 occurrences.
Document processing is the largest category (9 skills: PDF, Word, Excel and PowerPoint tools and a GIF builder),
followed by skill authoring (7: creating, packaging, installing or evaluating skills and MCP servers), design (6),
code and security checks (3), workflow helpers (3) and testing and debugging (2). Several names recur with different
SKILL.md hashes (pdf, docx, xlsx, pptx, skill-creator, mcp-builder): they are versions of the same skills from a
public vendor-published collection. The most reused scripts are thus mostly copies of a few published skill packs,
not scripts written and shared by many independent authors.

**Sample vs full data.** On the sample, script-bundling skills looked less reused (17.0% vs 22.6% copied, δ = −0.051).
That gap came from a skew in the sample and disappears on full data.

**Answer to RQ3.** About one skill in eight bundles an executable script. Those skills are reused about as widely as
text-only skills, and the most-copied ones mainly process documents or help build skills.
