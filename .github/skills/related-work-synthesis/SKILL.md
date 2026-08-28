---
name: related-work-synthesis
description: "Synthesize IOT related work from paper cards, candidate lists, repository notes, and code maps. Use for literature matrices, baseline positioning, novelty gaps, and comparison structure after candidates are known; use paper-radar to find/rank candidates first."
---

# Related Work Synthesis

## Core Role

Use this skill to organize related work for IOT papers without losing evidence boundaries. It turns paper cards, candidate lists, and local experiment goals into a related-work matrix that separates paper claims, local verified results, and open gaps.

## Operating Rules

- Do not fabricate citations, venues, paper claims, baselines, metrics, or novelty comparisons.
- Default to Chinese for internal related-work notes. Keep paper titles, method names, metric names, URLs, commands, and artifact paths in English.
- Treat external repositories and crawlers as reference patterns only, not source of truth.
- Use `paper-reading` before summarizing a paper that has not yet been read.
- Use `paper-to-code-mapping` before claiming a paper capability exists in IOT code.
- Use `experiment-evidence` before saying IOT has verified a result against a related work.
- Do not directly run broad crawlers, scrape Google Scholar, mutate bibliography files, or generate final citations unless the user explicitly asks and a separate workstream defines the data source.

## Workflow

1. Define the research question, target venue/style if known, and scope boundaries.
2. Collect source artifacts: paper cards, code maps, meeting notes, workstream reports, or a user-provided candidate list.
3. Build a related-work matrix using `references/related-work-matrix-schema.md`.
4. Classify each comparison as paper claim, implemented capability, verified result, unsupported, or future work.
5. Identify missing baselines, unclear novelty, stale citations, and next papers to read.
6. Hand off paper paragraphs to `paper-writing` only after evidence strength is clear.

## Output Location

Default paths:

```text
docs/papers/related-work/<topic>-related-work-matrix.md
agent_workflow/workstreams/<workstream>/related-work.md
```

## References

- Read `../ROUTING.md` if the request mixes search, reading, code mapping, citations, and writing.
- Read `references/related-work-matrix-schema.md` before writing a related-work matrix.
- Use `eda-research` for project-level research positioning and claim discipline.
