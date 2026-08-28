#!/usr/bin/env python3
from __future__ import annotations

import json
import os
from contextlib import redirect_stderr
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.analog_harness.archive import KnowledgeTransferArchive
from tools.analog_harness.config import load_harness_config
from tools.analog_harness.frontend import FrontEndResultLoader
from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.optimizer import AnalogGymGRPOAdapter


class FrontendArchiveTest(unittest.TestCase):
    def test_archive_dir_allows_environment_override_for_isolated_smoke_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            archive = KnowledgeTransferArchive(load_harness_config(harness))
            overridden = root / "isolated-smoke-archive"

            with patch.dict(os.environ, {"ANALOG_HARNESS_ARCHIVE_DIR": str(overridden)}):
                self.assertEqual(archive.archive_dir, overridden)

    def test_optimizer_warns_and_falls_back_when_grpo_backend_is_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            config.data["optimizer"]["repository"] = str(root / "missing-AnalogGym-Opt")
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            stderr = StringIO()

            with redirect_stderr(stderr):
                optimizer.initialize({}, [])
                proposal = optimizer.propose({}, 1)[0]

            warning = "GRPO backend unavailable; using fallback proposal mode."
            self.assertIn(warning, stderr.getvalue())
            self.assertEqual(optimizer.backend_status["warning"], warning)
            self.assertEqual(
                optimizer.backend_status["optimizer_repository"],
                str((root / "missing-AnalogGym-Opt").resolve()),
            )
            self.assertEqual(proposal.metadata["proposal_mode"], "cold_start_grpo_contract")
            self.assertEqual(proposal.metadata["optimizer_backend"], "random")
            self.assertEqual(proposal.metadata["backend_version"], "unknown")
            self.assertIsNone(proposal.metadata["checkpoint"])
            self.assertTrue(proposal.metadata["fallback_occurred"])
            self.assertIn("AnalogGym root not found", proposal.metadata["fallback_reason"])

    def test_frontend_loader_prefers_existing_candidate_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            frontend_dir = root / "frontend" / "cand_0001"
            frontend_dir.mkdir(parents=True)
            (frontend_dir / "state.json").write_text(
                json.dumps(
                    {
                        "candidate_id": "cand_0001",
                        "values": {"m0_w": 3.0},
                        "reward": 0.2,
                        "closure_level": "L1_pre_layout_nominal",
                    }
                ),
                encoding="utf-8",
            )
            harness = self._write_config(root, source, config_json, frontend_dir.parent)
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)

            proposals = FrontEndResultLoader(config, legalizer).proposals([])

            self.assertEqual(len(proposals), 1)
            self.assertEqual(proposals[0].source, "frontend_result")
            self.assertEqual(proposals[0].values["m0_w"], 3.0)
            self.assertIn("frontend_origin_id", proposals[0].metadata)

    def test_archive_writes_warm_start_bank_and_feedback_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            archive = KnowledgeTransferArchive(config)

            archived = archive.consider(
                {
                    "candidate_id": "cand_0001",
                    "design_id": "test_amp",
                    "top_cell": "amp",
                    "values": {"m0_w": 3.0},
                    "reward": 0.1,
                    "closure_level": "L1_pre_layout_nominal",
                    "performance_feasible": True,
                    "verification_scope": "mos_only_projection",
                    "evidence": [
                        {"fidelity": "E0", "stage": "pre_sim", "status": "pass", "metrics": {"dcgain": 80}},
                        {
                            "fidelity": "E2P",
                            "stage": "passive_aware_lvs",
                            "status": "unsupported",
                            "artifacts": {"passive_integrity_report": str(root / "passive.md")},
                            "physical_feedback": {
                                "passive_aware_reason": "native passive extraction is not proven"
                            },
                        },
                    ],
                }
            )

            self.assertTrue(archived)
            self.assertTrue((root / "archive" / "warm_start_bank.json").is_file())
            self.assertTrue((root / "archive" / "proxy_feedback_dataset.jsonl").is_file())
            records = archive.warm_start_records()
            self.assertEqual(records[0]["values"]["m0_w"], 3.0)
            self.assertEqual(records[0]["circuit_kind"], "ota")
            self.assertEqual(
                records[0]["failure_categories"],
                ["passive_aware_lvs:unsupported", "passive_aware_not_proven"],
            )
            feedback = json.loads((root / "archive" / "proxy_feedback_dataset.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(feedback["design_id"], "test_amp")
            self.assertEqual(feedback["circuit_kind"], "ota")
            self.assertEqual(
                feedback["artifact_refs"]["passive_aware_lvs"]["passive_integrity_report"],
                str(root / "passive.md"),
            )

    def test_archive_keeps_infeasible_feedback_out_of_warm_start_bank(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            archive = KnowledgeTransferArchive(config)

            archived = archive.consider(
                {
                    "candidate_id": "cand_bad",
                    "values": {"m0_w": 2.0},
                    "reward": 0.5,
                    "closure_level": "L5_post_layout_nominal",
                    "performance_feasible": False,
                    "performance_evaluation": {
                        "feasible": False,
                        "violations": [{"metric": "dcgain", "measured": 10.0, "target": 70.0}],
                    },
                    "feedback_requests": [{"owner": "sizing_optimizer", "action": "repair_performance"}],
                    "redesign_request": {"owner": "sizing_optimizer", "action": "repair_performance"},
                    "evidence": [],
                }
            )

            self.assertFalse(archived)
            self.assertFalse((root / "archive" / "warm_start_bank.json").exists())
            feedback = json.loads((root / "archive" / "proxy_feedback_dataset.jsonl").read_text(encoding="utf-8"))
            self.assertFalse(feedback["performance_feasible"])
            self.assertEqual(feedback["feedback_requests"][0]["action"], "repair_performance")

    def test_frontend_loader_skips_repair_requested_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            frontend_dir = root / "frontend" / "cand_0001"
            frontend_dir.mkdir(parents=True)
            (frontend_dir / "state.json").write_text(
                json.dumps(
                    {
                        "candidate_id": "cand_0001",
                        "values": {"m0_w": 3.0},
                        "reward": 0.2,
                        "redesign_request": {"owner": "sizing_optimizer"},
                    }
                ),
                encoding="utf-8",
            )
            harness = self._write_config(root, source, config_json, frontend_dir.parent)
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)

            proposals = FrontEndResultLoader(config, legalizer).proposals([])

            self.assertEqual(proposals, [])

    def test_archive_respects_configured_closure_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            config.data["knowledge_transfer"]["closure_levels"] = ["L4_layout_verified_mos_only"]
            archive = KnowledgeTransferArchive(config)

            archived = archive.consider(
                {
                    "candidate_id": "cand_0001",
                    "reward": 1.0,
                    "closure_level": "L1_pre_layout_nominal",
                }
            )

            self.assertFalse(archived)
            self.assertFalse((root / "archive" / "warm_start_bank.json").exists())

    def test_optimizer_uses_layout_safe_seed_after_layout_repair(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)
            optimizer = AnalogGymGRPOAdapter(config, legalizer)
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 4.0},
                        "reward": 0.5,
                        "redesign_request": {
                            "reasons": ["layout_verification:fail"],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.metadata["proposal_mode"], "layout_safe_sizing_repair")
            self.assertEqual(proposal.values["m0_w"], 2.0)

    def test_layout_feedback_replaces_stale_performance_repair(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.backend_status["last_redesign_request"] = {
                "owner": "sizing_optimizer",
                "action": "repair_performance",
                "violations": [{"metric": "GBW"}],
            }

            optimizer.update_constraints(
                {
                    "owner": "layout_optimizer",
                    "action": "diagnose_layout_failure",
                    "reasons": ["layout_verification:fail"],
                }
            )
            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.metadata["proposal_mode"], "layout_safe_sizing_repair")
            self.assertEqual(proposal.values["m0_w"], 2.0)

    def test_layout_repair_reuses_best_physically_verified_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "candidate_id": "cand_0001",
                        "values": {"m0_w": 3.0},
                        "reward": -0.2,
                        "closure_level": "L6_post_layout_pvt",
                    },
                    {
                        "candidate_id": "cand_0002",
                        "values": {"m0_w": 4.0},
                        "reward": 0.5,
                        "closure_level": "L1_pre_layout_nominal",
                        "redesign_request": {
                            "owner": "layout_optimizer",
                            "action": "diagnose_layout_failure",
                            "reasons": ["layout_verification:fail"],
                        },
                    },
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.metadata["proposal_mode"], "layout_safe_sizing_repair")
            self.assertEqual(proposal.metadata["base_candidate"], "cand_0002")
            self.assertEqual(proposal.values["m0_w"], 3.0)

    def test_layout_repair_can_bisect_safe_and_failed_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            config.data["optimizer"]["layout_repair_interpolation"] = 0.5
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "candidate_id": "cand_0001",
                        "values": {"m0_w": 3.0},
                        "reward": -0.2,
                        "closure_level": "L6_post_layout_pvt",
                    },
                    {
                        "candidate_id": "cand_0002",
                        "values": {"m0_w": 4.0},
                        "reward": 0.5,
                        "closure_level": "L1_pre_layout_nominal",
                        "redesign_request": {
                            "owner": "layout_optimizer",
                            "action": "diagnose_layout_failure",
                            "reasons": ["layout_verification:fail"],
                        },
                    },
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.values["m0_w"], 3.5)
            self.assertEqual(proposal.metadata["layout_safe_candidate"], "cand_0001")
            self.assertEqual(proposal.metadata["layout_failed_candidate"], "cand_0002")
            self.assertEqual(proposal.metadata["layout_repair_interpolation"], 0.5)

    def test_optimizer_uses_model_safe_seed_after_model_bin_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)
            optimizer = AnalogGymGRPOAdapter(config, legalizer)
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 4.0},
                        "reward": 0.5,
                        "redesign_request": {
                            "action": "propose_model_safe_sizing",
                            "reasons": ["post_sim:sky130_model_bin_mismatch"],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.metadata["proposal_mode"], "model_safe_sizing_repair")
            self.assertEqual(proposal.values["m0_w"], 1.5)

    def test_optimizer_uses_deterministic_fallback_after_performance_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)
            optimizer = AnalogGymGRPOAdapter(config, legalizer)
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 2.0},
                        "reward": -0.5,
                        "redesign_request": {
                            "owner": "sizing_optimizer",
                            "action": "repair_performance",
                            "violations": [{"metric": "GBW", "measured": 1.0, "target": 10.0}],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.source, "deterministic_sizing_fallback")
            self.assertEqual(proposal.metadata["proposal_mode"], "deterministic_performance_repair")
            self.assertEqual(proposal.metadata["optimizer_backend"], "deterministic_fallback")
            self.assertTrue(proposal.metadata["fallback_occurred"])
            self.assertTrue(proposal.metadata["fallback_reason"])
            self.assertNotEqual(proposal.values["m0_w"], 2.0)

    def test_current_mirror_power_feedback_raises_voltage_bias(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/current_mirror_core.yaml")
        legalizer = SizingLegalizer(config.variables)
        optimizer = AnalogGymGRPOAdapter(config, legalizer)
        values = legalizer.initial_values()
        optimizer.initialize(
            {},
            [
                {
                    "values": values,
                    "reward": -0.5,
                    "redesign_request": {
                        "owner": "sizing_optimizer",
                        "action": "repair_post_layout_performance",
                        "violations": [{"metric": "Power", "measured": 0.3, "target": 0.1}],
                    },
                }
            ],
        )

        proposal = optimizer.propose({}, 1)[0]

        self.assertEqual(proposal.source, "deterministic_sizing_fallback")
        self.assertGreater(proposal.values["bias_voltage_v"], values["bias_voltage_v"])
        self.assertLess(proposal.values["reference_pmos_w"], values["reference_pmos_w"])
        self.assertEqual(proposal.values["reference_pmos_w"], proposal.values["output_pmos_w"])

    def test_inverter_delay_feedback_strengthens_pull_up_and_pull_down(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/inverter_core.yaml")
        legalizer = SizingLegalizer(config.variables)
        optimizer = AnalogGymGRPOAdapter(config, legalizer)
        values = legalizer.initial_values()
        optimizer.initialize(
            {},
            [
                {
                    "candidate_id": "cand_0001",
                    "values": values,
                    "reward": -0.5,
                    "redesign_request": {
                        "owner": "sizing_optimizer",
                        "action": "repair_post_layout_performance",
                        "violations": [
                            {"metric": "prop_delay_s", "measured": 10.0e-9, "target": 5.0e-9}
                        ],
                    },
                }
            ],
        )

        proposal = optimizer.propose({}, 1)[0]

        self.assertEqual(proposal.source, "deterministic_sizing_fallback")
        self.assertGreater(proposal.values["pull_down_nmos_w"], values["pull_down_nmos_w"])
        self.assertGreater(proposal.values["pull_up_pmos_w"], values["pull_up_pmos_w"])

    def test_optimizer_prefers_current_sensitivity_report_for_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            report_dir = config.run_dir / "measurement_audit"
            report_dir.mkdir(parents=True)
            (report_dir / "sensitivity_report.json").write_text(
                json.dumps(
                    {
                        "measurement_contract": None,
                        "sensitivities": [
                            {
                                "variable": "m0_w",
                                "metrics": {
                                    "GBW": {"elasticity": 2.0, "increase_effect": "improves"},
                                    "Active_Area": {"elasticity": 1.0, "increase_effect": "worsens"},
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 2.0},
                        "redesign_request": {
                            "owner": "sizing_optimizer",
                            "action": "repair_performance",
                            "violations": [{"metric": "GBW"}],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertGreater(proposal.values["m0_w"], 2.0)
            self.assertIsNotNone(proposal.metadata["sensitivity_guidance"])
            self.assertEqual(
                proposal.metadata["sensitivity_guidance"]["decisions"]["m0_w"]["direction"],
                "increase",
            )

    def test_optimizer_promotes_reachability_target_point(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            report_dir = config.run_dir / "measurement_audit" / "reachability"
            report_dir.mkdir(parents=True)
            (report_dir / "reachability_report.json").write_text(
                json.dumps(
                    {
                        "classification": "target_reached",
                        "measurement_contract": None,
                        "objective_metric": "GBW",
                        "objective_target": 4.0e6,
                        "best_feasible_point": {
                            "candidate_id": "reach_best",
                            "values": {"m0_w": 3.5},
                            "metrics": {"GBW": 4.2e6},
                        },
                    }
                ),
                encoding="utf-8",
            )
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 2.0},
                        "redesign_request": {
                            "owner": "sizing_optimizer",
                            "action": "repair_performance",
                            "violations": [{"metric": "GBW"}],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertEqual(proposal.values["m0_w"], 3.5)
            self.assertEqual(
                proposal.metadata["sensitivity_guidance"]["source"],
                "reachability_target_reached",
            )

    def test_optimizer_does_not_reuse_pre_layout_reachability_for_post_layout_repair(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            report_dir = config.run_dir / "measurement_audit" / "reachability"
            report_dir.mkdir(parents=True)
            (report_dir / "reachability_report.json").write_text(
                json.dumps(
                    {
                        "classification": "target_reached",
                        "measurement_contract": None,
                        "objective_metric": "GBW",
                        "best_feasible_point": {"values": {"m0_w": 2.0}},
                    }
                ),
                encoding="utf-8",
            )
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 2.0},
                        "redesign_request": {
                            "owner": "sizing_optimizer",
                            "action": "repair_post_layout_performance",
                            "violations": [{"metric": "GBW"}],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertNotEqual(proposal.values["m0_w"], 2.0)
            self.assertNotEqual(
                (proposal.metadata.get("sensitivity_guidance") or {}).get("source"),
                "reachability_target_reached",
            )

    def test_optimizer_skips_saturated_sensitivity_variable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            report_dir = config.run_dir / "measurement_audit"
            report_dir.mkdir(parents=True)
            (report_dir / "sensitivity_report.json").write_text(
                json.dumps(
                    {
                        "measurement_contract": None,
                        "sensitivities": [
                            {
                                "variable": "m0_w",
                                "metrics": {"GBW": {"elasticity": -4.0, "increase_effect": "worsens"}},
                            },
                            {
                                "variable": "m0_w",
                                "metrics": {"Power": {"elasticity": 1.0, "increase_effect": "worsens"}},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            optimizer = AnalogGymGRPOAdapter(config, SizingLegalizer(config.variables))
            optimizer.initialize(
                {},
                [
                    {
                        "values": {"m0_w": 1.0},
                        "redesign_request": {
                            "owner": "sizing_optimizer",
                            "action": "repair_performance",
                            "violations": [{"metric": "GBW"}],
                        },
                    }
                ],
            )

            proposal = optimizer.propose({}, 1)[0]

            self.assertGreaterEqual(proposal.values["m0_w"], 1.0)
            self.assertIsNone(proposal.metadata["sensitivity_guidance"])

    def test_optimizer_prepares_grpo_long_training_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            config_json = root / "source.json"
            source.write_text(".subckt amp vdd vss out\n.ends amp\n", encoding="utf-8")
            config_json.write_text("{}", encoding="utf-8")
            harness = self._write_config(root, source, config_json, root / "missing_frontend")
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)
            optimizer = AnalogGymGRPOAdapter(config, legalizer)
            optimizer.initialize({}, [])

            manifest = optimizer.prepare_long_training_interface(root / "archive", steps=123)

            self.assertEqual(manifest["requested_steps"], 123)
            self.assertEqual(manifest["status"], "prepared_not_executed")
            self.assertTrue((root / "archive" / "grpo_warm_start_training_manifest.json").is_file())
            self.assertTrue((root / "archive" / "run_grpo_warm_start_training.ps1").is_file())

    @staticmethod
    def _write_config(root: Path, source: Path, config_json: Path, frontend_source: Path) -> Path:
        harness = root / "harness.yaml"
        harness.write_text(
            f"""
design_id: test_amp
top_cell: amp
circuit_kind: ota
paths:
  source_netlist: {source}
  source_config: {config_json}
  runs_dir: {root / "runs"}
ports: {{vdd: vdd, vss: vss, output: out}}
frontend_results:
  enabled: true
  sources: [{frontend_source}]
knowledge_transfer:
  enabled: true
  archive_dir: {root / "archive"}
  min_reward: -0.5
  preserve_model_artifacts: false
optimizer:
  model_safe_repair_values:
    m0_w: 1.5
sizing_variables:
  - {{name: m0_w, kind: device, instances: [xm0], param: w, min: 1, max: 4, init: 2, step: 0.5, unit: u}}
""",
            encoding="utf-8",
        )
        return harness


if __name__ == "__main__":
    unittest.main()
