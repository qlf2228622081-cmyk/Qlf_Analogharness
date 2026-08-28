#!/usr/bin/env python3
"""Tests for route.gds to sky130.gds local layer mapping diagnostics."""

from __future__ import annotations

import unittest

from diagnose_route_sky130_layer_mapping import (
    LayerBox,
    classify_layer_mapping,
    count_overlapping_layers,
    summarize_instance_mapping,
)
from split_sky130_tap_from_diff import Box


class DiagnoseRouteSky130LayerMappingTest(unittest.TestCase):
    def test_counts_overlapping_layers_inside_instance_box(self) -> None:
        boxes = [
            LayerBox(6, 0, "OD", Box(0, 0, 100, 100)),
            LayerBox(17, 0, "PO", Box(40, -10, 60, 110)),
            LayerBox(6, 0, "OD", Box(200, 200, 300, 300)),
        ]

        counts = count_overlapping_layers(boxes, Box(0, 0, 120, 120))

        self.assertEqual(counts["6/0 OD"], 1)
        self.assertEqual(counts["17/0 PO"], 1)
        self.assertNotIn("200", str(counts))

    def test_classifies_od_to_diff_as_semantic_risk_when_tap_split_needed(self) -> None:
        summary = {
            "route_layer_counts": {"6/0 OD": 2, "17/0 PO": 1},
            "sky130_layer_counts": {"65/20 diff.drawing": 2, "66/20 poly.drawing": 1},
        }

        issues = classify_layer_mapping(summary)

        self.assertIn("od_maps_to_diff_before_tap_semantics", issues)

    def test_summarizes_instance_mapping_for_focus_device(self) -> None:
        route_boxes = [
            LayerBox(6, 0, "OD", Box(0, 0, 100, 100)),
            LayerBox(17, 0, "PO", Box(40, -10, 60, 110)),
        ]
        sky_boxes = [
            LayerBox(65, 20, "diff.drawing", Box(0, 0, 100, 100)),
            LayerBox(66, 20, "poly.drawing", Box(40, -10, 60, 110)),
        ]
        instance = {
            "name": "M22",
            "model": "sky130_fd_pr__nfet_01v8",
            "terminals": ["net2", "vb4", "gnda", "gnda"],
            "layout_box": [0, 0, 120, 120],
        }

        summary = summarize_instance_mapping(instance, route_boxes, sky_boxes)

        self.assertEqual(summary["source_instance"], "M22")
        self.assertEqual(summary["source_terminals"], ["net2", "vb4", "gnda", "gnda"])
        self.assertEqual(summary["route_layer_counts"]["6/0 OD"], 1)
        self.assertEqual(summary["sky130_layer_counts"]["65/20 diff.drawing"], 1)
        self.assertIn("od_maps_to_diff_before_tap_semantics", summary["issue_codes"])


if __name__ == "__main__":
    unittest.main()
