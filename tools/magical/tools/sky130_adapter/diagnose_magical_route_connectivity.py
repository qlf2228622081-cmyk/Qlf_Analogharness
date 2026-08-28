#!/usr/bin/env python3
"""Diagnose local connectivity in MAGICAL raw route GDS.

This diagnostic intentionally runs below Sky130/Magic extraction.  It checks
whether the raw MAGICAL route GDS already connects an instance's expected
D/G/S/B terminal access regions, using MAGICAL internal routing/contact layers.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from diagnose_gds_connectivity import Box, Element


MOS_LINE_RE = re.compile(r"^(M\S+)\s+\(([^)]*)\)\s+(\S+)", re.IGNORECASE)
PLACEMENT_RE = re.compile(r"\b(\S+)\s+\S+\s+(-?\d+)\s+(-?\d+)\s+PLACEMENT\b")
INSTANCE_TAIL_RE = re.compile(r"(M\d+(?:_nf\d+_\d+)?)$", re.IGNORECASE)
TERMINAL_ROLES = ("D", "G", "S", "B")

RAW_LAYER_NAMES = {
    6: "OD",
    17: "PO",
    30: "CO",
    31: "M1",
    32: "M2",
    33: "M3",
    34: "M4",
    35: "M5",
    36: "M6",
    51: "VIA1",
    52: "VIA2",
    53: "VIA3",
    54: "VIA4",
    55: "VIA5",
}
CONDUCTIVE_RAW_LAYERS = set(RAW_LAYER_NAMES)
CONTACT_STACKS = {
    30: (6, 17, 31),
    51: (31, 32),
    52: (32, 33),
    53: (33, 34),
    54: (34, 35),
    55: (35, 36),
}
ROUTE_LAYER_TO_GDS = {
    1: 31,
    2: 32,
    3: 33,
    4: 34,
    5: 35,
    6: 36,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose MAGICAL raw route GDS terminal connectivity.")
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--pin-file", type=Path, required=True)
    parser.add_argument("--gr-file", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--instance", required=True)
    parser.add_argument("--margin", type=int, default=600)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def read_int2(payload: bytes) -> int:
    return struct.unpack(">h", payload[:2])[0]


def read_int4_pairs(payload: bytes) -> list[tuple[int, int]]:
    values = struct.unpack(f">{len(payload) // 4}l", payload)
    return [(values[i], values[i + 1]) for i in range(0, len(values), 2)]


def bbox_from_points(points: list[tuple[int, int]]) -> Box | None:
    if not points:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return Box(min(xs), min(ys), max(xs), max(ys))


def parse_raw_gds_boundaries(path: Path) -> list[Element]:
    data = path.read_bytes()
    offset = 0
    in_boundary = False
    current_layer: int | None = None
    current_datatype: int | None = None
    current_points: list[tuple[int, int]] = []
    elements: list[Element] = []

    while offset < len(data):
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        payload = data[offset + 4 : offset + record_len]
        if record_type == 0x08:
            in_boundary = True
            current_layer = None
            current_datatype = None
            current_points = []
        elif in_boundary and record_type == 0x0D:
            current_layer = read_int2(payload)
        elif in_boundary and record_type == 0x0E:
            current_datatype = read_int2(payload)
        elif in_boundary and record_type == 0x10:
            current_points = read_int4_pairs(payload)
        elif record_type == 0x11:
            if in_boundary and current_layer in CONDUCTIVE_RAW_LAYERS and current_datatype is not None:
                bbox = bbox_from_points(current_points)
                if bbox is not None:
                    elements.append(
                        Element(
                            idx=len(elements),
                            layer=current_layer,
                            datatype=current_datatype,
                            name=RAW_LAYER_NAMES[current_layer],
                            bbox=bbox,
                            kind="contact" if current_layer in CONTACT_STACKS else "drawing",
                        )
                    )
            in_boundary = False
        offset += record_len
    return elements


def parse_source_instance(path: Path, instance_name: str) -> dict[str, Any]:
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        match = MOS_LINE_RE.match(line)
        if not match:
            continue
        name, terminals_text, model = match.groups()
        if name != instance_name:
            continue
        terminals = terminals_text.split()
        return {
            "name": name,
            "model": model,
            "terminals": terminals,
            "terminal_roles": {
                role: terminals[idx]
                for idx, role in enumerate(TERMINAL_ROLES)
                if idx < len(terminals)
            },
        }
    raise ValueError(f"source instance not found: {instance_name}")


def parse_placements(path: Path) -> dict[str, list[int]]:
    placements: dict[str, list[int]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = PLACEMENT_RE.search(line)
        if not match:
            continue
        full_name, x_text, y_text = match.groups()
        placements[normalize_instance_tail(full_name)] = [int(x_text), int(y_text)]
    return placements


def normalize_instance_tail(full_name: str) -> str:
    match = INSTANCE_TAIL_RE.search(full_name)
    if match:
        return match.group(1)
    return full_name.rsplit("_", 1)[-1]


def parse_pin_boxes(path: Path, instance_name: str) -> list[Box]:
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    idx = 1
    while idx < len(lines):
        header = lines[idx].split()
        idx += 1
        if len(header) != 2:
            continue
        full_name, count_text = header
        count = int(count_text)
        boxes: list[Box] = []
        for _ in range(count):
            parts = lines[idx].split()
            if len(parts) >= 4:
                x1, y1, x2, y2 = [int(item) for item in parts[:4]]
                boxes.append(Box(x1, y1, x2, y2))
            idx += 1
        if normalize_instance_tail(full_name) == instance_name:
            return boxes
    raise ValueError(f"pin boxes not found for instance: {instance_name}")


def parse_gr_routes(path: Path) -> list[dict[str, Any]]:
    routes: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 8 or not parts[2].lstrip("-").isdigit():
            continue
        route_layer = int(parts[2])
        gds_layer = route_layer_to_internal_gds_layer(route_layer)
        if gds_layer is None:
            continue
        routes.append(
            {
                "net": parts[0],
                "route_id": int(parts[1]),
                "route_layer": route_layer,
                "gds_layer": gds_layer,
                "box": Box(int(parts[3]), int(parts[4]), int(parts[5]), int(parts[6])),
            }
        )
    return routes


def route_layer_to_internal_gds_layer(route_layer: int) -> int | None:
    return ROUTE_LAYER_TO_GDS.get(route_layer)


def add_edge(graph: dict[int, list[tuple[int, str]]], left: int, right: int, reason: str) -> None:
    graph[left].append((right, reason))
    graph[right].append((left, reason))


def build_raw_adjacency(
    elements: list[Element],
    excluded_layers: set[int] | None = None,
) -> dict[int, list[tuple[int, str]]]:
    excluded_layers = excluded_layers or set()
    graph: dict[int, list[tuple[int, str]]] = defaultdict(list)
    by_layer: dict[int, list[Element]] = defaultdict(list)
    for element in elements:
        if element.layer in excluded_layers:
            continue
        by_layer[element.layer].append(element)

    for layer, group in by_layer.items():
        for idx, left in enumerate(group):
            for right in group[idx + 1 :]:
                if left.bbox.overlaps(right.bbox):
                    add_edge(graph, left.idx, right.idx, f"same_layer_overlap:{RAW_LAYER_NAMES[layer]}")

    for contact_layer, neighbor_layers in CONTACT_STACKS.items():
        if contact_layer in excluded_layers:
            continue
        for contact in by_layer.get(contact_layer, []):
            for neighbor_layer in neighbor_layers:
                if neighbor_layer in excluded_layers:
                    continue
                for neighbor in by_layer.get(neighbor_layer, []):
                    if contact.bbox.overlaps(neighbor.bbox):
                        add_edge(
                            graph,
                            contact.idx,
                            neighbor.idx,
                            f"contact_stack:{RAW_LAYER_NAMES[contact_layer]}->{RAW_LAYER_NAMES[neighbor_layer]}",
                        )
    return graph


def find_seed_indices(
    elements: list[Element],
    pin_box: Box,
    expected_net: str,
    gr_routes: list[dict[str, Any]],
    origins: dict[int, str] | None = None,
) -> list[int]:
    route_hits = [
        route
        for route in gr_routes
        if route["net"].lower() == expected_net.lower() and route["box"].overlaps(pin_box)
    ]
    seeds: list[int] = []
    if route_hits:
        for element in elements:
            for route in route_hits:
                if element.layer == route["gds_layer"] and element.bbox.overlaps(route["box"]):
                    seeds.append(element.idx)
                    break
    else:
        seeds = [element.idx for element in elements if element.bbox.overlaps(pin_box)]
        if origins is not None:
            preferred = [seed for seed in seeds if origins.get(seed) != "route_only"]
            if preferred:
                seeds = preferred
    return sorted(set(seeds))


def component_ids(graph: dict[int, list[tuple[int, str]]], elements: list[Element]) -> dict[int, int]:
    components: dict[int, int] = {}
    next_component = 0
    for element in elements:
        if element.idx in components:
            continue
        queue: deque[int] = deque([element.idx])
        components[element.idx] = next_component
        while queue:
            current = queue.popleft()
            for neighbor, _reason in graph.get(current, []):
                if neighbor in components:
                    continue
                components[neighbor] = next_component
                queue.append(neighbor)
        next_component += 1
    return components


def summarize_element(element: Element) -> dict[str, Any]:
    return {
        "idx": element.idx,
        "layer": element.layer,
        "datatype": element.datatype,
        "name": element.name,
        "bbox": [element.bbox.x1, element.bbox.y1, element.bbox.x2, element.bbox.y2],
    }


def element_signature(element: Element) -> tuple[int, int, str, tuple[int, int, int, int]]:
    return (
        element.layer,
        element.datatype,
        element.name,
        (element.bbox.x1, element.bbox.y1, element.bbox.x2, element.bbox.y2),
    )


def annotate_element_origins(route_elements: list[Element], place_elements: list[Element]) -> dict[int, str]:
    place_signatures = {element_signature(element) for element in place_elements}
    origins: dict[int, str] = {}
    for element in route_elements:
        origins[element.idx] = "place_gds" if element_signature(element) in place_signatures else "route_only"
    return origins


def summarize_element_with_origin(element: Element, origins: dict[int, str] | None = None) -> dict[str, Any]:
    summary = summarize_element(element)
    if origins is not None:
        summary["origin"] = origins.get(element.idx, "unknown")
    return summary


def find_shortest_element_path(
    graph: dict[int, list[tuple[int, str]]],
    start_indices: list[int],
    target_indices: list[int],
    elements: list[Element],
    origins: dict[int, str] | None = None,
) -> list[dict[str, Any]] | None:
    targets = set(target_indices)
    queue: deque[int] = deque()
    previous: dict[int, tuple[int | None, str]] = {}

    for start in start_indices:
        if start in previous:
            continue
        previous[start] = (None, "seed")
        queue.append(start)

    reached: int | None = None
    while queue:
        current = queue.popleft()
        if current in targets:
            reached = current
            break
        for neighbor, reason in graph.get(current, []):
            if neighbor in previous:
                continue
            previous[neighbor] = (current, reason)
            queue.append(neighbor)

    if reached is None:
        return None

    path_indices: list[int] = []
    current = reached
    while current is not None:
        path_indices.append(current)
        current = previous[current][0]
    path_indices.reverse()

    path: list[dict[str, Any]] = []
    for idx in path_indices:
        path.append(
            {
                "element": summarize_element_with_origin(elements[idx], origins),
                "via_reason": previous[idx][1],
            }
        )
    return path


def unexpected_terminal_shorts(
    connected_pairs: list[dict[str, Any]],
    terminal_reports: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    net_by_role = {item["role"]: item.get("expected_net", "") for item in terminal_reports}
    unexpected: list[dict[str, Any]] = []
    for item in connected_pairs:
        if not item["connected"]:
            continue
        roles = {item["left_role"], item["right_role"]}
        if roles == {"S", "B"}:
            continue
        left_net = net_by_role.get(item["left_role"])
        right_net = net_by_role.get(item["right_role"])
        if left_net and right_net and left_net.lower() == right_net.lower():
            continue
        unexpected.append(item)
    return unexpected


def build_terminal_connectivity_report(
    mode_name: str,
    graph: dict[int, list[tuple[int, str]]],
    terminal_reports: list[dict[str, Any]],
    elements: list[Element],
    origins: dict[int, str] | None = None,
    excluded_seed_layers: set[int] | None = None,
) -> dict[str, Any]:
    excluded_seed_layers = excluded_seed_layers or set()
    components = component_ids(graph, elements)
    mode_terminal_reports: list[dict[str, Any]] = []
    for report in terminal_reports:
        seeds = [
            element["idx"]
            for element in report["seed_elements"]
            if element.get("layer") not in excluded_seed_layers
        ]
        copied = dict(report)
        copied["mode_seed_count"] = len(seeds)
        copied["component_ids"] = sorted({components[seed] for seed in seeds if seed in components})
        mode_terminal_reports.append(copied)

    connected_pairs: list[dict[str, Any]] = []
    for left_idx, left in enumerate(mode_terminal_reports):
        for right in mode_terminal_reports[left_idx + 1 :]:
            shared = sorted(set(left["component_ids"]) & set(right["component_ids"]))
            connected_pairs.append(
                {
                    "left_role": left["role"],
                    "right_role": right["role"],
                    "connected": bool(shared),
                    "shared_component_ids": shared,
                }
            )

    unexpected_connected_pairs = unexpected_terminal_shorts(connected_pairs, mode_terminal_reports)
    seeds_by_role = {
        report["role"]: [element["idx"] for element in report["seed_elements"]]
        for report in mode_terminal_reports
    }
    shortest_paths: list[dict[str, Any]] = []
    for item in unexpected_connected_pairs:
        path = find_shortest_element_path(
            graph,
            seeds_by_role.get(item["left_role"], []),
            seeds_by_role.get(item["right_role"], []),
            elements,
            origins,
        )
        shortest_paths.append(
            {
                "left_role": item["left_role"],
                "right_role": item["right_role"],
                "shared_component_ids": item["shared_component_ids"],
                "path_found": path is not None,
                "path_length": len(path) if path is not None else 0,
                "path": path or [],
            }
        )

    return {
        "mode": mode_name,
        "status": "fail" if unexpected_connected_pairs else "pass",
        "issue_codes": ["raw_route_unexpected_terminal_short"] if unexpected_connected_pairs else [],
        "terminal_reports": mode_terminal_reports,
        "connected_pairs": connected_pairs,
        "unexpected_connected_pairs": unexpected_connected_pairs,
        "shortest_paths": shortest_paths,
    }


def diagnose(
    gds: Path,
    source_netlist: Path,
    pin_file: Path,
    gr_file: Path,
    magical_run_log: Path,
    instance_name: str,
    margin: int = 600,
) -> dict[str, Any]:
    source_instance = parse_source_instance(source_netlist, instance_name)
    placements = parse_placements(magical_run_log)
    placement = placements.get(instance_name)
    if placement is None:
        raise ValueError(f"placement not found for instance: {instance_name}")
    local_pin_boxes = parse_pin_boxes(pin_file, instance_name)
    global_pin_boxes = [
        Box(placement[0] + box.x1, placement[1] + box.y1, placement[0] + box.x2, placement[1] + box.y2)
        for box in local_pin_boxes
    ]
    instance_region = Box(
        min(box.x1 for box in global_pin_boxes),
        min(box.y1 for box in global_pin_boxes),
        max(box.x2 for box in global_pin_boxes),
        max(box.y2 for box in global_pin_boxes),
    ).expanded(margin)
    selected_elements: list[Element] = []
    raw_route_elements = parse_raw_gds_boundaries(gds)
    place_gds = gds.with_name(gds.name.replace(".route.gds", ".place.gds"))
    raw_place_elements = parse_raw_gds_boundaries(place_gds) if place_gds.is_file() else []
    for element in raw_route_elements:
        if not element.bbox.overlaps(instance_region):
            continue
        selected_elements.append(
            Element(
                idx=len(selected_elements),
                layer=element.layer,
                datatype=element.datatype,
                name=element.name,
                bbox=element.bbox,
                kind=element.kind,
            )
        )
    elements = selected_elements
    selected_origins = annotate_element_origins(elements, raw_place_elements)
    gr_routes = parse_gr_routes(gr_file)

    terminal_reports: list[dict[str, Any]] = []
    for idx, role in enumerate(TERMINAL_ROLES):
        if idx >= len(global_pin_boxes):
            continue
        expected_net = source_instance["terminal_roles"].get(role, "")
        seeds = find_seed_indices(elements, global_pin_boxes[idx], expected_net, gr_routes, origins=selected_origins)
        terminal_reports.append(
            {
                "role": role,
                "expected_net": expected_net,
                "pin_box": [global_pin_boxes[idx].x1, global_pin_boxes[idx].y1, global_pin_boxes[idx].x2, global_pin_boxes[idx].y2],
                "seed_count": len(seeds),
                "seed_elements": [summarize_element_with_origin(elements[seed], selected_origins) for seed in seeds[:20]],
            }
        )

    including_diffusion_report = build_terminal_connectivity_report(
        "including_diffusion",
        build_raw_adjacency(elements),
        terminal_reports,
        elements,
        selected_origins,
    )
    metal_only_report = build_terminal_connectivity_report(
        "metal_only_excluding_diffusion",
        build_raw_adjacency(elements, excluded_layers={6}),
        terminal_reports,
        elements,
        selected_origins,
        excluded_seed_layers={6},
    )
    advisory_issue_codes = []
    if including_diffusion_report["unexpected_connected_pairs"] and not metal_only_report["unexpected_connected_pairs"]:
        advisory_issue_codes.append("diffusion_connectivity_overapproximation")
    return {
        "schema_version": "magical_route_connectivity_diagnosis.v2",
        "status": metal_only_report["status"],
        "issue_codes": metal_only_report["issue_codes"],
        "advisory_issue_codes": advisory_issue_codes,
        "inputs": {
            "gds": str(gds),
            "source_netlist": str(source_netlist),
            "pin_file": str(pin_file),
            "gr_file": str(gr_file),
            "magical_run_log": str(magical_run_log),
            "place_gds": str(place_gds) if place_gds.is_file() else None,
            "instance": instance_name,
            "margin": margin,
        },
        "source_instance": source_instance,
        "placement_origin": placement,
        "region": [instance_region.x1, instance_region.y1, instance_region.x2, instance_region.y2],
        "element_count": len(elements),
        "element_origin_counts": {
            origin: list(selected_origins.values()).count(origin)
            for origin in sorted(set(selected_origins.values()))
        },
        "terminal_reports": metal_only_report["terminal_reports"],
        "connected_pairs": metal_only_report["connected_pairs"],
        "unexpected_connected_pairs": metal_only_report["unexpected_connected_pairs"],
        "shortest_paths": metal_only_report["shortest_paths"],
        "connectivity_modes": {
            "metal_only_excluding_diffusion": metal_only_report,
            "including_diffusion": including_diffusion_report,
        },
    }


def main() -> int:
    args = parse_args()
    report = diagnose(
        gds=args.gds,
        source_netlist=args.source_netlist,
        pin_file=args.pin_file,
        gr_file=args.gr_file,
        magical_run_log=args.magical_run_log,
        instance_name=args.instance,
        margin=args.margin,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"unexpected_connected_pairs={len(report['unexpected_connected_pairs'])}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
