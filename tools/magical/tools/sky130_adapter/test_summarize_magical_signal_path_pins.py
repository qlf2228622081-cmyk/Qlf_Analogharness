#!/usr/bin/env python3
"""Tests for correlating MAGICAL signal paths with source-net terminals."""

from __future__ import annotations

import unittest

from summarize_magical_signal_path_pins import summarize_signal_path_pins


class SummarizeMagicalSignalPathPinsTest(unittest.TestCase):
    def test_flags_signal_path_that_mixes_source_nets_on_same_instance(self) -> None:
        source_netlist = """
.subckt Leung_DFCFC2_Pin_3 vdda gnda
M8_nf1_0 (dm_2 vinn net31 net31) sky130_fd_pr__pfet_01v8 l=1u w=1u multi=4 nf=1
M20_nf1_0 (dm_2 vb4 gnda gnda) sky130_fd_pr__nfet_01v8 l=1u w=1u multi=2 nf=1
.ends
"""
        magical_log = """
allocate signal path 32
add pin to signal path 32 Leung_DFCFC2_Pin_3_M8_nf1_0 2
add pin to signal path 32 Leung_DFCFC2_Pin_3_M8_nf1_0 0
add pin to signal path 32 Leung_DFCFC2_Pin_3_M20_nf1_0 0
add pin to signal path 32 Leung_DFCFC2_Pin_3_M20_nf1_0 2
"""

        report = summarize_signal_path_pins(source_netlist, magical_log, focus_instances={"M8_nf1_0"})

        self.assertEqual(report["status"], "warn")
        self.assertIn("signal_path_contains_multiple_source_nets", report["issue_codes"])
        self.assertIn("focused_instance_signal_path_contains_multiple_source_nets", report["issue_codes"])
        self.assertEqual(report["source_instance_count"], 2)
        self.assertEqual(report["signal_path_count"], 1)
        self.assertEqual(report["mixed_signal_path_count"], 1)
        self.assertEqual(report["mixed_signal_paths"][0]["path_id"], 32)
        self.assertEqual(report["mixed_signal_paths"][0]["source_nets"], ["dm_2", "gnda", "net31"])
        focused_pin_refs = [
            ref for ref in report["mixed_signal_paths"][0]["pin_refs"] if ref["source_instance"] == "M8_nf1_0"
        ]
        self.assertEqual(
            focused_pin_refs,
            [
                {
                    "log_instance": "Leung_DFCFC2_Pin_3_M8_nf1_0",
                    "source_instance": "M8_nf1_0",
                    "pin_index": 2,
                    "role": "S",
                    "source_net": "net31",
                },
                {
                    "log_instance": "Leung_DFCFC2_Pin_3_M8_nf1_0",
                    "source_instance": "M8_nf1_0",
                    "pin_index": 0,
                    "role": "D",
                    "source_net": "dm_2",
                },
            ],
        )

    def test_ignores_corrupted_add_pin_lines_with_embedded_debug_text(self) -> None:
        source_netlist = """
M13_nf1_1 (vb4 vb3 net54 gnda) sky130_fd_pr__nfet_01v8 l=1u w=1u multi=2 nf=1
"""
        magical_log = """
allocate signal path 65
add pin to signal path 65 Leung_DFCFC2_Pin_3_M13_nf1_1[DBG 2026-06-15 01:00:09     2 sec]
"""

        report = summarize_signal_path_pins(source_netlist, magical_log)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["signal_path_count"], 1)
        self.assertEqual(report["unresolved_pin_ref_count"], 0)
        self.assertEqual(report["mixed_signal_path_count"], 0)


if __name__ == "__main__":
    unittest.main()
