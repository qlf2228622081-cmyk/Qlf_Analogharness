---
name: paper-reading
description: "Read a single academic paper for the IOT repository and produce an evidence-aware paper card. Use when Codex is asked to read, summarize, deep-read, or extract reusable method details from a PDF, DOI, arXiv page, paper URL, or local paper artifact."
---

# Paper Reading

## Core Role

Use this skill to turn one paper into a structured IOT paper card. The output should help later code mapping, experiment planning, related work, and paper writing.

This skill is not a generic summary mode. It must extract the parts that matter for AI-assisted analog/mixed-signal IC design: problem framing, method pipeline, input/output contract, algorithms, evidence, limitations, and reusable ideas.

In Research OS, the default output state is `paper-note`. It should help the user read and think in Chinese first, then decide whether the paper is merely useful background, a related-work anchor, a reproduction candidate, or inspiration for an idea.

## Operating Rules

- Do not fabricate authors, citations, metrics, datasets, claims, or implementation details.
- Ground claims in the paper text and note the source artifact path or URL.
- Separate paper claims from local IOT repository facts.
- Default to Chinese for internal paper cards unless the user requests English. Keep paper terms, metric names, file paths, commands, and key technical phrases in English, but add Chinese parenthetical explanations after English technical terms in user-facing notes.
- For user-facing Chinese reading notes, keep using Chinese parentheses for English technical terms consistently across the document, not only on the first occurrence. If repeated annotation becomes visually heavy, prefer a local glossary plus short inline Chinese parentheses for dense sections.
- If the paper is a PDF, prefer `pdftotext`, `pdfinfo`, or an equivalent parser before relying on memory.
- If the paper references code, treat the paper and code as separate artifacts until `paper-to-code-mapping` verifies the mapping.
- For AnalogGym, AnalogCoderPro, layout, DRC/LVS/PEX, or post-layout claims, use IOT wording and preserve evidence boundaries.
- When evidence is weak, write `not established by this paper card` instead of filling gaps.
- Include an "创新点与可复用启发" section for the user. Separate the paper's claimed novelty from your personal IOT-facing takeaways.
- Do not upgrade to experiments unless the user explicitly asks to reproduce or the paper card clearly motivates a `repro-candidate` handoff.
- Keep paths and filenames tool-friendly, preferably English or stable ASCII, while making the first Markdown heading Chinese for the user's reading experience.
- When the user says Markdown is hard to read, asks for a PDF, or asks for a more comfortable reading version, add a human-facing `中文阅读版.md` that rewrites the paper card into a continuous Chinese lecture note. Do not simply concatenate Research OS files.
- For deep paper reading, use a PDF-first reading package: quick Chinese lecture note, key original-text/Chinese bilingual reading, and figure/table analysis. Markdown remains the maintainable source; PDFs are the default user-facing reading artifacts.
- When producing bilingual reading, use key-paragraph comparison rather than copying the whole paper: abstract/introduction problem and contribution sentences, method/system/algorithm input-output and mechanism sentences, experiment/evaluation setup and result sentences, figure/table captions and nearby explanation, limitation/conclusion boundary sentences.
- Include original figures/tables when the user wants to read the paper itself, study data presentation, or collect visual style references. Mark these assets as source-paper reading material and do not treat them as local IOT evidence.
- After creating any user-facing reading Markdown, generate the matching PDF by default. Treat the PDF as a derived reading artifact for review, annotation, or printing; it does not replace the structured paper card, Research OS files, or evidence records as the source of truth.
- If PDF generation is unavailable or fails, keep `中文阅读版.md`, record the blocker, and do not claim a PDF was produced.

## Workflow

1. Identify the paper artifact and metadata.
2. Extract the main research problem and claimed contribution.
3. Summarize the method as a pipeline, including inputs, intermediate records, outputs, and optimization/evaluation loops.
4. Extract algorithms and objective/reward definitions only at the level needed for IOT reuse.
5. Record experiments, baselines, metrics, and reported outcomes.
6. List assumptions, limitations, and reproducibility constraints.
7. Extract innovation points, reusable ideas, and open questions in Chinese.
8. Write the paper card using `references/paper-card-schema.md`.
9. Add a "Next Mapping Questions" section for `paper-to-code-mapping` and a "Next Research OS State" section.
10. If a human-readable version is requested, create a concise `中文阅读版.md` from the structured outputs, create a bilingual key-paragraph reading note when the user wants original text comparison, create a figure/table analysis note when figures or experiments matter, then hand off to `paper-typesetting` to generate/check matching PDFs by default.

## Output Location

Default path:

```text
docs/papers/notes/<paper-short-name>-paper-card.md
```

For Research OS chains, keep structured files in a stable folder such as:

```text
docs/papers/research-os/<paper-short-name>/00-index.md
docs/papers/research-os/<paper-short-name>/02-paper-note.md
docs/papers/research-os/<paper-short-name>/<paper-short-name>-zh-reading.md
docs/papers/research-os/<paper-short-name>/<paper-short-name>-zh-reading.pdf
docs/papers/research-os/<paper-short-name>/<paper-short-name>-bilingual-reading.md
docs/papers/research-os/<paper-short-name>/<paper-short-name>-bilingual-reading.pdf
docs/papers/research-os/<paper-short-name>/<paper-short-name>-figure-table-analysis.md
docs/papers/research-os/<paper-short-name>/<paper-short-name>-figure-table-analysis.pdf
docs/papers/research-os/<paper-short-name>/figures/
```

The first `#` heading in user-facing Markdown should be Chinese even when the filename is English.

## References

- Read `references/paper-card-schema.md` before writing a paper card.
- Use `eda-research` when the user asks for broad research positioning or paper-ready claims.
- Use `paper-to-code-mapping` after reading when the next task is to compare the paper against repository implementation.
- Use `idea-incubation` when the user wants to turn a paper takeaway into a possible research idea.
- Use `paper-typesetting` after creating a human-facing reading version, because `中文阅读版.md` should normally have a matching PDF unless the local PDF toolchain is unavailable.
