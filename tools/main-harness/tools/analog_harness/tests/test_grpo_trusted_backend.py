#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.analog_harness.config import load_harness_config
from tools.analog_harness.contracts import GRPORunRequest, RuntimeContract
from tools.analog_harness.grpo.environment import (
    ACTION_MENUS,
    SmcnrActionMapper,
    smcnr_grpo_reward_v1,
)
from tools.analog_harness.grpo.runner import GRPORunner


def _ready_runtime() -> RuntimeContract:
    return RuntimeContract(
        status="ready",
        pcs_commit="81e214dd6f622a79b6b3a0d7dd78f26bd6579b3f",
        analoggym_commit="9f2cbba1463efeb5d6160311630e5d56b297f9bf",
        pdk_identity="pdk",
        python_version="3.12",
        magic_version="8.3.411",
        netgen_version="1.5",
        ngspice_version="43",
        docker_digest=None,
        config_hash="a" * 64,
        input_hashes={},
    )


class FakeEnvironment:
    def __init__(self, run_dir: Path):
        self.run_dir = run_dir
        self.records = []
        self.action_dim = 4
        self.state_dim = 4

    def record(self, step: int, design_idx: int) -> SimpleNamespace:
        action = [((step * 4 + design_idx + index) % 7) / 3.0 - 1.0 for index in range(4)]
        candidate_id = f"cand_{step * 4 + design_idx + 1:04d}"
        self.records.append(
            SimpleNamespace(
                candidate_id=candidate_id,
                action=action,
                menu_indices={name: design_idx % len(menu) for name, menu in ACTION_MENUS.items()},
                values={name: 10.0 * menu[design_idx % len(menu)] for name, menu in ACTION_MENUS.items()},
                reward=float(design_idx) / 10.0,
                metrics={"dcgain": 70.0 + design_idx},
                metric_validity={"dcgain": {"valid": True, "reason": "measured"}},
                provenance={"seed": 42, "step": step},
            )
        )
        return SimpleNamespace(action=action, reward=float(design_idx) / 10.0)


class FakeAgent:
    def __init__(self, env: FakeEnvironment, request: GRPORunRequest, *, empty_checkpoint: bool = False):
        self.env = env
        self.request = request
        self.empty_checkpoint = empty_checkpoint
        self.calls: list[str] = []

    def rollout(self, *, num_circuits: int, verbose: bool, step: int):
        self.calls.append("rollout")
        return [self.env.record(step - 1, index) for index in range(self.request.group_size)]

    def compute_group_relative_advantages(self, episodes):
        self.calls.append("group_relative_advantage")
        return episodes

    def update_policy(self, episodes, *, verbose: bool):
        self.calls.append("policy_update")
        return 0.1, 0.2

    def save_checkpoint(self, path: Path) -> None:
        path.write_bytes(b"" if self.empty_checkpoint else b"trained-policy")


class TrustedGrpoBackendTest(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_harness_config(
            "tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml"
        )

    def test_action_mapper_exposes_exactly_384_physical_combinations(self) -> None:
        mapper = SmcnrActionMapper(self.config)
        self.assertEqual(mapper.combination_count, 384)
        low = mapper.map_action([-1.0, -1.0, -1.0, -1.0])
        high = mapper.map_action([1.0, 1.0, 1.0, 1.0])
        self.assertEqual(low.menu_indices["bias_pmos_l"], 0)
        self.assertEqual(high.menu_indices["second_stage_pmos_l"], 5)
        self.assertEqual(low.values["bias_pmos_l"], 9.4)
        self.assertEqual(high.values["second_stage_pmos_l"], 11.2)

    def test_versioned_reward_has_seventy_twenty_ten_weights(self) -> None:
        reward = smcnr_grpo_reward_v1(
            performance_score=0.5,
            novelty_score=1.0,
            coverage_score=0.25,
        )
        self.assertAlmostEqual(reward, 0.575)

    def test_fake_agent_executes_full_grpo_chain_and_writes_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir)
            environment = FakeEnvironment(run_dir)
            holder = {}

            def factory(env, request):
                holder["agent"] = FakeAgent(env, request)
                return holder["agent"]

            runner = GRPORunner(
                self.config,
                agent_factory=factory,
                environment_factory=lambda *_args, **_kwargs: environment,
                runtime_auditor=lambda _config: _ready_runtime(),
            )
            result = runner.run(
                GRPORunRequest(
                    config_path=str(self.config.path),
                    run_dir=str(run_dir),
                    seed=42,
                    steps=5,
                    group_size=4,
                )
            )
            self.assertEqual(result.status, "completed")
            self.assertEqual(result.optimizer_backend, "grpo_trained")
            self.assertEqual(len(result.candidates), 20)
            self.assertEqual(holder["agent"].calls.count("rollout"), 5)
            self.assertEqual(holder["agent"].calls.count("group_relative_advantage"), 5)
            self.assertEqual(holder["agent"].calls.count("policy_update"), 5)
            self.assertTrue(Path(result.checkpoint_path).stat().st_size)
            history = json.loads(Path(result.history_path).read_text(encoding="utf-8"))
            self.assertEqual(len(history["steps"]), 5)

    def test_strict_backend_fails_closed_without_checkpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            run_dir = Path(tmpdir)
            environment = FakeEnvironment(run_dir)
            runner = GRPORunner(
                self.config,
                agent_factory=lambda env, request: FakeAgent(
                    env, request, empty_checkpoint=True
                ),
                environment_factory=lambda *_args, **_kwargs: environment,
                runtime_auditor=lambda _config: _ready_runtime(),
            )
            result = runner.run(
                GRPORunRequest(
                    config_path=str(self.config.path),
                    run_dir=str(run_dir),
                    steps=1,
                    group_size=4,
                )
            )
            self.assertEqual(result.status, "failed")
            self.assertNotEqual(result.optimizer_backend, "grpo_trained")
            self.assertTrue(any("checkpoint" in message for message in result.messages))

    def test_strict_backend_fails_closed_when_runtime_is_blocked(self) -> None:
        blocked = _ready_runtime()
        blocked = RuntimeContract(**{**blocked.to_dict(), "status": "runtime_blocked"})
        with tempfile.TemporaryDirectory() as tmpdir:
            runner = GRPORunner(
                self.config,
                agent_factory=lambda *_args: self.fail("agent must not be created"),
                environment_factory=lambda *_args: self.fail("environment must not be created"),
                runtime_auditor=lambda _config: blocked,
            )
            result = runner.run(
                GRPORunRequest(
                    config_path=str(self.config.path),
                    run_dir=tmpdir,
                )
            )
            self.assertEqual(result.status, "runtime_blocked")
            self.assertEqual(result.candidates, [])


if __name__ == "__main__":
    unittest.main()
