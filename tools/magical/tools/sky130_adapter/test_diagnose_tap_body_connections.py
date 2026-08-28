#!/usr/bin/env python3
"""Tests for tap/body connectivity diagnostics."""

from __future__ import annotations

import unittest

from diagnose_gds_connectivity import Box, Element, build_connectivity
from diagnose_tap_body_connections import (
    classify_report,
    detect_active_dependent_tap_overreach,
    classify_tap_connections,
    summarize_instance_tap_connections,
)


class DiagnoseTapBodyConnectionsTest(unittest.TestCase):
    def test_passes_when_tap_component_reaches_expected_body_pin(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(3, 67, 44, "mcon.drawing", Box(0, 0, 100, 100), "contact"),
            Element(4, 68, 20, "met1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(5, 68, 16, "met1.pin", Box(0, 0, 100, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        pins = {"gnda": (2, Box(0, 0, 100, 100)), "vdda": (2, Box(1000, 0, 1100, 100))}

        summary = summarize_instance_tap_connections("M25", "gnda", Box(-10, -10, 120, 120), elements, uf, pins)
        status, issue_codes = classify_tap_connections(summary)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])
        self.assertEqual(summary["tap_component_nets"], ["gnda"])
        self.assertEqual(summary["tap_component_pin_purpose_nets"], ["gnda"])

    def test_flags_tap_component_missing_expected_body_pin(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(3, 67, 16, "li1.pin", Box(0, 0, 100, 100), "pin"),
        ]
        uf = build_connectivity(elements)
        pins = {"gnda": (2, Box(1000, 0, 1100, 100)), "vdda": (2, Box(0, 0, 100, 100))}

        summary = summarize_instance_tap_connections("M25", "gnda", Box(-10, -10, 120, 120), elements, uf, pins)
        status, issue_codes = classify_tap_connections(summary)

        self.assertEqual(status, "fail")
        self.assertIn("tap_component_missing_expected_body", issue_codes)
        self.assertIn("tap_component_reaches_unexpected_body", issue_codes)
        self.assertEqual(summary["tap_component_nets"], ["vdda"])
        self.assertEqual(summary["tap_component_pin_purpose_nets"], ["vdda"])

    def test_passes_internal_body_when_expected_net_is_seen_with_extra_iopin_overlap(self) -> None:
        elements = [
            Element(0, 65, 44, "tap.drawing", Box(0, 0, 100, 100), "drawing"),
            Element(1, 66, 44, "licon1.drawing", Box(0, 0, 100, 100), "contact"),
            Element(2, 67, 20, "li1.drawing", Box(0, 0, 100, 100), "drawing"),
        ]
        uf = build_connectivity(elements)
        pins = {
            "net31": (1, Box(0, 0, 100, 100)),
            "vin": (1, Box(50, 0, 150, 100)),
        }

        summary = summarize_instance_tap_connections("M1", "net31", Box(-10, -10, 120, 120), elements, uf, pins)
        status, issue_codes = classify_tap_connections(summary)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])
        self.assertEqual(summary["tap_component_nets"], ["net31", "vin"])

    def test_missing_local_tap_is_observation_not_strong_failure(self) -> None:
        elements = [
            Element(0, 65, 20, "diff.drawing", Box(0, 0, 100, 100), "drawing"),
        ]
        uf = build_connectivity(elements)

        summary = summarize_instance_tap_connections("M2", "gnda", Box(-10, -10, 120, 120), elements, uf, {})
        status, issue_codes = classify_tap_connections(summary)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])
        self.assertIn("local_tap_geometry_missing_in_instance_bbox", summary["observation_codes"])

    def test_report_status_uses_no_diff_connectivity_as_strong_evidence(self) -> None:
        full_instances = [
            {
                "source_instance": "M0",
                "expected_body_net": "vdda",
                "status": "fail",
                "issue_codes": ["tap_component_reaches_unexpected_body"],
                "tap_component_pin_purpose_nets": ["vdda", "gnda"],
            }
        ]
        no_diff_instances = [
            {
                "source_instance": "M0",
                "expected_body_net": "vdda",
                "status": "pass",
                "issue_codes": [],
                "tap_component_pin_purpose_nets": ["vdda"],
            }
        ]

        status, issue_codes = classify_report(full_instances, no_diff_instances)

        self.assertEqual(status, "pass")
        self.assertEqual(issue_codes, [])

    def test_reports_active_dependent_tap_overreach_as_observation(self) -> None:
        full_instances = [
            {
                "source_instance": "M7",
                "expected_body_net": "vdda",
                "status": "fail",
                "issue_codes": ["tap_component_reaches_unexpected_body"],
                "tap_component_pin_purpose_nets": ["vdda", "gnda", "vout"],
            }
        ]
        no_diff_instances = [
            {
                "source_instance": "M7",
                "expected_body_net": "vdda",
                "status": "pass",
                "issue_codes": [],
                "tap_component_pin_purpose_nets": ["vdda"],
            }
        ]

        observations = detect_active_dependent_tap_overreach(full_instances, no_diff_instances)

        self.assertEqual(
            observations,
            [
                {
                    "source_instance": "M7",
                    "expected_body_net": "vdda",
                    "full_pin_purpose_nets": ["gnda", "vdda", "vout"],
                    "no_diff_pin_purpose_nets": ["vdda"],
                    "extra_full_only_pin_purpose_nets": ["gnda", "vout"],
                    "observation_code": "active_dependent_tap_overreach",
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
