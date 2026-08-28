---
name: paper-typesetting
description: "Use when IOT research artifacts need LaTeX, Word, Markdown, PPT, bibliography, table, figure-caption, or camera-ready formatting checks."
---

# Paper Typesetting

## Role

Use this skill to make paper materials submission-ready at the formatting layer. It does not judge novelty or invent content.

## Inputs

- LaTeX section, Markdown note, Chinese reading version, Word-target text, PPT outline, figure caption, table, BibTeX.
- Target venue/template if known.

## Checks

- LaTeX escaping and command safety.
- Citation key presence.
- Figure/table numbering and caption consistency.
- Equation readability.
- Markdown-to-paper conversion risks.
- Chinese reading-version to PDF conversion risks.
- PDF-first research reading pack conversion risks, including quick Chinese lecture notes, bilingual key-paragraph readings, and figure/table analysis documents.
- Word plain-text compatibility.
- Chinese internal note vs English manuscript separation.

## Outputs

- Formatting issue list.
- Cleaned text or patch suggestion.
- Citation/table/figure consistency checklist.
- PDF generation/checking notes for every user-facing reading Markdown, because a matching PDF should be produced by default when the local toolchain supports it.
- Optional merged reading pack PDF when multiple user-facing PDFs exist and local merge tooling is available.
- Handoff to `academic-polishing` for wording issues.

## Evidence Rules

- Formatting edits must not change scientific meaning.
- Do not create citations; request verified metadata through `citation-management`.
- Do not generate figures; request `paper-figure` or `eda-visualization`.
- A generated PDF is a derived artifact for reading, annotation, or printing; it does not replace the Markdown source or evidence records as source of truth.
- Source-paper figures/tables embedded in a reading PDF are for local reading, figure analysis, and style learning; they must not be relabeled as IOT experimental evidence.
- If only `xelatex` is available, prefer XeLaTeX for Chinese PDF generation. If no reliable PDF tool is available, keep the `中文阅读版.md` and report the PDF blocker.

## Failure Modes

- Missing target template.
- Mixed Chinese/English output target.
- Broken LaTeX caused by unescaped special characters.
