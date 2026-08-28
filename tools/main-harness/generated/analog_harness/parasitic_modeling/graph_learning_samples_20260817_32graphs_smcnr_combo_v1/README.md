# 32-graph parasitic graph-learning dataset with SMCNR combo sweep

- schema_version: `parasitic_graph_learning_samples.v1.32_smcnr_combo_20260817`
- graphs: 32
- source_verified_graphs: 32
- l6_graphs: 32
- smcnr_combo_graphs: 8

## New SMCNR combo rows

| candidate | changed_values | caps | total_cap_ff | closure | performance_feasible |
|---|---:|---:|---:|---|---|
| smcnr_combo_0008_diff_m_load_m | `{"diff_pair_w": 7.14, "load_nmos_w": 1.4}` | 33 | 763.45471 | L6_post_layout_pvt | False |
| smcnr_combo_0009_diff_m_load_p | `{"diff_pair_w": 7.14, "load_nmos_w": 1.6}` | 32 | 763.47053 | L6_post_layout_pvt | False |
| smcnr_combo_0010_diff_p_load_m | `{"diff_pair_w": 7.9, "load_nmos_w": 1.4}` | 33 | 765.49032 | L6_post_layout_pvt | False |
| smcnr_combo_0011_diff_p_load_p | `{"diff_pair_w": 7.9, "load_nmos_w": 1.6}` | 32 | 765.51024 | L6_post_layout_pvt | False |
| smcnr_combo_0012_diff_p_pmos_p5 | `{"diff_pair_w": 7.9, "second_stage_pmos_w": 0.24}` | 33 | 765.59308 | L6_post_layout_pvt | False |
| smcnr_combo_0013_diff_m_pmos_p10 | `{"diff_pair_w": 7.14, "second_stage_pmos_w": 0.26}` | 33 | 763.67960 | L6_post_layout_pvt | False |
| smcnr_combo_0014_load_p_nmos_p5 | `{"load_nmos_w": 1.6, "second_stage_nmos_w": 1.55}` | 32 | 763.67029 | L6_post_layout_pvt | False |
| smcnr_combo_0015_pmos_p10_nmos_p5 | `{"second_stage_nmos_w": 1.55, "second_stage_pmos_w": 0.26}` | 32 | 763.88934 | L6_post_layout_pvt | False |

## Boundary

The new combo rows are controlled local SMCNR two-variable sizing perturbations. They are source-verified from regenerated raw SPICE and reached full L6 physical flow, but they are not GRPO history and not performance-feasible design claims.
