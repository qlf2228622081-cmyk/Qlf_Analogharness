#!/usr/bin/env python3
"""Tests for MAGICAL-to-Sky130 GDS remapping."""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from remap_gds_to_sky130 import RemapTarget, remap_gds, write_int2


def record(record_type: int, payload: bytes = b"", data_type: int = 0x02) -> bytes:
    return struct.pack(">HBB", len(payload) + 4, record_type, data_type) + payload


def minimal_boundary(layer: int, datatype: int) -> bytes:
    return (
        record(0x08, b"", 0x00)
        + record(0x0D, write_int2(layer))
        + record(0x0E, write_int2(datatype))
        + record(0x11, b"", 0x00)
    )


class RemapGdsToSky130Test(unittest.TestCase):
    def test_confirmed_layer_mapping_still_remaps_without_datatype_override(self) -> None:
        mapping = {
            31: RemapTarget(
                magical_layer="M1",
                internal_layer=31,
                sky130_layer_name="li1",
                sky130_gds_layer=67,
                sky130_datatype=20,
                status="confirmed",
                risk="test",
            )
        }

        _data, actions = remap_gds(minimal_boundary(31, 0), mapping)

        self.assertEqual(actions[0].output_layer, 67)
        self.assertEqual(actions[0].output_datatype, 20)
        self.assertEqual(actions[0].action, "remapped")

    def test_tbd_layer_mapping_preserves_input_pair(self) -> None:
        mapping = {
            150: RemapTarget(
                magical_layer="MRDMY",
                internal_layer=150,
                sky130_layer_name="TBD",
                sky130_gds_layer=None,
                sky130_datatype=None,
                status="tbd",
                risk="test",
            )
        }

        _data, actions = remap_gds(minimal_boundary(150, 2), mapping)

        self.assertEqual(actions[0].output_layer, 150)
        self.assertEqual(actions[0].output_datatype, 2)
        self.assertEqual(actions[0].action, "preserved_tbd")

    def test_unmapped_layer_preserves_input_pair(self) -> None:
        _data, actions = remap_gds(minimal_boundary(208, 17), {})

        self.assertEqual(actions[0].output_layer, 208)
        self.assertEqual(actions[0].output_datatype, 17)
        self.assertEqual(actions[0].action, "preserved_unmapped")


if __name__ == "__main__":
    unittest.main()
