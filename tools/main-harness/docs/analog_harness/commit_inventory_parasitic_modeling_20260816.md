# Commit Inventory for PCS Alignment and Parasitic Modeling, 2026-08-16

This inventory groups the local commits on
`align/origin-main-20260815` relative to `origin/main`.

Current range:

```bash
git log --oneline origin/main..HEAD --reverse
```

Current count:

```text
20 commits
```

Recommended high-level grouping:

```text
A. PCS/Harness/PEX environment alignment
B. PEX baseline and replay tools
C. Parasitic modeling dataset / graph pipeline
D. Graph baseline / profile comparison
E. Docs / runbook
```

## A. PCS/Harness/PEX environment alignment

Purpose: make the local Harness and PCS physical flow reproducible enough to
run, audit, and classify PEX-related experiments.

| commit | title | role |
|---|---|---|
| `4f4f37a` | `feat: add AnalogHarness runtime and preflight contracts` | Adds runtime, contracts, preflight checks, state handling, layout-preflight integration, and tests. |
| `8aab142` | `feat: add PCS Magic PEX runtime acceptance gates` | Adds Magic/PEX acceptance contracts, re-extraction helpers, physical acceptance suites, and Sky130 adapter tests. |
| `d193a7a` | `feat: add GDS power and well extraction diagnostics` | Adds GDS / Magic extraction diagnostics for power-short and well/substrate issues. |
| `4b01f77` | `docs: record PCS alignment and physical test policy` | Records alignment notes, frozen Magic runtime policy, legacy Harness retirement audit, and physical-test classification. |

Main files:

```text
tools/analog_harness/runtime.py
tools/analog_harness/preflight.py
tools/analog_harness/contracts.py
tools/analog_harness/state.py
tools/sky130_adapter/magic_pex_contract.py
tools/sky130_adapter/pcs_physical_acceptance.py
tools/sky130_adapter/pcs_physical_test_suites.py
tools/sky130_adapter/reextract_existing_gds.py
tools/sky130_adapter/diagnose_power_short_gds.py
tools/sky130_adapter/diagnose_well_substrate_ext.py
docs/environment/frozen_magic_pex_runtime.md
docs/sky130_adapter/pcs_physical_test_policy.md
```

Suggested integration handling:

- Keep as a separate group from parasitic modeling.
- If preparing a cleaner branch, this can become one or two commits:
  - `feat: add PCS physical runtime gates`
  - `docs: record PCS physical alignment policy`

## B. PEX baseline and replay tools

Purpose: register stable PEX baselines, replay or audit existing L6 evidence,
and separate physical-closure claims from performance-label validity.

| commit | title | role |
|---|---|---|
| `b15ced0` | `feat: audit post-layout metric validity for PEX baselines` | Adds post-layout validity audit and fresh-performance audit tools; clarifies metric trust boundaries. |
| `eba82c4` | `feat: add stable PEX registry and replay orchestration` | Adds cross-circuit PEX registry, orchestration, physical diagnostics, and replay support. |
| `8be4817` | `feat: scaffold GRPO candidate replay interface` | Adds GRPO replay backend scaffolding and candidate provenance hooks, without claiming true upstream GRPO integration. |

Main files:

```text
tools/analog_harness/post_layout_validity_audit.py
tools/analog_harness/fresh_performance_audit.py
tools/analog_harness/upstream_l6_replay.py
tools/analog_harness/cross_circuit_pex.py
tools/analog_harness/pex_registry.py
tools/analog_harness/orchestration.py
tools/analog_harness/grpo/environment.py
tools/analog_harness/grpo/runner.py
docs/analog_harness/candidate_inventory_non_grpo_20260810.md
```

Suggested integration handling:

- Keep separate from model-building commits because these are Harness
  infrastructure and evidence-management tools.
- If squashing, preserve the boundary that `GRPO` support is a replay/interface
  scaffold, not evidence of true connected upstream GRPO results.

## C. Parasitic modeling dataset / graph pipeline

Purpose: convert current PCS evidence into structured parasitic-modeling data:
summary records, parsed capacitor edges, unified records, and graph-learning
samples.

| commit | title | role |
|---|---|---|
| `9456327` | `feat: build parasitic baseline dataset` | Builds the 14-record PEX summary dataset from available state/evidence. |
| `dee12ea` | `feat: add parasitic PEX baseline model` | Adds tiny no-dependency sanity baselines for PEX summary targets. |
| `ca5772f` | `feat: parse Stage3 raw PEX graph edges` | Parses the Stage 3 Markdown edge package into 1360 capacitor-edge records. |
| `8399962` | `feat: unify parasitic modeling datasets` | Joins 14 summary records with 11 available graph records and label-validity flags. |
| `2c357ad` | `feat: evaluate unified parasitic baselines` | Adds unified sanity baselines over summary/graph availability. |
| `68f79f0` | `feat: export parasitic graph learning samples` | Exports 11 graph-learning samples as `graphs.json`, `graphs.jsonl`, and manifest. |

Main files:

```text
tools/analog_harness/parasitic_dataset.py
tools/analog_harness/parasitic_baseline_model.py
tools/analog_harness/stage3_raw_pex_graph.py
tools/analog_harness/parasitic_modeling_dataset.py
tools/analog_harness/parasitic_modeling_baselines.py
tools/analog_harness/parasitic_graph_learning_samples.py
```

Current data contract produced by this group:

```text
14 summary records
11 graph records
1360 capacitor edges
graphs.jsonl training input
raw_spice_available=false
needs_raw_spice_verification=true
```

Suggested integration handling:

- This is the core parasitic-modeling data pipeline.
- Good candidate for a single squash commit if review prefers fewer commits:
  `feat: add parasitic modeling dataset and graph export pipeline`.

## D. Graph baseline / profile comparison

Purpose: consume `graphs.jsonl`, build feature matrices, run transparent
baselines, separate leaky smoke tests from non-leaky research profiles, and
summarize profile metrics.

| commit | title | role |
|---|---|---|
| `8a7ab88` | `feat: add parasitic graph JSONL baseline` | Adds graph JSONL consumer and edge/node aggregate nearest-neighbor baseline. |
| `283a5e1` | `feat: add graph training baseline v1` | Adds train matrix, mean/nearest/ridge baselines, metrics, predictions, and report output. |
| `b76c757` | `feat: add non-leaky graph feature profile` | Adds `no_total_cap_leakage` feature profile and profile-aware warnings. |
| `436fa53` | `feat: add structure-only graph feature profile` | Makes `no_total_cap_leakage` default and adds `structure_only` topology-only ablation. |
| `b85e9a6` | `feat: summarize parasitic profile comparisons` | Adds profile-comparison command over generated `metrics.json` files. |

Main files:

```text
tools/analog_harness/parasitic_graph_baseline.py
tools/analog_harness/parasitic_graph_training_baseline.py
tools/analog_harness/parasitic_profile_comparison.py
```

Current profile set:

```text
leaky_smoke_test
no_total_cap_leakage
structure_only
```

Current qualitative result:

```text
structure_only keeps useful cap_count signal,
but total/output capacitance magnitude requires capacitance-value features.
```

Suggested integration handling:

- Keep together as the graph-modeling baseline layer.
- If squashing, use:
  `feat: add parasitic graph baseline and feature-profile comparison`.

## E. Docs / runbook

Purpose: make the parasitic-modeling work understandable, reproducible, and
safe to hand off.

| commit | title | role |
|---|---|---|
| `16d300d` | `docs: record parasitic modeling status and plan` | Records current data status, claims/non-claims, profile results, and follow-up evaluation plan. |
| `9079a56` | `docs: add parasitic modeling runbook` | Adds step-by-step reproduction commands, expected outputs, and future input locations. |

Main files:

```text
docs/analog_harness/parasitic_modeling_status_20260816.md
docs/analog_harness/parasitic_modeling_runbook_20260816.md
```

Suggested integration handling:

- Keep as docs commits if the reviewer wants traceability.
- Or squash into:
  `docs: add parasitic modeling status and runbook`.

## Suggested cleaned commit plan

If this branch is prepared for review or PR, the 20 commits can be reduced to
five logical commits:

```text
1. feat: add PCS/Harness PEX runtime and physical acceptance gates
2. feat: add PEX baseline registry, replay, and validity audit tools
3. feat: add parasitic modeling dataset and graph export pipeline
4. feat: add parasitic graph baselines and feature-profile comparison
5. docs: add parasitic modeling status, runbook, and alignment notes
```

Recommended order:

1. merge or review A first, because later pipeline code assumes the physical
   acceptance and runtime contracts;
2. merge B next, because it establishes evidence provenance and replay tools;
3. merge C and D as the parasitic modeling feature set;
4. keep E last as the user-facing handoff.

## Current verification evidence

Recent verified commands after the latest profile-comparison command:

```text
python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'
python3 -m tools.sky130_adapter.pcs_physical_test_suites production
python3 -m tools.sky130_adapter.pcs_physical_test_suites setup
python3 -m tools.sky130_adapter.pcs_physical_test_suites diagnostic
```

Observed results:

```text
AnalogHarness: 225 tests OK
production physical suite: 92 OK, skipped 7
setup suite: 4 OK
diagnostic suite: 34 OK
```

## Important review boundary

This branch contains two historical layers:

1. PCS/Harness/PEX alignment and physical-flow infrastructure.
2. Parasitic-modeling data and baseline experiments.

They are related, but they are not the same review topic.  If the branch feels
too large, split or squash along the A-E boundaries above rather than reviewing
all 20 commits as one undifferentiated change.
