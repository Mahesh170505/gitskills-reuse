# RQ2 contribution: independent coding of the top-30 script skills

This is the second coder's pass for the RQ3 top-30 categorization (`docs/rq3_coding_guide.md`).
My codes are in `docs/rq2_top30_coder_b.csv`, one row per skill, ready to paste into the
`coder_b` column of `docs/rq3_top30_coding_full.csv`.

## Status: not finishable yet

The shared sheet has **both** `coder_a` and `coder_b` empty, and `src/rq3_kappa.py` needs both
columns filled. So:

- **Done (my part):** I coded all 30 skills independently (`coder_b`).
- **Blocked:** Cohen's kappa, the disagreement pass, and the `final` category counts need the
  other coder's `coder_a` column, which is still empty. That is the RQ3 owner's column.

## How to finish

1. Paste my `coder_b` codes into `docs/rq3_top30_coding_full.csv`.
2. The other coder fills `coder_a` **without looking at `coder_b`**.
3. Run `python src/rq3_kappa.py` for Cohen's kappa and the confusion table.
4. Discuss every disagreement, write the agreed code in `final`, add a reason in `notes`.
5. Re-run `python src/rq3_kappa.py` for the final category counts.

## Please review before this counts as a human coding

These codes were drafted from each skill's name and its script file names, following the
guide's rule to code the purpose of the scripts. For the kappa to be a valid two-coder
reliability measure, they need to be your own independent judgment, so please read each skill
and its scripts on the linked repo and adjust any you disagree with before they go in the
paper. Pay attention to the borderline rows below.

## My category counts

| Code | Category | Skills |
|---|---|---:|
| DOC | Document and media processing | 9 |
| SKILLDEV | Skill and tool authoring | 7 |
| DESIGN | Design and UI generation | 6 |
| WORKFLOW | Workflow helpers | 3 |
| CHECK | Code and security checks | 3 |
| TEST | Testing and debugging | 2 |
| OTHER | Other | 0 |

## Borderline rows to check on GitHub

| Rank | Skill | My code | Why it is borderline |
|---|---|---|---|
| 18 | writing-skills | WORKFLOW | `render-graphs.js` renders graphs. The guide lists graph rendering under WORKFLOW, but it could read as DOC. |
| 19 | diagnose | WORKFLOW | The skill name suggests TEST, but the only script is a human-in-the-loop loop template (`hitl-loop.template.sh`). |
| 29 | mobile-design | CHECK | The skill name suggests DESIGN, but the script `mobile_audit.py` audits mobile code, and the guide lists mobile under CHECK. |

## Observations for the write-up (Risk 3)

- **Published collection.** Many of the top-30 match a public vendor-published skill
  collection: `pdf`, `docx`, `xlsx`, `pptx`, `skill-creator`, `mcp-builder`, `webapp-testing`,
  `slack-gif-creator`, `algorithmic-art`. Their high copy counts look like copying of that
  collection rather than independent reuse.
- **Same skill, several versions.** `skill-creator` appears four times (ranks 7, 15, 20, 27),
  and `pdf`, `docx`, `pptx`, `xlsx` and `mcp-builder` each appear twice, as different SKILL.md
  hashes. Document-processing and skill-authoring skills dominate the list.
