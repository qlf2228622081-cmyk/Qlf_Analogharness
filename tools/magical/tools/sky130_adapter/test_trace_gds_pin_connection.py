#!/usr/bin/env python3
"""Tests for GDS pin-to-pin path tracing."""

from __future__ import annotations

import unittest

from diagnose_gds_connectivity import Box, Element
from trace_gds_pin_connection import annotate_element_with_instances, build_adjacency, filter_elements, shortest_path


class TraceGdsPinConnectionTest(unittest.TestCase):
    def test_traces_path_through_pin_drawing_contact_stack(self) -> None:
        elements = [
            Element(0, 72, 16, "met5.pin", Box(0, 0, 10, 10), "pin"),
            Element(1, 72, 20, "met5.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(2, 71, 44, "via4.drawing", Box(0, 0, 10, 10), "contact"),
            Element(3, 71, 20, "met4.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(4, 71, 20, "met4.drawing", Box(10, 0, 20, 10), "drawing"),
            Element(5, 72, 16, "met5.pin", Box(100, 0, 110, 10), "pin"),
        ]
        graph = build_adjacency(elements)

        path = shortest_path(graph, [0], {3})

        self.assertEqual([idx for idx, _reason in path], [0, 1, 2, 3])
        self.assertIn("pin_to_drawing", path[1][1])
        self.assertIn("contact_stack", path[-1][1])

    def test_returns_empty_path_when_pins_are_disconnected(self) -> None:
        elements = [
            Element(0, 72, 16, "met5.pin", Box(0, 0, 10, 10), "pin"),
            Element(1, 72, 20, "met5.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(2, 72, 16, "met5.pin", Box(100, 0, 110, 10), "pin"),
        ]
        graph = build_adjacency(elements)

        path = shortest_path(graph, [0], {2})

        self.assertEqual(path, [])

    def test_traces_tap_through_licon_stack(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 10, 10), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 10, 10), "drawing"),
        ]
        graph = build_adjacency(elements)

        path = shortest_path(graph, [0], {2})

        self.assertEqual([idx for idx, _reason in path], [0, 1, 2])
        self.assertIn("contact_stack:licon1.drawing->tap.drawing", path[1][1])
        self.assertIn("contact_stack:licon1.drawing->li1.drawing", path[2][1])

    def test_filter_elements_renumbers_remaining_elements(self) -> None:
        elements = [
            Element(0, 65, 20, "diff.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(1, 72, 16, "met5.pin", Box(0, 0, 10, 10), "pin"),
            Element(2, 72, 20, "met5.drawing", Box(0, 0, 10, 10), "drawing"),
        ]

        filtered = filter_elements(elements, {"diff.drawing"})

        self.assertEqual([item.idx for item in filtered], [0, 1])
        self.assertEqual([item.name for item in filtered], ["met5.pin", "met5.drawing"])

    def test_filter_elements_can_remove_tap_from_trace_graph(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 10, 10), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 10, 10), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 10, 10), "drawing"),
        ]

        filtered = filter_elements(elements, {"tap.drawing"})

        self.assertEqual([item.idx for item in filtered], [0, 1])
        self.assertEqual([item.name for item in filtered], ["licon1.drawing", "li1.drawing"])

    def test_annotates_trace_element_with_overlapping_source_instances(self) -> None:
        element = Element(0, 65, 20, "diff.drawing", Box(100, 100, 200, 200), "drawing")
        instances = [
            {
                "source_instance": "M22",
                "source_model": "sky130_fd_pr__nfet_01v8",
                "source_terminals": ["net2", "vb4", "gnda", "gnda"],
                "expected_body_net": "gnda",
                "layout_box": [50, 50, 150, 150],
                "extracted_body_nets": ["vdda"],
            },
            {
                "source_instance": "M99",
                "source_model": "sky130_fd_pr__pfet_01v8",
                "source_terminals": ["vdda", "bias", "out", "vdda"],
                "expected_body_net": "vdda",
                "layout_box": [300, 300, 400, 400],
                "extracted_body_nets": ["vdda"],
            },
        ]

        annotated = annotate_element_with_instances(element, instances)

        self.assertEqual(len(annotated), 1)
        self.assertEqual(annotated[0]["source_instance"], "M22")
        self.assertEqual(annotated[0]["source_terminals"], ["net2", "vb4", "gnda", "gnda"])
        self.assertEqual(annotated[0]["extracted_body_nets"], ["vdda"])


if __name__ == "__main__":
    unittest.main()
