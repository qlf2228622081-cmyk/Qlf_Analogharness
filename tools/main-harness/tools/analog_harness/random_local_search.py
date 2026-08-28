"""Resumable non-learning random local-search baseline for search benchmarks."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class LocalSearchSample:
    group_id: int
    sample_id: int
    action: list[float]
    legalized_action: list[float] | None = None
    reward: float | None = None
    candidate_id: str | None = None


class RandomLocalSearchPolicy:
    """Sample around the best observed action without gradient/policy updates."""

    FORMAT_VERSION = 2

    def __init__(
        self,
        *,
        design_id: str,
        measurement_contract: str,
        variable_names: list[str],
        initial_mean: list[float],
        checkpoint_path: Path,
        random_seed: int,
        sigma: float,
    ):
        if not initial_mean or len(variable_names) != len(initial_mean):
            raise ValueError("random local search requires a dimension-matched initial action")
        self.design_id = str(design_id)
        self.measurement_contract = str(measurement_contract)
        self.variable_names = [str(name) for name in variable_names]
        self.action_dim = len(initial_mean)
        self.mean = [_clip(float(value)) for value in initial_mean]
        self.best_action = list(self.mean)
        self.best_reward: float | None = None
        self.sigma = max(1.0e-6, float(sigma))
        self.checkpoint_path = checkpoint_path
        self.random = random.Random(int(random_seed))
        self.group_counter = 0
        self.center_update_count = 0
        self.pending_groups: dict[int, list[LocalSearchSample]] = {}
        self.invalid_group_ids: list[int] = []
        self._load()

    def sample_group(self, batch_size: int) -> list[LocalSearchSample]:
        size = max(1, int(batch_size))
        self.group_counter += 1
        samples = []
        for index in range(size):
            action = list(self.mean) if index == 0 else [
                value + self.random.gauss(0.0, self.sigma) for value in self.mean
            ]
            samples.append(LocalSearchSample(self.group_counter, index, action))
        self.pending_groups[self.group_counter] = samples
        self._save()
        return samples

    def pending_unobserved(self) -> list[LocalSearchSample]:
        if not self.pending_groups:
            return []
        group = self.pending_groups[min(self.pending_groups)]
        return [sample for sample in group if sample.reward is None]

    def set_legalized_action(self, group_id: int, sample_id: int, action: list[float]) -> None:
        sample = self._sample(group_id, sample_id)
        sample.legalized_action = [_clip(float(value)) for value in action]
        self._save()

    def bind_candidate(self, group_id: int, sample_id: int, candidate_id: str) -> None:
        sample = self._sample(group_id, sample_id)
        if sample.candidate_id not in {None, str(candidate_id)}:
            raise ValueError(f"local-search sample already bound to {sample.candidate_id}")
        sample.candidate_id = str(candidate_id)
        self._save()

    def observe(self, group_id: int, sample_id: int, reward: float) -> dict[str, Any]:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            return {"updated": False, "reason": "duplicate_completed_group"}
        sample = self._sample(group_id, sample_id)
        if sample.reward is not None:
            return {"updated": False, "reason": "duplicate_observation"}
        sample.reward = float(reward)
        if any(item.reward is None for item in group):
            self._save()
            return {"updated": False, "reason": "group_incomplete"}
        winner = max(group, key=lambda item: float(item.reward))
        moved = self.best_reward is None or float(winner.reward) > self.best_reward
        if moved:
            self.best_reward = float(winner.reward)
            self.best_action = list(winner.legalized_action or winner.action)
            self.mean = list(winner.legalized_action or winner.action)
            self.center_update_count += 1
        del self.pending_groups[int(group_id)]
        result = {
            "updated": moved,
            "reason": "best_so_far_center_update" if moved else "no_best_so_far_improvement",
            "group_id": int(group_id),
            "best_reward": self.best_reward,
            "center_update_count": self.center_update_count,
            "policy_learning": False,
        }
        self._save()
        return result

    def discard_invalid_sample(self, group_id: int, sample_id: int, reason: str) -> dict[str, Any]:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            return {"updated": False, "reason": "invalid_group_already_discarded"}
        if int(group_id) not in self.invalid_group_ids:
            self.invalid_group_ids.append(int(group_id))
        self._sample(group_id, sample_id).reward = 0.0
        if all(item.reward is not None for item in group):
            del self.pending_groups[int(group_id)]
        self._save()
        return {
            "updated": False, "reason": "group_invalidated_without_center_update",
            "detail": str(reason), "group_id": int(group_id), "sample_id": int(sample_id),
        }

    def status(self) -> dict[str, Any]:
        return {
            "algorithm": "grouped_best_so_far_random_local_search",
            "policy_learning": False,
            "sigma": self.sigma,
            "group_counter": self.group_counter,
            "center_update_count": self.center_update_count,
            "best_reward": self.best_reward,
            "pending_group_count": len(self.pending_groups),
            "invalid_group_ids": list(self.invalid_group_ids),
            "checkpoint": str(self.checkpoint_path),
        }

    def _sample(self, group_id: int, sample_id: int) -> LocalSearchSample:
        group = self.pending_groups.get(int(group_id))
        if group is None:
            raise ValueError(f"unknown local-search group: {group_id}")
        sample = next((item for item in group if item.sample_id == int(sample_id)), None)
        if sample is None:
            raise ValueError(f"unknown local-search sample: {group_id}/{sample_id}")
        return sample

    def _load(self) -> None:
        if not self.checkpoint_path.is_file():
            return
        payload = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
        expected = (self.design_id, self.measurement_contract, self.variable_names, self.action_dim)
        actual = (
            payload.get("design_id"), payload.get("measurement_contract"),
            payload.get("variable_names"), payload.get("action_dim"),
        )
        format_version = payload.get("format_version")
        if format_version not in {1, self.FORMAT_VERSION} or actual != expected:
            raise ValueError("random local-search checkpoint contract/action mismatch")
        if format_version == 1 and payload.get("pending_groups"):
            raise ValueError(
                "random local-search v1 pending checkpoint lost raw pre-legalization actions"
            )
        if abs(float(payload.get("sigma", self.sigma)) - self.sigma) > 1.0e-12:
            raise ValueError("random local-search checkpoint sigma mismatch")
        self.mean = [float(value) for value in payload["mean"]]
        self.best_action = [float(value) for value in payload["best_action"]]
        self.best_reward = payload.get("best_reward")
        self.group_counter = int(payload.get("group_counter", 0))
        self.center_update_count = int(payload.get("center_update_count", 0))
        self.invalid_group_ids = [int(value) for value in payload.get("invalid_group_ids", [])]
        self.random.setstate(_as_tuple(payload["random_state"]))
        self.pending_groups = {
            int(group_id): [LocalSearchSample(**item) for item in samples]
            for group_id, samples in (payload.get("pending_groups") or {}).items()
        }

    def _save(self) -> None:
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format_version": self.FORMAT_VERSION,
            "design_id": self.design_id,
            "measurement_contract": self.measurement_contract,
            "variable_names": self.variable_names,
            "action_dim": self.action_dim,
            "mean": self.mean,
            "best_action": self.best_action,
            "best_reward": self.best_reward,
            "sigma": self.sigma,
            "group_counter": self.group_counter,
            "center_update_count": self.center_update_count,
            "invalid_group_ids": self.invalid_group_ids,
            "random_state": self.random.getstate(),
            "pending_groups": {
                str(group_id): [sample.__dict__ for sample in samples]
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
