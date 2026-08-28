#!/usr/bin/env python3
"""Diagnose PMOS nwell components against source body domains.

This is a geometry-level probe for cases like DFCFC2 where the source netlist
contains more than one PMOS body domain. It checks whether translated nwell
geometry merges those domains before Magic extraction.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from split_sky130_tap_from_diff import Box, parse_boundary_records


NWELL_LAYER = 64
NWELL_DATATYPE = 20
PMOS_MODEL_RE = re.compile(r"sky130_fd_pr__pfet", re.IGNORECASE)
MOS_LINE_RE = re.compile(r"^(M\S+)\s+\(([^)]*)\)\s+(\S+)")
OFFSET_RE = re.compile(r"node\s+\S+_(M\S+)\s+(-?\d+)\s+(-?\d+)")


@dataclass(frozen=True)
class MosInstance:
    name: str
    body_net: str
    order_index: int


@dataclass(frozen=True)
class PlacedInstance:
    name: str
    body_net: str
    bbox: Box


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        root_left = self.find(left)
        root_right = self.find(right)
        if root_left != root_right:
            self.parent[root_right] = root_left


def parse_source_pmos(source_netlist: Path) -> tuple[list[str], list[MosInstance]]:
    mos_order: list[str] = []
    pmos: list[MosInstance] = []
    for line in source_netlist.read_text(encoding="utf-8").splitlines():
        match = MOS_LINE_RE.match(line.strip())
        if not match:
            continue
        name, pins_text, model = match.groups()
        pins = pins_text.split()
        if len(pins) < 4:
            continue
        order_index = len(mos_order)
        mos_order.append(name)
        if PMOS_MODEL_RE.search(model):
            pmos.append(MosInstance(name=name, body_net=pins[3], order_index=order_index))
    return mos_order, pmos


def parse_offsets(magical_run_log: Path) -> dict[str, tuple[int, int]]:
    offsets: dict[str, tuple[int, int]] = {}
    for match in OFFSET_RE.finditer(magical_run_log.read_text(encoding="utf-8", errors="replace")):
        offsets[match.group(1)] = (int(match.group(2)), int(match.group(3)))
    return offsets


def parse_bounds(bound_file: Path, mos_order: list[str]) -> dict[str, Box]:
    bounds: dict[str, Box] = {}
    lines = [line.strip() for line in bound_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    for name, line in zip(mos_order, lines[1:]):
        parts = line.split()
        if len(parts) != 4:
            continue
        bounds[name] = Box(*(int(item) for item in parts))
    return bounds


def placed_pmos_instances(
    source_netlist: Path,
    bound_file: Path,
    magical_run_log: Path,
) -> list[PlacedInstance]:
    mos_order, pmos = parse_source_pmos(source_netlist)
    bounds = parse_bounds(bound_file, mos_order)
    offsets = parse_offsets(magical_run_log)
    placed: list[PlacedInstance] = []
    for inst in pmos:
        if inst.name not in bounds or inst.name not in offsets:
            continue
        bbox = bounds[inst.name]
        offset_x, offset_y = offsets[inst.name]
        placed.append(
            PlacedInstance(
                name=inst.name,
                body_net=inst.body_net,
                bbox=Box(bbox.x1 + offset_x, bbox.y1 + offset_y, bbox.x2 + offset_x, bbox.y2 + offset_y),
            )
        )
    return placed


def nwell_boxes(gds: Path) -> list[Box]:
    return [
        record.bbox
        for record in parse_boundary_records(gds.read_bytes())
        if record.layer == NWELL_LAYER and record.datatype == NWELL_DATATYPE
    ]


def nwell_components(boxes: list[Box]) -> tuple[UnionFind, dict[int, list[int]]]:
    uf = UnionFind(len(boxes))
    for idx, box in enumerate(boxes):
        for other_idx in range(idx):
            if box.overlaps(boxes[other_idx]):
                uf.union(idx, other_idx)
    components: dict[int, list[int]] = {}
    for idx in range(len(boxes)):
        components.setdefault(uf.find(idx), []).append(idx)
    return uf, components


def assign_instances_to_nwell_components(
    placed: list[PlacedInstance],
    boxes: list[Box],
    uf: UnionFind,
) -> dict[int, list[PlacedInstance]]:
    assignments: dict[int, list[PlacedInstance]] = {}
    for inst in placed:
        roots = {uf.find(idx) for idx, box in enumerate(boxes) if box.overlaps(inst.bbox)}
        for root in roots:
            assignments.setdefault(root, []).append(inst)
    return assignments


def classify(assignments: dict[int, list[PlacedInstance]]) -> tuple[str, list[str]]:
    issue_codes: list[str] = []
    for instances in assignments.values():
        body_nets = {inst.body_net for inst in instances}
        if len(body_nets) > 1:
            issue_codes.append("nwell_component_merges_body_domains")
            break
    return ("pass" if not issue_codes else "fail", issue_codes)


def diagnose(source_netlist: Path, bound_file: Path, magical_run_log: Path, gds: Path) -> dict[str, Any]:
    placed = placed_pmos_instances(source_netlist, bound_file, magical_run_log)
    boxes = nwell_boxes(gds)
    uf, components = nwell_components(boxes)
    assignments = assign_instances_to_nwell_components(placed, boxes, uf)
    status, issue_codes = classify(assignments)
    component_reports: list[dict[str, Any]] = []
    for root, instances in sorted(assignments.items()):
        body_nets = sorted({inst.body_net for inst in instances})
        component_reports.append(
            {
                "component_root": root,
                "body_nets": body_nets,
                "pmos_instances": [{"name": inst.name, "body_net": inst.body_net} for inst in instances],
                "nwell_box_count": len(components.get(root, [])),
            }
        )
    return {
        "schema_version": "nwell_body_domains.v1",
        "status": status,
        "issue_codes": issue_codes,
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound_file": str(bound_file),
            "magical_run_log": str(magical_run_log),
            "gds": str(gds),
        },
        "pmos_instance_count": len(placed),
        "nwell_box_count": len(boxes),
        "nwell_component_count": len(components),
        "components": component_reports,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose PMOS nwell/body-domain geometry.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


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
