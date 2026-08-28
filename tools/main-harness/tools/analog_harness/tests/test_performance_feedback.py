#!/usr/bin/env python3
from __future__ import annotations

import unittest
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from tools.analog_harness.feedback import FeedbackRouter
from tools.analog_harness.models import EvidencePacket
from tools.analog_harness.optimizer import aggregate_reward
from tools.analog_harness.performance import (
    evaluate_learning_reward,
    evaluate_performance_contract,
    evaluate_performance_reward,
)
from tools.analog_harness.sensitivity import OperatingPointSweep, SensitivityAudit


class PerformanceFeedbackTest(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = {
            "dcgain": {"target": 70.0, "objective": "max"},
            "GBW": {"target": 4.0e6, "objective": "max"},
            "Power": {"target": 0.25, "objective": "min"},
        }
        self.config = SimpleNamespace(
            performance=self.contract,
            verification_scope="mos_only_projection",
            data={
                "policy": {"sizing_repair_reward_threshold": -0.05},
                "verification": {"passive_aware": {"blocking": False}},
            },
        )

    def test_spec_evaluator_reports_hard_metric_violations(self) -> None:
        packet = self._packet("pvt_sim", "pass", {"dcgain": 4.5, "GBW": 3.6, "Power": 0.01})
        packet.artifacts["measurement_contract"] = "smc_current_bias_sink_v2"
        evidence = [packet]

        result = evaluate_performance_contract(self.contract, evidence)

        self.assertFalse(result["feasible"])
        self.assertEqual(result["evaluated_stage"], "pvt_sim")
        self.assertEqual(result["measurement_contract"], "smc_current_bias_sink_v2")
        self.assertEqual({item["metric"] for item in result["violations"]}, {"dcgain", "GBW"})

    def test_empty_contract_is_observation_only_not_performance_pass(self) -> None:
        packet = self._packet("pvt_sim", "pass", {"dcgain": 81.0, "GBW": 6.2e6})

        result = evaluate_performance_contract({}, [packet])

        self.assertIsNone(result["feasible"])
        self.assertTrue(result["observation_only"])
        self.assertEqual(result["evaluated_stage"], "pvt_sim")
        self.assertEqual(result["metrics"]["dcgain"], 81.0)

    def test_physical_bonus_cannot_hide_hard_performance_misses(self) -> None:
        evidence = [
            self._packet("layout_verification", "pass", {}),
            self._packet("post_sim", "pass", {"dcgain": 4.5, "GBW": 3.6, "Power": 0.01}),
            self._packet("pvt_sim", "pass", {"dcgain": 4.5, "GBW": 3.6, "Power": 0.01}),
        ]

        self.assertLess(aggregate_reward(self.contract, evidence), 0.0)

    def test_required_missing_metric_is_penalized_and_reported(self) -> None:
        complete = self._packet("pre_pvt_sim", "pass", {"dcgain": 70.0, "GBW": 4.0e6, "Power": 0.25})
        missing = self._packet("pre_pvt_sim", "pass", {"dcgain": 70.0, "Power": 0.25})

        complete_reward = evaluate_performance_reward(self.contract, [complete])
        missing_reward = evaluate_performance_reward(self.contract, [missing])

        self.assertGreaterEqual(complete_reward["scalar"], 0.0)
        self.assertLess(missing_reward["scalar"], complete_reward["scalar"])
        self.assertLess(missing_reward["scalar"], 0.0)
        component = next(item for item in missing_reward["components"] if item["metric"] == "GBW")
        self.assertEqual(component["reason"], "metric_missing")
        self.assertEqual(component["reward_component"], -1.0)

    def test_passing_margins_cannot_offset_a_hard_violation(self) -> None:
        evidence = [self._packet(
            "pre_pvt_sim",
            "pass",
            {"dcgain": 700.0, "GBW": 40.0e6, "Power": 0.5},
        )]

        reward = evaluate_performance_reward(self.contract, evidence)

        self.assertFalse(reward["feasible"])
        self.assertLess(reward["scalar"], 0.0)
        self.assertEqual(reward["physical_bonus"], 0.0)

    def test_failed_simulation_penalizes_all_required_metrics(self) -> None:
        reward = evaluate_performance_reward(
            self.contract,
            [self._packet("pre_sim", "fail", {})],
        )

        self.assertEqual(reward["scalar"], -1.0)
        self.assertTrue(reward["hard_failure"])
        self.assertTrue(all(item["reason"] == "simulation_evidence_missing" for item in reward["components"]))

    def test_learning_reward_modes_do_not_change_acceptance(self) -> None:
        evidence = [self._packet(
            "pre_pvt_sim", "pass", {"dcgain": 700.0, "GBW": 2.0e6, "Power": 0.01}
        )]
        results = [
            evaluate_learning_reward(self.contract, evidence, mode=mode)
            for mode in (
                "strict_capped", "uncapped_normalized_deficit",
                "log_scaled_normalized_deficit", "worst_violation_aware",
            )
        ]
        self.assertTrue(all(result["acceptance"]["feasible"] is False for result in results))
        self.assertTrue(all(result["scalar"] < 0.0 for result in results))

    def test_uncapped_and_log_rewards_distinguish_severe_failures(self) -> None:
        near = [self._packet("pre_pvt_sim", "pass", {"dcgain": 69.0, "GBW": 3.9e6, "Power": 0.251})]
        far = [self._packet("pre_pvt_sim", "pass", {"dcgain": 7.0, "GBW": 0.4e6, "Power": 2.5})]
        for mode in ("uncapped_normalized_deficit", "log_scaled_normalized_deficit", "worst_violation_aware"):
            self.assertGreater(
                evaluate_learning_reward(self.contract, near, mode=mode)["scalar"],
                evaluate_learning_reward(self.contract, far, mode=mode)["scalar"],
            )

    def test_learning_reward_classifies_parser_failure(self) -> None:
        packet = self._packet("pre_sim", "fail", {})
        packet.physical_feedback["ngspice_failure_category"] = "metric_parse_error"
        result = evaluate_learning_reward(self.contract, [packet])
        self.assertEqual(result["failure_category"], "parser_failure")
        self.assertEqual(result["normalized_deficit_total"], 12.0)

    def test_pvt_reward_records_objective_aware_worst_corner(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            corner_path = Path(directory) / "corner_evidence.json"
            corner_path.write_text(json.dumps([
                {"status": "pass", "artifacts": {"simulation_corner": "tt"}, "metrics": {"GBW": 5.0e6, "Power": 0.2, "dcgain": 80.0}},
                {"status": "pass", "artifacts": {"simulation_corner": "ss"}, "metrics": {"GBW": 3.0e6, "Power": 0.22, "dcgain": 60.0}},
                {"status": "pass", "artifacts": {"simulation_corner": "ff"}, "metrics": {"GBW": 6.0e6, "Power": 0.4, "dcgain": 90.0}},
            ]), encoding="utf-8")
            packet = self._packet(
                "pre_pvt_sim",
                "pass",
                {"GBW": 3.0e6, "Power": 0.4, "dcgain": 60.0},
            )
            packet.artifacts["corner_evidence"] = str(corner_path)
            reward = evaluate_performance_reward(self.contract, [packet])

        components = {item["metric"]: item for item in reward["components"]}
        self.assertEqual(components["GBW"]["worst_corner"], "ss")
        self.assertEqual(components["Power"]["worst_corner"], "ff")
        self.assertEqual(components["dcgain"]["worst_corner"], "ss")

    def test_router_sends_spec_misses_to_sizing_and_passive_gap_as_advisory(self) -> None:
        evidence = [
            self._packet("pre_sim", "pass", {"dcgain": 20.0, "GBW": 1.0e6, "Power": 0.01}),
            self._packet("post_sim", "pass", {"dcgain": 10.0, "GBW": 2.0e5, "Power": 0.01}),
            EvidencePacket(
                candidate_id="cand",
                stage="passive_aware_lvs",
                fidelity="E2P",
                status="unsupported",
                verification_scope="mos_only_projection",
                physical_feedback={"passive_aware_reason": "0/2 intentional passives extracted"},
            ),
        ]
        evaluation = evaluate_performance_contract(self.contract, evidence)

        requests = FeedbackRouter(self.config).build_requests(evidence, -0.5, evaluation, "L5_post_layout_nominal")
        primary = FeedbackRouter.primary_request(requests)

        self.assertEqual(primary["owner"], "sizing_optimizer")
        self.assertEqual(primary["action"], "repair_post_layout_performance")
        self.assertTrue(primary["metric_deltas"])
        passive = next(item for item in requests if item["owner"] == "passive_adapter")
        self.assertFalse(passive["blocking"])

    def test_router_separates_drc_lvs_and_runtime_owners(self) -> None:
        router = FeedbackRouter(self.config)
        evaluation = {"feasible": True, "violations": []}
        drc = self._packet("layout_verification", "fail", {"drc_count": 3, "lvs_match": "yes"})
        lvs = self._packet("layout_verification", "fail", {"drc_count": 0, "lvs_match": "no"})
        runtime = EvidencePacket(
            candidate_id="cand",
            stage="layout_verification",
            fidelity="E2",
            status="fail",
            verification_scope="mos_only_projection",
            physical_feedback={"runtime_failure": True, "failed_stage": "setup", "message": "docker missing"},
        )
        place_route = self._packet("layout_verification", "fail", {"drc_count": None, "lvs_match": None})
        connectivity_pipeline = self._packet(
            "layout_verification", "fail", {"drc_count": None, "lvs_match": None}
        )
        connectivity_pipeline.physical_feedback["failed_stage"] = "connectivity_lvs"
        extraction = self._packet(
            "layout_verification", "fail", {"drc_count": 0, "lvs_match": None}
        )
        extraction.physical_feedback["failed_stage"] = "magic_extract"

        self.assertEqual(router.primary_request(router.build_requests([drc], -1.0, evaluation, "L0"))["owner"], "layout_optimizer")
        self.assertEqual(router.primary_request(router.build_requests([lvs], -1.0, evaluation, "L0"))["owner"], "connectivity_adapter")
        self.assertEqual(router.primary_request(router.build_requests([runtime], -1.0, evaluation, "L0"))["owner"], "eda_runtime")
        self.assertEqual(
            router.primary_request(router.build_requests([place_route], -1.0, evaluation, "L0"))["owner"],
            "layout_optimizer",
        )
        self.assertEqual(
            router.primary_request(
                router.build_requests([connectivity_pipeline], -1.0, evaluation, "L0")
            )["owner"],
            "connectivity_adapter",
        )
        self.assertEqual(
            router.primary_request(router.build_requests([extraction], -1.0, evaluation, "L0"))["owner"],
            "extraction_adapter",
        )

    def test_router_uses_reported_simulation_failure_owner(self) -> None:
        runtime = self._packet("pre_sim", "fail", {})
        runtime.physical_feedback.update(
            {
                "ngspice_failure_category": "unknown_subckt",
                "ngspice_failure_owner": "eda_runtime",
            }
        )

        request = FeedbackRouter.primary_request(
            FeedbackRouter(self.config).build_requests(
                [runtime], -1.0, {"feasible": False, "violations": []}, "L0"
            )
        )

        self.assertEqual(request["owner"], "eda_runtime")
        self.assertEqual(request["action"], "fix_simulation_environment")

    def test_mos_geometry_mismatch_blocks_post_metrics_and_routes_to_layout_adapter(self) -> None:
        pre = self._packet("pre_sim", "pass", {"dcgain": 75.0, "GBW": 5.0e6, "Power": 0.01})
        post = self._packet("post_sim", "pass", {"dcgain": 30.0, "GBW": 1.0e6, "Power": 0.01})
        post.physical_feedback["postlayout_mos_geometry_status"] = "mismatch"
        post.physical_feedback["postlayout_mos_geometry_mismatch_count"] = 3
        evidence = [pre, post]

        evaluation = evaluate_performance_contract(self.contract, evidence)
        requests = FeedbackRouter(self.config).build_requests(evidence, -0.5, evaluation, "L4_layout_verified_mos_only")
        primary = FeedbackRouter.primary_request(requests)

        self.assertTrue(evaluation["feasible"])
        self.assertEqual(evaluation["evaluated_stage"], "pre_sim")
        self.assertEqual(primary["owner"], "layout_adapter")
        self.assertEqual(primary["action"], "repair_mos_gencell_multiplicity")

    def test_reachability_escalates_exhausted_sizing_envelope(self) -> None:
        report = {
            "objective_metric": "GBW",
            "objective_target": 4.0e6,
            "recommendation": "redesign_compensation_or_topology",
            "bound_scope": "sampled_configured_sizing_envelope_not_global_proof",
            "best_to_target_ratio": 0.65,
            "best_feasible_point": {
                "candidate_id": "reach_best",
                "values": {"comp_cap_nr": 20},
                "metrics": {"GBW": 2.6e6, "dcgain": 75.0, "phase_margin": 65.0},
            },
        }

        request = FeedbackRouter(self.config).reachability_request(report, "L1_pre_layout_nominal")

        self.assertIsNotNone(request)
        self.assertEqual(request["owner"], "circuit_designer")
        self.assertEqual(request["action"], "redesign_compensation_or_topology")
        self.assertIn("compensation_network", request["allowed_changes"])

    def test_sensitivity_row_reports_objective_aware_elasticity(self) -> None:
        audit = object.__new__(SensitivityAudit)
        audit.config = SimpleNamespace(
            performance={
                "dcgain": {"objective": "max"},
                "Active_Area": {"objective": "min"},
            }
        )
        variable = SimpleNamespace(name="width", unit="u")
        baseline = {"metrics": {"dcgain": 10.0, "Active_Area": 100.0}}
        low = {
            "status": "pass",
            "values": {"width": 9.0},
            "metrics": {"dcgain": 9.0, "Active_Area": 90.0},
        }
        high = {
            "status": "pass",
            "values": {"width": 11.0},
            "metrics": {"dcgain": 11.0, "Active_Area": 110.0},
        }

        row = audit._sensitivity_row(variable, {"width": 10.0}, baseline, low, high)

        self.assertAlmostEqual(row["metrics"]["dcgain"]["elasticity"], 1.0)
        self.assertEqual(row["metrics"]["dcgain"]["increase_effect"], "improves")
        self.assertEqual(row["metrics"]["Active_Area"]["increase_effect"], "worsens")

    def test_operating_point_diagnostics_report_current_balance_and_headroom(self) -> None:
        sweep = object.__new__(OperatingPointSweep)
        sweep.config = SimpleNamespace(
            data={
                "simulation": {
                    "measurement_audit": {
                        "min_output_headroom_v": 0.05,
                        "output_stage_instances": ["xm4", "xm5"],
                        "input_pair_instances": ["xm0", "xm2"],
                        "tail_instance": "xm6",
                    }
                }
            }
        )
        metrics = {
            "op_output_headroom_min_v": 0.2,
            "op_bias_headroom_min_v": 0.3,
            "op_xm4_id_a": 1.0e-6,
            "op_xm5_id_a": 0.9e-6,
            "op_xm0_id_a": 0.45e-6,
            "op_xm2_id_a": 0.45e-6,
            "op_xm6_id_a": 0.9e-6,
        }

        diagnostics = sweep._point_diagnostics(metrics)

        self.assertTrue(diagnostics["operating_point_valid"])
        self.assertAlmostEqual(diagnostics["output_stage_current_mismatch_fraction"], 0.1)
        self.assertAlmostEqual(diagnostics["input_stage_kcl_mismatch_fraction"], 0.0)

    @staticmethod
    def _packet(stage: str, status: str, metrics: dict[str, float | int | str]) -> EvidencePacket:
        return EvidencePacket(
            candidate_id="cand",
            stage=stage,
            fidelity="E4",
            status=status,
            verification_scope="mos_only_projection",
            metrics=metrics,
        )


if __name__ == "__main__":
    unittest.main()
