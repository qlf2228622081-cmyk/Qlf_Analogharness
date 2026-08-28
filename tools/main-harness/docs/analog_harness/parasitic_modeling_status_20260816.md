# Parasitic Modeling Status and Follow-up Evaluation Plan, 2026-08-16

## 1. Current objective

This note records the current parasitic-modeling state after aligning with the
PCS Stage 3 physical-flow evidence and after converting the available PEX
capacitor evidence into graph-learning samples.

The immediate research goal is not yet to claim a strong parasitic predictor.
The goal is to establish a reproducible data contract:

```text
sizing / circuit metadata
  -> PEX summary labels
  -> capacitor graph samples
  -> feature profiles
  -> baseline metrics
  -> later GRPO / GNN / diffusion / RBF-KAN experiments
```

## 2. Data sources and provenance

### 2.1 Summary-level baseline dataset

Generated artifact:

```text
generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/
```

Unified artifact:

```text
generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/
```

Current unified counts:

| item | count |
|---|---:|
| total records | 14 |
| PEX summary training records | 14 |
| records with capacitor graph | 14 |
| summary-only records | 0 |
| graph training records | 14 |
| trusted performance-training records | 1 |
| observation-only records | 11 |

The 14 records are useful for PEX summary modeling.  Only one record currently
has a trusted performance-training label.  The Stage 3 records are physical-flow
closure evidence, not performance-feasible training labels.

### 2.2 Stage 3 raw PEX graph evidence

Source document:

```text
references/searching/补全师兄那次 stage3_full_regression_20260813_v1 的 11 条 fresh L6 证据包_回答版_v2.md
```

Generated artifacts:

```text
generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/
generated/analog_harness/parasitic_modeling/raw_spice_graph_edges_stage2_fixed_gds_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_14graphs_source_verified_v1/
```

Graph-learning sample counts:

| item | count |
|---|---:|
| graphs | 14 |
| nodes | 252 |
| capacitor edges, all | 1624 |
| positive capacitor edges | 1441 |
| zero-value edges | 183 |
| locally available raw `.spice` files | 14 |

Each graph contains stable integer node IDs, one undirected capacitor edge per
PEX capacitor record, aligned edge attributes, sizing metadata, graph-level PEX
targets, and raw-spice verification flags.

Important provenance boundary:

- The original graph edges were parsed from a Markdown evidence package.
- On 2026-08-16, the 11 Stage 3 raw `*_extracted.raw.spice` files were
  regenerated locally under the aligned Magic 8.3.637/PCS environment.
- A source-of-truth audit now confirms all 11 Markdown-derived graphs are
  graph-equivalent to regenerated raw SPICE when capacitor identity is treated
  as unordered node-pair plus capacitance.  Magic `C0/C1/...` ids are
  output-order labels and are not stable graph identities.
- The former three summary-only Stage 2 fixed-GDS records
  (`smcnr_se_2st_amp`, `fan_smc_pin_3`, `leung_nmcf_pin_3`) now have capacitor
  edge tables parsed directly from their raw `*_extracted.raw.spice` files.

### 2.3 Source-of-truth raw SPICE audit

Generated artifact:

```text
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_v1/
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_regenerated_raw_v2/
```

Audit command:

```bash
python3 -m tools.analog_harness.stage3_raw_spice_graph_audit \
  --graph-dataset generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/stage3_raw_pex_graph.json \
  --repo-root . \
  --output-dir generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_v1
```

Current audit result:

| item | count |
|---|---:|
| designs expected | 11 |
| raw `.spice` files available | 11 |
| raw `.spice` files missing | 0 |
| graph matches | 11 |
| graph mismatches | 0 |

The current status is:

```text
raw_spice_graph_match
```

The source-verified run used regenerated local raw SPICE paths recorded in:

```text
generated/analog_harness/stage3_full_regression_20260816_regenerated_raw_v1/raw_spice_manifest_v1.csv
generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_regenerated_raw_v1/stage3_raw_pex_graph_remapped_to_regenerated_raw.json
```

All 11 designs have matching graph semantics, edge counts, zero-edge counts,
and total capacitance.  The strict `C0/C1/...` id comparison is false for all
11 because Magic assigns these ids by output order; graph learning must not use
those ids as stable physical identity.

## 3. Current graph-learning format

Generated graph samples:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/graphs.json
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/graphs.jsonl
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/manifest.csv
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/graphs.json
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/graphs.jsonl
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/manifest.csv
```

Each JSONL row is one graph:

```text
graph_id
design_id
candidate_id
nodes
edge_index
edge_attr
sizing
targets
metadata
```

Node features currently include:

```text
is_power
is_ground
is_supply
is_output_like
degree_all
degree_positive
incident_cap_ff
incident_positive_cap_ff
```

Edge attributes currently include:

```text
cap_id
capacitance_ff
is_zero
is_power_edge
raw_spice_sha256_reported
needs_raw_spice_verification
```

Graph targets currently include:

```text
cap_count
total_cap_ff
output_node_cap_ff
```

Performance targets are intentionally excluded from graph training because
Stage 3 performance labels are observation-only.

## 4. Baseline feature profiles

Training entry point:

```text
python3 -m tools.analog_harness.parasitic_graph_training_baseline
```

Current supported feature profiles:

| profile | purpose | direct total-cap leakage? |
|---|---|---|
| `leaky_smoke_test` | Validate graph-edge aggregation and training I/O | yes |
| `no_total_cap_leakage` | Default research profile; remove direct full-graph cap sums | no direct full-graph sum |
| `structure_only` | Use only topology/count features and no capacitance values | no capacitance values |

The default profile is:

```text
no_total_cap_leakage
```

### 4.1 Excluded features in `no_total_cap_leakage`

```text
edge_total_cap_ff
node_incident_cap_mean_ff
node_incident_cap_max_ff
node_positive_incident_cap_mean_ff
node_positive_incident_cap_max_ff
```

### 4.2 Excluded features in `structure_only`

```text
edge_total_cap_ff
edge_mean_cap_ff
edge_positive_mean_cap_ff
edge_max_cap_ff
node_incident_cap_mean_ff
node_incident_cap_max_ff
node_positive_incident_cap_mean_ff
node_positive_incident_cap_max_ff
```

The `structure_only` profile keeps only:

```text
edge_positive_count
edge_power_count
edge_zero_count
node_degree_max
node_degree_mean
num_edges
num_nodes
output_like_node_count
power_node_count
```

## 5. Baseline results

Generated profile reports:

```text
generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/leaky_smoke_test/
generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/no_total_cap_leakage/
generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/structure_only/
generated/analog_harness/parasitic_modeling/graph_training_baseline_14graphs_source_verified_20260816_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_14graphs_source_verified_20260816_v1/
```

Current 14-graph source-verified leave-one-out MAE:

| profile | model | cap_count | total_cap_ff | output_node_cap_ff |
|---|---|---:|---:|---:|
| `leaky_smoke_test` | mean | 17.6923 | 357.567 fF | 54.1252 fF |
| `leaky_smoke_test` | nearest | 14.7143 | 108.053 fF | 23.5612 fF |
| `leaky_smoke_test` | ridge | 2.3843 | 33.395 fF | 32.3010 fF |
| `no_total_cap_leakage` | mean | 17.6923 | 357.567 fF | 54.1252 fF |
| `no_total_cap_leakage` | nearest | 13.3571 | 168.833 fF | 22.7317 fF |
| `no_total_cap_leakage` | ridge | 2.3027 | 88.1638 fF | 28.2559 fF |
| `structure_only` | mean | 17.6923 | 357.567 fF | 54.1252 fF |
| `structure_only` | nearest | 8.5714 | 501.695 fF | 53.9744 fF |
| `structure_only` | ridge | 2.1088 | 522.502 fF | 46.1084 fF |

Interpretation:

- `leaky_smoke_test` is useful as a pipeline smoke test, but its
  `total_cap_ff` result is not a predictive claim because direct aggregate
  capacitance features are included.
- `no_total_cap_leakage` is the current default research profile.  It removes
  direct full-graph capacitance sums while still allowing local capacitance
  magnitude statistics.
- `structure_only` keeps topology/count features only.  It retains useful
  signal for `cap_count`, but loses most signal for `total_cap_ff` and
  `output_node_cap_ff`.

The strongest current qualitative conclusion is:

```text
Capacitor count is strongly tied to graph structure/count features.
Capacitance magnitude targets need capacitance-value features.
Pure topology is not sufficient for total/output capacitance magnitude.
```

## 6. Current claims and non-claims

### We can currently claim

- The PCS Stage 3 capacitor evidence can be parsed into stable graph-learning
  samples.
- The training entry point can consume `graphs.jsonl` and produce a train
  matrix, predictions, metrics, and Markdown reports.
- Feature profiles can separate pipeline smoke tests from non-leaky research
  checks.
- The current tiny dataset already shows the difference between topology-only
  signal and capacitance-magnitude signal.

### We cannot currently claim

- We do not yet have enough samples for a reliable model-quality claim.
- We do not yet have trusted Stage 3 performance-degradation supervised labels.
- We do not yet have multiple sizing/layout variants per circuit family, so the
  dataset is mostly cross-circuit rather than within-family controlled learning.
- We have not yet connected true upstream GRPO sizing trajectories.

## 7. Follow-up evaluation plan

### E1. Source-of-truth graph audit

Goal: replace Markdown-derived graph trust with raw-spice verification.

Required input:

```text
11 original Stage 3 *_extracted.raw.spice files
or a reproducible script that regenerates them from the aligned environment
```

Checks:

- parse raw `.spice` directly;
- compare capacitor edge identity, edge count, zero-edge count, total cap, and
  capacitance values against the Markdown-derived graph dataset;
- record raw SHA256 and whether it matches the reported historical SHA;
- mark each graph as `raw_spice_verified=true` only after exact or explained
  equivalence.

Current status: completed for regenerated current-environment raw SPICE.
The verified source dataset is:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/
```

Current implementation:

```text
tools/analog_harness/stage3_raw_spice_graph_audit.py
tools/analog_harness/tests/test_stage3_raw_spice_graph_audit.py
```

Current output:

```text
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_v1/
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_regenerated_raw_v2/
```

The regenerated raw audit reports `raw_spice_graph_match`.

### E2. Profile comparison with fixed protocol

Goal: keep the profile comparison reproducible as data grows.

Profiles:

```text
leaky_smoke_test
no_total_cap_leakage
structure_only
```

Metrics:

```text
MAE
max_abs_error
per-design residuals
nearest-neighbor selected source graph
```

Expected use:

- `leaky_smoke_test`: pipeline regression only;
- `no_total_cap_leakage`: default research baseline;
- `structure_only`: topology-only ablation.

### E3. Add family-aware splits after more samples exist

The current 14 graph samples are mostly one candidate per circuit.  Once more
candidate variants exist, use:

```text
leave-one-candidate-out within family
leave-one-family-out across circuits
fixed-family train/test split
```

This is essential because cross-circuit leakage can otherwise make tiny-sample
metrics look more meaningful than they are.

### E4. Add controlled variants before complex models

Before using GNN, diffusion, or RBF-KAN, expand data with controlled variants:

```text
same circuit
same environment
same MOS-only/hybrid overlay boundary
different sizing or controlled layout knobs
raw-spice-verified PEX graph
```

The most valuable next data is not many unrelated circuits, but controlled
within-family variants where the circuit family is fixed and sizing/layout
changes are known.

### E5. Add model families only after the data contract is stable

Proposed model ladder:

1. current no-dependency ridge baseline;
2. ridge/lasso with explicit train/test split;
3. simple MLP on aggregate features;
4. GNN over capacitor graph;
5. conditional generative/diffusion model only after enough graph samples exist.

Do not start from diffusion with 14 graphs.  At this scale, diffusion would
mainly test software integration rather than scientific modeling value.

### E6. Performance-degradation modeling remains blocked

Performance degradation should not be trained from Stage 3 labels yet.

Required before training performance labels:

- trusted post-layout simulation labels;
- clear pre/post comparison protocol;
- corrected bias/testbench overlays where relevant;
- explicit `performance_label_validity.trusted_for_training=true`.

Until then, use PEX structural/magnitude targets only.

### E7. Multi-sizing candidate replay interface

Multiple sizing candidates can now be connected through a versioned manifest
that validates schema, units, action ordering, config compatibility, and
min/max/integer constraints before any physical run is attempted.

Implemented entry point:

```bash
python3 -m tools.analog_harness.cli prepare-sizing-replay \
  --manifest generated/analog_harness/sizing_candidate_replay_20260817_v1/smcnr_two_variant_manifest.yaml \
  --output-dir generated/analog_harness/sizing_candidate_replay_20260817_v1/prepared
```

Artifacts:

```text
tools/analog_harness/sizing_candidate_manifest.py
tools/analog_harness/tests/test_sizing_candidate_manifest.py
generated/analog_harness/sizing_candidate_replay_20260817_v1/prepared/
```

This produces replay-ready `source_state.json` files and a
`batch_replay_manifest.json` whose jobs call the existing PCS
`promote-source-candidate` flow.  GRPO export can use the same manifest schema
later by setting `source_type=grpo_export`; manual controlled sweeps can use
`source_type=controlled_sizing` now.

The source-state handoff now has an explicit L0 format:
`closure_level=L0_ingest_contract_checked` plus a passing
`ingest_contract_check` evidence item.  This is the PCS ingest-contract
checkpoint for source type, target design, mapping, units, action names/count,
complete sizing values, and config/source hashes.  It does not imply layout,
DRC, LVS, PEX, or post-layout simulation success; those remain L1--L6.

Existing local L6 states were then normalized into the same L0 evidence
vocabulary by `tools/analog_harness/l0_existing_l6_audit.py`:

```text
generated/analog_harness/l0_existing_l6_audit_20260819_v1/l0_ingest_contract_records.jsonl
generated/analog_harness/l0_existing_l6_audit_20260819_v1/l0_ingest_contract_summary.json
generated/analog_harness/l0_existing_l6_audit_20260819_v1/l0_ingest_contract_summary.md
```

Result: 70 `L6_post_layout_pvt` state files across 14 designs produce 70
`L0_ingest_contract_checked` pass records.  This is a backfill audit over
already-run candidates, not a layout/PEX rerun.

The L0/L6/raw-PEX/graph/GRPO evidence was then joined into:

```text
generated/analog_harness/sample_admission_registry_20260820_v1/sample_admission_registry.json
generated/analog_harness/sample_admission_registry_20260820_v1/sample_admission_registry.jsonl
generated/analog_harness/sample_admission_registry_20260820_v1/sample_admission_registry.csv
generated/analog_harness/sample_admission_registry_20260820_v1/sample_admission_registry.md
```

Registry counts:

| status | count |
|---|---:|
| `graph_training_admitted` | 48 |
| `l6_not_in_graph_dataset` | 5 |
| `incomplete_admission` | 19 |
| `l0_invalid_sizing` | 8 |
| `physical_replay_failed` | 6 |
| `graph_without_l0_match` | 3 |

The three graph-only rows are useful warnings, not silent passes: Leung NMCNR,
Qu2017 AZC, and Tan CLIA have regenerated raw-PEX graph rows, but the local
regenerated states are only `L4_layout_verified_mos_only`, so the registry keeps
them out of the matched L0/L6 graph-training-admitted bucket.

Decision on the three `graph_without_l0_match` rows: exclude them from the
default research training matrix until true matching L6 provenance is available.
The raw 51-graph dataset is not deleted; the filtered baseline uses the registry
as an admission gate and trains on 48 graph-training-admitted rows:

```text
generated/analog_harness/parasitic_modeling/graph_training_baseline_48admitted_20260820_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_48admitted_20260820_v1/
```

Current 48-admitted, `no_total_cap_leakage`, leave-one-out smoke metrics:

| model | cap_count MAE | total_cap_ff MAE | output_node_cap_ff MAE |
|---|---:|---:|---:|
| mean_baseline | 41.9778 | 293.482 | 295.907 |
| nearest_neighbor | 1.52083 | 84.2825 | 20.415 |
| ridge_regression | 0.906265 | 88.1332 | 21.7339 |

2026-08-17 end-to-end replay result:

```text
smcnr_sizing_probe_0001: L4 PEX-only pass, then L6_post_layout_pvt pass
smcnr_sizing_probe_0002: L4 PEX-only pass, then L6_post_layout_pvt pass
```

Important operational details discovered during replay:

- generated source states must use the config's physical `top_cell`
  (`SMCNR_SE_2st_AMP`), not only the logical `design_id`;
- source states must carry complete sizing values, so missing variables are
  filled from config `init` defaults before replay;
- `MAGICAL_ANAROUTE_PYTHONPATH` must be a container path, currently:

```bash
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module
```

New graph artifacts:

```text
generated/analog_harness/parasitic_modeling/smcnr_sizing_probe_graphs_20260817_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_16graphs_sizing_probe_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_16graphs_sizing_probe_20260817_v1/
```

The 16-graph dataset has 16/16 raw-SPICE-source-verified graphs and 1689
capacitor edges.  It is the first end-to-end proof that multiple sizing
candidates can pass through PCS replay, L6 physical closure, raw PEX parsing,
and graph-baseline consumption.

### E8. 2026-08-17 SMCNR 8-candidate controlled sizing sweep

The next data-growth step expanded the SMCNR family from the two-probe smoke
case to an eight-candidate controlled sweep.  These candidates are local,
source-valid sizing perturbations around the SMCNR baseline; they are not
historical GRPO outputs.

Manifest and prepared replay artifacts:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/smcnr_8_candidate_manifest.yaml
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/prepared/
```

Physical replay results:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/pex_only_runs/pex_only_batch_summary.json
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/full_l6_runs/full_l6_batch_summary.json
```

Result summary:

| stage | candidates | result |
|---|---:|---|
| PEX-only replay | 8/8 | `L4_layout_verified_mos_only` |
| full replay | 8/8 | `L6_post_layout_pvt` |
| raw-SPICE graph parse | 8/8 | source-verified capacitor edge tables |

New graph artifacts:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_24graphs_smcnr_sweep_v1/
generated/analog_harness/parasitic_modeling/graph_training_baseline_24graphs_smcnr_sweep_20260817_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_24graphs_smcnr_sweep_20260817_v1/
```

The 24-graph dataset contains 24/24 raw-SPICE-source-verified L6 graphs, 342
nodes, and 1951 capacitor edges.  The eight new SMCNR sweep rows contribute
262 raw capacitor edges.

Profile comparison was rerun for:

```text
leaky_smoke_test
no_total_cap_leakage
structure_only
```

The comparison table contains 27 rows: three profiles times three simple
models times three parasitic targets.  `no_total_cap_leakage` remains the
default research profile; `structure_only` is the topology-only ablation; and
`leaky_smoke_test` remains only a pipeline smoke check because it intentionally
includes direct capacitance leakage features.

Boundary:

- all new rows are MOS-only projection plus hybrid passive overlay;
- `performance_feasible=false` is retained as metadata and does not invalidate
  parasitic-graph training use;
- the data is still small and SMCNR-heavy, so it supports pipeline and local
  within-family modeling experiments, not broad cross-circuit generalization
  claims.

### E9. 2026-08-17 SMCNR 8-candidate two-variable combo sweep

After the single-variable SMCNR sweep, an additional eight two-variable combo
sizing candidates were generated and replayed through the same flow.

Manifest and prepared replay artifacts:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/smcnr_8_combo_candidate_manifest.yaml
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/prepared/
```

Physical replay results:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/pex_only_runs/pex_only_batch_summary.json
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/full_l6_runs/full_l6_batch_summary.json
```

Result summary:

| stage | candidates | result |
|---|---:|---|
| PEX-only replay | 8/8 | `L4_layout_verified_mos_only` |
| full replay | 8/8 | `L6_post_layout_pvt` |
| raw-SPICE graph parse | 8/8 | source-verified capacitor edge tables |

New graph artifacts:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/
generated/analog_harness/parasitic_modeling/graph_training_baseline_32graphs_smcnr_combo_20260817_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_32graphs_smcnr_combo_20260817_v1/
```

The 32-graph dataset contains 32/32 raw-SPICE-source-verified L6 graphs, 414
nodes, and 2211 capacitor edges.  The eight combo SMCNR rows contribute 260 raw
capacitor edges.

Key profile-comparison total-cap MAE for ridge regression:

| profile | total-cap MAE fF | note |
|---|---:|---|
| `leaky_smoke_test` | 17.0866 | smoke only; includes direct capacitance leakage |
| `no_total_cap_leakage` | 125.010 | default research profile |
| `structure_only` | 205.984 | topology/count-only ablation |

The widened SMCNR-heavy set is useful for verifying local sizing-to-parasitic
response and for hardening the graph pipeline.  It still should not be used as
evidence of broad cross-circuit generalization.

### E10. Family-aware graph baseline evaluation

Family-aware evaluation now separates local SMCNR interpolation from
cross-family transfer.

Implemented entry point:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation
```

Current outputs:

```text
generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/no_total_cap_leakage/
generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/structure_only/
```

Current conclusion:

| protocol | profile | ridge total-cap MAE fF | interpretation |
|---|---|---:|---|
| `within_family_even_odd` | `no_total_cap_leakage` | 0.465582 | SMCNR local interpolation is strong |
| `within_family_even_odd` | `structure_only` | 0.562414 | topology/count signal is already useful locally |
| `leave_family_out` | `no_total_cap_leakage` | 1189.50 | cross-family transfer is weak |
| `leave_family_out` | `structure_only` | 646.697 | cross-family transfer remains weak |

The within-SMCNR split uses current `smcnr_sizing*` rows only and excludes the
historical fixed-GDS SMCNR row.  The next data-growth priority is controlled
within-family variants for non-SMCNR circuits.

### E11. 2026-08-17 Fan non-SMCNR controlled sizing sweep

To reduce the SMCNR-heavy imbalance, Fan SMC was expanded as the first
non-SMCNR controlled family.  The successful path used the official Fan
reproduction source state and symmetry waiver from the Stage2 reproduction
commands, then applied small controlled sizing perturbations.  Naive generated
publication-config source states were intentionally not used as the accepted
data path because they stopped at `L2_pre_layout_pvt`.

Accepted source:

```text
tools/analog_harness/reproduction_inputs/fan_smc_pin_3_cand_0006.source_state.json
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm14:xm13
```

Generated artifacts:

```text
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/candidate_manifest.json
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/source_states/
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/full_l6_runs/
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/graph_edges/
```

Result summary:

| candidate | changed values | closure | performance feasible | caps | total cap fF |
|---|---|---|---|---:|---:|
| `fan_repro_sweep_0000_baseline` | `{}` | `L6_post_layout_pvt` | `false` | 115 | 520.84706 |
| `fan_repro_sweep_0001_input_pair_w_mstep` | `input_pair_w=2.8` | `L6_post_layout_pvt` | `false` | 115 | 520.80192 |
| `fan_repro_sweep_0002_input_pair_w_pstep` | `input_pair_w=3.0` | `L6_post_layout_pvt` | `false` | 121 | 532.59027 |
| `fan_repro_sweep_0003_load2_nmos_w_pstep` | `load2_nmos_w=1.5` | `L6_post_layout_pvt` | `false` | 115 | 520.83408 |

The merged graph-learning dataset is:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_36graphs_fan_sweep_v1/
```

It contains 36/36 raw-SPICE-source-verified graphs, 486 nodes, and 2677
capacitor edges.  Fan now contributes four same-family graph rows, which is
enough for a minimal Fan within-family split but still far from enough for a
robust cross-circuit model.

Family-aware evaluation was updated so the within-family split can be limited
by source-family prefix:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_36graphs_fan_sweep_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id fan_smc_pin_3 \
  --within-source-family-prefix fan_smc_reproduction_sweep \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_36graphs_fan_sweep_20260817_v1/no_total_cap_leakage
```

Key Fan-aware total-cap MAE:

| protocol | profile | nearest-neighbor MAE fF | ridge MAE fF | interpretation |
|---|---|---:|---:|---|
| `within_family_even_odd` | `no_total_cap_leakage` | 0.02906 | 0.400516 | Fan local perturbation is easy at this tiny scale |
| `within_family_even_odd` | `structure_only` | 0.02906 | 0.681461 | topology/count-only features still capture these small Fan changes |
| `leave_family_out` | `no_total_cap_leakage` | 649.311 | 1046.66 | cross-family transfer remains weak |
| `leave_family_out` | `structure_only` | 534.947 | 584.181 | structure-only transfer remains weak |

Boundary: all Fan rows are MOS-only projection plus hybrid passive overlay.
`performance_feasible=false` is retained as metadata and does not invalidate
their use for parasitic graph data plumbing.

### E12. 2026-08-18 Leung non-SMCNR controlled sizing sweep

Leung NMCF was expanded with the same official-reproduction-source-state method
used for Fan.  The accepted baseline source state and waivers are:

```text
tools/analog_harness/reproduction_inputs/leung_nmcf_pin_3_cand_0001.source_state.json
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm23:xm17,xm22:xm18,xm14:xm13
```

Generated artifacts:

```text
generated/analog_harness/leung_nmcf_reproduction_probe_20260818_v1/leung_nmcf/
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/full_l6_runs/
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/graph_edges/
```

Result summary:

| candidate | changed values | closure | performance feasible | caps | total cap fF |
|---|---|---|---|---:|---:|
| `leung_repro_sweep_0000_baseline` | `{}` | `L6_post_layout_pvt` | `false` | 115 | 232.13717 |
| `leung_repro_sweep_0001_input_pair_w_mstep` | `input_pair_w=1.2` | `L6_post_layout_pvt` | `false` | 115 | 232.11217 |
| `leung_repro_sweep_0002_input_pair_w_pstep` | `input_pair_w=1.4` | `L6_post_layout_pvt` | `false` | 116 | 216.91159 |
| `leung_repro_sweep_0003_load2_nmos_w_pstep` | `load2_nmos_w=1.1` | `L6_post_layout_pvt` | `false` | 115 | 232.13655 |

The merged graph-learning dataset is now:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_40graphs_fan_leung_sweep_v1/
```

It contains 40/40 raw-SPICE-source-verified graphs, 558 nodes, and 3138
capacitor edges.  Fan and Leung now each have four same-family controlled rows,
while SMCNR remains the largest controlled family.

Family-aware evaluation outputs:

```text
generated/analog_harness/parasitic_modeling/family_aware_eval_40graphs_fan_leung_sweep_20260818_v1/leung/
generated/analog_harness/parasitic_modeling/family_aware_eval_40graphs_fan_leung_sweep_20260818_v1/fan/
generated/analog_harness/parasitic_modeling/profile_comparison_40graphs_fan_leung_sweep_20260818_v1/
```

Key total-cap MAE after adding Leung:

| protocol | family/profile | nearest-neighbor MAE fF | ridge MAE fF | interpretation |
|---|---|---:|---:|---|
| `within_family_even_odd` | Leung / `no_total_cap_leakage` | 0.01281 | 0.505604 | Leung local perturbation is learnable at tiny scale |
| `within_family_even_odd` | Leung / `structure_only` | 0.01281 | 0.833056 | topology/count-only features capture most local Leung variation |
| `within_family_even_odd` | Fan / `no_total_cap_leakage` | 0.02906 | 0.400516 | Fan local split remains stable in the 40-graph set |
| `leave_family_out` | `no_total_cap_leakage` | 591.045 | 948.908 | cross-family transfer remains weak |
| `leave_family_out` | `structure_only` | 501.000 | 457.707 | structure-only transfer is still not reliable enough for claims |

Default profile-comparison ridge total-cap MAE on all 40 graphs:

| profile | ridge total-cap MAE fF | note |
|---|---:|---|
| `leaky_smoke_test` | 15.0150 | smoke only; includes capacitance leakage |
| `no_total_cap_leakage` | 106.964 | default research profile |
| `structure_only` | 189.644 | topology/count-only ablation |

Boundary: Leung rows are also MOS-only projection plus hybrid passive overlay,
not full passive signoff.  They are valid graph/data-plumbing samples despite
`performance_feasible=false`.

### E13. 2026-08-18 Sau non-SMCNR controlled sizing sweep

Sau CFCC was checked before expansion because it did not have a Fan/Leung-style
publication `tools/analog_harness/reproduction_inputs/*` source-state file.
Instead, the accepted mother state is the Stage3 L6 state referenced by the
Stage3 regression manifest.  A fresh isolated probe using that state reached
`L6_post_layout_pvt`, so Sau was admitted as a controlled expansion family.

Accepted source:

```text
generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3/cand_0006/state.json
generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/sau_cfcc_pin_3.yaml
```

Generated artifacts:

```text
generated/analog_harness/sau_cfcc_reproduction_probe_20260818_v1/sau_cfcc/
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/full_l6_runs/
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/graph_edges/
```

Result summary:

| candidate | changed values | closure | included in dataset | caps | total cap fF |
|---|---|---|---|---:|---:|
| `sau_repro_sweep_0000_baseline` | `{}` | `L6_post_layout_pvt` | yes | 99 | 227.91273 |
| `sau_repro_sweep_0001_cap0_mstep` | `capacitor_0=1.10` | `L6_post_layout_pvt` | yes | 99 | 227.91273 |
| `sau_repro_sweep_0002_gm1_pmos_w_pstep` | `mosfet_8_2_w_gm1_pmos=1.1` | `L6_post_layout_pvt` | yes | 99 | 227.93797 |
| `sau_repro_sweep_0003_load2_nmos_w_pstep` | `mosfet_21_2_w_load2_nmos=1.1` | `L2_pre_layout_pvt` | no | n/a | n/a |
| `sau_repro_sweep_0004_cap0_pstep` | `capacitor_0=1.20` | `L6_post_layout_pvt` | yes | 99 | 227.91273 |

The merged graph-learning dataset is now:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_44graphs_fan_leung_sau_sweep_v1/
```

It contains 44/44 raw-SPICE-source-verified graphs, 630 nodes, and 3534
capacitor edges.  Fan, Leung, and Sau now each have four same-family rows.

Family-aware evaluation outputs:

```text
generated/analog_harness/parasitic_modeling/family_aware_eval_44graphs_fan_leung_sau_sweep_20260818_v1/sau/
generated/analog_harness/parasitic_modeling/family_aware_eval_44graphs_fan_leung_sau_sweep_20260818_v1/fan/
generated/analog_harness/parasitic_modeling/family_aware_eval_44graphs_fan_leung_sau_sweep_20260818_v1/leung/
generated/analog_harness/parasitic_modeling/profile_comparison_44graphs_fan_leung_sau_sweep_20260818_v1/
```

Key total-cap MAE after adding Sau:

| protocol | family/profile | nearest-neighbor MAE fF | ridge MAE fF | interpretation |
|---|---|---:|---:|---|
| `within_family_even_odd` | Sau / `no_total_cap_leakage` | 0.00000 | 0.002524 | Sau local split is nearly constant under accepted MOS-only perturbations |
| `within_family_even_odd` | Sau / `structure_only` | 0.00000 | 0.012620 | structure-only sees the same near-constant Sau target |
| `within_family_even_odd` | Fan / `no_total_cap_leakage` | 0.02906 | 0.400516 | Fan local split remains stable |
| `within_family_even_odd` | Leung / `no_total_cap_leakage` | 0.01281 | 0.505604 | Leung local split remains stable |
| `leave_family_out` | `no_total_cap_leakage` | 563.239 | 883.582 | cross-family transfer remains weak |
| `leave_family_out` | `structure_only` | 481.382 | 285.101 | structure-only transfer improves but is still not a final model claim |

Default profile-comparison ridge total-cap MAE on all 44 graphs:

| profile | ridge total-cap MAE fF | note |
|---|---:|---|
| `leaky_smoke_test` | 14.0377 | smoke only; includes capacitance leakage |
| `no_total_cap_leakage` | 97.1162 | default research profile |
| `structure_only` | 177.523 | topology/count-only ablation |

Important boundary: the two Sau `capacitor_0` perturbations do not change the
MOS-only raw PEX capacitor graph.  They likely affect the hybrid passive
overlay/simulation netlist rather than Magic-extracted MOS-only parasitics.
For raw-PEX graph modeling, such passive-overlay-only knobs are weak labels.

### E14. 2026-08-19 Alfio non-SMCNR controlled MOS sizing sweep

Alfio RAFFC was expanded only after a fresh isolated reproduction probe from
the Stage3 L6 source state.  The probe used the frozen Magic `8.3.637` runtime
contract and reached `L6_post_layout_pvt`; the earlier failed probe was caused
by the local Docker image not being available, not by an Alfio circuit failure.

Accepted source:

```text
generated/analog_harness/stage3_amplifier_coverage_v1/a/alfio_raffc_pin_3/cand_0001/state.json
generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/alfio_raffc_pin_3.yaml
generated/analog_harness/alfio_raffc_reproduction_probe_20260818_v2/alfio_raffc/
```

Generated artifacts:

```text
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/full_l6_runs/
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/graph_edges/
```

Result summary:

| candidate | changed values | closure | included in dataset | caps | total cap fF |
|---|---|---|---|---:|---:|
| `alfio_repro_sweep_0000_baseline` | `{}` | `L6_post_layout_pvt` | yes | 130 | 99.32308 |
| `alfio_repro_sweep_0001_gm1_pmos_w_pstep` | `mosfet_8_2_w_gm1_pmos=1.1` | `L6_post_layout_pvt` | yes | 130 | 99.45836 |
| `alfio_repro_sweep_0002_gm2_pmos_w_pstep` | `mosfet_10_1_w_gm2_pmos=1.1` | `L6_post_layout_pvt` | yes | 126 | 99.23916 |
| `alfio_repro_sweep_0003_gmb_nmos_w_pstep` | `mosfet_15_2_w_gmb_nmos=1.1` | `L6_post_layout_pvt` | yes | 128 | 103.41121 |

The merged graph-learning dataset is now:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_48graphs_fan_leung_sau_alfio_sweep_v1/
```

It contains 48/48 raw-SPICE-source-verified graphs, 702 nodes, and 4048
capacitor edges.  Fan, Leung, Sau, and Alfio now each have four same-family
controlled rows in addition to the broader Stage3/fixed-GDS/SMCNR rows.

Training/profile artifacts:

```text
generated/analog_harness/parasitic_modeling/graph_training_baseline_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/
generated/analog_harness/parasitic_modeling/family_aware_eval_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/alfio/
generated/analog_harness/parasitic_modeling/family_aware_eval_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/fan/
generated/analog_harness/parasitic_modeling/family_aware_eval_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/leung/
generated/analog_harness/parasitic_modeling/family_aware_eval_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/sau/
```

Key total-cap MAE after adding Alfio:

| protocol | family/profile | nearest-neighbor MAE fF | ridge MAE fF | interpretation |
|---|---|---:|---:|---|
| `within_family_even_odd` | Alfio / `no_total_cap_leakage` | 2.11170 | 2.07256 | Alfio MOS perturbations create a real local PEX-cap variation |
| `within_family_even_odd` | Alfio / `structure_only` | 2.11170 | 2.12486 | topology/count-only features are close but not enough to remove the local error |
| `within_family_even_odd` | Fan / `no_total_cap_leakage` | 0.02906 | 0.400516 | Fan local split remains stable |
| `within_family_even_odd` | Leung / `no_total_cap_leakage` | 0.01281 | 0.505604 | Leung local split remains stable |
| `within_family_even_odd` | Sau / `no_total_cap_leakage` | 0.00000 | 0.002524 | Sau remains nearly constant under accepted MOS-only rows |
| `leave_family_out` | `no_total_cap_leakage` | 521.165 | 797.459 | cross-family transfer remains weak |
| `leave_family_out` | `structure_only` | 505.548 | 442.898 | structure-only transfer is still only a diagnostic, not a final claim |

Default profile-comparison ridge total-cap MAE on all 48 graphs:

| profile | ridge total-cap MAE fF | note |
|---|---:|---|
| `leaky_smoke_test` | 12.9589 | smoke only; includes capacitance leakage |
| `no_total_cap_leakage` | 90.4739 | default research profile |
| `structure_only` | 175.511 | topology/count-only ablation |

Important boundary: Alfio rows are also MOS-only projection plus hybrid passive
overlay.  `performance_feasible=null` remains observation metadata and is not a
graph-admission gate.  Compared with Sau passive-overlay-only capacitor knobs,
the Alfio MOS-width perturbations are more useful for raw-PEX graph modeling
because they alter the Magic-extracted MOS-only capacitor graph.

## 8. Recommended next action

### E15. 2026-08-19 Alfio effective MOS sizing sweep v2

After the first Alfio sweep showed that only the `gmb_nmos_w` perturbation
created a clearly visible MOS-only PEX change, a second small grid was run
around `mosfet_15_2_w_gmb_nmos` and `mosfet_21_2_w_load2_nmos`.  Both knobs
are legal in the Stage3 Alfio config over `0.5..10.0` with `0.1` step size.

Generated artifacts:

```text
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/candidate_manifest.json
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/source_states/
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/full_l6_runs/
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/graph_edges/
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/sweep_summary.md
```

Result summary:

| candidate | changed values | closure | included in dataset | caps | total cap fF |
|---|---|---|---|---:|---:|
| `alfio_effective_v2_0001_gmb_w_1p3` | `mosfet_15_2_w_gmb_nmos=1.3` | `L2_pre_layout_pvt` | no | n/a | n/a |
| `alfio_effective_v2_0002_gmb_w_1p5` | `mosfet_15_2_w_gmb_nmos=1.5` | `L2_pre_layout_pvt` | no | n/a | n/a |
| `alfio_effective_v2_0003_load2_w_1p2` | `mosfet_21_2_w_load2_nmos=1.2` | `L2_pre_layout_pvt` | no | n/a | n/a |
| `alfio_effective_v2_0004_load2_w_1p5` | `mosfet_21_2_w_load2_nmos=1.5` | `L6_post_layout_pvt` | yes | 130 | 100.22956 |
| `alfio_effective_v2_0005_gmb_1p3_load2_1p2` | `gmb=1.3, load2=1.2` | `L6_post_layout_pvt` | yes | 128 | 104.29321 |
| `alfio_effective_v2_0006_gmb_1p5_load2_1p5` | `gmb=1.5, load2=1.5` | `L6_post_layout_pvt` | yes | 127 | 105.29289 |

The three excluded rows pass pre-layout nominal and PVT, then fail layout
verification.  They are useful as physical-closure boundary evidence but are
not graph-training rows because they do not produce admitted raw PEX.

The merged graph-learning dataset is now:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1/
```

It contains 51/51 raw-SPICE-source-verified graphs, 756 nodes, and 4433
capacitor edges.  Alfio now has 7 controlled L6 rows across the reproduction
and effective-v2 sweeps, plus the original Stage3 fresh row.

Training/profile artifacts:

```text
generated/analog_harness/parasitic_modeling/graph_training_baseline_51graphs_alfio_effective_v2_20260819_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_51graphs_alfio_effective_v2_20260819_v1/
generated/analog_harness/parasitic_modeling/family_aware_eval_51graphs_alfio_effective_v2_20260819_v1/alfio_reproduction/
generated/analog_harness/parasitic_modeling/family_aware_eval_51graphs_alfio_effective_v2_20260819_v1/alfio_controlled_all/
```

Key total-cap MAE after adding Alfio effective-v2:

| protocol | family/profile | nearest-neighbor MAE fF | ridge MAE fF | interpretation |
|---|---|---:|---:|---|
| `within_family_even_odd` | Alfio reproduction / `no_total_cap_leakage` | 2.11170 | 2.07256 | original four-row Alfio split |
| `within_family_even_odd` | Alfio controlled-all / `no_total_cap_leakage` | 2.35700 | 1.95783 | v1+v2 gives a stronger local Alfio range |

Default profile-comparison ridge total-cap MAE on all 51 graphs:

| profile | ridge total-cap MAE fF | note |
|---|---:|---|
| `leaky_smoke_test` | 12.2576 | smoke only; includes capacitance leakage |
| `no_total_cap_leakage` | 84.6809 | default research profile |
| `structure_only` | 168.317 | topology/count-only ablation |

Important boundary: larger single-variable `gmb_nmos_w` changes can break
layout verification, while `load2_nmos_w=1.5` and two combined `gmb/load2`
points still close to L6.  This is exactly the kind of physical-closure
constraint that the later GRPO sizing export should preserve rather than
bypass.

Use the 51-graph source-verified dataset as the fixed smoke baseline.  Next,
define the GRPO sizing export contract and test it with these controlled
source states before ingesting real upstream GRPO distributions.

For modeling, continue to treat this as a tiny evidence-backed graph pipeline
smoke dataset, not as a statistically meaningful model-quality dataset.

### E16. 2026-08-19 GRPO export to PCS admission gate smoke

The local conda `analoggym` environment can execute the public AnalogGym-Opt
GRPO core for `amp_dfcfc2` and export real sizing candidates.  A non-invasive
exporter produced 8 TT rollout candidates with 27-dimensional normalized and
real actions:

```text
generated/analog_harness/grpo_candidate_export_20260819_v1/
```

The admission bridge then mapped those actions into the existing PCS Stage3
`leung_dfcfc2_pin_3` sizing namespace and ran the manifest legality gate:

```text
generated/analog_harness/grpo_admission_20260819_v1/grpo_sizing_manifest.yaml
generated/analog_harness/grpo_admission_20260819_v1/replayable_sizing_manifest.yaml
generated/analog_harness/grpo_admission_20260819_v1/physical_closure_failure_labels.jsonl
generated/analog_harness/grpo_admission_20260819_v1/admission_summary.json
```

Admission result:

| count | value |
|---|---:|
| GRPO candidates | 8 |
| replayable PCS candidates | 0 |
| L0 invalid sizing rows | 8 |
| admitted raw-PEX graph samples | 0 |

All eight candidates fail the same sizing-contract check: AnalogGym-Opt's
`M_M12` action-space produces values from 227 to 481, which map to
`mosfet_12_1_m_gmf2_pmos`, while the current generated PCS
`leung_dfcfc2_pin_3` config bounds that variable to `1..50`.  The original
AnalogGym `amp_dfcfc2.yaml` action-space lists `M12` over `100..500`, so this
is an upstream action-space vs PCS replay-config contract mismatch, not a
layout, Docker, Magic, DRC, LVS, or PEX failure.

Boundary: no candidate was clipped, no PCS config bound was widened, and no
tool behavior was changed to force replay.  Since there are zero replayable
candidates, the physical replay, raw-PEX graph extraction, and graph-dataset
merge stages are intentionally no-ops.  The current graph-modeling baseline
therefore remains the 51-graph Alfio-effective-v2 dataset.

L0 naming note: rejected rows such as this first batch are admission-audit
failures (`L0_invalid_sizing_for_pcs_config`).  Replayable rows are instead
materialized as source states with `L0_ingest_contract_checked`, then promoted
through PCS physical stages until they either stop with a later failure label or
reach `L6_post_layout_pvt`.
