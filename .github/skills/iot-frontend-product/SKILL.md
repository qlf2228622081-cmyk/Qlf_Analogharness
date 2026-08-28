---
name: iot-frontend-product
description: "Use when designing or changing IOT frontend pages, Vue/Vite components, mock APIs, user flows, result dashboards, or UI text for analog IC optimization workflows."
---

# IOT Frontend Product

## Core Role

Use this skill to keep IOT frontend work simple, task-oriented, and separate from backend/EDA/Agent internals.

The product direction is:

```text
research route follows README
user-facing product style follows ZhiXinWeiLai
```

Frontend pages should expose what the user wants to do, not how the backend is organized.

## Boundaries

This skill owns:

- page structure, user flow, UI text, Vue/Vite component shape;
- mock data and API contract expectations;
- loading, empty, failure, and completed states;
- how EDA results are translated into user-readable status.

This skill does not own:

- whether DRC/LVS/PEX/post-layout claims are technically true;
- optimizer, ngspice, layout backend, harness, or Agent execution logic;
- research evidence rules.

For technical truth, use `analog-layout-closure`, `eda-tool-debugging`, or `eda-research`.

## Product Principles

- Keep the first screen simple: at most three primary entries.
- Prefer these entries unless the user asks otherwise:
  - 智能电路设计
  - 创建优化任务
  - 查看优化结果
- Hide backend complexity behind clear actions.
- Do not show internal terms in normal UI copy: `constraint IR`, `backend abstraction`, `runtime contract`, `evidence chain`, `workstream`.
- Use direct labels instead: 上传网表, 开始优化, 查看日志, 生成版图, 运行验证, 查看失败原因.
- Do not make a generic platform dashboard unless explicitly requested.
- Treat layout, DRC/LVS/PEX, and post-layout simulation as advanced actions that follow from an optimization result.

## Page Pattern

For each frontend change, define:

```text
user goal
primary action
data source: mock | API | local artifact
loading state
empty state
failure state
success state
backend contract needed
```

If any of these are unclear, make a conservative mock and name the missing backend contract.

## Recommended Flow

```text
Input design/netlist
-> create optimization task
-> show optimization result
-> optional: generate layout
-> optional: run DRC/LVS/PEX/post-layout feedback
```

Keep this as one understandable path. Avoid exposing separate internal systems as top-level navigation.

## Result Display Rules

Optimization result pages should prioritize:

- task status;
- optimization curve;
- best parameters;
- before/after metric comparison;
- simulation/result images;
- log viewer;
- failure reason summary;
- result files or netlist preview.

Use "结果详情" or "优化结果"; do not call the normal user view "证据链报告".

## Mock-First API Rule

Frontend may be built before the backend, but mocks must look like future API payloads.

Prefer stable IDs and explicit status fields:

```json
{
  "task_id": "opt_001",
  "status": "completed",
  "metrics_before": { "gain_db": 42.1 },
  "metrics_after": { "gain_db": 61.4 },
  "best_parameters": { "M1_W": "12u" },
  "curve": [{ "step": 0, "reward": -12.3 }]
}
```

When replacing mocks, keep the component contract stable and change only the API adapter when possible.

## Common Mistakes

- Letting backend architecture dictate navigation.
- Putting research/report wording into task pages.
- Showing every available backend state at once.
- Adding top-level entries for features that should be result-page actions.
- Creating mock data with fields the backend could never provide.
