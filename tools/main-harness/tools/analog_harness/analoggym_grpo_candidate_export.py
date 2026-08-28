#!/usr/bin/env python3
"""Export AnalogGym-Opt GRPO rollout candidates with real sizing values.

This is a deliberately thin bridge around an external AnalogGym-Opt checkout.
It does not modify the upstream GRPO implementation and does not run the slow
final-evaluation section in ``main_AMP_grpo.py``.  The purpose is to answer one
question safely: can the local conda AnalogGym environment execute a tiny GRPO
rollout and emit sizing candidates that can later be admitted by the PCS
layout/DRC/LVS/PEX gate?
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, np.ndarray):
        return _json_safe(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def _sizing_names(circuit_config: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for device, info in circuit_config["device"].items():
        for parameter in info.get("range", {}).keys():
            names.append(f"{parameter}_{device}")
    return names


def _import_from_repo(repo: Path):
    repo = repo.resolve()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    return {
        "AmpEnv": importlib.import_module("AmpEnv").AmpEnv,
        "CircuitConfigLoader": importlib.import_module(
            "circuit_config_loader"
        ).CircuitConfigLoader,
        "GRPOAgent": importlib.import_module("grpo").GRPOAgent,
        "PolicyNetRGCN": importlib.import_module("models").PolicyNetRGCN,
        "ActionNormalizer": importlib.import_module("utils").ActionNormalizer,
    }


def export_candidates(
    *,
    repo: Path,
    circuit: str,
    output_dir: Path,
    seed: int,
    designs: int,
    update_policy: bool,
) -> dict[str, Any]:
    repo = repo.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    random.seed(seed)
    np.random.seed(seed)

    previous_cwd = Path.cwd()
    os.chdir(repo)
    try:
        modules = _import_from_repo(repo)
        try:
            import torch
        except ImportError as exc:  # pragma: no cover - depends on runtime env
            raise RuntimeError("PyTorch is required by AnalogGym-Opt GRPO") from exc

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        torch.use_deterministic_algorithms(True, warn_only=True)

        loader = modules["CircuitConfigLoader"]()
        circuit_config = loader.get_circuit_config(circuit)
        env = modules["AmpEnv"](circuit_config)
        initial_state, initial_info = env.reset()
        policy_network = modules["PolicyNetRGCN"]().Actor(circuit_config)
        agent = modules["GRPOAgent"](
            env=env,
            policy_network=policy_network,
            circuit_name=circuit,
            num_designs_per_circuit=int(designs),
            learning_rate=1e-4,
            max_grad_norm=0.5,
            device=circuit_config.get("train_device", "cpu")
            if torch.cuda.is_available()
            else "cpu",
            run_all_corners=False,
            pvt_outer_loop_enabled=False,
            initial_reset_state=initial_state,
            initial_reset_info=initial_info,
            use_vae=False,
            objective_keys=[
                "constraint_reward",
                "FOML_score",
                "FOMS_score",
                "Active_Area_score",
            ],
            objective_weights={
                "constraint_reward": 1.0,
                "FOML_score": 1.0,
                "FOMS_score": 1.0,
                "Active_Area_score": 1.0,
            },
        )

        episodes = agent.rollout(num_circuits=1, verbose=False, step=1)
        if update_policy:
            episodes = agent.compute_group_relative_advantages(episodes)
            loss, grad_norm = agent.update_policy(episodes, verbose=False)
        else:
            loss, grad_norm = None, None

        normalizer = modules["ActionNormalizer"](
            action_space_low=env.action_space_low,
            action_space_high=env.action_space_high,
            action_space_step=env.action_space_step,
        )
        sizing_names = _sizing_names(circuit_config)
        records: list[dict[str, Any]] = []
        for index, episode in enumerate(episodes):
            action_normalized = np.asarray(episode.action, dtype=float)
            action_real = np.asarray(normalizer.action(action_normalized.copy()), dtype=object)
            sizing = env._parse_action_to_params(action_real)
            records.append(
                {
                    "schema_version": "analoggym_grpo_candidate_v1",
                    "candidate_id": f"{circuit}_grpo_smoke_seed{seed}_step0001_design{index:04d}",
                    "source": {
                        "repo": str(repo),
                        "circuit": circuit,
                        "exported_at": datetime.now().isoformat(timespec="seconds"),
                        "seed": int(seed),
                        "rollout_step": 1,
                        "policy_update_executed": bool(update_policy),
                    },
                    "design_idx": int(getattr(episode, "design_idx", index)),
                    "circuit_spec": getattr(episode, "circuit_spec", "circuit_0"),
                    "action_names": sizing_names,
                    "action_normalized": action_normalized.tolist(),
                    "action_real": action_real.tolist(),
                    "sizing": sizing,
                    "reward": float(episode.reward),
                    "training_reward": float(episode.reward),
                    "utility": float(getattr(episode, "utility", episode.reward)),
                    "pm_feasible": bool(getattr(episode, "pm_feasible", False)),
                    "pm_violation": float(getattr(episode, "pm_violation", 0.0)),
                    "evaluation_source": getattr(episode, "evaluation_source", "tt"),
                    "objective_rewards": dict(getattr(episode, "objective_rewards", {}) or {}),
                    "performance": dict(getattr(episode, "performance", {}) or {}),
                    "admission_status": {
                        "pex_graph_training_sample": False,
                        "reason": "GRPO sizing candidate only; requires PCS L6/raw-PEX admission gate",
                    },
                }
            )

        manifest = {
            "schema_version": "analoggym_grpo_export_manifest_v1",
            "status": "completed",
            "repo": str(repo),
            "circuit": circuit,
            "seed": int(seed),
            "requested_designs": int(designs),
            "exported_candidates": len(records),
            "policy_update_executed": bool(update_policy),
            "loss": None if loss is None else float(loss),
            "grad_norm": None if grad_norm is None else float(grad_norm),
            "action_dim": len(sizing_names),
            "action_names": sizing_names,
            "training_saves_dir": str(Path(agent._training_saves_dir).resolve()),
            "outputs": {
                "jsonl": str(output_dir / "grpo_sizing_candidates.jsonl"),
                "json": str(output_dir / "grpo_sizing_candidates.json"),
            },
        }

        (output_dir / "grpo_sizing_candidates.jsonl").write_text(
            "".join(json.dumps(_json_safe(record), ensure_ascii=False) + "\n" for record in records),
            encoding="utf-8",
        )
        (output_dir / "grpo_sizing_candidates.json").write_text(
            json.dumps(_json_safe(records), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (output_dir / "manifest.json").write_text(
            json.dumps(_json_safe(manifest), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return manifest
    finally:
        os.chdir(previous_cwd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--circuit", default="amp_dfcfc2")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--designs", type=int, default=8)
    parser.add_argument(
        "--update-policy",
        action="store_true",
        help="Also run group-relative advantage and one GRPO/PPO policy update.",
    )
    args = parser.parse_args()
    manifest = export_candidates(
        repo=args.repo,
        circuit=args.circuit,
        output_dir=args.output_dir,
        seed=args.seed,
        designs=args.designs,
        update_policy=args.update_policy,
    )
    print(json.dumps(_json_safe(manifest), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
