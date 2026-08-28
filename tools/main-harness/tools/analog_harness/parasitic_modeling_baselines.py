"""Transparent sanity baselines for the unified parasitic-modeling dataset."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_modeling_baselines.v1"
SIZING_TARGETS = ("cap_count", "total_cap_ff", "output_node_cap_ff")
GRAPH_TARGETS = ("total_cap_ff", "output_node_cap_ff")


def evaluate_unified_parasitic_baselines(dataset: dict[str, Any]) -> dict[str, Any]:
    """Evaluate leave-one-out nearest-neighbor sanity checks.

    These baselines are deliberately simple.  Their job is to detect whether
    current features carry any coarse signal, not to claim a production-quality
    predictor.
    """

    records = list(dataset.get("records", []))
    sizing_examples = [_sizing_example(record) for record in records]
    graph_examples = [
        _graph_example(record)
        for record in records
        if record.get("graph", {}).get("available")
    ]
    models = {
        "sizing_summary_nearest": _nearest_model(
            examples=sizing_examples,
            targets=SIZING_TARGETS,
            feature_scope="sizing_summary",
        ),
        "graph_summary_nearest": _nearest_model(
            examples=graph_examples,
            targets=GRAPH_TARGETS,
            feature_scope="graph_summary_without_total_cap_leakage",
        ),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_schema": dataset.get("schema_version"),
        "evaluation": {
            "protocol": "leave_one_out_nearest_neighbor",
            "scope": "sanity baseline only; not a predictive-performance claim",
            "record_count": len(records),
        },
        "models": models,
        "warnings": [
            "The dataset is tiny and mostly one candidate per circuit; treat errors as diagnostics, not model quality.",
            "The graph baseline does not use graph.total_cap_ff as an input feature when predicting total_cap_ff.",
            "Performance-degradation targets are intentionally excluded because only one record is trusted for training.",
        ],
    }


def write_unified_baseline_report(report: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON, flat prediction CSV, and Markdown report."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "baseline_report.json"
    csv_path = output_dir / "predictions.csv"
    markdown_path = output_dir / "baseline_report.md"

    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_predictions_csv(report, csv_path)
    markdown_path.write_text(_render_markdown(report), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": markdown_path}


def _nearest_model(
    *,
    examples: list[dict[str, Any]],
    targets: tuple[str, ...],
    feature_scope: str,
) -> dict[str, Any]:
    predictions: list[dict[str, Any]] = []
    normalized = _zscore_features([example["features"] for example in examples])
    for idx, example in enumerate(examples):
        nearest_idx = _nearest_index(idx, normalized)
        if nearest_idx is None:
            predicted = {target: 0.0 for target in targets}
            nearest_record_id = None
        else:
            predicted = {
                target: examples[nearest_idx]["targets"][target]
                for target in targets
            }
            nearest_record_id = examples[nearest_idx]["record_id"]
        predictions.append(_prediction(example, predicted, targets, nearest_record_id))
    return {
        "feature_scope": feature_scope,
        "sample_count": len(examples),
        "targets": list(targets),
        "metrics": {
            target: _metrics([item["absolute_error"][target] for item in predictions])
            for target in targets
        },
        "predictions": predictions,
    }


def _sizing_example(record: dict[str, Any]) -> dict[str, Any]:
    sizing_values = [
        parsed
        for parsed in (_to_float(value) for value in (record.get("sizing", {}).get("values", {}) or {}).values())
        if parsed is not None
    ]
    return {
        "record_id": record["record_id"],
        "design_id": record["design_id"],
        "source_family": record["source_family"],
        "graph_available": bool(record.get("graph", {}).get("available")),
        "features": {
            "sizing_count": float(len(sizing_values)),
            "sizing_mean": _mean(sizing_values),
            "sizing_min": min(sizing_values) if sizing_values else 0.0,
            "sizing_max": max(sizing_values) if sizing_values else 0.0,
            "sizing_sum": sum(sizing_values),
            "sizing_nonzero": float(sum(abs(value) > 0.0 for value in sizing_values)),
            "is_stage2_fixed_gds": 1.0 if record.get("source_family") == "stage2_fixed_gds" else 0.0,
            "is_stage3_fresh": 1.0 if record.get("source_family") == "stage3_fresh" else 0.0,
        },
        "targets": _targets(record),
    }


def _graph_example(record: dict[str, Any]) -> dict[str, Any]:
    graph = record["graph"]
    return {
        "record_id": record["record_id"],
        "design_id": record["design_id"],
        "source_family": record["source_family"],
        "graph_available": True,
        "features": {
            "node_count": float(graph["node_count"]),
            "edge_count_all": float(graph["edge_count_all"]),
            "edge_count_positive": float(graph["edge_count_positive"]),
            "edge_count_zero": float(graph["edge_count_zero"]),
            "power_edge_count": float(graph["power_edge_count"]),
            "signal_edge_count": float(graph["signal_edge_count"]),
            "max_cap_ff": float(graph["max_cap_ff"]),
            "mean_positive_cap_ff": float(graph["mean_positive_cap_ff"]),
        },
        "targets": _targets(record),
    }


def _targets(record: dict[str, Any]) -> dict[str, float]:
    output_estimate = (record.get("pex_summary", {}).get("output_node_estimate") or [{}])[0]
    return {
        "cap_count": float(record["pex_summary"].get("cap_count") or 0.0),
        "total_cap_ff": float(record["pex_summary"].get("total_cap_ff") or 0.0),
        "output_node_cap_ff": float(output_estimate.get("sum_cap_ff") or 0.0),
    }


def _prediction(
    example: dict[str, Any],
    predicted: dict[str, float],
    targets: tuple[str, ...],
    nearest_record_id: str | None,
) -> dict[str, Any]:
    actual = {target: example["targets"][target] for target in targets}
    error = {target: predicted[target] - actual[target] for target in targets}
    return {
        "record_id": example["record_id"],
        "design_id": example["design_id"],
        "source_family": example["source_family"],
        "graph_available": example["graph_available"],
        "nearest_record_id": nearest_record_id,
        "actual": actual,
        "predicted": predicted,
        "error": error,
        "absolute_error": {target: abs(value) for target, value in error.items()},
    }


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


def _zscore_features(feature_rows: list[dict[str, float]]) -> list[list[float]]:
    feature_names = sorted({name for row in feature_rows for name in row})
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


def _metrics(abs_errors: list[float]) -> dict[str, float]:
    return {
        "mae": _mean(abs_errors),
        "max_abs_error": max(abs_errors) if abs_errors else 0.0,
    }


def _write_predictions_csv(report: dict[str, Any], output: Path) -> None:
    fields = [
        "model",
        "record_id",
        "design_id",
        "source_family",
        "graph_available",
        "nearest_record_id",
        "target",
        "actual",
        "predicted",
        "error",
        "absolute_error",
    ]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model_name, model in report["models"].items():
            for prediction in model["predictions"]:
                for target in model["targets"]:
                    writer.writerow(
                        {
                            "model": model_name,
                            "record_id": prediction["record_id"],
                            "design_id": prediction["design_id"],
                            "source_family": prediction["source_family"],
                            "graph_available": prediction["graph_available"],
                            "nearest_record_id": prediction["nearest_record_id"],
                            "target": target,
                            "actual": prediction["actual"][target],
                            "predicted": prediction["predicted"][target],
                            "error": prediction["error"][target],
                            "absolute_error": prediction["absolute_error"][target],
                        }
                    )


def _render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Unified parasitic modeling baseline report",
        "",
        f"- schema_version: `{report['schema_version']}`",
        f"- protocol: `{report['evaluation']['protocol']}`",
        f"- scope: {report['evaluation']['scope']}",
        "",
        "## Model metrics",
        "",
        "| model | samples | target | MAE | max abs error |",
        "|---|---:|---|---:|---:|",
    ]
    for model_name, model in report["models"].items():
        for target in model["targets"]:
            metrics = model["metrics"][target]
            lines.append(
                f"| {model_name} | {model['sample_count']} | {target} | "
                f"{metrics['mae']:.6g} | {metrics['max_abs_error']:.6g} |"
            )
    lines.extend(["", "## Warnings", ""])
    for warning in report["warnings"]:
        lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def _euclidean(left: list[float], right: list[float]) -> float:
    return math.sqrt(sum((lhs - rhs) ** 2 for lhs, rhs in zip(left, right, strict=True)))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float]) -> float:
    if len(values) <= 1:
        return 0.0
    mean = _mean(values)
    return math.sqrt(sum((value - mean) ** 2 for value in values) / len(values))


def _to_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    report = evaluate_unified_parasitic_baselines(dataset)
    outputs = write_unified_baseline_report(report, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
