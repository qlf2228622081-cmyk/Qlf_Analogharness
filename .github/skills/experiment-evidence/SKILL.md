---
name: experiment-evidence
description: "Build evidence records for IOT research claims by linking claims to commands, artifacts, metrics, limitations, and paper sections. Use when Codex is asked to make results paper-ready, prepare experiment evidence, or check whether a claim is supported."
---

# Experiment Evidence

## Core Role

Use this skill to turn experiments and logs into a defensible evidence chain. It links a claim to local commands, artifacts, metrics, limitations, and intended paper use.

## Operating Rules

- Do not fabricate pass/fail status, metrics, command output, artifact paths, or paper-ready claims.
- A claim is not `paper-ready` until it has a source artifact, command or report, key output, and limitation.
- Default to Chinese for internal evidence indexes unless the user requests English. Keep commands, artifact paths, metric names, and claim classification labels in English.
- Preserve negative and partial results; they are useful for honest papers and planning.
- If evidence involves DRC/LVS/PEX/post-layout, consult `analog-layout-closure`.
- If evidence involves plots, consult `eda-visualization`.
- If evidence involves paper wording, consult `paper-writing` only after evidence is classified.

## Workflow

1. Identify the claim and intended paper section.
2. Locate the source artifact: log, JSON, report, workstream, code map, or paper card.
3. Record command, key output, date/context, and limitation.
4. Classify evidence as method intent, implemented capability, verified result, or paper-ready evidence.
5. Write or update an evidence index using `references/evidence-record-schema.md`.
6. Add next verification commands for incomplete claims.

## Output Location

Default paths:

```text
docs/experiments/<topic>-evidence-index.md
agent_workflow/workstreams/<workstream>/evidence.md
```

## References

- Read `references/evidence-record-schema.md` before writing evidence records.
- Use `.github/skills/eda-research/references/research-evidence-rules.md` for the existing IOT claim discipline.
