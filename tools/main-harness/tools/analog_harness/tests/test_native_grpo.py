from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.models import EvidencePacket
from tools.analog_harness.native_grpo import NativeGRPOPolicy
from tools.analog_harness.optimizer import AnalogGymGRPOAdapter


class NativeGRPOPolicyTest(unittest.TestCase):
    def test_equal_rewards_do_not_move_policy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["width"],
                action_dim=1,
                initial_mean=[0.0],
                checkpoint_path=Path(directory) / "policy.json",
            )
            samples = policy.sample_group(2)
            before = list(policy.mean)
            policy.observe(samples[0].group_id, samples[0].action, -0.5, sample_id=0)
            result = policy.observe(samples[1].group_id, samples[1].action, -0.5, sample_id=1)
            self.assertFalse(result["updated"])
            self.assertEqual(result["reason"], "group_requires_two_distinct_rewards")
            self.assertEqual(policy.mean, before)
            self.assertEqual(policy.update_count, 0)

    def test_policy_mean_is_bounded_but_raw_gaussian_actions_are_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["width", "length"],
                action_dim=2,
                initial_mean=[2.0, -2.0],
                checkpoint_path=Path(directory) / "policy.json",
                sigma=100.0,
                random_seed=3,
            )
            self.assertEqual(policy.mean, [1.0, -1.0])
            samples = policy.sample_group(16)
            self.assertTrue(all(math.isfinite(value) for sample in samples for value in sample.action))
            self.assertTrue(any(abs(value) > 1.0 for sample in samples for value in sample.action))

    def test_integer_variable_is_rounded_after_action_legalization(self) -> None:
        legalizer = SizingLegalizer([
            {"name": "fingers", "min": 1, "max": 9, "init": 4, "integer": True},
        ])
        value = legalizer.legalize_normalized([0.2])["fingers"]
        self.assertIsInstance(value, int)
        self.assertEqual(value, 6)

    def test_group_relative_update_and_checkpoint_resume(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "policy.json"
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["width", "length"],
                action_dim=2,
                initial_mean=[0.0, 0.0],
                checkpoint_path=checkpoint,
                random_seed=7,
                sigma=0.3,
                learning_rate=0.05,
            )
            samples = policy.sample_group(4)
            before = list(policy.mean)
            updates = [
                policy.observe(sample.group_id, sample.action, float(index))
                for index, sample in enumerate(samples)
            ]
            self.assertTrue(updates[-1]["updated"])
            self.assertNotEqual(policy.mean, before)
            self.assertLessEqual(updates[-1]["mean_l2_delta"], 0.250000000001)
            self.assertTrue(checkpoint.is_file())

            resumed = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["width", "length"],
                action_dim=2,
                initial_mean=[1.0, 1.0],
                checkpoint_path=checkpoint,
                random_seed=99,
            )
            self.assertEqual(resumed.mean, policy.mean)
            self.assertEqual(resumed.update_count, 1)
            self.assertEqual(json.loads(checkpoint.read_text())["format_version"], 3)

    def test_legalizer_does_not_replace_behavior_policy_action_or_log_probability(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["fingers"],
                action_dim=1,
                initial_mean=[0.0],
                checkpoint_path=Path(directory) / "policy.json",
                random_seed=7,
            )
            sample = policy.sample_group(2)[1]
            requested = list(sample.action)
            old_log_prob = sample.old_log_prob
            policy.set_legalized_action(sample.group_id, sample.sample_id, [1.0])
            self.assertEqual(sample.action, requested)
            self.assertEqual(sample.old_log_prob, old_log_prob)
            self.assertEqual(sample.legalized_action, [1.0])

            resumed = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["fingers"],
                action_dim=1,
                initial_mean=[0.0],
                checkpoint_path=Path(directory) / "policy.json",
            )
            restored = next(item for item in resumed.pending_unobserved() if item.sample_id == 1)
            self.assertEqual(restored.action, requested)
            self.assertEqual(restored.old_log_prob, old_log_prob)
            self.assertEqual(restored.legalized_action, [1.0])

    def test_singleton_group_is_recorded_without_false_update(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="demo_contract",
                variable_names=["width"],
                action_dim=1,
                initial_mean=[0.0],
                checkpoint_path=Path(directory) / "policy.json",
            )
            sample = policy.sample_group(1)[0]
            result = policy.observe(sample.group_id, sample.action, -1.0)
            self.assertFalse(result["updated"])
            self.assertEqual(policy.update_count, 0)

    def test_incomplete_group_and_bound_candidates_resume_without_duplicate_update(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "policy.json"
            kwargs = {
                "design_id": "demo",
                "measurement_contract": "contract_v1",
                "variable_names": ["width"],
                "action_dim": 1,
                "initial_mean": [0.0],
                "checkpoint_path": checkpoint,
                "random_seed": 5,
            }
            policy = NativeGRPOPolicy(**kwargs)
            samples = policy.sample_group(4)
            for index, sample in enumerate(samples):
                policy.bind_candidate(sample.group_id, sample.sample_id, f"cand_{index:04d}")
            policy.observe(samples[0].group_id, samples[0].action, -0.4, sample_id=0)
            policy.observe(samples[1].group_id, samples[1].action, -0.3, sample_id=1)

            resumed = NativeGRPOPolicy(**kwargs)
            pending = resumed.pending_unobserved()
            self.assertEqual([item.sample_id for item in pending], [2, 3])
            self.assertEqual([item.candidate_id for item in pending], ["cand_0002", "cand_0003"])
            resumed.observe(pending[0].group_id, pending[0].action, -0.2, sample_id=2)
            update = resumed.observe(pending[1].group_id, pending[1].action, -0.1, sample_id=3)
            self.assertTrue(update["updated"])
            self.assertEqual(resumed.update_count, 1)
            duplicate = resumed.observe(samples[0].group_id, samples[0].action, -0.4, sample_id=0)
            self.assertEqual(duplicate["reason"], "duplicate_observation_ignored_for_completed_group")
            self.assertEqual(resumed.update_count, 1)

    def test_checkpoint_rejects_contract_and_variable_order_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "policy.json"
            policy = NativeGRPOPolicy(
                design_id="demo",
                measurement_contract="contract_v1",
                variable_names=["width", "length"],
                action_dim=2,
                initial_mean=[0.0, 0.0],
                checkpoint_path=checkpoint,
            )
            policy.sample_group(2)
            with self.assertRaisesRegex(ValueError, "measurement contract mismatch"):
                NativeGRPOPolicy(
                    design_id="demo",
                    measurement_contract="contract_v2",
                    variable_names=["width", "length"],
                    action_dim=2,
                    initial_mean=[0.0, 0.0],
                    checkpoint_path=checkpoint,
                )
            with self.assertRaisesRegex(ValueError, "variable order mismatch"):
                NativeGRPOPolicy(
                    design_id="demo",
                    measurement_contract="contract_v1",
                    variable_names=["length", "width"],
                    action_dim=2,
                    initial_mean=[0.0, 0.0],
                    checkpoint_path=checkpoint,
                )

    def test_optimizer_adapter_runs_a_real_group_update(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            variables = [
                {"name": "width", "min": 1.0, "max": 10.0, "init": 5.0, "step": 0.1},
                {"name": "length", "min": 0.5, "max": 2.0, "init": 1.0, "step": 0.1},
            ]
            config = SimpleNamespace(
                design_id="demo",
                circuit_kind="analoggym_amplifier",
                variables=variables,
                performance={"GBW": {"target": 4.0, "objective": "max"}},
                run_dir=run_dir,
                analog_gym_root=run_dir / "unused",
                data={
                    "simulation": {"measurement_contract": "demo_contract"},
                    "optimizer": {
                        "backend": "native_grpo",
                        "random_seed": 7,
                        "grpo_sigma": 0.3,
                    }
                },
            )
            adapter = AnalogGymGRPOAdapter(config, SizingLegalizer(variables))
            adapter.initialize({}, [])
            proposals = adapter.propose({}, 4)
            for proposal in proposals:
                self.assertEqual(proposal.metadata["legalized_action"], proposal.action_normalized)
                self.assertEqual(proposal.metadata["legalized_sizing"], proposal.values)
                self.assertEqual(len(proposal.metadata["requested_action"]), len(variables))
            for index, proposal in enumerate(proposals):
                adapter.observe(
                    f"cand_{index:04d}",
                    [EvidencePacket(
                        candidate_id=f"cand_{index:04d}",
                        stage="pre_sim",
                        fidelity="E1",
                        status="pass",
                        verification_scope="test",
                        metrics={"GBW": float(index + 1)},
                    )],
                    values=proposal.values,
                    performance_evaluation={"feasible": False},
                )
            self.assertEqual(adapter.native_policy.update_count, 1)
            self.assertTrue((run_dir / "optimizer" / "native_grpo_policy.json").is_file())
            self.assertEqual(proposals[-1].metadata["optimizer_backend"], "grpo_online")
            self.assertTrue(proposals[-1].metadata["grpo_update"]["updated"])

    def test_physical_feedback_does_not_break_native_group_accounting(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            variables = [{"name": "width", "min": 1.0, "max": 2.0, "init": 1.5, "step": 0.1}]
            config = SimpleNamespace(
                design_id="demo",
                top_cell="demo",
                circuit_kind="analoggym_amplifier",
                variables=variables,
                performance={"GBW": {"target": 2.0, "objective": "max"}},
                run_dir=run_dir,
                analog_gym_root=run_dir / "unused",
                data={
                    "simulation": {"measurement_contract": "demo_contract"},
                    "optimizer": {"backend": "native_grpo"},
                },
            )
            history = [{
                "candidate_id": "old",
                "values": {"width": 1.5},
                "redesign_request": {
                    "owner": "layout_optimizer",
                    "action": "repair_drc",
                    "reasons": ["magic_drc_count:2"],
                },
            }]
            adapter = AnalogGymGRPOAdapter(config, SizingLegalizer(variables))
            adapter.initialize({}, history)
            proposals = adapter.propose({}, 2)
            self.assertTrue(all(item.source == "native_grpo" for item in proposals))
            for index, proposal in enumerate(proposals):
                adapter.observe(
                    f"cand_{index}",
                    [EvidencePacket(
                        candidate_id=f"cand_{index}",
                        stage="pre_sim",
                        fidelity="E1",
                        status="pass",
                        verification_scope="test",
                        metrics={"GBW": 1.0 + index},
                    )],
                    values=proposal.values,
                )
            self.assertEqual(adapter.native_policy.update_count, 1)


if __name__ == "__main__":
    unittest.main()
