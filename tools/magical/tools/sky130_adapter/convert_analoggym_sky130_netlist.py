#!/usr/bin/env python3
"""Convert an AnalogGym Sky130 netlist into a MAGICAL-readable netlist."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from audit_analoggym_magical_adapter_case import (
    SUPPORTED_MAGICAL_MODELS,
    Instance,
    parse_netlist,
    parse_vars,
    resolve_param,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert AnalogGym Sky130 SPICE to MAGICAL syntax.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--vars", dest="vars_path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument(
        "--unsupported-cap-policy",
        choices=("block", "omit-with-report", "map-mim-to-cfmom-2t"),
        default="block",
        help="How to handle unsupported MIM capacitors in the first adapter smoke path.",
    )
    parser.add_argument(
        "--mos-fold-policy",
        choices=("preserve", "force-nf1", "collapse-nf-multi", "expand-nf-multi", "expand-nf-keep-multi"),
        default="preserve",
        help=(
            "Experimental MAGICAL adapter policy for MOS arrays. preserve keeps resolved nf/multi; "
            "force-nf1 only emits nf=1; collapse-nf-multi folds multi into width and emits nf=1 multi=1; "
            "expand-nf-multi materializes nf*multi parallel nf=1/multi=1 primitives; "
            "expand-nf-keep-multi materializes nf parallel nf=1 primitives while preserving multi."
        ),
    )
    return parser.parse_args()


def format_um(value: float) -> str:
    if value < 1.0:
        return f"{value * 1000:g}n"
    return f"{value:g}u"


def format_int(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:g}"


def resolve_required_float(inst: Instance, key: str, variables: dict[str, float]) -> float:
    if key not in inst.params:
        raise ValueError(f"{inst.name} missing required parameter {key}")
    result = resolve_param(inst.params[key], variables)
    if result["status"] != "resolved":
        raise ValueError(f"{inst.name} parameter {key} unresolved: {inst.params[key]}")
    return float(result["value"])


def resolve_optional_float(inst: Instance, keys: tuple[str, ...], variables: dict[str, float], default: float) -> float:
    for key in keys:
        if key not in inst.params:
            continue
        result = resolve_param(inst.params[key], variables)
        if result["status"] != "resolved":
            raise ValueError(f"{inst.name} parameter {key} unresolved: {inst.params[key]}")
        return float(result["value"])
    return default


def require_positive_int(value: float, context: str) -> int:
    if abs(value - round(value)) > 1e-9 or value <= 0:
        raise ValueError(f"{context} must resolve to a positive integer, got {value:g}")
    return int(round(value))


def convert_mos_instance(inst: Instance, variables: dict[str, float], mos_fold_policy: str = "preserve") -> tuple[str, dict[str, Any]]:
    if len(inst.pins) != 4:
        raise ValueError(f"{inst.name} MOS instance must have 4 pins")
    length = resolve_required_float(inst, "l", variables)
    width = resolve_required_float(inst, "w", variables)
    nf = resolve_optional_float(inst, ("nf",), variables, 1.0)
    multi_key = "multi" if "multi" in inst.params else "m"
    multi = resolve_required_float(inst, multi_key, variables)
    output_width = width
    output_nf = nf
    output_multi = multi
    fold_record: dict[str, Any] = {
        "mos_fold_policy": mos_fold_policy,
        "original_width_um": width,
        "original_nf": nf,
        "original_multi": multi,
    }
    if mos_fold_policy == "force-nf1":
        output_nf = 1.0
        fold_record.update(
            {
                "forced_nf": output_nf,
                "meaning": (
                    "Experimental MAGICAL smoke-path workaround: force nf=1 to avoid multi-finger PCell "
                    "terminal ambiguity while preserving resolved width and multi metadata. This does not "
                    "materialize true multi-finger/multi-instance geometry."
                ),
            }
        )
    elif mos_fold_policy == "collapse-nf-multi":
        output_width = width * multi
        output_nf = 1.0
        output_multi = 1.0
        fold_record.update(
            {
                "folded_width_um": output_width,
                "folded_nf": output_nf,
                "folded_multi": output_multi,
                "meaning": (
                    "Experimental MAGICAL smoke-path workaround: fold multi into device width and force "
                    "nf=1/multi=1 to avoid MAGICAL multi-finger PCell terminal ambiguity. This is not a "
                    "PDK-exact replacement for true multi-finger layout."
                ),
            }
        )
    name = (inst.name[1:] if inst.name.upper().startswith("XM") else inst.name)
    if name and name[0].islower():
        name = name[0].upper() + name[1:]
    line = (
        f"{name} ({' '.join(inst.pins)}) {inst.model} "
        f"l={format_um(length)} w={format_um(output_width)} "
        f"multi={format_int(output_multi)} nf={format_int(output_nf)}"
    )
    return line, fold_record


def convert_mos_instance_expanded(
    inst: Instance, variables: dict[str, float], mos_fold_policy: str = "expand-nf-multi"
) -> tuple[list[str], dict[str, Any]]:
    if len(inst.pins) != 4:
        raise ValueError(f"{inst.name} MOS instance must have 4 pins")
    length = resolve_required_float(inst, "l", variables)
    width = resolve_required_float(inst, "w", variables)
    nf = resolve_optional_float(inst, ("nf",), variables, 1.0)
    multi_key = "multi" if "multi" in inst.params else "m"
    multi = resolve_required_float(inst, multi_key, variables)
    if mos_fold_policy == "expand-nf-keep-multi":
        expanded_count = require_positive_int(nf, f"{inst.name} nf")
        target_multi = multi
        expansion_basis = "nf"
    else:
        expanded_count = require_positive_int(nf * multi, f"{inst.name} nf*multi")
        target_multi = 1.0
        expansion_basis = "nf*multi"
    base_name = inst.name[1:] if inst.name.upper().startswith("XM") else inst.name
    if base_name and base_name[0].islower():
        base_name = base_name[0].upper() + base_name[1:]
    lines = [
        (
            f"{base_name}_nf1_{index} ({' '.join(inst.pins)}) {inst.model} "
            f"l={format_um(length)} w={format_um(width)} multi={format_int(target_multi)} nf=1"
        )
        for index in range(expanded_count)
    ]
    record = {
        "mos_fold_policy": mos_fold_policy,
        "original_width_um": width,
        "original_nf": nf,
        "original_multi": multi,
        "expanded_instance_count": expanded_count,
        "expansion_basis": expansion_basis,
        "target_nf": 1.0,
        "target_multi": target_multi,
        "expanded_outputs": lines,
        "meaning": (
            "Experimental MAGICAL workaround: materialize resolved MOS folding as parallel nf=1 "
            "primitive devices to avoid the current multi-finger PCell terminal/extraction ambiguity. "
            "This preserves the source terminal nets but is not yet a PDK-exact matched-array layout strategy."
        ),
    }
    return lines, record


SUPPORTED_BEHAVIORAL_MODELS = {
    "behavioral_capacitor": "capacitor",
    "behavioral_current_source": "current_source",
}


def is_sky130_mim_cap(inst: Instance) -> bool:
    return inst.model == "sky130_fd_pr__cap_mim_m3_1"


def is_behavioral_cap(inst: Instance) -> bool:
    return inst.model == "behavioral_capacitor"


def is_behavioral_current_source(inst: Instance) -> bool:
    return inst.model == "behavioral_current_source"


def convert_behavioral_cap_instance(inst: Instance, variables: dict[str, float]) -> tuple[str, dict[str, Any]]:
    """Map a behavioral capacitor (C element) to cfmom_2t with estimated geometry."""
    if len(inst.pins) != 2:
        raise ValueError(f"{inst.name} capacitor must have 2 pins")
    raw_expr = inst.params.get("value", "0").strip().strip("'\"")
    cap_value = resolve_param(raw_expr, variables)
    if cap_value["status"] != "resolved":
        raise ValueError(f"{inst.name} capacitor value unresolved: {raw_expr}")
    cap_farads = float(cap_value["value"])
    # Rough estimate: cfmom_2t ~1 fF/µm² in Sky130 → estimate nr/lr from cap value
    # For < 1pF use small geometry; for >=1pF scale proportionally
    cap_femto = cap_farads * 1e15
    nr = max(1, int(round(cap_femto / 5.0)))  # ~5 fF per nr unit
    lr_um = max(1.0, cap_femto / 10.0)  # ~10 fF per µm
    name = inst.name[0].upper() + inst.name[1:] if inst.name else inst.name
    line = (
        f"{name} ({' '.join(inst.pins)}) cfmom_2t "
        f"nr={nr} lr={lr_um}u w=70n s=70n stm=2 spm=6 "
        f"multi=1 ftip=140n"
    )
    record = {
        "name": inst.name,
        "source_model": "behavioral_capacitor",
        "target_model": "cfmom_2t",
        "device_class": "capacitor",
        "mapping_status": "needs_validation",
        "mapping_kind": "value_to_geometry_estimate",
        "source_value_f": cap_farads,
        "mapped_params": {
            "nr": nr,
            "lr_um": lr_um,
            "w": "70n",
            "s": "70n",
            "stm": "2",
            "spm": "6",
            "multi": 1,
            "ftip": "140n",
        },
    }
    return line, record


def convert_behavioral_current_source_instance(inst: Instance, variables: dict[str, float]) -> dict[str, Any]:
    """Record a behavioral current source — omitted from layout (testbench-only)."""
    raw_expr = inst.params.get("value", "0").strip().strip("'\"")
    current_value = resolve_param(raw_expr, variables)
    return {
        "name": inst.name,
        "source_model": "behavioral_current_source",
        "device_class": "current_source",
        "omission_reason": "behavioral_current_source_is_testbench_only",
        "source_value": raw_expr,
        "resolved_value": current_value["value"] if current_value["status"] == "resolved" else None,
    }


def convert_mim_cap_instance(inst: Instance, variables: dict[str, float]) -> tuple[str, dict[str, Any]]:
    if len(inst.pins) != 2:
        raise ValueError(f"{inst.name} MIM capacitor instance must have 2 pins")
    name = inst.name[1:] if inst.name.upper().startswith("X") else inst.name
    nr = resolve_optional_float(inst, ("mf", "m", "multi"), variables, 1.0)
    lr = resolve_optional_float(inst, ("l",), variables, 1.0)
    multi = resolve_optional_float(inst, ("m", "multi", "mf"), variables, nr)
    line = (
        f"{name} ({' '.join(inst.pins)}) cfmom_2t "
        f"nr={format_int(nr)} lr={format_um(lr)} w=70n s=70n stm=2 spm=6 "
        f"multi={format_int(multi)} ftip=140n"
    )
    record = {
        "name": inst.name,
        "source_model": inst.model,
        "target_model": "cfmom_2t",
        "device_class": inst.device_class,
        "mapping_status": "needs_validation",
        "mapping_kind": "geometric_proxy",
        "source_params": inst.params,
        "mapped_params": {
            "nr": format_int(nr),
            "lr": format_um(lr),
            "w": "70n",
            "s": "70n",
            "stm": "2",
            "spm": "6",
            "multi": format_int(multi),
            "ftip": "140n",
        },
        "meaning": (
            "AnalogGym Sky130 MIM capacitor is mapped to MAGICAL's generic cfmom_2t primitive "
            "for adapter smoke testing. This is not yet a PDK-exact MIM replacement."
        ),
    }
    return line, record


def build_report(
    input_path: Path,
    output_path: Path,
    subckt_name: str,
    ports: list[str],
    converted: list[dict[str, Any]],
    mapped: list[dict[str, Any]],
    omitted: list[dict[str, Any]],
    status: str,
) -> dict[str, Any]:
    return {
        "schema_version": "analoggym_magical_conversion_report.v1",
        "status": status,
        "source_netlist": str(input_path),
        "output_netlist": str(output_path),
        "top_cell": subckt_name,
        "ports": ports,
        "converted_instances": converted,
        "mapped_instances": mapped,
        "omitted_instances": omitted,
    }


def convert(
    input_path: Path,
    vars_path: Path,
    output_path: Path,
    report_path: Path,
    unsupported_cap_policy: str,
    mos_fold_policy: str = "preserve",
) -> dict[str, Any]:
    subckt_name, ports, instances = parse_netlist(input_path.read_text(encoding="utf-8", errors="replace"))
    variables = parse_vars(vars_path.read_text(encoding="utf-8", errors="replace"))
    converted: list[dict[str, Any]] = []
    mapped: list[dict[str, Any]] = []
    omitted: list[dict[str, Any]] = []
    output_lines = [f"subckt {subckt_name} {' '.join(ports)}"]

    ALL_SUPPORTED = {**{m: "mos" for m in SUPPORTED_MAGICAL_MODELS}, **SUPPORTED_BEHAVIORAL_MODELS}
    unsupported = [inst for inst in instances if inst.model not in ALL_SUPPORTED]
    if unsupported and unsupported_cap_policy == "block":
        report = build_report(input_path, output_path, subckt_name, ports, converted, [], [], "blocked")
        report["unsupported_instances"] = [
            {"name": inst.name, "model": inst.model, "device_class": inst.device_class} for inst in unsupported
        ]
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        models = ", ".join(sorted({inst.model for inst in unsupported}))
        raise SystemExit(f"unsupported AnalogGym devices for MAGICAL conversion: {models}")

    for inst in instances:
        if inst.model in SUPPORTED_MAGICAL_MODELS:
            if mos_fold_policy in {"expand-nf-multi", "expand-nf-keep-multi"}:
                lines, fold_record = convert_mos_instance_expanded(inst, variables, mos_fold_policy)
                output_lines.extend(lines)
                converted.append({"name": inst.name, "model": inst.model, "output": lines[0], **fold_record})
            else:
                line, fold_record = convert_mos_instance(inst, variables, mos_fold_policy)
                output_lines.append(line)
                converted.append({"name": inst.name, "model": inst.model, "output": line, **fold_record})
            continue
        if unsupported_cap_policy == "map-mim-to-cfmom-2t" and is_sky130_mim_cap(inst):
            line, record = convert_mim_cap_instance(inst, variables)
            output_lines.append(line)
            mapped.append({**record, "output": line})
            continue
        if is_behavioral_cap(inst):
            line, record = convert_behavioral_cap_instance(inst, variables)
            output_lines.append(line)
            mapped.append({**record, "output": line})
            continue
        if is_behavioral_current_source(inst):
            record = convert_behavioral_current_source_instance(inst, variables)
            omitted.append(record)
            continue
        omitted.append({"name": inst.name, "model": inst.model, "device_class": inst.device_class, "reason": "unsupported_model"})

    output_lines.append(f"ends {subckt_name}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")

    report = build_report(input_path, output_path, subckt_name, ports, converted, mapped, omitted, "converted")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    args = parse_args()
    report = convert(
        args.input.resolve(),
        args.vars_path.resolve(),
        args.output.resolve(),
        args.report.resolve(),
        args.unsupported_cap_policy,
        args.mos_fold_policy,
    )
    print(f"status={report['status']}")
    print(f"converted_instances={len(report['converted_instances'])}")
    print(f"mapped_instances={len(report['mapped_instances'])}")
    print(f"omitted_instances={len(report['omitted_instances'])}")
    print(f"output={args.output}")
    print(f"report={args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
