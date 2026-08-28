#!/usr/bin/env python3
"""Map Magic-extracted MOS devices back to source MOS instances.

This diagnostic sits below LVS.  It checks whether Magic recognized devices in
the expected physical locations, then compares each extracted device body net
against the source MOS body terminal.  It is intentionally geometry-light:
MAGICAL placement offsets plus `.bound` boxes locate each source device, and
Magic `.ext` device origins are scaled into the same coordinate system.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


MOS_LINE_RE = re.compile(r"^(M\S+)\s+\(([^)]*)\)\s+(\S+)", re.IGNORECASE)
PLACEMENT_RE = re.compile(r"\b(\S+)\s+\S+\s+(-?\d+)\s+(-?\d+)\s+PLACEMENT\b")
DEVICE_RE = re.compile(r"^device\s+msubckt\s+(\S+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)\b")
QUOTED_RE = re.compile(r'"([^"]*)"')
PARAM_RE = re.compile(r"\b([A-Za-z_]\w*)=([^\s]+)")
TERMINAL_ROLES = ("D", "G", "S", "B")
MAGIC_EXT_TERMINAL_ORDER = ("S", "G", "B", "D")
MOS_NAME_SUFFIX_RE = re.compile(r"(M\w*)$", re.IGNORECASE)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose Magic-extracted device/source MOS body mapping.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--magic-ext", type=Path, required=True)
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--top-port", action="append", default=[], help="Top-level port name. Can be repeated.")
    parser.add_argument("--magic-to-layout-scale", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def normalize_net(net: str) -> str:
    return net.strip().lower()


def parse_source_mos_netlist(path: Path) -> tuple[list[str], list[dict[str, Any]]]:
    ports: list[str] = []
    instances: list[dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("*"):
            continue
        lower = line.lower()
        if lower.startswith(".subckt") or lower.startswith("subckt"):
            tokens = line.split()
            ports = tokens[2:] if tokens[0].lower() == ".subckt" else tokens[2:]
            continue
        match = MOS_LINE_RE.match(line)
        if not match:
            continue
        name, terminals_text, model = match.groups()
        terminals = terminals_text.split()
        body = terminals[3] if len(terminals) >= 4 else ""
        parameters = {key.lower(): value for key, value in PARAM_RE.findall(line)}
        instances.append(
            {
                "name": name,
                "model": model,
                "terminals": terminals,
                "body_net": body,
                "parameters": parameters,
            }
        )
    return ports, instances


def parse_bound_file(path: Path) -> list[list[int]]:
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        return []
    count = int(lines[0])
    boxes = [[int(value) for value in line.split()[:4]] for line in lines[1 : 1 + count]]
    return boxes


def parse_placements(path: Path) -> dict[str, list[int]]:
    placements: dict[str, list[int]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = PLACEMENT_RE.search(line)
        if not match:
            continue
        full_name, x_text, y_text = match.groups()
        origin = [int(x_text), int(y_text)]
        placements[full_name] = origin
        short_name = full_name.rsplit("_", 1)[-1]
        placements[short_name] = origin
        mos_suffix = MOS_NAME_SUFFIX_RE.search(full_name)
        if mos_suffix:
            placements[mos_suffix.group(1)] = origin
    return placements


def attach_layout_boxes(instances: list[dict[str, Any]], bounds: list[list[int]], placements: dict[str, list[int]]) -> list[dict[str, Any]]:
    attached: list[dict[str, Any]] = []
    for index, instance in enumerate(instances):
        placement = placements.get(instance["name"])
        bound = bounds[index] if index < len(bounds) else None
        item = dict(instance)
        item["source_order"] = index
        item["placement_origin"] = placement
        item["bound_box"] = bound
        if placement and bound:
            item["layout_box"] = [
                placement[0] + bound[0],
                placement[1] + bound[1],
                placement[0] + bound[2],
                placement[1] + bound[3],
            ]
        else:
            item["layout_box"] = None
        attached.append(item)
    return attached


def parse_magic_ext_devices(text_or_path: str | Path, magic_to_layout_scale: int = 5) -> list[dict[str, Any]]:
    if isinstance(text_or_path, Path):
        text = text_or_path.read_text(encoding="utf-8", errors="replace")
    else:
        text = str(text_or_path)
    devices: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        match = DEVICE_RE.match(line)
        if not match:
            continue
        model, x_text, y_text, x2_text, y2_text = match.groups()
        x = int(x_text)
        y = int(y_text)
        quoted_nets = QUOTED_RE.findall(line)
        terminal_nets = quoted_nets[:4]
        parameters = {key.lower(): value for key, value in PARAM_RE.findall(line)}
        devices.append(
            {
                "line_number": line_number,
                "model": model,
                "magic_origin": [x, y],
                "magic_other_origin": [int(x2_text), int(y2_text)],
                "mapped_origin": [x * magic_to_layout_scale, y * magic_to_layout_scale],
                "quoted_nets": quoted_nets,
                "extracted_terminal_order": list(MAGIC_EXT_TERMINAL_ORDER),
                "extracted_terminal_nets": terminal_nets,
                "extracted_body_net": terminal_nets[2] if len(terminal_nets) >= 3 else "",
                "extracted_parameters": parameters,
                "raw_line": line,
            }
        )
    return devices


def point_in_box(point: list[int], box: list[int]) -> bool:
    return box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]


def map_devices_to_instances(instances: list[dict[str, Any]], extracted_devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_instance: dict[str, list[dict[str, Any]]] = {instance["name"]: [] for instance in instances}
    unmatched: list[dict[str, Any]] = []
    for device in extracted_devices:
        matches = [
            instance
            for instance in instances
            if instance.get("layout_box") and point_in_box(device["mapped_origin"], instance["layout_box"])
        ]
        if not matches:
            unmatched.append(device)
            continue
        # Bound boxes should not overlap for these generated cells. If they do,
        # choose the smallest area to keep the mapping deterministic.
        match = min(matches, key=lambda item: (item["layout_box"][2] - item["layout_box"][0]) * (item["layout_box"][3] - item["layout_box"][1]))
        by_instance[match["name"]].append(device)
    mapped: list[dict[str, Any]] = []
    for instance in instances:
        devices = by_instance[instance["name"]]
        expected_body = instance.get("body_net", "")
        extracted_body_nets = sorted({device.get("extracted_body_net", "") for device in devices if device.get("extracted_body_net", "")})
        extracted_parameter_values: dict[str, list[str]] = {}
        for device in devices:
            for key, value in device.get("extracted_parameters", {}).items():
                extracted_parameter_values.setdefault(key, [])
                if value not in extracted_parameter_values[key]:
                    extracted_parameter_values[key].append(value)
        for values in extracted_parameter_values.values():
            values.sort(key=lambda item: item.lower())
        body_mismatch_devices = [
            device
            for device in devices
            if normalize_net(device.get("extracted_body_net", "")) != normalize_net(expected_body)
        ]
        report = {
            "source_instance": instance["name"],
            "source_model": instance["model"],
            "source_terminals": instance["terminals"],
            "source_parameters": instance.get("parameters", {}),
            "expected_body_net": expected_body,
            "placement_origin": instance.get("placement_origin"),
            "bound_box": instance.get("bound_box"),
            "layout_box": instance.get("layout_box"),
            "extracted_device_count": len(devices),
            "extracted_body_nets": extracted_body_nets,
            "extracted_parameter_values": extracted_parameter_values,
            "body_mismatch_count": len(body_mismatch_devices),
            "extracted_devices": [
                {
                    "line_number": device["line_number"],
                    "model": device["model"],
                        "magic_origin": device["magic_origin"],
                        "mapped_origin": device["mapped_origin"],
                        "extracted_terminal_order": device.get("extracted_terminal_order", list(MAGIC_EXT_TERMINAL_ORDER)),
                        "extracted_terminal_nets": device.get("extracted_terminal_nets", []),
                        "extracted_body_net": device["extracted_body_net"],
                        "extracted_parameters": device.get("extracted_parameters", {}),
                        "quoted_nets": device["quoted_nets"],
                }
                for device in devices
            ],
        }
        report["terminal_alignment"] = summarize_terminal_alignment(report)
        mapped.append(report)
    return mapped, unmatched


def summarize_terminal_alignment(instance_report: dict[str, Any]) -> dict[str, Any]:
    source_terminals = [str(item) for item in instance_report.get("source_terminals", [])]
    source_by_role = {
        role: source_terminals[idx]
        for idx, role in enumerate(TERMINAL_ROLES)
        if idx < len(source_terminals)
    }
    role_extracted_nets: dict[str, list[str]] = {role: [] for role in TERMINAL_ROLES}
    role_mismatch_counts: dict[str, int] = {role: 0 for role in TERMINAL_ROLES}
    for device in instance_report.get("extracted_devices", []):
        terminals = [str(item) for item in device.get("extracted_terminal_nets", [])]
        terminal_order = [str(item) for item in device.get("extracted_terminal_order", MAGIC_EXT_TERMINAL_ORDER)]
        for idx, role in enumerate(terminal_order):
            if idx >= len(terminals):
                continue
            net = terminals[idx]
            role_extracted_nets[role].append(net)
            expected = source_by_role.get(role, "")
            if expected and normalize_net(net) != normalize_net(expected):
                role_mismatch_counts[role] += 1

    unique_role_extracted = {
        role: sorted(set(nets), key=lambda item: item.lower())
        for role, nets in role_extracted_nets.items()
    }
    extracted_all = {
        normalize_net(net): net
        for nets in role_extracted_nets.values()
        for net in nets
        if net
    }
    source_all = {normalize_net(net): net for net in source_terminals if net}
    missing_source = sorted(
        (source_all[key] for key in source_all.keys() - extracted_all.keys()),
        key=lambda item: item.lower(),
    )
    unexpected_extracted = sorted(
        (extracted_all[key] for key in extracted_all.keys() - source_all.keys()),
        key=lambda item: item.lower(),
    )
    return {
        "source_terminal_roles": source_by_role,
        "role_extracted_nets": unique_role_extracted,
        "role_mismatch_counts": role_mismatch_counts,
        "total_terminal_mismatch_count": sum(role_mismatch_counts.values()),
        "missing_source_terminal_nets": missing_source,
        "unexpected_extracted_terminal_nets": unexpected_extracted,
    }


def build_terminal_mismatch_summary(instances: list[dict[str, Any]], limit: int = 10) -> dict[str, Any]:
    role_totals: dict[str, int] = {role: 0 for role in TERMINAL_ROLES}
    source_drain_equivalent_mismatch_count = 0
    hard_gate_body_or_net_domain_mismatch_count = 0
    offenders: list[dict[str, Any]] = []
    for instance in instances:
        alignment = instance.get("terminal_alignment", {})
        mismatch_counts = {
            role: int(alignment.get("role_mismatch_counts", {}).get(role, 0))
            for role in TERMINAL_ROLES
        }
        total = int(alignment.get("total_terminal_mismatch_count", 0))
        for role, count in mismatch_counts.items():
            role_totals[role] += count
        if not total:
            continue
        source_roles = alignment.get("source_terminal_roles", {})
        extracted_roles = alignment.get("role_extracted_nets", {})
        expected_d = normalize_net(str(source_roles.get("D", "")))
        expected_s = normalize_net(str(source_roles.get("S", "")))
        extracted_d = {normalize_net(str(item)) for item in extracted_roles.get("D", [])}
        extracted_s = {normalize_net(str(item)) for item in extracted_roles.get("S", [])}
        ds_equivalent_only = (
            bool(expected_d and expected_s)
            and mismatch_counts["D"] > 0
            and mismatch_counts["S"] > 0
            and mismatch_counts["G"] == 0
            and mismatch_counts["B"] == 0
            and extracted_d <= {expected_s}
            and extracted_s <= {expected_d}
        )
        if ds_equivalent_only:
            source_drain_equivalent_mismatch_count += mismatch_counts["D"] + mismatch_counts["S"]
            hard_roles: list[str] = []
        else:
            hard_roles = [role for role in TERMINAL_ROLES if mismatch_counts[role]]
            hard_gate_body_or_net_domain_mismatch_count += sum(mismatch_counts[role] for role in hard_roles)
        offenders.append(
            {
                "source_instance": instance.get("source_instance", ""),
                "source_model": instance.get("source_model", ""),
                "source_terminals": instance.get("source_terminals", []),
                "extracted_device_count": instance.get("extracted_device_count", 0),
                "total_terminal_mismatch_count": total,
                "mismatched_roles": [role for role in TERMINAL_ROLES if mismatch_counts[role]],
                "hard_mismatched_roles": hard_roles,
                "source_drain_equivalent_only": ds_equivalent_only,
                "role_mismatch_counts": mismatch_counts,
                "source_terminal_roles": alignment.get("source_terminal_roles", {}),
                "role_extracted_nets": alignment.get("role_extracted_nets", {}),
                "missing_source_terminal_nets": alignment.get("missing_source_terminal_nets", []),
                "unexpected_extracted_terminal_nets": alignment.get("unexpected_extracted_terminal_nets", []),
            }
        )
    offenders.sort(
        key=lambda item: (
            -int(item["total_terminal_mismatch_count"]),
            str(item["source_instance"]),
        )
    )
    return {
        "total_terminal_mismatch_count": sum(role_totals.values()),
        "role_mismatch_counts": role_totals,
        "source_drain_equivalent_mismatch_count": source_drain_equivalent_mismatch_count,
        "hard_gate_body_or_net_domain_mismatch_count": hard_gate_body_or_net_domain_mismatch_count,
        "top_offending_instances": offenders[:limit],
    }


def classify_mapping(mapped_instances: list[dict[str, Any]], unmatched_devices: list[dict[str, Any]], top_ports: list[str], vdd: str, vss: str) -> dict[str, Any]:
    issue_codes: list[str] = []
    signal_ports = {normalize_net(port) for port in top_ports} - {normalize_net(vdd), normalize_net(vss)}
    mismatch_count = sum(instance["body_mismatch_count"] for instance in mapped_instances)
    mapped_device_count = sum(instance["extracted_device_count"] for instance in mapped_instances)
    mapped_instance_count = sum(1 for instance in mapped_instances if instance["extracted_device_count"])
    mismatch_body_nets = {
        normalize_net(device["extracted_body_net"])
        for instance in mapped_instances
        for device in instance["extracted_devices"]
        if normalize_net(device["extracted_body_net"]) != normalize_net(instance["expected_body_net"])
    }
    terminal_mismatch_count = sum(
        instance.get("terminal_alignment", {}).get("total_terminal_mismatch_count", 0)
        for instance in mapped_instances
    )
    if unmatched_devices:
        issue_codes.append("unmatched_extracted_devices")
    if mismatch_count:
        issue_codes.append("source_body_extracted_body_mismatch")
    if terminal_mismatch_count:
        issue_codes.append("source_extracted_terminal_topology_mismatch")
    if mismatch_body_nets & signal_ports:
        issue_codes.append("extracted_body_collapses_to_signal")
    if mismatch_body_nets & {normalize_net(vdd), normalize_net(vss)}:
        issue_codes.append("extracted_body_collapses_to_power")
    return {
        "status": "pass" if not issue_codes else "fail",
        "issue_codes": issue_codes,
        "mapped_source_instance_count": mapped_instance_count,
        "mapped_extracted_device_count": mapped_device_count,
        "unmatched_extracted_device_count": len(unmatched_devices),
        "body_mismatch_count": mismatch_count,
        "terminal_mismatch_count": terminal_mismatch_count,
        "mismatch_extracted_body_nets": sorted(mismatch_body_nets),
    }


def diagnose(
    source_netlist: Path,
    bound_file: Path,
    magical_run_log: Path,
    magic_ext: Path,
    top_ports: list[str] | None,
    vdd: str,
    vss: str,
    magic_to_layout_scale: int = 5,
) -> dict[str, Any]:
    parsed_ports, source_instances = parse_source_mos_netlist(source_netlist)
    top_ports = top_ports or parsed_ports
    bounds = parse_bound_file(bound_file)
    placements = parse_placements(magical_run_log)
    placed_instances = attach_layout_boxes(source_instances, bounds, placements)
    extracted_devices = parse_magic_ext_devices(magic_ext, magic_to_layout_scale=magic_to_layout_scale)
    mapped_instances, unmatched_devices = map_devices_to_instances(placed_instances, extracted_devices)
    classification = classify_mapping(mapped_instances, unmatched_devices, top_ports, vdd, vss)
    terminal_mismatch_summary = build_terminal_mismatch_summary(mapped_instances)
    return {
        "schema_version": "extracted_device_mapping_diagnosis.v1",
        **classification,
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound_file": str(bound_file),
            "magical_run_log": str(magical_run_log),
            "magic_ext": str(magic_ext),
            "vdd": vdd,
            "vss": vss,
            "top_ports": top_ports,
            "magic_to_layout_scale": magic_to_layout_scale,
        },
        "source_instance_count": len(source_instances),
        "extracted_device_count": len(extracted_devices),
        "terminal_mismatch_summary": terminal_mismatch_summary,
        "instances": mapped_instances,
        "unmatched_extracted_devices": unmatched_devices,
    }


def main() -> int:
    args = parse_args()
    report = diagnose(
        source_netlist=args.source_netlist,
        bound_file=args.bound,
        magical_run_log=args.magical_run_log,
        magic_ext=args.magic_ext,
        top_ports=args.top_port,
        vdd=args.vdd,
        vss=args.vss,
        magic_to_layout_scale=args.magic_to_layout_scale,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"mapped_extracted_device_count={report['mapped_extracted_device_count']}")
    print(f"body_mismatch_count={report['body_mismatch_count']}")
    print(f"terminal_mismatch_count={report['terminal_mismatch_count']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
