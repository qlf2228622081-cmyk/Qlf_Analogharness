"""Build a DFCFC2 trusted parasitic corpus directly from pcs-harness runs."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from tools.analog_harness.grpo_trusted_parasitic_dataset import (
    _node_features,
    _observations,
    _output_node,
    _sizing,
)
from tools.analog_harness.parasitic_raw_spice_graph_edges import (
    parse_raw_spice_capacitor_edges,
)


SCHEMA_VERSION = "dfcfc2_trusted_parasitic_corpus.v1"
STATS_SCHEMA_VERSION = "dfcfc2_parasitic_statistics.v1"
BASELINE_SCHEMA_VERSION = "dfcfc2_sizing_parasitic_baseline.v1"
TARGETS = ("capacitor_count_positive", "total_cap_ff", "output_node_incident_cap_ff")
RIDGE_ALPHA = 1.0
EXCLUDED_PATH_PARTS = {
    "trusted_parasitic_dataset",
    "parasitic_modeling",
}


def build_dfcfc2_trusted_corpus(harness_generated_root: Path) -> dict[str, Any]:
    """Collect DFCFC2 L6 pcs-harness candidates with trustworthy raw PEX labels."""

    root = harness_generated_root.resolve()
    source_l6_records = 0
    rejected: list[dict[str, Any]] = []
    samples: list[dict[str, Any]] = []
    capacitor_edges: list[dict[str, Any]] = []
    node_features: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    for state_path in sorted(root.rglob("state.json")):
        if _is_excluded_state_path(state_path):
            continue
        state = json.loads(state_path.read_text(encoding="utf-8", errors="ignore"))
        if not _is_dfcfc2_state(state_path, state):
            continue
        if state.get("closure_level") != "L6_post_layout_pvt":
            continue
        source_l6_records += 1
        batch = _batch_name(root, state_path)
        sample_id = _sample_id(root, state_path)
        reasons = _rejection_reasons(state_path, state)
        raw_pex = _first_parseable_raw_pex(state_path, state)
        if raw_pex is None:
            reasons.append("raw_pex_missing_or_unparseable")
        sizing = None
        if "sizing_lineage_missing" not in reasons:
            sizing = _sizing(state)
        if reasons:
            rejected.append(
                {
                    "sample_id": sample_id,
                    "batch": batch,
                    "state_path": str(state_path),
                    "reasons": sorted(set(reasons)),
                }
            )
            continue

        assert raw_pex is not None
        assert sizing is not None
        raw_hash = _sha256_file(raw_pex)
        sizing_hash = _sha256_text(json.dumps(sizing["values"], sort_keys=True, separators=(",", ":")))
        key = (sizing_hash, raw_hash)
        if key in seen_keys:
            rejected.append(
                {
                    "sample_id": sample_id,
                    "batch": batch,
                    "state_path": str(state_path),
                    "reasons": ["duplicate_sizing_raw_pex"],
                }
            )
            continue
        seen_keys.add(key)

        parsed = parse_raw_spice_capacitor_edges(
            raw_pex,
            design_id=state.get("design_id") or "leung_dfcfc2_pin_3",
            candidate_id=state.get("candidate_id") or state_path.parent.name,
        )
        edges = []
        for edge in parsed["edges"]:
            row = dict(edge)
            row["sample_id"] = sample_id
            row["batch"] = batch
            row["raw_spice_path_reported"] = str(raw_pex)
            edges.append(row)
        nodes = _node_features(sample_id, edges)
        output_node = _output_node(state)
        output_cap = sum(
            float(edge["capacitance_ff"])
            for edge in edges
            if output_node in (edge["node_1"], edge["node_2"])
        )
        summary = parsed["summary"]
        sample = {
            "sample_id": sample_id,
            "batch": batch,
            "run_id": _run_id(state_path),
            "candidate_id": state.get("candidate_id") or state_path.parent.name,
            "design_id": state.get("design_id") or "leung_dfcfc2_pin_3",
            "closure_level": state.get("closure_level"),
            "sizing": sizing,
            "graph": {
                "edge_count_all": summary["edge_count_all"],
                "edge_count_positive": summary["edge_count_positive"],
                "edge_count_zero": summary["edge_count_zero"],
                "node_count": summary["node_count"],
                "power_edge_count": summary["power_edge_count"],
                "signal_edge_count": summary["signal_edge_count"],
                "source_type": "raw_spice_direct_capacitor_table",
            },
            "targets": {
                "capacitor_count_all": summary["edge_count_all"],
                "capacitor_count_positive": summary["edge_count_positive"],
                "capacitor_count_zero": summary["edge_count_zero"],
                "total_cap_ff": summary["total_cap_ff"],
                "max_cap_ff": summary["max_cap_ff"],
                "mean_positive_cap_ff": summary["mean_positive_cap_ff"],
                "output_node": output_node,
                "output_node_incident_cap_ff": round(output_cap, 9),
                "explicit_resistor_count": 0,
            },
            "trust": {
                "sizing_lineage_pass": True,
                "drc_pass": True,
                "connectivity_lvs_pass": True,
                "raw_pex_parseable": bool(edges),
                "verification_scope": state.get("verification_scope") or "mos_only_projection",
                "native_passive_signoff": False,
                "property_level_signoff": False,
            },
            "observations": _observations(state),
            "provenance": {
                "state_path": str(state_path),
                "state_sha256": _sha256_file(state_path),
                "raw_pex": str(raw_pex),
                "raw_pex_sha256": raw_hash,
                "sizing_sha256": sizing_hash,
            },
        }
        samples.append(sample)
        capacitor_edges.extend(edges)
        node_features.extend(nodes)

    samples.sort(key=lambda item: item["sample_id"])
    capacitor_edges.sort(key=lambda item: (item["sample_id"], item["raw_line_number"]))
    node_features.sort(key=lambda item: (item["sample_id"], item["node"]))
    rejected.sort(key=lambda item: item["sample_id"])
    action_dims = {len(sample["sizing"]["values"]) for sample in samples}
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "DFCFC2 pcs-harness L6 sizing to trusted MOS-only raw PEX capacitor graph",
        "source_root": str(root),
        "label_contract": {
            "required": ["sizing_lineage", "drc_pass", "connectivity_lvs_pass", "parseable_raw_pex"],
            "observation_only": ["pm", "reward", "pre_layout_sim", "pvt", "post_layout_performance"],
            "verification_scope": "mos_only_projection",
            "limitations": [
                "Connectivity evidence only; no property-level or native-passive signoff.",
                "Raw PEX files contain capacitor elements but no explicit resistor elements.",
            ],
        },
        "counts": {
            "source_l6_records": source_l6_records,
            "samples": len(samples),
            "rejected_l6_records": len(rejected),
            "unique_sizing_raw_pairs": len(seen_keys),
            "sizing_dimension": next(iter(action_dims), 0),
            "capacitor_edges_all": len(capacitor_edges),
            "capacitor_edges_positive": sum(not edge["is_zero"] for edge in capacitor_edges),
            "capacitor_edges_zero": sum(edge["is_zero"] for edge in capacitor_edges),
            "node_records": len(node_features),
            "explicit_resistor_edges": 0,
        },
        "batch_counts": dict(sorted(Counter(sample["batch"] for sample in samples).items())),
        "rejection_summary": _rejection_summary(rejected),
        "rejected_l6_records": rejected,
        "samples": samples,
        "capacitor_edges": capacitor_edges,
        "node_features": node_features,
    }


def write_dfcfc2_corpus_outputs(
    dataset: dict[str, Any], output_dir: Path, *, create_archive: bool = True
) -> dict[str, Any]:
    """Write corpus tables, statistics, baseline reports, checksums, and archive."""

    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"refusing non-empty output directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "dataset.json").write_text(
        json.dumps(dataset, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_samples_jsonl(dataset["samples"], dataset["capacitor_edges"], dataset["node_features"], output_dir)
    _write_samples_csv(dataset["samples"], output_dir / "samples.csv")
    _write_csv(dataset["capacitor_edges"], output_dir / "capacitor_edges.csv")
    _write_csv(dataset["node_features"], output_dir / "node_features.csv")
    stats = build_statistics(dataset)
    (output_dir / "statistics.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (output_dir / "STATISTICS.md").write_text(_statistics_markdown(stats), encoding="utf-8")
    baseline = build_sizing_baseline(dataset)
    _write_baseline_outputs(baseline, output_dir / "baseline")
    (output_dir / "README.md").write_text(_readme(dataset), encoding="utf-8")
    (output_dir / "AUDIT_REPORT.json").write_text(
        json.dumps(_audit_report(dataset), indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_checksums(output_dir)
    archive = _make_archive(output_dir) if create_archive else None
    return {
        "output_dir": output_dir,
        "archive": archive,
        "archive_sha256": _sha256_file(archive) if archive else None,
        "counts": dataset["counts"],
    }


def build_statistics(dataset: dict[str, Any]) -> dict[str, Any]:
    samples = dataset["samples"]
    sizing_names = samples[0]["sizing"]["names"] if samples else []
    return {
        "schema_version": STATS_SCHEMA_VERSION,
        "counts": dataset["counts"],
        "batch_counts": dataset.get("batch_counts", {}),
        "target_ranges": {
            target: _range([float(sample["targets"][target]) for sample in samples])
            for target in TARGETS
        },
        "sizing_ranges": {
            name: _range([float(sample["sizing"]["by_name"][name]) for sample in samples])
            for name in sizing_names
        },
        "normalized_sizing_ranges": {
            name: _range([float(sample["sizing"]["normalized_by_name"][name]) for sample in samples])
            for name in sizing_names
        },
        "top_output_node_cap_samples": [
            {
                "sample_id": sample["sample_id"],
                "output_node_incident_cap_ff": sample["targets"]["output_node_incident_cap_ff"],
                "total_cap_ff": sample["targets"]["total_cap_ff"],
            }
            for sample in sorted(
                samples,
                key=lambda item: float(item["targets"]["output_node_incident_cap_ff"]),
                reverse=True,
            )[:10]
        ],
    }


def build_sizing_baseline(dataset: dict[str, Any]) -> dict[str, Any]:
    rows = [_baseline_row(sample) for sample in dataset["samples"]]
    feature_names = dataset["samples"][0]["sizing"]["names"] if dataset["samples"] else []
    models = {
        "mean_baseline": _mean_model(rows),
        "nearest_neighbor": _nearest_model(rows, feature_names),
        "ridge_regression": _ridge_model(rows, feature_names, alpha=RIDGE_ALPHA),
    }
    return {
        "schema_version": BASELINE_SCHEMA_VERSION,
        "dataset_schema": dataset["schema_version"],
        "evaluation": {
            "protocol": "leave_one_out",
            "sample_count": len(rows),
            "feature_source": "physical_sizing_values",
            "ridge_alpha": RIDGE_ALPHA,
            "scope": "first-pass baseline; not a final model-quality claim",
        },
        "feature_names": list(feature_names),
        "target_names": list(TARGETS),
        "training_rows": rows,
        "models": models,
        "warnings": [
            "This baseline only tests whether physical sizing values carry learnable signal for capacitor summaries.",
            "Post-layout performance remains observation-only and is not used as a training target.",
            "Raw PEX labels currently contain capacitor elements but no explicit resistor elements.",
        ],
    }


def _baseline_row(sample: dict[str, Any]) -> dict[str, Any]:
    return {
        "sample_id": sample["sample_id"],
        "features": {
            name: float(sample["sizing"]["by_name"][name])
            for name in sample["sizing"]["names"]
        },
        "targets": {target: float(sample["targets"][target]) for target in TARGETS},
    }


def _is_excluded_state_path(path: Path) -> bool:
    lowered = str(path).lower()
    return any(part in lowered for part in EXCLUDED_PATH_PARTS)


def _is_dfcfc2_state(path: Path, state: dict[str, Any]) -> bool:
    haystack = " ".join(
        str(value)
        for value in [
            path,
            state.get("design_id"),
            state.get("top_cell"),
            state.get("circuit_kind"),
        ]
    ).lower()
    return "dfcfc2" in haystack


def _batch_name(root: Path, state_path: Path) -> str:
    rel = state_path.relative_to(root)
    return rel.parts[0] if rel.parts else "<unknown>"


def _sample_id(root: Path, state_path: Path) -> str:
    rel = state_path.relative_to(root)
    if "runs" in rel.parts:
        idx = rel.parts.index("runs")
        return "/".join((rel.parts[0], rel.parts[idx + 1], rel.parts[idx + 2]))
    return str(state_path.parent.relative_to(root))


def _run_id(state_path: Path) -> str:
    parts = state_path.parts
    if "runs" in parts:
        return parts[parts.index("runs") + 1]
    return state_path.parent.parent.name


def _rejection_reasons(state_path: Path, state: dict[str, Any]) -> list[str]:
    reasons = []
    if not _has_sizing_lineage(state):
        reasons.append("sizing_lineage_missing")
    if not _layout_gate(state, "drc"):
        reasons.append("drc_not_pass")
    if not _layout_gate(state, "lvs"):
        reasons.append("connectivity_lvs_not_pass")
    return reasons


def _has_sizing_lineage(state: dict[str, Any]) -> bool:
    try:
        _sizing(state)
    except Exception:
        return False
    return True


def _layout_gate(state: dict[str, Any], gate: str) -> bool:
    for evidence in state.get("evidence", []) or []:
        if evidence.get("stage") != "layout_verification":
            continue
        merged = {}
        merged.update(evidence.get("metrics") or {})
        merged.update(evidence.get("artifacts") or {})
        merged.update(evidence.get("physical_feedback") or {})
        if gate == "drc" and str(merged.get("drc_count", "")).strip() in {"0", "0.0"}:
            return True
        if gate == "lvs" and str(merged.get("lvs_match", "")).strip().lower() in {
            "yes",
            "true",
            "pass",
            "match",
            "matched",
        }:
            return True
    return False


def _first_parseable_raw_pex(state_path: Path, state: dict[str, Any]) -> Path | None:
    for path in _raw_pex_candidates(state_path, state):
        try:
            parsed = parse_raw_spice_capacitor_edges(
                path,
                design_id=state.get("design_id") or "leung_dfcfc2_pin_3",
                candidate_id=state.get("candidate_id") or state_path.parent.name,
            )
        except Exception:
            continue
        if parsed["summary"]["edge_count_positive"] > 0:
            return path
    return None


def _raw_pex_candidates(state_path: Path, state: dict[str, Any]) -> list[Path]:
    paths = []
    for evidence in state.get("evidence", []) or []:
        for key, value in (evidence.get("artifacts") or {}).items():
            if isinstance(value, str) and (
                "raw_extracted_netlist" in key
                or ("raw" in key.lower() and "spice" in value.lower())
            ):
                paths.append(value)
    for key, value in (state.get("artifacts") or {}).items():
        if isinstance(value, str) and (
            "raw_extracted_netlist" in key
            or ("raw" in key.lower() and "spice" in value.lower())
        ):
            paths.append(value)
    paths.extend(str(path) for path in state_path.parent.glob("layout/*extracted.raw.spice"))
    paths.extend(str(path) for path in state_path.parent.glob("layout/*raw*.spice"))
    resolved: list[Path] = []
    seen: set[str] = set()
    for raw in paths:
        if raw in seen:
            continue
        seen.add(raw)
        path = Path(raw)
        if path.exists():
            resolved.append(path)
    return resolved


def _rejection_summary(rejected: list[dict[str, Any]]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for row in rejected:
        counts.update(row["reasons"])
    return dict(sorted(counts.items()))


def _write_samples_jsonl(
    samples: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    nodes: list[dict[str, Any]],
    output_dir: Path,
) -> None:
    edges_by_sample = _group_by_sample(edges)
    nodes_by_sample = _group_by_sample(nodes)
    with (output_dir / "samples.jsonl").open("w", encoding="utf-8") as handle:
        for sample in samples:
            row = dict(sample)
            row["capacitor_edges"] = edges_by_sample.get(sample["sample_id"], [])
            row["node_features"] = nodes_by_sample.get(sample["sample_id"], [])
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _write_samples_csv(samples: list[dict[str, Any]], path: Path) -> None:
    sizing_names = samples[0]["sizing"]["names"] if samples else []
    fields = [
        "sample_id",
        "batch",
        "run_id",
        "candidate_id",
        "design_id",
        "closure_level",
        "capacitor_count_all",
        "capacitor_count_positive",
        "total_cap_ff",
        "output_node",
        "output_node_incident_cap_ff",
        "verification_scope",
    ] + [f"sizing::{name}" for name in sizing_names] + [f"normalized::{name}" for name in sizing_names]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for sample in samples:
            row = {
                "sample_id": sample["sample_id"],
                "batch": sample["batch"],
                "run_id": sample["run_id"],
                "candidate_id": sample["candidate_id"],
                "design_id": sample["design_id"],
                "closure_level": sample["closure_level"],
                "capacitor_count_all": sample["targets"]["capacitor_count_all"],
                "capacitor_count_positive": sample["targets"]["capacitor_count_positive"],
                "total_cap_ff": sample["targets"]["total_cap_ff"],
                "output_node": sample["targets"]["output_node"],
                "output_node_incident_cap_ff": sample["targets"]["output_node_incident_cap_ff"],
                "verification_scope": sample["trust"]["verification_scope"],
            }
            row.update({f"sizing::{name}": value for name, value in sample["sizing"]["by_name"].items()})
            row.update(
                {f"normalized::{name}": value for name, value in sample["sizing"]["normalized_by_name"].items()}
            )
            writer.writerow(row)


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _write_baseline_outputs(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir()
    (output_dir / "metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_baseline_matrix(report, output_dir / "train_matrix.csv")
    _write_baseline_predictions(report, output_dir / "predictions.csv")
    (output_dir / "report.md").write_text(_baseline_markdown(report), encoding="utf-8")


def _write_baseline_matrix(report: dict[str, Any], path: Path) -> None:
    rows = report["training_rows"]
    fields = ["sample_id"] + report["feature_names"] + report["target_names"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({"sample_id": row["sample_id"], **row["features"], **row["targets"]})


def _write_baseline_predictions(report: dict[str, Any], path: Path) -> None:
    fields = ["model", "sample_id", "target", "actual", "predicted", "error", "absolute_error"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for model_name, model in report["models"].items():
            for pred in model["predictions"]:
                for target in report["target_names"]:
                    writer.writerow(
                        {
                            "model": model_name,
                            "sample_id": pred["sample_id"],
                            "target": target,
                            "actual": pred["actual"][target],
                            "predicted": pred["predicted"][target],
                            "error": pred["error"][target],
                            "absolute_error": pred["absolute_error"][target],
                        }
                    )


def _mean_model(rows: list[dict[str, Any]]) -> dict[str, Any]:
    predictions = []
    for idx, row in enumerate(rows):
        train = rows[:idx] + rows[idx + 1 :]
        predicted = {target: _mean([item["targets"][target] for item in train]) for target in TARGETS}
        predictions.append(_prediction(row, predicted))
    return _model_report(predictions)


def _nearest_model(rows: list[dict[str, Any]], feature_names: list[str]) -> dict[str, Any]:
    predictions = []
    normalized = _standardize_rows(rows, feature_names)
    for idx, row in enumerate(rows):
        nearest_idx = _nearest_index(idx, normalized)
        predicted = dict(rows[nearest_idx]["targets"]) if nearest_idx is not None else {target: 0.0 for target in TARGETS}
        predictions.append(_prediction(row, predicted))
    return _model_report(predictions)


def _ridge_model(rows: list[dict[str, Any]], feature_names: list[str], *, alpha: float) -> dict[str, Any]:
    predictions = []
    for idx, row in enumerate(rows):
        train = rows[:idx] + rows[idx + 1 :]
        predicted = {}
        for target in TARGETS:
            weights = _fit_ridge(train, feature_names, target, alpha)
            vector = _standardized_vector_for_row(row, train, feature_names)
            predicted[target] = _dot(weights, [1.0] + vector)
        predictions.append(_prediction(row, predicted))
    report = _model_report(predictions)
    report["ridge_alpha"] = alpha
    return report


def _prediction(row: dict[str, Any], predicted: dict[str, float]) -> dict[str, Any]:
    actual = {target: row["targets"][target] for target in TARGETS}
    error = {target: predicted[target] - actual[target] for target in TARGETS}
    return {
        "sample_id": row["sample_id"],
        "actual": actual,
        "predicted": predicted,
        "error": error,
        "absolute_error": {target: abs(value) for target, value in error.items()},
    }


def _model_report(predictions: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "sample_count": len(predictions),
        "metrics": {
            target: _metrics([item["absolute_error"][target] for item in predictions])
            for target in TARGETS
        },
        "predictions": predictions,
    }


def _standardize_rows(rows: list[dict[str, Any]], feature_names: list[str]) -> list[list[float]]:
    return [_standardized_vector_for_row(row, rows, feature_names) for row in rows]


def _standardized_vector_for_row(
    row: dict[str, Any], reference_rows: list[dict[str, Any]], feature_names: list[str]
) -> list[float]:
    means = {
        name: _mean([item["features"].get(name, 0.0) for item in reference_rows])
        for name in feature_names
    }
    stds = {
        name: _std([item["features"].get(name, 0.0) for item in reference_rows]) or 1.0
        for name in feature_names
    }
    return [(row["features"].get(name, 0.0) - means[name]) / stds[name] for name in feature_names]


def _nearest_index(current_idx: int, normalized: list[list[float]]) -> int | None:
    best_idx = None
    best_distance = None
    for idx, features in enumerate(normalized):
        if idx == current_idx:
            continue
        distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(normalized[current_idx], features, strict=True)))
        if best_distance is None or distance < best_distance:
            best_idx = idx
            best_distance = distance
    return best_idx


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


def _audit_report(dataset: dict[str, Any]) -> dict[str, Any]:
    samples = dataset["samples"]
    return {
        "schema_version": "dfcfc2_trusted_parasitic_corpus_audit.v1",
        "trusted_dataset": {
            "samples": len(samples),
            "unique_sample_ids": len({sample["sample_id"] for sample in samples}),
            "unique_sizing_raw_pairs": len(
                {
                    (
                        sample["provenance"]["sizing_sha256"],
                        sample["provenance"]["raw_pex_sha256"],
                    )
                    for sample in samples
                }
            ),
            "unique_raw_pex_hashes": len({sample["provenance"]["raw_pex_sha256"] for sample in samples}),
            "all_four_physical_gates_pass": all(
                sample["trust"]["sizing_lineage_pass"]
                and sample["trust"]["drc_pass"]
                and sample["trust"]["connectivity_lvs_pass"]
                and sample["trust"]["raw_pex_parseable"]
                for sample in samples
            ),
            "closure_levels": sorted({sample["closure_level"] for sample in samples}),
            "verification_scopes": sorted({sample["trust"]["verification_scope"] for sample in samples}),
            "counts": dataset["counts"],
            "batch_counts": dataset["batch_counts"],
            "rejection_summary": dataset["rejection_summary"],
        },
    }


def _statistics_markdown(stats: dict[str, Any]) -> str:
    lines = [
        "# DFCFC2 parasitic statistics",
        "",
        f"- samples: {stats['counts']['samples']}",
        f"- source_l6_records: {stats['counts']['source_l6_records']}",
        f"- rejected_l6_records: {stats['counts']['rejected_l6_records']}",
        f"- capacitor_edges_all: {stats['counts']['capacitor_edges_all']}",
        "",
        "## Target ranges",
        "",
        "| target | min | mean | max |",
        "|---|---:|---:|---:|",
    ]
    for target, values in stats["target_ranges"].items():
        lines.append(f"| {target} | {values['min']:.6g} | {values['mean']:.6g} | {values['max']:.6g} |")
    lines.extend(["", "## Batch counts", ""])
    for batch, count in stats["batch_counts"].items():
        lines.append(f"- {batch}: {count}")
    lines.append("")
    return "\n".join(lines)


def _baseline_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# DFCFC2 sizing-to-parasitic baseline",
        "",
        f"- schema_version: `{report['schema_version']}`",
        f"- protocol: `{report['evaluation']['protocol']}`",
        f"- sample_count: {report['evaluation']['sample_count']}",
        f"- feature_source: `{report['evaluation']['feature_source']}`",
        "",
        "## Metrics",
        "",
        "| model | target | MAE | max abs error |",
        "|---|---|---:|---:|",
    ]
    for model_name, model in report["models"].items():
        for target in report["target_names"]:
            metric = model["metrics"][target]
            lines.append(f"| {model_name} | {target} | {metric['mae']:.6g} | {metric['max_abs_error']:.6g} |")
    lines.extend(["", "## Warnings", ""])
    for warning in report["warnings"]:
        lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def _readme(dataset: dict[str, Any]) -> str:
    counts = dataset["counts"]
    return (
        "# DFCFC2 trusted parasitic corpus v3\n\n"
        f"- Samples: **{counts['samples']}**\n"
        f"- Source L6 records scanned: **{counts['source_l6_records']}**\n"
        f"- Rejected L6 records: **{counts['rejected_l6_records']}**\n"
        f"- Sizing dimension: **{counts['sizing_dimension']}**\n"
        f"- Capacitor edges: **{counts['capacitor_edges_all']}** "
        f"({counts['capacitor_edges_positive']} positive, {counts['capacitor_edges_zero']} zero)\n"
        f"- Explicit resistor edges: **{counts['explicit_resistor_edges']}**\n\n"
        "Admission gates: sizing lineage, DRC=0, connectivity LVS, and parseable raw PEX. "
        "PM, reward, pre-layout simulation, PVT, and post-layout performance are recorded but do not decide admission.\n\n"
        "Scope: `mos_only_projection`. The corpus is suitable for capacitance summary and capacitor-graph modeling. "
        "It is not an RC joint-label dataset because explicit resistor elements are absent from the raw PEX labels.\n"
    )


def _write_checksums(output_dir: Path) -> None:
    lines = []
    for path in sorted(output_dir.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            lines.append(f"{_sha256_file(path)}  {path.relative_to(output_dir).as_posix()}")
    (output_dir / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _make_archive(output_dir: Path) -> Path:
    archive = output_dir.parent / f"{output_dir.name}.tar.gz"
    with archive.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as bundle:
                for path in [output_dir] + sorted(output_dir.rglob("*")):
                    arcname = Path(output_dir.name) / path.relative_to(output_dir)
                    info = bundle.gettarinfo(str(path), arcname.as_posix())
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mtime = 0
                    if info.isfile():
                        with path.open("rb") as stream:
                            bundle.addfile(info, stream)
                    else:
                        bundle.addfile(info)
    return archive


def _write_csv_if_rows(rows: list[dict[str, Any]], path: Path) -> None:
    if rows:
        _write_csv(rows, path)
    else:
        path.write_text("\n", encoding="utf-8")


def _group_by_sample(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["sample_id"]].append(row)
    return grouped


def _range(values: list[float]) -> dict[str, float]:
    return {
        "min": min(values) if values else 0.0,
        "mean": _mean(values),
        "max": max(values) if values else 0.0,
    }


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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness-generated-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--no-archive", action="store_true")
    args = parser.parse_args()
    dataset = build_dfcfc2_trusted_corpus(args.harness_generated_root)
    outputs = write_dfcfc2_corpus_outputs(dataset, args.output_dir, create_archive=not args.no_archive)
    print(
        json.dumps(
            {
                "counts": outputs["counts"],
                "output_dir": str(outputs["output_dir"]),
                "archive": str(outputs["archive"]) if outputs["archive"] else None,
                "archive_sha256": outputs["archive_sha256"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
