#!/usr/bin/env python3
"""Compare local MAGICAL route.gds layers against remapped Sky130 GDS layers.

This diagnostic sits at the boundary identified by staged extraction:
`route.gds -> sky130.gds`.  It does not run Magic.  It asks whether the local
geometry around source instances is merely remapped layer-for-layer, and calls
out mappings whose semantics are known to be lossy for Sky130 extraction.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from diagnose_extracted_device_mapping import attach_layout_boxes, parse_bound_file, parse_placements, parse_source_mos_netlist
from remap_gds_to_sky130 import load_export_map
from split_sky130_tap_from_diff import Box, parse_boundary_records


SKY130_LAYER_NAMES = {
    (64, 20): "nwell.drawing",
    (65, 20): "diff.drawing",
    (65, 44): "tap.drawing",
    (66, 20): "poly.drawing",
    (66, 44): "licon1.drawing",
    (67, 20): "li1.drawing",
    (67, 44): "mcon.drawing",
    (68, 20): "met1.drawing",
    (68, 44): "via.drawing",
    (69, 20): "met2.drawing",
    (69, 44): "via2.drawing",
    (70, 20): "met3.drawing",
    (70, 44): "via3.drawing",
    (71, 20): "met4.drawing",
    (71, 44): "via4.drawing",
    (72, 20): "met5.drawing",
    (93, 44): "nsdm.drawing",
    (94, 20): "psdm.drawing",
}


@dataclass(frozen=True)
class LayerBox:
    layer: int
    datatype: int
    name: str
    bbox: Box


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose local route.gds to sky130.gds layer mapping.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--route-gds", type=Path, required=True)
    parser.add_argument("--sky130-gds", type=Path, required=True)
    parser.add_argument("--export-map", type=Path, required=True)
    parser.add_argument("--focus-instance", action="append", default=[], help="Source MOS instance to include. Defaults to all.")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def layer_key(layer: int, datatype: int, name: str) -> str:
    return f"{layer}/{datatype} {name}"


def route_layer_name(layer: int, export_map: dict[int, Any]) -> str:
    target = export_map.get(layer)
    if target is None:
        return "unmapped"
    return target.magical_layer


def sky130_layer_name(layer: int, datatype: int) -> str:
    return SKY130_LAYER_NAMES.get((layer, datatype), "unmapped")


def parse_layer_boxes(gds: Path, names_by_layer: dict[tuple[int, int], str] | None = None, export_map: dict[int, Any] | None = None) -> list[LayerBox]:
    boxes: list[LayerBox] = []
    for record in parse_boundary_records(gds.read_bytes()):
        if names_by_layer is not None:
            name = names_by_layer.get((record.layer, record.datatype), "unmapped")
        elif export_map is not None:
            name = route_layer_name(record.layer, export_map)
        else:
            name = "unmapped"
        boxes.append(LayerBox(record.layer, record.datatype, name, record.bbox))
    return boxes


def count_overlapping_layers(boxes: list[LayerBox], query: Box) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in boxes:
        if not item.bbox.overlaps(query):
            continue
        key = layer_key(item.layer, item.datatype, item.name)
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def matching_records(boxes: list[LayerBox], query: Box, names: set[str]) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    for item in boxes:
        if item.name not in names or not item.bbox.overlaps(query):
            continue
        matches.append(
            {
                "layer": item.layer,
                "datatype": item.datatype,
                "name": item.name,
                "bbox": item.bbox.text(),
            }
        )
    return matches


def classify_layer_mapping(summary: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    route_counts = summary.get("route_layer_counts", {})
    sky_counts = summary.get("sky130_layer_counts", {})
    route_has_od = any(str(key).endswith(" OD") for key in route_counts)
    sky_has_diff = any(str(key).endswith(" diff.drawing") for key in sky_counts)
    sky_has_tap = any(str(key).endswith(" tap.drawing") for key in sky_counts)
    if route_has_od and sky_has_diff and not sky_has_tap:
        issues.append("od_maps_to_diff_before_tap_semantics")
    if any(str(key).endswith(" NW") for key in route_counts) and sky_has_diff:
        # This is not automatically wrong, but it marks the exact boundary where
        # Magic starts interpreting abstract PCell shapes as real device domains.
        issues.append("abstract_pcell_layers_enter_sky130_extraction")
    return issues


def summarize_instance_mapping(instance: dict[str, Any], route_boxes: list[LayerBox], sky_boxes: list[LayerBox]) -> dict[str, Any]:
    layout = instance.get("layout_box")
    if not layout:
        return {
            "source_instance": instance.get("name", ""),
            "status": "fail",
            "issue_codes": ["missing_layout_box"],
        }
    query = Box(*layout)
    summary = {
        "source_instance": instance.get("name", ""),
        "source_model": instance.get("model", ""),
        "source_terminals": instance.get("terminals", []),
        "source_parameters": instance.get("parameters", {}),
        "layout_box": query.text(),
        "route_layer_counts": count_overlapping_layers(route_boxes, query),
        "sky130_layer_counts": count_overlapping_layers(sky_boxes, query),
        "route_sensitive_records": matching_records(route_boxes, query, {"NW", "OD", "PO", "PP", "NP"}),
        "sky130_sensitive_records": matching_records(
            sky_boxes,
            query,
            {"nwell.drawing", "diff.drawing", "tap.drawing", "poly.drawing", "psdm.drawing", "nsdm.drawing"},
        ),
    }
    issues = classify_layer_mapping(summary)
    summary["status"] = "pass" if not issues else "fail"
    summary["issue_codes"] = issues
    return summary


def diagnose(
    source_netlist: Path,
    bound_file: Path,
    magical_run_log: Path,
    route_gds: Path,
    sky130_gds: Path,
    export_map_path: Path,
    focus_instances: list[str],
) -> dict[str, Any]:
    export_map = load_export_map(export_map_path)
    _ports, source_instances = parse_source_mos_netlist(source_netlist)
    placed = attach_layout_boxes(source_instances, parse_bound_file(bound_file), parse_placements(magical_run_log))
    focus = set(focus_instances)
    selected = [item for item in placed if not focus or item["name"] in focus]
    route_boxes = parse_layer_boxes(route_gds, export_map=export_map)
    sky_boxes = parse_layer_boxes(sky130_gds, names_by_layer=SKY130_LAYER_NAMES)
    instance_reports = [summarize_instance_mapping(instance, route_boxes, sky_boxes) for instance in selected]
    issue_codes = sorted({issue for report in instance_reports for issue in report.get("issue_codes", [])})
    return {
        "schema_version": "route_sky130_layer_mapping_diagnosis.v1",
        "status": "pass" if not issue_codes else "fail",
        "issue_codes": issue_codes,
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound_file": str(bound_file),
            "magical_run_log": str(magical_run_log),
            "route_gds": str(route_gds),
            "sky130_gds": str(sky130_gds),
            "export_map": str(export_map_path),
            "focus_instances": focus_instances,
        },
        "instances": instance_reports,
    }


def main() -> int:
    args = parse_args()
    report = diagnose(
        args.source_netlist,
        args.bound,
        args.magical_run_log,
        args.route_gds,
        args.sky130_gds,
        args.export_map,
        args.focus_instance,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
