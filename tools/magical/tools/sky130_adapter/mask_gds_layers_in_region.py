#!/usr/bin/env python3
"""Mask selected GDS layers inside a local region for extraction A/B tests.

The output remains a valid GDS stream.  Selected BOUNDARY records whose bbox
overlaps the focus region have their layer/datatype rewritten to a replacement
pair, e.g. 255/255, so Magic can be asked whether that local layer was the
cause of an extraction-domain collapse.
"""

from __future__ import annotations

import argparse
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from diagnose_extracted_device_mapping import attach_layout_boxes, parse_bound_file, parse_placements, parse_source_mos_netlist
from split_sky130_tap_from_diff import Box, bbox_from_points, parse_boundary_records, read_int2, read_int4_pairs, write_int2


LAYER_ALIASES = {
    "diff": (65, 20),
    "diff.drawing": (65, 20),
    "tap": (65, 44),
    "tap.drawing": (65, 44),
    "licon1": (66, 44),
    "licon1.drawing": (66, 44),
    "li1": (67, 20),
    "li1.drawing": (67, 20),
    "poly": (66, 20),
    "poly.drawing": (66, 20),
}


@dataclass(frozen=True)
class BoundarySpan:
    start: int
    end: int
    layer: int
    datatype: int
    bbox: Box
    layer_payload_offset: int
    datatype_payload_offset: int


def parse_layer_pair(text: str) -> tuple[int, int]:
    normalized = text.strip().lower()
    if normalized in LAYER_ALIASES:
        return LAYER_ALIASES[normalized]
    if "/" not in normalized:
        raise ValueError(f"layer must be an alias or layer/datatype pair, got {text!r}")
    layer_text, datatype_text = normalized.split("/", 1)
    return int(layer_text), int(datatype_text)


def parse_region(values: list[str]) -> Box:
    if len(values) != 4:
        raise ValueError("--region requires four integers: x1 y1 x2 y2")
    nums = [int(value) for value in values]
    return Box(min(nums[0], nums[2]), min(nums[1], nums[3]), max(nums[0], nums[2]), max(nums[1], nums[3]))


def union_boxes(boxes: list[Box]) -> Box:
    if not boxes:
        raise ValueError("cannot build a focus region from zero boxes")
    return Box(
        min(box.x1 for box in boxes),
        min(box.y1 for box in boxes),
        max(box.x2 for box in boxes),
        max(box.y2 for box in boxes),
    )


def expand_box(box: Box, padding: int) -> Box:
    return Box(box.x1 - padding, box.y1 - padding, box.x2 + padding, box.y2 + padding)


def focus_region_from_instances(
    source_netlist: Path,
    bound_file: Path,
    magical_run_log: Path,
    focus_instances: list[str],
    padding: int,
) -> tuple[Box, list[dict[str, Any]]]:
    _ports, source_instances = parse_source_mos_netlist(source_netlist)
    placed = attach_layout_boxes(source_instances, parse_bound_file(bound_file), parse_placements(magical_run_log))
    focus = set(focus_instances)
    selected: list[dict[str, Any]] = []
    boxes: list[Box] = []
    for instance in placed:
        if instance.get("name") not in focus:
            continue
        layout = instance.get("layout_box")
        if not layout:
            continue
        box = Box(*layout)
        boxes.append(box)
        selected.append(
            {
                "source_instance": instance["name"],
                "source_model": instance.get("model", ""),
                "source_terminals": instance.get("terminals", []),
                "layout_box": box.text(),
            }
        )
    missing = sorted(focus - {item["source_instance"] for item in selected})
    if missing:
        raise ValueError(f"focus instances missing placement boxes: {', '.join(missing)}")
    return expand_box(union_boxes(boxes), padding), selected


def boundary_spans(data: bytes) -> list[BoundarySpan]:
    spans: list[BoundarySpan] = []
    offset = 0
    in_boundary = False
    start = 0
    current_layer: int | None = None
    current_datatype: int | None = None
    current_layer_payload_offset: int | None = None
    current_datatype_payload_offset: int | None = None
    current_points: list[tuple[int, int]] = []

    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"Truncated GDS record header at byte {offset}")
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        if record_len < 4:
            raise ValueError(f"Invalid GDS record length {record_len} at byte {offset}")
        payload_start = offset + 4
        payload_end = offset + record_len
        payload = data[payload_start:payload_end]

        if record_type == 0x08:  # BOUNDARY
            in_boundary = True
            start = offset
            current_layer = None
            current_datatype = None
            current_layer_payload_offset = None
            current_datatype_payload_offset = None
            current_points = []
        elif in_boundary and record_type == 0x0D:
            current_layer = read_int2(payload)
            current_layer_payload_offset = payload_start
        elif in_boundary and record_type == 0x0E:
            current_datatype = read_int2(payload)
            current_datatype_payload_offset = payload_start
        elif in_boundary and record_type == 0x10:
            current_points = read_int4_pairs(payload)
        elif record_type == 0x11:
            if (
                in_boundary
                and current_layer is not None
                and current_datatype is not None
                and current_layer_payload_offset is not None
                and current_datatype_payload_offset is not None
                and current_points
            ):
                spans.append(
                    BoundarySpan(
                        start=start,
                        end=offset + record_len,
                        layer=current_layer,
                        datatype=current_datatype,
                        bbox=bbox_from_points(current_points),
                        layer_payload_offset=current_layer_payload_offset,
                        datatype_payload_offset=current_datatype_payload_offset,
                    )
                )
            in_boundary = False

        offset += record_len
    return spans


def mask_gds_layers_in_region(
    data: bytes,
    region: Box,
    target_layers: set[tuple[int, int]],
    replacement: tuple[int, int],
    delete: bool = False,
) -> tuple[bytes, dict[str, Any]]:
    output = bytearray(data)
    masked_records: list[dict[str, Any]] = []
    spans_to_delete: list[BoundarySpan] = []
    for record in boundary_spans(data):
        if (record.layer, record.datatype) not in target_layers:
            continue
        if not record.bbox.overlaps(region):
            continue
        if delete:
            spans_to_delete.append(record)
        else:
            output[record.layer_payload_offset : record.layer_payload_offset + 2] = write_int2(replacement[0])
            output[record.datatype_payload_offset : record.datatype_payload_offset + 2] = write_int2(replacement[1])
        masked_records.append(
            {
                "original_layer": record.layer,
                "original_datatype": record.datatype,
                "replacement_layer": replacement[0],
                "replacement_datatype": replacement[1],
                "bbox": record.bbox.text(),
            }
        )
    if delete:
        chunks: list[bytes] = []
        cursor = 0
        for span in sorted(spans_to_delete, key=lambda item: item.start):
            chunks.append(data[cursor : span.start])
            cursor = span.end
        chunks.append(data[cursor:])
        output = bytearray(b"".join(chunks))
    return bytes(output), {
        "mode": "delete" if delete else "rewrite",
        "masked_count": len(masked_records),
        "masked_records": masked_records,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Mask selected GDS layers inside a local focus region.")
    parser.add_argument("--input-gds", type=Path, required=True)
    parser.add_argument("--output-gds", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--mask-layer", action="append", required=True, help="Layer alias or layer/datatype pair, e.g. diff.drawing or 65/20.")
    parser.add_argument("--replacement-layer", default="255/255", help="Replacement layer/datatype pair. Default: 255/255.")
    parser.add_argument("--delete", action="store_true", help="Delete matching BOUNDARY elements instead of rewriting them.")
    parser.add_argument("--region", nargs=4, help="Explicit x1 y1 x2 y2 focus region.")
    parser.add_argument("--source-netlist", type=Path)
    parser.add_argument("--bound", type=Path)
    parser.add_argument("--magical-run-log", type=Path)
    parser.add_argument("--focus-instance", action="append", default=[])
    parser.add_argument("--padding", type=int, default=500)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    focus_instances: list[dict[str, Any]] = []
    if args.region:
        region = parse_region(args.region)
    else:
        required = [args.source_netlist, args.bound, args.magical_run_log]
        if not all(required) or not args.focus_instance:
            raise SystemExit("--region or --source-netlist/--bound/--magical-run-log/--focus-instance is required")
        region, focus_instances = focus_region_from_instances(
            args.source_netlist,
            args.bound,
            args.magical_run_log,
            args.focus_instance,
            args.padding,
        )
    target_layers = {parse_layer_pair(item) for item in args.mask_layer}
    replacement = parse_layer_pair(args.replacement_layer)
    output, report = mask_gds_layers_in_region(args.input_gds.read_bytes(), region, target_layers, replacement, delete=args.delete)
    args.output_gds.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.output_gds.write_bytes(output)
    report.update(
        {
            "schema_version": "gds_layer_mask_region.v1",
            "inputs": {
                "input_gds": str(args.input_gds),
                "output_gds": str(args.output_gds),
                "mask_layers": [f"{layer}/{datatype}" for layer, datatype in sorted(target_layers)],
                "replacement_layer": f"{replacement[0]}/{replacement[1]}",
                "delete": args.delete,
                "focus_instances": args.focus_instance,
                "padding": args.padding,
            },
            "region": region.text(),
            "focus_instance_boxes": focus_instances,
        }
    )
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"masked_count={report['masked_count']}")
    print(f"output={args.output_gds}")
    print(f"report={args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
