---
name: academic-polishing
description: "Polish or translate existing IOT research text after claims and evidence are fixed. Use for Chinese/English academic wording, logic tightening, de-AI-style cleanup, and LaTeX/Word-aware rewriting; use paper-writing when new evidence-backed content must be drafted."
---

# Academic Polishing

## Role

Use this skill after the evidence and claims are already decided. It improves expression, logic, tone, and format compatibility; it must not add new scientific claims.

## Inputs

- Chinese draft, English draft, LaTeX paragraph, Word-oriented text, rebuttal response, caption, abstract, or PPT paragraph.
- Required output language and target medium.

## Output Modes

- `zh-internal`: polished Chinese for the user to read.
- `zh-paper`: formal Chinese academic writing.
- `en-latex`: English LaTeX-ready text with escaped special characters.
- `en-word`: English plain text for Word.
- `logic-check`: issue list and rewrite.
- `de-ai-style`: remove mechanical transitions and inflated wording.

## Rules

- Preserve all technical meaning.
- Do not add results, baselines, citations, or numbers.
- Flag weak claims instead of strengthening them.
- For English paper text, keep a concise academic tone and avoid overclaiming.
- For Chinese internal notes, prioritize clarity over ornament.

## Failure Modes

- Missing evidence: hand off to `experiment-evidence`.
- Missing citations: hand off to `citation-management`.
- Formatting-specific request: hand off to `paper-typesetting`.
