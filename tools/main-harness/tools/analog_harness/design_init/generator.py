"""Generate a first editable harness configuration from an OTA netlist."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ..adapters import get_circuit_adapter, supported_initialization_kinds
from ..config import REPO_ROOT
from .netlist_parser import (
    MosDevice,
    parse_subcircuit,
    spice_value,
)


SUPPORTED_KINDS = set(supported_initialization_kinds())


def initialize_design(
    *,
    netlist: Path,
    top_cell: str,
    kind: str,
    output: Path | None = None,
    source_config: Path | None = None,
) -> dict[str, Any]:
    resolved_netlist = netlist.expanduser().resolve()
    if not resolved_netlist.is_file():
        raise FileNotFoundError(f"netlist not found: {resolved_netlist}")
    normalized_kind = kind.strip().lower()
    if normalized_kind not in SUPPORTED_KINDS:
        raise ValueError(
            f"unsupported circuit kind `{kind}`; supported kinds: {', '.join(sorted(SUPPORTED_KINDS))}"
        )
    adapter = get_circuit_adapter(normalized_kind)
    parsed = parse_subcircuit(resolved_netlist, top_cell)
    ports = adapter.infer_ports(parsed)
    resolved_source_config = _resolve_source_config(resolved_netlist, top_cell, source_config)
    design_id = _slug(top_cell)
    destination = (output or REPO_ROOT / "generated" / "analog_harness" / design_id / "auto_config.yaml")
    destination = destination.expanduser().resolve()
    common = {
        "design_id": design_id,
        "top_cell": parsed.name,
        "netlist": resolved_netlist,
        "source_config": resolved_source_config,
        "ports": ports,
        "devices": list(parsed.mos_devices),
    }
    config = adapter.build_initial_config(parsed, common)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        yaml.safe_dump(config, sort_keys=False, default_flow_style=False),
        encoding="utf-8",
    )
    return {
        "status": "generated",
        "design_id": design_id,
        "top_cell": parsed.name,
        "circuit_kind": normalized_kind,
        "config": str(destination),
        "source_netlist": str(resolved_netlist),
        "source_config": str(resolved_source_config),
        "ports": ports,
        "mos_device_count": len(parsed.mos_devices),
        "sizing_variable_count": len(config["sizing_variables"]),
        "bias_mode": config["simulation"].get("bias", {}).get("mode"),
    }


def _current_mirror_config(
    *,
    design_id: str,
    top_cell: str,
    netlist: Path,
    source_config: Path,
    ports: dict[str, Any],
    devices: list[MosDevice],
) -> dict[str, Any]:
    variables = _current_mirror_sizing_variables(devices, str(ports["output"]))
    variables.append(
        {
            "name": "bias_voltage_v",
            "kind": "testbench",
            "param": "bias_voltage",
            "min": 0.5,
            "max": 1.2,
            "step": 0.01,
            "init": 0.8,
        }
    )
    return {
        "design_id": design_id,
        "top_cell": top_cell,
        "circuit_kind": "current_mirror",
        "paths": {
            "analog_gym_root": "${ANALOG_GYM_ROOT}",
            "source_netlist": _portable_path(netlist),
            "source_config": _portable_path(source_config),
            "runs_dir": f"generated/analog_harness/{design_id}",
        },
        "ports": ports,
        "verification": {
            "scope": "mos_only_projection",
            "note": "Current mirror closure uses MOS-only connectivity LVS/PEX.",
            "passive_aware": {"enabled": False},
        },
        "optimizer": {
            "backend": "analoggym_grpo",
            "analoggym_template_circuit": "current_mirror",
            "random_seed": 152,
            "cold_start_sigma": 0.2,
            "deterministic_feedback_enabled": True,
        },
        "frontend_results": {"enabled": False, "max_candidates": 1, "sources": []},
        "policy": {"sizing_repair_reward_threshold": -0.25},
        "knowledge_transfer": {
            "enabled": True,
            "archive_dir": f"generated/analog_harness/{design_id}/knowledge_transfer",
            "min_reward": -0.25,
            "max_records": 32,
            "require_performance_feasible": True,
            "closure_levels": [
                "L4_layout_verified_mos_only",
                "L5_post_layout_nominal",
                "L6_post_layout_pvt",
            ],
            "preserve_model_artifacts": False,
        },
        "layout": {
            "pipeline": "tools/sky130_adapter/run_sky130_case_pipeline.py",
            "wsl_distro": "Ubuntu-24.04",
            "sky130a": "${SKY130A}",
            "required_magic_version": "8.3.411",
        },
        "simulation": {
            "source": "current_mirror_template",
            "template": "current_mirror",
            "measurement_contract": "current_mirror_dc_balance_v1",
            "ngspice_binary": "ngspice",
            "run_ngspice": True,
            "allow_proxy_fallback": False,
            "vdd": 1.8,
            "temp_c": 27.0,
            "vcm": 0.9,
            "output_voltage_v": 0.9,
            "output_step_v": 0.05,
            "tran_step_s": 1.0e-9,
            "tran_stop_s": 300.0e-9,
            "step_time_s": 10.0e-9,
            "bias": {"mode": "voltage", "variable": "bias_voltage_v", "default": 0.8},
            "sky130_model_lib": "${SKY130A}/libs.tech/ngspice/sky130.lib.spice",
            "sky130_model_corner": "tt",
            "snap_sky130_mos_to_model_bins": False,
            "project_sky130_primitives_to_direct_models": False,
            "project_magical_macros_to_sky130": False,
            "pvt": {
                "enabled": True,
                "require_all_corners": True,
                "corners": [
                    {"name": "tt_1v8_27C", "model_corner": "tt", "vdd": 1.8, "temp_c": 27.0},
                    {"name": "ss_1v62_125C", "model_corner": "ss", "vdd": 1.62, "temp_c": 125.0},
                    {"name": "ff_1v98_-25C", "model_corner": "ff", "vdd": 1.98, "temp_c": -25.0},
                ],
            },
        },
        "performance": {
            "reference_current_uA": {"target": 0.1, "objective": "max"},
            "output_balance_error_uA": {"target": 5.0, "objective": "min"},
            "mirror_error_fraction": {"target": 0.25, "objective": "min"},
            "op_output_headroom_min_v": {"target": 0.05, "objective": "max"},
            "op_bias_headroom_min_v": {"target": 0.05, "objective": "max"},
            "Power": {
                "target": 0.35,
                "objective": "min",
                "qualification": "smoke",
                "provenance": "local_harness_smoke_threshold_no_external_current_mirror_spec",
            },
            "Active_Area": {"target": 10.0, "objective": "min"},
        },
        "sizing_variables": variables,
    }


def _inverter_config(
    *,
    design_id: str,
    top_cell: str,
    netlist: Path,
    source_config: Path,
    ports: dict[str, Any],
    devices: list[MosDevice],
) -> dict[str, Any]:
    nmos = [device for device in devices if device.is_nmos]
    pmos = [device for device in devices if device.is_pmos]
    variables: list[dict[str, Any]] = []
    if nmos:
        variables.extend(_device_group_variables("pull_down_nmos", nmos))
    if pmos:
        variables.extend(_device_group_variables("pull_up_pmos", pmos))
    return {
        "design_id": design_id,
        "top_cell": top_cell,
        "circuit_kind": "inverter",
        "paths": {
            "analog_gym_root": "${ANALOG_GYM_ROOT}",
            "source_netlist": _portable_path(netlist),
            "source_config": _portable_path(source_config),
            "runs_dir": f"generated/analog_harness/{design_id}",
        },
        "ports": ports,
        "verification": {
            "scope": "mos_only_projection",
            "note": "Inverter closure uses MOS connectivity LVS/PEX.",
            "passive_aware": {"enabled": False},
        },
        "optimizer": {
            "backend": "analoggym_grpo",
            "analoggym_template_circuit": "inverter",
            "random_seed": 152,
            "cold_start_sigma": 0.15,
            "deterministic_feedback_enabled": True,
        },
        "frontend_results": {"enabled": False, "max_candidates": 1, "sources": []},
        "policy": {"sizing_repair_reward_threshold": -0.25},
        "knowledge_transfer": {
            "enabled": True,
            "archive_dir": f"generated/analog_harness/{design_id}/knowledge_transfer",
            "min_reward": -0.25,
            "max_records": 32,
            "require_performance_feasible": True,
            "closure_levels": ["L4_layout_verified_mos_only", "L5_post_layout_nominal", "L6_post_layout_pvt"],
            "preserve_model_artifacts": False,
        },
        "layout": {
            "pipeline": "tools/sky130_adapter/run_sky130_case_pipeline.py",
            "wsl_distro": "Ubuntu-24.04",
            "sky130a": "${SKY130A}",
            "required_magic_version": "8.3.411",
        },
        "simulation": {
            "source": "inverter_template",
            "template": "inverter",
            "measurement_contract": "inverter_logic_transient_v2",
            "ngspice_binary": "ngspice",
            "run_ngspice": True,
            "allow_proxy_fallback": False,
            "vdd": 1.8,
            "temp_c": 27.0,
            "vcm": 0.9,
            "tran_step_s": 0.1e-9,
            "tran_stop_s": 100.0e-9,
            "step_time_s": 10.0e-9,
            "sky130_model_lib": "${SKY130A}/libs.tech/ngspice/sky130.lib.spice",
            "sky130_model_corner": "tt",
            "snap_sky130_mos_to_model_bins": False,
            "project_sky130_primitives_to_direct_models": False,
            "project_magical_macros_to_sky130": False,
            "pvt": {
                "enabled": True,
                "require_all_corners": True,
                "corners": [
                    {"name": "tt_1v8_27C", "model_corner": "tt", "vdd": 1.8, "temp_c": 27.0},
                    {"name": "ss_1v62_125C", "model_corner": "ss", "vdd": 1.62, "temp_c": 125.0},
                    {"name": "ff_1v98_-25C", "model_corner": "ff", "vdd": 1.98, "temp_c": -25.0},
                ],
            },
        },
        "performance": {
            "logic_high_v": {"target": 1.4, "objective": "max"},
            "logic_low_v": {"target": 0.2, "objective": "min"},
            "output_swing_v": {"target": 1.2, "objective": "max"},
            "prop_delay_s": {"target": 5.0e-9, "objective": "min"},
            "Power": {"target": 0.1, "objective": "min", "qualification": "smoke"},
            "Active_Area": {"target": 2.0, "objective": "min"},
        },
        "sizing_variables": variables,
    }


def _current_mirror_sizing_variables(
    devices: list[MosDevice],
    output_port: str,
) -> list[dict[str, Any]]:
    output = output_port.lower()
    groups = (
        ("reference_nmos", [d for d in devices if d.is_nmos and d.terminals[0].lower() != output]),
        ("output_nmos", [d for d in devices if d.is_nmos and d.terminals[0].lower() == output]),
        ("reference_pmos", [d for d in devices if d.is_pmos and d.terminals[0].lower() != output]),
        ("output_pmos", [d for d in devices if d.is_pmos and d.terminals[0].lower() == output]),
    )
    variables: list[dict[str, Any]] = []
    for role, members in groups:
        if members:
            variables.extend(_device_group_variables(role, members))
    return variables


def _ota_config(
    *,
    design_id: str,
    top_cell: str,
    netlist: Path,
    source_config: Path,
    ports: dict[str, Any],
    devices: list[MosDevice],
    bias_mode: str,
) -> dict[str, Any]:
    variables = _ota_sizing_variables(devices, ports, bias_mode)
    bias_variable = "bias_voltage_v" if bias_mode == "voltage" else "ibias_current_uA"
    bias_default = 0.8 if bias_mode == "voltage" else 10.0
    return {
        "design_id": design_id,
        "top_cell": top_cell,
        "circuit_kind": "ota",
        "paths": {
            "analog_gym_root": "${ANALOG_GYM_ROOT}",
            "source_netlist": _portable_path(netlist),
            "source_config": _portable_path(source_config),
            "runs_dir": f"generated/analog_harness/{design_id}",
        },
        "ports": ports,
        "verification": {
            "scope": "mos_only_projection",
            "note": "OTA M2 closure uses MOS-only connectivity LVS/PEX.",
            "passive_aware": {"enabled": False},
        },
        "optimizer": {
            "backend": "analoggym_grpo",
            "analoggym_template_circuit": "five_transistor_ota",
            "random_seed": 152,
            "cold_start_sigma": 0.2,
        },
        "frontend_results": {"enabled": False, "max_candidates": 1, "sources": []},
        "policy": {"sizing_repair_reward_threshold": -0.25},
        "knowledge_transfer": {
            "enabled": True,
            "archive_dir": f"generated/analog_harness/{design_id}/knowledge_transfer",
            "min_reward": -0.25,
            "max_records": 32,
            "require_performance_feasible": True,
            "closure_levels": ["L4_layout_verified_mos_only", "L5_post_layout_nominal"],
            "preserve_model_artifacts": False,
        },
        "layout": {
            "pipeline": "tools/sky130_adapter/run_sky130_case_pipeline.py",
            "wsl_distro": "Ubuntu-24.04",
            "sky130a": "${SKY130A}",
            "required_magic_version": "8.3.411",
        },
        "simulation": {
            "source": "ota_template",
            "template": "ota",
            "ngspice_binary": "ngspice",
            "run_ngspice": True,
            "allow_proxy_fallback": False,
            "vdd": 1.8,
            "temp_c": 27.0,
            "vcm": 0.9,
            "load_cap_f": 1.0e-12,
            "input_step_v": 0.005,
            "ac_stop_hz": 1.0e9,
            "tran_step_s": 1.0e-9,
            "tran_stop_s": 300.0e-9,
            "step_time_s": 10.0e-9,
            "settling_tolerance_fraction": 0.01,
            "bias": {
                "mode": bias_mode,
                "variable": bias_variable,
                "default": bias_default,
            },
            "sky130_model_lib": "${SKY130A}/libs.tech/ngspice/sky130.lib.spice",
            "sky130_model_corner": "tt",
            "snap_sky130_mos_to_model_bins": False,
            "project_sky130_primitives_to_direct_models": False,
            "project_magical_macros_to_sky130": False,
            "pvt": {"enabled": False},
        },
        "performance": {
            "dcgain": {"target": 15.0, "objective": "max"},
            "GBW": {"target": 5.0e6, "objective": "max"},
            "phase_margin": {"target": 60.0, "objective": "max"},
            "Power": {"target": 0.05, "objective": "min"},
            "Active_Area": {"target": 20.0, "objective": "min"},
            "settlingTime": {"target": 1.0e-6, "objective": "min"},
        },
        "sizing_variables": variables,
    }


def _ota_sizing_variables(
    devices: list[MosDevice],
    ports: dict[str, Any],
    bias_mode: str,
) -> list[dict[str, Any]]:
    negative, positive = [str(item).lower() for item in ports["inputs"]]
    input_pair = [
        device
        for device in devices
        if device.terminals[1].lower() in {negative, positive}
    ]
    input_names = {device.instance for device in input_pair}
    load_pmos = [device for device in devices if device.is_pmos and device.instance not in input_names]
    grouped_names = input_names | {device.instance for device in load_pmos}
    tail = [
        device
        for device in devices
        if device.instance not in grouped_names
        and device.is_nmos
        and device.terminals[1].lower() == str(ports["bias"]).lower()
    ]
    grouped_names.update(device.instance for device in tail)
    groups: list[tuple[str, list[MosDevice]]] = []
    if input_pair:
        groups.append(("input_pair", input_pair))
    if load_pmos:
        groups.append(("load_pmos", load_pmos))
    if tail:
        groups.append(("tail_nmos", tail))
    groups.extend(
        (_slug(device.instance), [device])
        for device in devices
        if device.instance not in grouped_names
    )
    variables: list[dict[str, Any]] = []
    for role, members in groups:
        variables.extend(_device_group_variables(role, members))
    if bias_mode == "voltage":
        variables.append(
            {
                "name": "bias_voltage_v",
                "kind": "testbench",
                "param": "bias_voltage",
                "min": 0.5,
                "max": 1.2,
                "step": 0.01,
                "init": 0.8,
            }
        )
    else:
        variables.append(
            {
                "name": "ibias_current_uA",
                "kind": "testbench",
                "param": "ibias_current",
                "min": 1.0,
                "max": 100.0,
                "step": 0.5,
                "init": 10.0,
            }
        )
    return variables


def _device_group_variables(role: str, devices: list[MosDevice]) -> list[dict[str, Any]]:
    instances = [device.instance for device in devices]
    variables: list[dict[str, Any]] = []
    for param in ("w", "l"):
        raw_values = [device.params.get(param) for device in devices]
        if not raw_values or any(value is None for value in raw_values):
            continue
        initial = sum(spice_value(str(value), "u") for value in raw_values) / len(raw_values)
        if param == "w":
            minimum, maximum, step = 0.42, max(12.0, initial * 8.0), 0.02
        else:
            minimum, maximum, step = 0.15, max(2.0, initial * 8.0), 0.01
        variables.append(
            {
                "name": f"{role}_{param}",
                "kind": "device",
                "instances": list(instances),
                "param": param,
                "min": minimum,
                "max": round(maximum, 8),
                "step": step,
                "init": round(initial, 8),
                "unit": "u",
            }
        )
    for param, maximum in (("nf", 8), ("multi", 16)):
        raw_values = [device.params.get(param) for device in devices]
        if not raw_values or any(value is None for value in raw_values):
            continue
        initial = max(1, int(round(sum(float(str(value)) for value in raw_values) / len(raw_values))))
        variables.append(
            {
                "name": f"{role}_{param}",
                "kind": "device",
                "instances": list(instances),
                "param": param,
                "min": 1,
                "max": maximum,
                "step": 1,
                "init": initial,
                "integer": True,
            }
        )
    return variables


def _resolve_source_config(netlist: Path, top_cell: str, explicit: Path | None) -> Path:
    if explicit is not None:
        resolved = explicit.expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"source MAGICAL config not found: {resolved}")
        return resolved
    stems = [top_cell, netlist.stem]
    for suffix in ("_magical", "_raw"):
        if netlist.stem.endswith(suffix):
            stems.append(netlist.stem[: -len(suffix)])
    for stem in dict.fromkeys(stems):
        candidate = netlist.parent / f"{stem}.json"
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        f"could not auto-discover MAGICAL JSON next to {netlist}; use --source-config"
    )


def _portable_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path.resolve())


def _slug(value: str) -> str:
    text = "".join(character.lower() if character.isalnum() else "_" for character in value)
    return "_".join(part for part in text.split("_") if part)
