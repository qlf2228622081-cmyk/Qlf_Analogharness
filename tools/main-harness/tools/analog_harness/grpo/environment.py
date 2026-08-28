"""PCS-owned SMCNR environment around the unmodified public GRPO agent."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from ..config import HarnessConfig
from ..legalizer import SizingLegalizer
from ..preflight import run_smcnr_preflight
from ..sim import AnalogGymTemplateSimulator
from ..spice import SpiceCandidateCompiler


ACTION_MENUS: dict[str, tuple[float, ...]] = {
    "bias_pmos_l": (0.94, 0.98, 1.00, 1.06),
    "load_nmos_l": (0.92, 1.00, 1.02, 1.08),
    "second_stage_nmos_l": (0.92, 0.98, 1.00, 1.08),
    "second_stage_pmos_l": (0.93, 0.98, 1.03, 1.05, 1.09, 1.12),
}


@dataclass(frozen=True)
class MappedAction:
    normalized: list[float]
    menu_indices: dict[str, int]
    factors: dict[str, float]
    values: dict[str, float | int]


@dataclass(frozen=True)
class EnvironmentRecord:
    candidate_id: str
    action: list[float]
    menu_indices: dict[str, int]
    values: dict[str, float | int]
    reward: float
    metrics: dict[str, Any]
    metric_validity: dict[str, Any]
    provenance: dict[str, Any]


class SmcnrActionMapper:
    def __init__(self, config: HarnessConfig):
        self.config = config
        configured = config.data.get("optimizer", {}).get("action_menus", {})
        menus = {
            name: tuple(float(item) for item in configured.get(name, expected))
            for name, expected in ACTION_MENUS.items()
        }
        if menus != ACTION_MENUS:
            raise ValueError("trusted SMCNR action menus do not match smcnr_grpo_grid_v1")
        self.menus = menus
        fixture_path = config.resolve_path(config.data["paths"]["source_fixture"])
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.base_values = SizingLegalizer(config.variables).legalize_values(fixture["values"])

    @property
    def combination_count(self) -> int:
        count = 1
        for menu in self.menus.values():
            count *= len(menu)
        return count

    def map_action(self, action: Iterable[float]) -> MappedAction:
        normalized = [min(1.0, max(-1.0, float(item))) for item in action]
        if len(normalized) != len(self.menus):
            raise ValueError(f"expected {len(self.menus)} actions, got {len(normalized)}")
        values = dict(self.base_values)
        menu_indices: dict[str, int] = {}
        factors: dict[str, float] = {}
        for raw, (name, menu) in zip(normalized, self.menus.items()):
            index = int(round((raw + 1.0) * 0.5 * (len(menu) - 1)))
            index = min(len(menu) - 1, max(0, index))
            factor = menu[index]
            menu_indices[name] = index
            factors[name] = factor
            values[name] = round(float(self.base_values[name]) * factor, 12)
        values = SizingLegalizer(self.config.variables).legalize_values(values)
        return MappedAction(
            normalized=normalized,
            menu_indices=menu_indices,
            factors=factors,
            values=values,
        )


def smcnr_grpo_reward_v1(
    *,
    performance_score: float,
    novelty_score: float,
    coverage_score: float,
) -> float:
    return (
        0.70 * float(performance_score)
        + 0.20 * float(novelty_score)
        + 0.10 * float(coverage_score)
    )


def _performance_score(
    contract: dict[str, Any],
    metrics: dict[str, Any],
    validity: dict[str, Any],
) -> float:
    scores: list[float] = []
    for name, raw_spec in contract.items():
        if not isinstance(raw_spec, dict):
            continue
        target = raw_spec.get("target")
        measured = metrics.get(name)
        metric_contract = validity.get(name, {})
        if (
            not isinstance(target, (int, float))
            or not isinstance(measured, (int, float))
            or not math.isfinite(float(measured))
            or not metric_contract.get("valid", False)
        ):
            scores.append(0.0)
            continue
        target_value = max(abs(float(target)), 1.0e-15)
        value = abs(float(measured))
        if str(raw_spec.get("objective", "max")).lower() == "min":
            score = min(1.0, target_value / max(value, 1.0e-15))
        else:
            score = min(1.0, value / target_value)
        scores.append(max(0.0, score))
    return sum(scores) / len(scores) if scores else 0.0


class SmcnrGRPOEnvironment:
    """Compile, legalize, preflight, and simulate every sampled action."""

    action_dim = 4
    state_dim = 4

    def __init__(
        self,
        config: HarnessConfig,
        run_dir: Path,
        *,
        seed: int = 42,
    ):
        self.config = config
        self.run_dir = run_dir
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.seed = int(seed)
        self.legalizer = SizingLegalizer(config.variables)
        self.compiler = SpiceCandidateCompiler(config, self.legalizer)
        self.simulator = AnalogGymTemplateSimulator(config)
        self.mapper = SmcnrActionMapper(config)
        self.records: list[EnvironmentRecord] = []
        self._seen_combinations: dict[tuple[int, ...], str] = {}
        self._candidate_counter = 0

    def reset(self):
        return np.zeros(self.state_dim, dtype=np.float32), {
            "environment": "SmcnrGRPOEnvironment",
            "reward_contract": "smcnr_grpo_reward_v1",
        }

    def close(self) -> None:
        return None

    def parallel_step(self, actions, enable_pvt: bool = False):
        if enable_pvt:
            raise ValueError("SMCNR GRPO smoke is nominal pre-layout only")
        array = np.asarray(actions, dtype=np.float32)
        if array.ndim == 1:
            array = array.reshape(1, -1)
        next_states = []
        rewards = []
        terminateds = []
        truncateds = []
        infos = []
        for action in array:
            mapped = self.mapper.map_action(action)
            self._candidate_counter += 1
            candidate_id = f"cand_{self._candidate_counter:04d}"
            compiled = self.compiler.compile(
                candidate_id,
                mapped.values,
                mapped.normalized,
                run_dir=self.run_dir,
            )
            preflight = run_smcnr_preflight(self.config, compiled)
            if preflight.status == "pass":
                packet = self.simulator.evaluate_pre_layout(compiled)
                metrics = dict(packet.metrics)
                validity = dict(packet.metric_validity)
            else:
                packet = None
                metrics = {}
                validity = {}

            combination = tuple(mapped.menu_indices[name] for name in ACTION_MENUS)
            duplicate_of = self._seen_combinations.get(combination)
            novelty = 0.0 if duplicate_of else 1.0
            if duplicate_of is None:
                self._seen_combinations[combination] = candidate_id
            coverage = len(self._seen_combinations) / float(self.mapper.combination_count)
            performance = (
                _performance_score(self.config.performance, metrics, validity)
                if packet is not None and packet.status == "pass"
                else 0.0
            )
            reward = smcnr_grpo_reward_v1(
                performance_score=performance,
                novelty_score=novelty,
                coverage_score=coverage,
            )
            if packet is None or packet.status != "pass":
                reward = -1.0

            provenance = {
                "environment": "SmcnrGRPOEnvironment",
                "environment_version": "smcnr_grpo_environment_v1",
                "reward_contract": "smcnr_grpo_reward_v1",
                "seed": self.seed,
                "sample_index": self._candidate_counter - 1,
                "duplicate_of": duplicate_of,
                "preflight_status": preflight.status,
                "preflight_artifact_hashes": preflight.artifact_hashes,
                "candidate_netlist_sha256": hashlib.sha256(
                    compiled.netlist_path.read_bytes()
                ).hexdigest(),
            }
            record = EnvironmentRecord(
                candidate_id=candidate_id,
                action=mapped.normalized,
                menu_indices=mapped.menu_indices,
                values=mapped.values,
                reward=reward,
                metrics=metrics,
                metric_validity=validity,
                provenance=provenance,
            )
            self.records.append(record)
            next_states.append(np.asarray(mapped.normalized, dtype=np.float32))
            rewards.append(reward)
            terminateds.append(False)
            truncateds.append(False)
            phase_valid = validity.get("phase_margin", {}).get("valid", False)
            phase_margin = float(metrics.get("phase_margin", 60.0)) if phase_valid else 60.0
            infos.append(
                {
                    **metrics,
                    "phase_margin (deg)": phase_margin,
                    "constraint_reward": reward,
                    "objective_rewards": {"constraint_reward": reward},
                    "real_action": [mapped.values[name] for name in ACTION_MENUS],
                    "candidate_id": candidate_id,
                    "reward_components": {
                        "performance": performance,
                        "novelty": novelty,
                        "coverage": coverage,
                    },
                }
            )
        return next_states, rewards, terminateds, truncateds, infos
