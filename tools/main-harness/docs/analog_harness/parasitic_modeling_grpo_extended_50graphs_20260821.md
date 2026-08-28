# 50-graph GRPO-extended parasitic dataset v1

Date: 2026-08-21

## Purpose

This release turns the formally admitted AnalogGym-aligned GRPO replay results into a graph-learning dataset extension.

The important boundary is intentional:

```text
GRPO sizing export
-> AnalogGym-aligned PCS action-space contract
-> L0 ingest contract
-> existing L1--L6 physical replay evidence
-> raw *_extracted.raw.spice direct capacitor parsing
-> graph-training-admitted sample
```

Only candidates that passed the formal raw-PEX graph admission gate are appended. Failed or incomplete GRPO candidates remain in the admission audit as negative/closure evidence, but are not used as graph-training samples.

## Inputs

- Base graph dataset:
  `generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_48graphs_fan_leung_sau_alfio_sweep_v1/graphs.jsonl`
- Formal GRPO admission audit:
  `generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/admission_summary.json`
- L0 source states:
  `generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/l0_replay_preparation/source_states/`

## Outputs

- 50-graph dataset:
  `generated/analog_harness/parasitic_modeling/graph_learning_samples_20260821_50graphs_grpo_extended_v1/`
- Baseline/profile runs:
  `generated/analog_harness/parasitic_modeling/graph_training_baseline_50graphs_grpo_extended_20260821_v1/`
- Profile comparison:
  `generated/analog_harness/parasitic_modeling/profile_comparison_50graphs_grpo_extended_20260821_v1/`
- Family-aware evaluation:
  `generated/analog_harness/parasitic_modeling/family_aware_eval_50graphs_grpo_extended_20260821_v1/`

## Dataset counts

| item | count |
|---|---:|
| Base graph-training-admitted graphs | 48 |
| Added GRPO raw-PEX graphs | 2 |
| Final graphs | 50 |
| Final nodes | 740 |
| Final edges | 4330 |
| GRPO records skipped as non-admitted | 6 |

## Added GRPO graph samples

| candidate | M12.M | nodes | capacitor edges | total cap fF | raw PEX SHA256 |
|---|---:|---:|---:|---:|---|
| `grpo_leung_dfcfc2_0001` | 227 | 19 | 131 | 1557.8 | `12aa25a1d5fef2ae9eb1d1dcfe8371fa52df5c56401e0b044e65e46c00d17441` |
| `grpo_leung_dfcfc2_0006` | 421 | 19 | 151 | 5698.66 | `47f7997cf2c869921f78031e56c15b4a468fd3de8af2c2e6095c03c63e8b4f58` |

The remaining 6 GRPO records are not appended: 5 are MAGICAL place-route failures and 1 is a connectivity LVS failure in the formal admission evidence.

## Profile-comparison result

The default research profile remains `no_total_cap_leakage`; it removes direct total-cap leakage while preserving edge/node aggregate features. `structure_only` removes all capacitance-value features and keeps only graph structure/count markers. `leaky_smoke_test` is only a pipeline sanity check.

| profile | model | target | MAE | max abs error |
|---|---|---|---:|---:|
| `no_total_cap_leakage` | ridge | total cap fF | 117.329 | 1648.87 |
| `no_total_cap_leakage` | ridge | cap count | 1.05471 | 11.2451 |
| `structure_only` | ridge | total cap fF | 399.463 | 5134.12 |
| `structure_only` | ridge | cap count | 0.788947 | 4.53047 |
| `leaky_smoke_test` | ridge | total cap fF | 22.8899 | 288.098 |

Interpretation:

- The two admitted GRPO samples are useful stress points: their total capacitance is much larger than the earlier local controlled variants.
- The gap between `no_total_cap_leakage` and `structure_only` shows that capacitance distribution features still carry important signal beyond topology alone.
- The low `leaky_smoke_test` total-cap error is expected and should not be reported as a research result because it includes direct leakage features.

## Family-aware evaluation

`within_family_even_odd` is currently dominated by SMCNR local controlled variants; it measures local interpolation. `leave_family_out` is intentionally harsh because many families still have only one graph.

| profile | protocol | model | target | samples | MAE |
|---|---|---|---|---:|---:|
| `no_total_cap_leakage` | within SMCNR | ridge | total cap fF | 9 | 0.465582 |
| `no_total_cap_leakage` | leave-family-out | ridge | total cap fF | 50 | 705.288 |
| `structure_only` | within SMCNR | ridge | total cap fF | 9 | 0.562414 |
| `structure_only` | leave-family-out | ridge | total cap fF | 50 | 2933.07 |

Interpretation:

- Local within-family interpolation remains much easier than cross-family generalization.
- The GRPO extension exposes a distribution shift inside `leung_dfcfc2_pin_3`: the added candidates are not just small perturbations around the earlier hand/controlled baselines.
- Cross-family claims are still premature until more non-SMCNR families have multiple admitted sizing variants.

## Reproduction commands

Generate the 50-graph dataset:

```bash
python3 -m tools.analog_harness.grpo_parasitic_graph_extension \
  --base-graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260819_48graphs_fan_leung_sau_alfio_sweep_v1/graphs.jsonl \
  --admission-summary-json generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/admission_summary.json \
  --source-state-dir generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/l0_replay_preparation/source_states \
  --output-dir generated/analog_harness/parasitic_modeling/graph_learning_samples_20260821_50graphs_grpo_extended_v1
```

Run profile comparison:

```bash
GRAPHS=generated/analog_harness/parasitic_modeling/graph_learning_samples_20260821_50graphs_grpo_extended_v1/graphs.jsonl
ROOT=generated/analog_harness/parasitic_modeling/graph_training_baseline_50graphs_grpo_extended_20260821_v1

for profile in no_total_cap_leakage structure_only leaky_smoke_test; do
  python3 -m tools.analog_harness.parasitic_graph_training_baseline \
    --graphs-jsonl "$GRAPHS" \
    --feature-profile "$profile" \
    --output-dir "$ROOT/$profile"
done

python3 -m tools.analog_harness.parasitic_profile_comparison \
  --profile-root "$ROOT" \
  --output-dir generated/analog_harness/parasitic_modeling/profile_comparison_50graphs_grpo_extended_20260821_v1
```

Run family-aware evaluation:

```bash
for profile in no_total_cap_leakage structure_only; do
  python3 -m tools.analog_harness.parasitic_family_aware_evaluation \
    --graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260821_50graphs_grpo_extended_v1/graphs.jsonl \
    --feature-profile "$profile" \
    --output-dir generated/analog_harness/parasitic_modeling/family_aware_eval_50graphs_grpo_extended_20260821_v1/"$profile"
done
```

## Boundaries

- This step does not rerun MAGICAL, DRC, LVS, PEX, or simulation.
- This step does not tune GRPO, widen action spaces, or hand-edit failed candidates.
- The dataset remains MOS-only / current PCS-harness extraction-scope aligned.
- Failed GRPO closure records are retained for admission analysis, not mixed into graph training labels.
- `output_node_cap_ff` for the newly appended GRPO graphs is not a strong label unless a design-specific output-node extraction rule is later added for this family.

## Next

1. Add more formally admitted GRPO candidates through the same L0/L6/raw-PEX admission gate.
2. Prefer families with at least 3--5 admitted variants so leave-family-out evaluation becomes less single-sample dominated.
3. Keep `no_total_cap_leakage` as the default research profile; use `leaky_smoke_test` only to check that the training pipeline is wired correctly.
