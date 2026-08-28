#!/usr/bin/env python3
"""Audit reproducible Stage 3 AnalogGym amplifier closure evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Iterable

import yaml

from .stage3_amplifier import WAVES, _design_variable_defaults, _normalized_value, build_config


REQUIRED_STAGES = ("pre_sim", "pre_pvt_sim", "layout_verification", "post_sim", "pvt_sim")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _walk_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for nested in value.values():
            yield from _walk_strings(nested)
    elif isinstance(value, list):
        for nested in value:
            yield from _walk_strings(nested)


def _stage(state: dict[str, Any], name: str) -> dict[str, Any]:
    return next((item for item in state.get("evidence", []) if item.get("stage") == name), {})


def _different(left: Any, right: Any) -> bool:
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return abs(float(left) - float(right)) > 1e-12
    return left != right


def _lvs_summary(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    counts = {
        name.lower(): (int(source), int(extracted))
        for name, source, extracted in re.findall(r"^\| (Devices|Nets) \| (\d+) \| (\d+) \|$", text, re.MULTILINE)
    }
    return {
        "netgen_status": (re.search(r"^- LVS status: \*\*(\w+)\*\*", text, re.MULTILINE) or [None, None])[1],
        "circuits_match_uniquely": "- Circuits match uniquely: yes" in text,
        "netlists_match_uniquely": "- Netlists match uniquely: yes" in text,
        "property_mismatch": "- Property mismatch detected: yes" in text,
        "device_counts": counts.get("devices"),
        "net_counts": counts.get("nets"),
    }


def _source_name_for(design_id: str) -> tuple[str, str]:
    for wave, names in WAVES.items():
        for source_name in names:
            if source_name.lower() == design_id:
                return wave, source_name
    raise ValueError(f"unknown Stage 3 design_id: {design_id}")


def audit_case(case: dict[str, Any], fresh_root: Path, bench_root: Path) -> dict[str, Any]:
    design_id = str(case["id"])
    config_path = Path(case["config"]).resolve()
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    state_paths = sorted((fresh_root / design_id).glob("cand_*/state.json"))
    if len(state_paths) != 1:
        raise ValueError(f"{design_id}: expected exactly one fresh state, found {len(state_paths)}")
    state_path = state_paths[0].resolve()
    state = json.loads(state_path.read_text(encoding="utf-8"))
    stages = {name: _stage(state, name) for name in REQUIRED_STAGES}
    pre_sim = stages["pre_sim"]
    layout = stages["layout_verification"]
    layout_metrics = layout.get("metrics", {})
    pre_pvt_metrics = stages["pre_pvt_sim"].get("metrics", {})
    post_pvt_metrics = stages["pvt_sim"].get("metrics", {})

    source_path = Path(os.path.expandvars(config["paths"]["source_netlist"])).resolve()
    variables_path = Path(str(source_path).replace("/spice_netlist/", "/design_variables/"))
    defaults = _design_variable_defaults(variables_path.read_text(encoding="utf-8", errors="replace"))
    sizing: list[dict[str, Any]] = []
    sizing_failures: list[str] = []
    for variable in config.get("sizing_variables", []):
        param = variable["param"]
        source_default = defaults.get(param)
        source_value = source_default[0] if source_default else None
        source_unit = source_default[1] if source_default else None
        normalized_source_value = (
            _normalized_value(source_value, source_unit or "", param.upper()) if source_default else None
        )
        expected_config_unit = (
            "p" if param.upper().startswith("CAPACITOR_") else
            "u" if param.upper().startswith("CURRENT_") else
            (source_unit or "")
        )
        final_value = state.get("values", {}).get(variable["name"])
        default_match = source_default is not None and not _different(variable.get("init"), normalized_source_value)
        unit_match = source_default is not None and (variable.get("unit", "") or "") == expected_config_unit
        if not default_match:
            sizing_failures.append(f"{param}:config_init")
        if not unit_match:
            sizing_failures.append(f"{param}:unit")
        sizing.append(
            {
                "name": variable["name"],
                "param": param,
                "source_default": source_value,
                "source_unit": source_unit or "",
                "source_default_normalized": normalized_source_value,
                "config_init": variable.get("init"),
                "config_unit": variable.get("unit", "") or "",
                "final_value": final_value,
                "controlled_change": _different(final_value, variable.get("init")),
            }
        )

    projection_path = Path(layout.get("artifacts", {}).get("layout_projection_report", ""))
    projection = json.loads(projection_path.read_text(encoding="utf-8")) if projection_path.is_file() else {}
    layout_summary_path = Path(layout.get("artifacts", {}).get("summary", ""))
    layout_dir = layout_summary_path.parent
    lvs_summary_path = layout_dir / "lvs_result_summary.md"
    lvs_detail = _lvs_summary(lvs_summary_path)
    candidate_netlist = Path(state.get("artifacts", {}).get("netlist", ""))
    required_evidence = {
        config_path,
        source_path,
        variables_path,
        state_path,
        candidate_netlist,
        projection_path,
        layout_summary_path,
        lvs_summary_path,
        layout_dir / "magic_drc.log",
        layout_dir / "netgen_lvs.log",
        layout_dir / "netgen_lvs_report.out",
        layout_dir / "pex_summary.md",
        Path(layout.get("artifacts", {}).get("raw_extracted_netlist", "")),
    }
    absolute_refs = sorted(
        {Path(item) for item in _walk_strings(state) if item.startswith("/")} | required_evidence
    )
    missing_refs = [str(path) for path in absolute_refs if not path.exists()]
    empty_file_refs = [str(path) for path in absolute_refs if path.is_file() and path.stat().st_size == 0]
    waivers = config.get("layout", {}).get("symmetry_constraint_waivers", [])
    broad_waivers = [
        waiver
        for waiver in waivers
        if not isinstance(waiver, list)
        or len(waiver) != 2
        or any(not isinstance(name, str) or not name.startswith("xm") or any(ch in name for ch in "*?[]") for name in waiver)
    ]
    wave, source_name = _source_name_for(design_id)
    expected_config = build_config(bench_root, source_name, wave)

    failures: list[str] = []
    if state.get("closure_level") != "L6_post_layout_pvt":
        failures.append("closure_level")
    failures.extend(f"stage:{name}" for name, item in stages.items() if item.get("status") != "pass")
    if pre_pvt_metrics.get("pvt_passed_corners") != 3 or pre_pvt_metrics.get("pvt_total_corners") != 3:
        failures.append("pre_pvt_3_of_3")
    if layout_metrics.get("drc_count") != 0:
        failures.append("drc_zero")
    if layout_metrics.get("lvs_match") != "yes":
        failures.append("connectivity_lvs")
    if not lvs_detail["circuits_match_uniquely"] or not lvs_detail["netlists_match_uniquely"]:
        failures.append("nonunique_connectivity_lvs")
    if not lvs_detail["device_counts"] or lvs_detail["device_counts"][0] != lvs_detail["device_counts"][1]:
        failures.append("connectivity_device_count")
    if not lvs_detail["net_counts"] or lvs_detail["net_counts"][0] != lvs_detail["net_counts"][1]:
        failures.append("connectivity_net_count")
    if not layout_metrics.get("pex_caps") or not layout_metrics.get("pex_total_cap_ff"):
        failures.append("nonempty_pex")
    if post_pvt_metrics.get("pvt_passed_corners") != 3 or post_pvt_metrics.get("pvt_total_corners") != 3:
        failures.append("post_pvt_3_of_3")
    if state.get("performance_feasible") is not None:
        failures.append("performance_not_observation_only")
    if sizing_failures:
        failures.append("source_default_or_unit_mismatch")
    if config != expected_config:
        failures.append("generated_config_drift")
    if broad_waivers:
        failures.append("broad_waiver")
    if missing_refs:
        failures.append("missing_artifact")
    if empty_file_refs:
        failures.append("empty_artifact")

    return {
        "design_id": design_id,
        "source_name": source_name,
        "wave": wave,
        "candidate_id": state.get("candidate_id"),
        "status": "pass" if not failures else "fail",
        "failures": failures,
        "closure_level": state.get("closure_level"),
        "stages": {name: item.get("status") for name, item in stages.items()},
        "pre_pvt": f"{pre_pvt_metrics.get('pvt_passed_corners')}/{pre_pvt_metrics.get('pvt_total_corners')}",
        "post_pvt": f"{post_pvt_metrics.get('pvt_passed_corners')}/{post_pvt_metrics.get('pvt_total_corners')}",
        "drc_count": layout_metrics.get("drc_count"),
        "connectivity_lvs": layout_metrics.get("lvs_match"),
        "lvs_detail": lvs_detail,
        "pex_caps": layout_metrics.get("pex_caps"),
        "pex_total_cap_ff": layout_metrics.get("pex_total_cap_ff"),
        "verification_scope": state.get("verification_scope"),
        "passive_boundary": projection.get("passive_overlay_scope"),
        "dropped_passive_count": projection.get("dropped_passive_count"),
        "postlayout_passive_overlay_count": stages["post_sim"].get("physical_feedback", {}).get("postlayout_passive_overlay_count"),
        "performance_contract": config.get("simulation", {}).get("measurement_contract"),
        "performance_mode": config.get("performance_reporting", {}).get("mode"),
        "performance_feasible": state.get("performance_feasible"),
        "observed_simulated_metrics": sorted(filter(None, pre_sim.get("artifacts", {}).get("simulated_metric_fields", "").split(","))),
        "observed_proxy_metrics": sorted(filter(None, pre_sim.get("artifacts", {}).get("proxy_metric_fields", "").split(","))),
        "unavailable_claims": ["performance_spec_feasibility", "property_level_lvs", "native_passive_full_gds_lvs", "signoff"],
        "symmetry_waivers": waivers,
        "broad_waivers": broad_waivers,
        "magical_config_overrides": config.get("layout", {}).get("magical_config_overrides", {}),
        "sizing": sizing,
        "controlled_sizing_changes": [item for item in sizing if item["controlled_change"]],
        "sizing_audit_failures": sizing_failures,
        "config_matches_generator": config == expected_config,
        "artifact_ref_count": len(absolute_refs),
        "missing_artifact_refs": missing_refs,
        "empty_artifact_refs": empty_file_refs,
        "evidence": {
            "config": str(config_path),
            "config_sha256": _sha256(config_path),
            "source_netlist": str(source_path),
            "source_netlist_sha256": _sha256(source_path),
            "design_variables": str(variables_path),
            "design_variables_sha256": _sha256(variables_path),
            "candidate_netlist": str(candidate_netlist),
            "candidate_netlist_sha256": _sha256(candidate_netlist),
            "state": str(state_path),
            "state_sha256": _sha256(state_path),
            "layout_summary": str(layout_summary_path),
            "lvs_result_summary": str(lvs_summary_path),
            "magic_drc_log": str(layout_dir / "magic_drc.log"),
            "netgen_lvs_log": str(layout_dir / "netgen_lvs.log"),
            "netgen_lvs_report": str(layout_dir / "netgen_lvs_report.out"),
            "pex_summary": str(layout_dir / "pex_summary.md"),
            "projection_report": str(projection_path),
            "raw_extracted_netlist": layout.get("artifacts", {}).get("raw_extracted_netlist"),
        },
    }


def write_outputs(records: list[dict[str, Any]], output_dir: Path, manifest: Path, fresh_root: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "schema_version": "stage3_amplifier_closure_audit.v1",
        "status": "pass" if all(record["status"] == "pass" for record in records) else "fail",
        "passed": sum(record["status"] == "pass" for record in records),
        "total": len(records),
        "manifest": str(manifest.resolve()),
        "fresh_root": str(fresh_root.resolve()),
        "verification_boundary": "mos_only_projection + hybrid_passive_overlay",
        "records": records,
    }
    (output_dir / "audit.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    fields = ["design_id", "candidate_id", "status", "closure_level", "pre_pvt", "drc_count", "connectivity_lvs", "pex_caps", "pex_total_cap_ff", "post_pvt", "dropped_passive_count", "performance_feasible"]
    with (output_dir / "closure_matrix.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for record in records:
            writer.writerow({key: record.get(key) for key in fields})

    rows = [
        "# Stage 3 amplifier fresh closure matrix",
        "",
        f"Result: **{summary['passed']}/{summary['total']} {summary['status']}**.",
        "",
        "| design | candidate | closure | pre PVT | DRC | connectivity LVS | PEX | post PVT | passives dropped | status |",
        "|---|---|---|---:|---:|---|---:|---:|---:|---|",
    ]
    for record in records:
        rows.append(
            f"| {record['design_id']} | {record['candidate_id']} | {record['closure_level']} | {record['pre_pvt']} | {record['drc_count']} | {record['connectivity_lvs']} | {record['pex_caps']} / {record['pex_total_cap_ff']} fF | {record['post_pvt']} | {record['dropped_passive_count']} | {record['status']} |"
        )
    rows += [
        "",
        "All performance results are observation-only (`performance_feasible=null`). Connectivity LVS is not property-level LVS or signoff. Passives are omitted from physical LVS and restored only by the hybrid post-layout simulation overlay.",
    ]
    (output_dir / "closure_matrix.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

    evidence_rows = ["# Stage 3 amplifier evidence index", ""]
    for record in records:
        evidence_rows += [f"## {record['design_id']}", ""]
        for name, path in record["evidence"].items():
            evidence_rows.append(f"- `{name}`: `{path}`")
        evidence_rows += [f"- absolute artifact references checked: {record['artifact_ref_count']}; missing: {len(record['missing_artifact_refs'])}; empty files: {len(record['empty_artifact_refs'])}", ""]
    (output_dir / "evidence_index.md").write_text("\n".join(evidence_rows), encoding="utf-8")

    command = (
        "export ANALOG_BENCH_ROOT=/path/to/CODA-Team_AnalogGym "
        "ANALOG_GYM_ROOT=/path/to/CODA-Team_AnalogGym SKY130A=/path/to/sky130A\n"
        f"python3 -m tools.analog_harness.cli regression --manifest {manifest} --execute "
        f"--fresh-root {fresh_root}_reproduced"
    )
    reproduction = [
        "# Reproduce the Stage 3 amplifier regression",
        "",
        "Set the three environment paths for the local public AnalogGym checkout and installed Sky130A PDK.",
        "",
        "```bash",
        command,
        "```",
        "",
        "Audit the newly created full run:",
        "",
        "```bash",
        f"python3 -m tools.analog_harness.audit_stage3_closure --manifest {manifest} --fresh-root {fresh_root}_reproduced --output-dir {fresh_root}_reproduced_audit",
        "```",
        "",
        "## Individual circuits",
        "",
    ]
    for record in records:
        design_id = record["design_id"]
        reproduction += [
            f"### {design_id}",
            "",
            "```bash",
            f"python3 -m tools.analog_harness.cli regression --manifest {manifest} --execute --design {design_id} --fresh-root {fresh_root}_{design_id}_reproduced",
            "```",
            "",
        ]
    reproduction.append("Every command must use a new `--fresh-root`; the harness intentionally refuses to overwrite candidate evidence.")
    (output_dir / "reproduce.md").write_text("\n".join(reproduction) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--fresh-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = yaml.safe_load(args.manifest.read_text(encoding="utf-8"))
    bench_root = Path(os.environ["ANALOG_BENCH_ROOT"]).resolve()
    records = [audit_case(case, args.fresh_root, bench_root) for case in manifest["cases"]]
    write_outputs(records, args.output_dir, args.manifest, args.fresh_root)
    return 0 if all(record["status"] == "pass" for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
