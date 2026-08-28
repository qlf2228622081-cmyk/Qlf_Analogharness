# IOT Skill Routing

This directory keeps IOT-specific skills together. Do not move these skills to the user-level Codex directory unless the workflow becomes useful outside IOT.

## Rule of Thumb

- Use `eda-research` as the research entry point when the request mixes papers, experiments, writing, figures, or project positioning.
- Use the narrow skill once the task is clear.
- Keep evidence boundaries explicit: paper claims, local implementation, verified results, and paper-ready evidence are different states.

## Research and Paper Flow

```text
paper-radar
-> paper-reading
-> paper-to-code-mapping / related-work-synthesis / idea-incubation
-> experiment-evidence
-> paper-figure
-> eda-visualization
-> paper-writing
-> academic-polishing / paper-typesetting / citation-management
-> rebuttal-review
```

## Skill Groups

| Group | Skills | Owns |
|---|---|---|
| Research router | `eda-research` | Project-level research positioning, claim discipline, paper workflow routing |
| Paper intake | `paper-radar`, `paper-reading` | Finding papers and reading one paper into an IOT paper card |
| Idea and related work | `idea-incubation`, `related-work-synthesis`, `paper-to-code-mapping` | Novelty checks, literature matrices, mapping papers to local code and gaps |
| Evidence | `experiment-evidence`, `analog-layout-closure` | Claim support, artifact paths, DRC/LVS/PEX/post-layout evidence |
| Figures | `paper-figure`, `eda-visualization` | Figure planning first, figure generation second |
| Writing | `paper-writing`, `academic-polishing`, `paper-typesetting`, `citation-management`, `rebuttal-review` | Drafting, polishing, formatting, citation hygiene, reviewer response |
| Engineering support | `eda-context-pack`, `eda-tool-debugging`, `iot-frontend-product`, `amplifier-copilot-knowledge`, `retrospective` | Context packs, tool failures, frontend flows, amplifier knowledge, finish-stage review |

## Boundary Notes

- `paper-writing` drafts new research text from evidence. It should not be the first stop for wording-only edits.
- `academic-polishing` edits existing text after claims and evidence are fixed.
- `paper-figure` writes figure plans and captions. `eda-visualization` reads JSON/CSV artifacts and renders charts.
- `related-work-synthesis` builds comparison matrices from paper cards or candidate lists. `paper-radar` only finds and ranks candidates.
- `experiment-evidence` decides whether a claim is supported. `eda-research` decides how that claim fits the IOT research story.
