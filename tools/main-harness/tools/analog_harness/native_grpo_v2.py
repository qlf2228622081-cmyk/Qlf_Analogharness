"""Recoverable block/correlated online policy used by the GRPO v2 experiments."""

from __future__ import annotations

import json
import math
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class PendingSampleV2:
    group_id: int
    sample_id: int
    requested_action: list[float]
    old_log_prob: float
    active_block: str
    active_indices: list[int]
    behavior_sigma: float
    used_correlated_direction: bool
    legalized_action: list[float] | None = None
    legalized_sizing: dict[str, float | int] | None = None
    candidate_id: str | None = None
    reward: float | None = None
    acceptance: dict[str, Any] | None = None


class NativeGRPOV2Policy:
    """Small dependency-free policy with block sigmas and a learned rank-1 direction."""

    FORMAT_VERSION = 1

    def __init__(
        self,
        *,
        design_id: str,
        measurement_contract: str,
        variable_names: list[str],
        initial_mean: list[float],
        checkpoint_path: Path,
        blocks: dict[str, list[int]],
        random_seed: int = 152,
        sigma: float = 0.25,
        learning_rate: float = 0.035,
        clip_epsilon: float = 0.2,
        update_epochs: int = 4,
        max_policy_step: float = 0.2,
        min_sigma: float = 0.03,
        max_sigma: float = 0.5,
        sigma_expand: float = 1.03,
        sigma_shrink: float = 0.9,
        fallback_patience: int = 4,
        global_exploration_fraction: float = 0.125,
        correlated_fraction: float = 0.5,
        paired_first_group: bool = True,
    ):
        self.design_id = str(design_id)
        self.measurement_contract = str(measurement_contract)
        self.variable_names = [str(value) for value in variable_names]
        self.action_dim = len(self.variable_names)
        if not self.action_dim or len(initial_mean) != self.action_dim:
            raise ValueError("native GRPO v2 requires a dimension-matched initial mean")
        self.blocks = _validate_blocks(blocks, self.action_dim)
        self.block_order = list(self.blocks)
        self.mean = [_clip(float(value)) for value in initial_mean]
        self.block_sigma = {name: float(sigma) for name in self.block_order}
        self.learning_rate = max(1.0e-8, float(learning_rate))
        self.clip_epsilon = min(0.95, max(0.0, float(clip_epsilon)))
        self.update_epochs = max(1, int(update_epochs))
        self.max_policy_step = max(1.0e-6, float(max_policy_step))
        self.min_sigma = max(1.0e-6, float(min_sigma))
        self.max_sigma = max(self.min_sigma, float(max_sigma))
        self.sigma_expand = max(1.0, float(sigma_expand))
        self.sigma_shrink = min(1.0, max(1.0e-6, float(sigma_shrink)))
        self.fallback_patience = max(1, int(fallback_patience))
        self.global_exploration_fraction = min(1.0, max(0.0, float(global_exploration_fraction)))
        self.correlated_fraction = min(1.0, max(0.0, float(correlated_fraction)))
        self.paired_first_group = bool(paired_first_group)
        self.checkpoint_path = checkpoint_path
        self.random = random.Random(int(random_seed))
        self.group_counter = 0
        self.update_count = 0
        self.no_improvement_groups = 0
        self.best_reward: float | None = None
        self.elite_action = list(self.mean)
        self.correlated_direction = [0.0] * self.action_dim
        self.pending_groups: dict[int, list[PendingSampleV2]] = {}
        self.completed_group_ids: list[int] = []
        self.invalid_group_ids: list[int] = []
        self.observation_history: list[dict[str, Any]] = []
        self.last_update: dict[str, Any] | None = None
        self.optimizer_seconds = 0.0
        self._load()

    def sample_group(self, batch_size: int) -> list[PendingSampleV2]:
        started = time.perf_counter()
        if self.pending_groups:
            raise RuntimeError("native GRPO v2 must finish or invalidate the pending group first")
        size = max(2, int(batch_size))
        self.group_counter += 1
        group_id = self.group_counter
        old_mean = list(self.mean)
        samples: list[PendingSampleV2] = []
        global_count = max(1, round(size * self.global_exploration_fraction))
        antithetic_noise: dict[int, tuple[list[float], bool]] = {}
        for sample_id in range(size):
            if sample_id == 0:
                block = "elite_center"
                # The retained elite is deterministic, not a Gaussian draw.  It is
                # evaluated for best-so-far continuity but contributes no score gradient.
                indices = []
                action = list(self.elite_action)
                sigma = max(self.block_sigma.values())
                correlated = False
            else:
                global_sample = (
                    self.paired_first_group and group_id == 1
                ) or sample_id > size - global_count
                pair_id = (sample_id - 1) // 2
                block = "global" if global_sample else self.block_order[pair_id % len(self.block_order)]
                indices = list(range(self.action_dim)) if global_sample else self.blocks[block]
                sigma = (
                    sum(self.block_sigma.values()) / len(self.block_sigma)
                    if global_sample else self.block_sigma[block]
                )
                action = list(old_mean)
                if not global_sample and pair_id in antithetic_noise:
                    base_noise, correlated = antithetic_noise[pair_id]
                    noise = [-value for value in base_noise]
                else:
                    correlated = (
                        any(abs(value) > 1.0e-12 for value in self.correlated_direction)
                        and self.random.random() < self.correlated_fraction
                    )
                    shared = self.random.gauss(0.0, sigma) if correlated else 0.0
                    noise = []
                    for index in indices:
                        delta = self.random.gauss(0.0, sigma)
                        if correlated:
                            delta = 0.7 * delta + 0.7 * shared * self.correlated_direction[index]
                        noise.append(delta)
                    if not global_sample:
                        antithetic_noise[pair_id] = (list(noise), correlated)
                for index, delta in zip(indices, noise):
                    action[index] = old_mean[index] + delta
            samples.append(PendingSampleV2(
                group_id=group_id,
                sample_id=sample_id,
                requested_action=action,
                old_log_prob=self._log_prob(action, old_mean, indices, sigma),
                active_block=block,
                active_indices=indices,
                behavior_sigma=sigma,
                used_correlated_direction=correlated,
            ))
        self.pending_groups[group_id] = samples
        self.optimizer_seconds += time.perf_counter() - started
        self._save()
        return samples

    def set_legalized(
        self,
        group_id: int,
        sample_id: int,
        action: list[float],
        sizing: dict[str, float | int],
    ) -> None:
        sample = self._sample(group_id, sample_id)
        sample.legalized_action = [_clip(float(value)) for value in action]
        sample.legalized_sizing = dict(sizing)
        self._save()

    def bind_candidate(self, group_id: int, sample_id: int, candidate_id: str) -> None:
        sample = self._sample(group_id, sample_id)
        if sample.candidate_id not in {None, str(candidate_id)}:
            raise ValueError("native GRPO v2 sample is already bound to another candidate")
        sample.candidate_id = str(candidate_id)
        self._save()

    def observe(
        self,
        group_id: int,
        sample_id: int,
        candidate_id: str,
        reward: float,
        acceptance: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        started = time.perf_counter()
        if int(group_id) in self.completed_group_ids:
            return {"updated": False, "reason": "duplicate_completed_group"}
        sample = self._sample(group_id, sample_id)
        if sample.candidate_id != str(candidate_id):
            raise ValueError("native GRPO v2 candidate/sample binding mismatch")
        if sample.reward is not None:
            return {"updated": False, "reason": "duplicate_observation"}
        sample.reward = float(reward)
        sample.acceptance = dict(acceptance or {})
        self.observation_history.append({
            "group_id": int(group_id), "sample_id": int(sample_id),
            "candidate_id": str(candidate_id), "reward": float(reward),
            "acceptance": dict(acceptance or {}), "training_valid": True,
        })
        group = self.pending_groups[int(group_id)]
        if any(item.reward is None for item in group):
            self.optimizer_seconds += time.perf_counter() - started
            self._save()
            return None
        del self.pending_groups[int(group_id)]
        result = self._update(group)
        self.completed_group_ids.append(int(group_id))
        self.optimizer_seconds += time.perf_counter() - started
        self._save()
        return result

    def invalidate_group(
        self, group_id: int, reason: str, *, sample_id: int | None = None
    ) -> dict[str, Any]:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            return {"updated": False, "reason": "group_not_pending", "group_id": int(group_id)}
        if int(group_id) not in self.invalid_group_ids:
            self.invalid_group_ids.append(int(group_id))
        if sample_id is not None:
            sample = self._sample(group_id, sample_id)
            sample.reward = 0.0
            self.observation_history.append({
                "group_id": int(group_id), "sample_id": int(sample_id),
                "candidate_id": sample.candidate_id, "reward": None,
                "acceptance": None, "training_valid": False, "reason": str(reason),
            })
        if all(sample.reward is not None for sample in group):
            del self.pending_groups[int(group_id)]
        result = {
            "updated": False,
            "reason": "group_invalidated_without_training",
            "detail": str(reason),
            "group_id": int(group_id),
        }
        self.last_update = result
        self._save()
        return result

    def discard_invalid_sample(self, group_id: int, sample_id: int) -> dict[str, Any]:
        if int(group_id) not in self.invalid_group_ids:
            raise ValueError("native GRPO v2 group is not invalid")
        return self.invalidate_group(
            group_id, "remaining_sample_of_invalid_group", sample_id=sample_id
        )

    def pending_unobserved(self) -> list[PendingSampleV2]:
        if not self.pending_groups:
            return []
        return [item for item in self.pending_groups[min(self.pending_groups)] if item.reward is None]

    def _update(self, group: list[PendingSampleV2]) -> dict[str, Any]:
        rewards = [float(item.reward) for item in group]
        legalized = [tuple(item.legalized_action or item.requested_action) for item in group]
        collision_rate = 1.0 - len(set(legalized)) / len(legalized)
        boundary_rate = sum(
            1 for item in group for value in (item.legalized_action or item.requested_action)
            if abs(value) >= 1.0 - 1.0e-12
        ) / (len(group) * self.action_dim)
        center = sum(rewards) / len(rewards)
        variance = sum((value - center) ** 2 for value in rewards) / len(rewards)
        std = math.sqrt(variance)
        if std < 1.0e-10:
            self.no_improvement_groups += 1
            self._adapt_sigmas(
                group, improved=False, collision_rate=collision_rate, boundary_rate=boundary_rate
            )
            result = {
                "updated": False, "reason": "zero_variance_group",
                "group_id": group[0].group_id, "reward_mean": center, "reward_std": std,
                "action_collision_rate": collision_rate, "boundary_rate": boundary_rate,
            }
            self.last_update = result
            return result
        advantages = [max(-5.0, min(5.0, (value - center) / std)) for value in rewards]
        before = list(self.mean)
        low, high = 1.0 - self.clip_epsilon, 1.0 + self.clip_epsilon
        for _ in range(self.update_epochs):
            gradient = [0.0] * self.action_dim
            for sample, advantage in zip(group, advantages):
                # Correlated proposals update the elite/rank-1 direction, but are
                # excluded from the diagonal score gradient because their density
                # is a different mixture distribution.
                if sample.used_correlated_direction:
                    continue
                ratio = math.exp(max(-20.0, min(20.0, self._log_prob(
                    sample.requested_action, self.mean, sample.active_indices, sample.behavior_sigma
                ) - sample.old_log_prob)))
                if (advantage >= 0.0 and ratio > high) or (advantage < 0.0 and ratio < low):
                    continue
                sigma_sq = sample.behavior_sigma ** 2
                for index in sample.active_indices:
                    gradient[index] += ratio * advantage * (
                        sample.requested_action[index] - self.mean[index]
                    ) / sigma_sq
            self.mean = [
                _clip(value + self.learning_rate * grad / len(group))
                for value, grad in zip(self.mean, gradient)
            ]
        _limit_step(before, self.mean, self.max_policy_step)
        winner = max(group, key=lambda item: float(item.reward))
        improved = self.best_reward is None or float(winner.reward) > self.best_reward + 1.0e-12
        fallback = False
        if improved:
            prior_elite = list(self.elite_action)
            self.best_reward = float(winner.reward)
            self.elite_action = list(winner.legalized_action or winner.requested_action)
            delta = [a - b for a, b in zip(self.elite_action, prior_elite)]
            norm = math.sqrt(sum(value * value for value in delta))
            if norm > 1.0e-12:
                direction = [value / norm for value in delta]
                self.correlated_direction = [
                    0.7 * old + 0.3 * new
                    for old, new in zip(self.correlated_direction, direction)
                ]
            # Keep the gradient update conservative but exploit repeatable elite
            # progress.  The step limiter below prevents one group from dragging
            # the center arbitrarily far.
            self.mean = [
                _clip(0.5 * current + 0.5 * elite)
                for current, elite in zip(self.mean, self.elite_action)
            ]
            _limit_step(before, self.mean, self.max_policy_step)
            self.no_improvement_groups = 0
        else:
            self.no_improvement_groups += 1
            if self.no_improvement_groups >= self.fallback_patience:
                self.mean = list(self.elite_action)
                self.no_improvement_groups = 0
                fallback = True
        self._adapt_sigmas(
            group, improved, collision_rate=collision_rate, boundary_rate=boundary_rate
        )
        self.update_count += 1
        result = {
            "updated": True,
            "group_id": group[0].group_id,
            "reward_mean": center,
            "reward_std": std,
            "mean_l2_delta": math.sqrt(sum((a - b) ** 2 for a, b in zip(self.mean, before))),
            "elite_improved": improved,
            "elite_fallback": fallback,
            "block_sigma": dict(self.block_sigma),
            "action_collision_rate": collision_rate,
            "boundary_rate": boundary_rate,
        }
        self.last_update = result
        return result

    def _adapt_sigmas(
        self,
        group: list[PendingSampleV2],
        improved: bool,
        collision_rate: float,
        boundary_rate: float,
    ) -> None:
        touched = {item.active_block for item in group if item.active_block in self.block_sigma}
        factor = self.sigma_shrink if collision_rate > 0.25 or boundary_rate > 0.25 else (
            self.sigma_expand if improved else self.sigma_shrink
        )
        for block in touched or self.block_order:
            self.block_sigma[block] = min(
                self.max_sigma, max(self.min_sigma, self.block_sigma[block] * factor)
            )

    @staticmethod
    def _log_prob(action: list[float], mean: list[float], indices: list[int], sigma: float) -> float:
        constant = math.log(2.0 * math.pi * sigma * sigma)
        return -0.5 * sum(((action[i] - mean[i]) / sigma) ** 2 + constant for i in indices)

    def _sample(self, group_id: int, sample_id: int) -> PendingSampleV2:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            raise ValueError(f"unknown native GRPO v2 group: {group_id}")
        sample = next((item for item in group if item.sample_id == int(sample_id)), None)
        if sample is None:
            raise ValueError(f"unknown native GRPO v2 sample: {group_id}/{sample_id}")
        return sample

    def status(self) -> dict[str, Any]:
        return {
            "algorithm": "native_grpo_v2_block_correlated",
            "validation_status": "experimental_not_validated",
            "block_sigma": dict(self.block_sigma),
            "blocks": {name: [self.variable_names[i] for i in indices] for name, indices in self.blocks.items()},
            "group_counter": self.group_counter,
            "update_count": self.update_count,
            "best_reward": self.best_reward,
            "pending_group_count": len(self.pending_groups),
            "invalid_group_ids": list(self.invalid_group_ids),
            "observation_count": len(self.observation_history),
            "optimizer_seconds": self.optimizer_seconds,
            "checkpoint": str(self.checkpoint_path),
            "last_update": self.last_update,
        }

    def _save(self) -> None:
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format_version": self.FORMAT_VERSION,
            "design_id": self.design_id,
            "measurement_contract": self.measurement_contract,
            "variable_names": self.variable_names,
            "blocks": self.blocks,
            "mean": self.mean,
            "block_sigma": self.block_sigma,
            "learning_rate": self.learning_rate,
            "clip_epsilon": self.clip_epsilon,
            "update_epochs": self.update_epochs,
            "max_policy_step": self.max_policy_step,
            "min_sigma": self.min_sigma,
            "max_sigma": self.max_sigma,
            "sigma_expand": self.sigma_expand,
            "sigma_shrink": self.sigma_shrink,
            "fallback_patience": self.fallback_patience,
            "global_exploration_fraction": self.global_exploration_fraction,
            "correlated_fraction": self.correlated_fraction,
            "paired_first_group": self.paired_first_group,
            "random_state": self.random.getstate(),
            "group_counter": self.group_counter,
            "update_count": self.update_count,
            "no_improvement_groups": self.no_improvement_groups,
            "best_reward": self.best_reward,
            "elite_action": self.elite_action,
            "correlated_direction": self.correlated_direction,
            "completed_group_ids": self.completed_group_ids,
            "invalid_group_ids": self.invalid_group_ids,
            "observation_history": self.observation_history,
            "optimizer_seconds": self.optimizer_seconds,
            "last_update": self.last_update,
            "pending_groups": {
                str(group_id): [asdict(sample) for sample in samples]
                for group_id, samples in self.pending_groups.items()
            },
        }
        temporary = self.checkpoint_path.with_suffix(self.checkpoint_path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.checkpoint_path)

    def _load(self) -> None:
        if not self.checkpoint_path.is_file():
            return
        payload = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
        identity = (
            payload.get("format_version"), payload.get("design_id"),
            payload.get("measurement_contract"), payload.get("variable_names"), payload.get("blocks"),
        )
        expected = (
            self.FORMAT_VERSION, self.design_id, self.measurement_contract,
            self.variable_names, self.blocks,
        )
        if identity != expected:
            raise ValueError("native GRPO v2 checkpoint contract/action/block mismatch")
        for name in (
            "learning_rate", "clip_epsilon", "update_epochs", "max_policy_step",
            "min_sigma", "max_sigma", "sigma_expand", "sigma_shrink", "fallback_patience",
            "global_exploration_fraction", "correlated_fraction",
            "paired_first_group",
        ):
            if payload.get(name) != getattr(self, name):
                raise ValueError(f"native GRPO v2 checkpoint hyperparameter mismatch: {name}")
        self.mean = [float(value) for value in payload["mean"]]
        self.block_sigma = {name: float(value) for name, value in payload["block_sigma"].items()}
        self.random.setstate(_as_tuple(payload["random_state"]))
        self.group_counter = int(payload["group_counter"])
        self.update_count = int(payload["update_count"])
        self.no_improvement_groups = int(payload["no_improvement_groups"])
        self.best_reward = payload.get("best_reward")
        self.elite_action = [float(value) for value in payload["elite_action"]]
        self.correlated_direction = [float(value) for value in payload["correlated_direction"]]
        self.completed_group_ids = [int(value) for value in payload["completed_group_ids"]]
        self.invalid_group_ids = [int(value) for value in payload["invalid_group_ids"]]
        self.observation_history = list(payload.get("observation_history") or [])
        self.optimizer_seconds = float(payload.get("optimizer_seconds", 0.0))
        self.last_update = payload.get("last_update")
        self.pending_groups = {
            int(group_id): [PendingSampleV2(**sample) for sample in samples]
            for group_id, samples in (payload.get("pending_groups") or {}).items()
        }


def infer_parameter_blocks(variable_names: list[str]) -> dict[str, list[int]]:
    """Infer stable circuit-semantic blocks from AnalogGym variable names."""

    buckets: dict[str, list[int]] = {}
    for index, raw_name in enumerate(variable_names):
        name = raw_name.lower()
        if "capacitor" in name or name.startswith("cap"):
            block = "compensation_capacitors"
        elif "current" in name or "biascm" in name:
            block = "bias_and_mirrors"
        elif "gm1" in name or "input" in name:
            block = "input_stage"
        elif "gm2" in name or "gm4" in name:
            block = "intermediate_stage"
        elif "gm3" in name or "gmf" in name or "output" in name:
            block = "output_stage"
        elif "load" in name or "mirror" in name:
            block = "load_stage"
        else:
            block = "other_stage"
        buckets.setdefault(block, []).append(index)
    return buckets


def _validate_blocks(blocks: dict[str, list[int]], action_dim: int) -> dict[str, list[int]]:
    result = {str(name): sorted({int(index) for index in indices}) for name, indices in blocks.items() if indices}
    flat = [index for indices in result.values() for index in indices]
    if sorted(flat) != list(range(action_dim)) or len(flat) != len(set(flat)):
        raise ValueError("native GRPO v2 blocks must partition every action dimension exactly once")
    return result


def _limit_step(before: list[float], after: list[float], maximum: float) -> None:
    norm = math.sqrt(sum((a - b) ** 2 for a, b in zip(after, before)))
    if norm <= maximum:
        return
    scale = maximum / norm
    after[:] = [_clip(b + scale * (a - b)) for a, b in zip(after, before)]


def _clip(value: float) -> float:
    return min(1.0, max(-1.0, value))


def _as_tuple(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_as_tuple(item) for item in value)
    return value
