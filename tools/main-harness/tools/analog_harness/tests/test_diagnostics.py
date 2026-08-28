#!/usr/bin/env python3
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.diagnostics import (
    build_pex_graph,
    classify_netgen_lvs,
    evaluate_post_sim_gate,
    parse_magic_drc,
)


SOURCE = """.subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias vout
xm0 outp vin ibias vdda pch_mac l=1u w=2u
xm1 vout vip gnda gnda nch_mac l=1u w=2u
.ends SMCNR_SE_2st_AMP
"""


class PhysicalDiagnosticsTest(unittest.TestCase):
    def test_drc_requires_consistent_global_and_all_cell_counts(self) -> None:
        clean = parse_magic_drc(
            "Total DRC errors found: 0\nCell top has 0 error tiles\n"
        )
        self.assertEqual(clean["status"], "pass")
        conflict = parse_magic_drc(
            "Total DRC errors found: 0\nCell top has 2 error tiles\n"
        )
        self.assertEqual(conflict["status"], "unknown")
        self.assertEqual(conflict["reason_code"], "drc_count_conflict")
        missing = parse_magic_drc("Cell top has 0 error tiles\n")
        self.assertEqual(missing["status"], "unknown")

    def test_lvs_failure_taxonomy(self) -> None:
        cases = {
            "Circuits match uniquely.\n": "match",
            "Device count mismatch after property merge\n": "device_mismatch",
            "Net count mismatch: networks do not match\n": "network_mismatch",
            "Port mismatch at vout\n": "port_mismatch",
            "Model sky130_fd_pr__nfet mismatch\n": "model_mismatch",
            "Magic extraction failed; no extracted netlist\n": "extraction_failure",
            "unstructured log without verdict\n": "parse_failure",
        }
        for text, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(classify_netgen_lvs(text)["classification"], expected)

    def test_pex_graph_rejects_anonymous_critical_mos_node(self) -> None:
        extracted = """.subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias vout
xm0 a_123 vin ibias vdda sky130_fd_pr__pfet_01v8 l=1u w=2u
xm1 vout vip gnda gnda sky130_fd_pr__nfet_01v8 l=1u w=2u
c0 vout gnda 1f
.ends
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            pex = root / "pex.spice"
            source.write_text(SOURCE, encoding="utf-8")
            pex.write_text(extracted, encoding="utf-8")
            report = build_pex_graph("cand_0001", pex, source)
            self.assertEqual(report["status"], "fail")
            self.assertIn("anonymous_critical_node", report["reason_codes"])

    def test_pex_graph_accepts_complete_mapped_graph_and_gate(self) -> None:
        extracted = """.subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias vout
xm0 outp vin ibias vdda sky130_fd_pr__pfet_01v8 l=1u w=2u
xm1 vout vip gnda gnda sky130_fd_pr__nfet_01v8 l=1u w=2u
r0 outp gnda 10k
c0 vout gnda 1f
.ends
"""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            pex = root / "pex.spice"
            source.write_text(SOURCE, encoding="utf-8")
            pex.write_text(extracted, encoding="utf-8")
            report = build_pex_graph("cand_0001", pex, source)
            self.assertEqual(report["status"], "pass")
            gate = evaluate_post_sim_gate(
                drc={"status": "pass", "global_count": 0},
                lvs={"classification": "match"},
                pex=report,
                mos_geometry={"status": "match"},
                passive_overlay={"status": "complete"},
            )
            self.assertTrue(gate["allowed"])

    def test_gate_blocks_lvs_pex_geometry_or_overlay_failure(self) -> None:
        gate = evaluate_post_sim_gate(
            drc={"status": "pass", "global_count": 0},
            lvs={"classification": "network_mismatch"},
            pex={"status": "fail"},
            mos_geometry={"status": "mismatch"},
            passive_overlay={"status": "missing"},
        )
        self.assertFalse(gate["allowed"])
        self.assertEqual(
            set(gate["reason_codes"]),
            {
                "lvs_not_match",
                "pex_graph_incomplete",
                "mos_geometry_mismatch",
                "passive_overlay_incomplete",
            },
        )


if __name__ == "__main__":
    unittest.main()
