#!/usr/bin/env python3
"""Tests for Magic .ext well/substrate to GDS coordinate diagnostics."""

from __future__ import annotations

from tools.sky130_adapter import diagnose_gds_connectivity as conn
from tools.sky130_adapter.diagnose_well_substrate_ext import ExtRecord, map_ext_record_to_gds, parse_gds_elements


def test_maps_ext_nw_record_to_nearest_scaled_gds_geometry() -> None:
    record = ExtRecord(line_no=7, kind="node", name="vdda", x=-115, y=-155, material="nw", raw='node "vdda" ...')
    elements = [
        conn.Element(0, 64, 20, "nwell.drawing", conn.Box(-600, -800, 200, 100), "drawing"),
        conn.Element(1, 72, 20, "met5.drawing", conn.Box(3000, 3000, 4000, 4000), "drawing"),
    ]

    mapped = map_ext_record_to_gds(record, elements, scale=5, layer_pairs=[(64, 20), (72, 20)])

    assert mapped["gds_point"] == [-575, -775]
    assert mapped["nearest_by_layer"]["64/20"][0]["bbox"] == [-600, -800, 200, 100]
    assert mapped["nearest_by_layer"]["64/20"][0]["contains_point"] is True
    assert mapped["nearest_by_layer"]["72/20"][0]["contains_point"] is False


def test_parse_gds_elements_keeps_requested_nonconductive_well_layer(tmp_path) -> None:
    def record(record_type: int, payload: bytes = b"", data_type: int = 0x00) -> bytes:
        import struct

        return struct.pack(">HBB", len(payload) + 4, record_type, data_type) + payload

    def int2(value: int) -> bytes:
        import struct

        return struct.pack(">h", value)

    def xy(*points: tuple[int, int]) -> bytes:
        import struct

        return b"".join(struct.pack(">ii", x, y) for x, y in points)

    path = tmp_path / "well.gds"
    path.write_bytes(
        record(0x05)
        + record(0x06, b"TOP\0", 0x06)
        + record(0x08)
        + record(0x0D, int2(64), 0x02)
        + record(0x0E, int2(20), 0x02)
        + record(0x10, xy((0, 0), (10, 0), (10, 10), (0, 0)), 0x03)
        + record(0x11)
        + record(0x07)
    )

    elements = parse_gds_elements(path, layer_pairs=[(64, 20)])

    assert [(element.layer, element.datatype, element.bbox.x1, element.bbox.y2) for element in elements] == [(64, 20, 0, 10)]
