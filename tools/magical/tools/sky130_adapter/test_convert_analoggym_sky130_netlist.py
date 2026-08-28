#!/usr/bin/env python3
"""Tests for converting AnalogGym Sky130 netlists into MAGICAL-readable netlists."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path("tools/sky130_adapter/convert_analoggym_sky130_netlist.py")
PYTHON = sys.executable or "python3"


AMP_DFCFC2_MINI_NETLIST = """
.subckt Leung_DFCFC2_Pin_3 gnda vdda vinn vinp vout Ib
XM0 vout Ib vdda vdda sky130_fd_pr__pfet_01v8 l=L_M0 w='W_M0*1' nf=2 m='2*M_M0'
XM1 vout vinn gnda gnda sky130_fd_pr__nfet_01v8 l=L_M1 w=W_M1 nf=2 m=M_M1
XC0 vout net050 sky130_fd_pr__cap_mim_m3_1 W=30 L=30 MF=M_C0 m=M_C0
.ends Leung_DFCFC2_Pin_3
"""


AMP_DFCFC2_MINI_VARS = """
.param W_M0=1.5
.param L_M0=1.0
.param M_M0=4
.param W_M1=2.0
.param L_M1=0.5
.param M_M1=3
.param M_C0=10
"""


class ConvertAnalogGymSky130NetlistTest(unittest.TestCase):
    def test_block_policy_reports_unsupported_mim_capacitor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "block",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("sky130_fd_pr__cap_mim_m3_1", result.stderr + result.stdout)
        self.assertIn("unsupported", result.stderr.lower() + result.stdout.lower())

    def test_omit_with_report_policy_writes_mos_only_magical_netlist_and_records_omitted_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "omit-with-report",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("subckt Leung_DFCFC2_Pin_3 gnda vdda vinn vinp vout Ib", converted)
        self.assertIn("M0 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=8 nf=2", converted)
        self.assertIn("M1 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=3 nf=2", converted)
        self.assertNotIn("XC0", converted)
        self.assertIn("sky130_fd_pr__cap_mim_m3_1", conversion_report)
        self.assertIn("omitted_instances", conversion_report)

    def test_map_mim_policy_writes_cfmom_2t_proxy_and_records_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "map-mim-to-cfmom-2t",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("C0 (vout net050) cfmom_2t", converted)
        self.assertIn("nr=10", converted)
        self.assertIn("lr=30u", converted)
        self.assertIn("w=70n s=70n stm=2 spm=6 multi=10 ftip=140n", converted)
        self.assertIn('"mapped_instances"', conversion_report)
        self.assertIn('"source_model": "sky130_fd_pr__cap_mim_m3_1"', conversion_report)
        self.assertIn('"target_model": "cfmom_2t"', conversion_report)
        self.assertIn('"mapping_status": "needs_validation"', conversion_report)

    def test_collapse_nf_multi_policy_folds_mos_total_width_for_magical_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "omit-with-report",
                    "--mos-fold-policy",
                    "collapse-nf-multi",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("M0 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=12u multi=1 nf=1", converted)
        self.assertIn("M1 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=6u multi=1 nf=1", converted)
        self.assertIn('"mos_fold_policy": "collapse-nf-multi"', conversion_report)
        self.assertIn('"folded_width_um": 12.0', conversion_report)
        self.assertIn('"original_nf": 2.0', conversion_report)
        self.assertIn('"original_multi": 8.0', conversion_report)

    def test_force_nf1_policy_avoids_multifinger_pcell_without_widening_device(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "omit-with-report",
                    "--mos-fold-policy",
                    "force-nf1",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("M0 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=8 nf=1", converted)
        self.assertIn("M1 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=3 nf=1", converted)
        self.assertIn('"mos_fold_policy": "force-nf1"', conversion_report)
        self.assertIn('"original_nf": 2.0', conversion_report)
        self.assertIn('"forced_nf": 1.0', conversion_report)

    def test_expand_nf_multi_policy_materializes_parallel_nf1_primitives(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "omit-with-report",
                    "--mos-fold-policy",
                    "expand-nf-multi",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("M0_nf1_0 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=1 nf=1", converted)
        self.assertIn("M0_nf1_15 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=1 nf=1", converted)
        self.assertNotIn("M0 (vout Ib vdda vdda)", converted)
        self.assertIn("M1_nf1_0 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=1 nf=1", converted)
        self.assertIn("M1_nf1_5 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=1 nf=1", converted)
        self.assertIn('"mos_fold_policy": "expand-nf-multi"', conversion_report)
        self.assertIn('"expanded_instance_count": 16', conversion_report)
        self.assertIn('"expanded_instance_count": 6', conversion_report)
        self.assertIn('"target_nf": 1.0', conversion_report)
        self.assertIn('"target_multi": 1.0', conversion_report)

    def test_expand_nf_keep_multi_policy_materializes_nf_copies_without_expanding_multi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "amp_dfcfc2.sp"
            vars_path = root / "amp_dfcfc2_vars.spice"
            output_netlist = root / "amp_dfcfc2_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(AMP_DFCFC2_MINI_NETLIST, encoding="utf-8")
            vars_path.write_text(AMP_DFCFC2_MINI_VARS, encoding="utf-8")

            result = subprocess.run(
                [
                    PYTHON,
                    str(SCRIPT),
                    "--input",
                    str(input_netlist),
                    "--vars",
                    str(vars_path),
                    "--output",
                    str(output_netlist),
                    "--report",
                    str(report),
                    "--unsupported-cap-policy",
                    "omit-with-report",
                    "--mos-fold-policy",
                    "expand-nf-keep-multi",
                ],
                cwd=Path(__file__).resolve().parents[2],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            converted = output_netlist.read_text(encoding="utf-8")
            conversion_report = report.read_text(encoding="utf-8")

        self.assertIn("M0_nf1_0 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=8 nf=1", converted)
        self.assertIn("M0_nf1_1 (vout Ib vdda vdda) sky130_fd_pr__pfet_01v8 l=1u w=1.5u multi=8 nf=1", converted)
        self.assertNotIn("M0_nf1_2", converted)
        self.assertIn("M1_nf1_0 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=3 nf=1", converted)
        self.assertIn("M1_nf1_1 (vout vinn gnda gnda) sky130_fd_pr__nfet_01v8 l=500n w=2u multi=3 nf=1", converted)
        self.assertNotIn("M1_nf1_2", converted)
        self.assertIn('"mos_fold_policy": "expand-nf-keep-multi"', conversion_report)
        self.assertIn('"expanded_instance_count": 2', conversion_report)
        self.assertIn('"target_nf": 1.0', conversion_report)
        self.assertIn('"target_multi": 8.0', conversion_report)


    def test_smc_mos_only_conversion_handles_no_nf_and_omits_behavioral_cap_and_current_source(self) -> None:
        """SMC has no `nf=` param and has behavioral C + I elements. Must handle all three."""
        from convert_analoggym_sky130_netlist import convert
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            input_netlist = root / "fan_smc_pin_3.sp"
            vars_path = root / "fan_smc_pin_3_vars.txt"
            output_netlist = root / "fan_smc_pin_3_magical.sp"
            report = root / "conversion_report.json"
            input_netlist.write_text(
                ".subckt fan_smc_pin_3 gnda vdda vinn vinp vout\n"
                "xm0 net013 net013 VDDA VDDA sky130_fd_pr__pfet_01v8 "
                "l='L_BIASCM' w='W_BIASCM' m='M_BIASCM'\n"
                "xm8 DM_2 VINN net31 net31 sky130_fd_pr__pfet_01v8 "
                "l='L_DIFF' w='W_DIFF*1' m='M_DIFF'\n"
                "xm15 VOUTN VB3 DM_2 GNDA sky130_fd_pr__nfet_01v8 "
                "l='L_TAIL' w='W_TAIL*1' m='4*M_TAIL'\n"
                "I0 net013 GNDA 'CURRENT_0_BIAS'\n"
                "C0 net050 VOUT 'CAPACITOR_0'\n"
                ".ends fan_smc_pin_3\n",
                encoding="utf-8",
            )
            vars_path.write_text(
                ".PARAM\n"
                "+ L_BIASCM=1 W_BIASCM=1 M_BIASCM=16\n"
                "+ L_DIFF=1 W_DIFF=1 M_DIFF=4\n"
                "+ L_TAIL=1 W_TAIL=1 M_TAIL=4\n"
                "+ CAPACITOR_0=5p CURRENT_0_BIAS=60u\n",
                encoding="utf-8",
            )

            try:
                report_dict = convert(input_netlist, vars_path, output_netlist, report, "omit-with-report")
            except Exception as e:
                self.fail(f"convert() raised: {e}")

            converted = output_netlist.read_text(encoding="utf-8")
            self.assertIn("M0 (net013 net013 VDDA VDDA) sky130_fd_pr__pfet_01v8 l=1u w=1u multi=16 nf=1", converted)
            self.assertIn("M8 (DM_2 VINN net31 net31) sky130_fd_pr__pfet_01v8 l=1u w=1u multi=4 nf=1", converted)
            self.assertIn("M15 (VOUTN VB3 DM_2 GNDA) sky130_fd_pr__nfet_01v8 l=1u w=1u multi=16 nf=1", converted)
            self.assertIn("C0 (net050 VOUT) cfmom_2t", converted)  # behavioral cap mapped
            self.assertNotIn("I0", converted)  # current source omitted
            self.assertIn("omitted_instances", str(report_dict))
            omitted_count = len(report_dict.get("omitted_instances", []))
            self.assertEqual(omitted_count, 1)


if __name__ == "__main__":
    unittest.main()
