#!/usr/bin/env python3
"""Trace focused tap/body overreach paths to pin-purpose nets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from diagnose_extracted_device_mapping import attach_layout_boxes, parse_bound_file, parse_placements, parse_source_mos_netlist
from diagnose_gds_connectivity import Box, Element, parse_gds_boundaries, read_iopin
from trace_gds_pin_connection import build_adjacency, filter_elements, shortest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Trace tap/body overreach paths from focused instances to pins.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--iopin", type=Path, required=True)
    parser.add_argument("--focus-instance", action="append", required=True)
    parser.add_argument("--target-pin", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def element_to_dict(element: Element, via: str) -> dict[str, Any]:
    return {
        "idx": element.idx,
        "layer": element.layer,
        "datatype": element.datatype,
        "name": element.name,
        "kind": element.kind,
        "bbox": [element.bbox.x1, element.bbox.y1, element.bbox.x2, element.bbox.y2],
        "via": via,
    }


def pin_indices(elements: list[Element], pins: dict[str, tuple[int, Box]], target_pin: str) -> set[int]:
    pin = pins.get(target_pin.lower())
    if pin is None:
        return set()
    _layer, pin_box = pin
    return {
        element.idx
        for element in elements
        if element.kind == "pin" and element.bbox.overlaps(pin_box)
    }


def trace_tap_to_pin(
    elements: list[Element],
    pins: dict[str, tuple[int, Box]],
    layout_box: Box,
    target_pin: str,
    excluded_names: set[str] | None = None,
) -> dict[str, Any]:
    excluded_names = excluded_names or set()
    filtered = filter_elements(elements, excluded_names)
    graph = build_adjacency(filtered)
    starts = [
        element.idx
        for element in filtered
        if element.name == "tap.drawing" and element.bbox.overlaps(layout_box)
    ]
    targets = pin_indices(filtered, {name.lower(): value for name, value in pins.items()}, target_pin)
    path = shortest_path(graph, starts, targets)
    path_summary = [element_to_dict(filtered[idx], via) for idx, via in path]
    return {
        "target_pin": target_pin,
        "excluded_names": sorted(excluded_names),
        "status": "connected" if path else "not_connected",
        "start_tap_count": len(starts),
        "target_pin_element_count": len(targets),
        "path_length": len(path),
        "uses_diff": any(step["name"] == "diff.drawing" for step in path_summary),
        "path": path_summary,
    }


def placed_instances(source_netlist: Path, bound: Path, magical_run_log: Path) -> list[dict[str, Any]]:
    _ports, source_instances = parse_source_mos_netlist(source_netlist)
    return attach_layout_boxes(source_instances, parse_bound_file(bound), parse_placements(magical_run_log))


def source_terminal_list(instance: dict[str, Any]) -> list[str]:
    terminals = instance.get("terminals", [])
    if isinstance(terminals, list) and len(terminals) >= 4:
        return [str(item) for item in terminals[:4]]
    return [
        str(instance.get("drain_net", "")),
        str(instance.get("gate_net", "")),
        str(instance.get("source_net", "")),
        str(instance.get("body_net", "")),
    ]


def focused_instance_reports(
    source_netlist: Path,
    bound: Path,
    magical_run_log: Path,
    gds: Path,
    iopin: Path,
    focus_instances: list[str],
    target_pins: list[str],
) -> dict[str, Any]:
    elements = parse_gds_boundaries(gds)
    pins = read_iopin(iopin)
    by_name = {str(instance.get("name", "")): instance for instance in placed_instances(source_netlist, bound, magical_run_log)}
    reports: list[dict[str, Any]] = []
    for focus in focus_instances:
        instance = by_name.get(focus)
        if not instance or not instance.get("layout_box"):
            reports.append({"source_instance": focus, "status": "missing_layout_box", "paths": []})
            continue
        layout = Box(*[int(value) for value in instance["layout_box"]])
        paths: list[dict[str, Any]] = []
        for pin in target_pins:
            full = trace_tap_to_pin(elements, pins, layout, pin)
            no_diff = trace_tap_to_pin(elements, pins, layout, pin, excluded_names={"diff.drawing"})
            paths.append(
                {
                    "target_pin": pin,
                    "full": full,
                    "no_diff": no_diff,
                    "diff_dependent": full["status"] == "connected" and no_diff["status"] == "not_connected",
                }
            )
        reports.append(
            {
                "source_instance": focus,
                "source_model": instance.get("model", ""),
                "source_terminals": source_terminal_list(instance),
                "layout_box": [layout.x1, layout.y1, layout.x2, layout.y2],
                "paths": paths,
            }
        )
    diff_dependent_count = sum(
        1
        for report in reports
        for path in report.get("paths", [])
        if path.get("diff_dependent")
    )
    return {
        "schema_version": "tap_overreach_paths.v1",
        "status": "warn" if diff_dependent_count else "pass",
        "issue_codes": ["tap_overreach_paths_diff_dependent"] if diff_dependent_count else [],
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound": str(bound),
            "magical_run_log": str(magical_run_log),
            "gds": str(gds),
            "iopin": str(iopin),
            "focus_instances": focus_instances,
            "target_pins": target_pins,
        },
        "diff_dependent_path_count": diff_dependent_count,
        "focused_instances": reports,
    }


def main() -> int:
    args = parse_args()
    report = focused_instance_reports(
        args.source_netlist,
        args.bound,
        args.magical_run_log,
        args.gds,
        args.iopin,
        args.focus_instance,
        args.target_pin,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"diff_dependent_path_count={report['diff_dependent_path_count']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
