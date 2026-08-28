#!/usr/bin/env python3
"""Tests for source-instance summaries of Magic .ext domain offenders."""

from __future__ import annotations

import unittest

from summarize_magic_ext_domain_offenders import summarize_domain_offenders


class SummarizeMagicExtDomainOffendersTest(unittest.TestCase):
    def test_groups_domain_touching_ext_devices_by_source_instance(self) -> None:
        domain_membership = {
            "status": "fail",
            "domain_net": "w_anon#",
            "touching_devices": [
                {"line_number": 10, "terminal_roles": ["S", "D"], "model": "pfet"},
                {"line_number": 12, "terminal_roles": ["G"], "model": "nfet"},
                {"line_number": 99, "terminal_roles": ["S"], "model": "nfet"},
            ],
        }
        extracted_mapping = {
            "status": "fail",
            "instances": [
                {
                    "source_instance": "M8_nf1_0",
                    "source_model": "sky130_fd_pr__pfet_01v8",
                    "source_terminals": ["dm_2", "vinn", "net31", "net31"],
                    "layout_box": [0, 0, 100, 100],
                    "extracted_devices": [
                        {"line_number": 10, "mapped_origin": [10, 10]},
                        {"line_number": 11, "mapped_origin": [20, 20]},
                    ],
                },
                {
                    "source_instance": "M24_nf1_0",
                    "source_model": "sky130_fd_pr__nfet_01v8",
                    "source_terminals": ["net049", "net043", "gnda", "gnda"],
                    "layout_box": [200, 0, 300, 100],
                    "extracted_devices": [{"line_number": 12, "mapped_origin": [210, 10]}],
                },
            ],
        }

        report = summarize_domain_offenders(domain_membership, extracted_mapping)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(report["mapped_touching_device_count"], 2)
        self.assertEqual(report["unmapped_touching_device_count"], 1)
        self.assertIn("domain_offenders_mapped_to_source_instances", report["issue_codes"])
        self.assertIn("domain_gate_touch_mapped_to_source_instances", report["issue_codes"])
        self.assertIn("domain_touch_has_unmapped_extracted_devices", report["issue_codes"])
        self.assertEqual(report["top_source_instance_offenders"][0]["source_instance"], "M8_nf1_0")
        self.assertEqual(report["top_source_instance_offenders"][0]["terminal_role_counts"], {"D": 1, "S": 1})
        self.assertEqual(report["top_source_instance_offenders"][1]["source_instance"], "M24_nf1_0")
        self.assertEqual(report["top_source_instance_offenders"][1]["terminal_role_counts"], {"G": 1})
        self.assertEqual(report["unmapped_touching_devices"][0]["line_number"], 99)


if __name__ == "__main__":
    unittest.main()
