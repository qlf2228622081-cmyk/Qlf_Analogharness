#!/usr/bin/env python3
"""Combine Magic extraction evidence and simplified GDS traces.

This report is intentionally diagnostic.  It does not decide how to fix the
layout; it records whether the electrical meaning expressed by the GDS agrees
with what Magic extracts from the same GDS.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


MOS_RE = re.compile(r"^\s*m\S+", re.IGNORECASE)
SKY130_MOS_RE = re.compile(r"\bsky130_fd_pr__(?:n|p)fet_", re.IGNORECASE)


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def trace_status(path: Path) -> dict[str, Any]:
    trace = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": trace.get("status", "missing"),
        "path_length": int(trace.get("path_length", 0) or 0),
    }


def trace_status_with_fallback(case_dir: Path, stem: str, legacy_stem: str) -> dict[str, Any]:
    path = case_dir / stem
    if not path.exists():
        legacy_path = case_dir / legacy_stem
        if legacy_path.exists():
            path = legacy_path
    return trace_status(path)


def count_mos_devices(spice: Path) -> int:
    if not spice.exists():
        return 0
    count = 0
    for line in spice.read_text(encoding="utf-8", errors="replace").splitlines():
        if MOS_RE.match(line) or SKY130_MOS_RE.search(line):
            count += 1
    return count


def parse_iopin_duplicate_boxes(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []
    groups: dict[tuple[str, str, str, str, str], list[str]] = defaultdict(list)
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 6:
            continue
        name, layer, x1, y1, x2, y2 = parts
        groups[(layer, x1, y1, x2, y2)].append(name)
    duplicates = []
    for (layer, x1, y1, x2, y2), pins in groups.items():
        if len(pins) < 2:
            continue
        duplicates.append(
            {
                "layer": int(layer),
                "box": [int(x1), int(y1), int(x2), int(y2)],
                "pins": sorted(pins),
            }
        )
    return sorted(duplicates, key=lambda item: (item["layer"], item["box"], item["pins"]))


def net_pair_matches(pair: dict[str, Any], left: str, right: str) -> bool:
    pair_nets = {str(pair.get("net_a", "")).lower(), str(pair.get("net_b", "")).lower()}
    return pair_nets == {left.lower(), right.lower()}


def case_has_equiv(case: dict[str, Any], left: str, right: str) -> bool:
    return any(net_pair_matches(pair, left, right) for pair in case.get("magic_equiv_pairs", []))


def summarize_raw_route_terminal_scan(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "instance_count": int(data.get("instance_count", 0) or 0),
        "fail_count": int(data.get("fail_count", 0) or 0),
        "fail_instances": data.get("fail_instances", []),
        "advisory_count": int(data.get("advisory_count", 0) or 0),
    }


def summarize_pin_override_ab(path: Path | None, vdd: str, vss: str) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    cases = data.get("cases", [])
    baseline = next((case for case in cases if case.get("variant") == "baseline"), {})
    override = next((case for case in cases if str(case.get("variant", "")).startswith("pin_coord_override")), {})
    baseline_signal_equiv = case_has_equiv(baseline, "vinn", "vinp")
    override_signal_equiv = case_has_equiv(override, "vinn", "vinp")
    override_vdd_vss_equiv = case_has_equiv(override, vdd, vss)
    return {
        "path": str(path),
        "exists": path.exists(),
        "baseline_signal_equiv": baseline_signal_equiv,
        "override_signal_equiv": override_signal_equiv,
        "resolved_signal_equiv": baseline_signal_equiv and not override_signal_equiv,
        "vdd_vss_equiv_persists": override_vdd_vss_equiv,
    }


def summarize_power_pin_geometry(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "issue_codes": data.get("issue_codes", []),
        "pair": data.get("pair", {}),
    }


def summarize_local_bridge_ab(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    cases = data.get("cases", [])
    clean_cases = [
        case
        for case in cases
        if isinstance(case, dict) and not bool(case.get("unknown_layer_import_error"))
    ]
    masked_cases = [
        case
        for case in clean_cases
        if str(case.get("variant", "")) != "baseline"
    ]
    return {
        "path": str(path),
        "exists": path.exists(),
        "case_count": len(cases) if isinstance(cases, list) else 0,
        "clean_case_count": len(clean_cases),
        "masked_case_count": len(masked_cases),
        "vdd_vss_equiv_persists_in_clean_variants": bool(masked_cases)
        and all(bool(case.get("ext_has_vdd_vss_equiv")) for case in masked_cases),
        "variants": [str(case.get("variant", "")) for case in clean_cases],
    }


def summarize_ext_naming_probe(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "issue_codes": data.get("issue_codes", []),
        "cases": data.get("cases", {}),
        "interpretation": data.get("interpretation", []),
    }


def summarize_ext_domain_membership(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "domain_net": data.get("domain_net", ""),
        "terminal_role_counts": data.get("terminal_role_counts", {}),
        "issue_codes": data.get("issue_codes", []),
        "device_count": int(data.get("device_count", 0) or 0),
        "devices_touching_domain": int(data.get("devices_touching_domain", 0) or 0),
    }


def summarize_ext_domain_offenders(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "domain_net": data.get("domain_net", ""),
        "issue_codes": data.get("issue_codes", []),
        "mapped_touching_device_count": int(data.get("mapped_touching_device_count", 0) or 0),
        "unmapped_touching_device_count": int(data.get("unmapped_touching_device_count", 0) or 0),
        "top_source_instance_offenders": data.get("top_source_instance_offenders", []),
    }


def summarize_magical_signal_path_pins(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "issue_codes": data.get("issue_codes", []),
        "mixed_signal_path_count": int(data.get("mixed_signal_path_count", 0) or 0),
        "unresolved_pin_ref_count": int(data.get("unresolved_pin_ref_count", 0) or 0),
        "focus_instances": data.get("focus_instances", []),
        "mixed_signal_paths": data.get("mixed_signal_paths", []),
        "interpretation": data.get("interpretation", ""),
    }


def summarize_tap_body_connections(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    active_dependent = data.get("active_dependent_tap_overreach", [])
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "issue_codes": data.get("issue_codes", []),
        "observation_codes": data.get("observation_codes", []),
        "active_dependent_tap_overreach_count": len(active_dependent) if isinstance(active_dependent, list) else 0,
        "active_dependent_tap_overreach": active_dependent,
    }


def summarize_tap_overreach_paths(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    return {
        "path": str(path),
        "exists": path.exists(),
        "status": data.get("status", "missing"),
        "issue_codes": data.get("issue_codes", []),
        "diff_dependent_path_count": int(data.get("diff_dependent_path_count", 0) or 0),
        "focused_instances": data.get("focused_instances", []),
    }


def source_instances_from_offenders(path: Path) -> set[str]:
    data = read_json(path)
    return {
        str(item.get("source_instance", ""))
        for item in data.get("top_source_instance_offenders", [])
        if str(item.get("source_instance", ""))
    }


def summarize_focused_magic_ab(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {"path": "", "exists": False}
    data = read_json(path)
    cases = data.get("cases", [])
    baseline_case = next((case for case in cases if case.get("variant") == "baseline"), {})
    if not isinstance(baseline_case, dict):
        return {"path": str(path), "exists": path.exists(), "variants": []}

    baseline_dir = Path(str(baseline_case.get("magic_log", path.parent / "baseline" / "magic_extract.log"))).parent
    baseline_membership = read_json(baseline_dir / "domain_membership.json")
    baseline_offenders = source_instances_from_offenders(baseline_dir / "domain_offenders_full.json")
    baseline_touching = int(baseline_membership.get("devices_touching_domain", 0) or 0)

    variant_summaries: list[dict[str, Any]] = []
    max_reduction = 0
    for case in cases:
        if not isinstance(case, dict):
            continue
        variant = str(case.get("variant", ""))
        if not variant or variant == "baseline":
            continue
        case_dir = Path(str(case.get("magic_log", path.parent / variant / "magic_extract.log"))).parent
        membership = read_json(case_dir / "domain_membership.json")
        offenders = source_instances_from_offenders(case_dir / "domain_offenders_full.json")
        touching = int(membership.get("devices_touching_domain", 0) or 0)
        reduction = max(0, baseline_touching - touching)
        max_reduction = max(max_reduction, reduction)
        variant_summaries.append(
            {
                "variant": variant,
                "ext_has_vdd_vss_equiv": bool(case.get("ext_has_vdd_vss_equiv")),
                "unknown_layer_import_error": bool(case.get("unknown_layer_import_error")),
                "devices_touching_domain": touching,
                "touching_device_reduction": reduction,
                "terminal_role_counts": membership.get("terminal_role_counts", {}),
                "removed_source_instances": sorted(baseline_offenders - offenders),
                "added_source_instances": sorted(offenders - baseline_offenders),
            }
        )

    clean_variants = [case for case in variant_summaries if not case["unknown_layer_import_error"]]
    return {
        "path": str(path),
        "exists": path.exists(),
        "baseline_ext_has_vdd_vss_equiv": bool(baseline_case.get("ext_has_vdd_vss_equiv")),
        "baseline_touching_device_count": baseline_touching,
        "baseline_source_instance_count": len(baseline_offenders),
        "max_touching_device_reduction": max_reduction,
        "short_persists_in_clean_variants": bool(clean_variants)
        and all(bool(case.get("ext_has_vdd_vss_equiv")) for case in clean_variants),
        "variants": variant_summaries,
    }


def summarize_case(case: dict[str, Any], trace_root: Path, vdd: str, vss: str) -> dict[str, Any]:
    variant = str(case.get("variant", ""))
    case_dir = trace_root / variant
    trace = trace_status_with_fallback(
        case_dir,
        f"{vdd}_{vss}_connection_trace.json",
        "vdd_vss_connection_trace.json",
    )
    trace_no_diff = trace_status_with_fallback(
        case_dir,
        f"{vdd}_{vss}_connection_trace_no_diff.json",
        "vdd_vss_connection_trace_no_diff.json",
    )
    spice = case_dir / "Leung_DFCFC2_Pin_3_flat.spice"
    return {
        "variant": variant,
        "magic_log_has_vdd_vss_short": bool(case.get("log_has_vdd_vss_short")),
        "magic_ext_has_vdd_vss_equiv": bool(case.get("ext_has_vdd_vss_equiv")),
        "magic_substrate_nets": case.get("magic_substrate_nets", []),
        "simplified_trace": trace,
        "simplified_trace_without_diff": trace_no_diff,
        "extracted_spice": str(spice),
        "extracted_mos_count": count_mos_devices(spice),
    }


def summarize_semantics(
    ab_summary: Path,
    trace_root: Path,
    iopin: Path | None = None,
    vdd: str = "vdda",
    vss: str = "gnda",
    raw_route_terminal_scan: Path | None = None,
    pin_override_ab_summary: Path | None = None,
    power_pin_geometry: Path | None = None,
    local_bridge_ab_summary: Path | None = None,
    ext_naming_probe: Path | None = None,
    ext_domain_membership: Path | None = None,
    ext_domain_offenders: Path | None = None,
    magical_signal_path_pins: Path | None = None,
    tap_body_connections: Path | None = None,
    tap_overreach_paths: Path | None = None,
    focused_magic_ab_summary: Path | None = None,
) -> dict[str, Any]:
    ab = read_json(ab_summary)
    cases = [summarize_case(case, trace_root, vdd, vss) for case in ab.get("cases", [])]
    raw_scan = summarize_raw_route_terminal_scan(raw_route_terminal_scan)
    pin_override_ab = summarize_pin_override_ab(pin_override_ab_summary, vdd, vss)
    power_pin_geometry_summary = summarize_power_pin_geometry(power_pin_geometry)
    local_bridge_ab = summarize_local_bridge_ab(local_bridge_ab_summary)
    ext_naming = summarize_ext_naming_probe(ext_naming_probe)
    domain_membership = summarize_ext_domain_membership(ext_domain_membership)
    domain_offenders = summarize_ext_domain_offenders(ext_domain_offenders)
    signal_path_pins = summarize_magical_signal_path_pins(magical_signal_path_pins)
    tap_body = summarize_tap_body_connections(tap_body_connections)
    tap_paths = summarize_tap_overreach_paths(tap_overreach_paths)
    focused_ab = summarize_focused_magic_ab(focused_magic_ab_summary)
    issue_codes: list[str] = []
    observations: list[str] = []

    baseline = next((case for case in cases if case["variant"] == "baseline"), None)
    if baseline and baseline["simplified_trace"]["status"] == "connected" and baseline["simplified_trace_without_diff"]["status"] == "not_connected":
        issue_codes.append("baseline_simplified_short_depends_on_diff")

    if any(
        case["magic_log_has_vdd_vss_short"] and case["simplified_trace"]["status"] == "not_connected"
        for case in cases
    ):
        issue_codes.append("magic_short_without_simplified_gds_path")

    if any(
        case["variant"] == "global_delete_diff"
        and case["extracted_mos_count"] == 0
        and case["magic_log_has_vdd_vss_short"]
        for case in cases
    ):
        issue_codes.append("global_delete_diff_has_no_mos_but_magic_short")

    duplicate_boxes = parse_iopin_duplicate_boxes(iopin)
    if duplicate_boxes:
        issue_codes.append("iopin_duplicate_pin_boxes")
    if baseline and baseline["magic_ext_has_vdd_vss_equiv"] and raw_scan.get("exists") and raw_scan.get("fail_count") == 0:
        issue_codes.append("raw_route_terminal_scan_clean_but_magic_vdd_vss_equiv")
    if pin_override_ab.get("resolved_signal_equiv") and pin_override_ab.get("vdd_vss_equiv_persists"):
        issue_codes.append("pin_coord_override_resolves_signal_equiv_only")
    if (
        baseline
        and baseline["magic_ext_has_vdd_vss_equiv"]
        and power_pin_geometry_summary.get("exists")
        and power_pin_geometry_summary.get("status") == "pass"
        and power_pin_geometry_summary.get("issue_codes") == ["power_pin_geometry_clean"]
    ):
        issue_codes.append("power_pin_geometry_clean_but_magic_vdd_vss_equiv")
    if baseline and baseline["magic_ext_has_vdd_vss_equiv"] and local_bridge_ab.get("vdd_vss_equiv_persists_in_clean_variants"):
        issue_codes.append("local_active_bridge_mask_does_not_resolve_vdd_vss_equiv")
    if baseline and baseline["magic_ext_has_vdd_vss_equiv"] and ext_naming.get("exists"):
        for issue_code in ext_naming.get("issue_codes", []):
            if issue_code not in issue_codes:
                issue_codes.append(str(issue_code))
    if baseline and baseline["magic_ext_has_vdd_vss_equiv"] and domain_membership.get("exists"):
        for issue_code in domain_membership.get("issue_codes", []):
            if issue_code not in issue_codes:
                issue_codes.append(str(issue_code))
    if baseline and baseline["magic_ext_has_vdd_vss_equiv"] and domain_offenders.get("exists"):
        for issue_code in domain_offenders.get("issue_codes", []):
            if issue_code not in issue_codes:
                issue_codes.append(str(issue_code))
    if signal_path_pins.get("exists"):
        signal_path_issue_codes = [str(item) for item in signal_path_pins.get("issue_codes", [])]
        if "signal_path_contains_multiple_source_nets" in signal_path_issue_codes:
            observations.append("magical_signal_path_mixes_source_nets")
        if "focused_instance_signal_path_contains_multiple_source_nets" in signal_path_issue_codes:
            observations.append("magical_signal_path_focuses_domain_offenders")
    if tap_body.get("exists"):
        tap_observation_codes = [str(item) for item in tap_body.get("observation_codes", [])]
        if "active_dependent_tap_overreach" in tap_observation_codes:
            observations.append("tap_body_active_dependent_overreach")
    if tap_paths.get("exists"):
        tap_path_issue_codes = [str(item) for item in tap_paths.get("issue_codes", [])]
        if "tap_overreach_paths_diff_dependent" in tap_path_issue_codes:
            observations.append("tap_overreach_paths_diff_dependent")
    if (
        focused_ab.get("exists")
        and focused_ab.get("baseline_ext_has_vdd_vss_equiv")
        and focused_ab.get("short_persists_in_clean_variants")
        and int(focused_ab.get("max_touching_device_reduction", 0) or 0) > 0
    ):
        issue_codes.append("focused_device_region_mask_reduces_domain_offenders_but_short_persists")

    return {
        "schema_version": "layout_electrical_semantics_summary.v1",
        "status": "fail" if issue_codes else "pass",
        "issue_codes": issue_codes,
        "observations": observations,
        "inputs": {
            "ab_summary": str(ab_summary),
            "trace_root": str(trace_root),
            "iopin": str(iopin) if iopin else "",
            "vdd": vdd,
            "vss": vss,
            "raw_route_terminal_scan": str(raw_route_terminal_scan) if raw_route_terminal_scan else "",
            "pin_override_ab_summary": str(pin_override_ab_summary) if pin_override_ab_summary else "",
            "power_pin_geometry": str(power_pin_geometry) if power_pin_geometry else "",
            "local_bridge_ab_summary": str(local_bridge_ab_summary) if local_bridge_ab_summary else "",
            "ext_naming_probe": str(ext_naming_probe) if ext_naming_probe else "",
            "ext_domain_membership": str(ext_domain_membership) if ext_domain_membership else "",
            "ext_domain_offenders": str(ext_domain_offenders) if ext_domain_offenders else "",
            "magical_signal_path_pins": str(magical_signal_path_pins) if magical_signal_path_pins else "",
            "tap_body_connections": str(tap_body_connections) if tap_body_connections else "",
            "tap_overreach_paths": str(tap_overreach_paths) if tap_overreach_paths else "",
            "focused_magic_ab_summary": str(focused_magic_ab_summary) if focused_magic_ab_summary else "",
        },
        "interpretation": build_interpretation(issue_codes),
        "cases": cases,
        "iopin_duplicate_boxes": duplicate_boxes,
        "raw_route_terminal_scan": raw_scan,
        "pin_override_ab": pin_override_ab,
        "power_pin_geometry": power_pin_geometry_summary,
        "local_bridge_ab": local_bridge_ab,
        "ext_naming_probe": ext_naming,
        "ext_domain_membership": domain_membership,
        "ext_domain_offenders": domain_offenders,
        "magical_signal_path_pins": signal_path_pins,
        "tap_body_connections": tap_body,
        "tap_overreach_paths": tap_paths,
        "focused_magic_ab": focused_ab,
    }


def build_interpretation(issue_codes: list[str]) -> list[str]:
    notes: list[str] = []
    if "baseline_simplified_short_depends_on_diff" in issue_codes:
        notes.append("Baseline simplified GDS connectivity reaches VDD/VSS through diff-dependent geometry.")
    if "magic_short_without_simplified_gds_path" in issue_codes:
        notes.append("Magic still reports a VDD/VSS short in at least one variant where the simplified GDS tracer finds no VDD/VSS path.")
    if "global_delete_diff_has_no_mos_but_magic_short" in issue_codes:
        notes.append("After deleting all diff geometry, the extracted netlist has no MOS devices but Magic still collapses VDD/VSS; inspect top labels, pin shapes, and Magic extraction semantics.")
    if "iopin_duplicate_pin_boxes" in issue_codes:
        notes.append("Some ioPin entries share exactly the same layer and box, which is suspicious for net/port semantic preservation.")
    if "raw_route_terminal_scan_clean_but_magic_vdd_vss_equiv" in issue_codes:
        notes.append("Corrected raw MAGICAL route terminal scan has no MOS-local terminal failures, but Magic still creates VDD/VSS equivalence; prioritize extraction/pin/body semantic checks over local raw-route terminal shorts.")
    if "pin_coord_override_resolves_signal_equiv_only" in issue_codes:
        notes.append("Route-text pin coordinate override resolves the VINN/VINP signal equivalence, but VDD/VSS equivalence persists; treat signal pin coordinate pollution and power/body short as separate issues.")
    if "power_pin_geometry_clean_but_magic_vdd_vss_equiv" in issue_codes:
        notes.append("VDD/VSS top-level pin labels, pin-purpose shapes, and same-layer drawing geometry do not directly overlap, yet Magic still reports VDD/VSS equivalence; prioritize body/well/substrate extraction semantics over top power pin collision.")
    if "local_active_bridge_mask_does_not_resolve_vdd_vss_equiv" in issue_codes:
        notes.append("Deleting the local LI/LICON/DIFF geometry on the traced active-dependent psub-to-power path does not remove Magic VDD/VSS equivalence; the root cause is not that single local bridge alone.")
    if "label_only_reveals_anonymous_vdd_vss_equiv" in issue_codes:
        notes.append("No-pin extraction leaves the collapsed domain anonymous, while label-only extraction reveals VDD/VSS equivalence; pin-purpose geometry is not required to expose this domain collapse.")
    if "substrate_domain_touches_non_body_terminals" in issue_codes:
        notes.append("Magic .ext domain membership shows the suspected substrate domain touches MOS source/drain/gate terminals, not only body terminals; inspect active/body/well domain generation before treating this as a top-level pin issue.")
    if "substrate_domain_touches_gate_terminals" in issue_codes:
        notes.append("The suspected substrate domain also appears on MOS gate terminals in Magic .ext; this is a strong sign of deeper device/pin/domain semantic collapse.")
    if "domain_offenders_mapped_to_source_instances" in issue_codes:
        notes.append("Magic .ext domain offenders have been mapped back to source MOS instances; use top_source_instance_offenders to inspect the concrete generator/PCell regions instead of treating the issue as anonymous global collapse.")
    if "domain_gate_touch_mapped_to_source_instances" in issue_codes:
        notes.append("At least one source-mapped offender includes gate contact with the suspicious domain; prioritize those mapped source instances for G/S/body/well semantic debugging.")
    if "focused_device_region_mask_reduces_domain_offenders_but_short_persists" in issue_codes:
        notes.append("Focused local masking removes some domain offenders but does not clear VDD/VSS equivalence; treat the focused region as a partial contributor and inspect the repeated body/tap/diff generation pattern across remaining offenders.")
    return notes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize layout electrical semantics from Magic A/B and GDS traces.")
    parser.add_argument("--ab-summary", type=Path, required=True)
    parser.add_argument("--trace-root", type=Path, required=True)
    parser.add_argument("--iopin", type=Path)
    parser.add_argument("--vdd", default="vdda")
    parser.add_argument("--vss", default="gnda")
    parser.add_argument("--raw-route-terminal-scan", type=Path)
    parser.add_argument("--pin-override-ab-summary", type=Path)
    parser.add_argument("--power-pin-geometry", type=Path)
    parser.add_argument("--local-bridge-ab-summary", type=Path)
    parser.add_argument("--ext-naming-probe", type=Path)
    parser.add_argument("--ext-domain-membership", type=Path)
    parser.add_argument("--ext-domain-offenders", type=Path)
    parser.add_argument("--magical-signal-path-pins", type=Path)
    parser.add_argument("--tap-body-connections", type=Path)
    parser.add_argument("--tap-overreach-paths", type=Path)
    parser.add_argument("--focused-magic-ab-summary", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = summarize_semantics(
        args.ab_summary,
        args.trace_root,
        args.iopin,
        args.vdd,
        args.vss,
        args.raw_route_terminal_scan,
        args.pin_override_ab_summary,
        args.power_pin_geometry,
        args.local_bridge_ab_summary,
        args.ext_naming_probe,
        args.ext_domain_membership,
        args.ext_domain_offenders,
        args.magical_signal_path_pins,
        args.tap_body_connections,
        args.tap_overreach_paths,
        args.focused_magic_ab_summary,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status={report['status']}")
    print(f"issue_codes={','.join(report['issue_codes']) or 'none'}")
    print(f"output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
