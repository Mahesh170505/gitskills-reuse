# RQ3: coding the 30 most-copied script-bundling skills

Input: `docs/rq3_top30_coding_full.csv`, built from `results/full/rq3/rq3_top30_script_skills_full.csv`.
Output: `python src/rq3_kappa.py --single-coder` turns the filled sheet into a category table
(`results/full/rq3/rq3_top30_categories_full.csv` and `rq3_coding_full.txt`).

## Procedure

The sheet is coded by **one coder**. Codes were first drafted with AI assistance from the script names, then checked
by hand against each skill's SKILL.md.

1. For each row, read the SKILL.md and the listed `script_files`. **Never run any script**: they are untrusted code.
   The linked repo shows its current state, which can differ from the July 2026 snapshot: confirm that the SKILL.md
   still has the same Git blob hash as `file_sha`, and if the repo is gone or changed, use another repo holding the
   same hash.
2. Assign exactly **one** category code from the table below, the main job the scripts do for the skill, in `coder_a`.
   Copy it to `final`; `coder_b` stays empty.
3. In `notes`, say what the SKILL.md shows the scripts doing. Mark close calls `BORDERLINE` and name the other
   plausible code.
4. Run `python src/rq3_kappa.py --single-coder` to count the categories from `coder_a`.

The script still supports a second coder: fill `coder_b` independently, without looking at `coder_a`, and run
`python src/rq3_kappa.py` without the flag to get Cohen's κ.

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

Report the category counts (skills and occurrences per code) and the number of borderline rows. With one coder
there is no inter-rater agreement: state this, and the AI-assisted first draft, as a threat to validity.

Note for the write-up: many top-30 names (pdf, docx, xlsx, pptx, skill-creator, mcp-builder, webapp-testing,
slack-gif-creator, algorithmic-art) match skills in a public vendor-published skill collection, and several appear more
than once in different versions (different SKILL.md hashes). Record in `notes` where a skill looks like a copy of such
a published collection; this is the Risk 3 question (genuine reuse vs. copying of a template collection).
