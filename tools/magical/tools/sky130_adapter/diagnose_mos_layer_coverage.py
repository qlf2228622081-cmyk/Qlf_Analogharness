#!/usr/bin/env python3
"""Diagnose MOS active implant/well coverage in remapped Sky130 GDS.

This checks a lower level than LVS: whether the device active regions that
Magic will see as MOS devices carry the expected Sky130 implant/well context.
It does not decide connectivity correctness by itself; it narrows whether the
failure is a simple layer/remap/implant issue or a deeper body/tap extraction
semantic issue.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from diagnose_extracted_device_mapping import attach_layout_boxes, parse_bound_file, parse_placements, parse_source_mos_netlist
from split_sky130_tap_from_diff import Box, parse_boundary_records


LAYER_NAMES = {
    (64, 20): "nwell.drawing",
    (65, 20): "diff.drawing",
    (65, 44): "tap.drawing",
    (66, 20): "poly.drawing",
    (66, 44): "licon1.drawing",
    (67, 20): "li1.drawing",
    (67, 44): "mcon.drawing",
    (68, 20): "met1.drawing",
    (93, 44): "nsdm.drawing",
    (94, 20): "psdm.drawing",
}
PFET_RE = re.compile(r"pfet", re.IGNORECASE)
NFET_RE = re.compile(r"nfet", re.IGNORECASE)


@dataclass(frozen=True)
class LayerBox:
    name: str
    layer: int
    datatype: int
    bbox: Box


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose MOS implant/well layer coverage.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def boundary_layer_boxes(gds: Path) -> list[LayerBox]:
    boxes: list[LayerBox] = []
    for record in parse_boundary_records(gds.read_bytes()):
        name = LAYER_NAMES.get((record.layer, record.datatype))
        if not name:
            continue
        boxes.append(LayerBox(name, record.layer, record.datatype, record.bbox))
    return boxes


def overlaps_any(box: Box, records: list[LayerBox], name: str) -> bool:
    return any(record.name == name and record.bbox.overlaps(box) for record in records)


def records_overlapping_box(records: list[LayerBox], box: Box) -> list[LayerBox]:
    return [record for record in records if record.bbox.overlaps(box)]


def overlap_box(left: Box, right: Box) -> Box | None:
    x1 = max(left.x1, right.x1)
    y1 = max(left.y1, right.y1)
    x2 = min(left.x2, right.x2)
    y2 = min(left.y2, right.y2)
    if x2 < x1 or y2 < y1:
        return None
    return Box(x1, y1, x2, y2)


def summarize_poly_overlaps(diff: Box, poly_boxes: list[Box]) -> list[dict[str, Any]]:
    overlaps: list[dict[str, Any]] = []
    for poly in poly_boxes:
        overlap = overlap_box(diff, poly)
        if overlap is None:
            continue
        if overlap.x2 <= overlap.x1 or overlap.y2 <= overlap.y1:
            continue
        overlaps.append(
            {
                "poly_bbox": poly.text(),
                "overlap_bbox": overlap.text(),
                "overlap_width": overlap.x2 - overlap.x1,
                "overlap_height": overlap.y2 - overlap.y1,
            }
        )
    return sorted(overlaps, key=lambda item: (item["overlap_bbox"], item["poly_bbox"]))


def active_segments_from_poly_overlaps(diff: Box, poly_overlaps: list[dict[str, Any]]) -> list[Box]:
    poly_boxes: list[Box] = []
    for item in poly_overlaps:
        values = [int(value) for value in re.findall(r"-?\d+", item["overlap_bbox"])]
        if len(values) == 4:
            poly_boxes.append(Box(values[0], values[1], values[2], values[3]))
    if len(poly_boxes) < 2:
        return []
    vertical_polys = sorted(poly_boxes, key=lambda box: (box.x1, box.x2))
    segments: list[Box] = []
    cursor = diff.x1
    for poly in vertical_polys:
        if poly.x1 > cursor:
            segments.append(Box(cursor, diff.y1, poly.x1, diff.y2))
        cursor = max(cursor, poly.x2)
    if cursor < diff.x2:
        segments.append(Box(cursor, diff.y1, diff.x2, diff.y2))
    return [segment for segment in segments if segment.x2 > segment.x1]


def access_graph_components(records: list[LayerBox]) -> dict[int, int]:
    graph: dict[int, list[int]] = defaultdict(list)
    access_names = {"licon1.drawing", "li1.drawing", "mcon.drawing", "met1.drawing"}
    indexed = [(idx, record) for idx, record in enumerate(records) if record.name in access_names]
    for left_pos, (left_idx, left) in enumerate(indexed):
        for right_idx, right in indexed[left_pos + 1 :]:
            if not left.bbox.overlaps(right.bbox):
                continue
            if left.name == right.name:
                graph[left_idx].append(right_idx)
                graph[right_idx].append(left_idx)
            elif {left.name, right.name} in (
                {"licon1.drawing", "li1.drawing"},
                {"mcon.drawing", "li1.drawing"},
                {"mcon.drawing", "met1.drawing"},
            ):
                graph[left_idx].append(right_idx)
                graph[right_idx].append(left_idx)

    components: dict[int, int] = {}
    next_component = 0
    for idx, _record in indexed:
        if idx in components:
            continue
        queue: deque[int] = deque([idx])
        components[idx] = next_component
        while queue:
            current = queue.popleft()
            for neighbor in graph.get(current, []):
                if neighbor in components:
                    continue
                components[neighbor] = next_component
                queue.append(neighbor)
        next_component += 1
    return components


def diagnose_multifinger_terminal_bridges(
    diff: Box,
    poly_overlaps: list[dict[str, Any]],
    local_records: list[LayerBox],
) -> list[dict[str, Any]]:
    segments = active_segments_from_poly_overlaps(diff, poly_overlaps)
    if len(segments) < 3:
        return []
    access_region = Box(diff.x1 - 250, diff.y1 - 250, diff.x2 + 250, diff.y2 + 250)
    access_records = [
        record
        for record in local_records
        if record.name in {"licon1.drawing", "li1.drawing", "mcon.drawing", "met1.drawing"}
        and record.bbox.overlaps(access_region)
    ]
    components = access_graph_components(access_records)
    segments_by_component: dict[int, set[int]] = defaultdict(set)
    for record_idx, record in enumerate(access_records):
        if record.name != "licon1.drawing" or not record.bbox.overlaps(diff):
            continue
        component = components.get(record_idx)
        if component is None:
            continue
        for segment_idx, segment in enumerate(segments):
            if record.bbox.overlaps(segment):
                segments_by_component[component].add(segment_idx)

    middle_segments = set(range(1, len(segments) - 1))
    outer_segments = {0, len(segments) - 1}
    bridges: list[dict[str, Any]] = []
    for component, touched_segments in sorted(segments_by_component.items()):
        if not (touched_segments & middle_segments and touched_segments & outer_segments):
            continue
        bridges.append(
            {
                "component_id": component,
                "segment_indices": sorted(touched_segments),
                "segments": [segments[idx].text() for idx in sorted(touched_segments)],
            }
        )
    return bridges


def summarize_instance_coverage(name: str, model: str, layout_box: Box, records: list[LayerBox]) -> dict[str, Any]:
    local_records = records_overlapping_box(records, layout_box)
    poly_boxes = [record.bbox for record in local_records if record.name == "poly.drawing"]
    active_diff = [
        record
        for record in local_records
        if record.name == "diff.drawing" and summarize_poly_overlaps(record.bbox, poly_boxes)
    ]
    tap_boxes = [record for record in local_records if record.name == "tap.drawing"]
    active_reports: list[dict[str, Any]] = []
    for diff in active_diff:
        poly_overlaps = summarize_poly_overlaps(diff.bbox, poly_boxes)
        terminal_bridge_components = diagnose_multifinger_terminal_bridges(diff.bbox, poly_overlaps, local_records)
        active_reports.append(
            {
                "bbox": diff.bbox.text(),
                "has_nwell": overlaps_any(diff.bbox, local_records, "nwell.drawing"),
                "has_psdm": overlaps_any(diff.bbox, local_records, "psdm.drawing"),
                "has_nsdm": overlaps_any(diff.bbox, local_records, "nsdm.drawing"),
                "has_poly": True,
                "poly_overlap_count": len(poly_overlaps),
                "poly_overlaps": poly_overlaps,
                "terminal_bridge_components": terminal_bridge_components,
            }
        )
    return {
        "source_instance": name,
        "source_model": model,
        "layout_box": layout_box.text(),
        "mos_type": "pfet" if PFET_RE.search(model) else "nfet" if NFET_RE.search(model) else "unknown",
        "active_diff_count": len(active_reports),
        "tap_box_count": len(tap_boxes),
        "local_layer_counts": {
            layer_name: sum(1 for record in local_records if record.name == layer_name)
            for layer_name in sorted(set(record.name for record in local_records))
        },
        "active_diff": active_reports,
    }


def classify_instance_coverage(summary: dict[str, Any]) -> tuple[str, list[str]]:
    issue_codes: list[str] = []
    mos_type = summary.get("mos_type")
    active_diff = summary.get("active_diff", [])
    if not active_diff:
        issue_codes.append("mos_active_diff_not_found")
    for active in active_diff:
        if mos_type == "pfet":
            if not active.get("has_nwell"):
                issue_codes.append("pfet_active_missing_nwell")
            if not active.get("has_psdm"):
                issue_codes.append("pfet_active_missing_psdm")
            if active.get("has_nsdm"):
                issue_codes.append("pfet_active_has_nsdm")
        elif mos_type == "nfet":
            if active.get("has_nwell"):
                issue_codes.append("nfet_active_has_nwell")
            if active.get("has_psdm"):
                issue_codes.append("nfet_active_has_psdm")
            if not active.get("has_nsdm"):
                issue_codes.append("nfet_active_missing_nsdm")
        if active.get("terminal_bridge_components"):
            issue_codes.append("multifinger_diffusion_terminal_bridge")
    return ("pass" if not issue_codes else "fail", sorted(set(issue_codes)))


def diagnose(source_netlist: Path, bound_file: Path, magical_run_log: Path, gds: Path) -> dict[str, Any]:
    _ports, source_instances = parse_source_mos_netlist(source_netlist)
    placed = attach_layout_boxes(source_instances, parse_bound_file(bound_file), parse_placements(magical_run_log))
    records = boundary_layer_boxes(gds)
    instance_reports: list[dict[str, Any]] = []
    issue_codes: list[str] = []
    for instance in placed:
        layout = instance.get("layout_box")
        if not layout:
            report = {
                "source_instance": instance["name"],
                "source_model": instance["model"],
                "mos_type": "unknown",
                "status": "fail",
                "issue_codes": ["missing_placement_or_bound"],
            }
        else:
            report = summarize_instance_coverage(
                instance["name"],
                instance["model"],
                Box(*layout),
                records,
            )
            status, instance_issues = classify_instance_coverage(report)
            report["status"] = status
            report["issue_codes"] = instance_issues
        issue_codes.extend(report.get("issue_codes", []))
        instance_reports.append(report)
    unique_issue_codes = sorted(set(issue_codes))
    return {
        "schema_version": "mos_layer_coverage_diagnosis.v1",
        "status": "pass" if not unique_issue_codes else "fail",
        "issue_codes": unique_issue_codes,
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound_file": str(bound_file),
            "magical_run_log": str(magical_run_log),
            "gds": str(gds),
        },
        "source_instance_count": len(source_instances),
        "layer_box_count": len(records),
        "instances": instance_reports,
    }


def main() -> int:
    args = parse_args()
    report = diagnose(args.source_netlist, args.bound, args.magical_run_log, args.gds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
