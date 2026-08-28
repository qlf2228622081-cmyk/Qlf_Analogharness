# Graph training baseline v1

- schema_version: `parasitic_graph_training_baseline.v1`
- protocol: `leave_one_out`
- feature_profile: `structure_only`
- sample_count: 11
- ridge_alpha: 1.0
- excluded_features: 8

## Metrics

| model | target | MAE | max abs error |
|---|---|---:|---:|
| mean_baseline | cap_count | 13.4364 | 35.6 |
| mean_baseline | total_cap_ff | 441.88 | 1415.8 |
| mean_baseline | output_node_cap_ff | 45.9369 | 158.572 |
| nearest_neighbor | cap_count | 5.18182 | 15 |
| nearest_neighbor | total_cap_ff | 447.91 | 1622.72 |
| nearest_neighbor | output_node_cap_ff | 43.7631 | 170.984 |
| ridge_regression | cap_count | 0.708187 | 3.88056 |
| ridge_regression | total_cap_ff | 604.882 | 1499.87 |
| ridge_regression | output_node_cap_ff | 59.2688 | 162.022 |

## Warnings

- Only 11 graph samples are available; metrics are smoke-test diagnostics.
- All capacitance value features are excluded; this profile isolates topology/count signal from capacitance magnitude signal.
- Ridge regression is implemented without external dependencies for reproducible plumbing checks.
- Performance labels are excluded because Stage3 performance remains observation-only.
