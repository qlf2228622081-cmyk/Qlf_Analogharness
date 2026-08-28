#!/usr/bin/env python3
"""Tests for MAGICAL-to-Sky130 GDS remapping helpers."""

from __future__ import annotations

import struct
import unittest

from remap_gds_to_sky130 import RemapTarget, drop_unmapped_text_elements, remap_gds


def record(record_type: int, data_type: int, payload: bytes = b"") -> bytes:
    return struct.pack(">HBB", 4 + len(payload), record_type, data_type) + payload


def int2_record(record_type: int, value: int) -> bytes:
    return record(record_type, 0x02, struct.pack(">h", value))


def xy_record(x: int, y: int) -> bytes:
    return record(0x10, 0x03, struct.pack(">ll", x, y))


def string_record(value: str) -> bytes:
    payload = value.encode("ascii")
    if len(payload) % 2:
        payload += b"\0"
    return record(0x19, 0x06, payload)


def boundary(layer: int, datatype: int) -> bytes:
    points = struct.pack(">llllllllll", 0, 0, 0, 10, 10, 10, 10, 0, 0, 0)
    return b"".join(
        [
            record(0x08, 0x00),
            int2_record(0x0D, layer),
            int2_record(0x0E, datatype),
            record(0x10, 0x03, points),
            record(0x11, 0x00),
        ]
    )


def text(layer: int, texttype: int, value: str) -> bytes:
    return b"".join(
        [
            record(0x0C, 0x00),
            int2_record(0x0D, layer),
            int2_record(0x16, texttype),
            xy_record(1, 2),
            string_record(value),
            record(0x11, 0x00),
        ]
    )


class RemapGdsToSky130Tests(unittest.TestCase):
    def test_drop_unmapped_text_removes_only_unmapped_text_elements(self) -> None:
        data = boundary(6, 0) + text(136, 0, "internal") + text(31, 0, "mapped")
        mapping = {
            6: RemapTarget("OD", 6, "diff.drawing", 65, 20, "confirmed", "ok"),
            31: RemapTarget("M1", 31, "li1", 67, 20, "confirmed", "ok"),
        }

        stripped, dropped = drop_unmapped_text_elements(data, mapping)
        remapped, actions = remap_gds(stripped, mapping)

        self.assertEqual(dropped, 1)
        self.assertNotIn(b"internal", remapped)
        self.assertIn(b"mapped", remapped)
        self.assertTrue(any(action.input_layer == 6 and action.output_layer == 65 for action in actions))


if __name__ == "__main__":
    unittest.main()
