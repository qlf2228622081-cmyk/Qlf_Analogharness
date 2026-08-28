#!/usr/bin/env python3
"""Tests for regional GDS layer masking."""

from __future__ import annotations

import unittest

from mask_gds_layers_in_region import mask_gds_layers_in_region
from split_sky130_tap_from_diff import Box, boundary_element, parse_boundary_records


class MaskGdsLayersInRegionTest(unittest.TestCase):
    def test_masks_only_selected_layer_inside_region(self) -> None:
        inside_diff = Box(0, 0, 100, 100)
        outside_diff = Box(1000, 0, 1100, 100)
        inside_poly = Box(0, 0, 100, 100)
        data = b"".join(
            [
                boundary_element(65, 20, inside_diff),
                boundary_element(65, 20, outside_diff),
                boundary_element(66, 20, inside_poly),
            ]
        )

        output, report = mask_gds_layers_in_region(
            data,
            region=Box(-50, -50, 150, 150),
            target_layers={(65, 20)},
            replacement=(255, 255),
        )

        records = parse_boundary_records(output)
        self.assertEqual(report["masked_count"], 1)
        self.assertEqual(
            [(record.layer, record.datatype, record.bbox) for record in records],
            [
                (255, 255, inside_diff),
                (65, 20, outside_diff),
                (66, 20, inside_poly),
            ],
        )

    def test_deletes_only_selected_layer_inside_region(self) -> None:
        inside_diff = Box(0, 0, 100, 100)
        outside_diff = Box(1000, 0, 1100, 100)
        inside_poly = Box(0, 0, 100, 100)
        data = b"".join(
            [
                boundary_element(65, 20, inside_diff),
                boundary_element(65, 20, outside_diff),
                boundary_element(66, 20, inside_poly),
            ]
        )

        output, report = mask_gds_layers_in_region(
            data,
            region=Box(-50, -50, 150, 150),
            target_layers={(65, 20)},
            replacement=(255, 255),
            delete=True,
        )

        records = parse_boundary_records(output)
        self.assertEqual(report["masked_count"], 1)
        self.assertEqual(report["mode"], "delete")
        self.assertEqual(
            [(record.layer, record.datatype, record.bbox) for record in records],
            [
                (65, 20, outside_diff),
                (66, 20, inside_poly),
            ],
        )


if __name__ == "__main__":
    unittest.main()
