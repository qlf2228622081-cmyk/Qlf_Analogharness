#!/usr/bin/env python3
"""Tests for splitting Sky130 tap-like diffusion from active diffusion."""

from __future__ import annotations

import unittest

from split_sky130_tap_from_diff import (
    Box,
    DIFF_DATATYPE,
    DIFF_LAYER,
    POLY_DATATYPE,
    POLY_LAYER,
    TAP_DATATYPE,
    boundary_element,
    parse_boundary_records,
    split_tap_from_diff,
    tap_like_diff_records,
)


class SplitSky130TapFromDiffTest(unittest.TestCase):
    def test_classifies_only_diff_not_crossed_by_poly_as_tap_like(self) -> None:
        active_diff = Box(0, 0, 100, 100)
        tap_diff = Box(200, 0, 300, 100)
        poly = Box(40, -20, 60, 120)
        records = parse_boundary_records(
            b"".join(
                [
                    boundary_element(DIFF_LAYER, DIFF_DATATYPE, active_diff),
                    boundary_element(DIFF_LAYER, DIFF_DATATYPE, tap_diff),
                    boundary_element(POLY_LAYER, POLY_DATATYPE, poly),
                ]
            )
        )

        candidates = tap_like_diff_records(records)

        self.assertEqual([candidate.bbox for candidate in candidates], [tap_diff])

    def test_rewrites_tap_like_diff_datatype_but_keeps_active_diff(self) -> None:
        active_diff = Box(0, 0, 100, 100)
        tap_diff = Box(200, 0, 300, 100)
        poly = Box(40, -20, 60, 120)
        data = b"".join(
            [
                boundary_element(DIFF_LAYER, DIFF_DATATYPE, active_diff),
                boundary_element(DIFF_LAYER, DIFF_DATATYPE, tap_diff),
                boundary_element(POLY_LAYER, POLY_DATATYPE, poly),
            ]
        )

        output, candidates = split_tap_from_diff(data)
        records = parse_boundary_records(output)

        self.assertEqual(len(candidates), 1)
        self.assertEqual(
            [(record.layer, record.datatype, record.bbox) for record in records],
            [
                (DIFF_LAYER, DIFF_DATATYPE, active_diff),
                (DIFF_LAYER, TAP_DATATYPE, tap_diff),
                (POLY_LAYER, POLY_DATATYPE, poly),
            ],
        )


if __name__ == "__main__":
    unittest.main()
