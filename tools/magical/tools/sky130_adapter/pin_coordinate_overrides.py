#!/usr/bin/env python3
"""Utilities for overriding generated pin coordinates from existing GDS TEXT."""

from __future__ import annotations

import struct
from dataclasses import replace
from pathlib import Path
from typing import Iterable, TypeVar


T = TypeVar("T")


def read_int2(payload: bytes) -> int:
    return struct.unpack(">h", payload[:2])[0]


def read_xy(payload: bytes) -> tuple[int, int] | None:
    if len(payload) < 8:
        return None
    values = struct.unpack(">ll", payload[:8])
    return int(values[0]), int(values[1])


def read_string(payload: bytes) -> str:
    return payload.rstrip(b"\0").decode("ascii", errors="replace")


def read_text_centers(gds: Path, names: Iterable[str]) -> dict[str, tuple[int, int]]:
    wanted = set(names)
    if not wanted:
        return {}
    data = gds.read_bytes()
    offset = 0
    in_text = False
    text_name = ""
    text_xy: tuple[int, int] | None = None
    centers: dict[str, tuple[int, int]] = {}
    while offset < len(data):
        if offset + 4 > len(data):
            raise ValueError(f"Truncated GDS record header at byte {offset}")
        record_len, record_type, _data_type = struct.unpack(">HBB", data[offset : offset + 4])
        if record_len < 4:
            raise ValueError(f"Invalid GDS record length {record_len} at byte {offset}")
        payload = data[offset + 4 : offset + record_len]

        if record_type == 0x0C:  # TEXT
            in_text = True
            text_name = ""
            text_xy = None
        elif in_text and record_type == 0x10:  # XY
            text_xy = read_xy(payload)
        elif in_text and record_type == 0x19:  # STRING
            text_name = read_string(payload)
        elif in_text and record_type == 0x11:  # ENDEL
            if text_name in wanted and text_xy is not None and text_name not in centers:
                centers[text_name] = text_xy
            in_text = False
            text_name = ""
            text_xy = None

        offset += record_len
    return centers


def override_label_centers(labels: list[T], centers: dict[str, tuple[int, int]]) -> list[T]:
    updated: list[T] = []
    for label in labels:
        center = centers.get(getattr(label, "name"))
        if center is None:
            updated.append(label)
            continue
        updated.append(replace(label, center_x=center[0], center_y=center[1]))
    return updated


def override_shape_centers(shapes: list[T], centers: dict[str, tuple[int, int]], width: int, height: int) -> list[T]:
    if width <= 0 or height <= 0:
        raise ValueError("center marker width/height must be positive")
    updated: list[T] = []
    half_width = width // 2
    half_height = height // 2
    for shape in shapes:
        center = centers.get(getattr(shape, "name"))
        if center is None:
            updated.append(shape)
            continue
        center_x, center_y = center
        updated.append(
            replace(
                shape,
                x1=center_x - half_width,
                y1=center_y - half_height,
                x2=center_x - half_width + width,
                y2=center_y - half_height + height,
            )
        )
    return updated
