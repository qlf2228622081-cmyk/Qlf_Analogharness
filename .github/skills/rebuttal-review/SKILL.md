---
name: rebuttal-review
description: "Use when IOT needs reviewer-style critique, rebuttal preparation, novelty risk analysis, evidence-gap checking, or desk-reject risk review for a paper draft, method plan, or experiment claim set."
---

# Rebuttal Review

## Core Role

Use this skill to pressure-test IOT research claims like a careful reviewer. It finds weak novelty framing, missing baselines, unsupported result claims, unclear ablations, and reproducibility gaps before the project turns them into paper text.

## Operating Rules

- Do not invent reviewer comments, acceptance likelihood, baselines, or missing literature.
- Default to Chinese for internal critiques. Use English only when the user asks for rebuttal-ready text.
- Separate three voices: reviewer concern, evidence status, and suggested response.
- Use `experiment-evidence` before judging whether a result claim is supported.
- Use `related-work-synthesis` before judging novelty against literature.
- Use `paper-writing` only after the critique has a defensible response plan.
- Do not make claims stronger than the available evidence; label unsupported or planned claims plainly.

## Workflow

1. Identify the target: paper draft, method plan, evidence index, related-work matrix, or meeting claim.
2. Build a critique record using `references/reviewer-critique-schema.md`.
3. Check novelty, baseline coverage, evidence strength, reproducibility, limitations, and writing clarity.
4. Assign severity: blocker, major, minor, note.
5. For each issue, propose the next artifact or command needed to answer it.
6. If requested, hand off response drafting to `paper-writing`.

## Output Location

Default paths:

```text
docs/papers/reviews/<topic>-reviewer-critique.md
agent_workflow/workstreams/<workstream>/reviewer-critique.md
```

## References

- Read `references/reviewer-critique-schema.md` before writing reviewer-style critiques.
- Use `.github/skills/eda-research/references/research-evidence-rules.md` when classifying claim strength.
