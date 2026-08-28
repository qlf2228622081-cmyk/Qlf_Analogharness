#!/usr/bin/env python3
"""Tests for source-MOS to Magic-extracted-device mapping diagnostics."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from diagnose_extracted_device_mapping import (
    build_terminal_mismatch_summary,
    diagnose,
    parse_magic_ext_devices,
    parse_placements,
    summarize_terminal_alignment,
)


class DiagnoseExtractedDeviceMappingTest(unittest.TestCase):
    def test_parse_placements_keeps_expanded_instance_names_with_underscores(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            path = Path(tempdir) / "run.log"
            path.write_text(
                "\n".join(
                    [
                        "Leung_DFCFC2_Pin_3_M12_nf1_0 Leung_DFCFC2_Pin_3_M12_nf1_0 4800 0 PLACEMENT",
                        "Leung_DFCFC2_Pin_3_M12 Leung_DFCFC2_Pin_3_M12 10000 2200 PLACEMENT",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            placements = parse_placements(path)

        self.assertEqual(placements["M12_nf1_0"], [4800, 0])
        self.assertEqual(placements["M12"], [10000, 2200])

    def test_parses_magic_ext_device_body_and_origin(self) -> None:
        line = (
            'device msubckt sky130_fd_pr__pfet_01v8 2020 430 2021 431 '
            'l=200 w=100 "vout" "net050" 400 0 "vdda" 0 0 "vdda" 200 2000,140'
        )

        devices = parse_magic_ext_devices(line)

        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["model"], "sky130_fd_pr__pfet_01v8")
        self.assertEqual(devices[0]["magic_origin"], [2020, 430])
        self.assertEqual(devices[0]["mapped_origin"], [10100, 2150])
        self.assertEqual(devices[0]["extracted_terminal_order"], ["S", "G", "B", "D"])
        self.assertEqual(devices[0]["extracted_terminal_nets"], ["vout", "net050", "vdda", "vdda"])
        self.assertEqual(devices[0]["extracted_body_net"], "vdda")
        self.assertEqual(devices[0]["extracted_parameters"], {"l": "200", "w": "100"})
        self.assertEqual(devices[0]["quoted_nets"][:4], ["vout", "net050", "vdda", "vdda"])

    def test_diagnoses_body_collapse_to_signal_net(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            source = root / "case.sp"
            source.write_text(
                "\n".join(
                    [
                        "subckt demo gnda vdda vin vout",
                        "M12 (vout vin vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1u",
                        "M25 (vout vin gnda gnda) sky130_fd_pr__nfet_01v8 l=1u w=1u",
                        "ends demo",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            bound = root / "case.bound"
            bound.write_text(
                "\n".join(
                    [
                        "2",
                        "-600 -800 3000 1400",
                        "-200 -400 2600 1000",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            run_log = root / "run.log"
            run_log.write_text(
                "\n".join(
                    [
                        "demo_M12 demo_M12 10000 2200 PLACEMENT",
                        "demo_M25 demo_M25 3600 0 PLACEMENT",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            magic_ext = root / "case.ext"
            magic_ext.write_text(
                "\n".join(
                    [
                        'device msubckt sky130_fd_pr__pfet_01v8 2020 430 2021 431 l=200 w=100 "vout" "vin" 400 0 "vout" 0 0 "vout" 200 2000,140',
                        'device msubckt sky130_fd_pr__pfet_01v8 2260 430 2261 431 l=200 w=100 "vout" "vin" 400 0 "vout" 0 0 "vout" 200 3500,270',
                        'device msubckt sky130_fd_pr__nfet_01v8 740 -10 741 -9 l=200 w=100 "vout" "vin" 400 0 "vout" 0 0 "vout" 200 2000,140',
                        'device msubckt sky130_fd_pr__nfet_01v8 980 -10 981 -9 l=200 w=100 "vout" "vin" 400 0 "vout" 0 0 "vout" 200 3500,270',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            report = diagnose(
                source_netlist=source,
                bound_file=bound,
                magical_run_log=run_log,
                magic_ext=magic_ext,
                top_ports=["gnda", "vdda", "vin", "vout"],
                vdd="vdda",
                vss="gnda",
            )

        self.assertEqual(report["status"], "fail")
        self.assertIn("extracted_body_collapses_to_signal", report["issue_codes"])
        self.assertIn("source_body_extracted_body_mismatch", report["issue_codes"])
        self.assertEqual(report["mapped_source_instance_count"], 2)
        self.assertEqual(report["mapped_extracted_device_count"], 4)
        self.assertEqual(report["body_mismatch_count"], 4)
        by_name = {item["source_instance"]: item for item in report["instances"]}
        self.assertEqual(by_name["M12"]["expected_body_net"], "vdda")
        self.assertEqual(by_name["M12"]["extracted_body_nets"], ["vout"])
        self.assertEqual(by_name["M25"]["expected_body_net"], "gnda")
        self.assertEqual(by_name["M25"]["extracted_body_nets"], ["vout"])

    def test_diagnoses_body_collapse_to_single_power_domain(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            source = root / "case.sp"
            source.write_text(
                "\n".join(
                    [
                        "subckt demo gnda vdda vin vout",
                        "M12 (vout vin vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1u",
                        "M25 (vout vin gnda gnda) sky130_fd_pr__nfet_01v8 l=1u w=1u",
                        "ends demo",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            bound = root / "case.bound"
            bound.write_text("2\n-600 -800 3000 1400\n-200 -400 2600 1000\n", encoding="utf-8")
            run_log = root / "run.log"
            run_log.write_text(
                "demo_M12 demo_M12 10000 2200 PLACEMENT\n"
                "demo_M25 demo_M25 3600 0 PLACEMENT\n",
                encoding="utf-8",
            )
            magic_ext = root / "case.ext"
            magic_ext.write_text(
                "\n".join(
                    [
                        'device msubckt sky130_fd_pr__pfet_01v8 2020 430 2021 431 l=200 w=100 "vdda" "vin" 400 0 "vdda" 0 0 "vdda" 200 2000,140',
                        'device msubckt sky130_fd_pr__pfet_01v8 2260 430 2261 431 l=200 w=100 "vdda" "vin" 400 0 "vdda" 0 0 "vdda" 200 3500,270',
                        'device msubckt sky130_fd_pr__nfet_01v8 740 -10 741 -9 l=200 w=100 "vdda" "vin" 400 0 "vdda" 0 0 "vdda" 200 2000,140',
                        'device msubckt sky130_fd_pr__nfet_01v8 980 -10 981 -9 l=200 w=100 "vdda" "vin" 400 0 "vdda" 0 0 "vdda" 200 3500,270',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            report = diagnose(
                source_netlist=source,
                bound_file=bound,
                magical_run_log=run_log,
                magic_ext=magic_ext,
                top_ports=["gnda", "vdda", "vin", "vout"],
                vdd="vdda",
                vss="gnda",
            )

        self.assertEqual(report["status"], "fail")
        self.assertIn("source_body_extracted_body_mismatch", report["issue_codes"])
        self.assertIn("extracted_body_collapses_to_power", report["issue_codes"])
        self.assertNotIn("extracted_body_collapses_to_signal", report["issue_codes"])

    def test_summarizes_terminal_alignment_for_mapped_fingers(self) -> None:
        instance = {
            "source_instance": "M12",
            "source_terminals": ["vout", "net050", "vdda", "vdda"],
            "extracted_devices": [
                {
                    "extracted_terminal_order": ["S", "G", "B", "D"],
                    "extracted_terminal_nets": ["vdda", "net050", "vdda", "vout"],
                },
                {
                    "extracted_terminal_order": ["S", "G", "B", "D"],
                    "extracted_terminal_nets": ["vdda", "anon#", "vdda", "vout"],
                },
            ],
        }

        summary = summarize_terminal_alignment(instance)

        self.assertEqual(summary["source_terminal_roles"], {"D": "vout", "G": "net050", "S": "vdda", "B": "vdda"})
        self.assertEqual(summary["role_extracted_nets"]["D"], ["vout"])
        self.assertEqual(summary["role_extracted_nets"]["G"], ["anon#", "net050"])
        self.assertEqual(summary["role_mismatch_counts"]["G"], 1)
        self.assertEqual(summary["total_terminal_mismatch_count"], 1)
        self.assertEqual(summary["missing_source_terminal_nets"], [])
        self.assertEqual(summary["unexpected_extracted_terminal_nets"], ["anon#"])

    def test_summarizes_terminal_alignment_missing_source_net(self) -> None:
        instance = {
            "source_instance": "M7",
            "source_terminals": ["net049", "Ib", "vdda", "vdda"],
            "extracted_devices": [
                {
                    "extracted_terminal_order": ["S", "G", "B", "D"],
                    "extracted_terminal_nets": ["a_740_n30#", "Ib", "vout", "vout"],
                },
            ],
        }

        summary = summarize_terminal_alignment(instance)

        self.assertEqual(summary["role_mismatch_counts"]["D"], 1)
        self.assertEqual(summary["role_mismatch_counts"]["S"], 1)
        self.assertEqual(summary["role_mismatch_counts"]["B"], 1)
        self.assertEqual(summary["missing_source_terminal_nets"], ["net049", "vdda"])
        self.assertEqual(summary["unexpected_extracted_terminal_nets"], ["a_740_n30#", "vout"])

    def test_diagnoses_terminal_topology_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            source = root / "case.sp"
            source.write_text(
                "\n".join(
                    [
                        "subckt demo vdda in out",
                        "M12 (out in vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1u",
                        "ends demo",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            bound = root / "case.bound"
            bound.write_text("1\n-600 -800 3000 1400\n", encoding="utf-8")
            run_log = root / "run.log"
            run_log.write_text("demo_M12 demo_M12 10000 2200 PLACEMENT\n", encoding="utf-8")
            magic_ext = root / "case.ext"
            magic_ext.write_text(
                'device msubckt sky130_fd_pr__pfet_01v8 2020 430 2021 431 '
                'l=200 w=100 "vdda" "wrong_gate" 400 0 "vdda" 0 0 "out" 200 2000,140\n',
                encoding="utf-8",
            )

            report = diagnose(
                source_netlist=source,
                bound_file=bound,
                magical_run_log=run_log,
                magic_ext=magic_ext,
                top_ports=["vdda", "in", "out"],
                vdd="vdda",
                vss="gnda",
            )

        self.assertEqual(report["terminal_mismatch_count"], 1)
        self.assertIn("source_extracted_terminal_topology_mismatch", report["issue_codes"])
        by_name = {item["source_instance"]: item for item in report["instances"]}
        self.assertEqual(by_name["M12"]["source_parameters"], {"l": "1u", "w": "1u"})
        self.assertEqual(by_name["M12"]["extracted_parameter_values"], {"l": ["200"], "w": ["100"]})

    def test_builds_terminal_mismatch_summary_for_top_offenders(self) -> None:
        instances = [
            {
                "source_instance": "M1",
                "source_terminals": ["out", "in", "vdda", "vdda"],
                "extracted_device_count": 2,
                "terminal_alignment": {
                    "role_mismatch_counts": {"D": 0, "G": 2, "S": 2, "B": 2},
                    "total_terminal_mismatch_count": 6,
                    "source_terminal_roles": {"D": "out", "G": "in", "S": "vdda", "B": "vdda"},
                    "role_extracted_nets": {
                        "D": ["out"],
                        "G": ["anon_gate#"],
                        "S": ["out"],
                        "B": ["out"],
                    },
                    "missing_source_terminal_nets": ["in", "vdda"],
                    "unexpected_extracted_terminal_nets": ["anon_gate#"],
                },
            },
            {
                "source_instance": "M2",
                "source_terminals": ["tail", "bias", "gnda", "gnda"],
                "extracted_device_count": 1,
                "terminal_alignment": {
                    "role_mismatch_counts": {"D": 1, "G": 0, "S": 1, "B": 1},
                    "total_terminal_mismatch_count": 3,
                    "source_terminal_roles": {"D": "tail", "G": "bias", "S": "gnda", "B": "gnda"},
                    "role_extracted_nets": {
                        "D": ["vout"],
                        "G": ["bias"],
                        "S": ["vout"],
                        "B": ["vout"],
                    },
                    "missing_source_terminal_nets": ["tail", "gnda"],
                    "unexpected_extracted_terminal_nets": ["vout"],
                },
            },
        ]

        summary = build_terminal_mismatch_summary(instances, limit=1)

        self.assertEqual(summary["total_terminal_mismatch_count"], 9)
        self.assertEqual(summary["role_mismatch_counts"], {"D": 1, "G": 2, "S": 3, "B": 3})
        self.assertEqual(len(summary["top_offending_instances"]), 1)
        offender = summary["top_offending_instances"][0]
        self.assertEqual(offender["source_instance"], "M1")
        self.assertEqual(offender["mismatched_roles"], ["G", "S", "B"])
        self.assertEqual(offender["role_mismatch_counts"], {"D": 0, "G": 2, "S": 2, "B": 2})
        self.assertEqual(offender["role_extracted_nets"]["S"], ["out"])

    def test_terminal_summary_separates_source_drain_swaps_from_hard_mismatches(self) -> None:
        instances = [
            {
                "source_instance": "M_ds_swap",
                "source_model": "sky130_fd_pr__nfet_01v8",
                "source_terminals": ["drain_net", "gate_net", "source_net", "gnda"],
                "extracted_device_count": 1,
                "terminal_alignment": {
                    "role_mismatch_counts": {"D": 1, "G": 0, "S": 1, "B": 0},
                    "total_terminal_mismatch_count": 2,
                    "source_terminal_roles": {
                        "D": "drain_net",
                        "G": "gate_net",
                        "S": "source_net",
                        "B": "gnda",
                    },
                    "role_extracted_nets": {
                        "D": ["source_net"],
                        "G": ["gate_net"],
                        "S": ["drain_net"],
                        "B": ["gnda"],
                    },
                    "missing_source_terminal_nets": [],
                    "unexpected_extracted_terminal_nets": [],
                },
            },
            {
                "source_instance": "M_hard",
                "source_model": "sky130_fd_pr__pfet_01v8",
                "source_terminals": ["out", "gate_net", "vdda", "vdda"],
                "extracted_device_count": 1,
                "terminal_alignment": {
                    "role_mismatch_counts": {"D": 0, "G": 1, "S": 1, "B": 1},
                    "total_terminal_mismatch_count": 3,
                    "source_terminal_roles": {
                        "D": "out",
                        "G": "gate_net",
                        "S": "vdda",
                        "B": "vdda",
                    },
                    "role_extracted_nets": {
                        "D": ["out"],
                        "G": ["anon_gate#"],
                        "S": ["out"],
                        "B": ["out"],
                    },
                    "missing_source_terminal_nets": ["gate_net", "vdda"],
                    "unexpected_extracted_terminal_nets": ["anon_gate#"],
                },
            },
        ]

        summary = build_terminal_mismatch_summary(instances, limit=2)

        self.assertEqual(summary["source_drain_equivalent_mismatch_count"], 2)
        self.assertEqual(summary["hard_gate_body_or_net_domain_mismatch_count"], 3)
        by_name = {item["source_instance"]: item for item in summary["top_offending_instances"]}
        self.assertTrue(by_name["M_ds_swap"]["source_drain_equivalent_only"])
        self.assertEqual(by_name["M_ds_swap"]["hard_mismatched_roles"], [])
        self.assertFalse(by_name["M_hard"]["source_drain_equivalent_only"])
        self.assertEqual(by_name["M_hard"]["hard_mismatched_roles"], ["G", "S", "B"])


if __name__ == "__main__":
    unittest.main()
