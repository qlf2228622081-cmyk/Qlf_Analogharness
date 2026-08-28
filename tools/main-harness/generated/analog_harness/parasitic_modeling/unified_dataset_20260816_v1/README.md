# Unified parasitic modeling dataset

- schema_version: `parasitic_modeling_dataset.v1`
- records: 14
- records_with_graph: 11
- summary_only_records: 3
- pex_summary_training_records: 14
- graph_training_records: 11
- performance_training_records: 1
- observation_only_records: 11

## Availability by record

| design_id | source | graph | performance label | graph edges |
|---|---|---|---|---:|
| smcnr_se_2st_amp | stage2_fixed_gds | unavailable | trusted | 0 |
| fan_smc_pin_3 | stage2_fixed_gds | unavailable | not_trusted | 0 |
| leung_nmcf_pin_3 | stage2_fixed_gds | unavailable | not_trusted | 0 |
| alfio_raffc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 130 |
| hoilee_affc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 156 |
| leung_dfcfc1_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 142 |
| leung_dfcfc2_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 106 |
| leung_nmcnr_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 118 |
| peng_acbc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 127 |
| qu2017_azc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 124 |
| ramos_pfc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 114 |
| sau_cfcc_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 99 |
| tan_clia_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 130 |
| yan_az_pin_3 | stage3_fresh | usable_with_markdown_provenance | observation_only | 114 |

Boundary: graph edges from Stage3 are parsed from a Markdown evidence export. They are appropriate for graph/data plumbing and preliminary modeling, but raw `.spice` files remain needed for source-of-truth audits.
