"""Tiny no-dependency baseline models for the 14-record parasitic dataset."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_baseline_model.v1"
TARGETS = ("cap_count", "total_cap_ff", "output_node_cap_ff")


def evaluate_parasitic_baselines(dataset: dict[str, Any]) -> dict[str, Any]:
    """Evaluate transparent leave-one-out baselines on a tiny dataset."""

    records = list(dataset.get("records", []))
    examples = [_example(record) for record in records]
    models = {
        "global_mean": _evaluate_global_mean(examples),
        "nearest_sizing_summary": _evaluate_nearest_sizing_summary(examples),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_schema": dataset.get("schema_version"),
        "targets": list(TARGETS),
        "evaluation": {
            "protocol": "leave_one_out",
            "record_count": len(examples),
            "scope": "sanity baseline only; not a predictive claim",
        },
        "models": models,
        "warnings": [
            "Only 14 records are available and most are one sample per circuit; treat metrics as smoke-test diagnostics.",
            "These models predict PEX summary labels only, not performance degradation.",
        ],
    }


def write_baseline_report(report: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "baseline_model_report.json"
    csv_path = output_dir / "predictions.csv"
    markdown_path = output_dir / "baseline_model_report.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_predictions_csv(report, csv_path)
    _write_markdown(report, markdown_path)
    return {"json": json_path, "csv": csv_path, "markdown": markdown_path}


def _evaluate_global_mean(examples: list[dict[str, Any]]) -> dict[str, Any]:
    predictions: list[dict[str, Any]] = []
    for idx, example in enumerate(examples):
        train = examples[:idx] + examples[idx + 1 :]
        pred = {
            target: _mean([item["targets"][target] for item in train])
            for target in TARGETS
        }
        predictions.append(_prediction_record(example, pred, nearest_record_id=None))
    return _model_report(predictions)


def _evaluate_nearest_sizing_summary(examples: list[dict[str, Any]]) -> dict[str, Any]:
    predictions: list[dict[str, Any]] = []
    normalized_features = _zscore_features([example["features"] for example in examples])
    for idx, example in enumerate(examples):
        best_idx: int | None = None
        best_distance: float | None = None
        for other_idx, features in enumerate(normalized_features):
            if other_idx == idx:
                continue
            distance = _euclidean(normalized_features[idx], features)
            if best_distance is None or distance < best_distance:
                best_idx = other_idx
                best_distance = distance
        if best_idx is None:
            pred = {target: 0.0 for target in TARGETS}
            nearest = None
        else:
            pred = dict(examples[best_idx]["targets"])
            nearest = str(examples[best_idx]["record_id"])
        predictions.append(_prediction_record(example, pred, nearest_record_id=nearest))
    return _model_report(predictions)


def _example(record: dict[str, Any]) -> dict[str, Any]:
    values = [
        _to_float(value)
        for value in (record.get("sizing", {}).get("values", {}) or {}).values()
        if _to_float(value) is not None
    ]
    output_node = (record.get("pex", {}).get("output_node_estimate") or [{}])[0]
    targets = {
        "cap_count": float(record["pex"]["cap_count"]),
        "total_cap_ff": float(record["pex"]["total_cap_ff"]),
        "output_node_cap_ff": float(output_node.get("sum_cap_ff") or 0.0),
    }
    feature_vector = {
        "sizing_count": float(len(values)),
        "sizing_mean": _mean(values) if values else 0.0,
        "sizing_min": min(values) if values else 0.0,
        "sizing_max": max(values) if values else 0.0,
        "sizing_sum": sum(values),
        "sizing_nonzero": float(sum(abs(value) > 0.0 for value in values)),
        "is_stage2_fixed_gds": 1.0 if record.get("source_family") == "stage2_fixed_gds" else 0.0,
        "is_stage3_fresh": 1.0 if record.get("source_family") == "stage3_fresh" else 0.0,
    }
    return {
        "record_id": record["record_id"],
        "design_id": record["design_id"],
        "source_family": record["source_family"],
        "features": feature_vector,
        "targets": targets,
    }


def _prediction_record(
    example: dict[str, Any],
    prediction: dict[str, float],
    *,
    nearest_record_id: str | None,
) -> dict[str, Any]:
    errors = {
        target: prediction[target] - example["targets"][target]
        for target in TARGETS
    }
    return {
        "record_id": example["record_id"],
        "design_id": example["design_id"],
        "source_family": example["source_family"],
        "nearest_record_id": nearest_record_id,
        "actual": dict(example["targets"]),
        "predicted": prediction,
        "error": errors,
        "absolute_error": {target: abs(value) for target, value in errors.items()},
    }


def _model_report(predictions: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "prediction_count": len(predictions),
        "metrics": {
            target: _target_metrics([item["absolute_error"][target] for item in predictions])
            for target in TARGETS
        },
        "predictions": predictions,
    }


def _target_metrics(abs_errors: list[float]) -> dict[str, float]:
    return {
        "mae": _mean(abs_errors),
        "max_abs_error": max(abs_errors) if abs_errors else 0.0,
    }


def _zscore_features(feature_rows: list[dict[str, float]]) -> list[list[float]]:
    names = sorted({name for row in feature_rows for name in row})
    columns = {name: [row.get(name, 0.0) for row in feature_rows] for name in names}
    means = {name: _mean(values) for name, values in columns.items()}
    stds = {name: _std(values) or 1.0 for name, values in columns.items()}
    return [
        [(row.get(name, 0.0) - means[name]) / stds[name] for name in names]
        for row in feature_rows
    ]


def _euclidean(left: list[float], right: list[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(left, right, strict=True)))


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


def _write_predictions_csv(report: dict[str, Any], output: Path) -> None:
    fields = [
        "model",
        "record_id",
        "design_id",
        "source_family",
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
                for target in TARGETS:
                    writer.writerow(
                        {
                            "model": model_name,
                            "record_id": prediction["record_id"],
                            "design_id": prediction["design_id"],
                            "source_family": prediction["source_family"],
                            "nearest_record_id": prediction["nearest_record_id"],
                            "target": target,
                            "actual": prediction["actual"][target],
                            "predicted": prediction["predicted"][target],
                            "error": prediction["error"][target],
                            "absolute_error": prediction["absolute_error"][target],
                        }
                    )


def _write_markdown(report: dict[str, Any], output: Path) -> None:
    rows = [
        "# Parasitic baseline model report",
        "",
        f"- Schema: `{report['schema_version']}`",
        f"- Protocol: `{report['evaluation']['protocol']}`",
        f"- Records: `{report['evaluation']['record_count']}`",
        "- Scope: sanity baseline for PEX summary labels only.",
        "",
        "| Model | Target | MAE | Max abs error |",
        "| --- | --- | ---: | ---: |",
    ]
    for model_name, model in report["models"].items():
        for target, metrics in model["metrics"].items():
            rows.append(
                f"| {model_name} | {target} | {metrics['mae']:.6g} | {metrics['max_abs_error']:.6g} |"
            )
    rows.extend(["", "## Warnings", "", *[f"- {warning}" for warning in report["warnings"]]])
    output.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    dataset = json.loads(args.dataset.read_text(encoding="utf-8"))
    report = evaluate_parasitic_baselines(dataset)
    outputs = write_baseline_report(report, args.output_dir)
    print(json.dumps({key: str(path) for key, path in outputs.items()}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
