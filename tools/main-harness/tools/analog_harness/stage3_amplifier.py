#!/usr/bin/env python3
"""Generate reproducible non-LDO AnalogGym amplifier coverage inputs.

This helper deliberately creates observation-only physical-closure configs:
the first candidate uses the public design-variable defaults and no candidate
search is requested by the batch plan.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import yaml

from .design_init.netlist_parser import parse_subcircuit
from .stage2_audit import _device_counts


WAVES = {
    "A": (
        "Alfio_RAFFC_Pin_3",
        "Sau_CFCC_Pin_3",
        "Ramos_PFC_Pin_3",
        "Leung_DFCFC1_Pin_3",
        "Leung_DFCFC2_Pin_3",
        "HoiLee_AFFC_Pin_3",
        "Peng_ACBC_Pin_3",
    ),
    "B": ("Leung_NMCNR_Pin_3", "Tan_CLIA_Pin_3"),
    "C": ("Qu2017_AZC_Pin_3", "Yan_AZ_Pin_3"),
}

# These source-level pairs are inferred by MAGICAL's generic primary-cell
# detector, but their realized PCells have unequal bounding boxes because of
# effective multiplicity or topology-specific geometry.  Retain every
# geometrically valid symmetry; waive only these assertion-proven pairs.
SYMMETRY_WAIVERS = {
    "Alfio_RAFFC_Pin_3": [["xm21", "xm22"], ["xm14", "xm13"]],
    "HoiLee_AFFC_Pin_3": [["xm15", "xm14"]],
    "Leung_DFCFC1_Pin_3": [["xm15", "xm14"]],
    "Leung_DFCFC2_Pin_3": [["xm15", "xm14"]],
    # ConstGen sees only unit PCell W/L/NF here and therefore misses the
    # projected multi=4 versus multi=16 geometry mismatch.  xm14 is the VB3
    # diode-connected bias device; xm13 belongs to the DM_1/net56 branch, so
    # this is not a source-level matched pair.
    "Leung_NMCNR_Pin_3": [["xm14", "xm13"]],
    "Peng_ACBC_Pin_3": [["xm15", "xm14"]],
    "Ramos_PFC_Pin_3": [["xm14", "xm13"]],
    "Sau_CFCC_Pin_3": [["xm10", "xm7"], ["xm22", "xm23"], ["xm14", "xm13"]],
    "Tan_CLIA_Pin_3": [["xm12", "xm14"]],
}

# Keep circuit-specific physical experiments explicit and reproducible.  Sau's
# default proximity grouping created a locally unroutable six-terminal VB4
# cluster.  Ramos also keeps it disabled because the controlled PMOS-reduction
# comparison removed `vout` from the first failed-routing set.  Ramos
# cand_0011 proved that the boundary-spacing table is applied only after
# routing and leaves the seven-net blocker unchanged.  The next scoped
# experiment therefore changed only the long-net wire resource, using the
# same 0.1-um width that closed DFCFC2.  That routes cand_0012 but a 3x3 via
# merges DM_2 into gnda, so the final bounded experiment keeps the proven
# narrow wire and changes only long-net vias to 2x2; no override changes
# router logic.
MAGICAL_CONFIG_OVERRIDES = {
    # DFCFC1 cand_0003 reaches pre-layout PVT and then leaves only the long
    # vout/net043 routes open.  Test the same single, reversible long-net wire
    # resource change that closed its DFCFC2 sibling; placement and vias stay
    # at their defaults.
    "Leung_DFCFC1_Pin_3": {
        "signalAnalogWireWidthTable": [[0, 0.1]],
    },
    # DFCFC2 cand_0004 proved that reducing only the 3x3 long-net vias did not
    # change the final three-net blocker.  Restore the default vias and test
    # only the other length-triggered resource: keep long analog wires at the
    # already-supported 0.1-um width.
    "Leung_DFCFC2_Pin_3": {
        "signalAnalogWireWidthTable": [[0, 0.1]],
    },
    "Sau_CFCC_Pin_3": {"useDeviceProximity": False},
    "Ramos_PFC_Pin_3": {
        "useDeviceProximity": False,
        "signalAnalogWireWidthTable": [[0, 0.1]],
        "signalAnalogViaCutsTable": [[0, 2, 1, 2], [80, 4, 2, 2]],
    },
    # Qu2017's default proximity placement reproducibly merges vdda and gnda
    # during power routing while preserving all 25 MOS devices.  Disabling
    # only proximity grouping changes placement, keeps all eleven PMOS NWELL
    # bulk pins connected, and closes 21/21 connectivity nets; power widths,
    # pin promotion, and routing rules remain at their defaults.
    "Qu2017_AZC_Pin_3": {
        "useDeviceProximity": False,
    },
    # Yan routes every signal net and repeatedly fails only the ten-pin gnda
    # power net at the default 0.5-um width.  Use the existing legal 0.3-um
    # power width without changing its stripe, pins, vias, or placement.
    "Yan_AZ_Pin_3": {"powerWireWidthTable": [[0, 0.3]]},
}

MAGICAL_ENV = {
    "MAGICAL_ANAROUTE_PYTHONPATH": (
        "/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/"
        "preflight/anaroute_release_module"
    ),
}

REQUIRED_MAGIC_VERSION = "8.3.637"

_PARAMETER_RE = re.compile(r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>[^\s]+)")
_VALUE_RE = re.compile(r"^(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?P<unit>[A-Za-z]*)$")


def build_manifest(bench_root: Path) -> dict[str, Any]:
    """Return the Stage 3 wave inventory and source readiness evidence."""

    amplifier = bench_root / "AnalogGym" / "Amplifier"
    records: list[dict[str, Any]] = []
    for wave, names in WAVES.items():
        for name in names:
            source = amplifier / "spice_netlist" / name
            variables = amplifier / "design_variables" / name
            parsed = parse_subcircuit(source)
            counts = _device_counts(source.read_text(encoding="utf-8", errors="replace"))
            records.append(
                {
                    "wave": wave,
                    "source_name": name,
                    "design_id": parsed.name,
                    "source_netlist": str(source),
                    "design_variables": str(variables),
                    "ports": list(parsed.ports),
                    "devices": counts,
                    "source_ready": source.is_file() and variables.is_file(),
                    "passive_boundary": "mos_only_projection + hybrid_passive_overlay",
                }
            )
    return {
        "schema_version": "stage3_amplifier_manifest.v1",
        "scope": "non-LDO AnalogGym amplifier coverage; no GRPO or sizing search",
        "waves": {key: list(value) for key, value in WAVES.items()},
        "circuits": records,
    }


def build_config(bench_root: Path, source_name: str, wave: str) -> dict[str, Any]:
    """Build a portable, default-sizing config for one public amplifier."""

    if wave not in WAVES or source_name not in WAVES[wave]:
        raise ValueError(f"{source_name} is not assigned to Stage 3 wave {wave}")
    amplifier = bench_root / "AnalogGym" / "Amplifier"
    source = amplifier / "spice_netlist" / source_name
    variables_path = amplifier / "design_variables" / source_name
    if not source.is_file() or not variables_path.is_file():
        raise FileNotFoundError(f"missing source or design variables for {source_name}")
    parsed = parse_subcircuit(source)
    defaults = _design_variable_defaults(variables_path.read_text(encoding="utf-8", errors="replace"))
    sizing_variables = _sizing_variables(defaults)
    if not sizing_variables:
        raise ValueError(f"no usable sizing variables in {variables_path}")
    design_id = parsed.name.lower()
    source_relative = f"${{ANALOG_BENCH_ROOT}}/AnalogGym/Amplifier/spice_netlist/{source_name}"
    return {
        "design_id": design_id,
        "top_cell": parsed.name,
        "circuit_kind": "analoggym_amplifier",
        "paths": {
            "analog_gym_root": "${ANALOG_GYM_ROOT}",
            "source_netlist": source_relative,
            "source_config": "examples/smcnr_se_2st_amp_sky130_try/smcnr_se_2st_amp.json",
            "runs_dir": f"generated/analog_harness/stage3_amplifier_coverage_v1/{wave.lower()}/{design_id}",
        },
        "ports": {
            "vdd": "vdda",
            "vss": "gnda",
            "inputs": {"negative": "vinn", "positive": "vinp"},
            "output": "vout",
        },
        "verification": {
            "scope": "mos_only_projection",
            "note": "Physical closure only; passive-inclusive full-GDS LVS is not implied.",
            "passive_aware": {"enabled": False},
        },
        "optimizer": {
            "backend": "deterministic_fallback",
            "analoggym_template_circuit": "amp_stage3_observation_only",
            "random_seed": 152,
            "cold_start_sigma": 0.0,
            "deterministic_feedback_enabled": False,
        },
        "frontend_results": {"enabled": False, "max_candidates": 0, "sources": []},
        "policy": {"sizing_repair_reward_threshold": -1.0},
        "knowledge_transfer": {"enabled": False, "preserve_model_artifacts": False},
        "layout": {
            "pipeline": "tools/sky130_adapter/run_sky130_case_pipeline.py",
            "sky130a": "${SKY130A}",
            "required_magic_version": REQUIRED_MAGIC_VERSION,
            "magical_env": dict(MAGICAL_ENV),
            "symmetry_constraint_waivers": SYMMETRY_WAIVERS.get(source_name, []),
            **(
                {"magical_config_overrides": MAGICAL_CONFIG_OVERRIDES[source_name]}
                if source_name in MAGICAL_CONFIG_OVERRIDES
                else {}
            ),
        },
        "simulation": {
            "source": "analoggym_public_sky130_projection",
            "template": "analoggym_amplifier",
            "measurement_contract": f"{design_id}_sky130_exploratory_v1",
            "ngspice_binary": "ngspice",
            "run_ngspice": True,
            "run_pre_layout_pvt": True,
            "allow_proxy_fallback": False,
            "vdd": 1.8,
            "vcm": 0.45,
            "temp_c": 27.0,
            "load_cap_f": 5.0e-10,
            "transient_low_v": 0.3,
            "transient_high_v": 0.5,
            "transient_pulse_width_s": 2.0e-4,
            "transient_pulse_period_s": 1.0,
            "ac_stop_hz": 1.0e9,
            "tran_step_s": 1.0e-6,
            "tran_stop_s": 4.01e-4,
            "step_time_s": 1.0e-6,
            "settling_tolerance_fraction": 0.01,
            "sky130_model_lib": "${SKY130A}/libs.tech/ngspice/sky130.lib.spice",
            "sky130_model_corner": "tt",
            "snap_sky130_mos_to_model_bins": False,
            "project_sky130_primitives_to_direct_models": False,
            "project_magical_macros_to_sky130": False,
            "pvt": {
                "enabled": True,
                "require_all_corners": True,
                "corners": [
                    {"name": "tt_1v8_27C", "model_corner": "tt", "vdd": 1.8, "temp_c": 27.0, "vcm": 0.45},
                    {"name": "ss_1v62_125C", "model_corner": "ss", "vdd": 1.62, "temp_c": 125.0, "vcm": 0.405},
                    {"name": "ff_1v98_-25C", "model_corner": "ff", "vdd": 1.98, "temp_c": -25.0, "vcm": 0.495},
                ],
            },
        },
        "performance": {},
        "performance_reporting": {"mode": "observation_only", "reason": "Stage 3 physical coverage"},
        "sizing_variables": sizing_variables,
    }


def _design_variable_defaults(text: str) -> dict[str, tuple[float, str]]:
    defaults: dict[str, tuple[float, str]] = {}
    for match in _PARAMETER_RE.finditer(text):
        value_match = _VALUE_RE.match(match.group("value").strip().strip("'\""))
        if not value_match:
            continue
        name = match.group("name")
        defaults[name] = (float(value_match.group("number")), value_match.group("unit").lower())
    return defaults


def _sizing_variables(defaults: dict[str, tuple[float, str]]) -> list[dict[str, Any]]:
    variables: list[dict[str, Any]] = []
    for parameter, (value, source_unit) in sorted(defaults.items(), key=lambda item: item[0].lower()):
        upper = parameter.upper()
        if upper in {"CLOAD", "VCM"}:
            continue
        normalized_value = _normalized_value(value, source_unit, upper)
        entry: dict[str, Any] = {
            "name": parameter.lower(),
            "kind": "parameter",
            "param": parameter,
            "init": normalized_value,
        }
        if "_M_" in upper:
            entry.update({"min": 1, "max": max(50, int(round(value)) * 4), "step": 1, "integer": True})
        elif upper.startswith("CAPACITOR_"):
            capacitor_step = 0.001 if source_unit == "f" else 0.05
            entry.update(
                {
                    "min": capacitor_step,
                    "max": max(10.0, normalized_value * 4),
                    "step": capacitor_step,
                    "unit": "p",
                }
            )
        elif upper.startswith("CURRENT_"):
            entry.update(
                {
                    "min": min(1.0, normalized_value),
                    "max": max(100.0, normalized_value * 4),
                    "step": 0.5,
                    "unit": "u",
                }
            )
        elif "_L_" in upper or "_W_" in upper:
            entry.update({"min": 0.5, "max": max(10.0, value * 4), "step": 0.1})
        else:
            entry.update({"min": max(value * 0.25, 1.0e-6), "max": max(value * 4, 1.0), "step": max(value * 0.05, 1.0e-6)})
            if source_unit:
                entry["unit"] = source_unit
        variables.append(entry)
    return variables


def _normalized_value(value: float, source_unit: str, parameter: str) -> float | int:
    scale_to_si = {"": 1.0, "f": 1.0e-15, "p": 1.0e-12, "n": 1.0e-9, "u": 1.0e-6, "m": 1.0e-3}
    if parameter.startswith("CAPACITOR_") and source_unit in scale_to_si:
        return round(value * scale_to_si[source_unit] / 1.0e-12, 12)
    if parameter.startswith("CURRENT_") and source_unit in scale_to_si:
        return round(value * scale_to_si[source_unit] / 1.0e-6, 12)
    return int(round(value)) if "_M_" in parameter else value


def write_stage3_inputs(bench_root: Path, output_dir: Path) -> dict[str, Any]:
    manifest = build_manifest(bench_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "stage3_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    config_dir = output_dir / "configs"
    config_dir.mkdir(exist_ok=True)
    for wave, sources in WAVES.items():
        for source_name in sources:
            config = build_config(bench_root, source_name, wave)
            destination = config_dir / f"{config['design_id']}.yaml"
            destination.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--analog-bench", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = write_stage3_inputs(args.analog_bench.resolve(), args.output_dir.resolve())
    print(json.dumps({"status": "generated", "circuit_count": len(manifest["circuits"]), "output_dir": str(args.output_dir)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
