# Dataset quality audit — baseline_dataset_20260815_v1

## Summary

- Records: `14` (`3` stage2 fixed-GDS, `11` stage3 fresh).
- Physical-flow labels: `14/14` are L6 with DRC 0, connectivity LVS yes, and nonempty PEX.
- PEX labels: `14/14` have cap count, total capacitance, per-node distribution, largest-cap table, and output-node estimate.
- Strong performance labels: `1/14` are currently trusted for performance-supervised training.
- Boundary: `mos_only_projection + hybrid_passive_overlay`; not native-passive full-GDS LVS/signoff.

## PEX label ranges

| Field | Min | Median | Mean | Max |
| --- | ---: | ---: | ---: | ---: |
| cap_count | 34 | 116 | 116 | 156 |
| total_cap_ff | 99.3231 | 262.227 | 454.758 | 1758.08 |
| output_node_cap_ff | 0.80601 | 2.97743 | 36.0908 | 173.143 |

## Per-record quality table

| Design | Family | Sizing dims | PEX caps | Total fF | Output fF | Flow | Perf label | Main validity reasons | Missing local artifacts |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| smcnr_se_2st_amp | stage2_fixed_gds | 23 | 34 | 432.739 | 172.429 | L6 | trusted | — | — |
| fan_smc_pin_3 | stage2_fixed_gds | 23 | 115 | 520.847 | 11.9045 | L6 | performance_evaluated | missing_or_legacy_bias_overlay | — |
| leung_nmcf_pin_3 | stage2_fixed_gds | 24 | 115 | 232.137 | 2.08856 | L6 | performance_evaluated | missing_or_legacy_bias_overlay | — |
| alfio_raffc_pin_3 | stage3_fresh | 27 | 130 | 99.3231 | 0.80601 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| hoilee_affc_pin_3 | stage3_fresh | 33 | 156 | 272.485 | 2.15939 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| leung_dfcfc1_pin_3 | stage3_fresh | 30 | 142 | 1351.17 | 173.143 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| leung_dfcfc2_pin_3 | stage3_fresh | 27 | 106 | 513.117 | 5.7062 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| leung_nmcnr_pin_3 | stage3_fresh | 22 | 118 | 274.778 | 9.95174 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| peng_acbc_pin_3 | stage3_fresh | 33 | 127 | 251.969 | 2.68355 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| qu2017_azc_pin_3 | stage3_fresh | 38 | 124 | 162.418 | 1.67224 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| ramos_pfc_pin_3 | stage3_fresh | 24 | 114 | 1758.08 | 114.514 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| sau_cfcc_pin_3 | stage3_fresh | 29 | 99 | 227.913 | 2.41469 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| tan_clia_pin_3 | stage3_fresh | 28 | 130 | 134.281 | 3.27131 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |
| yan_az_pin_3 | stage3_fresh | 36 | 114 | 135.36 | 2.52636 | L6 | observation_only | missing_required_local_artifacts, performance_feasible_null, stage3_observation_only | candidate_netlist, layout_projection_report, raw_extracted_netlist |

## What is usable now

1. **PEX-structure modeling labels are usable for all 14 records.** The reliable targets are `cap_count`, `total_cap_ff`, `output_node_cap_ff`, per-node capacitance distribution, and largest-cap entries.
2. **Performance-degradation supervised labels are not broadly usable yet.** Only `smcnr_se_2st_amp` is currently marked trusted. Fan/Leung NMCF retain legacy/missing bias-overlay risk; all Stage3 records are observation-only with `performance_feasible=null`.
3. **Cross-circuit ML is possible only as a tiny baseline/sanity check.** There are 14 circuits but almost no repeated sizing samples per circuit, so any model should be reported as exploratory, not predictive.

## Main blockers before performance modeling

- Stage3 committed `state.json` files still reference `/home/to/...` absolute case/raw artifact paths; local compact evidence has summaries/logs but lacks candidate netlists, layout projection reports, and raw extracted netlists.
- Fan and Leung NMCF historical post-layout performance must be regenerated with corrected hybrid overlay before becoming trusted performance labels.
- There is only one sample per circuit family in this dataset. A parasitic model needs multiple controlled sizing candidates per circuit to separate topology effects from sizing effects.

## Recommended next data actions

1. Ask/obtain portable evidence packets for the 11 Stage3 fresh cases: candidate netlist, layout projection report, raw extracted PEX netlist, and rewritten relative artifact paths.
2. Rerun Fan/Leung NMCF post-layout nominal/PVT with corrected overlay, then update `performance_label_validity`.
3. When GRPO is available, replay multiple sizing candidates through the same MOS-only flow and append them as new records under the same schema.
4. For immediate modeling, start with a transparent baseline: `circuit_id + sizing summary -> cap_count / total_cap_ff / output_node_cap_ff`, with leave-one-circuit-out results reported as exploratory only.
