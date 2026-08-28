---
name: idea-incubation
description: "Use when the user has a research idea, wants inspiration from papers, or needs to judge novelty, feasibility, and whether an idea should become an experiment or paper candidate."
---

# Idea Incubation

## Role

Use this skill to turn a user idea into a research object without prematurely treating it as a result. It connects personal intuition, paper evidence, novelty checks, and experiment planning.

## Inputs

- User idea, rough direction, surprising observation, paper takeaway, reviewer comment, or experiment hunch.
- Optional paper pool from `paper-radar` or matrix from `related-work-synthesis`.

## Outputs

- Chinese idea card.
- Novelty hypothesis.
- Similar-work comparison.
- Feasibility/risk table.
- Decision: stay as `idea-seed`, move to `novelty-check`, upgrade to `repro-candidate`, or upgrade to `paper-candidate`.

## Workflow

1. Restate the idea in one sentence.
2. Identify the underlying claim.
3. Compare against known related work and local artifacts.
4. Separate:
   - what is new if true;
   - what is already known;
   - what evidence is missing;
   - what minimal experiment would test it.
5. Recommend the next state.

## Evidence Rules

- Do not call an idea novel without related-work comparison.
- Do not call it publishable without an evidence plan.
- Do not run engineering tasks unless the state upgrades through the Research -> Engineering gate.

## Failure Modes

- Idea too broad: split into 2-3 smaller hypotheses.
- Related work missing: hand off to `paper-radar`.
- Needs reproduction: hand off as `repro-candidate`.
- Needs writing: hand off as `paper-candidate` only after evidence plan.

