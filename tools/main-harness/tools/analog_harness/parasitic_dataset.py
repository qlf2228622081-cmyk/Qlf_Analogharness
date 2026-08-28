"""Build a compact, structured parasitic-modeling dataset from PCS baselines."""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "parasitic_baseline_dataset.v1"

STAGE2_BASELINES: tuple[tuple[str, str], ...] = (
    (
        "smcnr_se_2st_amp",
        "generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/state.json",
    ),
    (
        "fan_smc_pin_3",
        "generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/state.json",
    ),
    (
        "leung_nmcf_pin_3",
        "generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/state.json",
    ),
)

STAGE3_BASELINES: tuple[str, ...] = (
    "alfio_raffc_pin_3",
    "hoilee_affc_pin_3",
    "leung_dfcfc1_pin_3",
    "leung_dfcfc2_pin_3",
    "leung_nmcnr_pin_3",
    "peng_acbc_pin_3",
    "qu2017_azc_pin_3",
    "ramos_pfc_pin_3",
    "sau_cfcc_pin_3",
    "tan_clia_pin_3",
    "yan_az_pin_3",
)

METRIC_KEYS = (
    "dcgain",
    "GBW",
    "GBW_lower_bound",
    "phase_margin",
    "phase_margin_at_closest_unity",
    "Power",
    "settlingTime",
    "settlingTime_lower_bound",
    "Active_Area",
)

PVT_KEYS = (
    "pvt_passed_corners",
    "pvt_total_corners",
    "pvt_min_GBW",
    "pvt_max_GBW",
    "pvt_min_phase_margin",
    "pvt_max_phase_margin",
    "pvt_min_Power",
    "pvt_max_Power",
    "pvt_max_settlingTime",
)


def build_parasitic_baseline_dataset(repo_root: Path) -> dict[str, Any]:
    """Build the 14-record PCS parasitic baseline dataset without EDA reruns."""

    repo_root = repo_root.resolve()
    records: list[dict[str, Any]] = []
    for design_id, relative_state in STAGE2_BASELINES:
        records.append(
            _record_from_state(
                repo_root=repo_root,
                relative_state=relative_state,
                expected_design_id=design_id,
                source_family="stage2_fixed_gds",
            )
        )
    for design_id in STAGE3_BASELINES:
        relative_state = (
            "generated/analog_harness/stage3_full_regression_20260813_v1/"
            f"fresh_runs/{design_id}/cand_0001/state.json"
        )
        records.append(
            _record_from_state(
                repo_root=repo_root,
                relative_state=relative_state,
                expected_design_id=design_id,
                source_family="stage3_fresh",
            )
        )

    counts = {
        "records": len(records),
        "stage2_fixed_gds": sum(record["source_family"] == "stage2_fixed_gds" for record in records),
        "stage3_fresh": sum(record["source_family"] == "stage3_fresh" for record in records),
        "flow_l6": sum(record["flow_validity"]["closure_level"] == "L6_post_layout_pvt" for record in records),
        "performance_trusted_for_training": sum(
            record["performance_label_validity"]["trusted_for_training"] for record in records
        ),
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset_scope": "PCS MOS-only PEX baselines for parasitic modeling",
        "verification_boundary": "mos_only_projection + hybrid_passive_overlay",
        "records": records,
        "counts": counts,
        "notes": [
            "This dataset is built from committed state and compact evidence; it does not rerun layout, extraction, or simulation.",
            "Connectivity LVS is not property-level LVS or native-passive full-GDS signoff.",
            "performance_label_validity must be checked before using pre/post metrics as training labels.",
        ],
    }


def write_parasitic_dataset(dataset: dict[str, Any], output_dir: Path) -> dict[str, Path]:
    """Write JSON, CSV, and Markdown views for *dataset*."""

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "dataset.json"
    csv_path = output_dir / "summary.csv"
    markdown_path = output_dir / "README.md"
    json_path.write_text(json.dumps(dataset, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_csv(dataset, csv_path)
    _write_markdown(dataset, markdown_path)
    return {"json": json_path, "csv": csv_path, "markdown": markdown_path}


def _record_from_state(
    *,
    repo_root: Path,
    relative_state: str,
    expected_design_id: str,
    source_family: str,
) -> dict[str, Any]:
    state_path = repo_root / relative_state
    state = _load_json(state_path)
    design_id = str(state.get("design_id") or expected_design_id)
    if design_id != expected_design_id:
        raise ValueError(f"design mismatch for {relative_state}: {design_id} != {expected_design_id}")
    candidate_id = str(state.get("candidate_id") or state_path.parent.name)
    layout = _stage(state, "layout_verification")
    pre = _stage(state, "pre_sim")
    pre_pvt = _stage(state, "pre_pvt_sim")
    post = _stage(state, "post_sim")
    post_pvt = _stage(state, "pvt_sim")
    layout_dir = _local_layout_dir(repo_root, state_path, layout)
    pex = _pex_summary(layout_dir / "pex_summary.md", layout.get("metrics", {}))
    performance = {
        "pre_layout": _metric_subset(pre.get("metrics", {}), METRIC_KEYS),
        "post_layout": _metric_subset(post.get("metrics", {}), METRIC_KEYS),
        "pre_layout_pvt": _metric_subset(pre_pvt.get("metrics", {}), PVT_KEYS),
        "post_layout_pvt": _metric_subset(post_pvt.get("metrics", {}), PVT_KEYS),
        "delta_post_minus_pre": _metric_delta(pre.get("metrics", {}), post.get("metrics", {})),
        "pvt": {
            "pre_passed": _optional_int(pre_pvt.get("metrics", {}).get("pvt_passed_corners")),
            "pre_total": _optional_int(pre_pvt.get("metrics", {}).get("pvt_total_corners")),
            "post_passed": _optional_int(post_pvt.get("metrics", {}).get("pvt_passed_corners")),
            "post_total": _optional_int(post_pvt.get("metrics", {}).get("pvt_total_corners")),
        },
    }
    artifact_status = _artifact_status(repo_root, state_path, state, layout)
    return {
        "record_id": f"{design_id}:{candidate_id}",
        "design_id": design_id,
        "candidate_id": candidate_id,
        "source_family": source_family,
        "state_path": relative_state,
        "top_cell": state.get("top_cell"),
        "closure_level": state.get("closure_level"),
        "verification_scope": state.get("verification_scope"),
        "sizing": {
            "count": len(state.get("values", {}) or {}),
            "values": dict(sorted((state.get("values", {}) or {}).items())),
            "action_normalized": state.get("action_normalized"),
        },
        "pex": pex,
        "flow_validity": {
            "closure_level": state.get("closure_level"),
            "drc_count": _optional_int(layout.get("metrics", {}).get("drc_count")),
            "connectivity_lvs": layout.get("metrics", {}).get("lvs_match"),
            "post_pvt": performance["pvt"],
            "l6_physical_flow": (
                state.get("closure_level") == "L6_post_layout_pvt"
                and _optional_int(layout.get("metrics", {}).get("drc_count")) == 0
                and layout.get("metrics", {}).get("lvs_match") == "yes"
                and bool(pex.get("cap_count"))
            ),
        },
        "performance": performance,
        "performance_feasible": state.get("performance_feasible"),
        "performance_label_validity": _performance_label_validity(
            state=state,
            source_family=source_family,
            post_packet=post,
            artifact_status=artifact_status,
        ),
        "artifact_status": artifact_status,
    }


def _stage(state: dict[str, Any], name: str) -> dict[str, Any]:
    for item in state.get("evidence", []) or []:
        if item.get("stage") == name:
            return item
    return {"stage": name, "status": "missing", "metrics": {}, "artifacts": {}}


def _local_layout_dir(repo_root: Path, state_path: Path, layout: dict[str, Any]) -> Path:
    local = state_path.parent / "layout"
    if local.is_dir():
        return local
    raw_summary = str((layout.get("artifacts") or {}).get("summary") or "")
    if raw_summary:
        candidate = _localize_absolute_artifact(repo_root, raw_summary)
        if candidate is not None:
            return candidate.parent
    return local


def _pex_summary(path: Path, layout_metrics: dict[str, Any]) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    cap_count = _optional_int(_first_match(text, r"Parasitic capacitor count:\s*([0-9]+)"))
    total_cap = _optional_float(_first_match(text, r"Total listed capacitance:\s*([0-9.eE+-]+)\s*fF"))
    if cap_count is None:
        cap_count = _optional_int(layout_metrics.get("pex_caps"))
    if total_cap is None:
        total_cap = _optional_float(layout_metrics.get("pex_total_cap_ff"))
    per_node = _table_rows(
        _markdown_section(text, "Per-Node Capacitance"),
        r"\| `([^`]+)` \| ([0-9]+) \| ([0-9.eE+-]+) fF \|",
        ("node", "cap_count", "sum_cap_ff"),
    )
    largest = _table_rows(
        _markdown_section(text, "Largest 10 Capacitors"),
        r"\| `([^`]+)` \| `([^`]+)` \| `([^`]+)` \| ([0-9.eE+-]+) fF \|",
        ("cap", "node1", "node2", "value_ff"),
    )
    output = _table_rows(
        _markdown_section(text, "Output Node Estimate"),
        r"\| `([^`]+)` \| ([0-9]+) \| ([0-9.eE+-]+) fF \|",
        ("node", "cap_count", "sum_cap_ff"),
    )
    return {
        "cap_count": cap_count,
        "total_cap_ff": total_cap,
        "per_node": per_node,
        "largest_caps": largest[:10],
        "output_node_estimate": output[:1],
        "summary_path": str(path) if path.is_file() else None,
    }


def _table_rows(text: str, pattern: str, fields: tuple[str, ...]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for match in re.finditer(pattern, text):
        values: list[Any] = list(match.groups())
        converted: list[Any] = []
        for value in values:
            converted.append(_convert_table_value(value))
        rows.append(dict(zip(fields, converted, strict=True)))
    return rows


def _markdown_section(text: str, title: str) -> str:
    pattern = rf"^## {re.escape(title)}\s*$"
    match = re.search(pattern, text, re.MULTILINE)
    if not match:
        return ""
    start = match.end()
    next_match = re.search(r"^##\s+", text[start:], re.MULTILINE)
    end = start + next_match.start() if next_match else len(text)
    return text[start:end]


def _convert_table_value(value: str) -> Any:
    if re.fullmatch(r"[0-9]+", value):
        return int(value)
    if re.fullmatch(r"[0-9.eE+-]+", value):
        parsed = float(value)
        return parsed if math.isfinite(parsed) else value
    return value


def _metric_subset(metrics: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: metrics[key] for key in keys if key in metrics}


def _metric_delta(pre: dict[str, Any], post: dict[str, Any]) -> dict[str, float]:
    delta: dict[str, float] = {}
    for key in METRIC_KEYS:
        left = _optional_float(pre.get(key))
        right = _optional_float(post.get(key))
        if left is not None and right is not None:
            delta[key] = right - left
    return delta


def _performance_label_validity(
    *,
    state: dict[str, Any],
    source_family: str,
    post_packet: dict[str, Any],
    artifact_status: dict[str, Any],
) -> dict[str, Any]:
    feasible = state.get("performance_feasible")
    reasons: list[str] = []
    mode = "performance_evaluated"
    trusted = feasible is True
    if feasible is None:
        mode = "observation_only"
        trusted = False
        reasons.append("performance_feasible_null")
    if source_family == "stage3_fresh":
        mode = "observation_only"
        trusted = False
        if "stage3_observation_only" not in reasons:
            reasons.append("stage3_observation_only")
    artifacts = post_packet.get("artifacts", {}) or {}
    if source_family == "stage2_fixed_gds" and state.get("design_id") in {"fan_smc_pin_3", "leung_nmcf_pin_3"}:
        overlay_count = _optional_int(artifacts.get("postlayout_bias_source_overlay_count"))
        if not overlay_count:
            trusted = False
            reasons.append("missing_or_legacy_bias_overlay")
    if artifact_status.get("missing_required_local_artifacts"):
        reasons.append("missing_required_local_artifacts")
    return {
        "mode": mode,
        "performance_feasible": feasible,
        "trusted_for_training": trusted,
        "reasons": sorted(set(reasons)),
    }


def _artifact_status(
    repo_root: Path,
    state_path: Path,
    state: dict[str, Any],
    layout: dict[str, Any],
) -> dict[str, Any]:
    candidates = {
        "state": state_path,
        "layout_summary": state_path.parent / "layout" / "summary.md",
        "pex_summary": state_path.parent / "layout" / "pex_summary.md",
    }
    for name, raw in {
        "candidate_netlist": (state.get("artifacts") or {}).get("netlist"),
        "raw_extracted_netlist": (layout.get("artifacts") or {}).get("raw_extracted_netlist"),
        "layout_projection_report": (layout.get("artifacts") or {}).get("layout_projection_report"),
    }.items():
        local = _localize_absolute_artifact(repo_root, str(raw or ""))
        if local is not None:
            candidates[name] = local
        elif raw:
            candidates[name] = Path(str(raw))
    present = {name: path.exists() for name, path in candidates.items()}
    missing = sorted(name for name, exists in present.items() if not exists)
    return {
        "present": present,
        "missing_required_local_artifacts": missing,
        "absolute_paths_retained": any(str(path).startswith("/home/to/") for path in candidates.values()),
    }


def _localize_absolute_artifact(repo_root: Path, raw: str) -> Path | None:
    marker = "/generated/"
    if marker in raw:
        return repo_root / "generated" / raw.split(marker, 1)[1]
    if not raw:
        return None
    path = Path(raw)
    if path.is_absolute():
        return path
    return repo_root / path


def _write_csv(dataset: dict[str, Any], output: Path) -> None:
    fields = [
        "record_id",
        "design_id",
        "source_family",
        "candidate_id",
        "closure_level",
        "drc_count",
        "connectivity_lvs",
        "pex_cap_count",
        "pex_total_cap_ff",
        "pre_GBW",
        "post_GBW",
        "delta_GBW",
        "pre_phase_margin",
        "post_phase_margin",
        "delta_phase_margin",
        "performance_feasible",
        "performance_trusted_for_training",
        "validity_reasons",
    ]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for record in dataset["records"]:
            perf = record["performance"]
            writer.writerow(
                {
                    "record_id": record["record_id"],
                    "design_id": record["design_id"],
                    "source_family": record["source_family"],
                    "candidate_id": record["candidate_id"],
                    "closure_level": record["closure_level"],
                    "drc_count": record["flow_validity"]["drc_count"],
                    "connectivity_lvs": record["flow_validity"]["connectivity_lvs"],
                    "pex_cap_count": record["pex"]["cap_count"],
                    "pex_total_cap_ff": record["pex"]["total_cap_ff"],
                    "pre_GBW": perf["pre_layout"].get("GBW"),
                    "post_GBW": perf["post_layout"].get("GBW"),
                    "delta_GBW": perf["delta_post_minus_pre"].get("GBW"),
                    "pre_phase_margin": perf["pre_layout"].get("phase_margin"),
                    "post_phase_margin": perf["post_layout"].get("phase_margin"),
                    "delta_phase_margin": perf["delta_post_minus_pre"].get("phase_margin"),
                    "performance_feasible": record["performance_feasible"],
                    "performance_trusted_for_training": record["performance_label_validity"][
                        "trusted_for_training"
                    ],
                    "validity_reasons": ";".join(record["performance_label_validity"]["reasons"]),
                }
            )


def _write_markdown(dataset: dict[str, Any], output: Path) -> None:
    rows = [
        "# Parasitic baseline dataset",
        "",
        f"- Schema: `{dataset['schema_version']}`",
        f"- Records: `{dataset['counts']['records']}`",
        f"- Boundary: `{dataset['verification_boundary']}`",
        "",
        "| Design | Family | Candidate | PEX | Flow | Performance label |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for record in dataset["records"]:
        pex = f"{record['pex']['cap_count']} / {record['pex']['total_cap_ff']} fF"
        flow = (
            f"DRC {record['flow_validity']['drc_count']}, "
            f"LVS {record['flow_validity']['connectivity_lvs']}"
        )
        validity = record["performance_label_validity"]
        label = (
            "trusted"
            if validity["trusted_for_training"]
            else f"{validity['mode']} ({', '.join(validity['reasons']) or 'not trusted'})"
        )
        rows.append(
            f"| {record['design_id']} | {record['source_family']} | {record['candidate_id']} | {pex} | {flow} | {label} |"
        )
    rows.extend(
        [
            "",
            "## Notes",
            "",
            *[f"- {note}" for note in dataset["notes"]],
        ]
    )
    output.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _first_match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text)
    return match.group(1) if match else None


def _optional_float(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _optional_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    dataset = build_parasitic_baseline_dataset(args.repo_root)
    outputs = write_parasitic_dataset(dataset, args.output_dir)
    print(json.dumps({key: str(path) for key, path in outputs.items()}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
