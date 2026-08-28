#!/usr/bin/env python3
"""Split Sky130 tap-like diffusion from active diffusion in remapped GDS.

MAGICAL uses one internal OD layer for both MOS active diffusion and guard-ring
or substrate tap diffusion. Sky130 distinguishes active diffusion from tap by
datatype: diff.drawing is 65/20, tap.drawing is 65/44. This postprocess keeps
OD rectangles crossed by poly as active diff, and rewrites standalone OD
rectangles to tap.
"""

from __future__ import annotations

import argparse
import struct
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
DIFF_LAYER = 65
DIFF_DATATYPE = 20
TAP_DATATYPE = 44
POLY_LAYER = 66
POLY_DATATYPE = 20


@dataclass(frozen=True)
class Box:
    x1: int
    y1: int
    x2: int
    y2: int

    def overlaps(self, other: "Box") -> bool:
        return not (self.x2 < other.x1 or other.x2 < self.x1 or self.y2 < other.y1 or other.y2 < self.y1)

    def text(self) -> str:
        return f"({self.x1}, {self.y1}) - ({self.x2}, {self.y2})"


@dataclass(frozen=True)
class BoundaryRecord:
    layer: int
    datatype: int
    bbox: Box
    layer_payload_offset: int
    datatype_payload_offset: int


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def gds_record(record_type: int, data_type: int, payload: bytes = b"") -> bytes:
    length = 4 + len(payload)
    if length % 2:
        raise ValueError(f"GDS record length must be even, got {length}")
    return struct.pack(">HBB", length, record_type, data_type) + payload


def int2_record(record_type: int, value: int) -> bytes:
    return gds_record(record_type, 0x02, struct.pack(">h", value))


def xy_record(points: list[tuple[int, int]]) -> bytes:
    flat: list[int] = []
    for x, y in points:
        flat.extend([x, y])
    return gds_record(0x10, 0x03, struct.pack(f">{len(flat)}l", *flat))


def boundary_element(layer: int, datatype: int, box: Box) -> bytes:
    points = [
        (box.x1, box.y1),
        (box.x1, box.y2),
        (box.x2, box.y2),
        (box.x2, box.y1),
        (box.x1, box.y1),
    ]
    return b"".join(
        [
            gds_record(0x08, 0x00),
            int2_record(0x0D, layer),
            int2_record(0x0E, datatype),
            xy_record(points),
            gds_record(0x11, 0x00),
        ]
    )


def read_int2(payload: bytes) -> int:
    return struct.unpack(">h", payload[:2])[0]


def write_int2(value: int) -> bytes:
    return struct.pack(">h", value)


def read_int4_pairs(payload: bytes) -> list[tuple[int, int]]:
    values = struct.unpack(f">{len(payload) // 4}l", payload)
    return [(values[idx], values[idx + 1]) for idx in range(0, len(values), 2)]


def bbox_from_points(points: list[tuple[int, int]]) -> Box:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return Box(min(xs), min(ys), max(xs), max(ys))


def parse_boundary_records(data: bytes) -> list[BoundaryRecord]:
    records: list[BoundaryRecord] = []
    offset = 0
    in_boundary = False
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
            current_layer = None
            current_datatype = None
            current_layer_payload_offset = None
            current_datatype_payload_offset = None
            current_points = []
        elif in_boundary and record_type == 0x0D:  # LAYER
            current_layer = read_int2(payload)
            current_layer_payload_offset = payload_start
        elif in_boundary and record_type == 0x0E:  # DATATYPE
            current_datatype = read_int2(payload)
            current_datatype_payload_offset = payload_start
        elif in_boundary and record_type == 0x10:  # XY
            current_points = read_int4_pairs(payload)
        elif record_type == 0x11:  # ENDEL
            if (
                in_boundary
                and current_layer is not None
                and current_datatype is not None
                and current_layer_payload_offset is not None
                and current_datatype_payload_offset is not None
                and current_points
            ):
                records.append(
                    BoundaryRecord(
                        layer=current_layer,
                        datatype=current_datatype,
                        bbox=bbox_from_points(current_points),
                        layer_payload_offset=current_layer_payload_offset,
                        datatype_payload_offset=current_datatype_payload_offset,
                    )
                )
            in_boundary = False

        offset += record_len

    return records


def tap_like_diff_records(records: list[BoundaryRecord]) -> list[BoundaryRecord]:
    poly_boxes = [item.bbox for item in records if item.layer == POLY_LAYER and item.datatype == POLY_DATATYPE]
    candidates: list[BoundaryRecord] = []
    for item in records:
        if item.layer != DIFF_LAYER or item.datatype != DIFF_DATATYPE:
            continue
        if any(item.bbox.overlaps(poly_box) for poly_box in poly_boxes):
            continue
        candidates.append(item)
    return candidates


def split_tap_from_diff(data: bytes) -> tuple[bytes, list[BoundaryRecord]]:
    records = parse_boundary_records(data)
    candidates = tap_like_diff_records(records)
    output = bytearray(data)
    for item in candidates:
        output[item.datatype_payload_offset : item.datatype_payload_offset + 2] = write_int2(TAP_DATATYPE)
    return bytes(output), candidates


def generate_report(input_gds: Path, output_gds: Path, candidates: list[BoundaryRecord]) -> str:
    lines = [
        "# Sky130 Tap Split Report",
        "",
        "## Summary",
        "",
        f"- Input GDS: `{rel(input_gds)}`",
        f"- Output GDS: `{rel(output_gds)}`",
        f"- Rewritten diff-like rectangles: {len(candidates)}",
        "",
        "This pass rewrites Sky130 `diff.drawing` 65/20 rectangles that do not overlap `poly.drawing` 66/20 to `tap.drawing` 65/44.",
        "It is a local adapter rule for MAGICAL guard-ring/tap geometry; it does not change MOS active diffusion crossed by poly.",
        "",
        "## Rewritten Rectangles",
        "",
        "| original | rewritten | bbox |",
        "| --- | --- | --- |",
    ]
    if not candidates:
        lines.append("| none | none | none |")
    for item in candidates:
        lines.append(f"| 65/20 diff.drawing | 65/44 tap.drawing | {item.bbox.text()} |")
    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rewrite tap-like Sky130 diff rectangles to tap datatype.")
    parser.add_argument("--input-gds", type=Path, required=True)
    parser.add_argument("--output-gds", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    output, candidates = split_tap_from_diff(args.input_gds.read_bytes())
    args.output_gds.write_bytes(output)
    args.report.write_text(generate_report(args.input_gds, args.output_gds, candidates), encoding="utf-8")
    print(f"rewritten_diff_rectangles={len(candidates)}")
    print(f"output={args.output_gds}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
