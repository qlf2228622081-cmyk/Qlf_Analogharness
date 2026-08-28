---
name: citation-management
description: "Use when IOT research work needs BibTeX hygiene, Zotero/scite-like citation status, reference gaps, citation keys, or paper-source traceability."
---

# Citation Management

## Role

Use this skill to keep citations traceable and paper-ready. It does not assume Zotero or scite API access in this session; it maintains local citation status fields that can later be synced.

## Inputs

- Paper title, DOI, arXiv, URL, BibTeX, Zotero export, references section, or related-work matrix.
- Target format: Markdown, BibTeX, LaTeX, Word, PPT.

## Outputs

- Citation status table.
- Missing metadata list.
- Suggested citation keys.
- BibTeX cleanup checklist.
- Handoff to `paper-typesetting` for final format checks.

## Status Fields

- `source_url`
- `doi`
- `arxiv_id`
- `venue`
- `year`
- `bibtex_key`
- `local_pdf`
- `zotero_status`: `not-connected`, `manual-import-needed`, `exported`, `synced`
- `scite_status`: `not-connected`, `needs-check`, `checked`
- `citation_role`: `background`, `baseline`, `method`, `evidence`, `limitation`

## Evidence Rules

- Do not invent DOI, venue, year, or citation count.
- If Zotero/scite are not available, say so and produce an import-ready record.
- Separate source metadata from interpretation.
- Every citation in paper text must map to an entry in the citation table.

## Failure Modes

- Ambiguous title: ask for DOI/arXiv or keep as unresolved.
- Multiple versions: preserve preprint and published version relation.
- Missing BibTeX: create a `manual-import-needed` row instead of fabricating.

