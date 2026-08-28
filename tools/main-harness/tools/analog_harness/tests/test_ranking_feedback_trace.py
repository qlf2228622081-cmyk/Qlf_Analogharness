#!/usr/bin/env python3
from __future__ import annotations

import unittest

from tools.analog_harness.config import load_harness_config
from tools.analog_harness.feedback_trace import build_feedback_trace
from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.optimizer import AnalogGymGRPOAdapter
from tools.analog_harness.ranking import candidate_priority


CONTRACT = "current_mirror_dc_balance_v1"


class RankingFeedbackTraceTest(unittest.TestCase):
    def test_l6_candidate_ranks_above_higher_reward_l1_candidate(self) -> None:
        l1 = self._state("cand_0001", "L1_pre_layout_nominal", 0.9, feasible=True)
        l6 = self._state("cand_0002", "L6_post_layout_pvt", -0.2, feasible=False)

        self.assertGreater(candidate_priority(l6, CONTRACT), candidate_priority(l1, CONTRACT))

    def test_optimizer_reuses_closure_first_candidate_values(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/current_mirror_core.yaml")
        legalizer = SizingLegalizer(config.variables)
        optimizer = AnalogGymGRPOAdapter(config, legalizer)
        low_closure_values = legalizer.initial_values()
        high_closure_values = dict(low_closure_values)
        high_closure_values["bias_voltage_v"] = 0.9
        optimizer.history = [
            {
                **self._state("cand_0001", "L1_pre_layout_nominal", 0.9, feasible=True),
                "values": low_closure_values,
            },
            {
                **self._state("cand_0002", "L6_post_layout_pvt", -0.2, feasible=False),
                "values": high_closure_values,
            },
        ]

        self.assertEqual(optimizer._best_observed_values(), high_closure_values)

    def test_feedback_trace_proves_sizing_and_metric_change(self) -> None:
        source = self._state("cand_0001", "L6_post_layout_pvt", -0.2, feasible=False)
        source["performance_evaluation"]["metrics"] = {"GBW": 1.0e6, "dcgain": 55.0}
        source["redesign_request"] = {
            "owner": "sizing_optimizer",
            "action": "repair_post_layout_performance",
            "reasons": ["GBW:1e+06<4e+06"],
            "violations": [{"metric": "GBW", "measured": 1.0e6, "target": 4.0e6}],
        }
        target = self._state("cand_0002", "L6_post_layout_pvt", -0.1, feasible=False)
        target["performance_evaluation"]["metrics"] = {"GBW": 1.4e6, "dcgain": 54.0}
        target["optimizer_metadata"] = {
            "base_candidate": "cand_0001",
            "deterministic_changes": {"input_pair_w": {"before": 2.0, "after": 2.4}},
        }

        report = build_feedback_trace(
            [source, target],
            {"GBW": {"objective": "max", "target": 4.0e6}},
        )

        self.assertEqual(report["status"], "proven")
        self.assertEqual(report["proven_transition_count"], 1)
        transition = report["transitions"][0]
        self.assertEqual(transition["feedback_owner"], "sizing_optimizer")
        self.assertEqual(transition["metric_changes"][0]["delta"], 4.0e5)
        self.assertTrue(transition["metric_changes"][0]["improved"])

    def test_feedback_trace_does_not_prove_a_worsened_requested_metric(self) -> None:
        source = self._state("cand_0001", "L2_pre_layout_pvt", -0.2, feasible=False)
        source["performance_evaluation"]["metrics"] = {"Power": 0.3}
        source["redesign_request"] = {
            "owner": "sizing_optimizer",
            "action": "repair_performance",
            "violations": [{"metric": "Power", "measured": 0.3, "target": 0.2}],
        }
        target = self._state("cand_0002", "L2_pre_layout_pvt", -0.3, feasible=False)
        target["performance_evaluation"]["metrics"] = {"Power": 0.4}
        target["optimizer_metadata"] = {
            "base_candidate": "cand_0001",
            "deterministic_changes": {"bias": {"before": 1.0, "after": 1.2}},
        }

        report = build_feedback_trace(
            [source, target],
            {"Power": {"objective": "min", "target": 0.2}},
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["transitions"][0]["metric_changes"][0]["improved"])

    def test_feedback_trace_proves_layout_safe_closure_recovery(self) -> None:
        source = self._state("cand_0001", "L1_pre_layout_nominal", -0.3, feasible=False)
        source["values"] = {"input_pair_w": 4.0}
        source["redesign_request"] = {
            "owner": "layout_optimizer",
            "action": "diagnose_layout_failure",
            "reasons": ["layout_verification:fail"],
        }
        target = self._state("cand_0002", "L6_post_layout_pvt", -0.2, feasible=False)
        target["values"] = {"input_pair_w": 2.0}
        target["optimizer_metadata"] = {"proposal_mode": "layout_safe_sizing_repair"}

        report = build_feedback_trace([source, target], {})

        self.assertEqual(report["status"], "proven")
        self.assertEqual(report["transitions"][0]["proof_kind"], "physical_closure_recovery")

    @staticmethod
    def _state(
        candidate_id: str,
        closure_level: str,
        reward: float,
        *,
        feasible: bool,
    ) -> dict[str, object]:
        evidence = []
        if closure_level == "L6_post_layout_pvt":
            evidence.append(
                {
                    "stage": "layout_verification",
                    "status": "pass",
                    "metrics": {"drc_count": 0, "lvs_match": "yes"},
                }
            )
        return {
            "candidate_id": candidate_id,
            "closure_level": closure_level,
            "reward": reward,
            "performance_feasible": feasible,
            "performance_evaluation": {
                "feasible": feasible,
                "measurement_contract": CONTRACT,
                "metrics": {},
            },
            "evidence": evidence,
        }


if __name__ == "__main__":
    unittest.main()
