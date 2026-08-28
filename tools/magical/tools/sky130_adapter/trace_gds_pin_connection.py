#!/usr/bin/env python3
"""Trace a simplified GDS connectivity path between two named pins."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from diagnose_gds_connectivity import CONTACT_CONNECTIONS, PIN_TO_DRAWING, Box, Element, parse_gds_boundaries, read_iopin


Adjacency = dict[int, list[tuple[int, str]]]


def add_edge(graph: Adjacency, left: int, right: int, reason: str) -> None:
    graph[left].append((right, reason))
    graph[right].append((left, reason))


def build_adjacency(elements: list[Element]) -> Adjacency:
    graph: Adjacency = defaultdict(list)
    by_name: dict[str, list[Element]] = defaultdict(list)
    by_pair: dict[tuple[int, int], list[Element]] = defaultdict(list)
    for element in elements:
        by_name[element.name].append(element)
        by_pair[(element.layer, element.datatype)].append(element)

    for (layer, datatype), group in by_pair.items():
        for idx, left in enumerate(group):
            for right in group[idx + 1 :]:
                if left.bbox.overlaps(right.bbox):
                    add_edge(graph, left.idx, right.idx, f"same_layer_overlap:{layer}/{datatype}")

    for pin_name, drawing_name in PIN_TO_DRAWING.items():
        for pin in by_name.get(pin_name, []):
            for drawing in by_name.get(drawing_name, []):
                if pin.bbox.overlaps(drawing.bbox):
                    add_edge(graph, pin.idx, drawing.idx, f"pin_to_drawing:{pin_name}->{drawing_name}")

    for contact_name, neighbor_names in CONTACT_CONNECTIONS.items():
        for contact in by_name.get(contact_name, []):
            for neighbor_name in neighbor_names:
                for neighbor in by_name.get(neighbor_name, []):
                    if contact.bbox.overlaps(neighbor.bbox):
                        add_edge(graph, contact.idx, neighbor.idx, f"contact_stack:{contact_name}->{neighbor_name}")

    return graph


def pin_element_indices(elements: list[Element], pins: dict[str, tuple[int, Box]], pin_name: str) -> list[int]:
    pin = pins.get(pin_name)
    if pin is None:
        return []
    _layer, box = pin
    return [element.idx for element in elements if element.kind == "pin" and element.bbox.overlaps(box)]


def filter_elements(elements: list[Element], excluded_names: set[str]) -> list[Element]:
    filtered: list[Element] = []
    for element in elements:
        if element.name in excluded_names:
            continue
        filtered.append(
            Element(
                idx=len(filtered),
                layer=element.layer,
                datatype=element.datatype,
                name=element.name,
                bbox=element.bbox,
                kind=element.kind,
            )
        )
    return filtered


def shortest_path(graph: Adjacency, starts: list[int], targets: set[int]) -> list[tuple[int, str]]:
    queue: deque[int] = deque(starts)
    previous: dict[int, tuple[int | None, str]] = {start: (None, "start") for start in starts}
    found: int | None = None
    while queue:
        current = queue.popleft()
        if current in targets:
            found = current
            break
        for neighbor, reason in graph.get(current, []):
            if neighbor in previous:
                continue
            previous[neighbor] = (current, reason)
            queue.append(neighbor)
    if found is None:
        return []
    path: list[tuple[int, str]] = []
    current: int | None = found
    while current is not None:
        prev, reason = previous[current]
        path.append((current, reason))
        current = prev
    return list(reversed(path))


def element_summary(element: Element, via_reason: str) -> dict[str, Any]:
    return {
        "idx": element.idx,
        "layer": element.layer,
        "datatype": element.datatype,
        "name": element.name,
        "kind": element.kind,
        "bbox": [element.bbox.x1, element.bbox.y1, element.bbox.x2, element.bbox.y2],
        "via": via_reason,
    }


def boxes_overlap(left: list[int], right: list[int]) -> bool:
    return not (left[2] < right[0] or right[2] < left[0] or left[3] < right[1] or right[3] < left[1])


def load_device_mapping_instances(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    report = json.loads(path.read_text(encoding="utf-8"))
    instances = report.get("instances", [])
    if not isinstance(instances, list):
        return []
    return [item for item in instances if isinstance(item, dict)]


def annotate_element_with_instances(element: Element, instances: list[dict[str, Any]]) -> list[dict[str, Any]]:
    element_box = [element.bbox.x1, element.bbox.y1, element.bbox.x2, element.bbox.y2]
    overlaps: list[dict[str, Any]] = []
    for instance in instances:
        layout_box = instance.get("layout_box")
        if not isinstance(layout_box, list) or len(layout_box) != 4:
            continue
        if not boxes_overlap(element_box, [int(value) for value in layout_box]):
            continue
        overlaps.append(
            {
                "source_instance": instance.get("source_instance", ""),
                "source_model": instance.get("source_model", ""),
                "source_terminals": instance.get("source_terminals", []),
                "expected_body_net": instance.get("expected_body_net", ""),
                "layout_box": layout_box,
                "extracted_body_nets": instance.get("extracted_body_nets", []),
            }
        )
    return overlaps


def trace_connection(
    gds: Path,
    iopin: Path,
    start_pin: str,
    target_pin: str,
    excluded_names: set[str] | None = None,
    device_mapping: Path | None = None,
) -> dict[str, Any]:
    excluded_names = excluded_names or set()
    elements = filter_elements(parse_gds_boundaries(gds), excluded_names)
    instances = load_device_mapping_instances(device_mapping)
    pins = {name.lower(): value for name, value in read_iopin(iopin).items()}
    graph = build_adjacency(elements)
    starts = pin_element_indices(elements, pins, start_pin.lower())
    targets = set(pin_element_indices(elements, pins, target_pin.lower()))
    path = shortest_path(graph, starts, targets)
    path_summary = []
    for idx, reason in path:
        summary = element_summary(elements[idx], reason)
        overlapping_instances = annotate_element_with_instances(elements[idx], instances)
        if overlapping_instances:
            summary["overlapping_instances"] = overlapping_instances
        path_summary.append(summary)
    return {
        "schema_version": "gds_pin_connection_trace.v1",
        "status": "connected" if path else "not_connected",
        "inputs": {
            "gds": str(gds),
            "iopin": str(iopin),
            "start_pin": start_pin,
            "target_pin": target_pin,
            "excluded_names": sorted(excluded_names),
            "device_mapping": str(device_mapping) if device_mapping else "",
        },
        "start_element_count": len(starts),
        "target_element_count": len(targets),
        "path_length": len(path),
        "path": path_summary,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Trace simplified GDS connectivity between two pins.")
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--iopin", type=Path, required=True)
    parser.add_argument("--start-pin", required=True)
    parser.add_argument("--target-pin", required=True)
    parser.add_argument("--exclude-name", action="append", default=[], help="Element/layer name to remove before tracing.")
    parser.add_argument("--device-mapping", type=Path, help="Optional extracted-device mapping JSON to annotate path elements.")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = trace_connection(args.gds, args.iopin, args.start_pin, args.target_pin, set(args.exclude_name), args.device_mapping)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"path_length={report['path_length']}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
