#!/usr/bin/env python3
"""Tests for PMOS nwell/body-domain diagnostics."""

from __future__ import annotations

import unittest

from diagnose_nwell_body_domains import Box, PlacedInstance, UnionFind, assign_instances_to_nwell_components, classify, nwell_components


class DiagnoseNwellBodyDomainsTest(unittest.TestCase):
    def test_detects_one_nwell_component_merging_two_body_domains(self) -> None:
        boxes = [Box(0, 0, 100, 100), Box(90, 0, 200, 100)]
        uf, _components = nwell_components(boxes)
        placed = [
            PlacedInstance("M0", "vdda", Box(10, 10, 30, 30)),
            PlacedInstance("M1", "net31", Box(150, 10, 170, 30)),
        ]

        assignments = assign_instances_to_nwell_components(placed, boxes, uf)
        status, issue_codes = classify(assignments)

        self.assertEqual(status, "fail")
        self.assertEqual(issue_codes, ["nwell_component_merges_body_domains"])

    def test_passes_when_body_domains_are_in_separate_nwell_components(self) -> None:
        boxes = [Box(0, 0, 100, 100), Box(200, 0, 300, 100)]
        uf, _components = nwell_components(boxes)
        placed = [
            PlacedInstance("M0", "vdda", Box(10, 10, 30, 30)),
            PlacedInstance("M1", "net31", Box(220, 10, 240, 30)),
        ]

        assignments = assign_instances_to_nwell_components(placed, boxes, uf)
        status, issue_codes = classify(assignments)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])


if __name__ == "__main__":
    unittest.main()
