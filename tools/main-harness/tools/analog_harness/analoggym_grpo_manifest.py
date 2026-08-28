#!/usr/bin/env python3
"""Convert AnalogGym-Opt GRPO candidate exports into PCS replay manifests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml


SCHEMA_VERSION = "analog_harness.sizing_candidate_manifest.v1"

_DEVICE_ALIAS = {
    "M0": "mosfet_0_8_biascm_pmos",
    "M8": "mosfet_8_2_gm1_pmos",
    "M10": "mosfet_10_1_gm4_pmos",
    "M11": "mosfet_11_1_gm2_pmos",
    "M12": "mosfet_12_1_gmf2_pmos",
    "M18": "mosfet_18_7_biascm_nmos",
    "M23": "mosfet_23_2_load2_nmos",
    "M25": "mosfet_25_1_gm3_nmos",
}

_PARAM_ALIAS = {
    "W": "w",
    "L": "l",
    "M": "m",
}


def map_amp_dfcfc2_action_to_leung_dfcfc2_sizing(record: dict[str, Any]) -> dict[str, Any]:
    """Map one AnalogGym `amp_dfcfc2` action record to PCS sizing values.

    The mapping is explicit because this is an admission contract, not an
    optimizer knob.  It follows the Stage3 generated Leung DFCFC2 config where
    grouped symbols such as `W_M0` map to variables like
    `mosfet_0_8_w_biascm_pmos`.
    """

    action_names = list(record.get("action_names") or [])
    action_real = list(record.get("action_real") or [])
    if len(action_names) != len(action_real):
        raise ValueError("action_names/action_real length mismatch")

    values: dict[str, float | int] = {}
    units: dict[str, str] = {}
    mapped_action_names: list[str] = []
    mapped_action_vector: list[float | int] = []
    for name, raw_value in zip(action_names, action_real):
        target_name, value, unit = _map_one_action(name, raw_value)
        values[target_name] = value
        units[target_name] = unit
        mapped_action_names.append(target_name)
        mapped_action_vector.append(value)
    return {
        "values": values,
        "units": units,
        "action_names": mapped_action_names,
        "action_vector": mapped_action_vector,
    }


def build_sizing_manifest_from_grpo_export(
    grpo_jsonl: Path,
    *,
    config_path: Path,
    family_id: str = "leung_dfcfc2_pin_3__grpo_export",
    action_space_contract_id: str | None = None,
) -> dict[str, Any]:
    """Build a PCS sizing-candidate manifest from GRPO JSONL records."""

    records = _load_jsonl(grpo_jsonl)
    candidates = []
    for index, record in enumerate(records):
        sizing = map_amp_dfcfc2_action_to_leung_dfcfc2_sizing(record)
        original_id = str(record.get("candidate_id") or f"grpo_record_{index:04d}")
        candidates.append(
            {
                "candidate_id": f"grpo_leung_dfcfc2_{index:04d}",
                "source_type": "grpo_export",
                "parent_candidate_id": original_id,
                "action_space_contract_id": action_space_contract_id,
                "action_normalized": record.get("action_normalized"),
                "sizing": sizing,
                "provenance": {
                    "generator": "analoggym_grpo_manifest",
                    "original_candidate_id": original_id,
                    "original_circuit": "amp_dfcfc2",
                    "target_design_id": "leung_dfcfc2_pin_3",
                    "action_space_contract_id": action_space_contract_id,
                    "mapping_contract": "amp_dfcfc2_to_stage3_leung_dfcfc2_v1",
                    "grpo_reward": record.get("reward"),
                    "grpo_training_reward": record.get("training_reward"),
                    "grpo_pm_feasible": record.get("pm_feasible"),
                    "grpo_pm_violation": record.get("pm_violation"),
                    "grpo_evaluation_source": record.get("evaluation_source"),
                    "grpo_source": record.get("source", {}),
                    "grpo_performance": record.get("performance", {}),
                },
            }
        )
    return {
        "schema_version": SCHEMA_VERSION,
        "design_id": "leung_dfcfc2_pin_3",
        "family_id": family_id,
        "config": str(config_path),
        "action_space_contract_id": action_space_contract_id,
        "expected_flow": {
            "run_layout": True,
            "run_drc": True,
            "run_lvs": True,
            "run_pex": True,
            "run_post_sim": True,
        },
        "candidates": candidates,
        "notes": [
            "Converted from local AnalogGym-Opt GRPO export.",
            "These are sizing candidates only; graph admission still requires PCS L6/raw-PEX evidence.",
            "No sizing values were hand-tuned during conversion.",
        ],
    }


def write_sizing_manifest(manifest: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")


def split_manifest_by_config_legality(manifest: dict[str, Any], config_path: Path) -> dict[str, Any]:
    """Split candidates into replayable and L0-invalid rows for a PCS config."""

    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError(f"config must be a mapping: {config_path}")
    specs = {
        str(item["name"]): item
        for item in config.get("sizing_variables", [])
        if isinstance(item, dict) and item.get("name")
    }
    replayable = []
    invalid_labels = []
    for candidate in manifest.get("candidates", []):
        violations = _candidate_violations(candidate, specs)
        if not violations:
            replayable.append(candidate)
            continue
        invalid_labels.append(
            {
                "schema_version": "analog_harness.physical_closure_failure_label.v1",
                "candidate_id": candidate["candidate_id"],
                "design_id": manifest["design_id"],
                "family_id": manifest["family_id"],
                "source_type": candidate.get("source_type"),
                "closure_level": "L0_invalid_sizing_for_pcs_config",
                "admitted_to_pex_graph_dataset": False,
                "failure_stage": "sizing_manifest_validation",
                "failure_reason": "; ".join(item["message"] for item in violations),
                "violations": violations,
                "provenance": dict(candidate.get("provenance", {})),
            }
        )
    replayable_manifest = {
        **manifest,
        "candidates": replayable,
        "notes": list(manifest.get("notes", []))
        + [
            "This replayable manifest excludes L0-invalid candidates; see physical_closure_failure_labels.jsonl.",
        ],
    }
    return {
        "replayable_manifest": replayable_manifest,
        "invalid_labels": invalid_labels,
        "counts": {
            "input_candidates": len(manifest.get("candidates", [])),
            "replayable_candidates": len(replayable),
            "l0_invalid_candidates": len(invalid_labels),
        },
    }


def write_manifest_bundle(manifest: dict[str, Any], *, config_path: Path, output_dir: Path) -> dict[str, Any]:
    """Write all-manifest, replayable-manifest, invalid labels, and README."""

    output_dir.mkdir(parents=True, exist_ok=True)
    all_path = output_dir / "grpo_sizing_manifest.yaml"
    replayable_path = output_dir / "replayable_sizing_manifest.yaml"
    invalid_path = output_dir / "physical_closure_failure_labels.jsonl"
    split = split_manifest_by_config_legality(manifest, config_path)
    write_sizing_manifest(manifest, all_path)
    write_sizing_manifest(split["replayable_manifest"], replayable_path)
    invalid_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n" for item in split["invalid_labels"]),
        encoding="utf-8",
    )
    readme = output_dir / "README.md"
    readme.write_text(_render_bundle_readme(split, all_path, replayable_path, invalid_path), encoding="utf-8")
    return {
        "status": "pass",
        **split["counts"],
        "outputs": {
            "all_manifest": str(all_path),
            "replayable_manifest": str(replayable_path),
            "failure_labels": str(invalid_path),
            "markdown": str(readme),
        },
    }


def _map_one_action(name: str, raw_value: Any) -> tuple[str, float | int, str]:
    if name == "I_Ib":
        return "current_0_bias", round(float(raw_value) * 1_000_000.0, 12), "u"
    if name == "M_C0":
        return "capacitor_0", float(raw_value), "p"
    if name == "M_C1":
        return "capacitor_1", float(raw_value), "p"
    try:
        param, device = name.split("_", 1)
    except ValueError as exc:
        raise ValueError(f"unsupported AnalogGym action name: {name}") from exc
    if device not in _DEVICE_ALIAS or param not in _PARAM_ALIAS:
        raise ValueError(f"unsupported AnalogGym action name: {name}")
    base = _DEVICE_ALIAS[device]
    pcs_param = _PARAM_ALIAS[param]
    tokens = base.split("_")
    if len(tokens) < 5 or tokens[-1] not in {"pmos", "nmos"}:
        raise ValueError(f"unexpected PCS device alias: {base}")
    target_name = "_".join(tokens[:3] + [pcs_param] + tokens[3:])
    if pcs_param == "m":
        return target_name, int(round(float(raw_value))), "count"
    return target_name, float(raw_value), "u"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        data = json.loads(line)
        if not isinstance(data, dict):
            raise ValueError(f"{path}:{line_number}: JSONL record must be an object")
        records.append(data)
    if not records:
        raise ValueError(f"no GRPO candidates found in {path}")
    return records


def _candidate_violations(candidate: dict[str, Any], specs: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    violations = []
    values = ((candidate.get("sizing") or {}).get("values") or {})
    for name, value in values.items():
        spec = specs.get(name)
        if spec is None:
            violations.append(
                {
                    "name": name,
                    "value": value,
                    "message": f"unknown sizing variable {name!r}",
                }
            )
            continue
        numeric = float(value)
        if "min" in spec and numeric < float(spec["min"]):
            violations.append(
                {
                    "name": name,
                    "value": value,
                    "min": spec["min"],
                    "max": spec.get("max"),
                    "message": f"{name}={value} below min {spec['min']}",
                }
            )
        if "max" in spec and numeric > float(spec["max"]):
            violations.append(
                {
                    "name": name,
                    "value": value,
                    "min": spec.get("min"),
                    "max": spec["max"],
                    "message": f"{name}={value} above max {spec['max']}",
                }
            )
        if spec.get("integer") and int(value) != numeric:
            violations.append(
                {
                    "name": name,
                    "value": value,
                    "message": f"{name}={value} is not integer",
                }
            )
    return violations


def _render_bundle_readme(
    split: dict[str, Any],
    all_path: Path,
    replayable_path: Path,
    invalid_path: Path,
) -> str:
    counts = split["counts"]
    return (
        "# GRPO admission manifest bundle\n\n"
        f"- Input candidates: `{counts['input_candidates']}`\n"
        f"- Replayable candidates: `{counts['replayable_candidates']}`\n"
        f"- L0 invalid candidates: `{counts['l0_invalid_candidates']}`\n"
        f"- All manifest: `{all_path}`\n"
        f"- Replayable manifest: `{replayable_path}`\n"
        f"- Failure labels: `{invalid_path}`\n\n"
        "No invalid candidate is clipped or repaired here. L0-invalid rows stay out of PCS replay and out of raw-PEX graph datasets.\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grpo-jsonl", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bundle-output-dir", type=Path)
    parser.add_argument("--family-id", default="leung_dfcfc2_pin_3__grpo_export")
    parser.add_argument("--action-space-contract-id")
    args = parser.parse_args()
    manifest = build_sizing_manifest_from_grpo_export(
        args.grpo_jsonl,
        config_path=args.config,
        family_id=args.family_id,
        action_space_contract_id=args.action_space_contract_id,
    )
    write_sizing_manifest(manifest, args.output)
    summary = {"status": "pass", "candidates": len(manifest["candidates"]), "output": str(args.output)}
    if args.bundle_output_dir:
        summary["bundle"] = write_manifest_bundle(
            manifest,
            config_path=args.config,
            output_dir=args.bundle_output_dir,
        )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
