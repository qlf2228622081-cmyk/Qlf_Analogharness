# Stage3 raw PEX graph dataset

- schema_version: `stage3_raw_pex_graph.v1`
- source_type: `markdown_extracted_edge_table`
- source_commit: `18c06298da3431ae5a3287c86e20fe66c8c808cd`
- source_run: `stage3_full_regression_20260813_v1`
- designs: 11
- edges_all: 1360
- edges_positive: 1196
- edges_zero: 164
- raw_spice_available: false
- needs_raw_spice_verification: true

## Graph summaries

| design_id | nodes | C all | C positive | C zero | total cap fF | max cap fF |
|---|---:|---:|---:|---:|---:|---:|
| alfio_raffc_pin_3 | 18 | 130 | 111 | 19 | 99.323080 | 33.4134 |
| hoilee_affc_pin_3 | 21 | 156 | 131 | 25 | 272.484690 | 61.4521 |
| leung_dfcfc1_pin_3 | 19 | 142 | 121 | 21 | 1351.171550 | 272.18 |
| leung_dfcfc2_pin_3 | 19 | 106 | 101 | 5 | 513.117190 | 93.4841 |
| leung_nmcnr_pin_3 | 18 | 118 | 106 | 12 | 274.778410 | 69.7895 |
| peng_acbc_pin_3 | 19 | 127 | 112 | 15 | 251.969470 | 56.8312 |
| qu2017_azc_pin_3 | 21 | 124 | 101 | 23 | 162.417580 | 42.9369 |
| ramos_pfc_pin_3 | 18 | 114 | 101 | 13 | 1758.084400 | 293.36 |
| sau_cfcc_pin_3 | 18 | 99 | 92 | 7 | 227.912730 | 49.3664 |
| tan_clia_pin_3 | 18 | 130 | 116 | 14 | 134.280590 | 39.6033 |
| yan_az_pin_3 | 18 | 114 | 104 | 10 | 135.359900 | 53.2133 |

Boundary: this dataset is graph-level evidence parsed from the Markdown answer package. It is useful for capacitor-edge modeling, but not a substitute for owning the original raw `.spice` files.
