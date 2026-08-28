# Parasitic Modeling Handoff, 2026-08-16

## Current branch state

Worktree:

```text
/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815
```

Branch:

```text
align/origin-main-20260815
```

Current local range:

```text
origin/main..HEAD
```

Current local commit count:

```text
21 commits
```

## What has been achieved

The current work has built a reproducible parasitic-modeling data pipeline on
top of the aligned PCS Stage 3 evidence.

The pipeline now supports:

- 14 PEX summary records;
- 14 capacitor graph records;
- 1624 parsed capacitor edges;
- graph-learning samples in `graphs.jsonl`;
- graph JSONL consumption checks;
- graph training baselines;
- three feature profiles;
- profile-comparison summary output;
- status, runbook, and commit-inventory documentation.

This is best described as:

```text
parasitic-modeling data contract and baseline-evaluation pipeline v1
```

It is not yet a mature parasitic predictor.

## Current data scale

Unified dataset:

```text
records: 14
records_with_graph: 14
summary_only_records: 0
pex_summary_training_records: 14
graph_training_records: 14
performance_training_records: 1
observation_only_records: 11
```

Graph-learning samples:

```text
graphs: 14
nodes: 252
edges_all: 1624
edges_positive: 1441
zero_edges: 183
raw_spice_available: 14
raw_spice_source_verified: 14
```

## Key generated artifacts

```text
generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/
generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/
generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/
generated/analog_harness/parasitic_modeling/raw_spice_graph_edges_stage2_fixed_gds_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_14graphs_source_verified_v1/
generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/
generated/analog_harness/parasitic_modeling/graph_training_baseline_source_verified_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_training_baseline_14graphs_source_verified_20260816_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_20260816_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_source_verified_20260816_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_14graphs_source_verified_20260816_v1/
```

Key human-readable documents:

```text
docs/analog_harness/parasitic_modeling_status_20260816.md
docs/analog_harness/parasitic_modeling_runbook_20260816.md
docs/analog_harness/commit_inventory_parasitic_modeling_20260816.md
```

## Current feature profiles

The graph training baseline supports:

| profile | purpose |
|---|---|
| `leaky_smoke_test` | Pipeline smoke test; includes direct total-cap leakage. |
| `no_total_cap_leakage` | Default research profile; removes direct full-graph cap sums. |
| `structure_only` | Topology/count ablation; excludes all capacitance value features. |

Current default:

```text
no_total_cap_leakage
```

Current profile comparison summary:

```text
generated/analog_harness/parasitic_modeling/profile_comparison_20260816_v1/profile_comparison.md
```

## Main technical conclusion so far

The current tiny dataset already separates topology signal from capacitance
magnitude signal:

```text
Topology/count features are useful for cap_count.
Total/output capacitance magnitude needs capacitance-value features.
Pure topology is not sufficient for capacitance magnitude prediction.
```

Representative ridge-regression MAE:

| profile | cap_count | total_cap_ff | output_node_cap_ff |
|---|---:|---:|---:|
| `leaky_smoke_test` | 0.7789 | 13.9358 fF | 29.8882 fF |
| `no_total_cap_leakage` | 0.7918 | 33.9398 fF | 30.3568 fF |
| `structure_only` | 0.7082 | 604.8823 fF | 59.2688 fF |

The `leaky_smoke_test` result is only a pipeline sanity check.  It must not be
used as a scientific prediction claim.

## Current boundaries

Do not claim:

- mature model quality;
- Stage 3 performance feasibility;
- performance-degradation training labels;
- GNN/diffusion readiness beyond software integration.

Current graph evidence has raw PEX `.spice` provenance for all 14 graphs.
Eleven Stage 3 graphs originated from a Markdown edge-table package and were
source-verified against locally regenerated raw SPICE.  The three former
summary-only Stage 2 fixed-GDS records were parsed directly from raw SPICE.
Strict `C0/C1/...` id matching is not required across regenerated Magic files
because Magic assigns those ids by output order.

Current physical-flow boundary remains:

```text
mos_only_projection + hybrid_passive_overlay
```

This is not native-passive full-GDS LVS or signoff.

## Final verification in this handoff

Fresh verification commands run:

```bash
git diff --check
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

## Commit grouping

The 21 local commits should not be reviewed as one undifferentiated blob.
Use the grouped inventory:

```text
docs/analog_harness/commit_inventory_parasitic_modeling_20260816.md
```

Recommended cleaned grouping:

```text
A. PCS/Harness/PEX environment alignment
B. PEX baseline and replay tools
C. Parasitic modeling dataset / graph pipeline
D. Graph baseline / profile comparison
E. Docs / runbook / handoff
```

If preparing a clean review branch, squash into roughly five logical commits
matching those groups.

## Recommended next action

Do not add more modeling complexity before improving evidence quality.

Next best data step:

```text
add controlled within-family sizing/layout variants under the same environment.
```

Next best modeling step:

```text
rerun the three feature profiles as each new verified graph batch is added.
```

Only after that should we seriously evaluate GNN, diffusion, or RBF-KAN models.
