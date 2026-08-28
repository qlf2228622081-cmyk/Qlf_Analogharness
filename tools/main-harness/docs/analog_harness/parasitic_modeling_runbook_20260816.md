# Parasitic Modeling Runbook, 2026-08-16

This runbook explains how to reproduce the current PCS parasitic-modeling data
pipeline from the available evidence artifacts.  It is intentionally scoped to
data parsing, graph-sample construction, feature-profile baselines, and profile
comparison.  It does not rerun Magic, Netgen, layout, PEX, or post-layout
simulation.

## 1. Baseline assumptions

Run commands from the aligned PCS worktree:

```bash
cd /home/qlf/IOT/references/pcs-harness-align-origin-main-20260815
```

Current branch:

```text
align/origin-main-20260815
```

The upstream-aligned base includes PCS Stage 3 physical-flow evidence.  The
local branch adds the AnalogHarness parasitic-modeling data pipeline.

Important boundary:

```text
mos_only_projection + hybrid_passive_overlay
```

This is not native-passive full-GDS LVS, not property-level signoff, and not a
performance-feasible claim.

## 2. Required inputs

### 2.1 Summary-level state evidence

The 14-record summary dataset is built from committed/generated PCS state
artifacts already present in this worktree.

Expected generated source:

```text
generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/dataset.json
```

### 2.2 Stage 3 capacitor edge evidence

The 11 Stage 3 capacitor graphs are parsed from the Markdown evidence package:

```text
../searching/补全师兄那次 stage3_full_regression_20260813_v1 的 11 条 fresh L6 证据包_回答版_v2.md
```

This evidence contains capacitor edge tables extracted from reported raw PEX
files, but the raw `.spice` files themselves are not locally present.

Therefore graph samples carry:

```text
raw_spice_available=false
needs_raw_spice_verification=true
```

## 3. One-command inventory of current generated outputs

Useful folders:

```text
generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/
generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/
generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/
generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/
generated/analog_harness/parasitic_modeling/profile_comparison_20260816_v1/
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_v1/
```

To inspect the current state document:

```bash
sed -n '1,220p' docs/analog_harness/parasitic_modeling_status_20260816.md
```

## 4. Reproduce the pipeline

### Step 1: Build the 14-record summary dataset

```bash
python3 -m tools.analog_harness.parasitic_dataset \
  --output-dir generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1
```

Expected key output:

```text
generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/dataset.json
```

Expected counts:

```text
records: 14
stage2_fixed_gds: 3
stage3_fresh: 11
flow_l6: 14
```

### Step 2: Parse Stage 3 raw PEX capacitor edge tables

```bash
python3 -m tools.analog_harness.stage3_raw_pex_graph \
  --source-markdown '../searching/补全师兄那次 stage3_full_regression_20260813_v1 的 11 条 fresh L6 证据包_回答版_v2.md' \
  --output-dir generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1
```

Expected key outputs:

```text
stage3_raw_pex_graph.json
edges.csv
graph_summary.csv
README.md
```

Expected counts:

```text
designs: 11
edges_all: 1360
edges_positive: 1196
edges_zero: 164
raw_spice_available: false
```

### Step 3: Join summary records with graph evidence

```bash
python3 -m tools.analog_harness.parasitic_modeling_dataset \
  --summary-dataset generated/analog_harness/parasitic_modeling/baseline_dataset_20260815_v1/dataset.json \
  --graph-dataset generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/stage3_raw_pex_graph.json \
  --output-dir generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1
```

Expected key output:

```text
generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/parasitic_modeling_dataset.json
```

Expected counts:

```text
records: 14
records_with_graph: 14
summary_only_records: 0
pex_summary_training_records: 14
graph_training_records: 14
performance_training_records: 1
observation_only_records: 11
```

### Step 4: Export graph-learning samples

```bash
python3 -m tools.analog_harness.parasitic_graph_learning_samples \
  --dataset generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/parasitic_modeling_dataset.json \
  --output-dir generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1
```

Expected key outputs:

```text
graphs.json
graphs.jsonl
manifest.csv
README.md
```

Expected counts:

```text
graphs: 14
nodes: 252
edges_all: 1624
edges_positive: 1441
zero_edges: 183
raw_spice_available: 14
raw_spice_source_verified: 14
```

Each `graphs.jsonl` row is one graph with:

```text
nodes
edge_index
edge_attr
sizing
targets
metadata
```

### Step 5: Run graph JSONL aggregate baseline

This is a simple graph-consumer smoke test.  It does not train a GNN.

```bash
python3 -m tools.analog_harness.parasitic_graph_baseline \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/graphs.jsonl \
  --output-dir generated/analog_harness/parasitic_modeling/graph_baseline_20260816_v1
```

Expected key output:

```text
generated/analog_harness/parasitic_modeling/graph_baseline_20260816_v1/graph_baseline_report.md
```

Purpose:

```text
Verify that training/evaluation code can consume graph JSONL and aggregate
edge/node features deterministically.
```

### Step 6: Run graph training baseline profiles

The training baseline writes:

```text
train_matrix.csv
predictions.csv
metrics.json
report.md
```

Run all three profiles:

```bash
for profile in leaky_smoke_test no_total_cap_leakage structure_only; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_v1/graphs.jsonl \
    --feature-profile "$profile" \
    --output-dir "generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816/$profile"
done
```

Current profiles:

| profile | use |
|---|---|
| `leaky_smoke_test` | pipeline smoke test; includes direct total-cap leakage |
| `no_total_cap_leakage` | default research profile |
| `structure_only` | topology/count ablation; no capacitance value features |

The default profile for the command is:

```text
no_total_cap_leakage
```

### Step 7: Summarize feature-profile comparison

```bash
python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_20260816_v1
```

Expected key outputs:

```text
profile_comparison.json
profile_comparison.csv
profile_comparison.md
```

Current expected summary:

```text
profiles: 3
rows: 27
```

That is:

```text
3 profiles x 3 models x 3 targets = 27 rows
```

### Step 8: Audit raw SPICE source-of-truth graph evidence

This step checks whether the 11 Stage 3 `*_extracted.raw.spice` files are
present locally and compares their capacitor edges against the Markdown-derived
graph dataset.  The current source-verified path uses locally regenerated raw
SPICE files from the aligned Magic 8.3.637/PCS environment.

```bash
python3 -m tools.analog_harness.stage3_raw_spice_graph_audit \
  --graph-dataset generated/analog_harness/parasitic_modeling/stage3_raw_pex_graph_20260816_v1/stage3_raw_pex_graph.json \
  --repo-root . \
  --output-dir generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_v1
```

Current expected key outputs:

```text
raw_spice_graph_audit.json
missing_raw_spice_manifest.csv
raw_spice_sha256_manifest.csv
edge_equivalence_report.csv
README.md
```

Historical missing-file status:

```text
blocked_missing_raw_spice
```

Current regenerated-source status:

```text
generated/analog_harness/parasitic_modeling/raw_spice_graph_audit_20260816_regenerated_raw_v2/
audit_status: raw_spice_graph_match
raw_spice_available: 11
graph_matches: 11
graph_mismatches: 0
```

Important interpretation: Magic capacitor ids such as `C0`, `C1`, ... are
output-order labels, not stable graph identities.  The audit therefore reports
both strict id equivalence and graph equivalence.  For graph learning, use
unordered `(node_1, node_2, capacitance_ff)` multiset equivalence.

The source-verified graph-learning dataset generated from this audit is:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/
```

The three former summary-only Stage 2 fixed-GDS records are converted directly
from raw SPICE capacitor records by:

```bash
python3 -m tools.analog_harness.parasitic_raw_spice_graph_edges \
  --dataset generated/analog_harness/parasitic_modeling/unified_dataset_20260816_v1/parasitic_modeling_dataset.json \
  --raw-manifest generated/analog_harness/parasitic_modeling/raw_spice_graph_edges_stage2_fixed_gds_20260816_v1/raw_spice_manifest.csv \
  --output-dir generated/analog_harness/parasitic_modeling/raw_spice_graph_edges_stage2_fixed_gds_20260816_v1
```

The resulting 14-graph source-verified dataset is:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_14graphs_source_verified_v1/
```

It can be consumed with the normal training command:

```bash
for profile in leaky_smoke_test no_total_cap_leakage structure_only; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260816_source_verified_v1/graphs.jsonl \
    --feature-profile "$profile" \
    --output-dir "generated/analog_harness/parasitic_modeling/graph_training_baseline_source_verified_20260816_v1/$profile"
done

python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_source_verified_20260816_v1 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_source_verified_20260816_v1
```

## 5. How to interpret the current results

Current headline:

```text
Pure topology/count features are useful for cap_count.
Capacitance magnitude targets need capacitance-value features.
```

The comparison table currently shows:

| profile | ridge cap_count MAE | ridge total_cap_ff MAE | ridge output_node_cap_ff MAE |
|---|---:|---:|---:|
| `leaky_smoke_test` | 0.7789 | 13.9358 fF | 29.8882 fF |
| `no_total_cap_leakage` | 0.7918 | 33.9398 fF | 30.3568 fF |
| `structure_only` | 0.7082 | 604.8823 fF | 59.2688 fF |

Interpretation:

- `leaky_smoke_test` proves pipeline aggregation works; do not use it for
  scientific total-cap prediction claims.
- `no_total_cap_leakage` is the preferred current research profile.
- `structure_only` shows that topology/count features can explain capacitor
  count but not total capacitance magnitude.

## 6. What can and cannot be claimed

### Can claim

- The pipeline can parse current Stage 3 capacitor evidence into graph-learning
  samples.
- `graphs.jsonl` can be consumed by deterministic training/evaluation scripts.
- Feature profiles separate direct-leakage smoke tests from more meaningful
  research checks.
- The current data already distinguishes topology signal from capacitance-value
  signal.
- The 14 graph samples now have raw SPICE source verification.

### Cannot claim

- Do not claim model quality from 14 graphs.
- Do not claim Stage 3 performance feasibility.
- Do not train performance-degradation labels from Stage 3 observation-only
  metrics.
- Do not claim GNN/diffusion readiness beyond software-integration experiments.

## 7. Verification commands

Run focused tests:

```bash
python3 -m unittest tools.analog_harness.tests.test_parasitic_profile_comparison
python3 -m unittest tools.analog_harness.tests.test_parasitic_graph_training_baseline
```

Run all AnalogHarness tests:

```bash
python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'
```

Run PCS physical test-suite partitions:

```bash
python3 -m tools.sky130_adapter.pcs_physical_test_suites production
python3 -m tools.sky130_adapter.pcs_physical_test_suites setup
python3 -m tools.sky130_adapter.pcs_physical_test_suites diagnostic
```

Current verified state after adding the profile-comparison command:

```text
AnalogHarness: 229 tests OK
production physical suite: 92 OK, skipped 7
setup suite: 4 OK
diagnostic suite: 34 OK
raw SPICE graph audit test: 4 OK
source-verified profile comparison: 3 profiles x 3 models x 3 targets = 27 rows
14-graph source-verified profile comparison: 27 rows
```

Focused raw-SPICE audit test:

```bash
PYTHONPATH=. python3 tools/analog_harness/tests/test_stage3_raw_spice_graph_audit.py
```

Expected output:

```text
Ran 3 tests
OK
```

## 8. Where to add future inputs

### 8.1 Raw `.spice` evidence

If the original Stage 3 raw PEX files become available, add or reference them
through a new generated evidence folder rather than overwriting the
Markdown-derived graph dataset:

```text
generated/analog_harness/parasitic_modeling/raw_spice_verification_<date>/
```

Required audit outputs:

```text
raw_spice_graph_audit.json
missing_raw_spice_manifest.csv
edge_equivalence_report.csv
raw_spice_sha256_manifest.csv
README.md
```

### 8.2 GRPO sizing candidates

When true upstream GRPO sizing trajectories are available, add them as a new
candidate source family instead of mixing them into the current Stage 3 default
coverage:

```text
generated/analog_harness/parasitic_modeling/grpo_candidates_<date>/
```

Required fields:

```text
design_id
candidate_id
source_family=historical_grpo_search or checkpoint_inference
sizing values
pre-layout metrics
layout/PEX status
raw PEX graph if available
performance_label_validity
```

### 8.3 Controlled within-family variants

The most valuable next data is controlled within-family variation:

```text
same circuit family
same environment
same MOS-only/hybrid overlay boundary
known sizing or layout knob change
raw-spice-verified PEX graph
```

These variants are more useful for parasitic modeling than many unrelated
single-candidate circuits.

## 9. Recommended next experiment

Before adding GNN or diffusion, run a controlled data-growth experiment:

1. choose one stable family;
2. generate several source-valid sizing/layout variants;
3. close layout/DRC/LVS/PEX under the same environment;
4. verify raw PEX graph equivalence;
5. rerun:

```bash
python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_v1_20260816 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_20260816_v1
```

Use the change in profile gaps to decide whether the next model should be:

```text
aggregate-feature regression
GNN over capacitor graph
or only more data collection
```

## 10. Multi-sizing candidate replay interface

Multiple sizing candidates enter PCS through a versioned sizing manifest, not
through ad-hoc path edits.  The manifest is validated against the target
Harness config's `sizing_variables`, then converted into replay-ready
`source_state.json` files and a batch replay manifest.

The replay-ready source state is the formal L0 record:

```text
closure_level: L0_ingest_contract_checked
evidence[0].stage: ingest_contract_check
evidence[0].status: pass
```

L0 is deliberately an ingest-contract state, not a physical-closure state.  It
records that the upstream or controlled sizing row can be named, mapped,
unit-converted, hashed, and checked against the target PCS config.  The L0
evidence metrics include `source_type`, `target_design_id`, `family_id`,
`mapping_contract`, `provided_sizing_count`, `complete_sizing_count`,
`action_name_count`, `config_sha256`, and source-state schema version.  Layout,
DRC, LVS, PEX, and post-layout simulation remain L1--L6 responsibilities.

Entry point:

```bash
python3 -m tools.analog_harness.cli prepare-sizing-replay \
  --manifest generated/analog_harness/sizing_candidate_replay_20260817_v1/smcnr_two_variant_manifest.yaml \
  --output-dir generated/analog_harness/sizing_candidate_replay_20260817_v1/prepared
```

Implemented files:

```text
tools/analog_harness/sizing_candidate_manifest.py
tools/analog_harness/tests/test_sizing_candidate_manifest.py
```

The interface performs three gates:

1. schema gate: checks manifest version, candidate ids, sizing values, units,
   action names, and action vector length;
2. compatibility gate: checks every sizing variable exists in the target
   config and obeys min/max/integer constraints;
3. replay-preparation gate: writes one source state per candidate plus
   `batch_replay_manifest.json` with `promote-source-candidate` commands.

Only candidates that pass these gates receive
`closure_level=L0_ingest_contract_checked`.  Candidates rejected before source
state generation, for example rows outside the target PCS config, are tracked
separately by the admission audit as `L0_invalid_sizing_for_pcs_config`.

Existing L6 state files can be normalized into the same L0 evidence vocabulary
without rewriting the original state files:

```bash
python3 -m tools.analog_harness.cli audit-existing-l6-l0 \
  --root generated/analog_harness \
  --output-dir generated/analog_harness/l0_existing_l6_audit_20260819_v1
```

This writes:

```text
l0_ingest_contract_records.jsonl
l0_ingest_contract_summary.json
l0_ingest_contract_summary.md
```

The 2026-08-19 local audit found 70 existing `L6_post_layout_pvt` state files
across 14 designs and produced 70 L0 pass records.  These records use
`source_contract_class=historical_l6_state_backfill` when the run predates the
formal L0 source-state schema.  Treat them as provenance normalization and
indexing for already-observed L6 states, not as new physical replay evidence.

To build the unified admission table used before GRPO dataset ingestion, run:

```bash
python3 -m tools.analog_harness.cli sample-admission-registry \
  --l0-records-jsonl generated/analog_harness/l0_existing_l6_audit_20260819_v1/l0_ingest_contract_records.jsonl \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1/graphs.jsonl \
  --default-grpo-admission-json generated/analog_harness/grpo_admission_20260819_v1/admission_summary.json \
  --grpo-diagnostic-json generated/analog_harness/grpo_m12_bound_experiment_20260819_v1/full_l6_all8_admission_audit.json \
  --output-dir generated/analog_harness/sample_admission_registry_20260820_v1
```

The registry writes JSON, JSONL, CSV, and Markdown summaries.  The 2026-08-20
registry has 89 records: 48 selected graph samples with matched L0/L6/raw-PEX
provenance, 5 L6/raw-PEX rows not yet in the selected graph dataset, 19
historical L6 rows without locally resolved raw-PEX hashes, 8 default PCS-config
GRPO L0-invalid rows, 6 M12-max500 GRPO physical failures, and 3 graph rows
without an L0 match.  The graph-only rows must remain flagged until their
regenerated raw-PEX graph provenance is reconciled with an L6 state.

Default research training must use the registry admission filter:

```bash
for profile in no_total_cap_leakage structure_only leaky_smoke_test; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1/graphs.jsonl \
    --admission-registry-json generated/analog_harness/sample_admission_registry_20260820_v1/sample_admission_registry.json \
    --feature-profile "$profile" \
    --output-dir "generated/analog_harness/parasitic_modeling/graph_training_baseline_48admitted_20260820_v1/$profile"
done

python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_48admitted_20260820_v1 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_48admitted_20260820_v1
```

This keeps only `sample_admission_status=graph_training_admitted`.  The three
`graph_without_l0_match` samples are therefore excluded from the default
training matrix, while the original 51-graph dataset remains available for
forensics.  Do not silently re-include them unless they are backed by matching
L6 state evidence.

The current smoke output is:

```text
generated/analog_harness/sizing_candidate_replay_20260817_v1/prepared/
```

This does not run expensive layout/PEX by itself.  It makes the next physical
step deterministic: execute each command in `batch_replay_manifest.json`, then
parse resulting raw SPICE into the 14-graph source-verified dataset family.

### 10.1 Two-step replay proof

The first two SMCNR sizing probes were executed in two stages:

1. PEX-only replay with `--skip-sim`;
2. full replay without `--skip-sim` to prove L6.

Environment requirement:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module
```

PEX-only outputs:

```text
generated/analog_harness/sizing_candidate_replay_20260817_v1/pex_only_runs/smcnr_sizing_probe_0001_v2/
generated/analog_harness/sizing_candidate_replay_20260817_v1/pex_only_runs/smcnr_sizing_probe_0002_v1/
```

Full L6 outputs:

```text
generated/analog_harness/sizing_candidate_replay_20260817_v1/full_l6_runs/smcnr_sizing_probe_0001/
generated/analog_harness/sizing_candidate_replay_20260817_v1/full_l6_runs/smcnr_sizing_probe_0002/
```

Results:

| candidate | PEX-only closure | full closure | raw caps | total cap fF |
|---|---|---|---:|---:|
| `smcnr_sizing_probe_0001` | `L4_layout_verified_mos_only` | `L6_post_layout_pvt` | 33 | 764.450580 |
| `smcnr_sizing_probe_0002` | `L4_layout_verified_mos_only` | `L6_post_layout_pvt` | 32 | 764.491180 |

Graph artifacts:

```text
generated/analog_harness/parasitic_modeling/smcnr_sizing_probe_graphs_20260817_v1/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_16graphs_sizing_probe_v1/
generated/analog_harness/parasitic_modeling/profile_comparison_16graphs_sizing_probe_20260817_v1/
```

The 16-graph dataset is the first end-to-end multiple-sizing proof:

```text
sizing manifest -> source_state -> PCS replay -> L6 -> raw PEX SPICE -> graph dataset -> profile baseline
```

### 10.2 Eight-candidate SMCNR controlled sweep

After the two-probe smoke case, the same replay interface was used for an
eight-candidate SMCNR controlled sizing sweep.

Input manifest:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/smcnr_8_candidate_manifest.yaml
```

Environment:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module
```

Replay outputs:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/pex_only_runs/
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/full_l6_runs/
```

Observed closure:

```text
PEX-only replay: 8/8 L4_layout_verified_mos_only
full replay:     8/8 L6_post_layout_pvt
```

Raw-SPICE graph extraction:

```text
generated/analog_harness/smcnr_sizing_sweep_20260817_v1/graph_edges/
```

Merged graph-learning dataset:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_24graphs_smcnr_sweep_v1/
```

This dataset contains:

```text
graphs: 24
source-verified graphs: 24
L6 graphs: 24
nodes total: 342
capacitor edges total: 1951
```

Run the current profile comparison on this dataset with:

```bash
for profile in leaky_smoke_test no_total_cap_leakage structure_only; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_24graphs_smcnr_sweep_v1/graphs.jsonl \
    --feature-profile "$profile" \
    --output-dir "generated/analog_harness/parasitic_modeling/graph_training_baseline_24graphs_smcnr_sweep_20260817_v1/$profile"
done

python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_24graphs_smcnr_sweep_20260817_v1 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_24graphs_smcnr_sweep_20260817_v1
```

The expected profile comparison has 27 rows:

```text
3 profiles x 3 simple models x 3 parasitic targets
```

Research boundary:

- these eight rows are controlled local SMCNR sizing perturbations, not GRPO
  history;
- keep `no_total_cap_leakage` as the default research profile;
- use `structure_only` to test whether topology/count features alone carry
  signal;
- use `leaky_smoke_test` only as a pipeline regression check.

### 10.3 Eight-candidate SMCNR two-variable combo sweep

The next batch uses the same SMCNR family and environment, but perturbs pairs
of sizing knobs so the dataset has more local response diversity than
single-variable probes alone.

Input manifest:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/smcnr_8_combo_candidate_manifest.yaml
```

Replay outputs:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/pex_only_runs/
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/full_l6_runs/
```

Observed closure:

```text
PEX-only replay: 8/8 L4_layout_verified_mos_only
full replay:     8/8 L6_post_layout_pvt
```

Raw-SPICE graph extraction:

```text
generated/analog_harness/smcnr_sizing_sweep_combo_20260817_v1/graph_edges/
```

Merged graph-learning dataset:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/
```

This dataset contains:

```text
graphs: 32
source-verified graphs: 32
L6 graphs: 32
nodes total: 414
capacitor edges total: 2211
```

Run the profile comparison on this dataset with:

```bash
for profile in leaky_smoke_test no_total_cap_leakage structure_only; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/graphs.jsonl \
    --feature-profile "$profile" \
    --output-dir "generated/analog_harness/parasitic_modeling/graph_training_baseline_32graphs_smcnr_combo_20260817_v1/$profile"
done

python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root generated/analog_harness/parasitic_modeling/graph_training_baseline_32graphs_smcnr_combo_20260817_v1 \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_32graphs_smcnr_combo_20260817_v1
```

Current total-cap ridge MAE:

```text
leaky_smoke_test:     17.0866 fF
no_total_cap_leakage: 125.010 fF
structure_only:       205.984 fF
```

The combo rows are still controlled local SMCNR perturbations, not GRPO
history.  Treat the 32-graph set as the current reproducible graph-pipeline
baseline and local within-family modeling baseline.

### 10.4 Family-aware graph baseline evaluation

Use family-aware evaluation after producing a graph dataset.  This prevents
SMCNR-heavy controlled variants from being hidden inside a single random or
leave-one-out score.

Run the default non-leaky profile:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id smcnr_se_2st_amp \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/no_total_cap_leakage
```

Run the topology-only ablation:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/graphs.jsonl \
  --feature-profile structure_only \
  --within-design-id smcnr_se_2st_amp \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/structure_only
```

Output files per profile:

```text
metrics.json
summary.csv
predictions.csv
report.md
```

The evaluator reports two protocols:

| protocol | interpretation |
|---|---|
| `within_family_even_odd` | local SMCNR interpolation; current `smcnr_sizing*` rows only |
| `leave_family_out` | cross-family transfer; each `design_id` held out once |

Current conclusion:

```text
within-SMCNR local modeling: sub-fF total-cap MAE is achievable
leave-family-out transfer: hundreds-to-thousands fF total-cap MAE remains
```

This means the graph pipeline can already measure local sizing-response, but
the dataset is not yet sufficient for broad cross-circuit generalization.

### 10.5 Non-SMCNR controlled sizing variants

After the SMCNR sweeps, expand stable non-SMCNR circuits by reusing their
official reproduction source states instead of regenerating source states from
publication configs alone.  This preserves the same source-state semantics and
waivers that already reached L6.

Fan SMC reference command:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module

ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/fan_smc_reproduction_probe_20260817_v1/fan_smc \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/fan_smc_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/fan_smc_pin_3_cand_0006.source_state.json \
  --no-knowledge-archive
```

The accepted Fan sweep artifacts are:

```text
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/candidate_manifest.json
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/source_states/
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/full_l6_runs/full_l6_batch_summary.json
generated/analog_harness/fan_smc_reproduction_sweep_20260817_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_36graphs_fan_sweep_v1/
```

Fan results:

```text
baseline + 3 controlled variants
L6_post_layout_pvt: 4/4
raw-SPICE graph parse: 4/4
36-graph merged dataset: 36 graphs, 486 nodes, 2677 capacitor edges
```

When evaluating a non-SMCNR within-family split, restrict the split to the
controlled sweep source family:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_36graphs_fan_sweep_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id fan_smc_pin_3 \
  --within-source-family-prefix fan_smc_reproduction_sweep \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_36graphs_fan_sweep_20260817_v1/no_total_cap_leakage
```

Current Fan-aware total-cap MAE:

```text
within Fan, no_total_cap_leakage, nearest-neighbor: 0.02906 fF
within Fan, no_total_cap_leakage, ridge:            0.400516 fF
leave-family-out, no_total_cap_leakage, ridge:      1046.66 fF
```

Interpretation: the Fan sweep starts to reduce SMCNR-only imbalance and proves
the graph pipeline can consume non-SMCNR controlled variants.  It does not yet
solve cross-family generalization; repeat the same official-reproduction
workflow for additional stable families before training a serious predictive
model.

Leung NMCF was expanded with the same method:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module

ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/leung_nmcf_reproduction_probe_20260818_v1/leung_nmcf \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm23:xm17,xm22:xm18,xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/leung_nmcf_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/leung_nmcf_pin_3_cand_0001.source_state.json \
  --no-knowledge-archive
```

The accepted Leung sweep artifacts are:

```text
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/full_l6_runs/full_l6_batch_summary.json
generated/analog_harness/leung_nmcf_reproduction_sweep_20260818_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_40graphs_fan_leung_sweep_v1/
```

Leung results:

```text
baseline + 3 controlled variants
L6_post_layout_pvt: 4/4
raw-SPICE graph parse: 4/4
40-graph merged dataset: 40 graphs, 558 nodes, 3138 capacitor edges
```

Run Leung-aware local evaluation with:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_40graphs_fan_leung_sweep_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id leung_nmcf_pin_3 \
  --within-source-family-prefix leung_nmcf_reproduction_sweep \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_40graphs_fan_leung_sweep_20260818_v1/leung/no_total_cap_leakage
```

Current Leung-aware total-cap MAE:

```text
within Leung, no_total_cap_leakage, nearest-neighbor: 0.01281 fF
within Leung, no_total_cap_leakage, ridge:            0.505604 fF
leave-family-out, no_total_cap_leakage, ridge:        948.908 fF
```

Interpretation: Fan and Leung now both have minimal non-SMCNR controlled
families, but the dataset is still too small for strong cross-family
generalization claims.  Next preferred stable-family expansion target: Alfio or
Sau, if an official L6 reproduction source state is available.

Sau CFCC can be expanded from its Stage3 L6 state after a fresh isolated probe:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module

ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/sau_cfcc_reproduction_probe_20260818_v1/sau_cfcc \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/sau_cfcc_pin_3.yaml \
  --source-state generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3/cand_0006/state.json \
  --no-knowledge-archive
```

Accepted Sau sweep artifacts:

```text
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/full_l6_runs/full_l6_batch_summary.json
generated/analog_harness/sau_cfcc_reproduction_sweep_20260818_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_44graphs_fan_leung_sau_sweep_v1/
```

Sau results:

```text
baseline + 3 successful controlled variants included
failed variant excluded: sau_repro_sweep_0003_load2_nmos_w_pstep stopped at L2_pre_layout_pvt
L6_post_layout_pvt included rows: 4/4
raw-SPICE graph parse included rows: 4/4
44-graph merged dataset: 44 graphs, 630 nodes, 3534 capacitor edges
```

Run Sau-aware local evaluation with:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260818_44graphs_fan_leung_sau_sweep_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id sau_cfcc_pin_3 \
  --within-source-family-prefix sau_cfcc_reproduction_sweep \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_44graphs_fan_leung_sau_sweep_20260818_v1/sau/no_total_cap_leakage
```

Current Sau-aware total-cap MAE:

```text
within Sau, no_total_cap_leakage, nearest-neighbor: 0.00000 fF
within Sau, no_total_cap_leakage, ridge:            0.002524 fF
leave-family-out, no_total_cap_leakage, ridge:      883.582 fF
```

Important modeling note: Sau `capacitor_0` perturbations did not change the
MOS-only raw PEX capacitor graph.  This is expected when the changed knob is
represented through the hybrid passive overlay rather than Magic-extracted
MOS-only geometry.  Prefer MOS-device geometry knobs for raw-PEX graph-growth
experiments; keep passive-overlay-only knobs as simulation/performance metadata,
not as strong graph-structure labels.

Alfio RAFFC has now been expanded with MOS-device geometry perturbations after
a fresh isolated Stage3-source-state reproduction probe:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module

ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/alfio_raffc_reproduction_probe_20260818_v2/alfio_raffc \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/alfio_raffc_pin_3.yaml \
  --source-state generated/analog_harness/stage3_amplifier_coverage_v1/a/alfio_raffc_pin_3/cand_0001/state.json \
  --no-knowledge-archive
```

Accepted Alfio artifacts:

```text
generated/analog_harness/alfio_raffc_reproduction_probe_20260818_v2/alfio_raffc/
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/candidate_manifest.json
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/source_states/
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/full_l6_runs/full_l6_batch_summary.json
generated/analog_harness/alfio_raffc_reproduction_sweep_20260818_v1/graph_edges/
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_48graphs_fan_leung_sau_alfio_sweep_v1/
```

Alfio results:

```text
baseline + 3 controlled MOS-width variants included
L6_post_layout_pvt included rows: 4/4
raw-SPICE graph parse included rows: 4/4
48-graph merged dataset: 48 graphs, 702 nodes, 4048 capacitor edges
```

Run Alfio-aware local evaluation with:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_48graphs_fan_leung_sau_alfio_sweep_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id alfio_raffc_pin_3 \
  --within-source-family-prefix alfio_raffc_reproduction_sweep \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_48graphs_fan_leung_sau_alfio_sweep_20260819_v1/alfio/no_total_cap_leakage
```

Current Alfio-aware total-cap MAE:

```text
within Alfio, no_total_cap_leakage, nearest-neighbor: 2.11170 fF
within Alfio, no_total_cap_leakage, ridge:            2.07256 fF
leave-family-out, no_total_cap_leakage, ridge:        797.459 fF
```

Use the 48-graph dataset as the current graph-pipeline smoke baseline.  For
additional data growth, prefer MOS-device geometry perturbations or real GRPO
sizing exports; avoid treating hybrid-passive-only knob changes as strong
MOS-only raw-PEX graph labels.

Alfio effective sweep v2 extends the Alfio controlled family with a stronger
`gmb_nmos_w` / `load2_nmos_w` grid.  It intentionally admits only L6 rows to
the graph dataset:

```text
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/candidate_manifest.json
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/full_l6_runs/full_l6_batch_summary.json
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/graph_edges/
generated/analog_harness/alfio_raffc_effective_sweep_v2_20260819_v1/sweep_summary.md
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1/
```

Effective-v2 results:

```text
L6 included rows: 3/6
excluded rows: 3/6, all stop at layout_verification after pre-layout PVT
51-graph merged dataset: 51 graphs, 756 nodes, 4433 capacitor edges
```

Run the combined Alfio controlled-family evaluation with both Alfio prefixes:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id alfio_raffc_pin_3 \
  --within-source-family-prefix alfio_raffc_reproduction_sweep \
  --within-source-family-prefix alfio_raffc_effective_sweep_v2 \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_51graphs_alfio_effective_v2_20260819_v1/alfio_controlled_all/no_total_cap_leakage
```

Current combined Alfio total-cap MAE:

```text
within Alfio controlled-all, no_total_cap_leakage, nearest-neighbor: 2.35700 fF
within Alfio controlled-all, no_total_cap_leakage, ridge:            1.95783 fF
```

The v2 result is a useful pre-GRPO lesson: not every legal sizing is physically
admissible.  Real GRPO exports should be consumed through the same L6 gate
before graph-training admission.

## GRPO export admission gate smoke

Use this path to reproduce the first local GRPO-to-PCS admission attempt:

```bash
conda run -n analoggym python tools/analog_harness/analoggym_grpo_candidate_export.py \
  --repo /home/qlf/IOT/references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf \
  --circuit amp_dfcfc2 \
  --output-dir generated/analog_harness/grpo_candidate_export_20260819_v1 \
  --seed 42 \
  --designs 8 \
  --update-policy

python3 -m tools.analog_harness.analoggym_grpo_manifest \
  --grpo-jsonl generated/analog_harness/grpo_candidate_export_20260819_v1/grpo_sizing_candidates.jsonl \
  --config generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/leung_dfcfc2_pin_3.yaml \
  --output generated/analog_harness/grpo_admission_20260819_v1/grpo_sizing_manifest.yaml \
  --bundle-output-dir generated/analog_harness/grpo_admission_20260819_v1 \
  --family-id leung_dfcfc2_pin_3__grpo_export_20260819_v1

python3 -m tools.analog_harness.grpo_admission_audit \
  --admission-dir generated/analog_harness/grpo_admission_20260819_v1 \
  --output-dir generated/analog_harness/grpo_admission_20260819_v1
```

Expected 2026-08-19 result:

```text
records=8
l0_invalid=8
pending_replay=0
admitted_graph_samples=0
```

Do not run `promote-source-candidate` for this batch unless a later,
evidence-backed contract reconciliation produces a non-empty
`replayable_sizing_manifest.yaml`.  The current blocker is that GRPO
`M_M12` maps to PCS `mosfet_12_1_m_gmf2_pmos` values above the current
`leung_dfcfc2_pin_3` config max.  Clipping those values or silently widening
the config would change the experiment and is not part of the admission gate.

When the GRPO/PCS contract is reconciled and replayable rows exist, the next
artifact for each row should first be an L0 source state.  That state is then
promoted through the existing PCS sequence; only rows that subsequently reach
`L6_post_layout_pvt` with raw PEX are eligible for graph-training admission.
