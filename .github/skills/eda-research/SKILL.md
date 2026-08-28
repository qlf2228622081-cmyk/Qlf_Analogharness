---
name: eda-research
description: "Guide EDA and microelectronics research work in the IOT repository. Use when Codex is asked to summarize research progress, write paper or weekly report text, prepare PPT content, analyze AI+EDA or analog/mixed-signal IC experiments, interpret metrics, plan research workstreams, or make evidence-backed claims about IOT results."
---

# EDA Research

## Core Role

Use this skill to keep IOT research work technically accurate, evidence-backed, and aligned with the repository's analog/mixed-signal IC automation direction.

IOT is not a generic software repository. Treat it as a research workspace for AI-assisted analog and mixed-signal IC design, with the current center of gravity on front-end simulation, analog layout generation, DRC/LVS/PEX, post-layout feedback, and paper-ready experiment evidence.

## Operating Rules

- Before reading broad repository context, use `eda-context-pack` routing to choose the smallest Repomix pack that fits the task.
- Do not fabricate data, citations, tool results, pass/fail status, benchmark numbers, or paper claims.
- Separate method claims from verified experimental results. If a claim is only a design intent, label it as intent or planned work.
- Ground summaries in local artifacts first: configs, JSON reports, logs, docs, workstreams, and generated outputs.
- Prefer precise EDA terms: DRC, LVS, PEX, post-layout simulation, PVT, parasitic proxy, front-end simulation, layout-aware optimization, PPA, timing closure, routing congestion.
- When asked to plan or implement development work, combine this skill with the repo workflow in `AGENTS.md` and the relevant Superpowers skill.
- When a result is missing or stale, state the missing artifact and propose the exact command or file check needed to verify it.

## Paper Workflow Routing

Use this skill as the research-level entry point. For standalone paper reading, direction survey, idea incubation, novelty check, and writing preparation, treat the work as IOT Research OS before it becomes an engineering workstream.

Read `../ROUTING.md` when a request mixes multiple paper/research tasks or when skill ownership is unclear.

- For searching, screening, deduplicating, ranking, or making a research-question-driven paper pool, use `paper-radar`.
- For reading one paper or producing a structured paper note, use `paper-reading`.
- For mapping paper concepts to local code, configs, commands, or missing implementation, use `paper-to-code-mapping`.
- For turning claims into reproducible artifact-backed records, use `experiment-evidence`.
- For synthesizing related work, baseline positioning, literature matrices, or paper radar notes, use `related-work-synthesis`.
- For incubating a user idea, checking possible novelty, or deciding whether it is worth experiments, use `idea-incubation`.
- For BibTeX hygiene, Zotero/scite-like local citation status, citation gaps, or source traceability, use `citation-management`.
- For reviewer-style critique, novelty risk, rebuttal preparation, or desk-reject risk checks, use `rebuttal-review`.
- For planning paper figures, captions, data contracts, or figure evidence requirements, use `paper-figure`.
- For drafting paper, weekly report, PPT, or manuscript text from verified evidence, use `paper-writing`.
- For professional Chinese/English polishing, translation, de-AI-style cleanup, or logic tightening after claims are fixed, use `academic-polishing`.
- For LaTeX, Word, Markdown, PPT, citation, table, figure-caption, or camera-ready formatting checks, use `paper-typesetting`.

Keep boundaries clean: `analog-layout-closure` owns DRC/LVS/PEX and post-layout evidence; `paper-figure` owns figure planning, while `eda-visualization` owns actual figure generation; `eda-context-pack` owns context routing.

## Research OS State Boundary

Use the following states when the user is working on research before engineering:

- `paper-note`: a single paper has been read and summarized.
- `idea-seed`: the user has a rough idea or inspiration that is not yet validated.
- `novelty-check`: the idea or paper direction is compared against related work.
- `repro-candidate`: the user explicitly wants to reproduce a paper/experiment or verify a concrete claim.
- `paper-candidate`: the direction has enough novelty and an evidence plan to justify paper-oriented experiments and writing.

Only `repro-candidate` and `paper-candidate` should be handed to the engineering workflow in `AGENTS.md`. Do not start AnalogGym, layout backends, DRC/LVS/PEX, or code implementation from a plain `paper-note` or `idea-seed`.

## Standard Workflow

1. Identify the research question: paper writing, workstream planning, experiment analysis, figure/table generation, or technical positioning.
2. Select the minimum context pack:
   - `iot-core-pack` for project status, weekly reports, plans, and workstream planning.
   - `layout-closure-pack` for Native layout, DRC/LVS/PEX, postlayout, reward, and evidence tables.
   - `constraint-frontend-pack` for AnalogCoderPro, AnalogGym-Opt, AncstrGNN, SPICE topology, `vars.spice`, and constraint IR.
3. Read the minimum local context needed:
   - `README.md` for the project map.
   - `AGENTS.md` for workflow rules.
   - `agent_workflow/README.md` for task lifecycle.
   - `analog-layout-proto/README.md` for the active analog layout method layer.
   - Relevant `docs/`, `agent_workflow/workstreams/`, and `analog-layout-proto/outputs/reports/` artifacts.
4. Classify every claim as one of:
   - **Method intent**: described direction, not necessarily implemented.
   - **Implemented capability**: code/config exists.
   - **Verified result**: fresh or existing command output and artifacts support it.
   - **Paper-ready evidence**: result has metrics, verification status, reproducible command, and context.
5. Produce the requested artifact: summary, paper paragraph, experiment table, workstream plan, PPT outline, or critique.
6. Include gaps and next verification steps when evidence is incomplete.

## References

- Read `../ROUTING.md` first for mixed paper/research/figure/writing requests.
- Read `references/iot-project-map.md` when you need the active project map and key source-of-truth files.
- Read `references/research-evidence-rules.md` when writing research conclusions, paper text, weekly reports, result tables, or claims about completed work.
- Read `../eda-context-pack/SKILL.md` when choosing between Repomix context packs.
- Use `../paper-reading/SKILL.md`, `../paper-to-code-mapping/SKILL.md`, `../experiment-evidence/SKILL.md`, `../related-work-synthesis/SKILL.md`, `../rebuttal-review/SKILL.md`, `../paper-figure/SKILL.md`, or `../paper-writing/SKILL.md` for the corresponding narrow paper workflow.
- Use `../paper-radar/SKILL.md`, `../idea-incubation/SKILL.md`, `../citation-management/SKILL.md`, `../academic-polishing/SKILL.md`, and `../paper-typesetting/SKILL.md` for IOT Research OS workflows that are not yet engineering tasks.
