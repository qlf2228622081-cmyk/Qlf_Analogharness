#!/usr/bin/env python3
"""Filter selected GDS element layer/datatype pairs from a GDS file."""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path


ELEMENT_RECORDS = {0x08, 0x09, 0x0C, 0x15, 0x2D}
LAYER_RECORD = 0x0D
DATATYPE_RECORDS = {0x0E, 0x16, 0x2A, 0x2E}
ENDEL_RECORD = 0x11


def parse_drop_pair(value: str) -> tuple[int, int]:
    if "/" not in value:
        raise ValueError(f"invalid layer/datatype pair '{value}', expected LAYER/DATATYPE")
    layer_text, datatype_text = value.split("/", 1)
    return int(layer_text), int(datatype_text)


def read_int2(payload: bytes) -> int:
    if len(payload) < 2:
        raise ValueError("GDS int2 payload too short")
    return struct.unpack(">h", payload[:2])[0]


def filter_gds(data: bytes, drop_layers: set[int], drop_pairs: set[tuple[int, int]]) -> tuple[bytes, int]:
    output = bytearray()
    offset = 0
    skipped = 0

    element_buffer = bytearray()
    in_element = False
    current_layer: int | None = None
    current_datatype: int | None = None

    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"Truncated GDS record header at byte {offset}")
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        if record_len < 4:
            raise ValueError(f"Invalid GDS record length {record_len} at byte {offset}")
        record = data[offset : offset + record_len]
        payload = data[offset + 4 : offset + record_len]

        if record_type in ELEMENT_RECORDS:
            if in_element:
                output.extend(element_buffer)
            element_buffer = bytearray(record)
            in_element = True
            current_layer = None
            current_datatype = None
        elif in_element:
            element_buffer.extend(record)
            if record_type == LAYER_RECORD:
                current_layer = read_int2(payload)
            elif record_type in DATATYPE_RECORDS:
                current_datatype = read_int2(payload)
            elif record_type == ENDEL_RECORD:
                if current_layer is not None and (
                    current_layer in drop_layers
                    or (current_layer, current_datatype if current_datatype is not None else -1) in drop_pairs
                ):
                    skipped += 1
                else:
                    output.extend(element_buffer)
                element_buffer = bytearray()
                in_element = False
                current_layer = None
                current_datatype = None
        else:
            output.extend(record)

        offset += record_len

    if in_element:
        output.extend(element_buffer)
    return bytes(output), skipped


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Filter selected layers from GDS.")
    parser.add_argument("--input-gds", type=Path, required=True)
    parser.add_argument("--output-gds", type=Path, required=True)
    parser.add_argument("--drop-layer", action="append", default=[], type=int)
    parser.add_argument("--drop-pair", action="append", default=[])
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    try:
        drop_pairs = {parse_drop_pair(item) for item in args.drop_pair}
        filtered, skipped = filter_gds(
            args.input_gds.read_bytes(),
            drop_layers=set(args.drop_layer),
            drop_pairs=drop_pairs,
        )
        args.output_gds.parent.mkdir(parents=True, exist_ok=True)
        args.output_gds.write_bytes(filtered)
        print(f"input={args.input_gds}")
        print(f"output={args.output_gds}")
        print(f"skipped_elements={skipped}")
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
