"""Summarize parasitic graph-training feature-profile metrics."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_profile_comparison.v1"
PROFILE_ORDER = ("no_total_cap_leakage", "structure_only", "leaky_smoke_test")


def discover_profile_metrics(profile_root: Path) -> dict[str, Path]:
    """Return ``feature_profile -> metrics.json`` for generated profile reports."""

    profile_root = profile_root.resolve()
    metric_paths: dict[str, Path] = {}
    for metrics_path in sorted(profile_root.glob("*/metrics.json")):
        data = json.loads(metrics_path.read_text(encoding="utf-8"))
        profile = data.get("feature_profile") or metrics_path.parent.name
        metric_paths[profile] = metrics_path
    if not metric_paths:
        raise ValueError(f"no profile metrics found under {profile_root}")
    return metric_paths


def build_profile_comparison(metric_paths: dict[str, Path]) -> dict[str, Any]:
    """Build a flat profile/model/target comparison table."""

    reports = {
        profile: json.loads(path.read_text(encoding="utf-8"))
        for profile, path in metric_paths.items()
    }
    rows: list[dict[str, Any]] = []
    for profile in _ordered_profiles(reports):
        report = reports[profile]
        feature_names = report.get("feature_names", [])
        excluded_features = report.get("excluded_features", [])
        for model_name, model in report.get("models", {}).items():
            for target, metrics in model.get("metrics", {}).items():
                rows.append(
                    {
                        "feature_profile": profile,
                        "model": model_name,
                        "target": target,
                        "mae": float(metrics.get("mae") or 0.0),
                        "max_abs_error": float(metrics.get("max_abs_error") or 0.0),
                        "sample_count": int(model.get("sample_count") or report.get("evaluation", {}).get("sample_count") or 0),
                        "feature_count": len(feature_names),
                        "excluded_feature_count": len(excluded_features),
                        "metrics_path": str(metric_paths[profile]),
                    }
                )
    return {
        "schema_version": SCHEMA_VERSION,
        "counts": {
            "profiles": len(reports),
            "rows": len(rows),
            "profiles_by_default_order": _ordered_profiles(reports),
        },
        "rows": rows,
        "notes": [
            "leaky_smoke_test is for pipeline smoke checks and includes direct total-cap leakage.",
            "no_total_cap_leakage is the default research profile.",
            "structure_only isolates topology/count signal by removing all capacitance value features.",
        ],
    }


def write_profile_comparison(comparison: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON, CSV, and Markdown comparison outputs."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "profile_comparison.json"
    csv_path = output_dir / "profile_comparison.csv"
    markdown_path = output_dir / "profile_comparison.md"
    json_path.write_text(json.dumps(comparison, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_csv(comparison["rows"], csv_path)
    markdown_path.write_text(_render_markdown(comparison), encoding="utf-8")
    return {"json": json_path, "csv": csv_path, "markdown": markdown_path}


def _ordered_profiles(reports: dict[str, Any]) -> list[str]:
    known = [profile for profile in PROFILE_ORDER if profile in reports]
    extra = sorted(profile for profile in reports if profile not in PROFILE_ORDER)
    return known + extra


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    fields = [
        "feature_profile",
        "model",
        "target",
        "mae",
        "max_abs_error",
        "sample_count",
        "feature_count",
        "excluded_feature_count",
        "metrics_path",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _render_markdown(comparison: dict[str, Any]) -> str:
    lines = [
        "# Parasitic feature-profile comparison",
        "",
        f"- schema_version: `{comparison['schema_version']}`",
        f"- profiles: {comparison['counts']['profiles']}",
        f"- rows: {comparison['counts']['rows']}",
        "",
        "## Metrics",
        "",
        "| profile | model | target | MAE | max abs error | features | excluded |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for row in comparison["rows"]:
        lines.append(
            f"| {row['feature_profile']} | {row['model']} | {row['target']} | "
            f"{row['mae']:.6g} | {row['max_abs_error']:.6g} | "
            f"{row['feature_count']} | {row['excluded_feature_count']} |"
        )
    lines.extend(["", "## Notes", ""])
    for note in comparison["notes"]:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile-root", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    comparison = build_profile_comparison(discover_profile_metrics(args.profile_root))
    outputs = write_profile_comparison(comparison, args.output_dir)
    print(json.dumps({name: str(path) for name, path in outputs.items()}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
