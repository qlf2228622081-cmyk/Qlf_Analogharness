# GRPO Batch v5 Step-1 Admission and 66-Graph Dataset v6

## Result

The fresh `leung_dfcfc2_pin_3__grpo_step1_recommended_batch_v5` export contains
four distinct L0-replayable candidates. Under the runner-owned, clean-terminal
environment contract, two reached `L6_post_layout_pvt` with raw extracted SPICE
and were appended to the graph dataset. The other two failed at
`magical_place_route` and are retained as physical-closure failure labels only.

| candidate | M12.M | terminal admission | graph decision | capacitor edges | total capacitance |
|---|---:|---|---|---:|---:|
| `grpo_leung_dfcfc2_0000` | 363 | L6 + raw PEX | admitted | 134 | 3999.37427 fF |
| `grpo_leung_dfcfc2_0001` | 178 | L6 + raw PEX | admitted | 127 | 3169.88448 fF |
| `grpo_leung_dfcfc2_0002` | 127 | `magical_place_route` | excluded | — | — |
| `grpo_leung_dfcfc2_0003` | 500 | `magical_place_route` | excluded | — | — |

There were no timeout/hang outcomes in this batch. `performance_feasible` is
not used as an admission criterion here: these are MOS-only physical-closure
and raw-PEX graph samples, not a claim that either sizing meets a complete
post-layout performance specification.

## Environment evidence

The runner now sources its own environment contract before it creates a child
process. This makes an invocation from a clean terminal reproduce the same
required inputs instead of relying on variables exported in an earlier Codex or
interactive shell:

- environment script: `../../scripts/env/magical_sky130_env.sh`;
- Magic wrapper: `8.3.637`;
- frozen PEX image: `local/pcs-magic:8.3.637-v1`;
- checked inputs and resolved values:
  `grpo_batch_v5_step1_recommended_l1_l6_admission_20260823_envfix_v3/environment_preflight.json`.

The earlier run with an unresolved `ANALOG_BENCH_ROOT` never initialized the
Harness. It is not a MAGICAL failure experiment and is excluded from all
admission counts.

## Dataset v6

Base input:

```text
generated/analog_harness/parasitic_modeling/
  graph_learning_samples_20260822_64graphs_grpo_batch_v4_dataset_v5/graphs.jsonl
```

Output:

```text
generated/analog_harness/parasitic_modeling/
  graph_learning_samples_20260823_66graphs_grpo_step1_recommended_batch_v5_dataset_v6/
```

The output summary is 64 base graphs + 2 admitted Batch-v5 graphs = 66 graphs,
with 1,044 nodes and 6,332 capacitor edges. The two added graph IDs include a
new `source_family`, so candidate names such as `grpo_leung_dfcfc2_0000` cannot
collide with older admission batches.

## Evaluation

Only non-leaking profiles were rerun:

- default research profile: `no_total_cap_leakage`;
- topology-only ablation: `structure_only`.

Outputs:

```text
generated/analog_harness/parasitic_modeling/baseline_eval_20260823_dataset_v6/
generated/analog_harness/parasitic_modeling/profile_comparison_20260823_dataset_v6/
generated/analog_harness/parasitic_modeling/family_aware_eval_20260823_dataset_v6/
```

The default-profile ridge baseline has total-cap MAE `95.4242 fF` on its
66-sample evaluation. The structure-only ridge baseline has `715.094 fF`.
This gap says the present hand-engineered non-total-cap features carry useful
capacitance information; it does not establish a deployable learned parasitic
predictor. Leave-family-out remains the appropriate measure of cross-circuit
transfer, and it is still data-limited because many families have one sample.

## Reproduction commands

```bash
cd /home/qlf/IOT/references/pcs-harness-align-origin-main-20260815
PYTHONPATH=. python3 -m tools.analog_harness.grpo_parasitic_graph_extension \
  --base-graphs-jsonl generated/analog_harness/parasitic_modeling/graph_learning_samples_20260822_64graphs_grpo_batch_v4_dataset_v5/graphs.jsonl \
  --admission-summary-json generated/analog_harness/grpo_batch_v5_step1_recommended_l1_l6_admission_20260823_envfix_v3/admission_summary.json \
  --source-state-dir generated/analog_harness/grpo_batch_v5_step1_recommended_l0_dry_run_20260823/l0_replay_preparation/source_states \
  --output-dir generated/analog_harness/parasitic_modeling/graph_learning_samples_20260823_66graphs_grpo_step1_recommended_batch_v5_dataset_v6 \
  --design-id leung_dfcfc2_pin_3 \
  --source-family leung_dfcfc2_pin_3__grpo_step1_recommended_batch_v5
```

Then run `parasitic_graph_training_baseline` and
`parasitic_family_aware_evaluation` with `--feature-profile
no_total_cap_leakage` and `structure_only`, pointing them at the output
`graphs.jsonl`.
