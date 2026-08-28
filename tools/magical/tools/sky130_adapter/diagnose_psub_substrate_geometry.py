#!/usr/bin/env python3
"""Diagnose psub/substrate geometry around MAGICAL synthetic substrate pins.

This report sits below LVS. It asks whether the synthetic psub evidence from
MAGICAL routing is geometrically connected to the expected VSS pin component in
the final pinned Sky130 GDS, or whether it has drifted toward VDD before Magic
extraction names the substrate.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from diagnose_gds_connectivity import Box, Element, UnionFind, build_connectivity, component_members, layer_counts, parse_gds_boundaries, read_iopin
from diagnose_lvs_decomposition import parse_magic_ext_evidence, parse_magical_psub_route_evidence
from trace_gds_pin_connection import (
    annotate_element_with_instances,
    build_adjacency,
    element_summary,
    load_device_mapping_instances,
    pin_element_indices,
    shortest_path,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose psub/substrate geometry evidence.")
    parser.add_argument("--gds", type=Path, required=True, help="Final pinned-shapes Sky130 GDS.")
    parser.add_argument("--iopin", type=Path, required=True, help="MAGICAL ioPin file.")
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--magical-gr", type=Path, required=True)
    parser.add_argument("--magic-ext", type=Path, required=True)
    parser.add_argument("--device-mapping", type=Path, help="Optional extracted-device mapping JSON for path annotation.")
    parser.add_argument("--vdd", required=True)
    parser.add_argument("--vss", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def normalize_pin_lookup(pins: dict[str, tuple[int, Box]]) -> dict[str, tuple[int, Box]]:
    return {name.lower(): value for name, value in pins.items()}


def roots_for_pin(elements: list[Element], uf: UnionFind, pin_box: Box) -> set[int]:
    roots: set[int] = set()
    for element in elements:
        if element.kind == "pin" and element.bbox.overlaps(pin_box):
            roots.add(uf.find(element.idx))
    return roots


def roots_for_shape(elements: list[Element], uf: UnionFind, shape: list[int]) -> set[int]:
    query = Box(*shape)
    roots: set[int] = set()
    for element in elements:
        if element.name in {"met5.drawing", "met5.pin"} and element.bbox.overlaps(query):
            roots.add(uf.find(element.idx))
    return roots


def indices_for_shape(elements: list[Element], shape: list[int]) -> list[int]:
    if len(shape) != 4:
        return []
    query = Box(*shape)
    return [
        element.idx
        for element in elements
        if element.name in {"met5.drawing", "met5.pin"} and element.bbox.overlaps(query)
    ]


def trace_shape_to_pin_path(
    elements: list[Element],
    pins: dict[str, tuple[int, Box]],
    shape: list[int],
    pin_name: str,
    device_mapping_instances: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    normalized_pins = normalize_pin_lookup(pins)
    starts = indices_for_shape(elements, shape)
    targets = set(pin_element_indices(elements, normalized_pins, pin_name.lower()))
    path = shortest_path(build_adjacency(elements), starts, targets)
    result: list[dict[str, Any]] = []
    for idx, reason in path:
        summary = element_summary(elements[idx], reason)
        if device_mapping_instances:
            overlaps = annotate_element_with_instances(elements[idx], device_mapping_instances)
            if overlaps:
                summary["overlapping_instances"] = overlaps
        result.append(summary)
    return result


def pin_overlaps_for_roots(elements: list[Element], uf: UnionFind, roots: set[int], pins: dict[str, tuple[int, Box]]) -> list[str]:
    overlaps: list[str] = []
    for pin_name, (_layer, box) in pins.items():
        for element in elements:
            if uf.find(element.idx) in roots and element.kind == "pin" and element.bbox.overlaps(box):
                overlaps.append(pin_name)
                break
    return sorted(overlaps)


def without_layers(elements: list[Element], excluded_names: set[str]) -> list[Element]:
    filtered = [element for element in elements if element.name not in excluded_names]
    return [
        Element(
            idx=new_idx,
            layer=element.layer,
            datatype=element.datatype,
            name=element.name,
            bbox=element.bbox,
            kind=element.kind,
        )
        for new_idx, element in enumerate(filtered)
    ]


def summarize_component_layers(elements: list[Element], uf: UnionFind, roots: set[int]) -> dict[str, int]:
    members: list[Element] = []
    for root in roots:
        members.extend(component_members(elements, uf, root))
    return layer_counts(members)


def summarize_psub_geometry(
    elements: list[Element],
    uf: UnionFind,
    psub_evidence: list[dict[str, Any]],
    pins: dict[str, tuple[int, Box]],
    vdd: str,
    vss: str,
    device_mapping_instances: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    normalized_pins = normalize_pin_lookup(pins)
    vdd_pin = normalized_pins.get(vdd.lower())
    vss_pin = normalized_pins.get(vss.lower())
    psub = psub_evidence[0] if psub_evidence else {}
    psub_roots = roots_for_shape(elements, uf, psub.get("shape", [])) if psub else set()
    vdd_roots = roots_for_pin(elements, uf, vdd_pin[1]) if vdd_pin else set()
    vss_roots = roots_for_pin(elements, uf, vss_pin[1]) if vss_pin else set()
    psub_pin_overlaps = pin_overlaps_for_roots(elements, uf, psub_roots, normalized_pins)

    no_diff_elements = without_layers(elements, {"diff.drawing"})
    no_diff_uf = build_connectivity(no_diff_elements)
    psub_roots_no_diff = roots_for_shape(no_diff_elements, no_diff_uf, psub.get("shape", [])) if psub else set()
    vdd_roots_no_diff = roots_for_pin(no_diff_elements, no_diff_uf, vdd_pin[1]) if vdd_pin else set()
    vss_roots_no_diff = roots_for_pin(no_diff_elements, no_diff_uf, vss_pin[1]) if vss_pin else set()
    psub_pin_overlaps_no_diff = pin_overlaps_for_roots(no_diff_elements, no_diff_uf, psub_roots_no_diff, normalized_pins)

    psub_to_vdd = bool(psub_roots & vdd_roots)
    psub_to_vss = bool(psub_roots & vss_roots)
    psub_to_vdd_no_diff = bool(psub_roots_no_diff & vdd_roots_no_diff)
    psub_to_vss_no_diff = bool(psub_roots_no_diff & vss_roots_no_diff)
    psub_to_vdd_path = (
        trace_shape_to_pin_path(elements, pins, psub.get("shape", []), vdd, device_mapping_instances) if psub else []
    )
    psub_to_vss_path = (
        trace_shape_to_pin_path(elements, pins, psub.get("shape", []), vss, device_mapping_instances) if psub else []
    )
    psub_to_vdd_path_no_diff = (
        trace_shape_to_pin_path(no_diff_elements, pins, psub.get("shape", []), vdd) if psub else []
    )
    psub_to_vss_path_no_diff = (
        trace_shape_to_pin_path(no_diff_elements, pins, psub.get("shape", []), vss) if psub else []
    )
    return {
        "psub_route_net": str(psub.get("net", "")),
        "psub_route_shape": psub.get("shape", []),
        "psub_route_db_layer": psub.get("db_layer"),
        "psub_geometry_roots": sorted(psub_roots),
        "vdd_pin_roots": sorted(vdd_roots),
        "vss_pin_roots": sorted(vss_roots),
        "psub_connected_to_vdd_pin": psub_to_vdd,
        "psub_connected_to_vss_pin": psub_to_vss,
        "psub_component_pin_overlaps": psub_pin_overlaps,
        "psub_component_layer_counts": summarize_component_layers(elements, uf, psub_roots),
        "psub_geometry_roots_no_diff": sorted(psub_roots_no_diff),
        "vdd_pin_roots_no_diff": sorted(vdd_roots_no_diff),
        "vss_pin_roots_no_diff": sorted(vss_roots_no_diff),
        "psub_connected_to_vdd_pin_no_diff": psub_to_vdd_no_diff,
        "psub_connected_to_vss_pin_no_diff": psub_to_vss_no_diff,
        "psub_component_pin_overlaps_no_diff": psub_pin_overlaps_no_diff,
        "psub_component_layer_counts_no_diff": summarize_component_layers(no_diff_elements, no_diff_uf, psub_roots_no_diff),
        "psub_active_dependent_vdd_path": psub_to_vdd and not psub_to_vdd_no_diff,
        "psub_active_dependent_vss_path": psub_to_vss and not psub_to_vss_no_diff,
        "psub_to_vdd_path_length": len(psub_to_vdd_path),
        "psub_to_vdd_path": psub_to_vdd_path,
        "psub_to_vss_path_length": len(psub_to_vss_path),
        "psub_to_vss_path": psub_to_vss_path,
        "psub_to_vdd_path_no_diff_length": len(psub_to_vdd_path_no_diff),
        "psub_to_vdd_path_no_diff": psub_to_vdd_path_no_diff,
        "psub_to_vss_path_no_diff_length": len(psub_to_vss_path_no_diff),
        "psub_to_vss_path_no_diff": psub_to_vss_path_no_diff,
    }


def classify_psub_geometry(summary: dict[str, Any], vdd: str, vss: str) -> dict[str, Any]:
    issue_codes: list[str] = []
    vdd_l = vdd.lower()
    vss_l = vss.lower()
    route_net = str(summary.get("psub_route_net", "")).lower()
    substrate_nets = {str(item).lower() for item in summary.get("magic_substrate_nets", [])}
    equiv_pairs = {
        frozenset((str(item.get("net_a", "")).lower(), str(item.get("net_b", "")).lower()))
        for item in summary.get("magic_equiv_pairs", [])
    }
    psub_pin_overlaps = {str(item).lower() for item in summary.get("psub_component_pin_overlaps", [])}
    psub_pin_overlaps_no_diff = {str(item).lower() for item in summary.get("psub_component_pin_overlaps_no_diff", [])}
    substrate_signal_nets = substrate_nets - {vdd_l, vss_l}
    active_dependent_signal_overlaps = (psub_pin_overlaps - psub_pin_overlaps_no_diff) - {vdd_l, vss_l}
    if route_net and route_net != vss_l:
        issue_codes.append("psub_route_not_on_vss")
    if vdd_l in substrate_nets:
        issue_codes.append("magic_substrate_on_vdd")
    if substrate_signal_nets:
        issue_codes.append("magic_substrate_on_signal")
    if frozenset((vdd_l, vss_l)) in equiv_pairs:
        issue_codes.append("magic_equates_vdd_vss")
    if any(pair & substrate_signal_nets and pair & {vdd_l, vss_l} for pair in equiv_pairs):
        issue_codes.append("magic_equates_signal_to_power")
    magic_conflict = "magic_substrate_on_vdd" in issue_codes or "magic_equates_vdd_vss" in issue_codes
    signal_magic_conflict = "magic_substrate_on_signal" in issue_codes or "magic_equates_signal_to_power" in issue_codes
    if summary.get("psub_connected_to_vdd_pin_no_diff", summary.get("psub_connected_to_vdd_pin")) and magic_conflict:
        issue_codes.append("psub_geometry_vdd_path_with_magic_conflict")
    elif summary.get("psub_connected_to_vdd_pin") and magic_conflict:
        issue_codes.append("psub_active_dependent_vdd_path_with_magic_conflict")
    if not summary.get("psub_connected_to_vss_pin_no_diff", summary.get("psub_connected_to_vss_pin")) and magic_conflict:
        issue_codes.append("psub_geometry_missing_vss_path_with_magic_conflict")
    if active_dependent_signal_overlaps and signal_magic_conflict:
        issue_codes.append("psub_active_dependent_signal_path_with_magic_conflict")
    return {
        "status": "pass" if not issue_codes else "fail",
        "issue_codes": issue_codes,
    }


def diagnose(
    gds: Path,
    iopin: Path,
    magical_run_log: Path,
    magical_gr: Path,
    magic_ext: Path,
    vdd: str,
    vss: str,
    device_mapping: Path | None = None,
) -> dict[str, Any]:
    elements = parse_gds_boundaries(gds)
    uf = build_connectivity(elements)
    pins = read_iopin(iopin)
    psub_evidence = parse_magical_psub_route_evidence(magical_run_log, magical_gr)
    substrate_nets, equiv_pairs = parse_magic_ext_evidence(magic_ext)
    device_mapping_instances = load_device_mapping_instances(device_mapping)
    summary = summarize_psub_geometry(elements, uf, psub_evidence, pins, vdd, vss, device_mapping_instances)
    summary["magic_substrate_nets"] = substrate_nets
    summary["magic_equiv_pairs"] = equiv_pairs
    classification = classify_psub_geometry(summary, vdd, vss)
    return {
        "schema_version": "psub_substrate_geometry_diagnosis.v1",
        "status": classification["status"],
        "issue_codes": classification["issue_codes"],
        "inputs": {
            "gds": str(gds),
            "iopin": str(iopin),
            "magical_run_log": str(magical_run_log),
            "magical_gr": str(magical_gr),
            "magic_ext": str(magic_ext),
            "device_mapping": str(device_mapping) if device_mapping else "",
            "vdd": vdd,
            "vss": vss,
        },
        **summary,
    }


def main() -> int:
    args = parse_args()
    report = diagnose(
        args.gds,
        args.iopin,
        args.magical_run_log,
        args.magical_gr,
        args.magic_ext,
        args.vdd,
        args.vss,
        args.device_mapping,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
