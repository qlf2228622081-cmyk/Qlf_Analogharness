#!/usr/bin/env python3
"""Correlate MAGICAL signal-path log pins with source-net terminals."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


MOS_RE = re.compile(
    r"^(?P<name>M\S+)\s+\((?P<terms>[^)]*)\)\s+(?P<model>\S+)\b",
    re.IGNORECASE,
)
SUBCKT_RE = re.compile(r"^\.subckt\s+(?P<name>\S+)", re.IGNORECASE)
ALLOC_RE = re.compile(r"\ballocate\s+signal\s+path\s+(?P<path>\d+)\b", re.IGNORECASE)
ADD_PIN_RE = re.compile(
    r"^add\s+pin\s+to\s+signal\s+path\s+(?P<path>\d+)\s+(?P<instance>\S+)\s+(?P<pin>\d+)\s*$",
    re.IGNORECASE,
)
PIN_ROLES = ["D", "G", "S", "B"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize MAGICAL signal path pins against source nets.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--magical-log", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--focus-instance", action="append", default=[])
    parser.add_argument("--limit", type=int, default=50)
    return parser.parse_args()


def parse_source_netlist(text: str) -> tuple[str, dict[str, dict[str, Any]]]:
    top_cell = ""
    instances: dict[str, dict[str, Any]] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("*"):
            continue
        subckt_match = SUBCKT_RE.match(line)
        if subckt_match:
            top_cell = subckt_match.group("name")
            continue
        mos_match = MOS_RE.match(line)
        if not mos_match:
            continue
        terms = mos_match.group("terms").split()
        if len(terms) < 4:
            continue
        name = mos_match.group("name")
        instances[name] = {
            "source_instance": name,
            "model": mos_match.group("model"),
            "terminals": terms[:4],
            "terminal_map": dict(zip(PIN_ROLES, terms[:4])),
        }
    return top_cell, instances


def parse_signal_paths(text: str) -> dict[int, list[dict[str, Any]]]:
    paths: dict[int, list[dict[str, Any]]] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        alloc_match = ALLOC_RE.search(line)
        if alloc_match:
            paths.setdefault(int(alloc_match.group("path")), [])
            continue
        pin_match = ADD_PIN_RE.search(line)
        if not pin_match:
            continue
        path_id = int(pin_match.group("path"))
        paths.setdefault(path_id, []).append(
            {
                "log_instance": pin_match.group("instance"),
                "pin_index": int(pin_match.group("pin")),
            }
        )
    return paths


def resolve_source_instance(log_instance: str, top_cell: str, source_instances: dict[str, dict[str, Any]]) -> str:
    if log_instance in source_instances:
        return log_instance
    if top_cell and log_instance.startswith(f"{top_cell}_"):
        stripped = log_instance[len(top_cell) + 1 :]
        if stripped in source_instances:
            return stripped
    for source_instance in source_instances:
        if log_instance.endswith(f"_{source_instance}"):
            return source_instance
    return ""


def annotate_pin_ref(
    pin_ref: dict[str, Any],
    top_cell: str,
    source_instances: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    source_instance = resolve_source_instance(str(pin_ref["log_instance"]), top_cell, source_instances)
    pin_index = int(pin_ref["pin_index"])
    role = PIN_ROLES[pin_index] if 0 <= pin_index < len(PIN_ROLES) else f"pin{pin_index}"
    source_net = ""
    if source_instance and 0 <= pin_index < len(source_instances[source_instance]["terminals"]):
        source_net = source_instances[source_instance]["terminals"][pin_index]
    return {
        "log_instance": pin_ref["log_instance"],
        "source_instance": source_instance,
        "pin_index": pin_index,
        "role": role,
        "source_net": source_net,
    }


def summarize_signal_path_pins(
    source_netlist_text: str,
    magical_log_text: str,
    focus_instances: set[str] | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    focus_instances = focus_instances or set()
    top_cell, source_instances = parse_source_netlist(source_netlist_text)
    signal_paths = parse_signal_paths(magical_log_text)
    mixed_paths: list[dict[str, Any]] = []
    unresolved_refs: list[dict[str, Any]] = []
    focused_mixed = False

    for path_id, pin_refs in sorted(signal_paths.items()):
        annotated = [annotate_pin_ref(pin_ref, top_cell, source_instances) for pin_ref in pin_refs]
        unresolved_refs.extend([pin_ref for pin_ref in annotated if not pin_ref["source_instance"]])
        source_nets = sorted({pin_ref["source_net"] for pin_ref in annotated if pin_ref["source_net"]})
        if len(source_nets) <= 1:
            continue
        focused_instances_in_path = sorted(
            {pin_ref["source_instance"] for pin_ref in annotated if pin_ref["source_instance"] in focus_instances}
        )
        if focused_instances_in_path:
            focused_mixed = True
        mixed_paths.append(
            {
                "path_id": path_id,
                "source_nets": source_nets,
                "focused_instances": focused_instances_in_path,
                "pin_refs": annotated,
            }
        )

    issue_codes: list[str] = []
    if mixed_paths:
        issue_codes.append("signal_path_contains_multiple_source_nets")
    if focused_mixed:
        issue_codes.append("focused_instance_signal_path_contains_multiple_source_nets")
    if unresolved_refs:
        issue_codes.append("signal_path_has_unresolved_source_instances")
    if not issue_codes:
        issue_codes.append("signal_path_source_net_mapping_clean")

    return {
        "schema_version": "magical_signal_path_pins.v1",
        "status": "warn" if mixed_paths or unresolved_refs else "pass",
        "issue_codes": issue_codes,
        "top_cell": top_cell,
        "source_instance_count": len(source_instances),
        "signal_path_count": len(signal_paths),
        "mixed_signal_path_count": len(mixed_paths),
        "unresolved_pin_ref_count": len(unresolved_refs),
        "focus_instances": sorted(focus_instances),
        "mixed_signal_paths": mixed_paths[:limit],
        "unresolved_pin_refs": unresolved_refs[:limit],
        "interpretation": (
            "MAGICAL signal paths can encode analog path/constraint intent rather than final electrical nets. "
            "A mixed source-net path is therefore diagnostic evidence, not by itself proof of a layout short."
        ),
    }


def main() -> int:
    args = parse_args()
    report = summarize_signal_path_pins(
        args.source_netlist.read_text(encoding="utf-8"),
        args.magical_log.read_text(encoding="utf-8", errors="replace"),
        focus_instances=set(args.focus_instance),
        limit=args.limit,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes'])}")
    print(f"mixed_signal_path_count={report['mixed_signal_path_count']}")
    print(f"unresolved_pin_ref_count={report['unresolved_pin_ref_count']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
