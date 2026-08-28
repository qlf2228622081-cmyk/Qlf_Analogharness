#!/usr/bin/env python3
"""Build isolated automatic-GRPO configs for the contracted Stage 3 circuits."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from .models import EvidencePacket
from .performance import evaluate_performance_reward


CONTRACTED_STAGE3_CONFIGS = (
    "alfio_raffc_pin_3.provenance_aligned_contract.yaml",
    "hoilee_affc_pin_3.provenance_aligned_contract.yaml",
    "leung_dfcfc1_pin_3.provenance_aligned_contract.yaml",
    "leung_dfcfc2_pin_3.provenance_aligned_contract.yaml",
    "leung_nmcnr_pin_3.provenance_aligned_contract.yaml",
    "peng_acbc_pin_3.provenance_aligned_contract.yaml",
    "qu2017_azc_pin_3.provenance_aligned_contract.yaml",
    "ramos_pfc_pin_3.provenance_aligned_contract.yaml",
    "sau_cfcc_pin_3.provenance_aligned_contract.yaml",
    "yan_az_pin_3.provenance_aligned_contract.yaml",
)


def build(source_dir: Path, output_dir: Path, runs_root: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    runs_root.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for filename in CONTRACTED_STAGE3_CONFIGS:
        source = (source_dir / filename).resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
        contract = str(data.get("simulation", {}).get("measurement_contract", ""))
        performance = data.get("performance") or {}
        if not contract or not performance:
            raise ValueError(f"contracted auto-GRPO source lacks a performance contract: {source}")
        source_run = Path(str(data["paths"]["runs_dir"])).expanduser().resolve()
        seed_state, seed, seed_reward = _select_seed_state(source_run, data, contract)

        design_id = str(data["design_id"])
        target = (output_dir / filename).resolve()
        data.setdefault("paths", {})["runs_dir"] = str((runs_root / design_id).resolve())
        data["optimizer"] = {
            **dict(data.get("optimizer", {})),
            "backend": "native_grpo",
            "seed_state": str(seed_state),
            "seed_reward": seed_reward,
            "seed_selection": "best_same_contract_measured_performance_then_l6_then_initial",
            "allow_seed_contract_change": False,
            "random_seed": int(data.get("optimizer", {}).get("random_seed", 152)),
            "grpo_batch_size": 8,
            "grpo_sigma": 0.25,
            "grpo_sigma_decay": 0.98,
            "grpo_min_sigma": 0.03,
            "grpo_learning_rate": 0.05,
            "grpo_clip_epsilon": 0.2,
            "grpo_update_epochs": 4,
            "grpo_max_policy_step": 0.25,
        }
        data["automation"] = {
            "enabled": True,
            "require_pre_layout_pvt_feasible_before_layout": True,
            "stop_on_joint_acceptance": True,
            "candidate_budget": 64,
            "batch_size": 8,
            "layout_budget": 4,
            "no_improvement_group_limit": 5,
            "resume_incomplete_group": True,
        }
        data["frontend_results"] = {"enabled": False, "max_candidates": 0, "sources": []}
        target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        records.append({
            "design_id": design_id,
            "status": "ready",
            "config": str(target),
            "run_dir": data["paths"]["runs_dir"],
            "measurement_contract": contract,
            "seed_state": str(seed_state),
            "seed_reward": seed_reward,
            "seed_selection": "best_same_contract_measured_performance_then_l6_then_initial",
        })

    tan = {
        "design_id": "tan_clia_pin_3",
        "status": "unavailable",
        "reason": "same_topology_performance_contract_not_located",
        "automatic_training_started": False,
    }
    unavailable_path = output_dir / "tan_clia_pin_3.unavailable.json"
    unavailable_path.write_text(json.dumps(tan, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": "analog_harness_auto_grpo_configs.v1",
        "source_dir": str(source_dir.resolve()),
        "output_dir": str(output_dir.resolve()),
        "runs_root": str(runs_root.resolve()),
        "ready_count": len(records),
        "records": records,
        "unavailable": [tan],
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest["manifest"] = str(manifest_path.resolve())
    return manifest


def _select_seed_state(
    source_run: Path,
    config: dict[str, Any],
    contract: str,
) -> tuple[Path, dict[str, Any], float]:
    variable_names = {str(item["name"]) for item in config.get("sizing_variables", [])}
    measured: list[tuple[float, Path, dict[str, Any]]] = []
    physical: list[tuple[float, Path, dict[str, Any]]] = []
    for state_path in sorted(source_run.glob("cand_*/state.json")):
        state = json.loads(state_path.read_text(encoding="utf-8"))
        evaluation = state.get("performance_evaluation") or {}
        if state.get("design_id") != config.get("design_id"):
            continue
        if state.get("top_cell") not in {None, "", config.get("top_cell")}:
            continue
        if evaluation.get("measurement_contract") != contract:
            continue
        values = state.get("values")
        if not isinstance(values, dict) or set(values) != variable_names:
            continue
        packets = [
            EvidencePacket(**packet)
            for packet in state.get("evidence", [])
            if isinstance(packet, dict)
        ]
        reward = float(evaluate_performance_reward(config.get("performance") or {}, packets)["scalar"])
        if evaluation.get("evaluated_stage") in {"pre_sim", "pre_pvt_sim", "post_sim", "pvt_sim"}:
            measured.append((reward, state_path.resolve(), state))
        if state.get("closure_level") == "L6_post_layout_pvt":
            physical.append((reward, state_path.resolve(), state))
    pool = measured or physical
    if not pool:
        raise FileNotFoundError(f"no same-contract measured or L6 seed state below {source_run}")
    reward, path, state = max(pool, key=lambda item: item[0])
    return path, state, reward


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--runs-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.source_dir, args.output_dir, args.runs_root), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
