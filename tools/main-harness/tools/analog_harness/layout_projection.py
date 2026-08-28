"""Build the MAGICAL-readable MOS-only view of a parameterized candidate."""

from __future__ import annotations

import re
from typing import Any

from .design_init.netlist_parser import (
    _safe_parameter_expression,
    logical_lines,
    parse_subcircuit,
    spice_value,
)


def build_magical_mos_projection(text: str, top_cell: str) -> tuple[str, dict[str, Any]]:
    """Resolve AnalogGym parameters and omit non-MOS physical devices."""

    parameters: dict[str, float] = {}
    token_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^\s]+)")
    for line in logical_lines(text):
        if not line.lstrip().lower().startswith(".param"):
            continue
        for match in token_re.finditer(line):
            try:
                parameters[match.group(1).lower()] = _parameter_value(match.group(2), parameters)
            except ValueError:
                continue

    parsed = parse_subcircuit(text, top_cell)
    output = [f".subckt {parsed.name} {' '.join(parsed.ports)}".rstrip()]
    for device in parsed.mos_devices:
        length = _resolve(device.params.get("l"), parameters, device.instance, "l")
        width = _resolve(device.params.get("w"), parameters, device.instance, "w")
        multi_expression = device.params.get("multi", device.params.get("m", "1"))
        fingers_expression = device.params.get("nf", "1")
        multi = max(1, int(round(_resolve(multi_expression, parameters, device.instance, "multi"))))
        fingers = max(1, int(round(_resolve(fingers_expression, parameters, device.instance, "nf"))))
        output.append(
            " ".join(
                [
                    device.instance,
                    *device.terminals,
                    device.model,
                    f"l={length:.12g}u",
                    f"w={width:.12g}u",
                    f"multi={multi}",
                    f"nf={fingers}",
                ]
            )
        )
    output.append(f".ends {parsed.name}")

    passive_count = 0
    ignored_source_count = 0
    for line in logical_lines(text):
        stripped = line.strip()
        if not stripped or stripped[0] in ".*" or stripped.lower().startswith(("xm", "m")):
            continue
        if stripped[0].lower() in {"c", "r", "l"}:
            passive_count += 1
        else:
            ignored_source_count += 1
    report = {
        "schema_version": "magical_mos_projection.v1",
        "top_cell": parsed.name,
        "mos_device_count": len(parsed.mos_devices),
        "dropped_passive_count": passive_count,
        "ignored_nonphysical_source_count": ignored_source_count,
        "verification_scope": "mos_only_projection",
        "passive_overlay_scope": "hybrid_passive_overlay_for_post_layout_simulation",
    }
    return "\n".join(output) + "\n", report


def _resolve(expression: str | None, parameters: dict[str, float], instance: str, field: str) -> float:
    if expression is None:
        raise ValueError(f"MOS {instance} is missing required {field} parameter")
    try:
        return _safe_parameter_expression(expression, parameters)
    except ValueError as exc:
        try:
            return spice_value(expression, target_unit="u")
        except ValueError:
            raise ValueError(f"could not resolve MOS {instance} {field}={expression}") from exc


def _parameter_value(expression: str, parameters: dict[str, float]) -> float:
    try:
        return _safe_parameter_expression(expression, parameters)
    except ValueError:
        cleaned = expression.strip().strip("'\"")
        if cleaned.lower().endswith("count"):
            return spice_value(cleaned[:-5], target_unit="")
        return spice_value(cleaned, target_unit="u")
