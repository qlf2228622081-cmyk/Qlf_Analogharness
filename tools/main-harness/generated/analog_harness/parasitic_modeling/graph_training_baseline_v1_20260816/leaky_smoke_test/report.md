# Graph training baseline v1

- schema_version: `parasitic_graph_training_baseline.v1`
- protocol: `leave_one_out`
- feature_profile: `leaky_smoke_test`
- sample_count: 11
- ridge_alpha: 1.0
- excluded_features: 0

## Metrics

| model | target | MAE | max abs error |
|---|---|---:|---:|
| mean_baseline | cap_count | 13.4364 | 35.6 |
| mean_baseline | total_cap_ff | 441.88 | 1415.8 |
| mean_baseline | output_node_cap_ff | 45.9369 | 158.572 |
| nearest_neighbor | cap_count | 11.8182 | 32 |
| nearest_neighbor | total_cap_ff | 160.251 | 406.913 |
| nearest_neighbor | output_node_cap_ff | 13.5645 | 58.629 |
| ridge_regression | cap_count | 0.77886 | 4.05019 |
| ridge_regression | total_cap_ff | 13.9358 | 38.4826 |
| ridge_regression | output_node_cap_ff | 29.8882 | 99.7664 |

## Warnings

- Only 11 graph samples are available; metrics are smoke-test diagnostics.
- edge_total_cap_ff is included to validate graph-edge aggregation and leaks the total_cap_ff target; do not treat that target as a predictive claim.
- Use feature_profile=no_total_cap_leakage for non-leaky smoke checks of total_cap_ff.
- Ridge regression is implemented without external dependencies for reproducible plumbing checks.
- Performance labels are excluded because Stage3 performance remains observation-only.
