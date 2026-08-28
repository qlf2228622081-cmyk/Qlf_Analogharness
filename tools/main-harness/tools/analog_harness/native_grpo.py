"""Dependency-free online GRPO policy for normalized sizing actions.

This module implements the group-relative, clipped policy update needed by the
analog harness.  It deliberately keeps a diagonal Gaussian policy with a fixed
standard deviation so that circuit simulation remains the expensive part of
the loop and the optimizer can run in the existing EDA container without a
PyTorch installation.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class PendingSample:
    group_id: int
    sample_id: int
    action: list[float]
    old_log_prob: float
    legalized_action: list[float] | None = None
    reward: float | None = None
    candidate_id: str | None = None


class NativeGRPOPolicy:
    """Online diagonal-Gaussian GRPO policy over actions in ``[-1, 1]``."""

    FORMAT_VERSION = 3

    def __init__(
        self,
        *,
        design_id: str,
        measurement_contract: str,
        variable_names: list[str],
        action_dim: int,
        initial_mean: list[float],
        checkpoint_path: Path,
        random_seed: int = 152,
        sigma: float = 0.25,
        learning_rate: float = 0.05,
        clip_epsilon: float = 0.2,
        update_epochs: int = 4,
        max_policy_step: float = 0.25,
        sigma_decay: float = 0.98,
        min_sigma: float = 0.03,
    ):
        if action_dim <= 0 or len(initial_mean) != action_dim:
            raise ValueError("native GRPO requires a non-empty, dimension-matched action mean")
        self.design_id = design_id
        self.measurement_contract = str(measurement_contract)
        self.variable_names = [str(name) for name in variable_names]
        self.action_dim = action_dim
        if len(self.variable_names) != action_dim:
            raise ValueError("native GRPO variable order must match action_dim")
        self.mean = [_clip(float(value)) for value in initial_mean]
        self.sigma = max(1.0e-3, float(sigma))
        self.learning_rate = max(1.0e-6, float(learning_rate))
        self.clip_epsilon = min(0.95, max(0.0, float(clip_epsilon)))
        self.update_epochs = max(1, int(update_epochs))
        self.max_policy_step = max(1.0e-3, float(max_policy_step))
        self.sigma_decay = min(1.0, max(1.0e-6, float(sigma_decay)))
        self.min_sigma = min(self.sigma, max(1.0e-3, float(min_sigma)))
        self.checkpoint_path = checkpoint_path
        self.random = random.Random(int(random_seed))
        self.group_counter = 0
        self.update_count = 0
        self.pending_groups: dict[int, list[PendingSample]] = {}
        self.last_update: dict[str, Any] | None = None
        self._load_checkpoint()

    def sample_group(self, batch_size: int) -> list[PendingSample]:
        size = max(1, int(batch_size))
        self.group_counter += 1
        group_id = self.group_counter
        old_mean = list(self.mean)
        samples: list[PendingSample] = []
        for index in range(size):
            if index == 0:
                action = list(old_mean)
            else:
                # Preserve the actual Gaussian draw.  Boundary clipping belongs to
                # the deterministic legalizer; clipping here would create point
                # masses whose likelihood is not the ordinary Gaussian density.
                action = [value + self.random.gauss(0.0, self.sigma) for value in old_mean]
            samples.append(
                PendingSample(
                    group_id=group_id,
                    sample_id=index,
                    action=action,
                    old_log_prob=self._log_prob(action, old_mean),
                )
            )
        self.pending_groups[group_id] = samples
        self._save_checkpoint()
        return samples

    def observe(
        self,
        group_id: int,
        action: list[float],
        reward: float,
        *,
        sample_id: int | None = None,
    ) -> dict[str, Any] | None:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            return {
                "updated": False,
                "reason": "duplicate_observation_ignored_for_completed_group",
                "group_id": int(group_id),
            }
        if sample_id is None:
            sample = next((item for item in group if item.reward is None and item.action == action), None)
            duplicate = next((item for item in group if item.reward is not None and item.action == action), None)
        else:
            sample = next((item for item in group if item.sample_id == int(sample_id)), None)
            duplicate = sample if sample is not None and sample.reward is not None else None
            if duplicate is not None:
                sample = None
        if duplicate is not None:
            return {
                "updated": False,
                "reason": "duplicate_observation_ignored",
                "group_id": int(group_id),
                "sample_id": duplicate.sample_id,
                "candidate_id": duplicate.candidate_id,
            }
        if sample is None:
            raise ValueError(f"native GRPO action is not pending in group {group_id}")
        sample.reward = float(reward)
        if any(item.reward is None for item in group):
            self._save_checkpoint()
            return None
        del self.pending_groups[int(group_id)]
        result = self._update(group)
        self._save_checkpoint()
        return result

    def bind_candidate(self, group_id: int, sample_id: int, candidate_id: str) -> None:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            raise ValueError(f"unknown native GRPO group: {group_id}")
        sample = next((item for item in group if item.sample_id == int(sample_id)), None)
        if sample is None:
            raise ValueError(f"unknown native GRPO sample: {group_id}/{sample_id}")
        if sample.candidate_id not in {None, str(candidate_id)}:
            raise ValueError(
                f"native GRPO sample {group_id}/{sample_id} already bound to {sample.candidate_id}"
            )
        sample.candidate_id = str(candidate_id)
        self._save_checkpoint()

    def pending_unobserved(self) -> list[PendingSample]:
        if not self.pending_groups:
            return []
        oldest = self.pending_groups[min(self.pending_groups)]
        return [sample for sample in oldest if sample.reward is None]

    def set_legalized_action(
        self, group_id: int, sample_id: int, legalized_action: list[float]
    ) -> None:
        """Bind execution provenance without changing the sampled policy action.

        The Gaussian likelihood belongs to the requested stochastic action.  The
        legalizer is a deterministic environment transform and may be discrete or
        many-to-one, so recomputing a density at its output biases the update.
        """

        group = self.pending_groups.get(int(group_id))
        if group is None:
            raise ValueError(f"unknown native GRPO group: {group_id}")
        sample = next((item for item in group if item.sample_id == int(sample_id)), None)
        if sample is None:
            raise ValueError(f"unknown native GRPO sample: {group_id}/{sample_id}")
        sample.legalized_action = [_clip(float(value)) for value in legalized_action]
        self._save_checkpoint()

    def status(self) -> dict[str, Any]:
        return {
            "algorithm": "group_relative_policy_optimization",
            "implementation": "native_diagonal_gaussian_clipped_policy",
            "action_dim": self.action_dim,
            "measurement_contract": self.measurement_contract,
            "variable_names": self.variable_names,
            "sigma": self.sigma,
            "learning_rate": self.learning_rate,
            "clip_epsilon": self.clip_epsilon,
            "update_epochs": self.update_epochs,
            "max_policy_step": self.max_policy_step,
            "sigma_decay": self.sigma_decay,
            "min_sigma": self.min_sigma,
            "group_counter": self.group_counter,
            "update_count": self.update_count,
            "checkpoint": str(self.checkpoint_path),
            "last_update": self.last_update,
            "pending_group_count": len(self.pending_groups),
        }

    def _update(self, group: list[PendingSample]) -> dict[str, Any]:
        rewards = [float(item.reward) for item in group if item.reward is not None]
        reward_mean = sum(rewards) / len(rewards)
        variance = sum((value - reward_mean) ** 2 for value in rewards) / len(rewards)
        reward_std = math.sqrt(variance)
        if len(group) < 2 or reward_std < 1.0e-12:
            result = {
                "updated": False,
                "reason": "group_requires_two_distinct_rewards",
                "group_id": group[0].group_id,
                "group_size": len(group),
                "reward_mean": reward_mean,
                "reward_std": reward_std,
            }
            self.last_update = result
            return result

        advantages = [(float(item.reward) - reward_mean) / reward_std for item in group]
        mean_before = list(self.mean)
        sigma_sq = self.sigma * self.sigma
        ratio_low = 1.0 - self.clip_epsilon
        ratio_high = 1.0 + self.clip_epsilon
        for _ in range(self.update_epochs):
            gradient = [0.0] * self.action_dim
            for sample, advantage in zip(group, advantages):
                ratio = math.exp(min(20.0, max(-20.0, self._log_prob(sample.action, self.mean) - sample.old_log_prob)))
                clipped = (advantage >= 0.0 and ratio > ratio_high) or (
                    advantage < 0.0 and ratio < ratio_low
                )
                if clipped:
                    continue
                weight = ratio * advantage
                for index, (action_value, mean_value) in enumerate(zip(sample.action, self.mean)):
                    gradient[index] += weight * (action_value - mean_value) / sigma_sq
            scale = self.learning_rate / len(group)
            self.mean = [_clip(value + scale * grad) for value, grad in zip(self.mean, gradient)]

        delta_norm = math.sqrt(sum((after - before) ** 2 for before, after in zip(mean_before, self.mean)))
        if delta_norm > self.max_policy_step:
            ratio = self.max_policy_step / delta_norm
            self.mean = [
                _clip(before + ratio * (after - before))
                for before, after in zip(mean_before, self.mean)
            ]

        sigma_before = self.sigma
        self.sigma = max(self.min_sigma, self.sigma * self.sigma_decay)
        self.update_count += 1
        result = {
            "updated": True,
            "group_id": group[0].group_id,
            "group_size": len(group),
            "reward_mean": reward_mean,
            "reward_std": reward_std,
            "reward_min": min(rewards),
            "reward_max": max(rewards),
            "mean_l2_delta": math.sqrt(
                sum((after - before) ** 2 for before, after in zip(mean_before, self.mean))
            ),
            "sigma_before": sigma_before,
            "sigma_after": self.sigma,
        }
        self.last_update = result
        return result

    def _log_prob(self, action: list[float], mean: list[float]) -> float:
        constant = math.log(2.0 * math.pi * self.sigma * self.sigma)
        return -0.5 * sum(
            ((action_value - mean_value) / self.sigma) ** 2 + constant
            for action_value, mean_value in zip(action, mean)
        )

    def _load_checkpoint(self) -> None:
        if not self.checkpoint_path.is_file():
            return
        payload = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
        format_version = payload.get("format_version")
        if format_version not in {2, self.FORMAT_VERSION}:
            raise ValueError(f"unsupported native GRPO checkpoint: {self.checkpoint_path}")
        if payload.get("design_id") != self.design_id or payload.get("action_dim") != self.action_dim:
            raise ValueError(f"native GRPO checkpoint does not match {self.design_id}")
        if payload.get("measurement_contract") != self.measurement_contract:
            raise ValueError("native GRPO checkpoint measurement contract mismatch")
        if payload.get("variable_names") != self.variable_names:
            raise ValueError("native GRPO checkpoint sizing variable order mismatch")
        self.mean = [_clip(float(value)) for value in payload["mean"]]
        self.sigma = max(self.min_sigma, float(payload.get("sigma", self.sigma)))
        self.group_counter = int(payload.get("group_counter", 0))
        self.update_count = int(payload.get("update_count", 0))
        self.last_update = payload.get("last_update")
        state = payload.get("random_state")
        if isinstance(state, list):
            self.random.setstate(_as_tuple(state))
        raw_groups = payload.get("pending_groups") or {}
        if format_version == 2 and raw_groups:
            raise ValueError(
                "native GRPO v2 checkpoint has pending samples whose pre-legalization "
                "actions cannot be recovered safely"
            )
        self.pending_groups = {
            int(group_id): [
                PendingSample(
                    group_id=int(item["group_id"]),
                    sample_id=int(item["sample_id"]),
                    action=[float(value) for value in item["action"]],
                    old_log_prob=float(item["old_log_prob"]),
                    legalized_action=(
                        None
                        if item.get("legalized_action") is None
                        else [float(value) for value in item["legalized_action"]]
                    ),
                    reward=None if item.get("reward") is None else float(item["reward"]),
                    candidate_id=None if item.get("candidate_id") is None else str(item["candidate_id"]),
                )
                for item in samples
            ]
            for group_id, samples in raw_groups.items()
        }

    def _save_checkpoint(self) -> None:
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format_version": self.FORMAT_VERSION,
            "design_id": self.design_id,
            "measurement_contract": self.measurement_contract,
            "variable_names": self.variable_names,
            "action_dim": self.action_dim,
            "mean": self.mean,
            "sigma": self.sigma,
            "learning_rate": self.learning_rate,
            "clip_epsilon": self.clip_epsilon,
            "update_epochs": self.update_epochs,
            "max_policy_step": self.max_policy_step,
            "sigma_decay": self.sigma_decay,
            "min_sigma": self.min_sigma,
            "group_counter": self.group_counter,
            "update_count": self.update_count,
            "last_update": self.last_update,
            "random_state": self.random.getstate(),
            "pending_groups": {
                str(group_id): [
                    {
                        "group_id": sample.group_id,
                        "sample_id": sample.sample_id,
                        "action": sample.action,
                        "old_log_prob": sample.old_log_prob,
                        "legalized_action": sample.legalized_action,
                        "reward": sample.reward,
                        "candidate_id": sample.candidate_id,
                    }
                    for sample in samples
                ]
                for group_id, samples in self.pending_groups.items()
            },
        }
        temporary = self.checkpoint_path.with_suffix(self.checkpoint_path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.checkpoint_path)


def _clip(value: float) -> float:
    return min(1.0, max(-1.0, value))


def _as_tuple(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_as_tuple(item) for item in value)
    return value
