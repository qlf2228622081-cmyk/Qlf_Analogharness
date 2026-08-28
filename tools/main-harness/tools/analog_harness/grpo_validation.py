"""Offline reward audit and cheap deterministic GRPO-v2 ablations."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path
from typing import Any

from .models import EvidencePacket
from .native_grpo import NativeGRPOPolicy
from .native_grpo_v2 import NativeGRPOV2Policy
from .performance import evaluate_learning_reward
from .random_local_search import RandomLocalSearchPolicy


REWARD_MODES = (
    "strict_capped",
    "uncapped_normalized_deficit",
    "log_scaled_normalized_deficit",
    "worst_violation_aware",
)


def audit_historical_rewards(source_roots: list[Path], output_dir: Path) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    parse_failures: list[dict[str, str]] = []
    for root in source_roots:
        for state_path in sorted(root.rglob("state.json")):
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
                contract = _contract_from_state(state)
                evidence = [EvidencePacket(**item) for item in state.get("evidence", [])]
                if not contract or not evidence:
                    continue
                modes = {
                    mode: evaluate_learning_reward(contract, evidence, mode=mode)
                    for mode in REWARD_MODES
                }
                reference = modes["log_scaled_normalized_deficit"]
                records.append({
                    "state_path": str(state_path),
                    "design_id": state.get("design_id"),
                    "candidate_id": state.get("candidate_id"),
                    "feasible": reference.get("feasible") is True,
                    "hard_violation_count": reference.get("hard_violation_count", _hard_count(state)),
                    "maximum_normalized_deficit": reference.get("maximum_normalized_deficit", math.inf),
                    "normalized_deficit_total": reference.get("normalized_deficit_total", math.inf),
                    "rewards": {mode: result["scalar"] for mode, result in modes.items()},
                })
            except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
                parse_failures.append({"state_path": str(state_path), "message": str(exc)})
    by_mode: dict[str, Any] = {}
    comparable_pairs = 0
    ordered_pairs: list[tuple[int, int]] = []
    for left in range(len(records)):
        for right in range(left + 1, len(records)):
            if records[left]["design_id"] != records[right]["design_id"]:
                continue
            left_key, right_key = _acceptance_key(records[left]), _acceptance_key(records[right])
            if left_key == right_key:
                continue
            comparable_pairs += 1
            ordered_pairs.append((left, right) if left_key < right_key else (right, left))
    for mode in REWARD_MODES:
        concordant = sum(
            records[better]["rewards"][mode] > records[worse]["rewards"][mode]
            for better, worse in ordered_pairs
        )
        ties = sum(
            records[better]["rewards"][mode] == records[worse]["rewards"][mode]
            for better, worse in ordered_pairs
        )
        by_mode[mode] = {
            "comparable_pair_count": comparable_pairs,
            "strictly_concordant_pair_count": concordant,
            "reward_tie_pair_count": ties,
            "strict_concordance_rate": concordant / comparable_pairs if comparable_pairs else None,
        }
    summary = {
        "schema_version": "analog_harness.grpo_reward_audit.v2",
        "candidate_count": len(records),
        "parse_failures": parse_failures,
        "reward_modes": by_mode,
        "acceptance_order": [
            "feasible first", "fewer hard violations", "smaller maximum deficit", "smaller total deficit"
        ],
        "source_roots": [str(path) for path in source_roots],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "summary.json", summary)
    _write_json(output_dir / "records.json", records)
    lines = [
        "# GRPO learning-reward offline ranking audit", "",
        f"- Historical candidates evaluated: `{len(records)}`",
        f"- Parse failures: `{len(parse_failures)}`", "",
        "| Reward | Comparable pairs | Strict concordance | Ties |", "| --- | ---: | ---: | ---: |",
    ]
    for mode, result in by_mode.items():
        lines.append(
            f"| `{mode}` | {result['comparable_pair_count']} | "
            f"{result['strict_concordance_rate']} | {result['reward_tie_pair_count']} |"
        )
    lines.extend([
        "", "Acceptance was not changed. Pairwise direction is defined lexicographically by "
        "feasibility, hard-violation count, maximum normalized deficit, and total normalized deficit.",
    ])
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def run_synthetic_ablations(output_dir: Path, *, seeds: list[int], budget: int = 64, group_size: int = 8) -> dict[str, Any]:
    variants = (
        "random_local_search", "native_grpo_v1", "v2_improved_reward",
        "v2_block_correlated", "native_grpo_v2_full",
    )
    rows: list[dict[str, Any]] = []
    for seed in seeds:
        for variant in variants:
            curve = _run_synthetic_variant(variant, seed, budget, group_size)
            rows.append({
                "variant": variant,
                "seed": seed,
                "candidate_budget": budget,
                "best_deficit": min(curve),
                "best_so_far_deficit_auc": statistics.fmean(_best_so_far(curve)),
                "curve": curve,
            })
    aggregate = {}
    for variant in variants:
        selected = [row for row in rows if row["variant"] == variant]
        aggregate[variant] = {
            "mean_best_deficit": statistics.fmean(row["best_deficit"] for row in selected),
            "mean_best_so_far_deficit_auc": statistics.fmean(
                row["best_so_far_deficit_auc"] for row in selected
            ),
            "median_best_so_far_deficit_auc": statistics.median(
                row["best_so_far_deficit_auc"] for row in selected
            ),
        }
    baseline_auc = aggregate["random_local_search"]["mean_best_so_far_deficit_auc"]
    for result in aggregate.values():
        result["auc_improvement_vs_baseline"] = (
            (baseline_auc - result["mean_best_so_far_deficit_auc"]) / baseline_auc
            if baseline_auc > 0.0 else None
        )
    summary = {
        "schema_version": "analog_harness.grpo_synthetic_ablation.v2",
        "objective": "six-dimensional correlated narrow-valley deterministic deficit",
        "seeds": seeds,
        "candidate_budget": budget,
        "group_size": group_size,
        "aggregate": aggregate,
        "rows": rows,
        "evidence_scope": "cheap_synthetic_correctness_and_direction_only_not_real_circuit_validation",
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "summary.json", summary)
    lines = [
        "# Synthetic GRPO ablation", "",
        "This is a deterministic correlated-objective check, not evidence of real circuit search benefit.", "",
        "| Variant | Mean deficit AUC | Improvement vs baseline | Mean final best |", "| --- | ---: | ---: | ---: |",
    ]
    for variant, result in aggregate.items():
        lines.append(
            f"| `{variant}` | {result['mean_best_so_far_deficit_auc']} | "
            f"{result['auc_improvement_vs_baseline']} | {result['mean_best_deficit']} |"
        )
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def _run_synthetic_variant(variant: str, seed: int, budget: int, group_size: int) -> list[float]:
    names = [f"x{index}" for index in range(6)]
    initial = [0.0] * len(names)
    with tempfile.TemporaryDirectory() as directory:
        checkpoint = Path(directory) / "policy.json"
        if variant == "random_local_search":
            policy: Any = RandomLocalSearchPolicy(
                design_id="synthetic", measurement_contract="synthetic_v1",
                variable_names=names, initial_mean=initial, checkpoint_path=checkpoint,
                random_seed=seed, sigma=0.25,
            )
        elif variant == "native_grpo_v1":
            policy = NativeGRPOPolicy(
                design_id="synthetic", measurement_contract="synthetic_v1",
                variable_names=names, action_dim=len(names), initial_mean=initial,
                checkpoint_path=checkpoint, random_seed=seed, sigma=0.25,
            )
        else:
            blocks = {"all": list(range(6))} if variant == "v2_improved_reward" else {
                "pair_0": [0, 1], "pair_1": [2, 3], "pair_2": [4, 5],
            }
            policy = NativeGRPOV2Policy(
                design_id="synthetic", measurement_contract="synthetic_v1",
                variable_names=names, initial_mean=initial, checkpoint_path=checkpoint,
                blocks=blocks, random_seed=seed, sigma=0.25,
                correlated_fraction=0.0 if variant == "v2_improved_reward" else 0.75,
                global_exploration_fraction=1.0 if variant == "v2_improved_reward" else 0.125,
            )
        deficits: list[float] = []
        while len(deficits) < budget:
            samples = policy.sample_group(min(group_size, budget - len(deficits)))
            for sample in samples:
                action = list(
                    sample.requested_action if hasattr(sample, "requested_action") else sample.action
                )
                deficit = _correlated_deficit(action)
                deficits.append(deficit)
                strict_reward = -min(2.0, deficit) / 2.0
                shaped_reward = -math.log1p(deficit)
                reward = strict_reward if variant in {
                    "random_local_search", "native_grpo_v1", "v2_block_correlated"
                } else shaped_reward
                candidate = f"cand_{len(deficits):04d}"
                if variant == "random_local_search":
                    policy.set_legalized_action(sample.group_id, sample.sample_id, action)
                    policy.bind_candidate(sample.group_id, sample.sample_id, candidate)
                    policy.observe(sample.group_id, sample.sample_id, reward)
                elif variant == "native_grpo_v1":
                    policy.set_legalized_action(sample.group_id, sample.sample_id, action)
                    policy.bind_candidate(sample.group_id, sample.sample_id, candidate)
                    policy.observe(sample.group_id, action, reward, sample_id=sample.sample_id)
                else:
                    policy.set_legalized(sample.group_id, sample.sample_id, action, {})
                    policy.bind_candidate(sample.group_id, sample.sample_id, candidate)
                    policy.observe(sample.group_id, sample.sample_id, candidate, reward)
        return deficits


def _correlated_deficit(action: list[float]) -> float:
    targets = (0.65, -0.45, 0.55)
    total = 0.0
    for pair, target in enumerate(targets):
        left, right = action[2 * pair], action[2 * pair + 1]
        total += 8.0 * (right - left) ** 2 + (0.5 * (left + right) - target) ** 2
    return total


def _best_so_far(values: list[float]) -> list[float]:
    result, best = [], math.inf
    for value in values:
        best = min(best, value)
        result.append(best)
    return result


def _contract_from_state(state: dict[str, Any]) -> dict[str, Any]:
    evaluation = state.get("performance_evaluation") or {}
    contract: dict[str, Any] = {}
    for violation in evaluation.get("violations") or []:
        if isinstance(violation.get("target"), (int, float)):
            contract[str(violation["metric"])] = {
                "target": violation["target"], "objective": violation.get("objective", "max"),
                "hard": violation.get("hard", True), "required": True,
            }
    reward_components = (state.get("reward_evaluation") or {}).get("components") or []
    for component in reward_components:
        if isinstance(component.get("target"), (int, float)):
            contract[str(component["metric"])] = {
                "target": component["target"], "objective": component.get("objective", "max"),
                "hard": component.get("hard", True), "required": component.get("required", True),
            }
    return contract


def _hard_count(state: dict[str, Any]) -> int:
    return sum(
        bool(item.get("hard", True)) for item in (state.get("performance_evaluation") or {}).get("violations", [])
    )


def _acceptance_key(record: dict[str, Any]) -> tuple[Any, ...]:
    return (
        0 if record["feasible"] else 1,
        record["hard_violation_count"],
        record["maximum_normalized_deficit"],
        record["normalized_deficit_total"],
    )


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, action="append", default=[])
    parser.add_argument("--seeds", default="152,153,154,155,156,157,158,159,160,161")
    parser.add_argument("--budget", type=int, default=64)
    parser.add_argument("--group-size", type=int, default=8)
    args = parser.parse_args()
    audit_historical_rewards(args.source_root, args.output_dir / "reward_audit")
    run_synthetic_ablations(
        args.output_dir / "ablations" / "synthetic_correlated",
        seeds=[int(value) for value in args.seeds.split(",") if value],
        budget=args.budget, group_size=args.group_size,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
