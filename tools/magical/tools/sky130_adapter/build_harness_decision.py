#!/usr/bin/env python3
"""Build a V1 Harness decision record from risk report and sample status."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


SEVERITY_ORDER = {"observation": 0, "warning": 1, "fail": 2}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build harness_decision.json for a Sky130 case.")
    parser.add_argument("--risk-report", type=Path, required=True)
    parser.add_argument("--sample-record", type=Path, required=True)
    parser.add_argument("--lvs-decomposition", type=Path, help="Optional LVS decomposition diagnosis JSON.")
    parser.add_argument("--psub-geometry", type=Path, help="Optional psub/substrate geometry diagnosis JSON.")
    parser.add_argument("--extracted-device-mapping", type=Path, help="Optional source/extracted device mapping diagnosis JSON.")
    parser.add_argument("--route-sky130-layer-mapping", type=Path, help="Optional route.gds to sky130.gds layer mapping diagnosis JSON.")
    parser.add_argument("--layout-electrical-semantics", type=Path, help="Optional layout electrical semantics diagnosis JSON.")
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


def unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value not in result:
            result.append(value)
    return result


def actions_for_lvs_issues(issue_codes: list[str]) -> list[str]:
    actions: list[str] = []
    if "route_not_final" in issue_codes or "top_port_short" in issue_codes:
        actions.append("fix_route_before_lvs_normalization")
    if "missing_extracted_capacitor_proxy" in issue_codes:
        actions.append("validate_or_blackbox_mim_proxy_before_final_lvs")
    if "mos_instance_count_mismatch" in issue_codes:
        actions.append("normalize_mos_finger_decomposition_after_clean_route")
    if "body_domain_mismatch" in issue_codes or "substrate_power_domain_conflict" in issue_codes:
        actions.append("audit_pcell_body_well_and_adapter_body_constraints")
    if "internal_body_net_connectivity_mismatch" in issue_codes:
        actions.append("audit_bulk_equal_pin_routing_and_pcell_body_contacts")
    if "psub_magic_substrate_disagreement" in issue_codes:
        actions.append("fix_magical_psub_well_abstraction_or_constraints")
    return actions


def actions_for_psub_geometry_issues(issue_codes: list[str]) -> list[str]:
    actions: list[str] = []
    if "psub_active_dependent_vdd_path_with_magic_conflict" in issue_codes:
        actions.append("audit_pcell_body_well_and_adapter_body_constraints")
    if (
        "magic_substrate_on_signal" in issue_codes
        or "magic_equates_signal_to_power" in issue_codes
        or "psub_active_dependent_signal_path_with_magic_conflict" in issue_codes
    ):
        actions.append("audit_active_diff_body_extraction_semantics")
    if (
        "psub_geometry_vdd_path_with_magic_conflict" in issue_codes
        or "psub_geometry_missing_vss_path_with_magic_conflict" in issue_codes
    ):
        actions.append("fix_psub_geometry_before_lvs_or_pex_training")
    if "magic_substrate_on_vdd" in issue_codes or "magic_equates_vdd_vss" in issue_codes:
        actions.append("fix_magical_psub_well_abstraction_or_constraints")
    return actions


def actions_for_extracted_device_mapping_issues(issue_codes: list[str]) -> list[str]:
    actions: list[str] = []
    if "source_extracted_terminal_topology_mismatch" in issue_codes:
        actions.append("audit_adapter_pnr_terminal_binding")
    if "source_body_extracted_body_mismatch" in issue_codes:
        actions.append("audit_extracted_device_body_mapping")
    if "extracted_body_collapses_to_signal" in issue_codes:
        actions.append("audit_active_diff_body_extraction_semantics")
    if "extracted_body_collapses_to_power" in issue_codes:
        actions.append("audit_pcell_body_well_and_adapter_body_constraints")
    if "unmatched_extracted_devices" in issue_codes:
        actions.append("audit_magic_device_origin_to_source_instance_mapping")
    return actions


def numeric_param_gt_one(value: Any) -> bool:
    try:
        return float(str(value).strip()) > 1.0
    except ValueError:
        return False


def has_multifinger_terminal_mismatch(
    lvs_decomposition: dict[str, Any] | None,
    extracted_device_mapping: dict[str, Any] | None,
) -> bool:
    if not extracted_device_mapping or extracted_device_mapping.get("status") != "fail":
        return False
    if "source_extracted_terminal_topology_mismatch" not in extracted_device_mapping.get("issue_codes", []):
        return False
    if lvs_decomposition:
        missing_ports = [str(item) for item in lvs_decomposition.get("missing_extracted_ports", [])]
        source_mos_count = lvs_decomposition.get("source_mos_count")
        extracted_mos_count = lvs_decomposition.get("extracted_mos_count")
        if source_mos_count != extracted_mos_count and not missing_ports:
            return False
    for instance in extracted_device_mapping.get("instances", []):
        params = instance.get("source_parameters", {})
        if not numeric_param_gt_one(params.get("nf", 1)):
            continue
        terminal_alignment = instance.get("terminal_alignment", {})
        missing_source_terminal_nets = terminal_alignment.get("missing_source_terminal_nets", [])
        role_mismatch_counts = terminal_alignment.get("role_mismatch_counts", {})
        if missing_source_terminal_nets or int(role_mismatch_counts.get("D", 0) or 0) > 0:
            return True
    return False


def actions_for_route_sky130_layer_mapping_issues(issue_codes: list[str]) -> list[str]:
    actions: list[str] = []
    if "od_maps_to_diff_before_tap_semantics" in issue_codes:
        actions.append("audit_active_diff_body_extraction_semantics")
    if "abstract_pcell_layers_enter_sky130_extraction" in issue_codes:
        actions.append("audit_route_to_sky130_layer_semantics")
    return actions


def actions_for_layout_electrical_semantics_issues(issue_codes: list[str]) -> list[str]:
    actions: list[str] = []
    if "iopin_duplicate_pin_boxes" in issue_codes:
        actions.append("audit_pin_label_coordinate_source")
    if (
        "magic_short_without_simplified_gds_path" in issue_codes
        or "global_delete_diff_has_no_mos_but_magic_short" in issue_codes
    ):
        actions.append("audit_magic_equiv_vs_gds_connectivity_semantics")
    if "baseline_simplified_short_depends_on_diff" in issue_codes:
        actions.append("audit_active_diff_body_extraction_semantics")
    if (
        "power_pin_geometry_clean_but_magic_vdd_vss_equiv" in issue_codes
        or "local_active_bridge_mask_does_not_resolve_vdd_vss_equiv" in issue_codes
        or "label_only_reveals_anonymous_vdd_vss_equiv" in issue_codes
        or "substrate_domain_touches_non_body_terminals" in issue_codes
        or "substrate_domain_touches_gate_terminals" in issue_codes
        or "domain_offenders_mapped_to_source_instances" in issue_codes
        or "domain_gate_touch_mapped_to_source_instances" in issue_codes
    ):
        actions.append("audit_global_magic_equiv_and_substrate_semantics")
    if "focused_device_region_mask_reduces_domain_offenders_but_short_persists" in issue_codes:
        actions.append("audit_repeated_body_tap_diff_generation_pattern")
    return actions


def has_signal_substrate_conflict(issue_codes: list[str]) -> bool:
    return any(
        issue_code in issue_codes
        for issue_code in [
            "magic_substrate_on_signal",
            "magic_equates_signal_to_power",
            "psub_active_dependent_signal_path_with_magic_conflict",
        ]
    )


def has_clean_route_substrate_conflict(
    lvs_decomposition: dict[str, Any] | None,
    lvs_issue_codes: list[str],
    psub_geometry_issue_codes: list[str],
) -> bool:
    if not lvs_decomposition or lvs_decomposition.get("route_status") != "completed_clean":
        return False
    substrate_issue_codes = {
        "body_domain_mismatch",
        "substrate_power_domain_conflict",
        "psub_magic_substrate_disagreement",
        "magic_substrate_on_vdd",
        "magic_equates_vdd_vss",
        "psub_active_dependent_vdd_path_with_magic_conflict",
    }
    return any(issue in substrate_issue_codes for issue in lvs_issue_codes + psub_geometry_issue_codes)


def build_harness_decision(
    risk_report: dict[str, Any],
    sample_record: dict[str, Any],
    lvs_decomposition: dict[str, Any] | None = None,
    psub_geometry: dict[str, Any] | None = None,
    extracted_device_mapping: dict[str, Any] | None = None,
    route_sky130_layer_mapping: dict[str, Any] | None = None,
    layout_electrical_semantics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sample_status = sample_record.get("status", {})
    graph_usable = bool(sample_record.get("training_sample", {}).get("usable_for_graph_learning", False))
    lvs_ok = sample_status.get("connectivity_lvs_match") is True
    drc_ok = sample_status.get("drc_count") == 0
    pex_caps = sample_status.get("pex_capacitor_count")
    pex_ok = isinstance(pex_caps, int) and pex_caps >= 0

    recommended_actions: list[str] = []
    blocking_reasons: list[str] = []
    if not drc_ok:
        blocking_reasons.append("drc_not_clean")
    if not lvs_ok:
        blocking_reasons.append("lvs_not_matched")
    if not pex_ok:
        blocking_reasons.append("pex_missing_or_invalid")
    if not graph_usable:
        blocking_reasons.append("sample_not_marked_usable")
    lvs_issue_codes: list[str] = []
    if not lvs_ok and lvs_decomposition and lvs_decomposition.get("status") == "fail":
        lvs_issue_codes = [str(item) for item in lvs_decomposition.get("issue_codes", [])]
        blocking_reasons.extend(lvs_issue_codes)
    psub_geometry_issue_codes: list[str] = []
    if psub_geometry and psub_geometry.get("status") == "fail":
        psub_geometry_issue_codes = [str(item) for item in psub_geometry.get("issue_codes", [])]
        blocking_reasons.extend(psub_geometry_issue_codes)
    extracted_device_mapping_issue_codes: list[str] = []
    if extracted_device_mapping and extracted_device_mapping.get("status") == "fail":
        extracted_device_mapping_issue_codes = [
            str(item) for item in extracted_device_mapping.get("issue_codes", [])
        ]
        blocking_reasons.extend(extracted_device_mapping_issue_codes)
    route_sky130_layer_mapping_issue_codes: list[str] = []
    if (
        route_sky130_layer_mapping
        and route_sky130_layer_mapping.get("status") == "fail"
        and (not lvs_ok or not graph_usable)
    ):
        route_sky130_layer_mapping_issue_codes = [
            str(item) for item in route_sky130_layer_mapping.get("issue_codes", [])
        ]
        blocking_reasons.extend(route_sky130_layer_mapping_issue_codes)
    if has_multifinger_terminal_mismatch(lvs_decomposition, extracted_device_mapping):
        blocking_reasons.append("multifinger_mos_extraction_mismatch")
    layout_electrical_semantics_issue_codes: list[str] = []
    if (
        layout_electrical_semantics
        and layout_electrical_semantics.get("status") == "fail"
        and (not lvs_ok or not graph_usable)
    ):
        layout_electrical_semantics_issue_codes = [
            str(item) for item in layout_electrical_semantics.get("issue_codes", [])
        ]
        blocking_reasons.extend(layout_electrical_semantics_issue_codes)

    if blocking_reasons:
        decision = "reject_pipeline_artifact"
        usable_for_training = False
        recommended_actions.append("fix_pipeline_artifact")
        recommended_actions.extend(actions_for_lvs_issues(lvs_issue_codes))
        recommended_actions.extend(actions_for_psub_geometry_issues(psub_geometry_issue_codes))
        recommended_actions.extend(actions_for_extracted_device_mapping_issues(extracted_device_mapping_issue_codes))
        recommended_actions.extend(actions_for_route_sky130_layer_mapping_issues(route_sky130_layer_mapping_issue_codes))
        recommended_actions.extend(actions_for_layout_electrical_semantics_issues(layout_electrical_semantics_issue_codes))
        if "multifinger_mos_extraction_mismatch" in blocking_reasons:
            recommended_actions.append("audit_multifinger_pcell_terminal_semantics")
        if has_signal_substrate_conflict(psub_geometry_issue_codes) or has_clean_route_substrate_conflict(
            lvs_decomposition,
            lvs_issue_codes,
            psub_geometry_issue_codes,
        ):
            recommended_actions = [
                action for action in recommended_actions if action != "fix_route_before_lvs_normalization"
            ]
    else:
        max_severity = str(risk_report.get("summary", {}).get("max_severity", "observation"))
        if SEVERITY_ORDER.get(max_severity, 0) >= SEVERITY_ORDER["fail"]:
            decision = "reject_candidate"
            usable_for_training = True
            recommended_actions.append("manual_review")
        elif max_severity == "warning":
            decision = "review_with_warnings"
            usable_for_training = True
            recommended_actions.extend(risk_report.get("summary", {}).get("recommended_actions", []))
        else:
            decision = "accept_as_v1_sample"
            usable_for_training = True
            recommended_actions.extend(risk_report.get("summary", {}).get("recommended_actions", []))

    return {
        "schema_version": "harness_decision.v1",
        "case_name": risk_report.get("case_name") or sample_record.get("case_name"),
        "decision": decision,
        "usable_for_training": usable_for_training,
        "blocking_reasons": blocking_reasons,
        "recommended_actions": unique(recommended_actions),
        "inputs": {
            "risk_report_schema": risk_report.get("schema_version"),
            "sample_record_schema": sample_record.get("schema_version"),
            "lvs_decomposition_schema": lvs_decomposition.get("schema_version") if lvs_decomposition else None,
            "psub_geometry_schema": psub_geometry.get("schema_version") if psub_geometry else None,
            "extracted_device_mapping_schema": extracted_device_mapping.get("schema_version") if extracted_device_mapping else None,
            "route_sky130_layer_mapping_schema": route_sky130_layer_mapping.get("schema_version") if route_sky130_layer_mapping else None,
            "layout_electrical_semantics_schema": layout_electrical_semantics.get("schema_version") if layout_electrical_semantics else None,
        },
    }


def main() -> int:
    args = parse_args()
    risk_report = json.loads(args.risk_report.read_text(encoding="utf-8"))
    sample_record = json.loads(args.sample_record.read_text(encoding="utf-8"))
    lvs_decomposition = None
    if args.lvs_decomposition:
        lvs_decomposition = json.loads(args.lvs_decomposition.read_text(encoding="utf-8"))
    psub_geometry = None
    if args.psub_geometry:
        psub_geometry = json.loads(args.psub_geometry.read_text(encoding="utf-8"))
    extracted_device_mapping = None
    if args.extracted_device_mapping:
        extracted_device_mapping = json.loads(args.extracted_device_mapping.read_text(encoding="utf-8"))
    route_sky130_layer_mapping = None
    if args.route_sky130_layer_mapping:
        route_sky130_layer_mapping = json.loads(args.route_sky130_layer_mapping.read_text(encoding="utf-8"))
    layout_electrical_semantics = None
    if args.layout_electrical_semantics:
        layout_electrical_semantics = json.loads(args.layout_electrical_semantics.read_text(encoding="utf-8"))
    decision = build_harness_decision(
        risk_report,
        sample_record,
        lvs_decomposition,
        psub_geometry,
        extracted_device_mapping,
        route_sky130_layer_mapping,
        layout_electrical_semantics,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(decision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
