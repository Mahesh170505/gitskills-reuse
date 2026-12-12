# RQ3: coding the 30 most-copied script-bundling skills

Input: `docs/rq3_top30_coding_full.csv`, built from `results/full/rq3/rq3_top30_script_skills_full.csv`.
Output: `python src/rq3_kappa.py` turns the filled sheet into agreement statistics and a category table.

## Procedure

1. Two coders work **independently**. Coder A fills `coder_a`, coder B fills `coder_b`. Don't look at the other column until both are complete.
2. For each row, read the SKILL.md and the listed `script_files` on GitHub (`github_url`). **Never run any script**: they are untrusted code. The linked repo shows its current state, which can differ from the July 2026 snapshot, so check that the listed file names still match.
3. Assign exactly **one** category code from the table below: the main job the scripts do for the skill.
4. Run `python src/rq3_kappa.py` to compute Cohen's κ on the raw codes.
5. Then discuss every disagreement, write the agreed code in `final`, and add a short reason in `notes`.
6. Re-run `python src/rq3_kappa.py`. It reports κ (from `coder_a` vs `coder_b`) and the category counts (from `final`).

## Categories

| Code | Category | The scripts mainly... | Examples of names |
|---|---|---|---|
| `DOC` | Document and media processing | read, convert, fill or validate files such as PDF, Office documents, images or GIFs | pdf, docx, xlsx, pptx, gif creator |
| `TEST` | Testing and debugging | drive a browser or app under test, start and stop servers for tests, or help find bugs | webapp-testing, debugging helpers |
| `DESIGN` | Design and UI generation | generate or search design tokens, styles, palettes, layouts or art | design systems, UI styling, art generators |
| `SKILLDEV` | Skill and tool authoring | create, validate, package, install or evaluate skills, plugins or MCP servers | skill-creator, skill-installer, mcp-builder |
| `CHECK` | Code and security checks | scan or audit a codebase or API (security, style, performance, mobile) | vulnerability scanner, API validator |
| `WORKFLOW` | Workflow helpers | support the agent's working process (local helper servers, rendering, loops, templates) | brainstorming server, graph rendering |
| `OTHER` | Other | do something none of the above covers; explain in `notes` | |

Decision rules:
- Code the **purpose of the scripts**, not the topic of the SKILL.md.
- Several scripts with different jobs: pick the job the SKILL.md relies on most.
- Test files for the skill's own scripts (e.g. `test_*.py`) don't change the code.
- Unsure: pick the closest code and explain in `notes`. Use `OTHER` only when nothing fits.

## Reporting

Report κ with Landis and Koch's labels (κ ≥ 0.61 substantial, ≥ 0.81 almost perfect), the number of disagreements
resolved, and the category counts from `final`. If κ < 0.61, refine the definitions above and recode **from scratch**
rather than editing the old codes.

Note for the write-up: many top-30 names (pdf, docx, xlsx, pptx, skill-creator, mcp-builder, webapp-testing,
slack-gif-creator, algorithmic-art) match skills in a public vendor-published skill collection, and several appear more
than once in different versions (different SKILL.md hashes). Record in `notes` where a skill looks like a copy of such
a published collection; this is the Risk 3 question (genuine reuse vs. copying of a template collection).
