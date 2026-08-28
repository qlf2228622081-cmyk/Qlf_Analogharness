#!/usr/bin/env python3
"""Tests for layout electrical semantic summaries."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from summarize_layout_electrical_semantics import summarize_semantics


class SummarizeLayoutElectricalSemanticsTest(unittest.TestCase):
    def test_flags_magic_short_without_simplified_trace_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            diff_deleted = runs / "global_delete_diff"
            baseline.mkdir(parents=True)
            diff_deleted.mkdir()
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_substrate_nets": ["vdda"],
                            },
                            {
                                "variant": "global_delete_diff",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_substrate_nets": ["vdda"],
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (baseline / "vdda_gnda_connection_trace.json").write_text(
                json.dumps({"status": "connected", "path_length": 9}), encoding="utf-8"
            )
            (baseline / "vdda_gnda_connection_trace_no_diff.json").write_text(
                json.dumps({"status": "not_connected", "path_length": 0}), encoding="utf-8"
            )
            (baseline / "Leung_DFCFC2_Pin_3_flat.spice").write_text("M1 d g s b nmos\n", encoding="utf-8")
            (diff_deleted / "vdda_gnda_connection_trace.json").write_text(
                json.dumps({"status": "not_connected", "path_length": 0}), encoding="utf-8"
            )
            (diff_deleted / "Leung_DFCFC2_Pin_3_flat.spice").write_text("C1 a b 1f\n", encoding="utf-8")

            iopin = root / "demo.ioPin"
            iopin.write_text("vdda 6 0 10 10 20\ngnda 6 0 10 10 20\nout 2 1 1 2 2\n", encoding="utf-8")

            result = summarize_semantics(ab_summary=ab_summary, trace_root=runs, iopin=iopin)

            self.assertIn("baseline_simplified_short_depends_on_diff", result["issue_codes"])
            self.assertIn("magic_short_without_simplified_gds_path", result["issue_codes"])
            self.assertIn("global_delete_diff_has_no_mos_but_magic_short", result["issue_codes"])
            self.assertEqual(result["cases"][1]["extracted_mos_count"], 0)
            self.assertEqual(result["iopin_duplicate_boxes"][0]["pins"], ["gnda", "vdda"])

    def test_accepts_legacy_vdd_vss_trace_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            case_dir = runs / "global_delete_diff"
            case_dir.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "global_delete_diff",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (case_dir / "vdd_vss_connection_trace.json").write_text(
                json.dumps({"status": "not_connected", "path_length": 0}), encoding="utf-8"
            )

            result = summarize_semantics(ab_summary=ab_summary, trace_root=runs)

            self.assertIn("magic_short_without_simplified_gds_path", result["issue_codes"])
            self.assertTrue(result["cases"][0]["simplified_trace"]["exists"])

    def test_counts_sky130_extracted_x_device_instances_as_mos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            case_dir = runs / "baseline"
            case_dir.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(json.dumps({"cases": [{"variant": "baseline"}]}), encoding="utf-8")
            (case_dir / "Leung_DFCFC2_Pin_3_flat.spice").write_text(
                "X0 d g s b sky130_fd_pr__pfet_01v8 w=1 l=1\n"
                "X1 d g s b sky130_fd_pr__nfet_01v8 w=1 l=1\n"
                "C1 d s 1f\n",
                encoding="utf-8",
            )

            result = summarize_semantics(ab_summary=ab_summary, trace_root=runs)

            self.assertEqual(result["cases"][0]["extracted_mos_count"], 2)

    def test_correlates_clean_raw_route_scan_and_pin_override_ab(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            raw_scan = root / "raw_scan.json"
            raw_scan.write_text(
                json.dumps({"instance_count": 52, "fail_count": 0, "advisory_count": 52}),
                encoding="utf-8",
            )
            pin_override = root / "pin_override_ab.json"
            pin_override.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "magic_equiv_pairs": [
                                    {"net_a": "vinn", "net_b": "vinp"},
                                    {"net_a": "vdda", "net_b": "gnda"},
                                ],
                            },
                            {
                                "variant": "pin_coord_override_vinn_vinp",
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                raw_route_terminal_scan=raw_scan,
                pin_override_ab_summary=pin_override,
            )

            self.assertIn("raw_route_terminal_scan_clean_but_magic_vdd_vss_equiv", result["issue_codes"])
            self.assertIn("pin_coord_override_resolves_signal_equiv_only", result["issue_codes"])
            self.assertEqual(result["raw_route_terminal_scan"]["fail_count"], 0)
            self.assertTrue(result["pin_override_ab"]["resolved_signal_equiv"])
            self.assertTrue(result["pin_override_ab"]["vdd_vss_equiv_persists"])

    def test_correlates_clean_power_pin_geometry_with_magic_equiv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            power_pin_geometry = root / "power_pin_geometry.json"
            power_pin_geometry.write_text(
                json.dumps({"status": "pass", "issue_codes": ["power_pin_geometry_clean"]}),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                power_pin_geometry=power_pin_geometry,
            )

            self.assertIn("power_pin_geometry_clean_but_magic_vdd_vss_equiv", result["issue_codes"])
            self.assertEqual(result["power_pin_geometry"]["status"], "pass")

    def test_correlates_local_bridge_ab_when_short_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            local_bridge_ab = root / "local_bridge_ab.json"
            local_bridge_ab.write_text(
                json.dumps(
                    {
                        "cases": [
                            {"variant": "baseline", "ext_has_vdd_vss_equiv": True, "unknown_layer_import_error": False},
                            {"variant": "delete_bridge_li1", "ext_has_vdd_vss_equiv": True, "unknown_layer_import_error": False},
                            {"variant": "delete_bridge_licon1", "ext_has_vdd_vss_equiv": True, "unknown_layer_import_error": False},
                            {"variant": "delete_bridge_diff", "ext_has_vdd_vss_equiv": True, "unknown_layer_import_error": False},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                local_bridge_ab_summary=local_bridge_ab,
            )

            self.assertIn("local_active_bridge_mask_does_not_resolve_vdd_vss_equiv", result["issue_codes"])
            self.assertTrue(result["local_bridge_ab"]["vdd_vss_equiv_persists_in_clean_variants"])

    def test_correlates_ext_naming_probe_when_label_only_reveals_equiv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            ext_naming = root / "ext_naming.json"
            ext_naming.write_text(
                json.dumps(
                    {
                        "status": "fail",
                        "issue_codes": ["label_only_reveals_anonymous_vdd_vss_equiv"],
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                ext_naming_probe=ext_naming,
            )

            self.assertIn("label_only_reveals_anonymous_vdd_vss_equiv", result["issue_codes"])
            self.assertEqual(result["ext_naming_probe"]["issue_codes"], ["label_only_reveals_anonymous_vdd_vss_equiv"])

    def test_correlates_ext_domain_membership_when_substrate_touches_non_body_terminals(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            domain_membership = root / "domain_membership.json"
            domain_membership.write_text(
                json.dumps(
                    {
                        "status": "fail",
                        "domain_net": "w_n115_n75#",
                        "device_count": 52,
                        "devices_touching_domain": 52,
                        "terminal_role_counts": {"S": 52, "G": 10, "B": 30, "D": 30},
                        "issue_codes": [
                            "substrate_domain_touches_non_body_terminals",
                            "substrate_domain_touches_gate_terminals",
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                ext_domain_membership=domain_membership,
            )

            self.assertIn("substrate_domain_touches_non_body_terminals", result["issue_codes"])
            self.assertIn("substrate_domain_touches_gate_terminals", result["issue_codes"])
            self.assertEqual(result["ext_domain_membership"]["domain_net"], "w_n115_n75#")
            self.assertEqual(result["ext_domain_membership"]["terminal_role_counts"]["G"], 10)
            self.assertTrue(
                any("not only body terminals" in note for note in result["interpretation"])
            )

    def test_correlates_ext_domain_offenders_to_source_instances(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "log_has_vdd_vss_short": True,
                                "ext_has_vdd_vss_equiv": True,
                                "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            offenders = root / "domain_offenders.json"
            offenders.write_text(
                json.dumps(
                    {
                        "status": "fail",
                        "domain_net": "w_n115_n75#",
                        "issue_codes": [
                            "domain_offenders_mapped_to_source_instances",
                            "domain_gate_touch_mapped_to_source_instances",
                        ],
                        "mapped_touching_device_count": 33,
                        "unmapped_touching_device_count": 19,
                        "top_source_instance_offenders": [
                            {
                                "source_instance": "M8_nf1_0",
                                "source_terminals": ["dm_2", "vinn", "net31", "net31"],
                                "terminal_role_counts": {"S": 4, "G": 2, "B": 3, "D": 3},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                ext_domain_offenders=offenders,
            )

            self.assertIn("domain_offenders_mapped_to_source_instances", result["issue_codes"])
            self.assertIn("domain_gate_touch_mapped_to_source_instances", result["issue_codes"])
            self.assertEqual(result["ext_domain_offenders"]["top_source_instance_offenders"][0]["source_instance"], "M8_nf1_0")
            self.assertTrue(
                any("source MOS instances" in note for note in result["interpretation"])
            )

    def test_records_magical_signal_path_pins_as_observation_not_blocking_issue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(json.dumps({"cases": [{"variant": "baseline"}]}), encoding="utf-8")
            signal_paths = root / "signal_paths.json"
            signal_paths.write_text(
                json.dumps(
                    {
                        "status": "warn",
                        "issue_codes": [
                            "signal_path_contains_multiple_source_nets",
                            "focused_instance_signal_path_contains_multiple_source_nets",
                        ],
                        "mixed_signal_path_count": 16,
                        "focus_instances": ["M8_nf1_0", "M9_nf1_0"],
                        "mixed_signal_paths": [
                            {
                                "path_id": 32,
                                "source_nets": ["dm_2", "gnda", "net31", "vdda"],
                                "focused_instances": ["M8_nf1_0"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                magical_signal_path_pins=signal_paths,
            )

            self.assertEqual(result["status"], "pass")
            self.assertEqual(result["issue_codes"], [])
            self.assertIn("magical_signal_path_mixes_source_nets", result["observations"])
            self.assertIn("magical_signal_path_focuses_domain_offenders", result["observations"])
            self.assertEqual(result["magical_signal_path_pins"]["mixed_signal_path_count"], 16)
            self.assertEqual(result["magical_signal_path_pins"]["focus_instances"], ["M8_nf1_0", "M9_nf1_0"])

    def test_records_active_dependent_tap_overreach_as_observation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(json.dumps({"cases": [{"variant": "baseline"}]}), encoding="utf-8")
            tap_body = root / "tap_body.json"
            tap_body.write_text(
                json.dumps(
                    {
                        "status": "pass",
                        "issue_codes": [],
                        "observation_codes": ["active_dependent_tap_overreach"],
                        "active_dependent_tap_overreach": [
                            {
                                "source_instance": "M8_nf1_0",
                                "expected_body_net": "net31",
                                "extra_full_only_pin_purpose_nets": ["gnda", "vdda", "vinn"],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                tap_body_connections=tap_body,
            )

            self.assertEqual(result["status"], "pass")
            self.assertIn("tap_body_active_dependent_overreach", result["observations"])
            self.assertEqual(result["tap_body_connections"]["active_dependent_tap_overreach_count"], 1)
            self.assertEqual(
                result["tap_body_connections"]["active_dependent_tap_overreach"][0]["source_instance"],
                "M8_nf1_0",
            )

    def test_records_tap_overreach_paths_as_observation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            baseline.mkdir(parents=True)
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(json.dumps({"cases": [{"variant": "baseline"}]}), encoding="utf-8")
            path_report = root / "tap_paths.json"
            path_report.write_text(
                json.dumps(
                    {
                        "status": "warn",
                        "issue_codes": ["tap_overreach_paths_diff_dependent"],
                        "diff_dependent_path_count": 16,
                    }
                ),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                tap_overreach_paths=path_report,
            )

            self.assertEqual(result["status"], "pass")
            self.assertIn("tap_overreach_paths_diff_dependent", result["observations"])
            self.assertEqual(result["tap_overreach_paths"]["diff_dependent_path_count"], 16)

    def test_correlates_focused_magic_ab_when_local_mask_reduces_offenders_but_short_persists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runs = root / "runs"
            baseline = runs / "baseline"
            masked = runs / "delete_m8_m9_diff"
            baseline.mkdir(parents=True)
            masked.mkdir()
            ab_summary = runs / "ab_summary.json"
            ab_summary.write_text(json.dumps({"cases": [{"variant": "baseline"}]}), encoding="utf-8")
            focused_ab = runs / "focused_ab_summary.json"
            focused_ab.write_text(
                json.dumps(
                    {
                        "cases": [
                            {
                                "variant": "baseline",
                                "ext_has_vdd_vss_equiv": True,
                                "unknown_layer_import_error": False,
                            },
                            {
                                "variant": "delete_m8_m9_diff",
                                "ext_has_vdd_vss_equiv": True,
                                "unknown_layer_import_error": False,
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (baseline / "domain_membership.json").write_text(
                json.dumps({"devices_touching_domain": 52, "terminal_role_counts": {"S": 52, "G": 4}}),
                encoding="utf-8",
            )
            (masked / "domain_membership.json").write_text(
                json.dumps({"devices_touching_domain": 41, "terminal_role_counts": {"S": 41, "G": 4}}),
                encoding="utf-8",
            )
            (baseline / "domain_offenders_full.json").write_text(
                json.dumps(
                    {
                        "top_source_instance_offenders": [
                            {"source_instance": "M8_nf1_0"},
                            {"source_instance": "M8_nf1_1"},
                            {"source_instance": "M9_nf1_0"},
                            {"source_instance": "M9_nf1_1"},
                            {"source_instance": "M4_nf1_0"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (masked / "domain_offenders_full.json").write_text(
                json.dumps({"top_source_instance_offenders": [{"source_instance": "M4_nf1_0"}]}),
                encoding="utf-8",
            )

            result = summarize_semantics(
                ab_summary=ab_summary,
                trace_root=runs,
                focused_magic_ab_summary=focused_ab,
            )

            self.assertIn(
                "focused_device_region_mask_reduces_domain_offenders_but_short_persists",
                result["issue_codes"],
            )
            self.assertEqual(result["focused_magic_ab"]["baseline_touching_device_count"], 52)
            self.assertEqual(result["focused_magic_ab"]["max_touching_device_reduction"], 11)
            self.assertEqual(
                result["focused_magic_ab"]["variants"][0]["removed_source_instances"],
                ["M8_nf1_0", "M8_nf1_1", "M9_nf1_0", "M9_nf1_1"],
            )


if __name__ == "__main__":
    unittest.main()
