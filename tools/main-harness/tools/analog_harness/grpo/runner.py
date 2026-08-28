"""Strict runner that drives the pinned public GRPO core as a black box."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import random
import sys
from pathlib import Path
from typing import Any, Callable

import numpy as np

from ..config import HarnessConfig
from ..contracts import GRPOCandidate, GRPORunRequest, GRPORunResult, RuntimeContract
from ..runtime import audit_runtime
from .environment import SmcnrGRPOEnvironment


AgentFactory = Callable[[Any, GRPORunRequest], Any]
EnvironmentFactory = Callable[[HarnessConfig, Path, int], Any]
RuntimeAuditor = Callable[[HarnessConfig], RuntimeContract]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GRPORunner:
    def __init__(
        self,
        config: HarnessConfig,
        *,
        agent_factory: AgentFactory | None = None,
        environment_factory: EnvironmentFactory | None = None,
        runtime_auditor: RuntimeAuditor = audit_runtime,
    ):
        self.config = config
        self.agent_factory = agent_factory
        self.environment_factory = environment_factory
        self.runtime_auditor = runtime_auditor

    def run(self, request: GRPORunRequest) -> GRPORunResult:
        run_dir = Path(request.run_dir).expanduser().resolve()
        run_dir.mkdir(parents=True, exist_ok=True)
        runtime = self.runtime_auditor(self.config)
        runtime_path = run_dir / "runtime_contract.json"
        runtime_path.write_text(runtime.to_json(), encoding="utf-8")
        if runtime.status != "ready":
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="runtime_blocked",
                    optimizer_backend="smcnr_grpo_strict_unavailable",
                    messages=list(runtime.mismatches) or ["runtime contract is not ready"],
                ),
            )

        if self.config.data.get("optimizer", {}).get("backend") != "smcnr_grpo_trained":
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_unavailable",
                    messages=["optimizer.backend must be smcnr_grpo_trained"],
                ),
            )
        if request.steps <= 0 or request.group_size <= 1:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_unavailable",
                    messages=["GRPO requires steps > 0 and group_size > 1"],
                ),
            )

        random.seed(request.seed)
        np.random.seed(request.seed)
        try:
            environment = self._create_environment(run_dir, request)
            agent = self._create_agent(environment, request, run_dir)
        except Exception as exc:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_unavailable",
                    messages=[f"strict GRPO backend initialization failed: {exc}"],
                ),
            )

        history_steps: list[dict[str, Any]] = []
        rollout_calls = 0
        advantage_calls = 0
        policy_updates = 0
        try:
            for step in range(1, request.steps + 1):
                episodes = agent.rollout(num_circuits=1, verbose=False, step=step)
                rollout_calls += 1
                if len(episodes) != request.group_size:
                    raise RuntimeError(
                        f"rollout returned {len(episodes)} episodes, expected {request.group_size}"
                    )
                episodes = agent.compute_group_relative_advantages(episodes)
                advantage_calls += 1
                loss, grad_norm = agent.update_policy(episodes, verbose=False)
                policy_updates += 1
                history_steps.append(
                    {
                        "step": step,
                        "episode_count": len(episodes),
                        "rewards": [float(item.reward) for item in episodes],
                        "loss": float(loss),
                        "grad_norm": float(grad_norm),
                    }
                )
        except Exception as exc:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_failed",
                    messages=[f"strict GRPO training failed: {exc}"],
                ),
            )

        if not (
            rollout_calls == request.steps
            and advantage_calls == request.steps
            and policy_updates == request.steps
        ):
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_failed",
                    messages=["rollout, group-relative advantage, or policy update was not executed"],
                ),
            )

        checkpoint_path = run_dir / "policy_checkpoint.pt"
        try:
            self._save_checkpoint(agent, checkpoint_path)
        except Exception as exc:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_failed",
                    messages=[f"policy checkpoint creation failed: {exc}"],
                ),
            )
        if not checkpoint_path.is_file() or checkpoint_path.stat().st_size == 0:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_failed",
                    messages=["policy checkpoint is missing or empty"],
                ),
            )

        records = list(getattr(environment, "records", []))
        expected_records = request.steps * request.group_size
        if len(records) != expected_records:
            return self._write_result(
                run_dir,
                GRPORunResult(
                    status="failed",
                    optimizer_backend="smcnr_grpo_strict_failed",
                    messages=[
                        f"environment recorded {len(records)} candidates, expected {expected_records}"
                    ],
                ),
            )
        candidates = [
            GRPOCandidate(
                candidate_id=str(record.candidate_id),
                action=[float(item) for item in record.action],
                menu_indices=dict(record.menu_indices),
                values=dict(record.values),
                reward=float(record.reward),
                metrics=dict(record.metrics),
                metric_validity=dict(record.metric_validity),
                provenance=dict(record.provenance),
            )
            for record in records
        ]
        history_path = run_dir / "training_history.json"
        history_path.write_text(
            json.dumps(
                {
                    "history_version": "smcnr_grpo_history_v1",
                    "seed": request.seed,
                    "steps": history_steps,
                    "rollout_calls": rollout_calls,
                    "group_relative_advantage_calls": advantage_calls,
                    "policy_update_calls": policy_updates,
                    "candidate_hash_sequence": [
                        candidate.provenance.get("candidate_netlist_sha256")
                        for candidate in candidates
                    ],
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        return self._write_result(
            run_dir,
            GRPORunResult(
                status="completed",
                optimizer_backend="grpo_trained",
                candidates=candidates,
                checkpoint_path=str(checkpoint_path),
                history_path=str(history_path),
                artifact_hashes={
                    "policy_checkpoint": _sha256(checkpoint_path),
                    "training_history": _sha256(history_path),
                    "runtime_contract": _sha256(runtime_path),
                },
            ),
        )

    def _create_environment(self, run_dir: Path, request: GRPORunRequest):
        if self.environment_factory is not None:
            return self.environment_factory(self.config, run_dir, request.seed)
        return SmcnrGRPOEnvironment(self.config, run_dir, seed=request.seed)

    def _create_agent(self, environment: Any, request: GRPORunRequest, run_dir: Path):
        if self.agent_factory is not None:
            return self.agent_factory(environment, request)
        analog_root = self.config.analog_gym_root
        expected = str(self.config.data["runtime"]["analoggym_commit"])
        if not (analog_root / "grpo.py").is_file():
            raise FileNotFoundError(f"pinned GRPO source not found: {analog_root / 'grpo.py'}")
        if str(analog_root) not in sys.path:
            sys.path.insert(0, str(analog_root))
        grpo_module = importlib.import_module("grpo")
        try:
            import torch
        except ImportError as exc:
            raise RuntimeError("PyTorch is required by the pinned GRPO backend") from exc
        torch.manual_seed(request.seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(request.seed)
        torch.use_deterministic_algorithms(True, warn_only=True)

        class SmcnrGaussianPolicy(torch.nn.Module):
            def __init__(self, state_dim: int, action_dim: int):
                super().__init__()
                self.body = torch.nn.Sequential(
                    torch.nn.Linear(state_dim, 32),
                    torch.nn.Tanh(),
                    torch.nn.Linear(32, 32),
                    torch.nn.Tanh(),
                    torch.nn.Linear(32, action_dim),
                )
                self.log_std = torch.nn.Parameter(torch.full((action_dim,), -0.7))

            def forward(self, state):
                flattened = state.reshape(state.shape[0], -1)
                mean = torch.tanh(self.body(flattened))
                std = torch.exp(self.log_std).expand_as(mean)
                return mean, std

        policy = SmcnrGaussianPolicy(environment.state_dim, environment.action_dim)
        previous_cwd = Path.cwd()
        try:
            os.chdir(run_dir)
            agent = grpo_module.GRPOAgent(
                environment,
                policy,
                circuit_name="smcnr_trusted_data_factory_v1",
                num_designs_per_circuit=request.group_size,
                device="cpu",
                use_vae=False,
                objective_keys=["constraint_reward"],
                objective_weights={"constraint_reward": 1.0},
                covariance_whitening_enabled=False,
                initial_reset_state=np.zeros(environment.state_dim, dtype=np.float32),
                initial_reset_info={"pinned_analoggym_commit": expected},
                ppo_epochs=2,
            )
        finally:
            os.chdir(previous_cwd)
        return agent

    @staticmethod
    def _save_checkpoint(agent: Any, path: Path) -> None:
        save = getattr(agent, "save_checkpoint", None)
        if callable(save):
            save(path)
            return
        lightweight = getattr(agent, "to_lightweight", None)
        if not callable(lightweight):
            raise RuntimeError("GRPOAgent does not expose a checkpoint payload")
        import torch

        torch.save(lightweight(), path)

    @staticmethod
    def _write_result(run_dir: Path, result: GRPORunResult) -> GRPORunResult:
        (run_dir / "grpo_run_result.json").write_text(
            result.to_json(),
            encoding="utf-8",
        )
        return result
