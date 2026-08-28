# Graph training baseline v1

- schema_version: `parasitic_graph_training_baseline.v1`
- protocol: `leave_one_out`
- feature_profile: `no_total_cap_leakage`
- sample_count: 11
- ridge_alpha: 1.0
- excluded_features: 5

## Metrics

| model | target | MAE | max abs error |
|---|---|---:|---:|
| mean_baseline | cap_count | 13.4364 | 35.6 |
| mean_baseline | total_cap_ff | 441.88 | 1415.8 |
| mean_baseline | output_node_cap_ff | 45.9369 | 158.572 |
| nearest_neighbor | cap_count | 9.36364 | 32 |
| nearest_neighbor | total_cap_ff | 249.326 | 1099.2 |
| nearest_neighbor | output_node_cap_ff | 23.4126 | 170.459 |
| ridge_regression | cap_count | 0.791795 | 4.06783 |
| ridge_regression | total_cap_ff | 33.9398 | 83.0038 |
| ridge_regression | output_node_cap_ff | 30.3568 | 103.337 |

## Warnings

- Only 11 graph samples are available; metrics are smoke-test diagnostics.
- Direct full-graph capacitance sum features are excluded; this profile is the preferred non-leaky smoke check for total_cap_ff.
- Ridge regression is implemented without external dependencies for reproducible plumbing checks.
- Performance labels are excluded because Stage3 performance remains observation-only.
