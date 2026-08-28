from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from tools.analog_harness.auto_close import AutoClosureRunner
from tools.analog_harness.config import HarnessConfig
from tools.analog_harness.controller import HarnessController
from tools.analog_harness.models import CompiledCandidate, EvidencePacket


CONTRACT = "demo_contract_v1"


def state(candidate_id: str, *, feasible: bool, level: str = "L2_pre_layout_pvt", reward: float = -0.2):
    stage = "pvt_sim" if level == "L6_post_layout_pvt" else "pre_pvt_sim"
    return {
        "candidate_id": candidate_id,
        "reward": reward,
        "closure_level": level,
        "performance_feasible": feasible,
        "performance_evaluation": {
            "evaluated_stage": stage,
            "measurement_contract": CONTRACT,
            "feasible": feasible,
        },
    }


class FakeStore:
    def __init__(self):
        self.states = []

    def read_candidate_states(self):
        return [dict(item) for item in self.states]


class FakeController:
    def __init__(self, config, batches, promotions=None):
        self.config = config
        self.store = FakeStore()
        self.batches = list(batches)
        self.promotions = dict(promotions or {})
        self.run_calls = []
        self.promote_calls = []

    def run(self, **kwargs):
        self.run_calls.append(kwargs)
        batch = self.batches.pop(0)
        self.store.states.extend(dict(item) for item in batch)
        return {"new_candidates": len(batch)}

    def promote_candidate(self, candidate_id, **kwargs):
        self.promote_calls.append(candidate_id)
        promoted = dict(self.promotions[candidate_id])
        self.store.states = [
            promoted if item["candidate_id"] == candidate_id else item
            for item in self.store.states
        ]
        return {"promotion_state": promoted}


class AutoClosureRunnerTest(unittest.TestCase):
    def _config(self, root: Path, *, performance=True):
        return SimpleNamespace(
            design_id="demo",
            top_cell="demo",
            performance={"GBW": {"target": 1.0}} if performance else {},
            run_dir=root,
            data={
                "simulation": {"measurement_contract": CONTRACT if performance else ""},
                "optimizer": {"backend": "native_grpo"},
                "automation": {
                    "enabled": True,
                    "candidate_budget": 2,
                    "batch_size": 2,
                    "layout_budget": 1,
                    "no_improvement_group_limit": 2,
                },
            },
        )

    def test_l2_failures_never_consume_layout_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            fake = FakeController(config, [[state("cand_0001", feasible=False), state("cand_0002", feasible=False)]])
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "candidate_budget_exhausted")
            self.assertEqual(fake.promote_calls, [])
            self.assertEqual(result["layout_runs"], 0)

    def test_l2_pass_promotes_and_joint_l6_stops_immediately(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            pre = state("cand_0001", feasible=True, reward=0.1)
            fail = state("cand_0002", feasible=False)
            joint = state("cand_0001", feasible=True, level="L6_post_layout_pvt", reward=0.7)
            fake = FakeController(config, [[pre, fail]], {"cand_0001": joint})
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "joint_acceptance_reached")
            self.assertEqual(fake.promote_calls, ["cand_0001"])
            self.assertEqual(result["layout_runs"], 1)
            self.assertTrue(result["joint_acceptance"])

    def test_layout_budget_zero_stops_with_eligible_candidate_unpromoted(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            fake = FakeController(
                config,
                [[state("cand_0001", feasible=True), state("cand_0002", feasible=False)]],
            )
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run(layout_budget=0)

            self.assertEqual(result["termination_reason"], "layout_budget_exhausted")
            self.assertEqual(result["waiting_for_layout_candidate"], "cand_0001")
            self.assertEqual(fake.promote_calls, [])

    def test_l6_physical_with_post_layout_performance_failure_continues_search(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            config.data["automation"].update({"candidate_budget": 4, "layout_budget": 2})
            pre = state("cand_0001", feasible=True, reward=0.1)
            failed_post = state("cand_0001", feasible=False, level="L6_post_layout_pvt", reward=-0.1)
            fake = FakeController(
                config,
                [
                    [pre, state("cand_0002", feasible=False)],
                    [state("cand_0003", feasible=False), state("cand_0004", feasible=False)],
                ],
                {"cand_0001": failed_post},
            )
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "candidate_budget_exhausted")
            self.assertEqual(fake.promote_calls, ["cand_0001"])
            self.assertEqual(len(fake.run_calls), 2)

    def test_no_improvement_group_limit_is_machine_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            config.data["automation"].update({"candidate_budget": 4, "no_improvement_group_limit": 1})
            fake = FakeController(
                config,
                [[state("cand_0001", feasible=False), state("cand_0002", feasible=False)]],
            )
            fake.store.states.append(state("cand_0000", feasible=False, reward=-0.1))
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "no_improvement_group_limit")
            self.assertEqual(result["no_improvement_groups"], 1)

    def test_missing_contract_reports_blocker_without_starting_optimizer(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory), performance=False)
            fake = FakeController(config, [])
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "performance_contract_unavailable")
            self.assertEqual(fake.run_calls, [])

    def test_existing_joint_candidate_stops_without_new_group(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self._config(Path(directory))
            fake = FakeController(config, [])
            fake.store.states.append(state("cand_0009", feasible=True, level="L6_post_layout_pvt"))
            runner = AutoClosureRunner(config, controller_factory=lambda _: fake)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "joint_acceptance_reached")
            self.assertEqual(fake.run_calls, [])

    def test_real_controller_store_and_native_grpo_complete_synthetic_group(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_netlist = root / "source.sp"
            source_config = root / "source.json"
            source_netlist.write_text(".subckt demo in out\n.ends demo\n", encoding="utf-8")
            source_config.write_text("{}\n", encoding="utf-8")
            config = HarnessConfig(
                path=root / "config.yaml",
                repo_root=root,
                data={
                    "design_id": "demo",
                    "top_cell": "demo",
                    "circuit_kind": "analoggym_amplifier",
                    "paths": {
                        "source_netlist": str(source_netlist),
                        "source_config": str(source_config),
                        "runs_dir": str(root / "runs"),
                    },
                    "ports": {},
                    "verification": {"scope": "test"},
                    "simulation": {
                        "measurement_contract": CONTRACT,
                        "run_pre_layout_pvt": True,
                    },
                    "performance": {"GBW": {"target": 10.0, "objective": "max", "required": True}},
                    "sizing_variables": [
                        {"name": "width", "kind": "parameter", "param": "W", "min": 1.0, "max": 3.0, "init": 2.0, "step": 0.1}
                    ],
                    "optimizer": {"backend": "native_grpo", "random_seed": 9, "grpo_sigma": 0.3},
                    "automation": {
                        "enabled": True,
                        "candidate_budget": 2,
                        "batch_size": 2,
                        "layout_budget": 0,
                        "no_improvement_group_limit": 2,
                    },
                    "frontend_results": {"enabled": False},
                    "knowledge_transfer": {"enabled": False},
                },
            )
            controller = HarnessController(config)

            def compile_candidate(candidate_id, values, action):
                candidate_dir = config.run_dir / candidate_id
                case_dir = candidate_dir / "case"
                layout_dir = candidate_dir / "layout"
                case_dir.mkdir(parents=True, exist_ok=True)
                layout_dir.mkdir(parents=True, exist_ok=True)
                netlist = case_dir / "demo.sp"
                config_path = case_dir / "demo.json"
                netlist.write_text(".subckt demo in out\n.ends demo\n", encoding="utf-8")
                config_path.write_text("{}\n", encoding="utf-8")
                return CompiledCandidate(
                    candidate_id=candidate_id,
                    candidate_dir=candidate_dir,
                    case_dir=case_dir,
                    out_dir=layout_dir,
                    netlist_path=netlist,
                    config_path=config_path,
                    action_normalized=action,
                    values=values,
                    assignments={},
                )

            controller.compiler.compile = Mock(side_effect=compile_candidate)
            controller.simulator.evaluate_pre_layout = Mock(side_effect=lambda compiled, skip_sim=False: EvidencePacket(
                candidate_id=compiled.candidate_id,
                stage="pre_sim",
                fidelity="E1",
                status="pass",
                verification_scope="test",
                metrics={"GBW": float(compiled.values["width"])},
                artifacts={"measurement_contract": CONTRACT},
            ))
            controller.simulator.evaluate_pre_layout_pvt = Mock(side_effect=lambda compiled, skip_sim=False: EvidencePacket(
                candidate_id=compiled.candidate_id,
                stage="pre_pvt_sim",
                fidelity="E1P",
                status="pass",
                verification_scope="test",
                metrics={"GBW": float(compiled.values["width"])},
                artifacts={"measurement_contract": CONTRACT},
            ))
            runner = AutoClosureRunner(config, controller_factory=lambda _: controller)

            result = runner.run()

            self.assertEqual(result["termination_reason"], "candidate_budget_exhausted")
            self.assertEqual(len(controller.store.read_candidate_states()), 2)
            checkpoint = json.loads((config.run_dir / "optimizer" / "native_grpo_policy.json").read_text())
            self.assertEqual(checkpoint["update_count"], 1)
            self.assertEqual(checkpoint["pending_groups"], {})


if __name__ == "__main__":
    unittest.main()
