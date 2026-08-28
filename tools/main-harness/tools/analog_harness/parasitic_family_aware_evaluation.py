"""Family-aware evaluation for parasitic graph-training baselines."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

from tools.analog_harness.parasitic_graph_baseline import load_graph_jsonl
from tools.analog_harness.parasitic_graph_training_baseline import (
    DEFAULT_FEATURE_PROFILE,
    FEATURE_PROFILES,
    RIDGE_ALPHA,
    TARGETS,
    _dot,
    _fit_ridge,
    _mean,
    _metrics,
    _prediction,
    _standardized_vector_for_row,
    build_feature_matrix,
)


SPLIT_SCHEMA_VERSION = "parasitic_family_aware_splits.v1"
REPORT_SCHEMA_VERSION = "parasitic_family_aware_evaluation.v1"


def build_family_aware_splits(
    matrix: dict[str, Any],
    *,
    within_design_id: str | None = None,
    within_source_family_prefixes: list[str] | None = None,
) -> dict[str, Any]:
    """Build deterministic within-family and leave-family-out split plans."""

    rows = sorted(matrix["rows"], key=lambda row: row["graph_id"])
    rows_by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        rows_by_family[row["design_id"]].append(row)

    splits: list[dict[str, Any]] = []
    if within_design_id:
        within_rows = rows_by_family.get(within_design_id, [])
        prefixes = within_source_family_prefixes
        if prefixes is None and within_design_id == "smcnr_se_2st_amp":
            prefixes = ["smcnr_sizing"]
        if prefixes:
            sizing_rows = [
                row for row in within_rows
                if any(
                    str(row.get("source_family", "")).startswith(prefix)
                    for prefix in prefixes
                )
            ]
            if sizing_rows:
                within_rows = sizing_rows
        if len(within_rows) < 4:
            raise ValueError(
                f"within_design_id {within_design_id!r} needs at least 4 rows; got {len(within_rows)}"
            )
        train_rows = [row for idx, row in enumerate(within_rows) if idx % 2 == 0]
        test_rows = [row for idx, row in enumerate(within_rows) if idx % 2 == 1]
        splits.append(
            _split_record(
                split_id=f"within_{within_design_id}_even_odd",
                protocol="within_family_even_odd",
                held_out_family=within_design_id,
                train_rows=train_rows,
                test_rows=test_rows,
            )
        )

    for family in sorted(rows_by_family):
        test_rows = rows_by_family[family]
        train_rows = [row for row in rows if row["design_id"] != family]
        if not train_rows or not test_rows:
            continue
        splits.append(
            _split_record(
                split_id=f"leave_family_out_{family}",
                protocol="leave_family_out",
                held_out_family=family,
                train_rows=train_rows,
                test_rows=test_rows,
            )
        )

    return {
        "schema_version": SPLIT_SCHEMA_VERSION,
        "matrix_schema": matrix["schema_version"],
        "feature_profile": matrix.get("feature_profile"),
        "counts": {
            "splits": len(splits),
            "within_family_splits": sum(1 for split in splits if split["protocol"] == "within_family_even_odd"),
            "leave_family_out_splits": sum(1 for split in splits if split["protocol"] == "leave_family_out"),
        },
        "within_source_family_prefixes": prefixes if within_design_id else [],
        "splits": splits,
    }


def evaluate_family_aware_baselines(
    matrix: dict[str, Any],
    split_plan: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate baseline models under the provided family-aware splits."""

    feature_names = list(matrix["feature_names"])
    target_names = list(matrix["target_names"])
    split_reports = [
        _evaluate_split(split, feature_names=feature_names, target_names=target_names)
        for split in split_plan["splits"]
    ]
    protocol_summary = _summarize_by_protocol(split_reports, target_names)
    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "matrix_schema": matrix["schema_version"],
        "split_schema": split_plan["schema_version"],
        "feature_profile": matrix.get("feature_profile", "unknown"),
        "feature_profile_description": matrix.get("feature_profile_description"),
        "excluded_features": matrix.get("excluded_features", []),
        "feature_names": feature_names,
        "target_names": target_names,
        "evaluation": {
            "protocols": ["within_family_even_odd", "leave_family_out"],
            "ridge_alpha": RIDGE_ALPHA,
            "scope": "family-aware baseline evaluation; still not a final model-quality claim",
        },
        "counts": {
            "splits": len(split_reports),
            "within_family_splits": split_plan["counts"]["within_family_splits"],
            "leave_family_out_splits": split_plan["counts"]["leave_family_out_splits"],
        },
        "split_reports": split_reports,
        "protocol_summary": protocol_summary,
        "warnings": [
            "within_family_even_odd measures local interpolation inside the chosen design family.",
            "leave_family_out measures cross-family transfer and is harsh when most held-out families have only one graph.",
            "SMCNR currently dominates controlled sizing variants; report protocol-specific metrics instead of one random-split score.",
        ],
    }


def write_family_aware_outputs(report: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write family-aware metrics, summary table, predictions table, and Markdown."""

    output_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = output_dir / "metrics.json"
    summary_path = output_dir / "summary.csv"
    predictions_path = output_dir / "predictions.csv"
    markdown_path = output_dir / "report.md"

    metrics_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_summary_csv(report, summary_path)
    _write_predictions_csv(report, predictions_path)
    markdown_path.write_text(_render_markdown(report), encoding="utf-8")
    return {
        "metrics_json": metrics_path,
        "summary_csv": summary_path,
        "predictions_csv": predictions_path,
        "markdown": markdown_path,
    }


def _split_record(
    *,
    split_id: str,
    protocol: str,
    held_out_family: str,
    train_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "split_id": split_id,
        "protocol": protocol,
        "held_out_family": held_out_family,
        "train_count": len(train_rows),
        "test_count": len(test_rows),
        "train_graph_ids": [row["graph_id"] for row in train_rows],
        "test_graph_ids": [row["graph_id"] for row in test_rows],
        "train_rows": train_rows,
        "test_rows": test_rows,
    }


def _evaluate_split(
    split: dict[str, Any],
    *,
    feature_names: list[str],
    target_names: list[str],
) -> dict[str, Any]:
    train_rows = list(split["train_rows"])
    test_rows = list(split["test_rows"])
    models = {
        "mean_baseline": _evaluate_mean(train_rows, test_rows, target_names),
        "nearest_neighbor": _evaluate_nearest(train_rows, test_rows, feature_names, target_names),
        "ridge_regression": _evaluate_ridge(train_rows, test_rows, feature_names, target_names),
    }
    return {
        "split_id": split["split_id"],
        "protocol": split["protocol"],
        "held_out_family": split["held_out_family"],
        "train_count": split["train_count"],
        "test_count": split["test_count"],
        "train_graph_ids": split["train_graph_ids"],
        "test_graph_ids": split["test_graph_ids"],
        "models": models,
    }


def _evaluate_mean(
    train_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
    target_names: list[str],
) -> dict[str, Any]:
    predicted = {
        target: _mean([row["targets"][target] for row in train_rows])
        for target in target_names
    }
    predictions = [
        _prediction(row, dict(predicted), target_names, nearest_graph_id=None)
        for row in test_rows
    ]
    return _split_model_report(predictions, target_names)


def _evaluate_nearest(
    train_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
    feature_names: list[str],
    target_names: list[str],
) -> dict[str, Any]:
    predictions = []
    for row in test_rows:
        nearest = _nearest_train_row(row, train_rows, feature_names)
        predicted = dict(nearest["targets"])
        predictions.append(
            _prediction(row, predicted, target_names, nearest_graph_id=nearest["graph_id"])
        )
    return _split_model_report(predictions, target_names)


def _evaluate_ridge(
    train_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
    feature_names: list[str],
    target_names: list[str],
) -> dict[str, Any]:
    predictions = []
    weights_by_target = {
        target: _fit_ridge(train_rows, feature_names, target, RIDGE_ALPHA)
        for target in target_names
    }
    for row in test_rows:
        vector = _standardized_vector_for_row(row, train_rows, feature_names)
        predicted = {
            target: _dot(weights, [1.0] + vector)
            for target, weights in weights_by_target.items()
        }
        predictions.append(_prediction(row, predicted, target_names, nearest_graph_id=None))
    report = _split_model_report(predictions, target_names)
    report["ridge_alpha"] = RIDGE_ALPHA
    return report


def _nearest_train_row(
    test_row: dict[str, Any],
    train_rows: list[dict[str, Any]],
    feature_names: list[str],
) -> dict[str, Any]:
    test_vector = _standardized_vector_for_row(test_row, train_rows, feature_names)
    best_row: dict[str, Any] | None = None
    best_distance: float | None = None
    for row in train_rows:
        vector = _standardized_vector_for_row(row, train_rows, feature_names)
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(test_vector, vector, strict=True)))
        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_row = row
    if best_row is None:
        raise ValueError("nearest-neighbor model requires at least one training row")
    return best_row


def _split_model_report(predictions: list[dict[str, Any]], target_names: list[str]) -> dict[str, Any]:
    return {
        "sample_count": len(predictions),
        "metrics": {
            target: _metrics([prediction["absolute_error"][target] for prediction in predictions])
            for target in target_names
        },
        "predictions": predictions,
    }


def _summarize_by_protocol(
    split_reports: list[dict[str, Any]],
    target_names: list[str],
) -> dict[str, Any]:
    protocol_to_predictions: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for split in split_reports:
        for model_name, model in split["models"].items():
            protocol_to_predictions[split["protocol"]][model_name].extend(model["predictions"])

    summary: dict[str, Any] = {}
    for protocol, model_predictions in sorted(protocol_to_predictions.items()):
        summary[protocol] = {
            "sample_count": max((len(predictions) for predictions in model_predictions.values()), default=0),
            "models": {
                model_name: _split_model_report(predictions, target_names)
                for model_name, predictions in sorted(model_predictions.items())
            },
        }
    return summary


def _write_summary_csv(report: dict[str, Any], path: Path) -> None:
    fields = [
        "protocol",
        "model",
        "target",
        "sample_count",
        "mae",
        "max_abs_error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for protocol, protocol_report in report["protocol_summary"].items():
            for model_name, model in protocol_report["models"].items():
                for target in report["target_names"]:
                    metrics = model["metrics"][target]
                    writer.writerow(
                        {
                            "protocol": protocol,
                            "model": model_name,
                            "target": target,
                            "sample_count": model["sample_count"],
                            "mae": metrics["mae"],
                            "max_abs_error": metrics["max_abs_error"],
                        }
                    )


def _write_predictions_csv(report: dict[str, Any], path: Path) -> None:
    fields = [
        "protocol",
        "split_id",
        "held_out_family",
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
        for split in report["split_reports"]:
            for model_name, model in split["models"].items():
                for prediction in model["predictions"]:
                    for target in report["target_names"]:
                        writer.writerow(
                            {
                                "protocol": split["protocol"],
                                "split_id": split["split_id"],
                                "held_out_family": split["held_out_family"],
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
        "# Family-aware parasitic graph evaluation",
        "",
        f"- schema_version: `{report['schema_version']}`",
        f"- feature_profile: `{report['feature_profile']}`",
        f"- splits: {report['counts']['splits']}",
        f"- within_family_splits: {report['counts']['within_family_splits']}",
        f"- leave_family_out_splits: {report['counts']['leave_family_out_splits']}",
        "",
        "## Protocol summary",
        "",
        "| protocol | model | target | samples | MAE | max abs error |",
        "|---|---|---|---:|---:|---:|",
    ]
    for protocol, protocol_report in report["protocol_summary"].items():
        for model_name, model in protocol_report["models"].items():
            for target in report["target_names"]:
                metrics = model["metrics"][target]
                lines.append(
                    f"| {protocol} | {model_name} | {target} | {model['sample_count']} | "
                    f"{metrics['mae']:.6g} | {metrics['max_abs_error']:.6g} |"
                )
    lines.extend(["", "## Split inventory", ""])
    lines.extend(["| protocol | split | held-out family | train | test |", "|---|---|---|---:|---:|"])
    for split in report["split_reports"]:
        lines.append(
            f"| {split['protocol']} | `{split['split_id']}` | `{split['held_out_family']}` | "
            f"{split['train_count']} | {split['test_count']} |"
        )
    lines.extend(["", "## Warnings", ""])
    for warning in report["warnings"]:
        lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graphs-jsonl", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument(
        "--feature-profile",
        choices=sorted(FEATURE_PROFILES),
        default=DEFAULT_FEATURE_PROFILE,
    )
    parser.add_argument("--within-design-id", default="smcnr_se_2st_amp")
    parser.add_argument(
        "--within-source-family-prefix",
        action="append",
        dest="within_source_family_prefixes",
        default=None,
        help=(
            "Restrict the within-family split to source_family values with this prefix. "
            "Repeat for multiple prefixes. Defaults to smcnr_sizing for smcnr_se_2st_amp."
        ),
    )
    args = parser.parse_args()

    graphs = load_graph_jsonl(args.graphs_jsonl)
    matrix = build_feature_matrix(graphs, feature_profile=args.feature_profile)
    split_plan = build_family_aware_splits(
        matrix,
        within_design_id=args.within_design_id,
        within_source_family_prefixes=args.within_source_family_prefixes,
    )
    report = evaluate_family_aware_baselines(matrix, split_plan)
    outputs = write_family_aware_outputs(report, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
