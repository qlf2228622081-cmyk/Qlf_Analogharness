---
name: eda-context-pack
description: "Route IOT EDA tasks to the correct Repomix context pack before analysis or implementation. Use when Codex needs project context, analog layout closure context, AnalogGym/AnalogCoderPro/AncstrGNN context, constraint extraction context, or handoff context."
---

# EDA Context Pack

## Core Role

Use this skill as the routing layer before deeper IOT work. It decides which Repomix pack should be read or generated before using `eda-research`, `analog-layout-closure`, or `agent_workflow`.

The rule is simple:

```text
Pick the smallest pack that contains the source of truth for the task.
```

## Pack Routing

| Task type | Default pack | Use when |
|---|---|---|
| Project overview, weekly report, workstream planning, handoff | `iot-core-pack` | The user asks about project direction, current status, plans, skills, or task discipline. |
| Native layout, GDS, config/templates, DRC/LVS/PEX, postlayout sim, reward | `layout-closure-pack` | The user asks about `analog-layout-proto`, `analog-layout-proto-connectors`, layout verification, or closure evidence. |
| AnalogCoderPro, AnalogGym-Opt, AncstrGNN, SPICE topology, `vars.spice`, constraint IR | `constraint-frontend-pack` | The user asks how front-end optimization or constraint extraction feeds layout closure. |
| End-to-end flow from front-end optimization to layout reward | `constraint-frontend-pack + layout-closure-pack` | The task crosses sizing/constraints and layout verification. |
| New long-lived workstream | `iot-core-pack + task-specific pack` | The task needs project discipline plus technical context. |

## Commands

Generate the core pack:

```bash
npx repomix --config repomix.config.json
```

Generate the layout closure pack:

```bash
npx repomix \
  --config repomix.config.json \
  --output docs/context/generated/layout-closure-pack.xml \
  --include "README.md,AGENTS.md,EXTERNALS.md,plans/**,agent_workflow/workstreams/2026-05-18_constraint_extraction_harness_workflow/**,analog-layout-proto-connectors/**,analog-layout-proto/main.py,analog-layout-proto/backends/**,analog-layout-proto/config/**,analog-layout-proto/parser/**,analog-layout-proto/schematic/**,analog-layout-proto/templates/**,analog-layout-proto/utils/**,analog-layout-proto/reference/**,analog-layout-proto/verify/**"
```

Generate the constraint frontend pack:

```bash
npx repomix \
  --config repomix.config.json \
  --output docs/context/generated/constraint-frontend-pack.xml \
  --include "README.md,AGENTS.md,EXTERNALS.md,plans/**,agent_workflow/workstreams/2026-05-18_constraint_extraction_harness_workflow/**,docs/context/repomix_context_guide.md,AnalogCoderPro/README.md,AnalogCoderPro/prompt_template.md,AnalogCoderPro/optimize_template.md,AnalogCoderPro/problem_check/Opamp.py,analoggym-opt代码/Analoggym_opt_moo_Mahalanobis_paper/README.md,analoggym-opt代码/Analoggym_opt_moo_Mahalanobis_paper/main_AMP_grpo.py,analoggym-opt代码/Analoggym_opt_moo_Mahalanobis_paper/AmpEnv.py,analoggym-opt代码/Analoggym_opt_moo_Mahalanobis_paper/reward_adapter.py,analoggym-opt代码/Analoggym_opt_moo_Mahalanobis_paper/circuit_configs/amp_dfcfc2.yaml,analoggym-opt代码/skills/analoggym-opt-optimizer/SKILL.md,MyLearning/analoggym_rgcn/simulations/AMP_NMCF_vars.spice,MyLearning/analoggym_rgcn/simulations/AMP_NMCF_Pin_3_HSPICE_130.txt,MyLearning/analoggym_rgcn/rgcn_rl/simulations/AMP_NMCF_Tran.cir,AncstrGNN_benchmark/README.md,AncstrGNN_benchmark/OTA_FF_2s_v3e.sp,AncstrGNN_benchmark/sym/OTA_FF_2s_v3e.sym,AncstrGNN_benchmark/sfa/OTA_FF_2s_v3e.sfa,AncstrGNN_benchmark/s3det/adc1.pair,AncstrGNN_benchmark/open/block/ota1.sp"
```

## Agent Workflow Rule

When creating or updating `agent_workflow` tasks, fill the `context_pack` column:

```text
context_pack = iot-core-pack
context_pack = layout-closure-pack
context_pack = constraint-frontend-pack
context_pack = constraint-frontend-pack + layout-closure-pack
```

If the task changes scope, update `context_pack` immediately so the next Agent session knows which context to read first.

## Handoff Rule

For long sessions, paused workstreams, or any work that should survive context compaction, create a handoff note from:

```text
agent_workflow/templates/handoff-note.md
```

Save the filled note in the active workstream as `handoff_note.md`, or in `docs/context/handoffs/` when the handoff spans multiple workstreams.

The handoff must include:

- selected context packs;
- current workstream and task status;
- files changed or investigated;
- verification commands and key outputs;
- open risks or gaps;
- next 3-7 concrete steps;
- a reactivation prompt for a fresh Codex session.

## Safety Rules

- Do not commit generated pack files under `docs/context/generated/`.
- Do not pack full external repositories unless a dedicated workstream explicitly asks for it.
- Do not pack PDKs, GDS, raw simulation outputs, logs, `.git`, `.venv`, `node_modules`, or `.archive`.
- Prefer `docs/context/repomix_context_guide.md` as the source of truth for exact pack contents.
