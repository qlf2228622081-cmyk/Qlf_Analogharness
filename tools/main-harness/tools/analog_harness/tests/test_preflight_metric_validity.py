#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.config import HarnessConfig, load_harness_config
from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.models import CompiledCandidate, EvidencePacket
from tools.analog_harness.preflight import run_smcnr_preflight
from tools.analog_harness.sim import AnalogGymTemplateSimulator, SimulationCorner
from tools.analog_harness.sim_templates.analoggym_amplifier import (
    AnalogGymAmplifierSimulationTemplate,
)
from tools.analog_harness.spice import SpiceCandidateCompiler


class PreflightAndMetricValidityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_harness_config(
            "tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml"
        )
        self.legalizer = SizingLegalizer(self.config.variables)
        fixture = json.loads(
            Path(
                "tools/analog_harness/reproduction_inputs/cand_0031.source_state.json"
            ).read_text(encoding="utf-8")
        )
        self.values = self.legalizer.legalize_values(fixture["values"])

    def _compile(self, root: Path):
        return SpiceCandidateCompiler(self.config, self.legalizer).compile(
            "cand_0001",
            self.values,
            self.legalizer.values_to_normalized(self.values),
            run_dir=root,
        )

    def test_preflight_records_three_netlist_hashes_and_overlay_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            compiled = self._compile(Path(tmpdir))
            report = run_smcnr_preflight(
                self.config,
                compiled,
                model_bin_checker=lambda _compiled: (True, "mapped"),
            )
            self.assertEqual(report.status, "pass")
            self.assertEqual(
                set(report.artifact_hashes),
                {"source_netlist", "compiled_netlist", "physical_projection"},
            )
            self.assertEqual(report.passive_overlay_manifest["verification_scope"], "hybrid_passive_overlay")
            self.assertEqual(report.passive_overlay_manifest["source_passive_count"], 2)

    def test_preflight_rejects_off_grid_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            compiled = self._compile(Path(tmpdir))
            compiled.values["load_nmos_l"] = 10.03
            report = run_smcnr_preflight(
                self.config,
                compiled,
                model_bin_checker=lambda _compiled: (True, "mapped"),
            )
            self.assertEqual(report.status, "fail")
            self.assertIn("parameter_off_grid:load_nmos_l", report.issue_codes)

    def test_preflight_rejects_unknown_device_and_port_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            compiled = self._compile(Path(tmpdir))
            text = compiled.netlist_path.read_text(encoding="utf-8")
            text = text.replace(
                ".subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias vout",
                ".subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias VDDA",
            ).replace("nch_mac", "unsupported_nch", 1)
            compiled.netlist_path.write_text(text, encoding="utf-8")
            report = run_smcnr_preflight(
                self.config,
                compiled,
                model_bin_checker=lambda _compiled: (True, "mapped"),
            )
            self.assertEqual(report.status, "fail")
            self.assertIn("port_conflict", report.issue_codes)
            self.assertIn("unsupported_device", report.issue_codes)

    def test_preflight_rejects_model_bin_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            compiled = self._compile(Path(tmpdir))
            report = run_smcnr_preflight(
                self.config,
                compiled,
                model_bin_checker=lambda _compiled: (False, "no compatible pfet bin"),
            )
            self.assertEqual(report.status, "fail")
            self.assertIn("model_bin_unavailable", report.issue_codes)

    def test_no_unity_crossing_only_reports_bounds_and_invalidity(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        with tempfile.TemporaryDirectory() as tmpdir:
            sim_dir = Path(tmpdir)
            (sim_dir / f"{self.config.top_cell}_ACDC_SWEEP").write_text(
                "1 20 1 -100\n10 10 10 -110\n100 3 100 -120\n",
                encoding="utf-8",
            )
            metrics = simulator._parse_metrics(sim_dir, self.values)
            self.assertNotIn("GBW", metrics)
            self.assertNotIn("phase_margin", metrics)
            self.assertEqual(metrics["GBW_lower_bound"], 100.0)
            validity = simulator._metric_validity(metrics, status="pass")
            self.assertFalse(validity["GBW"]["valid"])
            self.assertEqual(validity["GBW"]["reason"], "no_unity_gain_crossing")
            self.assertFalse(validity["phase_margin"]["valid"])

    def test_negative_open_loop_phase_converts_to_valid_phase_margin(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        with tempfile.TemporaryDirectory() as tmpdir:
            sim_dir = Path(tmpdir)
            (sim_dir / f"{self.config.top_cell}_ACDC_SWEEP").write_text(
                "1 20 1 -30\n10 -20 10 -50\n",
                encoding="utf-8",
            )

            metrics = simulator._parse_metrics(sim_dir, self.values)
            validity = simulator._metric_validity(metrics, status="pass")

        self.assertIn("GBW", metrics)
        self.assertAlmostEqual(metrics["phase_at_unity_raw_deg"], -40.0)
        self.assertAlmostEqual(metrics["phase_margin"], 140.0)
        self.assertTrue(validity["phase_margin"]["valid"])

    def test_phase_margin_outside_range_is_invalid_after_conversion(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        with tempfile.TemporaryDirectory() as tmpdir:
            sim_dir = Path(tmpdir)
            (sim_dir / f"{self.config.top_cell}_ACDC_SWEEP").write_text(
                "1 20 1 -190\n10 -20 10 -210\n",
                encoding="utf-8",
            )

            metrics = simulator._parse_metrics(sim_dir, self.values)
            validity = simulator._metric_validity(metrics, status="pass")

        self.assertAlmostEqual(metrics["phase_at_unity_raw_deg"], -200.0)
        self.assertNotIn("phase_margin", metrics)
        self.assertFalse(validity["phase_margin"]["valid"])
        self.assertEqual(validity["phase_margin"]["reason"], "phase_margin_outside_range")

    def test_amplifier_template_writes_converted_phase_margin(self) -> None:
        amplifier_config = HarnessConfig(
            path=self.config.path,
            data={
                **self.config.data,
                "ports": {
                    "vdd": "vdda",
                    "vss": "gnda",
                    "inputs": {"negative": "vinn", "positive": "vinp"},
                    "output": "vout",
                },
            },
        )
        deck = AnalogGymAmplifierSimulationTemplate(amplifier_config).render_acdc(
            top_cell=self.config.top_cell,
            subckt_name=self.config.top_cell,
            subckt_ports=["gnda", "vdda", "vinn", "vinp", "vout"],
            include_block='.include "candidate.sp"',
            values=self.values,
            vdd=1.8,
            temp_c=27.0,
            vcm=0.45,
            ac_stop_hz=1.0e9,
        )

        self.assertIn("meas ac phase_at_unity find vp(vout) when vdb(vout)=0", deck)
        self.assertIn("let phase_margin = 180 + phase_at_unity", deck)

    def test_nonsettling_two_edge_transient_reports_lower_bound_and_invalidity(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        with tempfile.TemporaryDirectory() as tmpdir:
            sim_dir = Path(tmpdir)
            (sim_dir / f"{self.config.top_cell}_Tran").write_text(
                "0 0.3 0 0.3\n"
                "1e-6 0.3 1e-6 0.3\n"
                "1.001e-6 0.32 1.001e-6 0.5\n"
                "2e-6 0.4 2e-6 0.5\n"
                "5e-6 0.6 5e-6 0.5\n"
                "10e-6 0.4 10e-6 0.5\n"
                "11e-6 0.4 11e-6 0.3\n"
                "12e-6 0.6 12e-6 0.3\n"
                "13e-6 0.5 13e-6 0.3\n",
                encoding="utf-8",
            )

            metrics = simulator._parse_metrics(sim_dir, self.values)
            validity = simulator._metric_validity(metrics, status="pass")

        self.assertAlmostEqual(metrics["settlingTime_lower_bound"], 3e-6)
        self.assertNotIn("settlingTime", metrics)
        self.assertFalse(validity["settlingTime"]["valid"])
        self.assertEqual(
            validity["settlingTime"]["reason"],
            "not_settled_in_simulation_window",
        )

    def test_pvt_summary_does_not_promote_metric_valid_in_only_one_corner(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            compiled = CompiledCandidate(
                candidate_id="cand_0001",
                candidate_dir=root,
                case_dir=root / "case",
                out_dir=root / "layout",
                netlist_path=root / "source.sp",
                config_path=self.config.path,
                action_normalized=[],
                values=self.values,
                assignments={},
            )
            valid_corner = EvidencePacket(
                candidate_id="cand_0001",
                stage="pvt_corner",
                fidelity="E4",
                status="pass",
                verification_scope="mos_only_projection",
                metrics={"dcgain": 140.0, "phase_margin": 70.0, "settlingTime": 0.5e-6},
                metric_validity={
                    "dcgain": {"valid": True, "reason": "measured"},
                    "phase_margin": {"valid": True, "reason": "measured"},
                    "settlingTime": {"valid": True, "reason": "measured"},
                },
            )
            invalid_corner = EvidencePacket(
                candidate_id="cand_0001",
                stage="pvt_corner",
                fidelity="E4",
                status="pass",
                verification_scope="mos_only_projection",
                metrics={
                    "dcgain": 130.0,
                    "phase_at_unity_raw_deg": -200.0,
                    "settlingTime_lower_bound": 2e-6,
                },
                metric_validity={
                    "dcgain": {"valid": True, "reason": "measured"},
                    "phase_margin": {
                        "valid": False,
                        "reason": "phase_margin_outside_range",
                    },
                    "settlingTime": {
                        "valid": False,
                        "reason": "not_settled_in_simulation_window",
                    },
                },
            )
            packet = simulator._pvt_packet(
                compiled,
                [SimulationCorner("tt"), SimulationCorner("ss")],
                [valid_corner, invalid_corner],
            )

        self.assertEqual(packet.metrics["dcgain"], 130.0)
        self.assertNotIn("phase_margin", packet.metrics)
        self.assertNotIn("settlingTime", packet.metrics)
        self.assertFalse(packet.metric_validity["phase_margin"]["valid"])
        self.assertEqual(packet.metric_validity["phase_margin"]["reason"], "pvt_corner_metric_invalid")
        self.assertEqual(packet.metric_validity["settlingTime"]["reason"], "pvt_corner_metric_invalid")

    def test_runtime_failure_does_not_mark_partial_metrics_valid(self) -> None:
        simulator = AnalogGymTemplateSimulator(self.config)
        validity = simulator._metric_validity({"dcgain": 20.0}, status="fail")
        self.assertFalse(validity["dcgain"]["valid"])
        self.assertEqual(validity["dcgain"]["reason"], "simulation_runtime_failure")


if __name__ == "__main__":
    unittest.main()
