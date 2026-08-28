from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from tools.analog_harness.config import HarnessConfig
from tools.analog_harness.controller import HarnessController
from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.models import CandidateProposal, CompiledCandidate, EvidencePacket
from tools.analog_harness.random_local_search import RandomLocalSearchPolicy
from tools.analog_harness.search_benchmark import SearchBenchmarkRunner
from tools.analog_harness.state import CandidateStore


CONTRACT = "benchmark_contract_v1"


class FakeBenchmarkController:
    infrastructure_backend: str | None = None

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.store = CandidateStore(config.run_dir)
        self.legalizer = SizingLegalizer(config.variables)

    def run(self, *, max_candidates: int, initial_proposals=None, candidate_callback=None, **kwargs):
        proposals = list(initial_proposals or [])
        for offset in range(max_candidates):
            if proposals:
                proposal = proposals[offset]
            else:
                index = len(self.store.read_candidate_states())
                action = self.legalizer.initial_normalized() if index == 0 else [min(1.0, -0.2 + 0.1 * index)]
                values = self.legalizer.legalize_normalized(action)
                proposal = CandidateProposal("native_grpo", action, values, {
                    "optimizer_backend": "grpo_online",
                    "grpo_group_id": index // max_candidates + 1,
                    "grpo_sample_id": index % max_candidates,
                })
            candidate_id = proposal.metadata.get("resume_candidate_id") or self.store.next_candidate_id()
            reward = float(proposal.action_normalized[0])
            infrastructure = self.infrastructure_backend == self.config.data["optimizer"]["backend"]
            component = {
                "metric": "GBW", "target": 1.0, "measured": 1.0 + reward,
                "normalized_margin": reward, "satisfied": reward >= 0.0,
                "hard": True, "worst_corner": "ss",
            }
            state = {
                "candidate_id": candidate_id,
                "design_id": self.config.design_id,
                "top_cell": self.config.top_cell,
                "optimizer_source": proposal.source,
                "optimizer_metadata": proposal.metadata,
                "action_normalized": proposal.action_normalized,
                "values": proposal.values,
                "reward": reward,
                "reward_evaluation": {"scalar": reward, "components": [component]},
                "closure_level": "L2_pre_layout_pvt",
                "performance_feasible": reward >= 0.0,
                "performance_evaluation": {
                    "feasible": reward >= 0.0,
                    "measurement_contract": CONTRACT,
                    "evaluated_stage": "pre_pvt_sim",
                    "violations": [] if reward >= 0.0 else [{"metric": "GBW", "hard": True}],
                },
                "redesign_request": ({"owner": "eda_runtime"} if infrastructure else None),
                "evidence": [
                    {"stage": "pre_sim", "status": "pass", "physical_feedback": {}},
                    {"stage": "pre_pvt_sim", "status": "pass", "physical_feedback": {
                        "pvt_corner_statuses": {"tt": "pass", "ss": "pass", "ff": "pass"}
                    }},
                ],
            }
            self.store.write_candidate_state(str(candidate_id), state)
            if candidate_callback:
                candidate_callback(state)
        return {"new_candidates": max_candidates}


class RandomLocalSearchTest(unittest.TestCase):
    def _policy(self, root: Path, seed: int = 7) -> RandomLocalSearchPolicy:
        return RandomLocalSearchPolicy(
            design_id="demo", measurement_contract=CONTRACT, variable_names=["width"],
            initial_mean=[0.0], checkpoint_path=root / "policy.json", random_seed=seed, sigma=0.25,
        )

    def test_same_seed_is_reproducible(self):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            a = [item.action for item in self._policy(Path(left)).sample_group(4)]
            b = [item.action for item in self._policy(Path(right)).sample_group(4)]
            self.assertEqual(a, b)

    def test_legalization_preserves_raw_gaussian_proposal(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory))
            sample = policy.sample_group(4)[1]
            raw = list(sample.action)
            policy.set_legalized_action(sample.group_id, sample.sample_id, [1.0])
            self.assertEqual(sample.action, raw)
            self.assertEqual(sample.legalized_action, [1.0])

    def test_incomplete_group_resumes_without_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy = self._policy(root)
            samples = policy.sample_group(4)
            for item in samples:
                policy.bind_candidate(item.group_id, item.sample_id, f"cand_{item.sample_id:04d}")
            policy.observe(1, 0, -1.0)
            resumed = self._policy(root)
            self.assertEqual([item.sample_id for item in resumed.pending_unobserved()], [1, 2, 3])
            resumed.observe(1, 1, -0.5)
            resumed.observe(1, 2, -0.2)
            result = resumed.observe(1, 3, -0.1)
            self.assertTrue(result["updated"])
            duplicate = resumed.observe(1, 3, -0.1)
            self.assertEqual(duplicate["reason"], "duplicate_completed_group")


class SearchBenchmarkRunnerTest(unittest.TestCase):
    def _config(self, root: Path) -> HarnessConfig:
        seed = root / "seed.json"
        seed.write_text(json.dumps({
            "candidate_id": "seed", "design_id": "demo", "top_cell": "demo",
            "values": {"width": 5.0},
            "performance_evaluation": {"measurement_contract": CONTRACT},
        }), encoding="utf-8")
        data = {
            "design_id": "demo", "top_cell": "demo", "circuit_kind": "test",
            "paths": {"source_netlist": str(root / "demo.sp"), "source_config": str(root / "demo.json"), "runs_dir": str(root / "unused")},
            "ports": {},
            "sizing_variables": [{"name": "width", "min": 1.0, "max": 9.0, "init": 5.0, "step": 0.1}],
            "optimizer": {"backend": "native_grpo", "seed_state": str(seed), "grpo_sigma": 0.25},
            "simulation": {"measurement_contract": CONTRACT, "run_pre_layout_pvt": True},
            "performance": {"GBW": {"target": 1.0, "objective": "max", "required": True}},
        }
        return HarnessConfig(root / "source.yaml", data, repo_root=root)

    def test_synthetic_end_to_end_isolated_equal_budget_and_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = self._config(root)
            output = root / "benchmark"
            runner = SearchBenchmarkRunner(config, output, controller_factory=FakeBenchmarkController)
            result = runner.run(
                backends=["random_local_search", "native_grpo"], seeds=[152],
                candidate_budget=4, batch_size=4, layout_budget=0, max_workers=2,
            )
            self.assertEqual(result["completion_status"], "benchmark_complete")
            self.assertTrue(result["comparison_valid"])
            self.assertEqual(result["completed_candidate_count"], {"random_local_search": 4, "native_grpo": 4})
            self.assertEqual(result["simulation_count"], {"random_local_search": 16, "native_grpo": 16})
            self.assertEqual(result["winner"], "tie")
            for name in ("manifest.json", "progress.json", "progress.md", "candidates.csv", "reward_curves.csv", "metric_deficits.csv", "summary.json", "REPORT.md", "infrastructure_failures.json"):
                self.assertTrue((output / name).is_file(), name)
            first_counts = result["completed_candidate_count"]
            resumed = SearchBenchmarkRunner(config, output, controller_factory=FakeBenchmarkController).run(
                backends=["random_local_search", "native_grpo"], seeds=[152],
                candidate_budget=4, batch_size=4, layout_budget=0, max_workers=2,
            )
            self.assertEqual(resumed["completed_candidate_count"], first_counts)
            self.assertNotEqual(
                output / "branches/random_local_search/seed_152/run",
                output / "branches/native_grpo/seed_152/run",
            )

    def test_infrastructure_failure_is_not_scored_as_algorithm_loss(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = self._config(root)
            FakeBenchmarkController.infrastructure_backend = "native_grpo"
            try:
                result = SearchBenchmarkRunner(config, root / "benchmark", controller_factory=FakeBenchmarkController).run(
                    backends=["random_local_search", "native_grpo"], seeds=[152],
                    candidate_budget=4, batch_size=4, layout_budget=0,
                )
            finally:
                FakeBenchmarkController.infrastructure_backend = None
            self.assertEqual(result["completion_status"], "infrastructure_blocked")
            self.assertFalse(result["comparison_valid"])
            self.assertEqual(result["winner"], "inconclusive")

    def test_schema_rejects_asymmetric_partial_group_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = SearchBenchmarkRunner(self._config(root), root / "benchmark", controller_factory=FakeBenchmarkController)
            with self.assertRaisesRegex(ValueError, "multiple"):
                runner.run(
                    backends=["random_local_search", "native_grpo"], seeds=[152],
                    candidate_budget=5, batch_size=4, layout_budget=0,
                )

    def test_external_baseline_group_is_not_preempted_by_sizing_feedback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = self._config(root)
            config.data["optimizer"]["backend"] = "random_local_search"
            (root / "demo.sp").write_text(".subckt demo in out\n.ends demo\n", encoding="utf-8")
            (root / "demo.json").write_text("{}\n", encoding="utf-8")
            controller = HarnessController(config)

            def compile_candidate(candidate_id, values, action):
                candidate_dir = config.run_dir / candidate_id
                case_dir = candidate_dir / "case"
                case_dir.mkdir(parents=True, exist_ok=True)
                netlist = case_dir / "demo.sp"
                source_config = case_dir / "demo.json"
                netlist.write_text(".subckt demo in out\n.ends demo\n", encoding="utf-8")
                source_config.write_text("{}\n", encoding="utf-8")
                return CompiledCandidate(
                    candidate_id, candidate_dir, case_dir, candidate_dir / "layout",
                    netlist, source_config, action, values, {},
                )

            controller.compiler.compile = Mock(side_effect=compile_candidate)
            packet = lambda compiled, stage: EvidencePacket(
                candidate_id=compiled.candidate_id, stage=stage,
                fidelity="E1P" if stage == "pre_pvt_sim" else "E1",
                status="pass", verification_scope="test", metrics={"GBW": 0.1},
                artifacts={"measurement_contract": CONTRACT},
            )
            controller.simulator.evaluate_pre_layout = Mock(
                side_effect=lambda compiled, skip_sim=False: packet(compiled, "pre_sim")
            )
            controller.simulator.evaluate_pre_layout_pvt = Mock(
                side_effect=lambda compiled, skip_sim=False: packet(compiled, "pre_pvt_sim")
            )
            controller.optimizer.propose = Mock(side_effect=AssertionError("external group was preempted"))
            proposals = [
                CandidateProposal(
                    "random_local_search", [action], {"width": 5.0 + action},
                    {"optimizer_backend": "random_local_search", "algorithm": "grouped_best_so_far_random_local_search", "policy_learning": False, "group_id": 1, "sample_id": index},
                )
                for index, action in enumerate((0.0, 0.1))
            ]
            controller.run(
                max_candidates=2, batch_size=1, layout_budget=0,
                initial_proposals=proposals, archive_good_models=False,
            )
            states = controller.store.read_candidate_states()
            self.assertEqual([state["optimizer_source"] for state in states], ["random_local_search"] * 2)
            controller.optimizer.propose.assert_not_called()


if __name__ == "__main__":
    unittest.main()
