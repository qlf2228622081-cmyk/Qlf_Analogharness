#!/usr/bin/env python3
"""Tests for psub/substrate geometry diagnostics."""

from __future__ import annotations

import unittest

from diagnose_gds_connectivity import Box, Element, build_connectivity
from diagnose_psub_substrate_geometry import classify_psub_geometry, summarize_psub_geometry


class DiagnosePsubSubstrateGeometryTest(unittest.TestCase):
    def test_classifies_psub_route_vss_but_geometry_connected_to_vdd(self) -> None:
        summary = {
            "psub_route_net": "gnda",
            "psub_connected_to_vss_pin": False,
            "psub_connected_to_vdd_pin": True,
            "psub_connected_to_vss_pin_no_diff": False,
            "psub_connected_to_vdd_pin_no_diff": True,
            "magic_substrate_nets": ["vdda"],
            "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
        }

        result = classify_psub_geometry(summary, vdd="vdda", vss="gnda")

        self.assertEqual(result["status"], "fail")
        self.assertIn("psub_geometry_vdd_path_with_magic_conflict", result["issue_codes"])
        self.assertIn("magic_substrate_on_vdd", result["issue_codes"])
        self.assertIn("magic_equates_vdd_vss", result["issue_codes"])

    def test_classifies_active_dependent_path_separately_from_metal_tap_short(self) -> None:
        summary = {
            "psub_route_net": "gnda",
            "psub_connected_to_vss_pin": True,
            "psub_connected_to_vdd_pin": True,
            "psub_connected_to_vss_pin_no_diff": True,
            "psub_connected_to_vdd_pin_no_diff": False,
            "magic_substrate_nets": ["vdda"],
            "magic_equiv_pairs": [{"net_a": "vdda", "net_b": "gnda"}],
        }

        result = classify_psub_geometry(summary, vdd="vdda", vss="gnda")

        self.assertEqual(result["status"], "fail")
        self.assertIn("psub_active_dependent_vdd_path_with_magic_conflict", result["issue_codes"])
        self.assertNotIn("psub_geometry_vdd_path_with_magic_conflict", result["issue_codes"])

    def test_classifies_magic_substrate_on_signal_top_port(self) -> None:
        summary = {
            "psub_route_net": "gnda",
            "psub_connected_to_vss_pin": True,
            "psub_connected_to_vdd_pin": True,
            "psub_connected_to_vss_pin_no_diff": True,
            "psub_connected_to_vdd_pin_no_diff": False,
            "psub_component_pin_overlaps": ["gnda", "vdda", "vout"],
            "psub_component_pin_overlaps_no_diff": ["gnda"],
            "magic_substrate_nets": ["vout"],
            "magic_equiv_pairs": [
                {"net_a": "vout", "net_b": "vdda"},
                {"net_a": "vout", "net_b": "gnda"},
            ],
        }

        result = classify_psub_geometry(summary, vdd="vdda", vss="gnda")

        self.assertEqual(result["status"], "fail")
        self.assertIn("magic_substrate_on_signal", result["issue_codes"])
        self.assertIn("magic_equates_signal_to_power", result["issue_codes"])
        self.assertIn("psub_active_dependent_signal_path_with_magic_conflict", result["issue_codes"])

    def test_does_not_fail_when_simplified_geometry_overconnects_but_magic_substrate_is_vss(self) -> None:
        summary = {
            "psub_route_net": "VGND",
            "psub_connected_to_vss_pin": True,
            "psub_connected_to_vdd_pin": True,
            "magic_substrate_nets": ["VGND"],
            "magic_equiv_pairs": [],
        }

        result = classify_psub_geometry(summary, vdd="VPWR", vss="VGND")

        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["issue_codes"], [])

    def test_summarizes_psub_component_pin_connectivity(self) -> None:
        elements = [
            Element(0, 72, 20, "met5.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 72, 16, "met5.pin", Box(0, 0, 100, 100), "pin"),
            Element(2, 72, 16, "met5.pin", Box(1000, 0, 1100, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        psub_evidence = [{"net": "gnda", "pin_index": 10, "db_layer": 6, "shape": [0, 0, 100, 100]}]
        pins = {
            "gnda": (6, Box(1000, 0, 1100, 100)),
            "vdda": (6, Box(0, 0, 100, 100)),
        }

        summary = summarize_psub_geometry(elements, uf, psub_evidence, pins, vdd="vdda", vss="gnda")

        self.assertEqual(summary["psub_route_net"], "gnda")
        self.assertFalse(summary["psub_connected_to_vss_pin"])
        self.assertTrue(summary["psub_connected_to_vdd_pin"])
        self.assertEqual(summary["psub_component_pin_overlaps"], ["vdda"])

    def test_summarizes_no_diff_connectivity_independently(self) -> None:
        elements = [
            Element(0, 72, 20, "met5.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 72, 16, "met5.pin", Box(0, 0, 100, 100), "pin"),
            Element(2, 71, 44, "via4.drawing", Box(0, 0, 100, 100), "contact"),
            Element(3, 71, 20, "met4.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(4, 70, 44, "via3.drawing", Box(0, 0, 100, 100), "contact"),
            Element(5, 70, 20, "met3.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(6, 69, 44, "via2.drawing", Box(0, 0, 100, 100), "contact"),
            Element(7, 69, 20, "met2.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(8, 68, 44, "via.drawing", Box(0, 0, 100, 100), "contact"),
            Element(9, 68, 20, "met1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(10, 67, 44, "mcon.drawing", Box(0, 0, 100, 100), "contact"),
            Element(11, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(12, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(13, 65, 20, "diff.drawing", Box(0, 0, 1000, 100), "drawing"),
            Element(14, 66, 44, "licon1.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(15, 67, 20, "li1.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(16, 67, 44, "mcon.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(17, 68, 20, "met1.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(18, 68, 44, "via.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(19, 69, 20, "met2.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(20, 69, 44, "via2.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(21, 70, 20, "met3.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(22, 70, 44, "via3.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(23, 71, 20, "met4.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(24, 71, 44, "via4.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(25, 72, 20, "met5.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(26, 72, 16, "met5.pin", Box(900, 0, 1000, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        psub_evidence = [{"net": "gnda", "pin_index": 10, "db_layer": 6, "shape": [0, 0, 100, 100]}]
        pins = {
            "vdda": (6, Box(0, 0, 100, 100)),
            "gnda": (6, Box(900, 0, 1000, 100)),
        }

        summary = summarize_psub_geometry(elements, uf, psub_evidence, pins, vdd="vdda", vss="gnda")

        self.assertTrue(summary["psub_connected_to_vss_pin"])
        self.assertFalse(summary["psub_connected_to_vss_pin_no_diff"])
        self.assertTrue(summary["psub_active_dependent_vss_path"])

    def test_reports_active_dependent_path_from_psub_to_vdd(self) -> None:
        elements = [
            Element(0, 72, 20, "met5.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 72, 16, "met5.pin", Box(0, 0, 100, 100), "pin"),
            Element(2, 71, 44, "via4.drawing", Box(0, 0, 100, 100), "contact"),
            Element(3, 71, 20, "met4.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(4, 70, 44, "via3.drawing", Box(0, 0, 100, 100), "contact"),
            Element(5, 70, 20, "met3.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(6, 69, 44, "via2.drawing", Box(0, 0, 100, 100), "contact"),
            Element(7, 69, 20, "met2.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(8, 68, 44, "via.drawing", Box(0, 0, 100, 100), "contact"),
            Element(9, 68, 20, "met1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(10, 67, 44, "mcon.drawing", Box(0, 0, 100, 100), "contact"),
            Element(11, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(12, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(13, 65, 20, "diff.drawing", Box(0, 0, 1000, 100), "drawing"),
            Element(14, 66, 44, "licon1.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(15, 67, 20, "li1.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(16, 67, 44, "mcon.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(17, 68, 20, "met1.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(18, 68, 44, "via.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(19, 69, 20, "met2.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(20, 69, 44, "via2.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(21, 70, 20, "met3.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(22, 70, 44, "via3.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(23, 71, 20, "met4.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(24, 71, 44, "via4.drawing", Box(900, 0, 1000, 100), "contact"),
            Element(25, 72, 20, "met5.drawing", Box(900, 0, 1000, 100), "drawing"),
            Element(26, 72, 16, "met5.pin", Box(900, 0, 1000, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        psub_evidence = [{"net": "gnda", "pin_index": 10, "db_layer": 6, "shape": [0, 0, 100, 100]}]
        pins = {
            "gnda": (6, Box(0, 0, 100, 100)),
            "vdda": (6, Box(900, 0, 1000, 100)),
        }

        summary = summarize_psub_geometry(elements, uf, psub_evidence, pins, vdd="vdda", vss="gnda")

        self.assertTrue(summary["psub_active_dependent_vdd_path"])
        self.assertGreater(summary["psub_to_vdd_path_length"], 0)
        self.assertEqual(summary["psub_to_vdd_path_no_diff_length"], 0)
        self.assertIn("diff.drawing", [step["name"] for step in summary["psub_to_vdd_path"]])

    def test_active_dependent_path_can_be_annotated_with_source_instances(self) -> None:
        elements = [
            Element(0, 72, 20, "met5.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 72, 16, "met5.pin", Box(0, 0, 100, 100), "pin"),
            Element(2, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(3, 65, 20, "diff.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(4, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(5, 67, 44, "mcon.drawing", Box(0, 0, 100, 100), "contact"),
            Element(6, 68, 20, "met1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(7, 68, 44, "via.drawing", Box(0, 0, 100, 100), "contact"),
            Element(8, 69, 20, "met2.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(9, 69, 44, "via2.drawing", Box(0, 0, 100, 100), "contact"),
            Element(10, 70, 20, "met3.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(11, 70, 44, "via3.drawing", Box(0, 0, 100, 100), "contact"),
            Element(12, 71, 20, "met4.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(13, 71, 44, "via4.drawing", Box(0, 0, 100, 100), "contact"),
            Element(14, 72, 20, "met5.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(15, 72, 16, "met5.pin", Box(0, 0, 100, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        psub_evidence = [{"net": "gnda", "pin_index": 10, "db_layer": 6, "shape": [0, 0, 100, 100]}]
        pins = {
            "gnda": (6, Box(0, 0, 100, 100)),
            "vdda": (6, Box(0, 0, 100, 100)),
        }
        instances = [
            {
                "source_instance": "M22",
                "source_model": "sky130_fd_pr__nfet_01v8",
                "source_terminals": ["net2", "vb4", "gnda", "gnda"],
                "expected_body_net": "gnda",
                "layout_box": [0, 0, 100, 100],
                "extracted_body_nets": ["vdda"],
            }
        ]

        summary = summarize_psub_geometry(
            elements,
            uf,
            psub_evidence,
            pins,
            vdd="vdda",
            vss="gnda",
            device_mapping_instances=instances,
        )

        annotated_steps = [
            step for step in summary["psub_to_vdd_path"] if step.get("overlapping_instances")
        ]
        self.assertTrue(annotated_steps)
        self.assertEqual(annotated_steps[0]["overlapping_instances"][0]["source_instance"], "M22")


if __name__ == "__main__":
    unittest.main()
