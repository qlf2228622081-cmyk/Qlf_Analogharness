# Parasitic baseline dataset

- Schema: `parasitic_baseline_dataset.v1`
- Records: `14`
- Boundary: `mos_only_projection + hybrid_passive_overlay`

| Design | Family | Candidate | PEX | Flow | Performance label |
| --- | --- | --- | ---: | --- | --- |
| smcnr_se_2st_amp | stage2_fixed_gds | cand_0001 | 34 / 432.739 fF | DRC 0, LVS yes | trusted |
| fan_smc_pin_3 | stage2_fixed_gds | cand_0008 | 115 / 520.847 fF | DRC 0, LVS yes | performance_evaluated (missing_or_legacy_bias_overlay) |
| leung_nmcf_pin_3 | stage2_fixed_gds | cand_0002 | 115 / 232.137 fF | DRC 0, LVS yes | performance_evaluated (missing_or_legacy_bias_overlay) |
| alfio_raffc_pin_3 | stage3_fresh | cand_0001 | 130 / 99.3231 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| hoilee_affc_pin_3 | stage3_fresh | cand_0001 | 156 / 272.485 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| leung_dfcfc1_pin_3 | stage3_fresh | cand_0001 | 142 / 1351.17 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| leung_dfcfc2_pin_3 | stage3_fresh | cand_0001 | 106 / 513.117 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| leung_nmcnr_pin_3 | stage3_fresh | cand_0001 | 118 / 274.778 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| peng_acbc_pin_3 | stage3_fresh | cand_0001 | 127 / 251.969 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| qu2017_azc_pin_3 | stage3_fresh | cand_0001 | 124 / 162.418 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| ramos_pfc_pin_3 | stage3_fresh | cand_0001 | 114 / 1758.08 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| sau_cfcc_pin_3 | stage3_fresh | cand_0001 | 99 / 227.913 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| tan_clia_pin_3 | stage3_fresh | cand_0001 | 130 / 134.281 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |
| yan_az_pin_3 | stage3_fresh | cand_0001 | 114 / 135.36 fF | DRC 0, LVS yes | observation_only (missing_required_local_artifacts, performance_feasible_null, stage3_observation_only) |

## Notes

- This dataset is built from committed state and compact evidence; it does not rerun layout, extraction, or simulation.
- Connectivity LVS is not property-level LVS or native-passive full-GDS signoff.
- performance_label_validity must be checked before using pre/post metrics as training labels.
