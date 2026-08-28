#!/usr/bin/env python3
"""Tests for MAGICAL raw-route local connectivity diagnostics."""

from __future__ import annotations

import unittest

from diagnose_gds_connectivity import Box, Element
from diagnose_magical_route_connectivity import (
    annotate_element_origins,
    build_raw_adjacency,
    build_terminal_connectivity_report,
    find_seed_indices,
    find_shortest_element_path,
    parse_pin_boxes,
    parse_placements,
    route_layer_to_internal_gds_layer,
    unexpected_terminal_shorts,
)


class DiagnoseMagicalRouteConnectivityTest(unittest.TestCase):
    def test_connects_raw_metal_stack_through_vias(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
            Element(1, 51, 0, "VIA1", Box(0, 0, 10, 10), "contact"),
            Element(2, 32, 0, "M2", Box(0, 0, 10, 10), "drawing"),
        ]

        graph = build_raw_adjacency(elements)

        self.assertIn((1, "contact_stack:VIA1->M1"), graph[0])
        self.assertIn((2, "contact_stack:VIA1->M2"), graph[1])

    def test_can_exclude_diffusion_from_short_detection(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
            Element(1, 30, 0, "CO", Box(0, 0, 10, 10), "contact"),
            Element(2, 6, 0, "OD", Box(0, 0, 100, 10), "drawing"),
            Element(3, 30, 0, "CO", Box(90, 0, 100, 10), "contact"),
            Element(4, 31, 0, "M1", Box(90, 0, 100, 10), "drawing"),
        ]

        including_diffusion = build_raw_adjacency(elements)
        metal_only = build_raw_adjacency(elements, excluded_layers={6})

        self.assertIsNotNone(find_shortest_element_path(including_diffusion, [0], [4], elements))
        self.assertIsNone(find_shortest_element_path(metal_only, [0], [4], elements))

    def test_seed_uses_gr_route_layer_not_all_pin_box_overlaps(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 100, 100), "drawing"),
            Element(1, 36, 0, "M6", Box(0, 0, 100, 100), "drawing"),
        ]
        pin_box = Box(0, 0, 100, 100)
        gr_routes = [
            {
                "net": "gate_net",
                "route_layer": 1,
                "gds_layer": route_layer_to_internal_gds_layer(1),
                "box": Box(0, 0, 100, 100),
            }
        ]

        seeds = find_seed_indices(elements, pin_box, "gate_net", gr_routes)

        self.assertEqual(seeds, [0])

    def test_seed_falls_back_to_pin_box_when_no_gr_route_exists(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 100, 100), "drawing"),
            Element(1, 30, 0, "CO", Box(10, 10, 20, 20), "contact"),
        ]

        seeds = find_seed_indices(elements, Box(0, 0, 100, 100), "body_net", [])

        self.assertEqual(seeds, [0, 1])

    def test_seed_fallback_prefers_place_gds_origin_when_available(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 100, 100), "drawing"),
            Element(1, 32, 0, "M2", Box(0, 0, 100, 100), "drawing"),
        ]
        origins = {0: "place_gds", 1: "route_only"}

        seeds = find_seed_indices(elements, Box(0, 0, 100, 100), "vdda", [], origins=origins)

        self.assertEqual(seeds, [0])

    def test_finds_shortest_element_path_with_reasons(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
            Element(1, 51, 0, "VIA1", Box(0, 0, 10, 10), "contact"),
            Element(2, 32, 0, "M2", Box(0, 0, 10, 10), "drawing"),
            Element(3, 32, 0, "M2", Box(100, 100, 110, 110), "drawing"),
        ]
        graph = build_raw_adjacency(elements)

        path = find_shortest_element_path(graph, [0], [2], elements)

        self.assertIsNotNone(path)
        self.assertEqual([step["element"]["idx"] for step in path], [0, 1, 2])
        self.assertEqual(path[0]["via_reason"], "seed")
        self.assertEqual(path[1]["via_reason"], "contact_stack:VIA1->M1")
        self.assertEqual(path[2]["via_reason"], "contact_stack:VIA1->M2")

    def test_same_expected_net_connection_is_not_unexpected(self) -> None:
        reports = [
            {"role": "D", "expected_net": "out", "component_ids": [0]},
            {"role": "G", "expected_net": "out", "component_ids": [0]},
            {"role": "S", "expected_net": "vss", "component_ids": [1]},
        ]
        connected_pairs = [
            {"left_role": "D", "right_role": "G", "connected": True, "shared_component_ids": [0]},
            {"left_role": "D", "right_role": "S", "connected": False, "shared_component_ids": []},
            {"left_role": "G", "right_role": "S", "connected": False, "shared_component_ids": []},
        ]

        unexpected = unexpected_terminal_shorts(connected_pairs, reports)

        self.assertEqual(unexpected, [])

    def test_terminal_report_status_uses_metal_only_unexpected_shorts(self) -> None:
        elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
            Element(1, 30, 0, "CO", Box(0, 0, 10, 10), "contact"),
            Element(2, 6, 0, "OD", Box(0, 0, 100, 10), "drawing"),
            Element(3, 30, 0, "CO", Box(90, 0, 100, 10), "contact"),
            Element(4, 31, 0, "M1", Box(90, 0, 100, 10), "drawing"),
        ]
        terminal_reports = [
            {"role": "D", "expected_net": "left", "seed_elements": [{"idx": 0}]},
            {"role": "S", "expected_net": "right", "seed_elements": [{"idx": 4}]},
        ]

        report = build_terminal_connectivity_report(
            "metal_only_excluding_diffusion",
            build_raw_adjacency(elements, excluded_layers={6}),
            terminal_reports,
            elements,
        )

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["unexpected_connected_pairs"], [])

    def test_terminal_report_ignores_diffusion_only_seed_overlap_in_metal_only_mode(self) -> None:
        elements = [
            Element(0, 6, 0, "OD", Box(0, 0, 100, 10), "drawing"),
        ]
        terminal_reports = [
            {"role": "D", "expected_net": "left", "seed_elements": [{"idx": 0, "layer": 6}]},
            {"role": "S", "expected_net": "right", "seed_elements": [{"idx": 0, "layer": 6}]},
        ]

        report = build_terminal_connectivity_report(
            "metal_only_excluding_diffusion",
            build_raw_adjacency(elements, excluded_layers={6}),
            terminal_reports,
            elements,
            excluded_seed_layers={6},
        )

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["unexpected_connected_pairs"], [])
        self.assertEqual(report["terminal_reports"][0]["component_ids"], [])

    def test_parse_pin_boxes_skips_missing_negative_one_pin(self) -> None:
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "case.pin"
            path.write_text(
                "\n".join(
                    [
                        "2",
                        "top_MN0 4",
                        "350 -50 450 450",
                        "-50 750 850 850",
                        "-50 550 850 650",
                        "-1",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            boxes = parse_pin_boxes(path, "MN0")

        self.assertEqual(len(boxes), 3)
        self.assertEqual(boxes[0], Box(350, -50, 450, 450))

    def test_parse_split_nf_instance_names_without_truncating_suffix(self) -> None:
        from pathlib import Path
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "run.log"
            path.write_text(
                "top_M7_nf1_0 something 1200 3400 PLACEMENT\n"
                "top_M7_nf1_1 something 5600 7800 PLACEMENT\n",
                encoding="utf-8",
            )

            placements = parse_placements(path)

        self.assertEqual(placements["M7_nf1_0"], [1200, 3400])
        self.assertEqual(placements["M7_nf1_1"], [5600, 7800])

    def test_annotates_route_only_elements_against_place_gds_elements(self) -> None:
        route_elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
            Element(1, 32, 0, "M2", Box(0, 0, 20, 20), "drawing"),
        ]
        place_elements = [
            Element(0, 31, 0, "M1", Box(0, 0, 10, 10), "drawing"),
        ]

        origins = annotate_element_origins(route_elements, place_elements)

        self.assertEqual(origins[0], "place_gds")
        self.assertEqual(origins[1], "route_only")


if __name__ == "__main__":
    unittest.main()
