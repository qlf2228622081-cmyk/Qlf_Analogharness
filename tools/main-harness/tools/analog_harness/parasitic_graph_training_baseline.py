"""Graph-training baseline v1 for parasitic graph-learning samples."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any

from tools.analog_harness.parasitic_graph_baseline import load_graph_jsonl


MATRIX_SCHEMA_VERSION = "parasitic_graph_training_matrix.v1"
REPORT_SCHEMA_VERSION = "parasitic_graph_training_baseline.v1"
TARGETS = ("cap_count", "total_cap_ff", "output_node_cap_ff")
RIDGE_ALPHA = 1.0
DEFAULT_FEATURE_PROFILE = "no_total_cap_leakage"
ALL_CAP_VALUE_FEATURES = frozenset(
    {
        "edge_total_cap_ff",
        "edge_mean_cap_ff",
        "edge_positive_mean_cap_ff",
        "edge_max_cap_ff",
        "node_incident_cap_mean_ff",
        "node_incident_cap_max_ff",
        "node_positive_incident_cap_mean_ff",
        "node_positive_incident_cap_max_ff",
    }
)
FEATURE_PROFILES = {
    "leaky_smoke_test": {
        "description": "All aggregate features, including direct graph capacitance sums for pipeline smoke tests.",
        "excluded_features": frozenset(),
    },
    "no_total_cap_leakage": {
        "description": "Drop direct full-graph capacitance sum features that leak total_cap_ff.",
        "excluded_features": ALL_CAP_VALUE_FEATURES
        - frozenset({"edge_mean_cap_ff", "edge_positive_mean_cap_ff", "edge_max_cap_ff"}),
    },
    "structure_only": {
        "description": "Only topology/count features; no capacitance value features.",
        "excluded_features": ALL_CAP_VALUE_FEATURES,
    },
}


def build_feature_matrix(
    graphs: list[dict[str, Any]],
    *,
    feature_profile: str = DEFAULT_FEATURE_PROFILE,
    admission_filter: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convert graph JSONL records into a fixed-width tabular training matrix."""

    profile = _feature_profile(feature_profile)
    rows = [_row_from_graph(graph) for graph in graphs]
    feature_names = [
        name
        for name in sorted({name for row in rows for name in row["features"]})
        if name not in profile["excluded_features"]
    ]
    target_names = list(TARGETS)
    return {
        "schema_version": MATRIX_SCHEMA_VERSION,
        "feature_profile": feature_profile,
        "feature_profile_description": profile["description"],
        "excluded_features": sorted(profile["excluded_features"]),
        "sample_count": len(rows),
        "admission_filter": admission_filter,
        "feature_names": feature_names,
        "target_names": target_names,
        "rows": [
            {
                "graph_id": row["graph_id"],
                "design_id": row["design_id"],
                "source_family": row.get("source_family", "unknown"),
                "features": {name: row["features"].get(name, 0.0) for name in feature_names},
                "targets": {name: row["targets"].get(name, 0.0) for name in target_names},
            }
            for row in rows
        ],
    }


def evaluate_graph_training_baselines(matrix: dict[str, Any]) -> dict[str, Any]:
    """Evaluate mean, nearest-neighbor, and ridge baselines with leave-one-out."""

    rows = list(matrix["rows"])
    feature_names = list(matrix["feature_names"])
    target_names = list(matrix["target_names"])
    models = {
        "mean_baseline": _mean_model(rows, target_names),
        "nearest_neighbor": _nearest_model(rows, feature_names, target_names),
        "ridge_regression": _ridge_model(rows, feature_names, target_names, alpha=RIDGE_ALPHA),
    }
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "matrix_schema": matrix["schema_version"],
        "feature_profile": matrix.get("feature_profile", "unknown"),
        "feature_profile_description": matrix.get("feature_profile_description"),
        "excluded_features": matrix.get("excluded_features", []),
        "evaluation": {
            "protocol": "leave_one_out",
            "sample_count": len(rows),
            "ridge_alpha": RIDGE_ALPHA,
            "scope": "training-interface baseline; not a model-quality claim",
        },
        "admission_filter": matrix.get("admission_filter"),
        "feature_names": feature_names,
        "target_names": target_names,
        "models": models,
        "warnings": _warnings_for_profile(matrix.get("feature_profile", "unknown"), sample_count=len(rows)),
    }


def filter_graphs_by_admission_registry(
    graphs: list[dict[str, Any]],
    registry: dict[str, Any],
    *,
    included_statuses: tuple[str, ...] = ("graph_training_admitted",),
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Keep only graphs with selected admission statuses in the sample registry."""

    status_by_graph_id = {
        str(record["graph_id"]): str(record.get("sample_admission_status"))
        for record in registry.get("records", [])
        if record.get("graph_id")
    }
    included = set(included_statuses)
    kept: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    excluded_status_counts: dict[str, int] = {}
    missing = 0
    for graph in graphs:
        graph_id = str(graph.get("graph_id"))
        status = status_by_graph_id.get(graph_id)
        if status is None:
            status = "missing_from_registry"
            missing += 1
        status_counts[status] = status_counts.get(status, 0) + 1
        if status in included:
            kept.append(graph)
        else:
            excluded_status_counts[status] = excluded_status_counts.get(status, 0) + 1
    return kept, {
        "schema_version": "parasitic_graph_training_admission_filter.v1",
        "included_statuses": list(included_statuses),
        "input_graphs": len(graphs),
        "kept_graphs": len(kept),
        "excluded_graphs": len(graphs) - len(kept),
        "missing_from_registry": missing,
        "status_counts": dict(sorted(status_counts.items())),
        "excluded_status_counts": dict(sorted(excluded_status_counts.items())),
    }


def write_graph_training_baseline_outputs(
    matrix: dict[str, Any],
    report: dict[str, Any],
    output_dir: Path,
) -> dict[str, Path]:
    """Write train matrix, predictions, metrics JSON, and Markdown report."""

    output_dir.mkdir(parents=True, exist_ok=True)
    train_matrix_path = output_dir / "train_matrix.csv"
    predictions_path = output_dir / "predictions.csv"
    metrics_path = output_dir / "metrics.json"
    markdown_path = output_dir / "report.md"
    _write_train_matrix(matrix, train_matrix_path)
    _write_predictions(report, predictions_path)
    metrics_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_path.write_text(_render_markdown(report), encoding="utf-8")
    return {
        "train_matrix_csv": train_matrix_path,
        "predictions_csv": predictions_path,
        "metrics_json": metrics_path,
        "markdown": markdown_path,
    }


def _row_from_graph(graph: dict[str, Any]) -> dict[str, Any]:
    edge_caps = [float(edge["capacitance_ff"]) for edge in graph["edge_attr"]]
    positive_edge_caps = [value for value in edge_caps if value > 0.0]
    node_features = [node.get("features", {}) for node in graph["nodes"]]
    incident_caps = [float(features.get("incident_cap_ff") or 0.0) for features in node_features]
    positive_incident_caps = [
        float(features.get("incident_positive_cap_ff") or 0.0) for features in node_features
    ]
    node_degrees = [float(features.get("degree_all") or 0.0) for features in node_features]
    feature_values = {
        "num_nodes": float(graph["num_nodes"]),
        "num_edges": float(graph["num_edges"]),
        "edge_positive_count": float(len(positive_edge_caps)),
        "edge_zero_count": float(len(edge_caps) - len(positive_edge_caps)),
        "edge_power_count": float(sum(bool(edge["is_power_edge"]) for edge in graph["edge_attr"])),
        "edge_total_cap_ff": sum(edge_caps),
        "edge_mean_cap_ff": _mean(edge_caps),
        "edge_positive_mean_cap_ff": _mean(positive_edge_caps),
        "edge_max_cap_ff": max(edge_caps) if edge_caps else 0.0,
        "node_incident_cap_mean_ff": _mean(incident_caps),
        "node_incident_cap_max_ff": max(incident_caps) if incident_caps else 0.0,
        "node_positive_incident_cap_mean_ff": _mean(positive_incident_caps),
        "node_positive_incident_cap_max_ff": max(positive_incident_caps) if positive_incident_caps else 0.0,
        "node_degree_mean": _mean(node_degrees),
        "node_degree_max": max(node_degrees) if node_degrees else 0.0,
        "power_node_count": float(sum(bool(features.get("is_power")) for features in node_features)),
        "output_like_node_count": float(sum(bool(features.get("is_output_like")) for features in node_features)),
    }
    return {
        "graph_id": graph["graph_id"],
        "design_id": graph["design_id"],
        "source_family": graph.get("metadata", {}).get("source_family", "unknown"),
        "features": feature_values,
        "targets": {target: float(graph["targets"].get(target) or 0.0) for target in TARGETS},
    }


def _feature_profile(name: str) -> dict[str, Any]:
    if name not in FEATURE_PROFILES:
        valid = ", ".join(sorted(FEATURE_PROFILES))
        raise ValueError(f"unknown feature_profile {name!r}; expected one of: {valid}")
    return FEATURE_PROFILES[name]


def _warnings_for_profile(feature_profile: str, *, sample_count: int) -> list[str]:
    warnings = [f"Only {sample_count} graph samples are available; metrics are smoke-test diagnostics."]
    if feature_profile == "leaky_smoke_test":
        warnings.append(
            "edge_total_cap_ff is included to validate graph-edge aggregation and leaks the total_cap_ff target; do not treat that target as a predictive claim."
        )
        warnings.append("Use feature_profile=no_total_cap_leakage for non-leaky smoke checks of total_cap_ff.")
    elif feature_profile == "no_total_cap_leakage":
        warnings.append(
            "Direct full-graph capacitance sum features are excluded; this profile is the preferred non-leaky smoke check for total_cap_ff."
        )
    elif feature_profile == "structure_only":
        warnings.append(
            "All capacitance value features are excluded; this profile isolates topology/count signal from capacitance magnitude signal."
        )
    warnings.extend(
        [
            "Ridge regression is implemented without external dependencies for reproducible plumbing checks.",
            "Performance labels are excluded because Stage3 performance remains observation-only.",
        ]
    )
    return warnings


def _mean_model(rows: list[dict[str, Any]], target_names: list[str]) -> dict[str, Any]:
    predictions = []
    for idx, row in enumerate(rows):
        train = rows[:idx] + rows[idx + 1 :]
        predicted = {
            target: _mean([item["targets"][target] for item in train])
            for target in target_names
        }
        predictions.append(_prediction(row, predicted, target_names, nearest_graph_id=None))
    return _model_report(predictions, target_names)


def _nearest_model(
    rows: list[dict[str, Any]],
    feature_names: list[str],
    target_names: list[str],
) -> dict[str, Any]:
    predictions = []
    normalized = _standardize_rows(rows, feature_names)
    for idx, row in enumerate(rows):
        nearest_idx = _nearest_index(idx, normalized)
        if nearest_idx is None:
            predicted = {target: 0.0 for target in target_names}
            nearest_graph_id = None
        else:
            predicted = dict(rows[nearest_idx]["targets"])
            nearest_graph_id = rows[nearest_idx]["graph_id"]
        predictions.append(_prediction(row, predicted, target_names, nearest_graph_id=nearest_graph_id))
    return _model_report(predictions, target_names)


def _ridge_model(
    rows: list[dict[str, Any]],
    feature_names: list[str],
    target_names: list[str],
    *,
    alpha: float,
) -> dict[str, Any]:
    predictions = []
    for idx, row in enumerate(rows):
        train = rows[:idx] + rows[idx + 1 :]
        predicted = {}
        for target in target_names:
            weights = _fit_ridge(train, feature_names, target, alpha)
            vector = _standardized_vector_for_row(row, train, feature_names)
            predicted[target] = _dot(weights, [1.0] + vector)
        predictions.append(_prediction(row, predicted, target_names, nearest_graph_id=None))
    report = _model_report(predictions, target_names)
    report["ridge_alpha"] = alpha
    return report


def _fit_ridge(rows: list[dict[str, Any]], feature_names: list[str], target: str, alpha: float) -> list[float]:
    x_rows = [[1.0] + _standardized_vector_for_row(row, rows, feature_names) for row in rows]
    y = [row["targets"][target] for row in rows]
    width = len(x_rows[0]) if x_rows else len(feature_names) + 1
    xtx = [[0.0 for _ in range(width)] for _ in range(width)]
    xty = [0.0 for _ in range(width)]
    for x, y_value in zip(x_rows, y, strict=True):
        for i in range(width):
            xty[i] += x[i] * y_value
            for j in range(width):
                xtx[i][j] += x[i] * x[j]
    for i in range(1, width):
        xtx[i][i] += alpha
    return _solve_linear_system(xtx, xty)


def _prediction(
    row: dict[str, Any],
    predicted: dict[str, float],
    target_names: list[str],
    *,
    nearest_graph_id: str | None,
) -> dict[str, Any]:
    actual = {target: row["targets"][target] for target in target_names}
    error = {target: predicted[target] - actual[target] for target in target_names}
    return {
        "graph_id": row["graph_id"],
        "design_id": row["design_id"],
        "nearest_graph_id": nearest_graph_id,
        "actual": actual,
        "predicted": predicted,
        "error": error,
        "absolute_error": {target: abs(value) for target, value in error.items()},
    }


def _model_report(predictions: list[dict[str, Any]], target_names: list[str]) -> dict[str, Any]:
    return {
        "sample_count": len(predictions),
        "metrics": {
            target: _metrics([item["absolute_error"][target] for item in predictions])
            for target in target_names
        },
        "predictions": predictions,
    }


def _standardize_rows(rows: list[dict[str, Any]], feature_names: list[str]) -> list[list[float]]:
    return [_standardized_vector_for_row(row, rows, feature_names) for row in rows]


def _standardized_vector_for_row(row: dict[str, Any], reference_rows: list[dict[str, Any]], feature_names: list[str]) -> list[float]:
    means = {
        name: _mean([item["features"].get(name, 0.0) for item in reference_rows])
        for name in feature_names
    }
    stds = {
        name: _std([item["features"].get(name, 0.0) for item in reference_rows]) or 1.0
        for name in feature_names
    }
    return [
        (row["features"].get(name, 0.0) - means[name]) / stds[name]
        for name in feature_names
    ]


def _nearest_index(current_idx: int, normalized: list[list[float]]) -> int | None:
    best_idx: int | None = None
    best_distance: float | None = None
    for idx, features in enumerate(normalized):
        if idx == current_idx:
            continue
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(normalized[current_idx], features, strict=True)))
        if best_distance is None or distance < best_distance:
            best_idx = idx
            best_distance = distance
    return best_idx


def _solve_linear_system(matrix: list[list[float]], vector: list[float]) -> list[float]:
    n = len(vector)
    augmented = [row[:] + [rhs] for row, rhs in zip(matrix, vector, strict=True)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(augmented[row][col]))
        if abs(augmented[pivot][col]) < 1e-12:
            augmented[col][col] += 1e-9
            pivot = col
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        pivot_value = augmented[col][col]
        if abs(pivot_value) < 1e-12:
            continue
        for item in range(col, n + 1):
            augmented[col][item] /= pivot_value
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            if factor == 0.0:
                continue
            for item in range(col, n + 1):
                augmented[row][item] -= factor * augmented[col][item]
    return [augmented[row][n] for row in range(n)]


def _write_train_matrix(matrix: dict[str, Any], path: Path) -> None:
    fields = ["graph_id", "design_id"] + matrix["feature_names"] + matrix["target_names"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in matrix["rows"]:
            writer.writerow(
                {
                    "graph_id": row["graph_id"],
                    "design_id": row["design_id"],
                    **{name: row["features"].get(name, 0.0) for name in matrix["feature_names"]},
                    **row["targets"],
                }
            )


def _write_predictions(report: dict[str, Any], path: Path) -> None:
    fields = ["model", "graph_id", "design_id", "nearest_graph_id", "target", "actual", "predicted", "error", "absolute_error"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model_name, model in report["models"].items():
            for prediction in model["predictions"]:
                for target in report["target_names"]:
                    writer.writerow(
                        {
                            "model": model_name,
                            "graph_id": prediction["graph_id"],
                            "design_id": prediction["design_id"],
                            "nearest_graph_id": prediction["nearest_graph_id"],
                            "target": target,
                            "actual": prediction["actual"][target],
                            "predicted": prediction["predicted"][target],
                            "error": prediction["error"][target],
                            "absolute_error": prediction["absolute_error"][target],
                        }
                    )


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Graph training baseline v1",
        "",
        f"- schema_version: `{report['schema_version']}`",
        f"- protocol: `{report['evaluation']['protocol']}`",
        f"- feature_profile: `{report['feature_profile']}`",
        f"- sample_count: {report['evaluation']['sample_count']}",
        f"- ridge_alpha: {report['evaluation']['ridge_alpha']}",
        f"- excluded_features: {len(report['excluded_features'])}",
    ]
    admission_filter = report.get("admission_filter")
    if admission_filter:
        lines.extend(
            [
                f"- admission_filter: `{', '.join(admission_filter.get('included_statuses', []))}`",
                f"- admission_filter_input_graphs: {admission_filter.get('input_graphs')}",
                f"- admission_filter_excluded_graphs: {admission_filter.get('excluded_graphs')}",
            ]
        )
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            "| model | target | MAE | max abs error |",
            "|---|---|---:|---:|",
        ]
    )
    for model_name, model in report["models"].items():
        for target in report["target_names"]:
            metrics = model["metrics"][target]
            lines.append(
                f"| {model_name} | {target} | {metrics['mae']:.6g} | {metrics['max_abs_error']:.6g} |"
            )
    lines.extend(["", "## Warnings", ""])
    for warning in report["warnings"]:
        lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def _metrics(abs_errors: list[float]) -> dict[str, float]:
    return {"mae": _mean(abs_errors), "max_abs_error": max(abs_errors) if abs_errors else 0.0}


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float]) -> float:
    if len(values) <= 1:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _dot(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graphs-jsonl", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--feature-profile",
        choices=sorted(FEATURE_PROFILES),
        default=DEFAULT_FEATURE_PROFILE,
    )
    parser.add_argument(
        "--admission-registry-json",
        type=Path,
        help="Optional sample_admission_registry.json; by default keeps only graph_training_admitted rows.",
    )
    args = parser.parse_args()

    graphs = load_graph_jsonl(args.graphs_jsonl)
    admission_filter = None
    if args.admission_registry_json:
        registry = json.loads(args.admission_registry_json.read_text(encoding="utf-8"))
        graphs, admission_filter = filter_graphs_by_admission_registry(graphs, registry)
    matrix = build_feature_matrix(graphs, feature_profile=args.feature_profile, admission_filter=admission_filter)
    report = evaluate_graph_training_baselines(matrix)
    outputs = write_graph_training_baseline_outputs(matrix, report, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
