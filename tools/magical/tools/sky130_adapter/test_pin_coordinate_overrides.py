#!/usr/bin/env python3
"""Tests for pin coordinate overrides from existing GDS TEXT."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from add_sky130_pin_labels_from_iopin import PinLabel, text_element
from add_sky130_pin_shapes_from_iopin import PinShape
from pin_coordinate_overrides import override_label_centers, override_shape_centers, read_text_centers


class PinCoordinateOverridesTest(unittest.TestCase):
    def test_reads_requested_text_centers_from_gds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gds = Path(tmp) / "labels.gds"
            gds.write_bytes(
                text_element(
                    PinLabel("vinn", 2, 0, 0, 10, 10, 8400, 15600, "met1.label", 68, 5)
                )
                + text_element(
                    PinLabel("vinp", 2, 0, 0, 10, 10, 11600, 15600, "met1.label", 68, 5)
                )
            )

            centers = read_text_centers(gds, {"vinn"})

        self.assertEqual(centers, {"vinn": (8400, 15600)})

    def test_overrides_only_selected_label_centers(self) -> None:
        labels = [
            PinLabel("vinn", 2, 0, 0, 10, 10, 11955, 10695, "met1.label", 68, 5),
            PinLabel("vout", 2, 0, 0, 10, 10, 8200, 1000, "met1.label", 68, 5),
        ]

        updated = override_label_centers(labels, {"vinn": (8400, 15600)})

        self.assertEqual((updated[0].center_x, updated[0].center_y), (8400, 15600))
        self.assertEqual((updated[1].center_x, updated[1].center_y), (8200, 1000))

    def test_overrides_selected_shape_to_marker_around_text_center(self) -> None:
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

        [updated] = override_shape_centers(shapes, {"vinp": (11600, 15600)}, width=200, height=200)

        self.assertEqual((updated.x1, updated.y1, updated.x2, updated.y2), (11500, 15500, 11700, 15700))


if __name__ == "__main__":
    unittest.main()
