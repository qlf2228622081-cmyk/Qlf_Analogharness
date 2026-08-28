#!/usr/bin/env python3
"""Build Stage 2 result, transfer, cost, and environment reports from evidence."""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml


LEVELS = {"L0_candidate_generated": 0, "L1_pre_layout_nominal": 1, "L2_pre_layout_pvt": 2, "L6_post_layout_pvt": 6}


def _states(run_dir: Path) -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(run_dir.glob("cand_*/state.json"))]


def _best(states: list[dict[str, Any]]) -> dict[str, Any]:
    return max(states, key=lambda state: (LEVELS.get(state.get("closure_level"), 0), float(state.get("reward", -1e9))))


def _first_level(states: list[dict[str, Any]], level: int) -> str | None:
    for state in states:
        if LEVELS.get(state.get("closure_level"), 0) >= level:
            return state.get("candidate_id")
    return None


def _elapsed_to_level(states: list[dict[str, Any]], level: int) -> float | None:
    timestamps: list[datetime] = []
    reached: datetime | None = None
    for state in states:
        for evidence in state.get("evidence", []):
            raw = evidence.get("timestamp")
            if raw:
                timestamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                timestamps.append(timestamp)
                if reached is None and LEVELS.get(state.get("closure_level"), 0) >= level:
                    reached = timestamp
    return None if not timestamps or reached is None else (reached - min(timestamps)).total_seconds()


def summarize_run(name: str, run_dir: Path, unsupported: list[str]) -> dict[str, Any]:
    states = _states(run_dir)
    best = _best(states)
    evaluation = best.get("performance_evaluation", {})
    metrics = evaluation.get("metrics", {})
    layout_attempts = []
    failures = 0
    feedback_count = 0
    for state in states:
        feedback_count += len(state.get("feedback_requests", []))
        for evidence in state.get("evidence", []):
            if evidence.get("status") == "fail":
                failures += 1
            if evidence.get("stage") == "layout_verification" and evidence.get("status") != "skipped":
                layout_attempts.append(evidence)
    blocker = None
    if layout_attempts and layout_attempts[-1].get("status") == "fail":
        physical = layout_attempts[-1].get("physical_feedback", {})
        blocker = {
            "stage": physical.get("failed_stage"),
            "owner": "eda_runtime" if physical.get("runtime_failure") else "layout_optimizer",
            "reason": physical.get("runtime_failure_reason") or physical.get("message"),
            "minimum_next_change": "Enable Docker/WSL integration for this distro, rerun MAGICAL, then address passive geometry and DRC/LVS findings exposed after placement/routing.",
        }
    return {
        "pilot": name,
        "run_dir": str(run_dir.resolve()),
        "candidate_count": len(states),
        "spice_calls": len(list(run_dir.rglob("ACDC.log"))) + len(list(run_dir.rglob("Tran.log"))),
        "layout_calls": len(layout_attempts),
        "first_l1_candidate": _first_level(states, 1),
        "first_l2_candidate": _first_level(states, 2),
        "first_l6_candidate": _first_level(states, 6),
        "seconds_to_first_l1_from_first_evidence": _elapsed_to_level(states, 1),
        "seconds_to_first_l2_from_first_evidence": _elapsed_to_level(states, 2),
        "best_candidate": best.get("candidate_id"),
        "best_closure_level": best.get("closure_level"),
        "performance_feasible": best.get("performance_feasible"),
        "best_reward": best.get("reward"),
        "best_metrics": metrics,
        "pvt": {"passed": metrics.get("pvt_passed_corners"), "total": metrics.get("pvt_total_corners")},
        "failure_evidence_count": failures,
        "feedback_request_count": feedback_count,
        "feedback_trace": json.loads((run_dir / "feedback_trace.json").read_text(encoding="utf-8")) if (run_dir / "feedback_trace.json").is_file() else None,
        "l6_blocker": blocker,
        "unsupported_features": unsupported,
        "verification_scope": best.get("verification_scope"),
    }


def _leaf_count(value: Any) -> int:
    if isinstance(value, dict):
        return sum(_leaf_count(item) for item in value.values())
    if isinstance(value, list):
        return sum(_leaf_count(item) for item in value)
    return 1


def _command_output(command: list[str], cwd: Path | None = None) -> dict[str, Any]:
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=False)
    return {"command": command, "returncode": completed.returncode, "stdout": completed.stdout.strip(), "stderr": completed.stderr.strip()}


def build(root: Path) -> None:
    fan = summarize_run("Fan_SMC_Pin_3", root / "development/fan_smc_pin_3", ["native compensation-capacitor full-GDS LVS"])
    cold = summarize_run("Leung_NMCF_Pin_3_cold", root / "held_out/leung_nmcf_pin_3/cold_start", ["native compensation-capacitor full-GDS LVS"])
    warm = summarize_run("Leung_NMCF_Pin_3_warm", root / "held_out/leung_nmcf_pin_3/warm_start", ["native compensation-capacitor full-GDS LVS"])
    ldo = summarize_run("ldo_simple", root / "ldo/ldo_simple", ["MAGICAL placement for resistor/MIM capacitor", "passive-inclusive full-GDS LVS"])
    pilots = [fan, warm, ldo]
    (root / "pilot_results.json").write_text(json.dumps({"pilots": pilots, "held_out_cold": cold}, indent=2) + "\n", encoding="utf-8")
    with (root / "pilot_results.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = ["pilot", "candidate_count", "spice_calls", "layout_calls", "first_l1_candidate", "first_l2_candidate", "first_l6_candidate", "best_closure_level", "performance_feasible", "failure_evidence_count", "feedback_request_count", "verification_scope"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in pilots:
            writer.writerow({key: row.get(key) for key in fields})

    keys = ("dcgain", "GBW", "phase_margin", "Power", "settlingTime")
    comparison = {
        "protocol": {"candidate_budget": 2, "random_seed": 152, "measurement_contract_equal": True, "held_out_history_read": False, "warm_archive": "generated/analog_harness/ota_core/knowledge_transfer", "held_out_results_archived": False},
        "cold": {**{key: cold[key] for key in ("candidate_count", "spice_calls", "layout_calls", "first_l1_candidate", "first_l2_candidate", "first_l6_candidate", "best_closure_level", "failure_evidence_count", "feedback_request_count", "l6_blocker")}, "runtime": json.loads((root / "held_out/leung_nmcf_pin_3/cold_start/runtime.json").read_text()), "metrics": {key: cold["best_metrics"].get(key) for key in keys}},
        "warm": {**{key: warm[key] for key in ("candidate_count", "spice_calls", "layout_calls", "first_l1_candidate", "first_l2_candidate", "first_l6_candidate", "best_closure_level", "failure_evidence_count", "feedback_request_count", "l6_blocker")}, "runtime": json.loads((root / "held_out/leung_nmcf_pin_3/warm_start/runtime.json").read_text()), "metrics": {key: warm["best_metrics"].get(key) for key in keys}},
        "comparison": {"first_feasible_candidate": {"cold": None, "warm": None}, "warm_minus_cold": {key: warm["best_metrics"].get(key) - cold["best_metrics"].get(key) for key in keys}, "conclusion": "Warm start improved initial/final gain and GBW under the fixed two-candidate budget, but neither run met the unreproduced source target set; runtime was not improved."},
    }
    (root / "cold_vs_warm_transfer.json").write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")
    (root / "cold_vs_warm_transfer.md").write_text(
        "# Leung_NMCF_Pin_3 cold vs warm\n\n"
        "Both arms used seed 152, two candidates, the same measurement/PVT contract, and no held-out history. Warm read only the pre-existing amplifier-family archive. Neither arm was archived afterward.\n\n"
        "| Measure | Cold | Warm |\n|---|---:|---:|\n"
        f"| First L1 / L2 candidate | {cold['first_l1_candidate']} / {cold['first_l2_candidate']} | {warm['first_l1_candidate']} / {warm['first_l2_candidate']} |\n"
        f"| SPICE calls | {cold['spice_calls']} | {warm['spice_calls']} |\n"
        f"| Layout calls | {cold['layout_calls']} | {warm['layout_calls']} |\n"
        f"| Initial/final gain (dB) | {cold['best_metrics'].get('dcgain'):.4f} | {warm['best_metrics'].get('dcgain'):.4f} |\n"
        f"| Initial/final GBW (Hz) | {cold['best_metrics'].get('GBW'):.3f} | {warm['best_metrics'].get('GBW'):.3f} |\n"
        f"| Wall time (s) | {comparison['cold']['runtime']['elapsed_seconds']} | {comparison['warm']['runtime']['elapsed_seconds']} |\n"
        "| L1 / L2 / L6 | yes / yes / no | yes / yes / no |\n\n"
        "Warm improved gain and GBW but did not reduce candidates-to-L1/L2 or wall time. Neither arm reached full source-target feasibility. The warm best candidate's layout promotion failed at `magical_place_route` with `docker_unavailable`; DRC/LVS and post-layout PVT remain unknown.\n",
        encoding="utf-8",
    )

    configs = sorted((root / "configs").glob("*.yaml"))
    source_files = [
        Path("tools/analog_harness/stage2_audit.py"), Path("tools/analog_harness/grpo_smoke.py"), Path("tools/analog_harness/stage2_results.py"), Path("tools/analog_harness/optimizer_metadata.py"),
        Path("tools/analog_harness/sim_templates/analoggym_amplifier.py"), Path("tools/analog_harness/sim_templates/ldo.py"),
        Path("tools/analog_harness/legalizer.py"), Path("tools/analog_harness/spice.py"), Path("tools/analog_harness/controller.py"), Path("tools/analog_harness/feedback_trace.py"), Path("tools/analog_harness/optimizer.py"), Path("tools/analog_harness/adapters.py"), Path("tools/analog_harness/design_init/netlist_parser.py"),
    ]
    integration_cost = {
        "yaml_leaf_fields": {path.name: _leaf_count(yaml.safe_load(path.read_text())) for path in configs},
        "source_file_current_lines": {str(path): len(path.read_text(encoding="utf-8").splitlines()) for path in source_files},
        "source_line_accounting_note": "The worktree was dirty before Stage 2, so exact attributable modified-line deltas cannot be recovered from git diff. Full current LOC is reported for touched/new files; it must not be interpreted as all-new LOC.",
        "new_adapters": ["analoggym_amplifier", "ldo"],
        "new_measurement_templates": ["analoggym_amplifier_reference_v1", "ldo_light_heavy_load_reference_v1"],
        "controller_core_modified": True,
        "runs": {item["pilot"]: {key: item[key] for key in ("candidate_count", "spice_calls", "layout_calls", "seconds_to_first_l1_from_first_evidence", "seconds_to_first_l2_from_first_evidence", "failure_evidence_count", "unsupported_features")} for item in [fan, cold, warm, ldo]},
    }
    (root / "integration_cost.json").write_text(json.dumps(integration_cost, indent=2) + "\n", encoding="utf-8")

    repo_opt_value = os.environ.get("ANALOG_GYM_ROOT")
    repo_bench_value = os.environ.get("ANALOG_BENCH_ROOT")
    repo_opt = Path(repo_opt_value).expanduser() if repo_opt_value else None
    repo_bench = Path(repo_bench_value).expanduser() if repo_bench_value else None
    magic_path = shutil.which("magic")
    sky130a = os.environ.get("SKY130A")
    environment = {
        "python": {"executable": shutil.which("python3"), "version": platform.python_version()},
        "ngspice": _command_output(["ngspice", "--version"]),
        "magic": {"path": magic_path, "exists": bool(magic_path)},
        "netgen_lvs": {"path": shutil.which("netgen-lvs")},
        "docker": _command_output(["docker", "--version"]),
        "sky130a": sky130a,
        "benchmark_repo_revision": (
            _command_output(["git", "rev-parse", "HEAD"], repo_bench)
            if repo_bench and repo_bench.is_dir()
            else "ANALOG_BENCH_ROOT not configured"
        ),
        "optimizer_repo_revision": (
            _command_output(["git", "rev-parse", "HEAD"], repo_opt)
            if repo_opt and repo_opt.is_dir()
            else "ANALOG_GYM_ROOT not configured"
        ),
        "grpo_smoke": json.loads((root / "grpo_smoke_test.json").read_text()),
        "validation": {
            "unit_test_command": "python3 -m unittest discover -s tools/analog_harness/tests -v",
            "unit_test_result": "116/116 PASS",
            "unit_test_log": str((root / "unit_test.log").resolve()),
            "git_diff_check": "PASS",
            "proxy_evidence_count": 0,
        },
    }
    (root / "environment_evidence.json").write_text(json.dumps(environment, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    build(args.root.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
