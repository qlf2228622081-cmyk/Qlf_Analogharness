#!/usr/bin/env python3
"""Tests for LVS decomposition diagnostics."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path("tools/sky130_adapter/diagnose_lvs_decomposition.py")


class DiagnoseLvsDecompositionTest(unittest.TestCase):
    def test_reports_power_short_missing_port_and_missing_cap_proxy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt top gnda vdda vin vout",
                        "X0 vout vin gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        "C0 vout vin cfmom_2t nr=15",
                        ".ends top",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(
                "\n".join(
                    [
                        ".subckt top_flat vdda vin vout",
                        "X1 vout vin vdda vdda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            log.write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(diagnosis["status"], "fail")
        self.assertIn("power_ground_short", diagnosis["issue_codes"])
        self.assertIn("top_port_short", diagnosis["issue_codes"])
        self.assertIn("missing_extracted_ports", diagnosis["issue_codes"])
        self.assertIn("missing_extracted_capacitor_proxy", diagnosis["issue_codes"])
        self.assertEqual(diagnosis["missing_extracted_ports"], ["gnda"])
        self.assertEqual(diagnosis["source_device_counts"]["cfmom_2t"], 1)
        self.assertEqual(diagnosis["extracted_device_counts"].get("cfmom_2t", 0), 0)

    def test_reports_non_power_top_port_short_and_route_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            route_report = root / "route_report.json"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt top gnda vdda vout",
                        "X0 vout vdda gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends top",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(".subckt top_flat vout\n.ends\n", encoding="utf-8")
            log.write_text(
                'Warning:  Ports "vout" and "vdda" are electrically shorted.\n',
                encoding="utf-8",
            )
            route_report.write_text(
                json.dumps(
                    {
                        "status": "completed_with_route_warnings",
                        "failed_route_nets": [],
                        "last_unrouted_nets": ["net31"],
                        "final_flow_allowed": False,
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--route-report",
                    str(route_report),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertIn("top_port_short", diagnosis["issue_codes"])
        self.assertNotIn("power_ground_short", diagnosis["issue_codes"])
        self.assertIn("route_not_final", diagnosis["issue_codes"])
        self.assertEqual(diagnosis["top_port_short_warnings"], [{"net_a": "vout", "net_b": "vdda"}])
        self.assertEqual(diagnosis["route_status"], "completed_with_route_warnings")

    def test_reports_body_domain_mismatch_by_device_model(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt amp gnda vdda",
                        "Xn0 out in gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        "Xp0 out in vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        ".ends amp",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(
                "\n".join(
                    [
                        ".subckt amp_flat vdda",
                        "Xn0 out in vdda vdda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        "Xp0 out in vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        ".ends",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            log.write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertIn("body_domain_mismatch", diagnosis["issue_codes"])
        self.assertEqual(
            diagnosis["body_domain_mismatches"],
            [
                {
                    "model": "sky130_fd_pr__nfet_01v8",
                    "source_body_nets": {"gnda": 1},
                    "extracted_body_nets": {"vdda": 1},
                }
            ],
        )
        self.assertEqual(diagnosis["source_body_nets"]["sky130_fd_pr__pfet_01v8"], {"vdda": 1})
        self.assertEqual(diagnosis["extracted_body_nets"]["sky130_fd_pr__pfet_01v8"], {"vdda": 1})

    def test_reports_internal_body_net_connectivity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt pmos_internal_body gnda vdda vin vout",
                        "X0 net31 vin vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X1 vout vin net31 net31 sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X2 vout vin gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends pmos_internal_body",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(
                "\n".join(
                    [
                        ".subckt pmos_internal_body_flat gnda vdda vin vout",
                        "X0 a_55_10# vin vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X1 vout vin w_325_n115# w_325_n115# sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X2 vout vin gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            log.write_text("", encoding="utf-8")

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertIn("internal_body_net_connectivity_mismatch", diagnosis["issue_codes"])
        self.assertEqual(
            diagnosis["internal_body_net_mismatches"],
            [
                {
                    "model": "sky130_fd_pr__pfet_01v8",
                    "source_body_net": "net31",
                    "source_body_terminal_count": 1,
                    "source_non_body_terminal_count": 2,
                    "source_terminal_counts": {"D": 1, "S": 1, "B": 1},
                    "extracted_body_terminal_count_for_same_name": 0,
                }
            ],
        )

    def test_allows_internal_body_net_rename_when_terminal_roles_match(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt pmos_internal_body gnda vdda vin vout",
                        "X0 net31 vin vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X1 vout vin net31 net31 sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X2 vout vin gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends pmos_internal_body",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(
                "\n".join(
                    [
                        ".subckt pmos_internal_body_flat gnda vdda vin vout",
                        "X0 w_325_n115# vin vdda vdda sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X1 vout vin w_325_n115# w_325_n115# sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        "X2 vout vin gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        ".ends",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            log.write_text("", encoding="utf-8")

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(diagnosis["status"], "pass")
        self.assertNotIn("body_domain_mismatch", diagnosis["issue_codes"])
        self.assertNotIn("internal_body_net_connectivity_mismatch", diagnosis["issue_codes"])
        self.assertEqual(diagnosis["internal_body_net_mismatches"], [])

    def test_reports_magic_ext_substrate_and_equiv_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            ext = root / "top_flat.ext"
            output = root / "diagnosis.json"

            source.write_text(
                ".subckt top gnda vdda\n"
                "X0 out in gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15\n"
                ".ends top\n",
                encoding="utf-8",
            )
            extracted.write_text(
                ".subckt top_flat vdda\n"
                "X0 out in vdda vdda sky130_fd_pr__nfet_01v8 w=1 l=0.15\n"
                ".ends\n",
                encoding="utf-8",
            )
            log.write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )
            ext.write_text(
                'substrate "vdda" 0 0 2020 4235 m5 0 0\n'
                'equiv "vdda" "gnda"\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--magic-ext",
                    str(ext),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertIn("substrate_power_domain_conflict", diagnosis["issue_codes"])
        self.assertEqual(diagnosis["magic_ext_substrate_nets"], ["vdda"])
        self.assertEqual(diagnosis["magic_ext_equiv_pairs"], [{"net_a": "vdda", "net_b": "gnda"}])

    def test_reports_psub_route_and_magic_substrate_disagreement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            magic_log = root / "magic_extract.log"
            magical_run_log = root / "run_top_trial.log"
            magical_gr = root / "top.gr"
            ext = root / "top_flat.ext"
            output = root / "diagnosis.json"

            source.write_text(
                ".subckt top gnda vdda\n"
                "X0 out in gnda gnda sky130_fd_pr__nfet_01v8 w=1 l=0.15\n"
                ".ends top\n",
                encoding="utf-8",
            )
            extracted.write_text(
                ".subckt top_flat vdda\n"
                "X0 out in vdda vdda sky130_fd_pr__nfet_01v8 w=1 l=0.15\n"
                ".ends\n",
                encoding="utf-8",
            )
            magic_log.write_text(
                'Warning:  Ports "vdda" and "gnda" are electrically shorted.\n',
                encoding="utf-8",
            )
            magical_run_log.write_text(
                "addPin sub 10 True False\n"
                "addShape2Pin psub shape 5 -2100 -1700 37300 -1500\n"
                "addNet netname gnda width 1000 cuts 4 isPower True rows 2 cols 2\n"
                "addPin2Net pubs ver 10 0\n",
                encoding="utf-8",
            )
            magical_gr.write_text(
                "gridStep 200\n"
                "Offset -1000 -3000\n"
                "symAxis 10200\n"
                "gnda 10 6 -1050 -850 18650 -750 1 0\n"
                "vdda 11 6 -300 20375 20700 22175 1 1\n",
                encoding="utf-8",
            )
            ext.write_text(
                'substrate "vdda" 0 0 2020 4235 m5 0 0\n'
                'equiv "vdda" "gnda"\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(magic_log),
                    "--magic-ext",
                    str(ext),
                    "--magical-run-log",
                    str(magical_run_log),
                    "--magical-gr",
                    str(magical_gr),
                    "--vdd",
                    "vdda",
                    "--vss",
                    "gnda",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertIn("psub_magic_substrate_disagreement", diagnosis["issue_codes"])
        self.assertEqual(
            diagnosis["magical_psub_route_evidence"],
            [
                {
                    "net": "gnda",
                    "pin_index": 10,
                    "db_layer": 6,
                    "router_layer": 5,
                    "shape": [-1050, -850, 18650, -750],
                }
            ],
        )

    def test_passes_when_ports_devices_and_log_are_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.spice"
            extracted = root / "extracted.spice"
            log = root / "magic_extract.log"
            output = root / "diagnosis.json"

            source.write_text(
                "\n".join(
                    [
                        ".subckt inv A Y VPWR VGND",
                        "X0 Y A VGND VGND sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        "X1 Y A VPWR VPWR sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        ".ends inv",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            extracted.write_text(
                "\n".join(
                    [
                        ".subckt inv_flat A Y VPWR VGND",
                        "X0 Y A VGND VGND sky130_fd_pr__nfet_01v8 w=1 l=0.15",
                        "X1 Y A VPWR VPWR sky130_fd_pr__pfet_01v8 w=2 l=0.15",
                        ".ends",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            log.write_text("Extraction complete.\n", encoding="utf-8")

            result = subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--source",
                    str(source),
                    "--extracted",
                    str(extracted),
                    "--magic-log",
                    str(log),
                    "--vdd",
                    "VPWR",
                    "--vss",
                    "VGND",
                    "--output",
                    str(output),
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            diagnosis = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(diagnosis["status"], "pass")
        self.assertEqual(diagnosis["issue_codes"], [])
        self.assertEqual(diagnosis["missing_extracted_ports"], [])


if __name__ == "__main__":
    unittest.main()
