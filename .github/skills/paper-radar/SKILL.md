---
name: paper-radar
description: "Use when IOT research work needs to find, screen, deduplicate, rank, or summarize candidate papers for a research question before deep reading or experiment planning."
---

# Paper Radar

## Role

Use this skill to build a Chinese-first candidate paper pool for a research question. It sits before `paper-reading`: radar finds and filters candidates; reading deeply analyzes one selected paper.

## Inputs

- Research question, seed keywords, known paper, arXiv/OpenReview/DOI/GitHub links, or local bibliography.
- Optional scope: EDA, analog sizing, analog layout, LLM for IC design, RL/Bayesian optimization, post-layout closure.
- Optional limit: top N candidates, venue/year window, must-have baseline.

## Outputs

- Candidate pool table.
- Deduped short list.
- Chinese research radar note.
- Handoff targets:
  - `paper-reading` for one high-value paper.
  - `related-work-synthesis` for a literature matrix.
  - `idea-incubation` when the user is comparing an idea to the paper pool.
  - `citation-management` when BibTeX/citation state is needed.

## Workflow

1. Normalize the question into 2-5 search intents.
2. Create a candidate table with: title, year, venue/source, URL, method family, artifact availability, why it matters, risk.
3. Deduplicate by title, source id, arXiv id, DOI, and obvious preprint/published pairs.
4. Score candidates using transparent criteria:
   - relevance to IOT;
   - novelty signal;
   - experiment reproducibility;
   - relation to baseline;
   - usefulness for writing.
5. Produce a Chinese radar note with recommended next reads.

## Evidence Rules

- Do not claim a paper has results unless the paper or local notes were actually inspected.
- Label search results as `candidate`, not `verified related work`.
- When web/Zotero/scite access is unavailable, state the missing connector and keep an import-ready table.
- Do not run crawlers, login automation, or download scripts unless the user explicitly approves a separate tool workstream.

## Failure Modes

- Too broad: split into separate research questions.
- Too many candidates: keep only the top N and archive the rest as unranked.
- Missing citation metadata: hand off to `citation-management`.
- User asks to reproduce: create `repro-candidate` handoff, then use engineering workflow.

## References

- Read `../ROUTING.md` if the paper search is part of a larger IOT writing, figure, or evidence workflow.
