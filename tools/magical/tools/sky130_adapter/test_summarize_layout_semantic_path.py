#!/usr/bin/env python3
"""Tests for layout semantic path summaries."""

from __future__ import annotations

import unittest

from summarize_layout_semantic_path import summarize_layout_semantic_path


class SummarizeLayoutSemanticPathTest(unittest.TestCase):
    def test_reports_path_instances_and_cross_domain_bridge(self) -> None:
        psub_report = {
            "schema_version": "psub_substrate_geometry_diagnosis.v1",
            "status": "fail",
            "issue_codes": ["psub_active_dependent_vdd_path_with_magic_conflict"],
            "psub_to_vdd_path": [
                {
                    "name": "diff.drawing",
                    "bbox": [0, 0, 100, 100],
                    "overlapping_instances": [{"source_instance": "M24"}],
                },
                {
                    "name": "li1.drawing",
                    "bbox": [100, 0, 200, 100],
                    "overlapping_instances": [
                        {"source_instance": "M24"},
                        {"source_instance": "M7"},
                    ],
                },
                {
                    "name": "diff.drawing",
                    "bbox": [200, 0, 300, 100],
                    "overlapping_instances": [{"source_instance": "M7"}],
                },
            ],
        }
        mapping_report = {
            "schema_version": "extracted_device_mapping_diagnosis.v1",
            "instances": [
                {
                    "source_instance": "M24",
                    "source_model": "sky130_fd_pr__nfet_01v8",
                    "source_terminals": ["net049", "net043", "gnda", "gnda"],
                    "expected_body_net": "gnda",
                    "extracted_body_nets": ["vdda"],
                    "body_mismatch_count": 1,
                    "terminal_alignment": {
                        "total_terminal_mismatch_count": 2,
                        "role_mismatch_counts": {"D": 1, "G": 0, "S": 1, "B": 0},
                    },
                },
                {
                    "source_instance": "M7",
                    "source_model": "sky130_fd_pr__pfet_01v8",
                    "source_terminals": ["net049", "Ib", "vdda", "vdda"],
                    "expected_body_net": "vdda",
                    "extracted_body_nets": ["vdda"],
                    "body_mismatch_count": 0,
                    "terminal_alignment": {
                        "total_terminal_mismatch_count": 0,
                        "role_mismatch_counts": {"D": 0, "G": 0, "S": 0, "B": 0},
                    },
                },
            ],
        }

        summary = summarize_layout_semantic_path(
            psub_report,
            mapping_report,
            path_key="psub_to_vdd_path",
            vdd="vdda",
            vss="gnda",
        )

        self.assertEqual(summary["status"], "fail")
        self.assertIn("semantic_path_crosses_body_domains", summary["issue_codes"])
        self.assertIn("body_mismatch_instance_on_semantic_path", summary["issue_codes"])
        self.assertEqual(summary["path"]["step_count"], 3)
        self.assertEqual(summary["path"]["layer_counts"]["diff.drawing"], 2)
        self.assertEqual(summary["top_overlapping_instances"][0]["source_instance"], "M24")
        self.assertEqual(summary["top_overlapping_instances"][0]["path_overlap_count"], 2)
        self.assertEqual(summary["domain_bridge_candidates"][0]["shared_nets"], ["net049"])


if __name__ == "__main__":
    unittest.main()
