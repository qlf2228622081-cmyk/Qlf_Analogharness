#!/usr/bin/env python3
"""Diagnose whether two power pins collide in Sky130 GDS pin geometry."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from inspect_gds_pin_shapes import (
    BoundaryElement,
    Inspection,
    PinInfo,
    inspect_gds,
    matching_boundaries,
    matching_labels,
    read_iopin,
)


def box_json(boundary: BoundaryElement) -> list[int]:
    if boundary.bbox is None:
        return []
    return [boundary.bbox.x1, boundary.bbox.y1, boundary.bbox.x2, boundary.bbox.y2]


def pin_json(pin: PinInfo, inspection: Inspection) -> dict[str, Any]:
    labels = matching_labels(pin, inspection)
    pin_boundaries = matching_boundaries(pin, inspection, pin.pin_layer, pin.pin_datatype)
    drawing_boundaries = matching_boundaries(pin, inspection, pin.drawing_layer, pin.drawing_datatype)
    return {
        "name": pin.name,
        "iopin_layer": pin.iopin_layer,
        "iopin_box": [pin.box.x1, pin.box.y1, pin.box.x2, pin.box.y2],
        "sky130_stack": {
            "name": pin.sky130_name,
            "drawing": [pin.drawing_layer, pin.drawing_datatype],
            "label": [pin.label_layer, pin.label_datatype],
            "pin": [pin.pin_layer, pin.pin_datatype],
        },
        "labels": [
            {"string": item.string, "layer": item.layer, "texttype": item.texttype, "xy": list(item.xy) if item.xy else []}
            for item in labels
        ],
        "pin_boundaries": [
            {"layer": item.layer, "datatype": item.datatype, "bbox": box_json(item)}
            for item in pin_boundaries
        ],
        "drawing_boundaries": [
            {"layer": item.layer, "datatype": item.datatype, "bbox": box_json(item)}
            for item in drawing_boundaries
        ],
    }


def boundaries_overlap(left: list[BoundaryElement], right: list[BoundaryElement]) -> bool:
    return any(
        left_item.bbox is not None and right_item.bbox is not None and left_item.bbox.overlaps(right_item.bbox)
        for left_item in left
        for right_item in right
    )


def shared_label_coordinate(left: PinInfo, right: PinInfo, inspection: Inspection) -> bool:
    left_coords = {item.xy for item in matching_labels(left, inspection) if item.xy is not None}
    right_coords = {item.xy for item in matching_labels(right, inspection) if item.xy is not None}
    return bool(left_coords & right_coords)


def analyze_pin_pair(pins: dict[str, PinInfo], inspection: Inspection, vdd: str, vss: str) -> dict[str, Any]:
    issue_codes: list[str] = []
    missing = [name for name in (vdd, vss) if name not in pins]
    if missing:
        return {
            "schema_version": "power_pin_geometry_diagnosis.v1",
            "status": "fail",
            "issue_codes": ["missing_power_pin_in_iopin"],
            "missing_pins": missing,
            "pins": {},
            "pair": {},
        }

    vdd_pin = pins[vdd]
    vss_pin = pins[vss]
    vdd_pin_boundaries = matching_boundaries(vdd_pin, inspection, vdd_pin.pin_layer, vdd_pin.pin_datatype)
    vss_pin_boundaries = matching_boundaries(vss_pin, inspection, vss_pin.pin_layer, vss_pin.pin_datatype)
    vdd_drawing_boundaries = matching_boundaries(vdd_pin, inspection, vdd_pin.drawing_layer, vdd_pin.drawing_datatype)
    vss_drawing_boundaries = matching_boundaries(vss_pin, inspection, vss_pin.drawing_layer, vss_pin.drawing_datatype)

    iopin_boxes_overlap = vdd_pin.box.overlaps(vss_pin.box)
    labels_share_coordinate = shared_label_coordinate(vdd_pin, vss_pin, inspection)
    pin_boundary_overlap = boundaries_overlap(vdd_pin_boundaries, vss_pin_boundaries)
    drawing_geometry_overlap = boundaries_overlap(vdd_drawing_boundaries, vss_drawing_boundaries)

    if iopin_boxes_overlap:
        issue_codes.append("power_iopin_boxes_overlap")
    if labels_share_coordinate:
        issue_codes.append("power_labels_share_coordinate")
    if pin_boundary_overlap:
        issue_codes.append("power_pin_boundaries_overlap")
    if drawing_geometry_overlap:
        issue_codes.append("power_drawing_geometry_overlap")
    if not issue_codes:
        issue_codes.append("power_pin_geometry_clean")

    return {
        "schema_version": "power_pin_geometry_diagnosis.v1",
        "status": "fail" if issue_codes != ["power_pin_geometry_clean"] else "pass",
        "issue_codes": issue_codes,
        "pins": {
            vdd: pin_json(vdd_pin, inspection),
            vss: pin_json(vss_pin, inspection),
        },
        "pair": {
            "vdd": vdd,
            "vss": vss,
            "iopin_boxes_overlap": iopin_boxes_overlap,
            "labels_share_coordinate": labels_share_coordinate,
            "pin_boundary_overlap": pin_boundary_overlap,
            "drawing_geometry_overlap": drawing_geometry_overlap,
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose Sky130 power/ground pin geometry collision.")
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--iopin", type=Path, required=True)
    parser.add_argument("--vdd", default="vdda")
    parser.add_argument("--vss", default="gnda")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = analyze_pin_pair(read_iopin(args.iopin), inspect_gds(args.gds), args.vdd, args.vss)
    report["inputs"] = {
        "gds": str(args.gds),
        "iopin": str(args.iopin),
        "vdd": args.vdd,
        "vss": args.vss,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes'])}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
