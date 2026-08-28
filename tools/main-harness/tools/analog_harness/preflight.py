"""Static SMCNR checks performed before simulation or physical execution."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from .config import HarnessConfig
from .design_init.netlist_parser import logical_lines, parse_subcircuit
from .layout_projection import build_magical_mos_projection
from .models import CompiledCandidate
from .sim import AnalogGymTemplateSimulator


ModelBinChecker = Callable[[CompiledCandidate], tuple[bool, str]]


@dataclass(frozen=True)
class PreflightReport:
    candidate_id: str
    status: str
    checks: dict[str, str]
    issue_codes: list[str] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    artifact_hashes: dict[str, str] = field(default_factory=dict)
    artifacts: dict[str, str] = field(default_factory=dict)
    passive_overlay_manifest: dict[str, Any] = field(default_factory=dict)
    report_version: str = "smcnr_preflight_v1"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _sha256_path(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _supported_device_issues(text: str) -> list[str]:
    supported_mos = {
        "nmos",
        "pmos",
        "nch",
        "pch",
        "nch_mac",
        "pch_mac",
        "sky130_fd_pr__nfet_01v8",
        "sky130_fd_pr__pfet_01v8",
    }
    supported_resistors = {"rppoly", "rppoly_m", "rppolywo", "rppolywo_m"}
    supported_capacitors = {"cfmom", "cfmom_2t"}
    issues: list[str] = []
    for line in logical_lines(text):
        tokens = line.strip().split()
        if not tokens or tokens[0].startswith((".", "*")):
            continue
        instance = tokens[0].lower()
        model: str | None = None
        supported: set[str] = set()
        if instance.startswith(("xm", "m")) and len(tokens) >= 6:
            model, supported = tokens[5].lower(), supported_mos
        elif instance.startswith("xr") and len(tokens) >= 5:
            model, supported = tokens[4].lower(), supported_resistors
        elif instance.startswith("xc") and len(tokens) >= 4:
            model, supported = tokens[3].lower(), supported_capacitors
        if model is not None and model not in supported:
            issues.append(f"{instance}:{model}")
    return issues


def _passive_manifest(text: str) -> dict[str, Any]:
    passives: list[dict[str, Any]] = []
    for line in logical_lines(text):
        tokens = line.strip().split()
        if not tokens:
            continue
        instance = tokens[0].lower()
        if instance.startswith(("xr", "r", "xc", "c")):
            passives.append(
                {
                    "instance": instance,
                    "kind": "resistor" if instance.startswith(("xr", "r")) else "capacitor",
                    "source_line_sha256": _sha256_bytes(line.encode("utf-8")),
                }
            )
    return {
        "manifest_version": "smcnr_passive_overlay_v1",
        "verification_scope": "hybrid_passive_overlay",
        "source_passive_count": len(passives),
        "source_passives": passives,
        "extracted_scope": "mos_and_interconnect_parasitics",
        "deduplication_required": True,
    }


def _default_model_bin_checker(
    config: HarnessConfig,
    compiled: CompiledCandidate,
) -> tuple[bool, str]:
    try:
        bins = AnalogGymTemplateSimulator(config)._model_bins()
    except (OSError, ValueError, IndexError) as exc:
        return False, f"could not load Sky130 model bins: {exc}"
    missing = [name for name in ("sky130_fd_pr__nfet_01v8", "sky130_fd_pr__pfet_01v8") if not bins.get(name)]
    if missing:
        return False, "empty model-bin tables: " + ", ".join(missing)
    return True, "both nfet and pfet model-bin tables are available"


def run_smcnr_preflight(
    config: HarnessConfig,
    compiled: CompiledCandidate,
    *,
    model_bin_checker: ModelBinChecker | None = None,
) -> PreflightReport:
    """Validate a compiled SMCNR candidate and persist its projection contract."""

    checks: dict[str, str] = {}
    issue_codes: list[str] = []
    messages: list[str] = []
    text = compiled.netlist_path.read_text(encoding="utf-8", errors="replace")

    try:
        parsed = parse_subcircuit(text, config.top_cell)
    except ValueError as exc:
        parsed = None
        issue_codes.append("topology_invalid")
        messages.append(str(exc))

    expected_ports = [
        str(config.data["ports"]["vdd"]),
        str(config.data["ports"]["vss"]),
        *[str(item) for item in config.data["ports"]["inputs"]],
        str(config.data["ports"]["bias"]),
        str(config.data["ports"]["output"]),
    ]
    if parsed is not None:
        folded_ports = [port.lower() for port in parsed.ports]
        if len(folded_ports) != len(set(folded_ports)) or folded_ports != [
            port.lower() for port in expected_ports
        ]:
            issue_codes.append("port_conflict")
            messages.append(
                f"expected ordered ports {expected_ports}, got {list(parsed.ports)}"
            )
        else:
            checks["ports"] = "pass"

        instances = {device.instance.lower() for device in parsed.mos_devices}
        expected_instances = {f"xm{index}" for index in range(8)}
        if instances != expected_instances:
            issue_codes.append("topology_invalid")
            messages.append(
                f"expected SMCNR MOS instances {sorted(expected_instances)}, got {sorted(instances)}"
            )
        else:
            checks["topology"] = "pass"

        vdd = str(config.data["ports"]["vdd"]).lower()
        vss = str(config.data["ports"]["vss"]).lower()
        bad_bulk = [
            device.instance
            for device in parsed.mos_devices
            if device.terminals[3].lower() not in {vdd, vss}
            or (device.is_pmos and device.terminals[3].lower() != vdd)
            or (device.is_nmos and device.terminals[3].lower() != vss)
        ]
        if bad_bulk:
            issue_codes.append("power_network_invalid")
            messages.append("unexpected MOS bulk networks: " + ", ".join(bad_bulk))
        else:
            checks["power_network"] = "pass"

    unsupported = _supported_device_issues(text)
    if unsupported:
        issue_codes.append("unsupported_device")
        messages.append("unsupported devices: " + ", ".join(unsupported))
    else:
        checks["devices"] = "pass"

    for variable in config.variables:
        name = str(variable["name"])
        if name not in compiled.values:
            issue_codes.append(f"parameter_missing:{name}")
            continue
        value = float(compiled.values[name])
        minimum = float(variable["min"])
        maximum = float(variable["max"])
        if value < minimum or value > maximum:
            issue_codes.append(f"parameter_out_of_domain:{name}")
            continue
        step = variable.get("step")
        if step not in (None, ""):
            grid_index = (value - minimum) / float(step)
            if not math.isclose(grid_index, round(grid_index), abs_tol=1.0e-8):
                issue_codes.append(f"parameter_off_grid:{name}")
    if not any(code.startswith("parameter_") for code in issue_codes):
        checks["parameter_domain_and_grid"] = "pass"

    checker = model_bin_checker or (lambda candidate: _default_model_bin_checker(config, candidate))
    model_ok, model_message = checker(compiled)
    if not model_ok:
        issue_codes.append("model_bin_unavailable")
        messages.append(model_message)
    else:
        checks["model_bins"] = "pass"

    artifacts_dir = compiled.candidate_dir / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    projection_path = artifacts_dir / "physical_projection.sp"
    projection_report_path = artifacts_dir / "physical_projection.json"
    overlay_path = artifacts_dir / "passive_overlay_manifest.json"
    try:
        projection_text, projection_report = build_magical_mos_projection(
            text, config.top_cell
        )
        projection_path.write_text(projection_text, encoding="utf-8")
        projection_report_path.write_text(
            json.dumps(projection_report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        checks["mos_only_projection"] = "pass"
    except ValueError as exc:
        projection_text = ""
        issue_codes.append("physical_projection_invalid")
        messages.append(str(exc))

    overlay_manifest = _passive_manifest(text)
    overlay_path.write_text(
        json.dumps(overlay_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    if overlay_manifest["source_passive_count"] == 0:
        issue_codes.append("passive_overlay_empty")
    else:
        checks["passive_overlay_manifest"] = "pass"

    artifact_hashes = {
        "source_netlist": _sha256_path(config.source_netlist),
        "compiled_netlist": _sha256_path(compiled.netlist_path),
        "physical_projection": _sha256_bytes(projection_text.encode("utf-8")),
    }
    report = PreflightReport(
        candidate_id=compiled.candidate_id,
        status="fail" if issue_codes else "pass",
        checks=checks,
        issue_codes=issue_codes,
        messages=messages,
        artifact_hashes=artifact_hashes,
        artifacts={
            "physical_projection": str(projection_path),
            "physical_projection_report": str(projection_report_path),
            "passive_overlay_manifest": str(overlay_path),
        },
        passive_overlay_manifest=overlay_manifest,
    )
    report_path = artifacts_dir / "preflight_report.json"
    report_path.write_text(
        json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return report
