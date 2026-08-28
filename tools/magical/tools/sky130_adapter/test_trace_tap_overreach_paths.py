#!/usr/bin/env python3
"""Tests for tracing focused tap/body overreach paths."""

from __future__ import annotations

import unittest

from diagnose_gds_connectivity import Box, Element
from trace_tap_overreach_paths import source_terminal_list, trace_tap_to_pin


class TraceTapOverreachPathsTest(unittest.TestCase):
    def test_traces_tap_to_pin_path_and_breaks_when_diff_is_excluded(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 10, 10), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(3, 65, 20, "diff.drawing", Box(0, 0, 100, 10), "drawing"),
            Element(4, 66, 44, "licon1.drawing", Box(90, 0, 100, 10), "contact"),
            Element(5, 67, 20, "li1.drawing", Box(90, 0, 100, 10), "drawing"),
            Element(6, 67, 16, "li1.pin", Box(90, 0, 100, 10), "pin"),
        ]
        pins = {"vdda": (1, Box(90, 0, 100, 10))}
        layout_box = Box(-5, -5, 20, 20)

        full = trace_tap_to_pin(elements, pins, layout_box, "vdda")
        no_diff = trace_tap_to_pin(elements, pins, layout_box, "vdda", excluded_names={"diff.drawing"})

        self.assertEqual(full["status"], "connected")
        self.assertEqual(
            [step["name"] for step in full["path"]],
            ["tap.drawing", "licon1.drawing", "diff.drawing", "licon1.drawing", "li1.drawing", "li1.pin"],
        )
        self.assertTrue(full["uses_diff"])
        self.assertEqual(no_diff["status"], "not_connected")
        self.assertFalse(no_diff["uses_diff"])

    def test_source_terminal_list_prefers_parser_terminals(self) -> None:
        instance = {
            "terminals": ["dm_2", "vinn", "net31", "net31"],
            "body_net": "net31",
        }

        self.assertEqual(source_terminal_list(instance), ["dm_2", "vinn", "net31", "net31"])


if __name__ == "__main__":
    unittest.main()
