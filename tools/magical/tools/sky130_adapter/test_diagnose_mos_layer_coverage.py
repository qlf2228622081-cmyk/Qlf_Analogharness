#!/usr/bin/env python3
"""Tests for MOS active implant/well coverage diagnostics."""

from __future__ import annotations

import unittest

from diagnose_mos_layer_coverage import LayerBox, classify_instance_coverage, summarize_instance_coverage
from split_sky130_tap_from_diff import Box


class DiagnoseMosLayerCoverageTest(unittest.TestCase):
    def test_pfets_require_nwell_and_psdm_without_nsdm(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 100, 100)),
            LayerBox("poly.drawing", 66, 20, Box(40, -20, 60, 120)),
            LayerBox("nwell.drawing", 64, 20, Box(-10, -10, 110, 110)),
            LayerBox("psdm.drawing", 94, 20, Box(-10, -10, 110, 110)),
        ]

        summary = summarize_instance_coverage("M0", "sky130_fd_pr__pfet_01v8", Box(0, 0, 100, 100), records)
        status, issue_codes = classify_instance_coverage(summary)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])
        self.assertEqual(summary["active_diff_count"], 1)
        self.assertEqual(summary["active_diff"][0]["has_nwell"], True)
        self.assertEqual(summary["active_diff"][0]["has_psdm"], True)
        self.assertEqual(summary["active_diff"][0]["has_nsdm"], False)
        self.assertEqual(summary["active_diff"][0]["poly_overlap_count"], 1)
        self.assertEqual(summary["active_diff"][0]["poly_overlaps"][0]["overlap_width"], 20)

    def test_pfets_missing_nwell_are_flagged(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 100, 100)),
            LayerBox("poly.drawing", 66, 20, Box(40, -20, 60, 120)),
            LayerBox("psdm.drawing", 94, 20, Box(-10, -10, 110, 110)),
        ]

        summary = summarize_instance_coverage("M0", "sky130_fd_pr__pfet_01v8", Box(0, 0, 100, 100), records)
        status, issue_codes = classify_instance_coverage(summary)

        self.assertEqual(status, "fail")
        self.assertIn("pfet_active_missing_nwell", issue_codes)

    def test_nfets_require_nsdm_without_nwell_or_psdm(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 100, 100)),
            LayerBox("poly.drawing", 66, 20, Box(40, -20, 60, 120)),
            LayerBox("nsdm.drawing", 93, 44, Box(-10, -10, 110, 110)),
        ]

        summary = summarize_instance_coverage("M25", "sky130_fd_pr__nfet_01v8", Box(0, 0, 100, 100), records)
        status, issue_codes = classify_instance_coverage(summary)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])
        self.assertEqual(summary["active_diff"][0]["has_nsdm"], True)
        self.assertEqual(summary["active_diff"][0]["has_nwell"], False)

    def test_active_records_multiple_poly_overlaps(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 200, 100)),
            LayerBox("poly.drawing", 66, 20, Box(10, -20, 50, 120)),
            LayerBox("poly.drawing", 66, 20, Box(150, -20, 190, 120)),
            LayerBox("nwell.drawing", 64, 20, Box(-10, -10, 210, 110)),
            LayerBox("psdm.drawing", 94, 20, Box(-10, -10, 210, 110)),
        ]

        summary = summarize_instance_coverage("M0", "sky130_fd_pr__pfet_01v8", Box(0, 0, 200, 100), records)

        active = summary["active_diff"][0]
        self.assertEqual(active["poly_overlap_count"], 2)
        self.assertEqual([item["overlap_width" ] for item in active["poly_overlaps"]], [40, 40])

    def test_poly_edge_touch_is_not_counted_as_gate_overlap(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 100, 100)),
            LayerBox("poly.drawing", 66, 20, Box(40, 100, 60, 120)),
            LayerBox("nwell.drawing", 64, 20, Box(-10, -10, 110, 110)),
            LayerBox("psdm.drawing", 94, 20, Box(-10, -10, 110, 110)),
        ]

        summary = summarize_instance_coverage("M0", "sky130_fd_pr__pfet_01v8", Box(0, 0, 100, 100), records)

        self.assertEqual(summary["active_diff_count"], 0)

    def test_multifinger_access_bridge_between_middle_and_outer_segment_is_flagged(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 300, 100)),
            LayerBox("poly.drawing", 66, 20, Box(90, -20, 110, 120)),
            LayerBox("poly.drawing", 66, 20, Box(190, -20, 210, 120)),
            LayerBox("nsdm.drawing", 93, 44, Box(0, 0, 300, 100)),
            LayerBox("licon1.drawing", 66, 44, Box(20, 20, 40, 40)),
            LayerBox("licon1.drawing", 66, 44, Box(140, 20, 160, 40)),
            LayerBox("li1.drawing", 67, 20, Box(0, 20, 170, 40)),
        ]

        summary = summarize_instance_coverage("MN0", "sky130_fd_pr__nfet_01v8", Box(0, 0, 300, 100), records)
        status, issue_codes = classify_instance_coverage(summary)

        self.assertEqual(status, "fail")
        self.assertIn("multifinger_diffusion_terminal_bridge", issue_codes)
        self.assertEqual(
            summary["active_diff"][0]["terminal_bridge_components"][0]["segment_indices"],
            [0, 1],
        )

    def test_multifinger_outer_segments_can_share_access_when_middle_is_isolated(self) -> None:
        records = [
            LayerBox("diff.drawing", 65, 20, Box(0, 0, 300, 100)),
            LayerBox("poly.drawing", 66, 20, Box(90, -20, 110, 120)),
            LayerBox("poly.drawing", 66, 20, Box(190, -20, 210, 120)),
            LayerBox("nsdm.drawing", 93, 44, Box(0, 0, 300, 100)),
            LayerBox("licon1.drawing", 66, 44, Box(20, 20, 40, 40)),
            LayerBox("licon1.drawing", 66, 44, Box(260, 20, 280, 40)),
            LayerBox("licon1.drawing", 66, 44, Box(140, 60, 160, 80)),
            LayerBox("li1.drawing", 67, 20, Box(0, 20, 300, 40)),
            LayerBox("li1.drawing", 67, 20, Box(130, 60, 170, 80)),
        ]

        summary = summarize_instance_coverage("MN0", "sky130_fd_pr__nfet_01v8", Box(0, 0, 300, 100), records)
        status, issue_codes = classify_instance_coverage(summary)

        self.assertEqual(status, "pass")
        self.assertNotIn("multifinger_diffusion_terminal_bridge", issue_codes)


if __name__ == "__main__":
    unittest.main()
