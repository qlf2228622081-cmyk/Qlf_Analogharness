"""Fair, resumable search-efficiency benchmark for native GRPO."""

from __future__ import annotations

import copy
import csv
import concurrent.futures
import json
import math
import statistics
import threading
import time
from pathlib import Path
from typing import Any, Callable

import yaml

from .config import HarnessConfig
from .controller import HarnessController
from .legalizer import SizingLegalizer
from .models import CandidateProposal
from .random_local_search import RandomLocalSearchPolicy
from .state import CandidateStore


BASELINE_BACKEND = "random_local_search"
GRPO_BACKEND = "native_grpo"
GRPO_V2_BACKEND = "native_grpo_v2"
SUPPORTED_BACKENDS = (BASELINE_BACKEND, GRPO_BACKEND, GRPO_V2_BACKEND)


class SearchBenchmarkRunner:
    """Run isolated backend/seed branches and compare equal simulation budgets."""

    def __init__(
        self,
        config: HarnessConfig,
        output_dir: Path,
        *,
        controller_factory: Callable[[HarnessConfig], HarnessController] = HarnessController,
    ):
        self.source_config = config
        self.output_dir = output_dir.resolve()
        self.controller_factory = controller_factory
        self.started = time.monotonic()
        self.prior_elapsed_seconds = _previous_elapsed_seconds(self.output_dir / "summary.json")
        self.infrastructure_failures: list[dict[str, Any]] = []
        self.write_lock = threading.Lock()

    def run(
        self,
        *,
        backends: list[str],
        seeds: list[int],
        candidate_budget: int,
        batch_size: int,
        layout_budget: int = 0,
        max_workers: int = 1,
    ) -> dict[str, Any]:
        self._validate(backends, seeds, candidate_budget, batch_size, layout_budget)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.run_settings = {
            "backends": list(backends), "seeds": list(seeds),
            "candidate_budget": int(candidate_budget), "batch_size": int(batch_size),
            "max_workers": max(1, int(max_workers)),
        }
        self.learning_reward_mode = (
            "worst_violation_aware" if GRPO_V2_BACKEND in backends else "strict_capped"
        )
        branch_configs = {
            (backend, seed): self._branch_config(backend, seed)
            for seed in seeds for backend in backends
        }
        self._write_manifest(branch_configs, backends, seeds, candidate_budget, batch_size)
        blocked: set[tuple[str, int]] = set()
        while True:
            remaining = {
                key: candidate_budget - len(CandidateStore(config.run_dir).read_candidate_states())
                for key, config in branch_configs.items()
            }
            active = [key for key, count in remaining.items() if count > 0 and key not in blocked]
            if not active:
                break
            with concurrent.futures.ThreadPoolExecutor(
                max_workers=min(max(1, int(max_workers)), len(active))
            ) as executor:
                futures = {}
                for key in active:
                    backend, seed = key
                    pending = _pending_unobserved_count(branch_configs[key], backend)
                    requested = pending or min(batch_size, remaining[key])
                    futures[executor.submit(
                        self._run_group, branch_configs[key], backend, seed, requested, batch_size
                    )] = key
                for future in concurrent.futures.as_completed(futures):
                    backend, seed = futures[future]
                    try:
                        future.result()
                        if any(
                            item.get("backend") == backend and item.get("seed") == seed
                            for item in self.infrastructure_failures
                        ):
                            blocked.add((backend, seed))
                    except Exception as exc:
                        with self.write_lock:
                            self.infrastructure_failures.append({
                                "backend": backend,
                                "seed": seed,
                                "reason": "benchmark_branch_exception",
                                "message": str(exc),
                            })
                        blocked.add((backend, seed))
            if blocked:
                break
        return self._write_all(branch_configs, backends, seeds, candidate_budget, batch_size)

    def _validate(
        self,
        backends: list[str],
        seeds: list[int],
        candidate_budget: int,
        batch_size: int,
        layout_budget: int,
    ) -> None:
        if (
            list(dict.fromkeys(backends)) != backends
            or BASELINE_BACKEND not in backends
            or len(backends) != 2
            or len(set(backends) & {GRPO_BACKEND, GRPO_V2_BACKEND}) != 1
        ):
            raise ValueError(
                "benchmark requires random_local_search and exactly one native GRPO backend"
            )
        if not seeds or len(set(seeds)) != len(seeds):
            raise ValueError("benchmark seeds must be non-empty and unique")
        if candidate_budget < 2 or batch_size < 2 or candidate_budget % batch_size:
            raise ValueError("candidate budget must be a positive multiple of batch_size >= 2")
        if layout_budget != 0:
            raise ValueError("search benchmark currently requires layout_budget=0")
        contract = self._contract()
        if not contract or not self.source_config.performance:
            raise ValueError("benchmark requires a non-empty measurement contract and performance targets")
        seed = self._seed_state()
        if seed.get("design_id") != self.source_config.design_id:
            raise ValueError("benchmark seed design mismatch")
        source_contract = (seed.get("performance_evaluation") or {}).get("measurement_contract")
        if source_contract != contract:
            raise ValueError("benchmark seed measurement contract mismatch")
        expected = {str(item["name"]) for item in self.source_config.variables}
        if set(seed.get("values") or {}) != expected:
            raise ValueError("benchmark seed action space mismatch")

    def _branch_config(self, backend: str, seed: int) -> HarnessConfig:
        data = copy.deepcopy(self.source_config.data)
        run_dir = self.output_dir / "branches" / backend / f"seed_{seed}" / "run"
        data.setdefault("paths", {})["runs_dir"] = str(run_dir)
        optimizer = data.setdefault("optimizer", {})
        optimizer.update({
            "backend": backend,
            "random_seed": int(seed),
            "deterministic_feedback_enabled": False,
            "cold_start_sigma": float(optimizer.get("grpo_sigma", 0.25)),
        })
        optimizer["learning_reward"] = str(getattr(self, "learning_reward_mode", "strict_capped"))
        optimizer.pop("checkpoint", None)
        data["frontend_results"] = {"enabled": False, "max_candidates": 0, "sources": []}
        data["knowledge_transfer"] = {"enabled": False, "preserve_model_artifacts": False}
        config_path = self.output_dir / "configs" / f"{backend}.seed_{seed}.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = config_path.with_suffix(".yaml.tmp")
        temporary.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        temporary.replace(config_path)
        return HarnessConfig(path=config_path, data=data, repo_root=self.source_config.repo_root)

    def _run_group(
        self,
        config: HarnessConfig,
        backend: str,
        seed: int,
        requested: int,
        batch_size: int,
    ) -> None:
        controller = self.controller_factory(config)
        callback = lambda state: self._candidate_completed(config, backend, seed, state)
        if backend in {GRPO_BACKEND, GRPO_V2_BACKEND}:
            controller.run(
                max_candidates=requested,
                batch_size=requested,
                layout_budget=0,
                use_frontend_results=False,
                force_sizing=True,
                archive_good_models=False,
                candidate_callback=callback,
            )
            return

        policy = self._baseline_policy(config, seed)
        states = CandidateStore(config.run_dir).read_candidate_states()
        by_id = {str(state.get("candidate_id")): state for state in states}
        for sample in list(policy.pending_unobserved()):
            if sample.candidate_id in by_id:
                policy.observe(
                    sample.group_id, sample.sample_id,
                    float(by_id[sample.candidate_id].get("learning_reward", by_id[sample.candidate_id]["reward"])),
                )
        samples = policy.pending_unobserved()
        if not samples:
            samples = policy.sample_group(requested)
        if len(samples) != requested:
            raise ValueError("baseline pending group does not match its recoverable sample count")
        legalizer = SizingLegalizer(config.variables)
        next_index = _next_candidate_index(config.run_dir)
        proposals: list[CandidateProposal] = []
        sample_by_candidate: dict[str, tuple[int, int]] = {}
        for offset, sample in enumerate(samples):
            requested_action = list(sample.action)
            values = legalizer.legalize_normalized(sample.action)
            action = legalizer.values_to_normalized(values)
            policy.set_legalized_action(sample.group_id, sample.sample_id, action)
            candidate_id = sample.candidate_id or f"cand_{next_index + offset:04d}"
            policy.bind_candidate(sample.group_id, sample.sample_id, candidate_id)
            sample_by_candidate[candidate_id] = (sample.group_id, sample.sample_id)
            proposals.append(CandidateProposal(
                source=BASELINE_BACKEND,
                action_normalized=action,
                values=values,
                metadata={
                    "optimizer_backend": BASELINE_BACKEND,
                    "algorithm": "grouped_best_so_far_random_local_search",
                    "policy_learning": False,
                    "random_seed": seed,
                    "sigma": policy.sigma,
                    "group_id": sample.group_id,
                    "sample_id": sample.sample_id,
                    "resume_candidate_id": candidate_id,
                    "checkpoint": str(policy.checkpoint_path),
                    "requested_action": requested_action,
                    "legalized_action": action,
                    "legalized_sizing": dict(values),
                },
            ))

        def baseline_callback(state: dict[str, Any]) -> None:
            candidate_id = str(state["candidate_id"])
            group_id, sample_id = sample_by_candidate[candidate_id]
            result = policy.observe(
                group_id, sample_id, float(state.get("learning_reward", state["reward"]))
            )
            state.setdefault("optimizer_metadata", {})["local_search_observe"] = result
            CandidateStore(config.run_dir).write_candidate_state(candidate_id, state)
            self._candidate_completed(config, backend, seed, state)

        controller.run(
            max_candidates=requested,
            batch_size=1,
            layout_budget=0,
            use_frontend_results=False,
            force_sizing=False,
            archive_good_models=False,
            initial_proposals=proposals,
            candidate_callback=baseline_callback,
        )

    def _baseline_policy(self, config: HarnessConfig, seed: int) -> RandomLocalSearchPolicy:
        legalizer = SizingLegalizer(config.variables)
        seed_values = legalizer.legalize_values(self._seed_state()["values"])
        optimizer = config.data.get("optimizer", {})
        return RandomLocalSearchPolicy(
            design_id=config.design_id,
            measurement_contract=self._contract(),
            variable_names=[variable.name for variable in legalizer.variables],
            initial_mean=legalizer.values_to_normalized(seed_values),
            checkpoint_path=config.run_dir / "optimizer" / "random_local_search.json",
            random_seed=seed,
            sigma=float(optimizer.get("grpo_sigma", 0.25)),
        )

    def _candidate_completed(
        self, config: HarnessConfig, backend: str, seed: int, state: dict[str, Any]
    ) -> None:
        with self.write_lock:
            if _infrastructure_failure(state):
                failure = {
                    "backend": backend,
                    "seed": seed,
                    "candidate_id": state.get("candidate_id"),
                    "reason": "candidate_infrastructure_failure",
                    "redesign_request": state.get("redesign_request"),
                }
                if failure not in self.infrastructure_failures:
                    self.infrastructure_failures.append(failure)
            marker = self.output_dir / ".candidate_progress.json"
            counts = _branch_counts(self.output_dir)
            elapsed = self.prior_elapsed_seconds + time.monotonic() - self.started
            _atomic_json(marker, {"counts": counts, "elapsed_seconds": elapsed})
            settings = getattr(self, "run_settings", {})
            progress = {
                "schema_version": "analog_harness_search_benchmark_progress.v1",
                "completion_status": "running",
                "candidate_budget": settings.get("candidate_budget"),
                "batch_size": settings.get("batch_size"),
                "max_workers": settings.get("max_workers"),
                "branch_counts": counts,
                "elapsed_seconds": round(elapsed, 6),
            }
            _atomic_json(self.output_dir / "progress.json", progress)
            lines = ["# Search Benchmark Progress", "", "- Status: `running`", "", "| Branch | Candidates |", "| --- | ---: |"]
            lines.extend(f"| {branch} | {count} |" for branch, count in sorted(counts.items()))
            (self.output_dir / "progress.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _write_manifest(
        self,
        configs: dict[tuple[str, int], HarnessConfig],
        backends: list[str],
        seeds: list[int],
        candidate_budget: int,
        batch_size: int,
    ) -> None:
        legalizer = SizingLegalizer(self.source_config.variables)
        initial = legalizer.legalize_values(self._seed_state()["values"])
        manifest = {
            "schema_version": "analog_harness_search_benchmark.v1",
            "design_id": self.source_config.design_id,
            "top_cell": self.source_config.top_cell,
            "measurement_contract": self._contract(),
            "source_config": str(self.source_config.path),
            "seed_state": str(self.source_config.resolve_path(self.source_config.data["optimizer"]["seed_state"])),
            "backends": backends,
            "baseline_backend": BASELINE_BACKEND,
            "baseline_definition": "grouped best-so-far random local search; same initial point, Gaussian sigma, seed, legalizer, batch and reward as GRPO; no gradient or policy update",
            "seeds": seeds,
            "candidate_budget_per_branch": candidate_budget,
            "batch_size": batch_size,
            "max_workers": getattr(self, "run_settings", {}).get("max_workers", 1),
            "layout_budget": 0,
            "action_dim": legalizer.action_dim,
            "variable_names": [variable.name for variable in legalizer.variables],
            "initial_values": initial,
            "initial_action_normalized": legalizer.values_to_normalized(initial),
            "branch_configs": {
                f"{backend}/seed_{seed}": str(config.path)
                for (backend, seed), config in configs.items()
            },
        }
        _atomic_json(self.output_dir / "manifest.json", manifest)

    def _write_all(
        self,
        configs: dict[tuple[str, int], HarnessConfig],
        backends: list[str],
        seeds: list[int],
        candidate_budget: int,
        batch_size: int,
    ) -> dict[str, Any]:
        rows = _candidate_rows(configs, self._contract())
        failures = list(self.infrastructure_failures)
        for row in rows:
            if row["infrastructure_failure"]:
                item = {
                    "backend": row["backend"], "seed": row["seed"],
                    "candidate_id": row["candidate_id"], "reason": "candidate_infrastructure_failure",
                }
                if item not in failures:
                    failures.append(item)
        _atomic_json(self.output_dir / "infrastructure_failures.json", failures)
        _write_csv(self.output_dir / "candidates.csv", rows)
        curves = _reward_curves(rows)
        _write_csv(self.output_dir / "reward_curves.csv", curves)
        deficits = _deficit_rows(rows)
        _write_csv(self.output_dir / "metric_deficits.csv", deficits)
        summary = _summarize(
            rows, curves, backends, seeds, candidate_budget, self.source_config.design_id,
            self._contract(), failures,
            self.prior_elapsed_seconds + time.monotonic() - self.started,
        )
        _atomic_json(self.output_dir / "summary.json", summary)
        progress = {
            "schema_version": "analog_harness_search_benchmark_progress.v1",
            "completion_status": summary["completion_status"],
            "candidate_budget": candidate_budget,
            "batch_size": batch_size,
            "branch_counts": _branch_counts(self.output_dir),
            "remaining_candidates": summary["remaining_candidates"],
            "elapsed_seconds": summary["elapsed_seconds"],
        }
        _atomic_json(self.output_dir / "progress.json", progress)
        (self.output_dir / "progress.md").write_text(_progress_markdown(summary), encoding="utf-8")
        (self.output_dir / "REPORT.md").write_text(_report_markdown(summary), encoding="utf-8")
        return summary

    def _seed_state(self) -> dict[str, Any]:
        path = self.source_config.resolve_path(self.source_config.data["optimizer"]["seed_state"])
        return json.loads(path.read_text(encoding="utf-8"))

    def _contract(self) -> str:
        return str(self.source_config.data.get("simulation", {}).get("measurement_contract", ""))


def _candidate_rows(
    configs: dict[tuple[str, int], HarnessConfig], contract: str
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for (backend, seed), config in configs.items():
        for index, state in enumerate(CandidateStore(config.run_dir).read_candidate_states(), start=1):
            evaluation = state.get("performance_evaluation") or {}
            reward_eval = state.get("reward_evaluation") or {}
            metadata = state.get("optimizer_metadata") or {}
            components = reward_eval.get("components") or []
            rows.append({
                "backend": backend,
                "seed": seed,
                "candidate_index": index,
                "candidate_id": state.get("candidate_id"),
                "reward": state.get("reward"),
                "learning_reward": state.get("learning_reward", state.get("reward")),
                "algorithm_version": metadata.get("algorithm_version", "1"),
                "group_id": metadata.get("grpo_group_id", metadata.get("group_id")),
                "sample_id": metadata.get("grpo_sample_id", metadata.get("sample_id")),
                "closure_level": state.get("closure_level"),
                "performance_feasible": evaluation.get("feasible"),
                "measurement_contract": evaluation.get("measurement_contract"),
                "contract_match": evaluation.get("measurement_contract") == contract,
                "provenance_valid": _search_provenance_valid(backend, state),
                "hard_violation_count": sum(1 for item in evaluation.get("violations", []) if item.get("hard", True)),
                "normalized_deficit_total": sum(
                    max(0.0, -float(item.get("normalized_margin", 0.0)))
                    if isinstance(item.get("normalized_margin"), (int, float)) else 1.0
                    for item in components if item.get("hard", True) and not item.get("satisfied", False)
                ),
                "simulation_count": _simulation_count(state),
                "candidate_elapsed_seconds": _candidate_elapsed_seconds(
                    config.run_dir / str(state.get("candidate_id")) / "state.json",
                    state,
                ),
                "action_normalized": json.dumps(state.get("action_normalized"), separators=(",", ":")),
                "requested_action": json.dumps(
                    metadata.get("requested_action", state.get("action_normalized")), separators=(",", ":")
                ),
                "requested_action_recorded": "requested_action" in metadata,
                "legalized_action": json.dumps(
                    metadata.get("legalized_action", state.get("action_normalized")), separators=(",", ":")
                ),
                "values": json.dumps(state.get("values"), sort_keys=True, separators=(",", ":")),
                "active_block": metadata.get("active_block"),
                "optimizer_overhead_seconds": (
                    max(
                        0.0,
                        float((metadata.get("native_grpo_v2_status_after_observe") or {}).get("optimizer_seconds", 0.0))
                        - float((metadata.get("native_grpo_v2_status") or {}).get("optimizer_seconds", 0.0)),
                    )
                    if backend == GRPO_V2_BACKEND else 0.0
                ),
                "reward_components": json.dumps(components, sort_keys=True, separators=(",", ":")),
                "infrastructure_failure": _infrastructure_failure(state),
                "state_path": str(config.run_dir / str(state.get("candidate_id")) / "state.json"),
            })
    return sorted(rows, key=lambda row: (int(row["seed"]), str(row["backend"]), int(row["candidate_index"])))


def _reward_curves(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    curves: list[dict[str, Any]] = []
    keys = sorted({(str(row["backend"]), int(row["seed"])) for row in rows})
    for backend, seed in keys:
        branch = [row for row in rows if row["backend"] == backend and row["seed"] == seed]
        best = -math.inf
        best_deficit = math.inf
        for row in branch:
            best = max(best, float(row["reward"]))
            best_deficit = min(best_deficit, float(row["normalized_deficit_total"]))
            curves.append({
                "backend": backend, "seed": seed,
                "candidate_index": row["candidate_index"], "reward": row["reward"],
                "best_so_far_reward": best,
                "best_so_far_normalized_deficit": best_deficit,
            })
    return curves


def _deficit_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in rows:
        for component in json.loads(str(row["reward_components"])):
            result.append({
                "backend": row["backend"], "seed": row["seed"],
                "candidate_index": row["candidate_index"], "candidate_id": row["candidate_id"],
                "metric": component.get("metric"), "target": component.get("target"),
                "measured": component.get("measured"), "worst_corner": component.get("worst_corner"),
                "satisfied": component.get("satisfied"),
                "normalized_deficit": (
                    max(0.0, -float(component["normalized_margin"]))
                    if isinstance(component.get("normalized_margin"), (int, float)) else 1.0
                ),
            })
    return result


def _summarize(
    rows: list[dict[str, Any]], curves: list[dict[str, Any]], backends: list[str], seeds: list[int],
    budget: int, design_id: str, contract: str, failures: list[dict[str, Any]], elapsed: float,
) -> dict[str, Any]:
    counts = {backend: {str(seed): sum(1 for row in rows if row["backend"] == backend and row["seed"] == seed) for seed in seeds} for backend in backends}
    complete = all(counts[backend][str(seed)] == budget for backend in backends for seed in seeds)
    equal = all(len({counts[backend][str(seed)] for backend in backends}) == 1 for seed in seeds)
    contract_valid = all(bool(row["contract_match"]) for row in rows)
    provenance_valid = all(bool(row["provenance_valid"]) for row in rows)
    initial_equal = all(
        len({row["action_normalized"] for row in rows if row["seed"] == seed and row["candidate_index"] == 1}) == 1
        for seed in seeds
    )
    first_group_auditable = all(
        row["requested_action_recorded"]
        for row in rows if row["group_id"] == 1
    )
    first_group_equal = first_group_auditable and all(
        all(
            len({
                row["requested_action"] for row in rows
                if row["seed"] == seed and row["group_id"] == 1 and row["sample_id"] == sample_id
            }) == 1
            for sample_id in {
                row["sample_id"] for row in rows if row["seed"] == seed and row["group_id"] == 1
            }
        )
        for seed in seeds
    )
    comparison_valid = (
        bool(rows) and equal and contract_valid and provenance_valid
        and initial_equal
        and (first_group_equal if GRPO_V2_BACKEND in backends else True)
        and not failures
    )
    stats: dict[str, Any] = {}
    for backend in backends:
        branch_rows = [row for row in rows if row["backend"] == backend]
        feasible_by_seed: dict[str, int | None] = {}
        auc_by_seed: dict[str, float | None] = {}
        deficit_auc_by_seed: dict[str, float | None] = {}
        best_by_seed: dict[str, dict[str, Any] | None] = {}
        best_hard: list[int] = []
        best_deficit: list[float] = []
        for seed in seeds:
            seeded = [row for row in branch_rows if row["seed"] == seed]
            feasible = next((int(row["candidate_index"]) for row in seeded if row["performance_feasible"] is True), None)
            feasible_by_seed[str(seed)] = feasible
            seeded_curve = [row for row in curves if row["backend"] == backend and row["seed"] == seed]
            auc_by_seed[str(seed)] = (
                sum(float(row["best_so_far_reward"]) for row in seeded_curve) / len(seeded_curve)
                if seeded_curve else None
            )
            deficit_auc_by_seed[str(seed)] = (
                sum(float(row["best_so_far_normalized_deficit"]) for row in seeded_curve) / len(seeded_curve)
                if seeded_curve else None
            )
            if seeded:
                best = max(seeded, key=lambda row: float(row["reward"]))
                best_by_seed[str(seed)] = {
                    "candidate_id": best["candidate_id"],
                    "reward": float(best["reward"]),
                    "hard_violation_count": int(best["hard_violation_count"]),
                    "normalized_deficit_total": float(best["normalized_deficit_total"]),
                }
                best_hard.append(int(best["hard_violation_count"]))
                best_deficit.append(float(best["normalized_deficit_total"]))
            else:
                best_by_seed[str(seed)] = None
        stats[backend] = {
            "completed_candidate_count": len(branch_rows),
            "candidate_count_by_seed": counts[backend],
            "feasible_seed_count": sum(value is not None for value in feasible_by_seed.values()),
            "first_feasible_candidate": feasible_by_seed,
            "best_reward": max((float(row["reward"]) for row in branch_rows), default=None),
            "reward_auc": auc_by_seed,
            "mean_reward_auc": _mean_not_none(auc_by_seed.values()),
            "normalized_deficit_auc": deficit_auc_by_seed,
            "mean_normalized_deficit_auc": _mean_not_none(deficit_auc_by_seed.values()),
            "best_candidate_by_seed": best_by_seed,
            "best_so_far_hard_violation_mean": statistics.fmean(best_hard) if best_hard else None,
            "best_so_far_normalized_deficit_mean": statistics.fmean(best_deficit) if best_deficit else None,
            "simulation_count": sum(int(row["simulation_count"]) for row in branch_rows),
            "elapsed_seconds": sum(float(row["candidate_elapsed_seconds"]) for row in branch_rows),
            "optimizer_overhead_seconds": sum(
                float(row["optimizer_overhead_seconds"] or 0.0) for row in branch_rows
            ),
            "mean_candidate_elapsed_seconds": (
                statistics.fmean(float(row["candidate_elapsed_seconds"]) for row in branch_rows)
                if branch_rows else None
            ),
        }
    winner, strength = _winner(stats, backends, seeds, complete, comparison_valid)
    if failures:
        status = "infrastructure_blocked"
    elif not comparison_valid:
        status = "invalid_comparison"
    elif complete:
        status = "benchmark_complete"
    else:
        status = "partially_complete"
    return {
        "schema_version": "analog_harness_search_benchmark_summary.v1",
        "design_id": design_id,
        "measurement_contract": contract,
        "baseline_backend": BASELINE_BACKEND,
        "compared_backends": backends,
        "seeds": seeds,
        "candidate_budget": budget,
        "completed_candidate_count": {backend: stats[backend]["completed_candidate_count"] for backend in backends},
        "feasible_seed_count": {backend: stats[backend]["feasible_seed_count"] for backend in backends},
        "first_feasible_candidate": {backend: stats[backend]["first_feasible_candidate"] for backend in backends},
        "best_reward": {backend: stats[backend]["best_reward"] for backend in backends},
        "reward_auc": {backend: stats[backend]["reward_auc"] for backend in backends},
        "normalized_deficit_auc": {
            backend: stats[backend]["normalized_deficit_auc"] for backend in backends
        },
        "first_group_proposals_equal": first_group_equal,
        "first_group_proposals_auditable": first_group_auditable,
        "best_candidate_by_seed": {backend: stats[backend]["best_candidate_by_seed"] for backend in backends},
        "hard_violation_count": {backend: stats[backend]["best_so_far_hard_violation_mean"] for backend in backends},
        "normalized_deficit": {backend: stats[backend]["best_so_far_normalized_deficit_mean"] for backend in backends},
        "simulation_count": {backend: stats[backend]["simulation_count"] for backend in backends},
        "backend_elapsed_seconds": {backend: stats[backend]["elapsed_seconds"] for backend in backends},
        "optimizer_overhead_seconds": {
            backend: stats[backend]["optimizer_overhead_seconds"] for backend in backends
        },
        "optimizer_overhead_fraction": {
            backend: (
                stats[backend]["optimizer_overhead_seconds"] / stats[backend]["elapsed_seconds"]
                if stats[backend]["elapsed_seconds"] > 0.0 else None
            )
            for backend in backends
        },
        "mean_candidate_elapsed_seconds": {
            backend: stats[backend]["mean_candidate_elapsed_seconds"] for backend in backends
        },
        "elapsed_seconds": round(float(elapsed), 6),
        "completion_status": status,
        "comparison_valid": comparison_valid,
        "winner": winner,
        "conclusion_strength": strength,
        "statistics": stats,
        "remaining_candidates": {
            backend: {str(seed): max(0, budget - counts[backend][str(seed)]) for seed in seeds}
            for backend in backends
        },
        "blockers": failures,
        "reward_auc_definition": "arithmetic mean of the per-candidate best-so-far strict reward; higher is better",
        "normalized_deficit_auc_definition": (
            "arithmetic mean of per-candidate best-so-far total normalized hard deficit; lower is better"
        ),
    }


def _winner(
    stats: dict[str, Any], backends: list[str], seeds: list[int], complete: bool, valid: bool
) -> tuple[str, str]:
    if not valid:
        return "inconclusive", "invalid"
    learning_backend = next(
        backend for backend in backends if backend in {GRPO_BACKEND, GRPO_V2_BACKEND}
    )
    grpo, baseline = stats[learning_backend], stats[BASELINE_BACKEND]
    if grpo["feasible_seed_count"] != baseline["feasible_seed_count"]:
        winner = learning_backend if grpo["feasible_seed_count"] > baseline["feasible_seed_count"] else "baseline"
    elif grpo["feasible_seed_count"]:
        g = [value for value in grpo["first_feasible_candidate"].values() if value is not None]
        b = [value for value in baseline["first_feasible_candidate"].values() if value is not None]
        if statistics.median(g) == statistics.median(b):
            winner = "tie"
        else:
            winner = learning_backend if statistics.median(g) < statistics.median(b) else "baseline"
    else:
        ga, ba = grpo["mean_reward_auc"], baseline["mean_reward_auc"]
        gh, bh = grpo["best_so_far_hard_violation_mean"], baseline["best_so_far_hard_violation_mean"]
        gd, bd = grpo["best_so_far_normalized_deficit_mean"], baseline["best_so_far_normalized_deficit_mean"]
        grpo_consistent = ga > ba and gh <= bh and gd <= bd
        base_consistent = ba > ga and bh <= gh and bd <= gd
        winner = learning_backend if grpo_consistent else ("baseline" if base_consistent else "inconclusive")
    if not complete or len(seeds) < 3:
        return (winner if winner == "tie" else "inconclusive"), "preliminary"
    return winner, "verified_for_this_budget" if winner != "inconclusive" else "insufficient_evidence"


def _simulation_count(state: dict[str, Any]) -> int:
    count = 0
    for packet in state.get("evidence", []):
        if packet.get("stage") in {"pre_sim", "post_sim"}:
            count += 1
        elif packet.get("stage") in {"pre_pvt_sim", "pvt_sim"}:
            statuses = (packet.get("physical_feedback") or {}).get("pvt_corner_statuses") or {}
            count += len(statuses) or 1
    return count


def _candidate_elapsed_seconds(state_path: Path, state: dict[str, Any]) -> float:
    """Estimate wall time from compile artifact creation to atomic state completion."""

    try:
        completed = state_path.stat().st_mtime
        candidate_dir = Path(str((state.get("artifacts") or {}).get("candidate_dir", state_path.parent)))
        starts = [path.stat().st_mtime for path in candidate_dir.rglob("*") if path.is_file()]
        started = min(starts) if starts else completed
        return round(max(0.0, completed - started), 6)
    except OSError:
        return 0.0


def _infrastructure_failure(state: dict[str, Any]) -> bool:
    if (state.get("redesign_request") or {}).get("owner") == "eda_runtime":
        return True
    return any(
        bool((packet.get("physical_feedback") or {}).get("runtime_failure"))
        or packet.get("status") in {"runtime_failure", "infrastructure_failure"}
        for packet in state.get("evidence", [])
    )


def _search_provenance_valid(backend: str, state: dict[str, Any]) -> bool:
    metadata = state.get("optimizer_metadata") or {}
    if backend == BASELINE_BACKEND:
        return (
            state.get("optimizer_source") == BASELINE_BACKEND
            and metadata.get("optimizer_backend") == BASELINE_BACKEND
            and metadata.get("algorithm") == "grouped_best_so_far_random_local_search"
            and metadata.get("policy_learning") is False
            and isinstance(metadata.get("group_id"), int)
            and isinstance(metadata.get("sample_id"), int)
        )
    return (
        state.get("optimizer_source") == backend
        and metadata.get("optimizer_backend") == "grpo_online"
        and isinstance(metadata.get("grpo_group_id"), int)
        and isinstance(metadata.get("grpo_sample_id"), int)
    )


def _next_candidate_index(run_dir: Path) -> int:
    ids = [int(path.name.split("_", 1)[1]) for path in run_dir.glob("cand_*") if path.name.split("_", 1)[-1].isdigit()]
    return max(ids, default=0) + 1


def _pending_unobserved_count(config: HarnessConfig, backend: str) -> int:
    filename = (
        "native_grpo_v2_policy.json" if backend == GRPO_V2_BACKEND
        else ("native_grpo_policy.json" if backend == GRPO_BACKEND else "random_local_search.json")
    )
    path = config.run_dir / "optimizer" / filename
    if not path.is_file():
        return 0
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        groups = payload.get("pending_groups") or {}
        if not groups:
            return 0
        group = groups[min(groups, key=lambda value: int(value))]
        return sum(item.get("reward") is None for item in group)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return 0


def _branch_counts(output_dir: Path) -> dict[str, int]:
    return {
        str(path.parent.relative_to(output_dir / "branches")): len(list(path.glob("cand_*/state.json")))
        for path in (output_dir / "branches").glob("*/seed_*/run")
    }


def _mean_not_none(values: Any) -> float | None:
    data = [float(value) for value in values if value is not None]
    return statistics.fmean(data) if data else None


def _previous_elapsed_seconds(path: Path) -> float:
    if not path.is_file():
        return 0.0
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("elapsed_seconds", 0.0)
        return max(0.0, float(value))
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return 0.0


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        if fields:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    temporary.replace(path)


def _atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _progress_markdown(summary: dict[str, Any]) -> str:
    lines = ["# Search Benchmark Progress", "", f"- Status: `{summary['completion_status']}`", f"- Comparison valid: `{str(summary['comparison_valid']).lower()}`", f"- Winner: `{summary['winner']}`", "", "| Backend | Completed | Best reward | Feasible seeds |", "| --- | ---: | ---: | ---: |"]
    for backend in summary["compared_backends"]:
        lines.append(f"| {backend} | {summary['completed_candidate_count'][backend]} | {summary['best_reward'][backend]} | {summary['feasible_seed_count'][backend]} |")
    return "\n".join(lines) + "\n"


def _report_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Native GRPO versus Random Local Search", "",
        "The baseline is grouped best-so-far random local search. It uses the same initial action, Gaussian sigma, seeds, legalizer, batch size, strict reward, nominal simulation, and PVT simulation as native GRPO, but performs no gradient or policy update.", "",
        f"- Completion: `{summary['completion_status']}`",
        f"- Comparison valid: `{str(summary['comparison_valid']).lower()}`",
        f"- Winner: `{summary['winner']}`",
        f"- Conclusion strength: `{summary['conclusion_strength']}`",
        "", "| Backend | Feasible seeds | Best reward | Mean reward AUC | Best-so-far hard violations | Best-so-far normalized deficit | Simulations | Mean candidate seconds |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for backend in summary["compared_backends"]:
        stats = summary["statistics"][backend]
        lines.append(
            f"| {backend} | {stats['feasible_seed_count']} | {stats['best_reward']} | "
            f"{stats['mean_reward_auc']} | {stats['best_so_far_hard_violation_mean']} | "
            f"{stats['best_so_far_normalized_deficit_mean']} | {stats['simulation_count']} | "
            f"{stats['mean_candidate_elapsed_seconds']} |"
        )
    lines.extend([
        "", "## Per-seed evidence", "",
        "| Backend | Seed | First feasible | Best candidate | Best reward | Reward AUC | Hard violations | Normalized deficit |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ])
    for backend in summary["compared_backends"]:
        stats = summary["statistics"][backend]
        for seed in summary["seeds"]:
            key = str(seed)
            best = stats["best_candidate_by_seed"][key] or {}
            lines.append(
                f"| {backend} | {seed} | {stats['first_feasible_candidate'][key]} | "
                f"{best.get('candidate_id')} | {best.get('reward')} | {stats['reward_auc'][key]} | "
                f"{best.get('hard_violation_count')} | {best.get('normalized_deficit_total')} |"
            )
    lines.extend([
        "", "## Interpretation", "",
        "A policy update is not treated as performance success. Physical L6 is not part of this pre-layout search comparison.",
        "If reward AUC, hard-violation count, and normalized deficit point in different directions, the result remains inconclusive.",
    ])
    return "\n".join(lines) + "\n"
