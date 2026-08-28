#!/usr/bin/env python3
"""Production tests for ioPin label and pin-shape mappings."""

from __future__ import annotations

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import add_sky130_pin_labels_from_iopin as labels
import add_sky130_pin_shapes_from_iopin as shapes


class Sky130ProductionPinLayerMapTest(unittest.TestCase):
    def test_all_magical_routing_layers_have_consistent_label_and_shape_maps(self) -> None:
        for iopin_layer in range(1, 7):
            with self.subTest(iopin_layer=iopin_layer):
                label_name, label_layer, label_datatype = labels.PIN_LABEL_MAP[iopin_layer]
                (
                    _pin_name,
                    _pin_layer,
                    _pin_datatype,
                    shape_label_name,
                    shape_label_layer,
                    shape_label_datatype,
                    _drawing_name,
                    _drawing_layer,
                    _drawing_datatype,
                ) = shapes.PIN_SHAPE_MAP[iopin_layer]
                self.assertEqual(
                    (label_name, label_layer, label_datatype),
                    (shape_label_name, shape_label_layer, shape_label_datatype),
                )

    def test_layer_three_is_met2_label_and_pin(self) -> None:
        self.assertEqual(labels.PIN_LABEL_MAP[3], ("met2.label", 69, 5))
        self.assertEqual(shapes.PIN_SHAPE_MAP[3][:3], ("met2.pin", 69, 16))


if __name__ == "__main__":
    unittest.main()
