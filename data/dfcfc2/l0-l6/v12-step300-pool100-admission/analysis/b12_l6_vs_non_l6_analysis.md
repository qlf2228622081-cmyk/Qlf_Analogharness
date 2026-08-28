# B12 trained-step300 DFCFC2 admission and sizing analysis

## Containment in current trusted dataset

- B12 L6/raw-PEX records: 64.
- Current DFCFC2 trusted dataset samples: 95.
- Raw PEX SHA256 intersection: 64/64.
- Missing B12 L6 rows from current trusted dataset: 0.
- Decision: no dataset merge is needed because all B12 L6 rows are already present in the 95-sample trusted dataset.

## B12 admission outcome

- Total candidates: 100.
- `raw_pex_available_not_l6`: 31.
- `admitted_raw_pex_graph`: 64.
- `physical_closure_failed`: 4.
- `simulation_timeout_or_hang`: 1.

Closure levels:

- `L2_pre_layout_pvt`: 34.
- `L6_post_layout_pvt`: 64.
- `None`: 1.
- `L4_layout_verified_mos_only`: 1.

Failure stages:

- `post_layout_or_lvs_not_l6`: 31.
- `None`: 64.
- `magical_place_route`: 4.
- `simulation_timeout_or_hang`: 1.

## L6 parasitic target statistics

- `pex_cap_count`: median 127, range [107, 141], mean 126.953.
- `pex_total_cap_ff`: median 539.32, range [153.617, 1440.95], mean 597.438.
- `m12_m`: median 109.5, range [100, 289], mean 138.172.
- `m_c0`: median 1, range [1, 2], mean 1.10938.
- `m_c1`: median 1, range [1, 2], mean 1.01562.

## Sizing dimensions most different between B12 L6 and non-L6

| rank | parameter | L6 median/range | non-L6 median/range | median delta | mean ratio |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `mosfet_23_2_w_load2_nmos` | 0.5 / [0.5, 10] | 8.65 / [0.5, 10] | 8.15 | 1.37 |
| 2 | `mosfet_18_7_l_biascm_nmos` | 1.6 / [0.5, 5] | 5 / [0.5, 5] | 3.4 | 1.38 |
| 3 | `mosfet_25_1_l_gm3_nmos` | 4.05 / [0.5, 5] | 0.5 / [0.5, 5] | -3.55 | 0.776 |
| 4 | `mosfet_18_7_m_biascm_nmos` | 1 / [1, 10] | 3.5 / [1, 15] | 2.5 | 2.1 |
| 5 | `mosfet_10_1_l_gm4_pmos` | 2.35 / [0.5, 5] | 5 / [0.5, 5] | 2.65 | 1.25 |
| 6 | `mosfet_11_1_m_gm2_pmos` | 28.5 / [1, 50] | 50 / [1, 50] | 21.5 | 1.4 |
| 7 | `mosfet_11_1_w_gm2_pmos` | 5.65 / [0.5, 10] | 3.2 / [0.5, 10] | -2.45 | 0.874 |
| 8 | `mosfet_0_8_m_biascm_pmos` | 4 / [1, 50] | 11 / [1, 38] | 7 | 1.08 |
| 9 | `mosfet_12_1_l_gmf2_pmos` | 0.5 / [0.5, 1.3] | 0.6 / [0.5, 1.2] | 0.1 | 1.09 |
| 10 | `mosfet_8_2_w_gm1_pmos` | 7.95 / [0.5, 10] | 9.35 / [0.7, 10] | 1.4 | 1.13 |
| 11 | `mosfet_0_8_l_biascm_pmos` | 0.95 / [0.5, 5] | 0.6 / [0.5, 4.4] | -0.35 | 0.839 |
| 12 | `mosfet_12_1_w_gmf2_pmos` | 0.5 / [0.5, 7.4] | 0.5 / [0.5, 4] | 0 | 0.73 |
| 13 | `mosfet_23_2_m_load2_nmos` | 1 / [1, 7] | 1.5 / [1, 6] | 0.5 | 1.09 |
| 14 | `mosfet_25_1_w_gm3_nmos` | 0.7 / [0.5, 1.9] | 0.6 / [0.5, 1.7] | -0.1 | 0.998 |
| 15 | `mosfet_0_8_w_biascm_pmos` | 0.5 / [0.5, 7.6] | 0.8 / [0.5, 6.1] | 0.3 | 1.07 |
| 16 | `mosfet_12_1_m_gmf2_pmos` | 109.5 / [100, 289] | 103 / [100, 221] | -6.5 | 0.935 |
| 17 | `current_0_bias` | 1.01775 / [1, 2.62652] | 1 / [1, 2.16894] | -0.0177533 | 0.876 |
| 18 | `mosfet_8_2_l_gm1_pmos` | 0.5 / [0.5, 1.8] | 0.55 / [0.5, 1.6] | 0.05 | 0.95 |
| 19 | `mosfet_23_2_l_load2_nmos` | 1.25 / [0.5, 5] | 1.45 / [0.5, 5] | 0.2 | 1.06 |
| 20 | `mosfet_10_1_w_gm4_pmos` | 1 / [0.5, 6.1] | 0.85 / [0.5, 9.1] | -0.15 | 1.06 |

## Interpretation

- B12 is the right production reference pool: it is explicitly `trained_step300` and produced 64/100 trusted L6/raw-PEX records.
- The current 95-sample DFCFC2 trusted dataset already contains all 64 B12 L6 rows, so duplicating or merging again would contaminate counts.
- B12 non-L6 records are still valuable as negative physical-closure labels, but they should not enter the trusted parasitic regression target set.
- The comparison table identifies empirical sizing differences between B12 successes and non-L6 outcomes; these are analysis features, not admission guards unless explicitly authorized later.

## Artifacts

- `/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815/generated/analog_harness/grpo_batch_v12_trained_step300_pool100_l1_l6_admission_20260825_v1/analysis/b12_in_95_dataset_containment_audit.json`
- `/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815/generated/analog_harness/grpo_batch_v12_trained_step300_pool100_l1_l6_admission_20260825_v1/analysis/b12_l6_vs_non_l6_sizing_compare.csv`
- `/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815/generated/analog_harness/grpo_batch_v12_trained_step300_pool100_l1_l6_admission_20260825_v1/analysis/b12_record_status_sizing_targets.csv`
