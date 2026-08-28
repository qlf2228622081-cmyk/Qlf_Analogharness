#!/usr/bin/env python3
"""Tests for Sky130 pin-shape postprocessing helpers."""

from __future__ import annotations

import unittest

from pathlib import Path
import tempfile

from add_sky130_pin_labels_from_iopin import PinLabel, text_element
from add_sky130_pin_shapes_from_iopin import PinShape, apply_coordinate_overrides, exclude_pin_names, read_iopin, shrink_shapes_to_center_markers


class AddSky130PinShapesFromIopinTest(unittest.TestCase):
    def test_shrinks_large_iopin_box_to_center_marker(self) -> None:
        shape = PinShape(
            name="gnda",
            iopin_layer=6,
            x1=-1100,
            y1=-3500,
            x2=37500,
            y2=-1700,
            pin_name="met5.pin",
            pin_layer=72,
            pin_datatype=16,
            label_name="met5.label",
            label_layer=72,
            label_datatype=5,
            drawing_name="met5.drawing",
            drawing_layer=72,
            drawing_datatype=20,
        )

        [shrunk] = shrink_shapes_to_center_markers([shape], width=200, height=200)

        self.assertEqual(shrunk.name, "gnda")
        self.assertEqual((shrunk.x1, shrunk.y1, shrunk.x2, shrunk.y2), (18100, -2700, 18300, -2500))
        self.assertEqual(shrunk.pin_layer, 72)
        self.assertEqual(shrunk.pin_datatype, 16)

    def test_reads_magical_layer_3_as_sky130_met2_pin_shape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iopin = Path(tmp) / "case.ioPin"
            iopin.write_text("net050 3 9150 11150 9250 22050\n", encoding="utf-8")

            [shape] = read_iopin(iopin)

        self.assertEqual(shape.name, "net050")
        self.assertEqual(shape.iopin_layer, 3)
        self.assertEqual(shape.pin_name, "met2.pin")
        self.assertEqual((shape.pin_layer, shape.pin_datatype), (69, 16))
        self.assertEqual(shape.label_name, "met2.label")
        self.assertEqual((shape.label_layer, shape.label_datatype), (69, 5))
        self.assertEqual(shape.drawing_name, "met2.drawing")
        self.assertEqual((shape.drawing_layer, shape.drawing_datatype), (69, 20))

    def test_excludes_named_pin_shapes_for_ablation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iopin = Path(tmp) / "case.ioPin"
            iopin.write_text(
                "\n".join(
                    [
                        "vout 2 1500 200 1700 400",
                        "gnda 6 1700 -800 1900 -600",
                        "vdda 6 1700 3300 1900 3500",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            shapes = read_iopin(iopin)

        filtered = exclude_pin_names(shapes, ["vout"])

        self.assertEqual([shape.name for shape in filtered], ["gnda", "vdda"])

    def test_applies_coordinate_overrides_from_gds_text_for_selected_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            route_gds = Path(tmp) / "route.gds"
            route_gds.write_bytes(text_element(PinLabel("vinp", 2, 0, 0, 10, 10, 11600, 15600, "met1.label", 68, 5)))
            shapes = [
                PinShape(
                    "vinp",
                    2,
                    11855,
                    10595,
                    12055,
                    10795,
                    "met1.pin",
                    68,
                    16,
                    "met1.label",
                    68,
                    5,
                    "met1.drawing",
                    68,
                    20,
                )
            ]

            updated, centers = apply_coordinate_overrides(shapes, route_gds, ["vinp"], width=200, height=200)

        self.assertEqual(centers, {"vinp": (11600, 15600)})
        self.assertEqual((updated[0].x1, updated[0].y1, updated[0].x2, updated[0].y2), (11500, 15500, 11700, 15700))


if __name__ == "__main__":
    unittest.main()
