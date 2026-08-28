"""SPICE netlist compilation for sizing candidates."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .legalizer import SizingLegalizer
from .models import CompiledCandidate
from .net_identity import canonicalize_formal_port_nets


PARAM_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=(.*)$")


def format_spice_value(value: float | int, unit: str = "") -> str:
    if isinstance(value, int) or float(value).is_integer():
        rendered = str(int(round(float(value))))
    else:
        rendered = f"{float(value):.8g}"
    return f"{rendered}{unit}"


class SpiceCandidateCompiler:
    """Writes candidate-specific netlist/config inputs for MAGICAL/Sky130."""

    def __init__(self, config: HarnessConfig, legalizer: SizingLegalizer):
        self.config = config
        self.legalizer = legalizer

    def compile(
        self,
        candidate_id: str,
        values: dict[str, float | int],
        action_normalized: list[float],
        run_dir: Path | None = None,
    ) -> CompiledCandidate:
        candidate_dir = (run_dir or self.config.run_dir) / candidate_id
        case_dir = candidate_dir / "case"
        out_dir = candidate_dir / "layout"
        artifacts_dir = candidate_dir / "artifacts"
        case_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        assignments = self.legalizer.device_assignments(values)
        parameter_assignments = self.legalizer.parameter_assignments(values)
        param_units = self.legalizer.param_units()
        netlist_path = case_dir / f"{self.config.top_cell}_{candidate_id}.sp"
        config_path = case_dir / f"{self.config.design_id}_{candidate_id}.json"

        source_text = self.config.source_netlist.read_text(encoding="utf-8")
        net_identity_audit_path: Path | None = None
        canonical_power_names: dict[str, str] | None = None
        source_config_data = json.loads(self.config.source_config.read_text(encoding="utf-8"))
        if "hspice_netlist" in source_config_data:
            source_text, net_identity_audit = canonicalize_formal_port_nets(
                source_text,
                self.config.top_cell,
                dict(self.config.data.get("ports", {})),
            )
            net_identity_audit_path = (
                case_dir / f"{self.config.top_cell}_{candidate_id}.net_identity_audit.json"
            )
            net_identity_audit_path.write_text(
                json.dumps(net_identity_audit, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            canonical_power_names = dict(net_identity_audit["canonical_power_names"])
        rewritten = rewrite_instance_params(source_text, assignments, param_units)
        netlist_path.write_text(
            rewrite_global_params(rewritten, parameter_assignments),
            encoding="utf-8",
        )
        self._write_candidate_config(
            config_path,
            netlist_path,
            canonical_power_names=canonical_power_names,
        )
        return CompiledCandidate(
            candidate_id=candidate_id,
            candidate_dir=candidate_dir,
            case_dir=case_dir,
            out_dir=out_dir,
            netlist_path=netlist_path,
            config_path=config_path,
            action_normalized=list(action_normalized),
            values=dict(values),
            assignments=assignments,
            net_identity_audit_path=net_identity_audit_path,
        )

    def _write_candidate_config(
        self,
        output: Path,
        netlist_path: Path,
        canonical_power_names: dict[str, str] | None = None,
    ) -> None:
        source_config = self.config.source_config
        data = json.loads(source_config.read_text(encoding="utf-8"))
        overrides = self.config.data.get("layout", {}).get("magical_config_overrides", {})
        if not isinstance(overrides, dict):
            raise ValueError("layout.magical_config_overrides must be a mapping")
        data.update(overrides)
        if "hspice_netlist" in data:
            power_names = canonical_power_names or {
                key: str(dict(self.config.data.get("ports", {}))[key])
                for key in ("vdd", "vss")
            }
            data["vddNetNames"] = [power_names["vdd"]]
            data["vssNetNames"] = [power_names["vss"]]
        if "hspice_netlist" in data:
            data["hspice_netlist"] = netlist_path.name
        elif "spectre_netlist" in data:
            data["spectre_netlist"] = netlist_path.name
        else:
            data["hspice_netlist"] = netlist_path.name
        data["resultDir"] = "./"
        for key in ("techfile", "simple_tech_file", "lef"):
            if key in data and data[key]:
                resolved = _resolve_source_config_path(source_config, str(data[key]))
                data[key] = os.path.relpath(resolved, output.parent).replace(os.sep, "/")
        data.setdefault("connectivityLvsProjection", "mos_only")
        output.write_text(json.dumps(data, indent=4) + "\n", encoding="utf-8")


def _resolve_source_config_path(config_path: Path, raw_value: str) -> Path:
    path = Path(raw_value)
    if path.is_absolute():
        return path.resolve()
    return (config_path.parent / path).resolve()


def rewrite_instance_params(
    netlist_text: str,
    assignments: dict[str, dict[str, Any]],
    param_units: dict[tuple[str, str], str] | None = None,
) -> str:
    units = param_units or {}
    lines: list[str] = []
    for line in netlist_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            lines.append(line)
            continue
        tokens = stripped.split()
        instance = tokens[0].lower()
        if instance not in assignments:
            lines.append(line)
            continue
        updated = _rewrite_tokens(tokens, instance, assignments[instance], units)
        prefix = line[: len(line) - len(line.lstrip())]
        lines.append(prefix + " ".join(updated))
    return "\n".join(lines) + "\n"


def rewrite_global_params(
    netlist_text: str,
    assignments: dict[str, tuple[float | int, str]],
) -> str:
    """Update global ``.param`` values and insert any missing assignments."""

    if not assignments:
        return netlist_text
    remaining = {name.lower(): (name, value, unit) for name, (value, unit) in assignments.items()}
    output: list[str] = []
    param_line = re.compile(r"^(?P<prefix>\s*\.param\s+)(?P<body>.*)$", re.IGNORECASE)
    token_re = re.compile(r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?P<value>[^\s]+)")
    for line in netlist_text.splitlines():
        match = param_line.match(line)
        if not match:
            output.append(line)
            continue

        def replace_token(token_match: re.Match[str]) -> str:
            key = token_match.group("name").lower()
            assignment = remaining.pop(key, None)
            if assignment is None:
                return token_match.group(0)
            _, value, unit = assignment
            return f"{token_match.group('name')}={format_spice_value(value, unit)}"

        body = token_re.sub(replace_token, match.group("body"))
        output.append(match.group("prefix") + body)
    if remaining:
        rendered = " ".join(
            f"{original}={format_spice_value(value, unit)}"
            for original, value, unit in remaining.values()
        )
        insertion = next(
            (index for index, line in enumerate(output) if line.lstrip().lower().startswith(".subckt")),
            0,
        )
        output.insert(insertion, f".param {rendered}")
    return "\n".join(output) + "\n"


def _rewrite_tokens(
    tokens: list[str],
    instance: str,
    values: dict[str, Any],
    units: dict[tuple[str, str], str],
) -> list[str]:
    remaining = {key.lower(): value for key, value in values.items()}
    rendered: list[str] = []
    for token in tokens:
        match = PARAM_RE.match(token)
        if not match:
            rendered.append(token)
            continue
        param = match.group(1).lower()
        if param in remaining:
            value = remaining.pop(param)
            rendered.append(f"{param}={format_spice_value(value, units.get((instance, param), ''))}")
        else:
            rendered.append(token)
    for param, value in remaining.items():
        rendered.append(f"{param}={format_spice_value(value, units.get((instance, param), ''))}")
    return rendered
