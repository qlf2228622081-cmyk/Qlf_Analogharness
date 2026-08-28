#!/usr/bin/env python3
"""Diagnose geometry-level power-net shorts in Sky130 GDS.

This read-only diagnostic parses Sky130 drawing/pin geometry and TEXT labels,
builds the same simplified metal/contact connectivity graph used by
``diagnose_gds_connectivity.py``, and reports whether multiple named power nets
attach to the same physical component.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.sky130_adapter import diagnose_gds_connectivity as conn


REPO_ROOT = Path(__file__).resolve().parents[2]
LABEL_TO_DRAWING = {
    (67, 5): "li1.drawing",
    (68, 5): "met1.drawing",
    (72, 5): "met5.drawing",
}
METAL_STACK_NAMES = {
    "li1.drawing",
    "mcon.drawing",
    "met1.drawing",
    "via.drawing",
    "met2.drawing",
    "via2.drawing",
    "met3.drawing",
    "via3.drawing",
    "met4.drawing",
    "via4.drawing",
    "met5.drawing",
    "li1.pin",
    "met1.pin",
    "met5.pin",
}


@dataclass(frozen=True)
class PowerLabel:
    name: str
    layer: int | None
    texttype: int | None
    xy: tuple[int, int] | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "layer": self.layer,
            "texttype": self.texttype,
            "xy": list(self.xy) if self.xy is not None else None,
        }


def _read_string(payload: bytes) -> str:
    return payload.rstrip(b"\0").decode("ascii", errors="replace")


def parse_gds_text_labels(path: Path) -> list[PowerLabel]:
    data = path.read_bytes()
    offset = 0
    in_text = False
    layer: int | None = None
    texttype: int | None = None
    points: list[tuple[int, int]] = []
    string = ""
    labels: list[PowerLabel] = []

    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"Truncated GDS record header at byte {offset}")
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        if record_len < 4:
            raise ValueError(f"Invalid GDS record length {record_len} at byte {offset}")
        payload = data[offset + 4 : offset + record_len]

        if record_type == 0x0C:  # TEXT
            in_text = True
            layer = None
            texttype = None
            points = []
            string = ""
        elif in_text and record_type == 0x0D:  # LAYER
            layer = conn.read_int2(payload)
        elif in_text and record_type == 0x16:  # TEXTTYPE
            texttype = conn.read_int2(payload)
        elif in_text and record_type == 0x10:  # XY
            points = conn.read_int4_pairs(payload)
        elif in_text and record_type == 0x19:  # STRING
            string = _read_string(payload)
        elif record_type == 0x11:  # ENDEL
            if in_text:
                labels.append(PowerLabel(string, layer, texttype, points[0] if points else None))
            in_text = False

        offset += record_len

    return labels


def _label_root(elements: list[conn.Element], uf: conn.UnionFind, label: PowerLabel) -> int | None:
    if label.xy is None or label.layer is None or label.texttype is None:
        return None
    drawing_name = LABEL_TO_DRAWING.get((label.layer, label.texttype))
    if drawing_name is None:
        return None
    candidates = [
        element
        for element in elements
        if element.name == drawing_name and element.bbox.contains_point(label.xy)
    ]
    if not candidates:
        # Labels are sometimes snapped to a nearby edge. Keep the first pass
        # geometry-strict, then allow an intentionally tiny DBU margin so the
        # report distinguishes "not attached" from real shorts without being
        # brittle to label placement.
        label_box = conn.Box(label.xy[0], label.xy[1], label.xy[0], label.xy[1]).expanded(1)
        candidates = [
            element
            for element in elements
            if element.name == drawing_name and element.bbox.overlaps(label_box)
        ]
    if not candidates:
        return None
    return uf.find(candidates[0].idx)


def _component_bbox(members: list[conn.Element]) -> list[int] | None:
    if not members:
        return None
    return [
        min(element.bbox.x1 for element in members),
        min(element.bbox.y1 for element in members),
        max(element.bbox.x2 for element in members),
        max(element.bbox.y2 for element in members),
    ]


def _layer_counts(members: list[conn.Element]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for element in members:
        counts[element.name] += 1
    return dict(sorted(counts.items()))


def filter_elements_for_mode(elements: list[conn.Element], *, mode: str) -> list[conn.Element]:
    if mode == "full":
        return elements
    if mode != "metal":
        raise ValueError(f"Unsupported connectivity mode: {mode}")
    filtered_raw = [element for element in elements if element.name in METAL_STACK_NAMES]
    return [
        conn.Element(
            idx=idx,
            layer=element.layer,
            datatype=element.datatype,
            name=element.name,
            bbox=element.bbox,
            kind=element.kind,
        )
        for idx, element in enumerate(filtered_raw)
    ]


def summarize_power_short(
    elements: list[conn.Element],
    labels: list[PowerLabel],
    *,
    power_nets: tuple[str, ...] = ("vdda", "gnda"),
) -> dict[str, Any]:
    normalized_nets = tuple(net.lower() for net in power_nets)
    power_labels = [label for label in labels if label.name.lower() in normalized_nets]
    uf = conn.build_connectivity(elements)

    labels_by_net: dict[str, list[dict[str, Any]]] = {net: [] for net in normalized_nets}
    roots_by_net: dict[str, list[int]] = {net: [] for net in normalized_nets}
    unattached_labels: list[dict[str, Any]] = []

    for label in power_labels:
        net = label.name.lower()
        root = _label_root(elements, uf, label)
        row = label.as_dict() | {"root": root}
        labels_by_net[net].append(row)
        if root is None:
            unattached_labels.append(row)
        elif root not in roots_by_net[net]:
            roots_by_net[net].append(root)

    nets_by_root: dict[int, set[str]] = defaultdict(set)
    for net, roots in roots_by_net.items():
        for root in roots:
            nets_by_root[root].add(net)

    short_components: list[dict[str, Any]] = []
    for root, nets in sorted(nets_by_root.items()):
        if len(nets) < 2:
            continue
        members = conn.component_members(elements, uf, root)
        short_components.append(
            {
                "root": root,
                "nets": sorted(nets),
                "element_count": len(members),
                "bbox": _component_bbox(members),
                "layer_counts": _layer_counts(members),
            }
        )

    net_roots: dict[str, int | None] = {
        net: roots[0] if roots else None
        for net, roots in roots_by_net.items()
    }
    return {
        "power_nets": list(normalized_nets),
        "power_label_count": len(power_labels),
        "labels_by_net": labels_by_net,
        "net_roots": net_roots,
        "roots_by_net": {net: sorted(roots) for net, roots in roots_by_net.items()},
        "unattached_labels": unattached_labels,
        "short_detected": bool(short_components),
        "short_components": short_components,
    }


def render_markdown(gds_path: Path, summary: dict[str, Any]) -> str:
    lines = [
        "# GDS Power-Net Short Diagnosis",
        "",
        f"- GDS: `{gds_path}`",
        f"- Connectivity mode: `{summary['connectivity_mode']}`",
        f"- Power nets: `{', '.join(summary['power_nets'])}`",
        f"- Power labels parsed: {summary['power_label_count']}",
        f"- Short detected: {'yes' if summary['short_detected'] else 'no'}",
        "",
        "## Net roots",
        "",
        "| net | roots | labels |",
        "| --- | --- | ---: |",
    ]
    for net in summary["power_nets"]:
        roots = summary["roots_by_net"].get(net, [])
        lines.append(f"| {net} | {', '.join(str(root) for root in roots) if roots else 'none'} | {len(summary['labels_by_net'].get(net, []))} |")

    lines.extend(["", "## Short components", ""])
    if not summary["short_components"]:
        lines.append("No component has more than one requested power net attached.")
    for component in summary["short_components"]:
        lines.extend(
            [
                f"### Component {component['root']}",
                "",
                f"- Nets: `{', '.join(component['nets'])}`",
                f"- Element count: {component['element_count']}",
                f"- BBox: `{component['bbox']}`",
                f"- Layer counts: `{component['layer_counts']}`",
                "",
            ]
        )

    lines.extend(["", "## Unattached power labels", ""])
    if not summary["unattached_labels"]:
        lines.append("None.")
    for label in summary["unattached_labels"]:
        lines.append(f"- `{label['name']}` at `{label['xy']}` on `{label['layer']}/{label['texttype']}`")
    lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose GDS geometry-level power-net shorts.")
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument(
        "--mode",
        choices=["metal", "full"],
        default="metal",
        help="metal checks routed interconnect only; full also includes diffusion/licon geometry.",
    )
    parser.add_argument("--power-nets", nargs="+", default=["vdda", "gnda"])
    parser.add_argument("--json-report", type=Path)
    parser.add_argument("--md-report", type=Path)
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    gds_path = args.gds.resolve()
    try:
        if not gds_path.is_file():
            raise FileNotFoundError(gds_path)
        elements = filter_elements_for_mode(conn.parse_gds_boundaries(gds_path), mode=args.mode)
        labels = parse_gds_text_labels(gds_path)
        summary = summarize_power_short(elements, labels, power_nets=tuple(args.power_nets))
        summary["connectivity_mode"] = args.mode
        if args.json_report:
            args.json_report.parent.mkdir(parents=True, exist_ok=True)
            args.json_report.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
        if args.md_report:
            args.md_report.parent.mkdir(parents=True, exist_ok=True)
            args.md_report.write_text(render_markdown(gds_path, summary), encoding="utf-8")
        print(f"GDS: {gds_path}")
        print(f"Power labels: {summary['power_label_count']}")
        print(f"Short detected: {'yes' if summary['short_detected'] else 'no'}")
        if summary["short_components"]:
            for component in summary["short_components"]:
                print(f"short component {component['root']}: {','.join(component['nets'])}")
        return 2 if summary["short_detected"] else 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
