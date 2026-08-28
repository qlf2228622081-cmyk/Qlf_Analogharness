# Parasitic Dataset Quality and SMCNR Response Audit 2026-08-17

## Purpose

This audit executes the first two follow-up steps for the parasitic modeling
workstream:

1. verify the 32-graph dataset quality contract;
2. analyze the local SMCNR sizing-to-parasitic response.

The source dataset is:

```text
generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/
```

The dataset remains a MOS-only projection plus hybrid passive overlay dataset.
Performance feasibility is retained as metadata, not as a training validity
gate for parasitic targets.

## 1. Dataset quality audit

Dataset schema:

```text
parasitic_graph_learning_samples.v1.32_smcnr_combo_20260817
```

Global counts:

| item | value |
|---|---:|
| graphs | 32 |
| L6 graphs | 32 |
| raw-SPICE-source-verified graphs | 32 |
| total graph nodes | 414 |
| total capacitor edges | 2211 |

Family breakdown:

| source family | graphs | edges | nodes | verified | L6 |
|---|---:|---:|---:|---:|---:|
| `stage3_fresh` | 11 | 1360 | 207 | 11 | 11 |
| `stage2_fixed_gds` | 3 | 264 | 45 | 3 | 3 |
| `smcnr_sizing_probe_20260817` | 2 | 65 | 18 | 2 | 2 |
| `smcnr_sizing_sweep_20260817_v1` | 8 | 262 | 72 | 8 | 8 |
| `smcnr_sizing_sweep_combo_20260817_v1` | 8 | 260 | 72 | 8 | 8 |

Required fields were checked for every graph:

```text
sizing
closure_level == L6_post_layout_pvt
raw_spice_source_verified == true
targets.cap_count
targets.total_cap_ff
targets.output_node_cap_ff
nodes
edge_attr
```

Result:

```text
missing_required_fields: 0
```

Target ranges across all 32 graphs:

| target | min | max | mean |
|---|---:|---:|---:|
| `cap_count` | 32 | 156 | 69.09375 |
| `total_cap_ff` | 99.32308 | 1758.08440 | 628.92364 |
| `output_node_cap_ff` | 0.80601 | 645.79409 | 378.91524 |

Quality conclusion:

The 32-graph dataset is internally complete for current graph-learning
experiments.  It is valid for parasitic graph pipeline testing, aggregate
parasitic-target baselines, and local SMCNR response analysis.

Important boundary:

The dataset is not yet balanced across circuit families.  SMCNR now has many
controlled variants, while most other circuits remain one-candidate examples.
Therefore random-split model quality is not enough; follow-up modeling should
use within-family and leave-family-out evaluation.

## 2. SMCNR controlled-response subset

The controlled SMCNR response analysis uses the current regenerated-layout
baseline:

```text
smcnr_sweep_0000_baseline
```

Baseline parasitics:

| target | value |
|---|---:|
| `cap_count` | 33 |
| `total_cap_ff` | 764.45058 |
| `output_node_cap_ff` | 645.62162 |

The historical fixed-GDS SMCNR sample is intentionally excluded from the local
response curve because it uses a different fixed historical layout:

| candidate | cap_count | total_cap_ff | output_node_cap_ff |
|---|---:|---:|---:|
| `stage2_fixed_gds/cand_0001` | 34 | 432.73855 | 172.42900 |
| current regenerated baseline | 33 | 764.45058 | 645.62162 |

This fixed-GDS sample is useful for environment/layout provenance studies, but
not as a point on the same local sizing-response curve.

Controlled SMCNR subset ranges, using the current regenerated-layout sweep and
combo rows:

| target | min | max | mean |
|---|---:|---:|---:|
| `cap_count` | 32 | 33 | 32.625 |
| `total_cap_ff` | 763.42667 | 765.59308 | 764.37452 |
| `output_node_cap_ff` | 644.98095 | 645.79409 | 645.54227 |

## 3. Single-variable SMCNR response

All deltas are relative to `smcnr_sweep_0000_baseline`.

| candidate | variable | baseline | value | Δ cap_count | Δ total_cap_ff | Δ output_node_cap_ff | total-cap slope fF/unit |
|---|---|---:|---:|---:|---:|---:|---:|
| `smcnr_sweep_0001_diff_pair_w_m5pct` | `diff_pair_w` | 7.52 | 7.14 | 0 | -1.02391 | -0.07610 | 2.69450 |
| `smcnr_sweep_0002_diff_pair_w_p5pct` | `diff_pair_w` | 7.52 | 7.90 | 0 | 1.01498 | 0.07513 | 2.67100 |
| `smcnr_sweep_0003_load_nmos_w_mstep` | `load_nmos_w` | 1.50 | 1.40 | 0 | 0.02678 | -0.10639 | -0.26780 |
| `smcnr_sweep_0004_load_nmos_w_pstep` | `load_nmos_w` | 1.50 | 1.60 | -1 | 0.04378 | 0.09643 | 0.43780 |
| `smcnr_sweep_0005_second_stage_pmos_w_p5pct` | `second_stage_pmos_w` | 0.22 | 0.24 | 0 | 0.12751 | 0.07490 | 6.37550 |
| `smcnr_sweep_0006_second_stage_pmos_w_p10pct` | `second_stage_pmos_w` | 0.22 | 0.26 | 0 | 0.25275 | 0.15008 | 6.31875 |
| `smcnr_sweep_0007_second_stage_nmos_w_p5pct` | `second_stage_nmos_w` | 1.48 | 1.55 | -1 | -0.81236 | -0.64067 | -11.60514 |

Interpretation:

- `diff_pair_w` has a clean, almost symmetric total-cap response of about
  2.68 fF per unit width.
- `second_stage_pmos_w` has a smaller absolute perturbation range but a strong
  positive local slope of about 6.3 fF per unit width.
- `second_stage_nmos_w` is the strongest tested local knob for output-node cap
  in this sweep.  Increasing it to 1.55 reduces output-node cap by about
  0.641 fF and also changes `cap_count` from 33 to 32.
- `load_nmos_w` has weak total-cap response in this local window, but it
  affects output-node cap sign and can also change `cap_count`.

## 4. Two-variable additivity check

For each combo candidate, the expected delta is computed by adding the matching
single-variable deltas.  Residual means:

```text
residual = observed_combo_delta - sum(single_variable_deltas)
```

| candidate | changed values | total-cap residual fF | output-cap residual fF | cap-count residual |
|---|---:|---:|---:|---:|
| `smcnr_combo_0008_diff_m_load_m` | `{"diff_pair_w": 7.14, "load_nmos_w": 1.4}` | 0.00126 | 0.00000 | 0 |
| `smcnr_combo_0009_diff_m_load_p` | `{"diff_pair_w": 7.14, "load_nmos_w": 1.6}` | 0.00008 | -0.00010 | 0 |
| `smcnr_combo_0010_diff_p_load_m` | `{"diff_pair_w": 7.9, "load_nmos_w": 1.4}` | -0.00202 | -0.00011 | 0 |
| `smcnr_combo_0011_diff_p_load_p` | `{"diff_pair_w": 7.9, "load_nmos_w": 1.6}` | 0.00090 | 0.00091 | 0 |
| `smcnr_combo_0012_diff_p_pmos_p5` | `{"diff_pair_w": 7.9, "second_stage_pmos_w": 0.24}` | 0.00001 | 0.00001 | 0 |
| `smcnr_combo_0013_diff_m_pmos_p10` | `{"diff_pair_w": 7.14, "second_stage_pmos_w": 0.26}` | 0.00018 | -0.00001 | 0 |
| `smcnr_combo_0014_load_p_nmos_p5` | `{"load_nmos_w": 1.6, "second_stage_nmos_w": 1.55}` | -0.01171 | -0.01093 | 1 |
| `smcnr_combo_0015_pmos_p10_nmos_p5` | `{"second_stage_nmos_w": 1.55, "second_stage_pmos_w": 0.26}` | -0.00163 | -0.00015 | 0 |

Interpretation:

The SMCNR local response is nearly additive for the tested knobs.  Most
two-variable total-cap residuals are below 0.002 fF; the largest observed
total-cap residual is about 0.01171 fF for the `load_nmos_w` plus
`second_stage_nmos_w` combo.  That same combo also has a cap-count residual of
1 because each single-variable point independently dropped one capacitor edge,
but the combo did not drop two distinct edges.

This is a useful modeling signal: in this local SMCNR region, aggregate
parasitic magnitude is dominated by mostly separable sizing effects rather
than strong nonlinear interactions.

## 5. Node-level sensitivity

Across controlled SMCNR rows, the largest node incident-cap changes relative
to baseline are:

| node | max abs Δ incident cap fF | mean abs Δ incident cap fF |
|---|---:|---:|
| `vdda` | 1.15837 | 0.55453 |
| `gnda` | 1.07238 | 0.51039 |
| `outn` | 0.75651 | 0.17707 |
| `vout` | 0.46884 | 0.11882 |
| `ibias` | 0.42781 | 0.12883 |
| `outp` | 0.20206 | 0.05127 |
| `net53` | 0.06135 | 0.02911 |
| `vin` | 0.05254 | 0.02765 |
| `vip` | 0.05253 | 0.02799 |

Interpretation:

- Power nodes `vdda` and `gnda` absorb the largest incident-cap variation.
- Output-related nodes `outn` and `vout` are the next most sensitive group.
- Input nodes `vin` and `vip` barely move in this local sizing window.

This suggests that early graph features should distinguish power/output/input
node roles.  The existing `structure_only` and `no_total_cap_leakage` profiles
already keep node role indicators, which is appropriate.

## 6. Modeling implication

The current 32-graph dataset can support three immediate experiments:

1. local SMCNR aggregate regression;
2. local SMCNR node-incident-cap regression;
3. leave-family-out sanity checks to quantify how much the current model relies
   on SMCNR-heavy sampling.

Do not yet treat this as enough data for diffusion or broad GNN claims.  The
clean additivity signal is valuable, but it is local and family-heavy.

Recommended next task:

```text
Add a family-aware split/evaluation command for the existing graph baseline:
within-SMCNR split first, then leave-family-out split.
```

That would turn the current data from “pipeline can consume graphs” into “we
can measure local vs cross-family generalization separately.”

## 7. Family-aware baseline evaluation

Implemented family-aware evaluation entry point:

```bash
python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
  --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260817_32graphs_smcnr_combo_v1/graphs.jsonl \
  --feature-profile no_total_cap_leakage \
  --within-design-id smcnr_se_2st_amp \
  --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/no_total_cap_leakage
```

Outputs:

```text
generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/no_total_cap_leakage/
generated/analog_harness/parasitic_modeling/family_aware_eval_32graphs_smcnr_combo_20260817_v1/structure_only/
```

The command separates two protocols:

| protocol | meaning |
|---|---|
| `within_family_even_odd` | local interpolation inside current SMCNR sizing rows |
| `leave_family_out` | cross-family transfer by holding out each `design_id` |

The within-SMCNR protocol intentionally uses only `smcnr_sizing*` source-family
rows.  It excludes the historical fixed-GDS SMCNR row because that row answers
an environment/layout-provenance question, not the current regenerated-layout
local sizing-response question.

Current `no_total_cap_leakage` results:

| protocol | model | cap-count MAE | total-cap MAE fF | output-cap MAE fF |
|---|---|---:|---:|---:|
| `within_family_even_odd` | `nearest_neighbor` | 0.0000 | 0.581866 | 0.067189 |
| `within_family_even_odd` | `ridge_regression` | 0.017564 | 0.465582 | 0.078866 |
| `leave_family_out` | `nearest_neighbor` | 51.8750 | 669.773 | 312.158 |
| `leave_family_out` | `ridge_regression` | 6.44733 | 1189.50 | 230.172 |

Current `structure_only` results:

| protocol | model | cap-count MAE | total-cap MAE fF | output-cap MAE fF |
|---|---|---:|---:|---:|
| `within_family_even_odd` | `nearest_neighbor` | 0.0000 | 0.605914 | 0.201006 |
| `within_family_even_odd` | `ridge_regression` | 0.023460 | 0.562414 | 0.219283 |
| `leave_family_out` | `nearest_neighbor` | 42.0312 | 596.221 | 395.958 |
| `leave_family_out` | `ridge_regression` | 6.62879 | 646.697 | 313.021 |

Interpretation:

- Current SMCNR local interpolation is measurable and strong: total-cap errors
  are below 1 fF for nearest-neighbor/ridge under both non-leaky profiles.
- Cross-family transfer remains weak: leave-family-out total-cap errors are
  hundreds to more than one thousand fF, depending on profile and model.
- The gap is expected because 18 controlled sizing rows belong to SMCNR, while
  most other families still have only one graph.
- The next data-growth priority should therefore be controlled within-family
  variants for at least one or two non-SMCNR circuits, not a more complex model.

## 8. Verification commands

The audit was checked with:

```bash
python3 - <<'PY'
import csv, json
from pathlib import Path
root=Path('generated/analog_harness/parasitic_modeling')
dataset=root/'graph_learning_samples_20260817_32graphs_smcnr_combo_v1/graphs.json'
data=json.loads(dataset.read_text())
assert data['counts']['graphs'] == 32
assert data['counts']['source_verified_graphs'] == 32
assert data['counts']['l6_graphs'] == 32
assert len(data['graphs']) == 32
for graph in data['graphs']:
    assert graph.get('sizing')
    assert graph['metadata']['closure_level'] == 'L6_post_layout_pvt'
    assert graph['metadata']['raw_spice_source_verified'] is True
    assert 'cap_count' in graph['targets']
    assert 'total_cap_ff' in graph['targets']
    assert 'output_node_cap_ff' in graph['targets']
    assert graph['nodes']
    assert graph['edge_attr']
print('quality_contract_ok')
PY
```

Family-aware implementation and regression checks:

```bash
python3 -m unittest tools.analog_harness.tests.test_parasitic_family_aware_evaluation
python3 -m unittest tools.analog_harness.tests.test_parasitic_family_aware_evaluation tools.analog_harness.tests.test_parasitic_graph_training_baseline
```
