#!/usr/bin/env python3
"""Tests for GDS pin-shape inspection helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from inspect_gds_pin_shapes import read_iopin


class InspectGdsPinShapesTest(unittest.TestCase):
    def test_reads_all_iopin_names_including_met2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            iopin = Path(tmp) / "case.ioPin"
            iopin.write_text(
                "vdda 6 -700 22775 20700 24575\n"
                "vinn 2 11950 10650 11960 10740\n"
                "net050 3 5840 18150 11560 18250\n",
                encoding="utf-8",
            )

            pins = read_iopin(iopin)

        self.assertEqual(sorted(pins), ["net050", "vdda", "vinn"])
        self.assertEqual(pins["vdda"].sky130_name, "met5")
        self.assertEqual((pins["vinn"].pin_layer, pins["vinn"].pin_datatype), (68, 16))
        self.assertEqual(pins["net050"].sky130_name, "met2")
        self.assertEqual((pins["net050"].pin_layer, pins["net050"].pin_datatype), (69, 16))


if __name__ == "__main__":
    unittest.main()
