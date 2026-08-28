#!/usr/bin/env python3
"""Generate the reproducible lightweight AnalogGym stage-two circuit audit."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from .design_init.netlist_parser import parse_subcircuit


def build_audit(analog_gym: Path) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    amplifier = analog_gym / "Amplifier"
    for source in sorted((amplifier / "spice_netlist").iterdir()):
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8", errors="replace")
        try:
            parsed = parse_subcircuit(text)
        except ValueError:
            parsed = None
        counts = _device_counts(text)
        records.append(
            {
                "circuit_name": source.name,
                "category": "Amplifier",
                "source_netlist": str(source),
                "source_format": "SPICE subcircuit (public Sky130 projection)",
                "top_cell": parsed.name if parsed else None,
                "ports": list(parsed.ports) if parsed else [],
                "devices": counts,
                "netlist_complete": bool(parsed and parsed.mos_devices),
                "testbench_complete": bool(parsed),
                "testbenches": [
                    str(amplifier / "amp_spice_testbench" / "TB_Amplifier_ACDC.cir"),
                    str(amplifier / "amp_spice_testbench" / "TB_Amplifier_Tran.cir"),
                ],
                "original_models_and_simulators": {
                    "schematic_export": "TSMC22ULL Spectre; absolute proprietary model path unavailable",
                    "public_projection": "Sky130 ngspice",
                },
                "circuit_adapter": {
                    "existing_ota_before_stage2": "not directly applicable: five ports and internal bias source",
                    "stage2": "analoggym_amplifier" if parsed else "not applicable: source file empty",
                },
                "sky130_projection_obstacles": [
                    "TSMC22 reference model unavailable, so original-process metrics remain reference-only",
                    "symbolic global parameter expressions must be resolved before Sky130 wrapper normalization",
                ],
                "magical_layout_obstacles": _amplifier_layout_obstacles(counts),
                "recommended_measurement_template": "analoggym_amplifier_reference_v1",
                "difficulty": _amplifier_difficulty(counts),
                "recommendation": (
                    _amplifier_recommendation(source.name, counts)
                    if parsed
                    else "reject: audited SPICE source is empty"
                ),
            }
        )

    ldo = analog_gym / "Low Dropout Regulator"
    for source in sorted((ldo / "design_variables").glob("ldo_*.txt")):
        parsed = parse_subcircuit(source)
        counts = _device_counts(source.read_text(encoding="utf-8", errors="replace"))
        stem = source.stem
        testbenches = [
            ldo / "ldo_spice_testbench" / f"{stem}_acdc.cir",
            ldo / "ldo_spice_testbench" / f"{stem}_tran.cir",
        ]
        records.append(
            {
                "circuit_name": stem,
                "category": "Low Dropout Regulator",
                "source_netlist": str(source),
                "source_format": "SPICE subcircuit using Sky130 primitive wrappers",
                "top_cell": parsed.name,
                "ports": list(parsed.ports),
                "devices": counts,
                "netlist_complete": bool(parsed.mos_devices),
                "testbench_complete": all(path.is_file() for path in testbenches),
                "testbenches": [str(path) for path in testbenches],
                "original_models_and_simulators": {
                    "process": "Sky130",
                    "simulator": "ngspice",
                },
                "circuit_adapter": {
                    "before_stage2": "unsupported",
                    "required": "ldo adapter and load-aware measurement template",
                },
                "sky130_projection_obstacles": [
                    "primitive MIM capacitor and high-poly resistor model coverage varies by circuit",
                    "PVT must retain load and reference conditions rather than reuse OTA defaults",
                ],
                "magical_layout_obstacles": [
                    "MIM capacitor and high-poly resistor require passive-aware generation/extraction",
                    "large pass-device multiplicity may exceed placement/routing capacity",
                ],
                "recommended_measurement_template": "ldo_light_heavy_load_reference_v1",
                "difficulty": "medium" if stem == "ldo_simple" else "high",
                "recommendation": (
                    "selected as the minimum new-family pilot"
                    if stem == "ldo_simple"
                    else "defer until the simple LDO contract and passive path are stable"
                ),
            }
        )

    excluded = [
        {
            "family": "Sensing Front End / PTAT",
            "available_sources": "Spectre/PTAT netlists and one prior SMC harness circuit",
            "decision": "out of scope by stage-two goal",
        },
        {
            "family": "Charge Pump",
            "available_sources": "transient SPICE plus shell/Python measurement flow",
            "decision": "out of scope; simulator orchestration differs materially",
        },
        {
            "family": "Phase-Locked Loop",
            "available_sources": "Cadence OCEAN/project bundle",
            "decision": "out of scope; proprietary Cadence flow dependency",
        },
        {
            "family": "Voltage Reference",
            "available_sources": "description only in audited snapshot",
            "decision": "not pilot-ready",
        },
    ]
    return {
        "schema_version": 1,
        "source_root": str(analog_gym),
        "scope": "lightweight connection-decision audit; no performance claims",
        "circuit_count": len(records),
        "circuits": records,
        "excluded_families": excluded,
    }


def write_reports(payload: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "circuit_audit.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    lines = [
        "# AnalogGym circuit audit",
        "",
        f"Audited `{payload['circuit_count']}` SPICE-ready circuits. This is a connection-decision audit, not signoff evidence.",
        "",
        "| Circuit | Category | Top / ports | Devices (MOS/R/C/I) | Adapter | Difficulty | Decision |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in payload["circuits"]:
        devices = item["devices"]
        adapter = item["circuit_adapter"].get("stage2") or item["circuit_adapter"].get("required")
        lines.append(
            f"| {item['circuit_name']} | {item['category']} | {item['top_cell']} / "
            f"{', '.join(item['ports'])} | {devices['MOS']}/{devices['R']}/{devices['C']}/{devices['I']} | "
            f"{adapter} | {item['difficulty']} | {item['recommendation']} |"
        )
    lines.extend(["", "## Excluded families", ""])
    for item in payload["excluded_families"]:
        lines.append(
            f"- **{item['family']}**: {item['available_sources']}; {item['decision']}."
        )
    lines.extend(
        [
            "",
            "## Cross-cutting findings",
            "",
            "- Amplifier SPICE projections are structurally complete, but the original TSMC22 Spectre model path is unavailable; source-process targets remain references.",
            "- All public amplifier subcircuits use internal current sources and five top-level ports, so the pre-stage-two OTA adapter is not directly applicable.",
            "- `ldo_simple` is the smallest LDO but still includes a MIM capacitor and high-poly resistor; MOS-only layout evidence cannot establish passive-inclusive LVS.",
            "- PTAT, Charge Pump, PLL and the most complex amplifiers are intentionally excluded from this stage.",
            "",
        ]
    )
    (output_dir / "circuit_audit.md").write_text("\n".join(lines), encoding="utf-8")


def _device_counts(text: str) -> dict[str, int]:
    counts = {"MOS": 0, "R": 0, "C": 0, "I": 0, "other_X": 0}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("*", ".")):
            continue
        token = stripped.split()[0].lower()
        if token.startswith(("xm", "m")) and "sky130_fd_pr__" in stripped.lower():
            counts["MOS"] += 1
        elif token.startswith("r") or "res_" in stripped.lower():
            counts["R"] += 1
        elif token.startswith("c") or "cap_" in stripped.lower():
            counts["C"] += 1
        elif token.startswith("i"):
            counts["I"] += 1
        elif token.startswith("x"):
            counts["other_X"] += 1
    return counts


def _amplifier_layout_obstacles(counts: dict[str, int]) -> list[str]:
    obstacles = [f"{counts['MOS']} MOS devices create a substantially larger placement/routing case than stage-one OTA"]
    if counts["C"]:
        obstacles.append("scalar compensation capacitors are not native MAGICAL layout devices")
    return obstacles


def _amplifier_difficulty(counts: dict[str, int]) -> str:
    return "low" if counts["MOS"] <= 24 and counts["C"] <= 1 else "medium" if counts["MOS"] <= 30 else "high"


def _amplifier_recommendation(name: str, counts: dict[str, int]) -> str:
    if name == "Fan_SMC_Pin_3":
        return "selected development amplifier: one compensation capacitor and source sizing defaults"
    if name == "Leung_NMCF_Pin_3":
        return "selected held-out amplifier: same port family with a second compensation path"
    if counts["MOS"] > 30:
        return "defer: high physical complexity"
    return "eligible future amplifier after held-out experiment"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--analog-gym", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    write_reports(build_audit(args.analog_gym.resolve()), args.output_dir.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
