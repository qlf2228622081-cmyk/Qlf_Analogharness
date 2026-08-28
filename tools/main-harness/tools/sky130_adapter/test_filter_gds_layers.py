#!/usr/bin/env python3
"""Tests for GDS layer filtering helper."""

from __future__ import annotations

import struct
import unittest

from filter_gds_layers import filter_gds


def gds_record(record_type: int, data_type: int, payload: bytes = b"") -> bytes:
    length = 4 + len(payload)
    return struct.pack(">HBB", length, record_type, data_type) + payload


def int2_record(record_type: int, value: int) -> bytes:
    return gds_record(record_type, 0x02, struct.pack(">h", value))


class FilterGdsLayersTest(unittest.TestCase):
    def test_filter_gds_drops_matching_boundary(self) -> None:
        boundary_keep = b"".join(
            [
                gds_record(0x08, 0x00),
                int2_record(0x0D, 31),
                int2_record(0x0E, 0),
                gds_record(0x10, 0x03, struct.pack(">10l", 0, 0, 0, 10, 10, 10, 10, 0, 0, 0)),
                gds_record(0x11, 0x00),
            ]
        )
        boundary_drop = b"".join(
            [
                gds_record(0x08, 0x00),
                int2_record(0x0D, 150),
                int2_record(0x0E, 2),
                gds_record(0x10, 0x03, struct.pack(">10l", 0, 0, 0, 10, 10, 10, 10, 0, 0, 0)),
                gds_record(0x11, 0x00),
            ]
        )

        filtered, skipped = filter_gds(boundary_keep + boundary_drop, drop_layers={150}, drop_pairs=set())

        self.assertEqual(skipped, 1)
        self.assertEqual(filtered, boundary_keep)


if __name__ == "__main__":
    unittest.main()
