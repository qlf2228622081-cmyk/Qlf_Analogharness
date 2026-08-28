#!/usr/bin/env python3
"""Dependency-aware static and import smoke for the AnalogGym-Opt backend."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml


REQUIRED_MODULES = (
    "numpy",
    "yaml",
    "torch",
    "torch_geometric",
    "IPython",
    "matplotlib",
    "tabulate",
)


def static_exchange_contract(config_path: Path) -> dict[str, Any]:
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    names: list[str] = []
    lows: list[float] = []
    highs: list[float] = []
    steps: list[float | None] = []
    values: dict[str, float | int] = {}
    for device, device_config in config["device"].items():
        for parameter, bounds in device_config.get("range", {}).items():
            name = f"{parameter}_{device}"
            low, high = float(bounds[0]), float(bounds[1])
            step = device_config.get("step", {}).get(parameter)
            value = (low + high) / 2.0
            if step:
                value = low + round((value - low) / float(step)) * float(step)
            value = min(high, max(low, value))
            if parameter == "M":
                value = int(value)
            names.append(name)
            lows.append(low)
            highs.append(high)
            steps.append(float(step) if step else None)
            values[name] = value
    declared = int(config.get("action_dim", -1))
    observation_matrix = config.get("graph", {}).get("observation_matrix", {})
    observation_rows = len(observation_matrix)
    observation_columns = max((len(row) for row in observation_matrix.values()), default=0)
    synthetic_reward = -0.25
    return {
        "declared_action_dim": declared,
        "derived_action_dim": len(names),
        "action_dim_matches": declared == len(names),
        "normalized_action": [0.0] * len(names),
        "sizing_names": names,
        "sizing_bounds": [
            {"name": name, "low": low, "high": high, "step": step}
            for name, low, high, step in zip(names, lows, highs, steps)
        ],
        "legalized_sizing_values": values,
        "candidate_state_exchange": {
            "candidate_id": "static_smoke_candidate",
            "action_normalized": [0.0] * len(names),
            "values": values,
            "reward": synthetic_reward,
            "historical_evidence": [
                {"stage": "pre_sim", "status": "synthetic_contract_only", "reward": synthetic_reward}
            ],
        },
        "observation_shape_declared": [observation_rows, observation_columns],
        "reward_fields": [
            "reward",
            "constraint_reward",
            "reward_vector",
            "objective_rewards",
            "reward_components",
        ],
    }


def import_probe(repo: Path) -> dict[str, Any]:
    code = """
import importlib, json
names = %r
result = {}
for name in names:
    try:
        module = importlib.import_module(name)
        result[name] = {"available": True, "version": getattr(module, "__version__", "unknown")}
    except Exception as exc:
        result[name] = {"available": False, "error": f"{type(exc).__name__}: {exc}"}
try:
    module = importlib.import_module("grpo")
    result["grpo"] = {"available": True, "file": module.__file__}
except Exception as exc:
    result["grpo"] = {"available": False, "error": f"{type(exc).__name__}: {exc}"}
print(json.dumps(result))
""" % (REQUIRED_MODULES,)
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    try:
        modules = json.loads(completed.stdout)
    except json.JSONDecodeError:
        modules = {"probe": {"available": False, "error": completed.stderr or completed.stdout}}
    return {"returncode": completed.returncode, "modules": modules, "stderr": completed.stderr.strip()}


def run(repo: Path, output_dir: Path) -> dict[str, Any]:
    config_path = repo / "circuit_configs" / "amp_dfcfc2.yaml"
    exchange = static_exchange_contract(config_path)
    imports = import_probe(repo)
    missing = [name for name, data in imports["modules"].items() if not data.get("available")]
    executable = not missing and exchange["action_dim_matches"]
    report = {
        "status": "pass" if executable else "capability_blocked",
        "grpo_executed": executable,
        "static_exchange_status": "pass" if exchange["action_dim_matches"] else "fail",
        "repo": str(repo.resolve()),
        "config": str(config_path.resolve()),
        "imports": imports,
        "missing_dependencies": missing,
        "capability_blocker": None if executable else {
            "stage": "python_dependency_import",
            "owner": "python_ml_environment",
            "reason": "required AnalogGym-Opt modules are unavailable",
            "minimum_next_step": "Install the pinned requirements in an isolated environment, then rerun this smoke before loading or training a checkpoint.",
        },
        "exchange": exchange,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "grpo_smoke_test.json"
    md_path = output_dir / "grpo_smoke_test.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(
        "# amp_dfcfc2 GRPO smoke test\n\n"
        f"- Status: `{report['status']}`\n"
        f"- GRPO executed: `{str(executable).lower()}`\n"
        f"- Static action/parameter/reward exchange: `{report['static_exchange_status']}`\n"
        f"- Action dimension: `{exchange['derived_action_dim']}` (declared `{exchange['declared_action_dim']}`)\n"
        f"- Observation shape declared by YAML: `{exchange['observation_shape_declared']}`\n"
        f"- Missing imports: `{', '.join(missing) if missing else 'none'}`\n\n"
        "The static smoke validates schema exchange only. It is not evidence that a GRPO policy, checkpoint, or training step ran. "
        "The JSON report contains the exact bounds, legalized midpoint values, synthetic reward envelope, and import errors.\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.repo, args.output_dir)
    print(json.dumps({key: report[key] for key in ("status", "grpo_executed", "static_exchange_status", "missing_dependencies")}, indent=2))
    return 0 if report["static_exchange_status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
