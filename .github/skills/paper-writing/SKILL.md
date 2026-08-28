---
name: paper-writing
description: "Draft new IOT paper, weekly report, PPT, or manuscript text from verified evidence, paper cards, code maps, and meeting decisions. Use for evidence-aware section drafting, outlines, claims, limitations, and speaker notes; use academic-polishing for wording-only edits or translation of existing text."
---

# Paper Writing

## Core Role

Use this skill to write new research text from evidence, not from vibes. It turns paper cards, code maps, experiment evidence, and meeting decisions into clear manuscript-style paragraphs.

## Operating Rules

- Do not fabricate claims, numbers, baselines, citations, pass/fail status, or tool results.
- Use `experiment-evidence` before writing results, tables, ablations, or claims of success.
- Use `paper-reading` and `paper-to-code-mapping` before writing method comparisons with a paper.
- Keep method intent separate from verified result.
- Default to Chinese for internal notes, weekly reports, PPT drafts, and self-review text. Use English only when the user asks for manuscript-ready English, LaTeX, abstract, method, experiment, or rebuttal text.
- Prefer precise EDA terms and avoid overstating arbitrary netlist-to-GDS automation.
- When writing English LaTeX, keep output copy-safe: escape `%`, `_`, `&` when needed and avoid unnecessary Markdown.
- For wording-only improvements or translation of existing text, hand off to `academic-polishing`; for LaTeX/Word/PPT formatting, hand off to `paper-typesetting`; for citation gaps, hand off to `citation-management`.

## Workflow

1. Identify the target artifact: paper section, weekly report, PPT script, abstract, related work, method, experiment, or limitation.
2. Read the available evidence: paper card, code map, evidence index, meeting note, or workstream report.
3. Decide the claim strength allowed by the evidence.
4. Draft the text using `references/paper-section-style.md`.
5. Add a short evidence note if the output is for internal use.
6. If evidence is missing, write a gap-aware paragraph or ask for the missing artifact.

## Output Forms

- Paper paragraph
- Paper section outline
- Chinese technical summary
- English LaTeX paragraph
- PPT speaker note
- Reviewer-response draft
- Evidence-aware Chinese idea-to-paper pitch

## References

- Read `../ROUTING.md` if the request mixes paper reading, related work, figures, evidence, and writing.
- Read `references/paper-section-style.md` before drafting manuscript text.
- Use `eda-research` for project-level research positioning.
