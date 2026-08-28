#!/usr/bin/env python3
"""Diagnose tap/guardring connectivity to expected MOS body nets.

The MOS implant/well coverage can be correct while body extraction still
collapses if tap/guardring connectivity is ambiguous. This diagnostic maps each
source MOS to its placed bbox, finds tap.drawing geometry in that bbox, and
reports which ioPin net boxes the tap component reaches. It can be run on both
the full simplified connectivity graph and a no-diff graph to see whether
active diffusion is the bridge that collapses domains.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from diagnose_extracted_device_mapping import attach_layout_boxes, parse_bound_file, parse_placements, parse_source_mos_netlist
from diagnose_gds_connectivity import Box, Element, UnionFind, build_connectivity, parse_gds_boundaries, read_iopin


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Diagnose MOS tap/body connectivity.")
    parser.add_argument("--source-netlist", type=Path, required=True)
    parser.add_argument("--bound", type=Path, required=True)
    parser.add_argument("--magical-run-log", type=Path, required=True)
    parser.add_argument("--gds", type=Path, required=True)
    parser.add_argument("--iopin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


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


def elements_for_root(elements: list[Element], uf: UnionFind, root: int) -> list[Element]:
    return [element for element in elements if uf.find(element.idx) == root]


def nets_overlapping_component(
    component: list[Element],
    pins: dict[str, tuple[int, Box]],
    *,
    pin_purpose_only: bool = False,
) -> list[str]:
    nets: list[str] = []
    for pin_name, (_layer, pin_box) in pins.items():
        if any(
            element.bbox.overlaps(pin_box)
            and (not pin_purpose_only or element.kind == "pin")
            for element in component
        ):
            nets.append(pin_name)
    return sorted(nets)


def summarize_instance_tap_connections(
    source_instance: str,
    expected_body_net: str,
    layout_box: Box,
    elements: list[Element],
    uf: UnionFind,
    pins: dict[str, tuple[int, Box]],
) -> dict[str, Any]:
    tap_elements = [
        element
        for element in elements
        if element.name == "tap.drawing" and element.bbox.overlaps(layout_box)
    ]
    roots = sorted({uf.find(element.idx) for element in tap_elements})
    component_reports: list[dict[str, Any]] = []
    reached_nets: set[str] = set()
    pin_purpose_reached_nets: set[str] = set()
    observation_codes: list[str] = []
    if not tap_elements:
        observation_codes.append("local_tap_geometry_missing_in_instance_bbox")
    for root in roots:
        members = elements_for_root(elements, uf, root)
        nets = nets_overlapping_component(members, pins)
        pin_purpose_nets = nets_overlapping_component(members, pins, pin_purpose_only=True)
        reached_nets.update(nets)
        pin_purpose_reached_nets.update(pin_purpose_nets)
        component_reports.append(
            {
                "root": root,
                "nets": nets,
                "pin_purpose_nets": pin_purpose_nets,
                "member_count": len(members),
                "tap_count": sum(1 for item in members if item.name == "tap.drawing"),
            }
        )
    return {
        "source_instance": source_instance,
        "expected_body_net": expected_body_net,
        "layout_box": layout_box.text(),
        "tap_box_count": len(tap_elements),
        "tap_component_count": len(roots),
        "tap_component_nets": sorted(reached_nets),
        "tap_component_pin_purpose_nets": sorted(pin_purpose_reached_nets),
        "tap_components": component_reports,
        "observation_codes": observation_codes,
    }


def classify_tap_connections(summary: dict[str, Any]) -> tuple[str, list[str]]:
    issue_codes: list[str] = []
    expected = str(summary.get("expected_body_net", ""))
    nets = set(str(item) for item in summary.get("tap_component_nets", []))
    pin_nets = set(str(item) for item in summary.get("tap_component_pin_purpose_nets", []))

    if summary.get("tap_box_count", 0) == 0:
        return "pass", []

    if expected and expected not in nets:
        issue_codes.append("tap_component_missing_expected_body")

    # ioPin boxes can overlap routing guides and nearby device geometry, so they
    # are useful as weak evidence that the expected body net is reachable, but
    # not strong evidence that extra nets are actually tied to the tap. Pin
    # purpose shapes are explicit labels and are therefore the safer source for
    # unexpected-body failures.
    unexpected = pin_nets - {expected}
    if unexpected:
        issue_codes.append("tap_component_reaches_unexpected_body")
    return ("pass" if not issue_codes else "fail", sorted(issue_codes))


def summarize_all_instances(
    source_netlist: Path,
    bound_file: Path,
    magical_run_log: Path,
    elements: list[Element],
    uf: UnionFind,
    pins: dict[str, tuple[int, Box]],
) -> list[dict[str, Any]]:
    _ports, source_instances = parse_source_mos_netlist(source_netlist)
    placed = attach_layout_boxes(source_instances, parse_bound_file(bound_file), parse_placements(magical_run_log))
    reports: list[dict[str, Any]] = []
    for instance in placed:
        layout = instance.get("layout_box")
        if not layout:
            report = {
                "source_instance": instance["name"],
                "expected_body_net": instance.get("body_net", ""),
                "status": "fail",
                "issue_codes": ["missing_placement_or_bound"],
            }
        else:
            report = summarize_instance_tap_connections(
                instance["name"],
                instance.get("body_net", ""),
                Box(*layout),
                elements,
                uf,
                pins,
            )
            status, issue_codes = classify_tap_connections(report)
            report["status"] = status
            report["issue_codes"] = issue_codes
        reports.append(report)
    return reports


def classify_report(instances: list[dict[str, Any]], no_diff_instances: list[dict[str, Any]]) -> tuple[str, list[str]]:
    issue_codes = sorted(
        {
            issue
            for report in no_diff_instances
            for issue in report.get("issue_codes", [])
        }
    )
    return ("pass" if not issue_codes else "fail", issue_codes)


def detect_active_dependent_tap_overreach(
    instances: list[dict[str, Any]],
    no_diff_instances: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    no_diff_by_name = {
        str(instance.get("source_instance", "")): instance
        for instance in no_diff_instances
    }
    observations: list[dict[str, Any]] = []
    for instance in instances:
        name = str(instance.get("source_instance", ""))
        no_diff = no_diff_by_name.get(name)
        if not no_diff:
            continue
        full_pin_nets = sorted({str(item) for item in instance.get("tap_component_pin_purpose_nets", [])})
        no_diff_pin_nets = sorted({str(item) for item in no_diff.get("tap_component_pin_purpose_nets", [])})
        extra_full_only = sorted(set(full_pin_nets) - set(no_diff_pin_nets))
        if not extra_full_only:
            continue
        if "tap_component_reaches_unexpected_body" not in instance.get("issue_codes", []):
            continue
        if no_diff.get("issue_codes"):
            continue
        observations.append(
            {
                "source_instance": name,
                "expected_body_net": str(instance.get("expected_body_net", "")),
                "full_pin_purpose_nets": full_pin_nets,
                "no_diff_pin_purpose_nets": no_diff_pin_nets,
                "extra_full_only_pin_purpose_nets": extra_full_only,
                "observation_code": "active_dependent_tap_overreach",
            }
        )
    return observations


def diagnose(source_netlist: Path, bound_file: Path, magical_run_log: Path, gds: Path, iopin: Path) -> dict[str, Any]:
    pins = read_iopin(iopin)
    elements = parse_gds_boundaries(gds)
    uf = build_connectivity(elements)
    full_instances = summarize_all_instances(source_netlist, bound_file, magical_run_log, elements, uf, pins)

    no_diff_elements = without_layers(elements, {"diff.drawing"})
    no_diff_uf = build_connectivity(no_diff_elements)
    no_diff_instances = summarize_all_instances(
        source_netlist,
        bound_file,
        magical_run_log,
        no_diff_elements,
        no_diff_uf,
        pins,
    )
    status, issue_codes = classify_report(full_instances, no_diff_instances)
    active_dependent_tap_overreach = detect_active_dependent_tap_overreach(full_instances, no_diff_instances)
    return {
        "schema_version": "tap_body_connections.v1",
        "status": status,
        "issue_codes": issue_codes,
        "observation_codes": sorted(
            {item["observation_code"] for item in active_dependent_tap_overreach}
        ),
        "inputs": {
            "source_netlist": str(source_netlist),
            "bound_file": str(bound_file),
            "magical_run_log": str(magical_run_log),
            "gds": str(gds),
            "iopin": str(iopin),
        },
        "active_dependent_tap_overreach": active_dependent_tap_overreach,
        "full_connectivity": {
            "instances": full_instances,
        },
        "no_diff_connectivity": {
            "instances": no_diff_instances,
        },
    }


def main() -> int:
    args = parse_args()
    report = diagnose(args.source_netlist, args.bound, args.magical_run_log, args.gds, args.iopin)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
