# Stage3 capacitor graph-learning samples

- schema_version: `parasitic_graph_learning_samples.v1`
- graphs: 11
- nodes: 207
- edges_all: 1360
- edges_positive: 1196
- zero_edges: 164
- raw_spice_available: 0

Each graph stores capacitor edges once as undirected `edge_index` pairs with aligned `edge_attr`.

## Manifest

| graph_id | nodes | edges | total cap fF | performance label |
|---|---:|---:|---:|---|
| alfio_raffc_pin_3:cand_0001 | 18 | 130 | 99.323080 | observation_only |
| hoilee_affc_pin_3:cand_0001 | 21 | 156 | 272.484690 | observation_only |
| leung_dfcfc1_pin_3:cand_0001 | 19 | 142 | 1351.171550 | observation_only |
| leung_dfcfc2_pin_3:cand_0001 | 19 | 106 | 513.117190 | observation_only |
| leung_nmcnr_pin_3:cand_0001 | 18 | 118 | 274.778410 | observation_only |
| peng_acbc_pin_3:cand_0001 | 19 | 127 | 251.969470 | observation_only |
| qu2017_azc_pin_3:cand_0001 | 21 | 124 | 162.417580 | observation_only |
| ramos_pfc_pin_3:cand_0001 | 18 | 114 | 1758.084400 | observation_only |
| sau_cfcc_pin_3:cand_0001 | 18 | 99 | 227.912730 | observation_only |
| tan_clia_pin_3:cand_0001 | 18 | 130 | 134.280590 | observation_only |
| yan_az_pin_3:cand_0001 | 18 | 114 | 135.359900 | observation_only |

Boundary: graph-learning samples are extracted from Markdown evidence and retain raw-spice verification flags.
