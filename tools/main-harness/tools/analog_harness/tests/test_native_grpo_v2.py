from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.models import EvidencePacket
from tools.analog_harness.native_grpo_v2 import NativeGRPOV2Policy, infer_parameter_blocks
from tools.analog_harness.optimizer import AnalogGymGRPOAdapter
from tools.analog_harness.random_local_search import RandomLocalSearchPolicy


class NativeGRPOV2PolicyTest(unittest.TestCase):
    def _policy(self, root: Path, **overrides):
        kwargs = {
            "design_id": "demo",
            "measurement_contract": "contract_v1",
            "variable_names": ["capacitor_0", "current_0_bias", "mosfet_gm1_w", "mosfet_gm3_w"],
            "initial_mean": [0.0] * 4,
            "checkpoint_path": root / "policy.json",
            "blocks": {
                "compensation": [0], "bias": [1], "input": [2], "output": [3],
            },
            "random_seed": 11,
            "sigma": 0.2,
        }
        kwargs.update(overrides)
        return NativeGRPOV2Policy(**kwargs)

    @staticmethod
    def _complete(policy, samples, rewards):
        update = None
        for sample, reward in zip(samples, rewards):
            policy.set_legalized(
                sample.group_id, sample.sample_id, sample.requested_action,
                {"x": sample.sample_id},
            )
            policy.bind_candidate(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}")
            update = policy.observe(
                sample.group_id, sample.sample_id, f"cand_{sample.sample_id}", reward,
                acceptance={"feasible": False},
            )
        return update

    def test_blocks_partition_semantic_variables(self):
        blocks = infer_parameter_blocks([
            "capacitor_0", "current_0_bias", "mosfet_8_2_w_gm1_pmos",
            "mosfet_11_1_w_gm2_pmos", "mosfet_23_1_w_gm3_nmos",
        ])
        self.assertEqual(sorted(index for values in blocks.values() for index in values), list(range(5)))
        self.assertIn("compensation_capacitors", blocks)
        self.assertIn("input_stage", blocks)
        self.assertIn("output_stage", blocks)

    def test_first_group_raw_proposals_match_random_local_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            v2 = self._policy(root / "v2")
            baseline = RandomLocalSearchPolicy(
                design_id="demo", measurement_contract="contract_v1",
                variable_names=v2.variable_names, initial_mean=[0.0] * 4,
                checkpoint_path=root / "baseline" / "policy.json",
                random_seed=11, sigma=0.2,
            )
            self.assertEqual(
                [sample.requested_action for sample in v2.sample_group(8)],
                [sample.action for sample in baseline.sample_group(8)],
            )

    def test_group_advantages_move_policy_and_center_has_no_score_gradient(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory), update_epochs=1)
            samples = policy.sample_group(5)
            self.assertEqual(samples[0].active_indices, [])
            before = list(policy.mean)
            update = self._complete(policy, samples, [0.0, 1.0, -1.0, 0.5, -0.5])
            self.assertTrue(update["updated"])
            self.assertNotEqual(policy.mean, before)

    def test_zero_variance_group_does_not_update(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory))
            update = self._complete(policy, policy.sample_group(5), [1.0] * 5)
            self.assertFalse(update["updated"])
            self.assertEqual(update["reason"], "zero_variance_group")
            self.assertEqual(policy.update_count, 0)

    def test_candidate_binding_and_duplicate_observe(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory))
            samples = policy.sample_group(5)
            sample = samples[0]
            policy.set_legalized(sample.group_id, sample.sample_id, sample.requested_action, {"x": 0})
            policy.bind_candidate(sample.group_id, sample.sample_id, "cand_a")
            with self.assertRaisesRegex(ValueError, "binding mismatch"):
                policy.observe(sample.group_id, sample.sample_id, "cand_b", 0.0)
            self.assertIsNone(policy.observe(sample.group_id, sample.sample_id, "cand_a", 0.0))
            self.assertEqual(
                policy.observe(sample.group_id, sample.sample_id, "cand_a", 0.0)["reason"],
                "duplicate_observation",
            )

    def test_checkpoint_half_group_and_rng_resume_are_exact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            policy = self._policy(root)
            samples = policy.sample_group(5)
            for sample in samples[:2]:
                policy.set_legalized(sample.group_id, sample.sample_id, sample.requested_action, {"x": 0})
                policy.bind_candidate(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}")
                policy.observe(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}", float(sample.sample_id))
            resumed = self._policy(root)
            self.assertEqual([item.sample_id for item in resumed.pending_unobserved()], [2, 3, 4])
            for sample in resumed.pending_unobserved():
                resumed.set_legalized(sample.group_id, sample.sample_id, sample.requested_action, {"x": 0})
                resumed.bind_candidate(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}")
                resumed.observe(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}", float(sample.sample_id))
            next_actions = [sample.requested_action for sample in resumed.sample_group(5)]
            again = self._policy(root)
            self.assertEqual(
                [sample.requested_action for sample in again.pending_unobserved()], next_actions
            )

    def test_infrastructure_invalidation_never_updates(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory))
            group = policy.sample_group(5)[0].group_id
            result = policy.invalidate_group(group, "parser failure")
            self.assertFalse(result["updated"])
            self.assertEqual(policy.update_count, 0)
            self.assertIn(group, policy.invalid_group_ids)

    def test_collisions_shrink_per_block_sigma(self):
        with tempfile.TemporaryDirectory() as directory:
            policy = self._policy(Path(directory), sigma_expand=1.1, sigma_shrink=0.5)
            samples = policy.sample_group(5)
            before = dict(policy.block_sigma)
            for sample in samples:
                policy.set_legalized(sample.group_id, sample.sample_id, [0.0] * 4, {"x": 0})
                policy.bind_candidate(sample.group_id, sample.sample_id, f"cand_{sample.sample_id}")
            update = None
            for sample in samples:
                update = policy.observe(
                    sample.group_id, sample.sample_id, f"cand_{sample.sample_id}",
                    float(sample.sample_id), acceptance={"feasible": False},
                )
            self.assertGreater(update["action_collision_rate"], 0.25)
            self.assertTrue(all(policy.block_sigma[name] < before[name] for name in before))

    def test_checkpoint_rejects_hyperparameter_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._policy(root).sample_group(5)
            with self.assertRaisesRegex(ValueError, "hyperparameter mismatch"):
                self._policy(root, learning_rate=0.2)

    def test_auto_backend_selects_resumable_random_local_and_never_v2(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            variables = [{"name": "width", "min": 1.0, "max": 9.0, "init": 5.0, "step": 0.1}]
            config = SimpleNamespace(
                design_id="demo", circuit_kind="test", variables=variables,
                performance={"GBW": {"target": 2.0, "objective": "max"}},
                run_dir=root, analog_gym_root=root / "unused",
                data={
                    "simulation": {"measurement_contract": "contract_v1"},
                    "optimizer": {"backend": "auto", "random_seed": 11, "grpo_sigma": 0.2},
                },
            )
            adapter = AnalogGymGRPOAdapter(config, SizingLegalizer(variables))
            adapter.initialize({}, [])
            proposals = adapter.propose({}, 4)
            self.assertTrue(all(item.source == "random_local_search" for item in proposals))
            self.assertTrue(all(item.metadata["auto_grpo_invocation_allowed"] is False for item in proposals))
            self.assertIsNone(adapter.native_policy_v2)
            for index, proposal in enumerate(proposals):
                candidate_id = f"cand_{index}"
                adapter.bind_candidate(proposal, candidate_id)
                adapter.observe(candidate_id, [EvidencePacket(
                    candidate_id=candidate_id, stage="pre_sim", fidelity="E1", status="pass",
                    verification_scope="test", metrics={"GBW": float(index)},
                )], values=proposal.values, performance_evaluation={"feasible": False})
            self.assertEqual(adapter.auto_local_policy.center_update_count, 1)


if __name__ == "__main__":
    unittest.main()
