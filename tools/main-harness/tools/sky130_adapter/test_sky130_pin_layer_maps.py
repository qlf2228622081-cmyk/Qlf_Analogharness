#!/usr/bin/env python3
"""Tests for MAGICAL ioPin layer to Sky130 pin-purpose mapping."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import inspect_gds_pin_shapes


class Sky130DiagnosticPinLayerMapTest(unittest.TestCase):
    def test_iopin_layer_three_maps_to_met2_purposes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iopin = Path(tmp) / "cell.ioPin"
            iopin.write_text("Y 3 100 200 300 400\n", encoding="utf-8")

            inspected = inspect_gds_pin_shapes.read_iopin(iopin)

            self.assertEqual(inspected["Y"].sky130_name, "met2")
            self.assertEqual(inspected["Y"].drawing_layer, 69)
            self.assertEqual(inspected["Y"].label_datatype, 5)
            self.assertEqual(inspected["Y"].pin_datatype, 16)

    def test_all_magical_routing_iopin_layers_have_diagnostic_mappings(self) -> None:
        for layer in range(1, 7):
            with self.subTest(layer=layer):
                self.assertIn(layer, inspect_gds_pin_shapes.PIN_PURPOSE_MAP)


if __name__ == "__main__":
    unittest.main()
