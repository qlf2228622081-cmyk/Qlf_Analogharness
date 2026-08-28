#!/usr/bin/env python3
"""Tests for power/ground pin geometry diagnostics."""

from __future__ import annotations

import unittest

from diagnose_power_pin_geometry import analyze_pin_pair
from inspect_gds_pin_shapes import BoundaryElement, Box, Inspection, PinInfo, TextElement


def pin(name: str, y1: int, y2: int) -> PinInfo:
    return PinInfo(
        name=name,
        iopin_layer=6,
        box=Box(0, y1, 100, y2),
        sky130_name="met5",
        drawing_layer=72,
        drawing_datatype=20,
        label_layer=72,
        label_datatype=5,
        pin_layer=72,
        pin_datatype=16,
    )


class DiagnosePowerPinGeometryTest(unittest.TestCase):
    def test_clean_separated_power_ground_pins_pass(self) -> None:
        pins = {"vdda": pin("vdda", 100, 200), "gnda": pin("gnda", -200, -100)}
        inspection = Inspection(
            text_elements=[
                TextElement("vdda", 72, 5, (50, 150)),
                TextElement("gnda", 72, 5, (50, -150)),
            ],
            boundaries=[
                BoundaryElement(72, 16, Box(40, 140, 60, 160)),
                BoundaryElement(72, 16, Box(40, -160, 60, -140)),
                BoundaryElement(72, 20, Box(0, 100, 100, 200)),
                BoundaryElement(72, 20, Box(0, -200, 100, -100)),
            ],
        )

        report = analyze_pin_pair(pins, inspection, "vdda", "gnda")

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["issue_codes"], ["power_pin_geometry_clean"])
        self.assertFalse(report["pair"]["iopin_boxes_overlap"])
        self.assertFalse(report["pair"]["pin_boundary_overlap"])
        self.assertFalse(report["pair"]["drawing_geometry_overlap"])

    def test_flags_shared_drawing_and_pin_geometry(self) -> None:
        pins = {"vdda": pin("vdda", 0, 100), "gnda": pin("gnda", 0, 100)}
        inspection = Inspection(
            text_elements=[
                TextElement("vdda", 72, 5, (50, 50)),
                TextElement("gnda", 72, 5, (50, 50)),
            ],
            boundaries=[
                BoundaryElement(72, 16, Box(40, 40, 60, 60)),
                BoundaryElement(72, 20, Box(0, 0, 100, 100)),
            ],
        )

        report = analyze_pin_pair(pins, inspection, "vdda", "gnda")

        self.assertEqual(report["status"], "fail")
        self.assertIn("power_iopin_boxes_overlap", report["issue_codes"])
        self.assertIn("power_labels_share_coordinate", report["issue_codes"])
        self.assertIn("power_pin_boundaries_overlap", report["issue_codes"])
        self.assertIn("power_drawing_geometry_overlap", report["issue_codes"])


if __name__ == "__main__":
    unittest.main()
