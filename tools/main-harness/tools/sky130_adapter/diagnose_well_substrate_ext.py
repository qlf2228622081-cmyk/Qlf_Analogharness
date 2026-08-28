#!/usr/bin/env python3
"""Map Magic .ext well/substrate records back to GDS geometry.

This is a read-only diagnostic for cases where Magic extraction emits
unexpected well/substrate equivalences such as ``equiv "gnda" "vdda"``.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.sky130_adapter import diagnose_gds_connectivity as conn
from tools.sky130_adapter.diagnose_power_short_gds import PowerLabel, parse_gds_text_labels


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LAYER_PAIRS = [
    (64, 20),  # nwell in current Sky130 export
    (65, 20),  # diffusion
    (66, 44),  # licon/tap contacts
    (67, 20),  # li1
    (72, 20),  # met5 power rails
    (93, 44),
    (94, 20),
]


@dataclass(frozen=True)
class ExtRecord:
    line_no: int
    kind: str
    name: str
    x: int
    y: int
    material: str
    raw: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "line_no": self.line_no,
            "kind": self.kind,
            "name": self.name,
            "x": self.x,
            "y": self.y,
            "material": self.material,
            "raw": self.raw,
        }


def _distance(box: conn.Box, point: tuple[int, int]) -> float:
    return box.distance_to_point(point)


def _contains(box: conn.Box, point: tuple[int, int]) -> bool:
    return box.contains_point(point)


def _bbox_list(box: conn.Box) -> list[int]:
    return [box.x1, box.y1, box.x2, box.y2]


def _read_int2(payload: bytes) -> int:
    return struct.unpack(">h", payload[:2])[0]


def _read_xy(payload: bytes) -> list[tuple[int, int]]:
    values = struct.unpack(f">{len(payload) // 4}l", payload)
    return [(values[index], values[index + 1]) for index in range(0, len(values), 2)]


def _bbox_from_points(points: list[tuple[int, int]]) -> conn.Box | None:
    if not points:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return conn.Box(min(xs), min(ys), max(xs), max(ys))


def parse_gds_elements(path: Path, *, layer_pairs: list[tuple[int, int]]) -> list[conn.Element]:
    wanted = set(layer_pairs)
    data = path.read_bytes()
    offset = 0
    in_element = False
    current_layer: int | None = None
    current_datatype: int | None = None
    current_points: list[tuple[int, int]] = []
    elements: list[conn.Element] = []

    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"Truncated GDS record header at byte {offset}")
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        if record_len < 4:
            raise ValueError(f"Invalid GDS record length {record_len} at byte {offset}")
        payload = data[offset + 4 : offset + record_len]

        if record_type in {0x08, 0x09}:  # BOUNDARY or PATH
            in_element = True
            current_layer = None
            current_datatype = None
            current_points = []
        elif in_element and record_type == 0x0D:
            current_layer = _read_int2(payload)
        elif in_element and record_type == 0x0E:
            current_datatype = _read_int2(payload)
        elif in_element and record_type == 0x10:
            current_points = _read_xy(payload)
        elif record_type == 0x11:
            if (
                in_element
                and current_layer is not None
                and current_datatype is not None
                and (current_layer, current_datatype) in wanted
            ):
                bbox = _bbox_from_points(current_points)
                if bbox is not None:
                    elements.append(
                        conn.Element(
                            idx=len(elements),
                            layer=current_layer,
                            datatype=current_datatype,
                            name=f"{current_layer}/{current_datatype}",
                            bbox=bbox,
                            kind="gds",
                        )
                    )
            in_element = False
            current_layer = None
            current_datatype = None
            current_points = []

        offset += record_len

    return elements


def parse_ext_records(path: Path) -> tuple[list[ExtRecord], list[str]]:
    records: list[ExtRecord] = []
    equivs: list[str] = []
    pattern = re.compile(r'^(node|substrate)\s+"([^"]+)"\s+\S+\s+\S+\s+(-?\d+)\s+(-?\d+)\s+(\S+)')
    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        line = raw_line.strip()
        match = pattern.match(line)
        if match:
            records.append(
                ExtRecord(
                    line_no=line_no,
                    kind=match.group(1),
                    name=match.group(2),
                    x=int(match.group(3)),
                    y=int(match.group(4)),
                    material=match.group(5),
                    raw=line,
                )
            )
        elif line.startswith("equiv "):
            equivs.append(f"{line_no}:{line}")
    return records, equivs


def _nearest_elements(
    elements: list[conn.Element],
    point: tuple[int, int],
    *,
    layer_pair: tuple[int, int],
    limit: int,
) -> list[dict[str, Any]]:
    candidates = [
        element
        for element in elements
        if (element.layer, element.datatype) == layer_pair
    ]
    nearest = sorted(candidates, key=lambda element: _distance(element.bbox, point))[:limit]
    return [
        {
            "idx": element.idx,
            "name": element.name,
            "layer": element.layer,
            "datatype": element.datatype,
            "bbox": _bbox_list(element.bbox),
            "distance": _distance(element.bbox, point),
            "contains_point": _contains(element.bbox, point),
        }
        for element in nearest
    ]


def _nearby_power_labels(labels: list[PowerLabel], point: tuple[int, int], *, limit: int = 8) -> list[dict[str, Any]]:
    power_labels = [label for label in labels if label.name.lower() in {"vdda", "gnda", "vdd", "vss"} and label.xy]
    ranked = sorted(
        power_labels,
        key=lambda label: math.hypot((label.xy or (0, 0))[0] - point[0], (label.xy or (0, 0))[1] - point[1]),
    )[:limit]
    return [
        {
            "name": label.name,
            "layer": label.layer,
            "texttype": label.texttype,
            "xy": list(label.xy) if label.xy else None,
            "distance": math.hypot((label.xy or (0, 0))[0] - point[0], (label.xy or (0, 0))[1] - point[1]),
        }
        for label in ranked
    ]


def map_ext_record_to_gds(
    record: ExtRecord,
    elements: list[conn.Element],
    *,
    scale: int = 5,
    layer_pairs: list[tuple[int, int]] | None = None,
    labels: list[PowerLabel] | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    layer_pairs = layer_pairs or DEFAULT_LAYER_PAIRS
    point = (record.x * scale, record.y * scale)
    return {
        "record": record.as_dict(),
        "scale": scale,
        "gds_point": [point[0], point[1]],
        "nearest_by_layer": {
            f"{layer}/{datatype}": _nearest_elements(elements, point, layer_pair=(layer, datatype), limit=limit)
            for layer, datatype in layer_pairs
        },
        "nearby_power_labels": _nearby_power_labels(labels or [], point, limit=limit),
    }


def build_well_substrate_audit(
    *,
    gds_path: Path,
    ext_path: Path,
    scale: int = 5,
    layer_pairs: list[tuple[int, int]] | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    layer_pairs = layer_pairs or DEFAULT_LAYER_PAIRS
    elements = parse_gds_elements(gds_path, layer_pairs=layer_pairs)
    labels = parse_gds_text_labels(gds_path)
    records, equivs = parse_ext_records(ext_path)
    interesting = [
        record
        for record in records
        if record.material == "nw" or record.name.lower() in {"vdda", "gnda", "vdd", "vss"}
    ]
    return {
        "schema_version": "well_substrate_ext_audit.v1",
        "gds": str(gds_path),
        "ext": str(ext_path),
        "scale": scale,
        "equiv_records": equivs,
        "records": [
            map_ext_record_to_gds(
                record,
                elements,
                scale=scale,
                layer_pairs=layer_pairs,
                labels=labels,
                limit=limit,
            )
            for record in interesting
        ],
    }


def render_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Well/Substrate EXT-to-GDS Coordinate Audit",
        "",
        f"- GDS: `{summary['gds']}`",
        f"- EXT: `{summary['ext']}`",
        f"- Magic-to-GDS scale: `{summary['scale']}`",
        "",
        "## Equivalence records",
        "",
    ]
    if summary["equiv_records"]:
        for item in summary["equiv_records"]:
            lines.append(f"- `{item}`")
    else:
        lines.append("- none")
    lines.append("")

    for mapped in summary["records"]:
        record = mapped["record"]
        lines.extend(
            [
                f"## {record['kind']} `{record['name']}` material `{record['material']}` line {record['line_no']}",
                "",
                f"- EXT coordinate: `({record['x']}, {record['y']})`",
                f"- GDS coordinate: `{mapped['gds_point']}`",
                f"- Raw: `{record['raw']}`",
                "",
                "### Nearest GDS geometry",
                "",
                "| layer/datatype | idx | name | bbox | distance | contains point |",
                "| --- | ---: | --- | --- | ---: | --- |",
            ]
        )
        for layer_key, items in mapped["nearest_by_layer"].items():
            if not items:
                lines.append(f"| {layer_key} | none | none | none | none | none |")
                continue
            for item in items:
                lines.append(
                    f"| {layer_key} | {item['idx']} | {item['name']} | `{item['bbox']}` | "
                    f"{item['distance']:.1f} | {item['contains_point']} |"
                )
        lines.extend(["", "### Nearby power labels", "", "| net | layer/texttype | xy | distance |", "| --- | --- | --- | ---: |"])
        if not mapped["nearby_power_labels"]:
            lines.append("| none | none | none | none |")
        for label in mapped["nearby_power_labels"]:
            lines.append(
                f"| {label['name']} | {label['layer']}/{label['texttype']} | `{label['xy']}` | {label['distance']:.1f} |"
            )
        lines.append("")
    return "\n".join(lines)


def _parse_layer_pair(text: str) -> tuple[int, int]:
    left, right = text.split("/", 1)
    return int(left), int(right)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--ext", type=Path, required=True)
    parser.add_argument("--scale", type=int, default=5)
    parser.add_argument("--layer-pair", action="append", default=[])
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--json-report", type=Path)
    parser.add_argument("--md-report", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    layer_pairs = [_parse_layer_pair(item) for item in args.layer_pair] if args.layer_pair else DEFAULT_LAYER_PAIRS
    summary = build_well_substrate_audit(
        gds_path=args.gds.resolve(),
        ext_path=args.ext.resolve(),
        scale=args.scale,
        layer_pairs=layer_pairs,
        limit=args.limit,
    )
    if args.json_report:
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if args.md_report:
        args.md_report.parent.mkdir(parents=True, exist_ok=True)
        args.md_report.write_text(render_markdown(summary), encoding="utf-8")
    print(f"records={len(summary['records'])}")
    print(f"equivs={len(summary['equiv_records'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
