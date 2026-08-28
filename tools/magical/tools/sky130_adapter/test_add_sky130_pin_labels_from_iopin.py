#!/usr/bin/env python3
"""Tests for Sky130 pin-label postprocessing helpers."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from add_sky130_pin_labels_from_iopin import PinLabel, apply_coordinate_overrides, exclude_pin_names, read_iopin, text_element


class AddSky130PinLabelsFromIopinTest(unittest.TestCase):
    def test_reads_magical_layer_3_as_sky130_met2_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iopin = Path(tmp) / "case.ioPin"
            iopin.write_text("net050 3 9150 11150 9250 22050\n", encoding="utf-8")

            [label] = read_iopin(iopin)

        self.assertEqual(label.name, "net050")
        self.assertEqual(label.iopin_layer, 3)
        self.assertEqual(label.sky130_name, "met2.label")
        self.assertEqual((label.gds_layer, label.texttype), (69, 5))
        self.assertEqual((label.center_x, label.center_y), (9200, 16600))

    def test_excludes_named_pin_labels_for_ablation(self) -> None:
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
            labels = read_iopin(iopin)

        filtered = exclude_pin_names(labels, ["vout"])

        self.assertEqual([label.name for label in filtered], ["gnda", "vdda"])

    def test_applies_coordinate_overrides_from_gds_text_for_selected_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            route_gds = Path(tmp) / "route.gds"
            route_gds.write_bytes(text_element(PinLabel("vinn", 2, 0, 0, 10, 10, 8400, 15600, "met1.label", 68, 5)))
            labels = [PinLabel("vinn", 2, 0, 0, 10, 10, 11955, 10695, "met1.label", 68, 5)]

            updated, centers = apply_coordinate_overrides(labels, route_gds, ["vinn"])

        self.assertEqual(centers, {"vinn": (8400, 15600)})
        self.assertEqual((updated[0].center_x, updated[0].center_y), (8400, 15600))


if __name__ == "__main__":
    unittest.main()
