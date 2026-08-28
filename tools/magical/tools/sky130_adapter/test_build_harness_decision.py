#!/usr/bin/env python3
"""Tests for V1 Harness diagnostic decision generation."""

from __future__ import annotations

import unittest

from build_harness_decision import build_harness_decision


class BuildHarnessDecisionTest(unittest.TestCase):
    def test_warning_risk_report_requests_backend_review_without_rejecting_sample(self) -> None:
        risk_report = {
            "schema_version": "parasitic_risk_report.v1",
            "case_name": "ota_core",
            "summary": {
                "max_severity": "warning",
                "recommended_actions": ["review_backend_layout", "record_as_training_sample"],
            },
            "findings": [
                {
                    "rule_id": "large_unmapped_extracted_net",
                    "severity": "warning",
                    "net": "a_25_264#",
                    "suggested_action": "review_backend_layout",
                }
            ],
        }
        sample_record = {
            "schema_version": "pex_graph_sample.v1",
            "case_name": "ota_core",
            "status": {
                "drc_count": 0,
                "connectivity_lvs_match": True,
                "pex_capacitor_count": 25,
            },
            "training_sample": {"usable_for_graph_learning": True},
        }

        decision = build_harness_decision(risk_report, sample_record)

        self.assertEqual(decision["schema_version"], "harness_decision.v1")
        self.assertEqual(decision["case_name"], "ota_core")
        self.assertEqual(decision["decision"], "review_with_warnings")
        self.assertTrue(decision["usable_for_training"])
        self.assertIn("review_backend_layout", decision["recommended_actions"])

    def test_failed_pipeline_artifact_blocks_training(self) -> None:
        decision = build_harness_decision(
            {"case_name": "broken", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "broken",
                "status": {"drc_count": "unknown", "connectivity_lvs_match": False, "pex_capacitor_count": "unknown"},
                "training_sample": {"usable_for_graph_learning": False},
            },
        )

        self.assertEqual(decision["decision"], "reject_pipeline_artifact")
        self.assertFalse(decision["usable_for_training"])
        self.assertIn("fix_pipeline_artifact", decision["recommended_actions"])

    def test_lvs_decomposition_issues_add_specific_blocking_reasons(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 25},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["route_not_final", "top_port_short", "mos_instance_count_mismatch"],
            },
        )

        self.assertEqual(decision["decision"], "reject_pipeline_artifact")
        self.assertIn("route_not_final", decision["blocking_reasons"])
        self.assertIn("top_port_short", decision["blocking_reasons"])
        self.assertIn("mos_instance_count_mismatch", decision["blocking_reasons"])
        self.assertIn("fix_route_before_lvs_normalization", decision["recommended_actions"])

    def test_body_domain_mismatch_requests_pcell_body_constraint_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["body_domain_mismatch"],
            },
        )

        self.assertIn("body_domain_mismatch", decision["blocking_reasons"])
        self.assertIn("audit_pcell_body_well_and_adapter_body_constraints", decision["recommended_actions"])

    def test_internal_body_net_mismatch_requests_bulk_pin_routing_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "pmos_internal_body", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "pmos_internal_body",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 15},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["internal_body_net_connectivity_mismatch"],
            },
        )

        self.assertIn("internal_body_net_connectivity_mismatch", decision["blocking_reasons"])
        self.assertIn("audit_bulk_equal_pin_routing_and_pcell_body_contacts", decision["recommended_actions"])

    def test_lvs_passed_sample_is_not_blocked_by_name_level_lvs_diagnostics(self) -> None:
        decision = build_harness_decision(
            {"case_name": "pmos_internal_body", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "pmos_internal_body",
                "status": {"drc_count": 0, "connectivity_lvs_match": True, "pex_capacitor_count": 10},
                "training_sample": {"usable_for_graph_learning": True},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["body_domain_mismatch", "internal_body_net_connectivity_mismatch"],
            },
        )

        self.assertEqual(decision["decision"], "accept_as_v1_sample")
        self.assertTrue(decision["usable_for_training"])
        self.assertEqual(decision["blocking_reasons"], [])
        self.assertNotIn("audit_bulk_equal_pin_routing_and_pcell_body_contacts", decision["recommended_actions"])

    def test_lvs_passed_sample_is_not_blocked_by_route_layer_semantics_diagnostics(self) -> None:
        decision = build_harness_decision(
            {"case_name": "nf1_parallel2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "nf1_parallel2",
                "status": {"drc_count": 0, "connectivity_lvs_match": True, "pex_capacitor_count": 6},
                "training_sample": {"usable_for_graph_learning": True},
            },
            route_sky130_layer_mapping={
                "schema_version": "route_sky130_layer_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "abstract_pcell_layers_enter_sky130_extraction",
                    "od_maps_to_diff_before_tap_semantics",
                ],
            },
        )

        self.assertEqual(decision["decision"], "accept_as_v1_sample")
        self.assertTrue(decision["usable_for_training"])
        self.assertEqual(decision["blocking_reasons"], [])

    def test_substrate_power_domain_conflict_requests_pcell_body_constraint_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["substrate_power_domain_conflict"],
            },
        )

        self.assertIn("substrate_power_domain_conflict", decision["blocking_reasons"])
        self.assertIn("audit_pcell_body_well_and_adapter_body_constraints", decision["recommended_actions"])

    def test_psub_magic_disagreement_requests_psub_well_abstraction_fix(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["psub_magic_substrate_disagreement"],
            },
        )

        self.assertIn("psub_magic_substrate_disagreement", decision["blocking_reasons"])
        self.assertIn("fix_magical_psub_well_abstraction_or_constraints", decision["recommended_actions"])

    def test_psub_geometry_report_blocks_vdd_connected_substrate_geometry(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            psub_geometry={
                "schema_version": "psub_substrate_geometry_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["psub_geometry_vdd_path_with_magic_conflict", "magic_substrate_on_vdd"],
            },
        )

        self.assertIn("psub_geometry_vdd_path_with_magic_conflict", decision["blocking_reasons"])
        self.assertIn("fix_psub_geometry_before_lvs_or_pex_training", decision["recommended_actions"])

    def test_active_dependent_substrate_path_requests_pcell_body_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            psub_geometry={
                "schema_version": "psub_substrate_geometry_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "magic_substrate_on_vdd",
                    "magic_equates_vdd_vss",
                    "psub_active_dependent_vdd_path_with_magic_conflict",
                ],
            },
        )

        self.assertIn("psub_active_dependent_vdd_path_with_magic_conflict", decision["blocking_reasons"])
        self.assertIn("audit_pcell_body_well_and_adapter_body_constraints", decision["recommended_actions"])
        self.assertIn("fix_magical_psub_well_abstraction_or_constraints", decision["recommended_actions"])

    def test_signal_substrate_collapse_requests_active_body_extraction_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            psub_geometry={
                "schema_version": "psub_substrate_geometry_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "magic_substrate_on_signal",
                    "magic_equates_signal_to_power",
                    "psub_active_dependent_signal_path_with_magic_conflict",
                ],
            },
        )

        self.assertIn("magic_substrate_on_signal", decision["blocking_reasons"])
        self.assertIn("magic_equates_signal_to_power", decision["blocking_reasons"])
        self.assertIn("psub_active_dependent_signal_path_with_magic_conflict", decision["blocking_reasons"])
        self.assertIn("audit_active_diff_body_extraction_semantics", decision["recommended_actions"])

    def test_layout_electrical_semantics_blocks_duplicate_pin_boxes(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            layout_electrical_semantics={
                "schema_version": "layout_electrical_semantics_summary.v1",
                "status": "fail",
                "issue_codes": [
                    "iopin_duplicate_pin_boxes",
                    "magic_short_without_simplified_gds_path",
                ],
            },
        )

        self.assertIn("iopin_duplicate_pin_boxes", decision["blocking_reasons"])
        self.assertIn("magic_short_without_simplified_gds_path", decision["blocking_reasons"])
        self.assertIn("audit_pin_label_coordinate_source", decision["recommended_actions"])
        self.assertIn("audit_magic_equiv_vs_gds_connectivity_semantics", decision["recommended_actions"])

    def test_layout_semantics_local_bridge_mask_persistence_requests_global_equiv_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            layout_electrical_semantics={
                "schema_version": "layout_electrical_semantics_summary.v1",
                "status": "fail",
                "issue_codes": [
                    "power_pin_geometry_clean_but_magic_vdd_vss_equiv",
                    "local_active_bridge_mask_does_not_resolve_vdd_vss_equiv",
                    "label_only_reveals_anonymous_vdd_vss_equiv",
                    "substrate_domain_touches_non_body_terminals",
                    "substrate_domain_touches_gate_terminals",
                    "domain_offenders_mapped_to_source_instances",
                    "domain_gate_touch_mapped_to_source_instances",
                ],
            },
        )

        self.assertIn("power_pin_geometry_clean_but_magic_vdd_vss_equiv", decision["blocking_reasons"])
        self.assertIn("local_active_bridge_mask_does_not_resolve_vdd_vss_equiv", decision["blocking_reasons"])
        self.assertIn("label_only_reveals_anonymous_vdd_vss_equiv", decision["blocking_reasons"])
        self.assertIn("substrate_domain_touches_non_body_terminals", decision["blocking_reasons"])
        self.assertIn("substrate_domain_touches_gate_terminals", decision["blocking_reasons"])
        self.assertIn("domain_offenders_mapped_to_source_instances", decision["blocking_reasons"])
        self.assertIn("domain_gate_touch_mapped_to_source_instances", decision["blocking_reasons"])
        self.assertIn("audit_global_magic_equiv_and_substrate_semantics", decision["recommended_actions"])

    def test_focused_region_mask_reduction_requests_repeated_body_tap_pattern_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 60},
                "training_sample": {"usable_for_graph_learning": False},
            },
            layout_electrical_semantics={
                "schema_version": "layout_electrical_semantics_summary.v1",
                "status": "fail",
                "issue_codes": [
                    "focused_device_region_mask_reduces_domain_offenders_but_short_persists",
                ],
            },
        )

        self.assertIn(
            "focused_device_region_mask_reduces_domain_offenders_but_short_persists",
            decision["blocking_reasons"],
        )
        self.assertIn("audit_repeated_body_tap_diff_generation_pattern", decision["recommended_actions"])

    def test_signal_substrate_collapse_overrides_generic_top_short_route_action(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["top_port_short"],
            },
            psub_geometry={
                "schema_version": "psub_substrate_geometry_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "magic_substrate_on_signal",
                    "magic_equates_signal_to_power",
                    "psub_active_dependent_signal_path_with_magic_conflict",
                ],
            },
        )

        self.assertIn("top_port_short", decision["blocking_reasons"])
        self.assertIn("audit_active_diff_body_extraction_semantics", decision["recommended_actions"])
        self.assertNotIn("fix_route_before_lvs_normalization", decision["recommended_actions"])

    def test_clean_route_with_substrate_conflict_overrides_generic_top_short_route_action(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["top_port_short", "substrate_power_domain_conflict"],
                "route_status": "completed_clean",
            },
            psub_geometry={
                "schema_version": "psub_substrate_geometry_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "magic_substrate_on_vdd",
                    "magic_equates_vdd_vss",
                    "psub_active_dependent_vdd_path_with_magic_conflict",
                ],
            },
        )

        self.assertIn("top_port_short", decision["blocking_reasons"])
        self.assertIn("substrate_power_domain_conflict", decision["blocking_reasons"])
        self.assertIn("audit_pcell_body_well_and_adapter_body_constraints", decision["recommended_actions"])
        self.assertNotIn("fix_route_before_lvs_normalization", decision["recommended_actions"])

    def test_extracted_device_mapping_body_collapse_blocks_training(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            extracted_device_mapping={
                "schema_version": "extracted_device_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "source_body_extracted_body_mismatch",
                    "extracted_body_collapses_to_signal",
                ],
                "body_mismatch_count": 52,
            },
        )

        self.assertIn("source_body_extracted_body_mismatch", decision["blocking_reasons"])
        self.assertIn("extracted_body_collapses_to_signal", decision["blocking_reasons"])
        self.assertIn("audit_extracted_device_body_mapping", decision["recommended_actions"])
        self.assertIn("audit_active_diff_body_extraction_semantics", decision["recommended_actions"])

    def test_extracted_device_mapping_power_body_collapse_requests_pcell_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            extracted_device_mapping={
                "schema_version": "extracted_device_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "source_body_extracted_body_mismatch",
                    "extracted_body_collapses_to_power",
                ],
                "body_mismatch_count": 30,
            },
        )

        self.assertIn("extracted_body_collapses_to_power", decision["blocking_reasons"])
        self.assertIn("audit_extracted_device_body_mapping", decision["recommended_actions"])
        self.assertIn("audit_pcell_body_well_and_adapter_body_constraints", decision["recommended_actions"])

    def test_extracted_terminal_topology_mismatch_requests_adapter_terminal_binding_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            extracted_device_mapping={
                "schema_version": "extracted_device_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["source_extracted_terminal_topology_mismatch"],
                "terminal_mismatch_count": 187,
            },
        )

        self.assertIn("source_extracted_terminal_topology_mismatch", decision["blocking_reasons"])
        self.assertIn("audit_adapter_pnr_terminal_binding", decision["recommended_actions"])

    def test_multifinger_terminal_topology_mismatch_gets_specific_blocker(self) -> None:
        decision = build_harness_decision(
            {"case_name": "nf2_probe", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "nf2_probe",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 3},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["top_port_short", "missing_extracted_ports"],
                "source_mos_count": 4,
                "extracted_mos_count": 4,
                "missing_extracted_ports": ["Y"],
            },
            extracted_device_mapping={
                "schema_version": "extracted_device_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["source_extracted_terminal_topology_mismatch"],
                "terminal_mismatch_count": 5,
                "instances": [
                    {
                        "source_instance": "MN0",
                        "source_parameters": {"nf": "2", "multi": "1"},
                        "terminal_alignment": {
                            "missing_source_terminal_nets": ["Y"],
                            "role_mismatch_counts": {"D": 2},
                        },
                    }
                ],
            },
        )

        self.assertIn("multifinger_mos_extraction_mismatch", decision["blocking_reasons"])
        self.assertIn("audit_multifinger_pcell_terminal_semantics", decision["recommended_actions"])

    def test_multi_array_without_nf_gt_one_is_not_labeled_as_multifinger(self) -> None:
        decision = build_harness_decision(
            {"case_name": "multi_array_probe", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "multi_array_probe",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 3},
                "training_sample": {"usable_for_graph_learning": False},
            },
            lvs_decomposition={
                "schema_version": "lvs_decomposition_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["top_port_short", "missing_extracted_ports"],
                "source_mos_count": 4,
                "extracted_mos_count": 4,
                "missing_extracted_ports": ["Y"],
            },
            extracted_device_mapping={
                "schema_version": "extracted_device_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": ["source_extracted_terminal_topology_mismatch"],
                "terminal_mismatch_count": 5,
                "instances": [
                    {
                        "source_instance": "MN0",
                        "source_parameters": {"nf": "1", "multi": "8"},
                        "terminal_alignment": {
                            "missing_source_terminal_nets": ["Y"],
                            "role_mismatch_counts": {"D": 2},
                        },
                    }
                ],
            },
        )

        self.assertNotIn("multifinger_mos_extraction_mismatch", decision["blocking_reasons"])
        self.assertNotIn("audit_multifinger_pcell_terminal_semantics", decision["recommended_actions"])

    def test_route_sky130_layer_mapping_issues_request_layer_semantics_audit(self) -> None:
        decision = build_harness_decision(
            {"case_name": "dfcfc2", "summary": {"max_severity": "observation"}, "findings": []},
            {
                "case_name": "dfcfc2",
                "status": {"drc_count": 0, "connectivity_lvs_match": False, "pex_capacitor_count": 51},
                "training_sample": {"usable_for_graph_learning": False},
            },
            route_sky130_layer_mapping={
                "schema_version": "route_sky130_layer_mapping_diagnosis.v1",
                "status": "fail",
                "issue_codes": [
                    "od_maps_to_diff_before_tap_semantics",
                    "abstract_pcell_layers_enter_sky130_extraction",
                ],
            },
        )

        self.assertIn("od_maps_to_diff_before_tap_semantics", decision["blocking_reasons"])
        self.assertIn("abstract_pcell_layers_enter_sky130_extraction", decision["blocking_reasons"])
        self.assertIn("audit_route_to_sky130_layer_semantics", decision["recommended_actions"])
        self.assertIn("audit_active_diff_body_extraction_semantics", decision["recommended_actions"])


if __name__ == "__main__":
    unittest.main()
