"""Small structured parser for harness-supported SPICE/Spectre subcircuits."""

from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SUBCKT_RE = re.compile(
    r"^\s*(?:\*{1,2}\s*)?\.?subckt\s+(?P<name>\S+)(?P<ports>.*)$",
    re.IGNORECASE,
)
ENDS_RE = re.compile(r"^\s*(?:\*{1,2}\s*)?\.?ends(?:\s+\S+)?\s*$", re.IGNORECASE)
PARAM_RE = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*)=(?P<value>.+)$")
NUMBER_RE = re.compile(
    r"^(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"(?P<suffix>meg|[tgkmunpf]?)$",
    re.IGNORECASE,
)
MOS_MODELS = {
    "nmos",
    "pmos",
    "nch",
    "pch",
    "nch_mac",
    "pch_mac",
    "sky130_fd_pr__nfet_01v8",
    "sky130_fd_pr__pfet_01v8",
}
UNIT_SCALE = {
    "": 1.0,
    "t": 1.0e12,
    "g": 1.0e9,
    "meg": 1.0e6,
    "k": 1.0e3,
    "m": 1.0e-3,
    "u": 1.0e-6,
    "n": 1.0e-9,
    "p": 1.0e-12,
    "f": 1.0e-15,
}


@dataclass(frozen=True)
class MosDevice:
    instance: str
    terminals: tuple[str, str, str, str]
    model: str
    params: dict[str, str]

    @property
    def is_pmos(self) -> bool:
        model = self.model.lower()
        return "pfet" in model or model in {"pmos", "pch", "pch_mac"}

    @property
    def is_nmos(self) -> bool:
        return not self.is_pmos


@dataclass(frozen=True)
class ParsedSubcircuit:
    name: str
    ports: tuple[str, ...]
    mos_devices: tuple[MosDevice, ...]


def logical_lines(text: str) -> list[str]:
    merged: list[str] = []
    current = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("+"):
            current += " " + line.lstrip()[1:].strip()
            continue
        if current:
            merged.append(current)
        current = line
    if current:
        merged.append(current)
    return merged


def parse_subcircuit(source: str | Path, top_cell: str | None = None) -> ParsedSubcircuit:
    text = source.read_text(encoding="utf-8", errors="replace") if isinstance(source, Path) else source
    active_name: str | None = None
    ports: tuple[str, ...] = ()
    devices: list[MosDevice] = []
    found_requested = False
    for line in logical_lines(text):
        header = SUBCKT_RE.match(line)
        if header:
            name = header.group("name")
            if top_cell is not None and name.lower() != top_cell.lower():
                active_name = None
                continue
            active_name = name
            ports = tuple(header.group("ports").split())
            devices = []
            found_requested = True
            continue
        if active_name is None:
            continue
        if ENDS_RE.match(line):
            return ParsedSubcircuit(active_name, ports, tuple(devices))
        device = _parse_mos_device(line)
        if device is not None:
            devices.append(device)
    if active_name is not None:
        return ParsedSubcircuit(active_name, ports, tuple(devices))
    requested = f" `{top_cell}`" if top_cell else ""
    detail = " was not found" if found_requested else " could not be found"
    raise ValueError(f"subcircuit{requested}{detail}")


def infer_ota_ports(subcircuit: ParsedSubcircuit) -> dict[str, Any]:
    aliases = {
        "vdd": ("VDD", "VDDA", "VPWR", "VCC"),
        "vss": ("GND", "VSS", "GNDA", "VSSA", "VGND", "0"),
        "positive": ("VINP", "VIP", "INP", "IP"),
        "negative": ("VINM", "VINN", "VIN", "INM", "INN"),
        "bias": ("IB", "IBIAS", "VBIAS", "BIAS"),
        "output": ("VOUT", "OUT", "VO"),
    }
    upper = {port.upper(): port for port in subcircuit.ports}
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for role, names in aliases.items():
        match = next((upper[name] for name in names if name in upper), None)
        if match is None:
            missing.append(role)
        else:
            resolved[role] = match
    if missing:
        raise ValueError(
            f"could not infer OTA port roles {missing} from {list(subcircuit.ports)}"
        )
    return {
        "vdd": resolved["vdd"],
        "vss": resolved["vss"],
        "inputs": [resolved["negative"], resolved["positive"]],
        "bias": resolved["bias"],
        "output": resolved["output"],
    }


def infer_current_mirror_ports(subcircuit: ParsedSubcircuit) -> dict[str, Any]:
    aliases = {
        "vdd": ("VDD", "VDDA", "VPWR", "VCC"),
        "vss": ("GND", "VSS", "GNDA", "VSSA", "VGND", "0"),
        "bias": ("IBIAS", "IB", "VBIAS", "BIAS", "IREF"),
        "output": ("IOUT", "VOUT", "OUT"),
    }
    upper = {port.upper(): port for port in subcircuit.ports}
    resolved = {
        role: next((upper[name] for name in names if name in upper), None)
        for role, names in aliases.items()
    }
    missing = [role for role, value in resolved.items() if value is None]
    if missing:
        raise ValueError(
            f"could not infer current mirror port roles {missing} from {list(subcircuit.ports)}"
        )
    return {role: str(value) for role, value in resolved.items()}


def infer_inverter_ports(subcircuit: ParsedSubcircuit) -> dict[str, Any]:
    aliases = {
        "vdd": ("VDD", "VDDA", "VPWR", "VCC"),
        "vss": ("GND", "VSS", "GNDA", "VSSA", "VGND", "0"),
        "input": ("A", "IN", "VIN", "INPUT"),
        "output": ("Y", "OUT", "VOUT", "OUTPUT"),
    }
    upper = {port.upper(): port for port in subcircuit.ports}
    resolved = {
        role: next((upper[name] for name in names if name in upper), None)
        for role, names in aliases.items()
    }
    missing = [role for role, value in resolved.items() if value is None]
    if missing:
        raise ValueError(f"could not infer inverter port roles {missing} from {list(subcircuit.ports)}")
    return {role: str(value) for role, value in resolved.items()}


def infer_bias_mode(subcircuit: ParsedSubcircuit, bias_port: str) -> str:
    gate_hits = 0
    other_hits = 0
    for device in subcircuit.mos_devices:
        for index, terminal in enumerate(device.terminals):
            if terminal.lower() != bias_port.lower():
                continue
            if index == 1:
                gate_hits += 1
            else:
                other_hits += 1
    return "voltage" if gate_hits and not other_hits else "current"


def spice_value(value: str, target_unit: str = "") -> float:
    cleaned = value.strip().strip("'\"")
    match = NUMBER_RE.match(cleaned)
    if not match:
        raise ValueError(f"unsupported numeric SPICE value: {value}")
    base = float(match.group("number")) * UNIT_SCALE[match.group("suffix").lower()]
    return base / UNIT_SCALE[target_unit.lower()]


def normalize_netlist_for_ngspice(text: str, fallback_ports: list[str] | tuple[str, ...]) -> str:
    """Normalize MAGICAL/Xschem dialect and restore missing extracted ports."""

    output: list[str] = []
    for line in logical_lines(text):
        header = SUBCKT_RE.match(line)
        if header:
            ports = header.group("ports").split() or list(fallback_ports)
            output.append(f".subckt {header.group('name')} {' '.join(ports)}".rstrip())
            continue
        if ENDS_RE.match(line):
            output.append(".ends")
            continue
        stripped = line.strip()
        if stripped.lower() == ".end":
            continue
        device = _normalized_sky130_device_line(line)
        output.append(device if device is not None else line)
    return "\n".join(output) + "\n"


def resolve_parameterized_mos_dimensions(text: str) -> str:
    """Resolve simple symbolic MOS L/W expressions from global ``.param`` values."""

    parameters: dict[str, float] = {}
    param_token = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^\s]+)")
    for line in logical_lines(text):
        if not line.lstrip().lower().startswith(".param"):
            continue
        for match in param_token.finditer(line):
            try:
                parameters[match.group(1).lower()] = _safe_parameter_expression(
                    match.group(2), parameters
                )
            except ValueError:
                continue

    dimension = re.compile(
        r"\b(?P<key>[lw])=(?P<value>'[^']+'|\"[^\"]+\"|[^\s]+)",
        re.IGNORECASE,
    )
    output: list[str] = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if not stripped.lower().startswith(("m", "x")) or "sky130_fd_pr__" not in line:
            output.append(line)
            continue

        def replace(match: re.Match[str]) -> str:
            expression = match.group("value")
            try:
                value = _safe_parameter_expression(expression, parameters)
            except ValueError:
                return match.group(0)
            return f"{match.group('key')}={value:.12g}"

        output.append(dimension.sub(replace, line))
    return "\n".join(output) + "\n"


def _safe_parameter_expression(expression: str, parameters: dict[str, float]) -> float:
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id.lower() in parameters:
            return float(parameters[node.id.lower()])
        if isinstance(node, ast.BinOp) and type(node.op) in operators:
            return float(operators[type(node.op)](evaluate(node.left), evaluate(node.right)))
        if isinstance(node, ast.UnaryOp) and type(node.op) in operators:
            return float(operators[type(node.op)](evaluate(node.operand)))
        raise ValueError(f"unsupported parameter expression: {expression}")

    cleaned = expression.strip().strip("'\"")
    try:
        return evaluate(ast.parse(cleaned, mode="eval"))
    except (SyntaxError, ZeroDivisionError) as exc:
        raise ValueError(f"unsupported parameter expression: {expression}") from exc


def _parse_mos_device(line: str) -> MosDevice | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("*"):
        return None
    tokens = stripped.replace("(", " ").replace(")", " ").split()
    if not tokens or tokens[0][0].lower() not in {"m", "x"}:
        return None
    model_index = next(
        (index for index, token in enumerate(tokens[1:], start=1) if token.lower() in MOS_MODELS),
        None,
    )
    if model_index is None or model_index < 5:
        return None
    params: dict[str, str] = {}
    for token in tokens[model_index + 1 :]:
        match = PARAM_RE.match(token)
        if match:
            params[match.group("name").lower()] = match.group("value")
    return MosDevice(
        instance=tokens[0].lower(),
        terminals=tuple(tokens[1:5]),
        model=tokens[model_index],
        params=params,
    )


def _normalized_sky130_device_line(line: str) -> str | None:
    device = _parse_mos_device(line)
    if device is None or not device.model.lower().startswith("sky130_fd_pr__"):
        return None
    tokens = line.strip().replace("(", " ").replace(")", " ").split()
    model_index = next(index for index, token in enumerate(tokens) if token == device.model)
    raw_instance = tokens[0]
    if raw_instance.lower().startswith("xm"):
        instance = "X" + raw_instance[2:]
    elif raw_instance.lower().startswith("m"):
        instance = "X" + raw_instance[1:]
    else:
        instance = raw_instance
    return " ".join([instance, *tokens[1:model_index], *tokens[model_index:]])
