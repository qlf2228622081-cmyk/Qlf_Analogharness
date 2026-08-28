#!/usr/bin/env python3
"""Tests for geometry-level power-net short diagnostics."""

from __future__ import annotations

from tools.sky130_adapter import diagnose_gds_connectivity as conn
from tools.sky130_adapter.diagnose_power_short_gds import PowerLabel, filter_elements_for_mode, summarize_power_short


def _met5(idx: int, x1: int, y1: int, x2: int, y2: int) -> conn.Element:
    return conn.Element(idx=idx, layer=72, datatype=20, name="met5.drawing", bbox=conn.Box(x1, y1, x2, y2), kind="drawing")


def test_reports_short_when_power_labels_attach_to_same_component() -> None:
    elements = [_met5(0, 0, 0, 100, 100)]
    labels = [
        PowerLabel("vdda", layer=72, texttype=5, xy=(10, 10)),
        PowerLabel("gnda", layer=72, texttype=5, xy=(90, 90)),
    ]

    summary = summarize_power_short(elements, labels, power_nets=("vdda", "gnda"))

    assert summary["short_detected"] is True
    assert summary["short_components"][0]["nets"] == ["gnda", "vdda"]


def test_does_not_report_short_when_power_labels_attach_to_separate_components() -> None:
    elements = [
        _met5(0, 0, 0, 100, 100),
        _met5(1, 200, 0, 300, 100),
    ]
    labels = [
        PowerLabel("vdda", layer=72, texttype=5, xy=(10, 10)),
        PowerLabel("gnda", layer=72, texttype=5, xy=(250, 50)),
    ]

    summary = summarize_power_short(elements, labels, power_nets=("vdda", "gnda"))

    assert summary["short_detected"] is False
    assert summary["net_roots"]["vdda"] != summary["net_roots"]["gnda"]


def test_metal_stack_mode_excludes_diffusion_short_artifacts() -> None:
    elements = [
        conn.Element(0, 65, 20, "diff.drawing", conn.Box(0, 0, 300, 100), "drawing"),
        conn.Element(1, 72, 20, "met5.drawing", conn.Box(0, 200, 100, 300), "drawing"),
        conn.Element(2, 72, 20, "met5.drawing", conn.Box(200, 200, 300, 300), "drawing"),
    ]
    labels = [
        PowerLabel("vdda", layer=72, texttype=5, xy=(10, 250)),
        PowerLabel("gnda", layer=72, texttype=5, xy=(250, 250)),
    ]

    filtered = filter_elements_for_mode(elements, mode="metal")
    summary = summarize_power_short(filtered, labels, power_nets=("vdda", "gnda"))

    assert [element.name for element in filtered] == ["met5.drawing", "met5.drawing"]
    assert summary["short_detected"] is False
