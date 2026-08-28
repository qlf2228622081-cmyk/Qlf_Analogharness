"""Minimal graph-consumer baseline for parasitic graph-learning JSONL samples."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_graph_baseline.v1"
TARGETS = ("cap_count", "total_cap_ff", "output_node_cap_ff")


def load_graph_jsonl(path: Path) -> list[dict[str, Any]]:
    """Load one graph sample per line from ``graphs.jsonl``."""

    graphs: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            graph = json.loads(stripped)
            _validate_graph(graph, line_number)
            graphs.append(graph)
    return graphs


def evaluate_graph_jsonl_baseline(graphs: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate a no-dependency nearest-neighbor baseline over aggregate graph features."""

    examples = [_example(graph) for graph in graphs]
    model = _nearest_model(examples)
    return {
        "schema_version": SCHEMA_VERSION,
        "input_format": "parasitic_graph_learning_samples.v1/jsonl",
        "targets": list(TARGETS),
        "evaluation": {
            "protocol": "leave_one_out_nearest_neighbor",
            "graph_count": len(graphs),
            "scope": "graph JSONL consumption and aggregate-feature sanity check",
        },
        "models": {
            "edge_node_aggregate_nearest": model,
        },
        "warnings": [
            "This is not a GNN; it only verifies stable graph-sample consumption and coarse aggregate features.",
            "The graph count is too small for model-quality claims.",
            "Performance labels are not used as targets because Stage3 records are observation-only.",
        ],
    }


def write_graph_baseline_report(report: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write baseline report JSON, flat predictions CSV, and Markdown."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "graph_baseline_report.json"
    csv_path = output_dir / "predictions.csv"
    markdown_path = output_dir / "graph_baseline_report.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_predictions_csv(report, csv_path)
    markdown_path.write_text(_render_markdown(report), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": markdown_path}


def _validate_graph(graph: dict[str, Any], line_number: int) -> None:
    required = ("graph_id", "nodes", "edge_index", "edge_attr", "targets")
    missing = [name for name in required if name not in graph]
    if missing:
        raise ValueError(f"graph JSONL line {line_number} missing keys: {missing}")
    if len(graph["edge_index"]) != len(graph["edge_attr"]):
        raise ValueError(f"graph JSONL line {line_number} has edge_index/edge_attr length mismatch")
    node_ids = sorted(node["node_id"] for node in graph["nodes"])
    if node_ids != list(range(len(node_ids))):
        raise ValueError(f"graph JSONL line {line_number} has non-contiguous node_id values")


def _example(graph: dict[str, Any]) -> dict[str, Any]:
    return {
        "graph_id": graph["graph_id"],
        "design_id": graph["design_id"],
        "features": _aggregate_features(graph),
        "targets": {target: float(graph["targets"].get(target) or 0.0) for target in TARGETS},
    }


def _aggregate_features(graph: dict[str, Any]) -> dict[str, float]:
    edge_caps = [float(edge["capacitance_ff"]) for edge in graph["edge_attr"]]
    positive_edge_caps = [value for value in edge_caps if value > 0.0]
    node_incident_caps = [
        float(node.get("features", {}).get("incident_cap_ff") or 0.0)
        for node in graph["nodes"]
    ]
    node_degrees = [
        float(node.get("features", {}).get("degree_all") or 0.0)
        for node in graph["nodes"]
    ]
    return {
        "num_nodes": float(graph["num_nodes"]),
        "num_edges": float(graph["num_edges"]),
        "edge_positive_count": float(len(positive_edge_caps)),
        "edge_zero_count": float(len(edge_caps) - len(positive_edge_caps)),
        "edge_power_count": float(sum(bool(edge["is_power_edge"]) for edge in graph["edge_attr"])),
        "edge_total_cap_ff": sum(edge_caps),
        "edge_mean_cap_ff": _mean(edge_caps),
        "edge_positive_mean_cap_ff": _mean(positive_edge_caps),
        "edge_max_cap_ff": max(edge_caps) if edge_caps else 0.0,
        "node_incident_cap_mean_ff": _mean(node_incident_caps),
        "node_incident_cap_max_ff": max(node_incident_caps) if node_incident_caps else 0.0,
        "node_degree_mean": _mean(node_degrees),
        "node_degree_max": max(node_degrees) if node_degrees else 0.0,
        "power_node_count": float(
            sum(bool(node.get("features", {}).get("is_power")) for node in graph["nodes"])
        ),
        "output_like_node_count": float(
            sum(bool(node.get("features", {}).get("is_output_like")) for node in graph["nodes"])
        ),
    }


def _nearest_model(examples: list[dict[str, Any]]) -> dict[str, Any]:
    predictions: list[dict[str, Any]] = []
    feature_names = sorted({name for example in examples for name in example["features"]})
    normalized = _zscore_features([example["features"] for example in examples], feature_names)
    for idx, example in enumerate(examples):
        nearest_idx = _nearest_index(idx, normalized)
        if nearest_idx is None:
            predicted = {target: 0.0 for target in TARGETS}
            nearest_graph_id = None
        else:
            predicted = dict(examples[nearest_idx]["targets"])
            nearest_graph_id = examples[nearest_idx]["graph_id"]
        predictions.append(_prediction(example, predicted, nearest_graph_id))
    return {
        "sample_count": len(examples),
        "feature_names": feature_names,
        "metrics": {
            target: _metrics([prediction["absolute_error"][target] for prediction in predictions])
            for target in TARGETS
        },
        "predictions": predictions,
    }


def _prediction(
    example: dict[str, Any],
    predicted: dict[str, float],
    nearest_graph_id: str | None,
) -> dict[str, Any]:
    error = {
        target: predicted[target] - example["targets"][target]
        for target in TARGETS
    }
    return {
        "graph_id": example["graph_id"],
        "design_id": example["design_id"],
        "nearest_graph_id": nearest_graph_id,
        "actual": dict(example["targets"]),
        "predicted": predicted,
        "error": error,
        "absolute_error": {target: abs(value) for target, value in error.items()},
    }


def _zscore_features(feature_rows: list[dict[str, float]], feature_names: list[str]) -> list[list[float]]:
    means = {
        name: _mean([row.get(name, 0.0) for row in feature_rows])
        for name in feature_names
    }
    stds = {
        name: _std([row.get(name, 0.0) for row in feature_rows]) or 1.0
        for name in feature_names
    }
    return [
        [(row.get(name, 0.0) - means[name]) / stds[name] for name in feature_names]
        for row in feature_rows
    ]


def _nearest_index(current_idx: int, normalized_features: list[list[float]]) -> int | None:
    best_idx: int | None = None
    best_distance: float | None = None
    for idx, features in enumerate(normalized_features):
        if idx == current_idx:
            continue
        distance = _euclidean(normalized_features[current_idx], features)
        if best_distance is None or distance < best_distance:
            best_idx = idx
            best_distance = distance
    return best_idx


def _write_predictions_csv(report: dict[str, Any], path: Path) -> None:
    fields = [
        "model",
        "graph_id",
        "design_id",
        "nearest_graph_id",
        "target",
        "actual",
        "predicted",
        "error",
        "absolute_error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model_name, model in report["models"].items():
            for prediction in model["predictions"]:
                for target in report["targets"]:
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
        "# Parasitic graph JSONL baseline report",
        "",
        f"- schema_version: `{report['schema_version']}`",
        f"- input_format: `{report['input_format']}`",
        f"- graph_count: {report['evaluation']['graph_count']}",
        f"- protocol: `{report['evaluation']['protocol']}`",
        "",
        "## Metrics",
        "",
        "| model | target | MAE | max abs error |",
        "|---|---|---:|---:|",
    ]
    for model_name, model in report["models"].items():
        for target in report["targets"]:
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
    return {
        "mae": _mean(abs_errors),
        "max_abs_error": max(abs_errors) if abs_errors else 0.0,
    }


def _euclidean(left: list[float], right: list[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right, strict=True)))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float]) -> float:
    if len(values) <= 1:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graphs-jsonl", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    graphs = load_graph_jsonl(args.graphs_jsonl)
    report = evaluate_graph_jsonl_baseline(graphs)
    outputs = write_graph_baseline_report(report, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
