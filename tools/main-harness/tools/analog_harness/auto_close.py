"""Explicit automatic performance-to-physical closure state machine."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from .config import HarnessConfig
from .controller import HarnessController


class AutoClosureRunner:
    """Run bounded GRPO groups and promote only pre-layout-PVT feasible points."""

    def __init__(
        self,
        config: HarnessConfig,
        *,
        controller_factory: Callable[[HarnessConfig], HarnessController] = HarnessController,
    ):
        self.config = config
        self.controller = controller_factory(config)
        self.settings = dict(config.data.get("automation", {}))
        self.progress_path = config.run_dir / "progress.json"
        self.progress_markdown_path = config.run_dir / "progress.md"

    def run(
        self,
        *,
        candidate_budget: int | None = None,
        batch_size: int | None = None,
        layout_budget: int | None = None,
        runtime_budget_seconds: float | None = None,
        no_improvement_group_limit: int | None = None,
        archive_good_models: bool = False,
    ) -> dict[str, Any]:
        started = time.monotonic()
        candidate_budget = max(2, int(candidate_budget or self.settings.get("candidate_budget", 64)))
        batch_size = max(2, int(batch_size or self.settings.get("batch_size", 8)))
        layout_budget = max(0, int(layout_budget if layout_budget is not None else self.settings.get("layout_budget", 4)))
        no_improvement_group_limit = max(
            1,
            int(no_improvement_group_limit or self.settings.get("no_improvement_group_limit", 5)),
        )
        runtime_budget_seconds = (
            None
            if runtime_budget_seconds is None and self.settings.get("runtime_budget_seconds") is None
            else max(1.0, float(runtime_budget_seconds or self.settings.get("runtime_budget_seconds")))
        )
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        progress: dict[str, Any] = {
            "schema_version": "analog_harness_auto_close.v1",
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "measurement_contract": required_contract or None,
            "optimizer_backend": self.config.data.get("optimizer", {}).get("backend"),
            "candidate_budget": candidate_budget,
            "batch_size": batch_size,
            "layout_budget": layout_budget,
            "groups": [],
            "layout_runs": 0,
            "termination_reason": None,
            "joint_acceptance": False,
        }
        previous = self._load_previous_progress(required_contract)
        if previous is not None:
            progress["groups"] = list(previous.get("groups") or [])
            progress["layout_runs"] = int(previous.get("layout_runs", 0))
            progress["resumed_progress"] = True
        if not bool(self.settings.get("enabled", False)):
            return self._finish(progress, "automation_disabled", started)
        if not self.config.performance or not required_contract:
            return self._finish(progress, "performance_contract_unavailable", started)
        if self.config.data.get("optimizer", {}).get("backend") != "native_grpo":
            return self._finish(progress, "native_grpo_not_selected", started)

        states = self.controller.store.read_candidate_states()
        existing_joint = self._joint_candidate(states, required_contract)
        if existing_joint is not None:
            progress["joint_candidate"] = existing_joint.get("candidate_id")
            progress["joint_acceptance"] = True
            return self._finish(progress, "joint_acceptance_reached", started)

        best_reward = self._best_reward(states)
        stale_groups = int(previous.get("no_improvement_groups", 0)) if previous else 0
        while True:
            states = self.controller.store.read_candidate_states()
            if len(states) >= candidate_budget:
                return self._finish(progress, "candidate_budget_exhausted", started)
            if runtime_budget_seconds is not None and time.monotonic() - started >= runtime_budget_seconds:
                return self._finish(progress, "runtime_budget_exhausted", started)

            remaining = candidate_budget - len(states)
            pending = self._pending_unobserved_count()
            requested = min(remaining, pending or batch_size)
            before_ids = {str(state.get("candidate_id")) for state in states}
            self.controller.run(
                max_candidates=requested,
                batch_size=requested if pending else min(batch_size, requested),
                layout_budget=0,
                skip_layout=False,
                skip_sim=False,
                use_frontend_results=False,
                force_sizing=True,
                archive_good_models=archive_good_models,
            )
            states = self.controller.store.read_candidate_states()
            new_states = [state for state in states if str(state.get("candidate_id")) not in before_ids]
            group_record: dict[str, Any] = {
                "group_index": len(progress["groups"]) + 1,
                "candidate_ids": [state.get("candidate_id") for state in new_states],
                "rewards": [state.get("reward") for state in new_states],
                "pre_layout_feasible": [],
                "promoted": [],
            }
            for state in new_states:
                if not self._pre_layout_pvt_feasible(state, required_contract):
                    continue
                candidate_id = str(state["candidate_id"])
                group_record["pre_layout_feasible"].append(candidate_id)
                if progress["layout_runs"] >= layout_budget:
                    progress["groups"].append(group_record)
                    progress["waiting_for_layout_candidate"] = candidate_id
                    return self._finish(progress, "layout_budget_exhausted", started)
                promotion = self.controller.promote_candidate(
                    candidate_id,
                    archive_good_models=archive_good_models,
                )
                progress["layout_runs"] += 1
                promoted_state = promotion.get("promotion_state") or {}
                group_record["promoted"].append({
                    "candidate_id": candidate_id,
                    "closure_level": promoted_state.get("closure_level"),
                    "performance_feasible": promoted_state.get("performance_feasible"),
                    "metric_deltas": (
                        (promoted_state.get("redesign_request") or {}).get("metric_deltas")
                    ),
                })
                if self._joint_pass(promoted_state, required_contract):
                    progress["groups"].append(group_record)
                    progress["joint_candidate"] = candidate_id
                    progress["joint_acceptance"] = True
                    return self._finish(progress, "joint_acceptance_reached", started)

            progress["groups"].append(group_record)
            current_best = self._best_reward(self.controller.store.read_candidate_states())
            if current_best > best_reward + 1.0e-12:
                best_reward = current_best
                stale_groups = 0
            else:
                stale_groups += 1
            progress["best_reward"] = None if best_reward == float("-inf") else best_reward
            progress["no_improvement_groups"] = stale_groups
            self._write_progress(progress, started)
            if stale_groups >= no_improvement_group_limit:
                return self._finish(progress, "no_improvement_group_limit", started)
            if progress["layout_runs"] >= layout_budget and layout_budget > 0:
                return self._finish(progress, "layout_budget_exhausted", started)

    def _pending_unobserved_count(self) -> int:
        checkpoint = self.config.run_dir / "optimizer" / "native_grpo_policy.json"
        if not checkpoint.is_file():
            return 0
        try:
            payload = json.loads(checkpoint.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0
        groups = payload.get("pending_groups") or {}
        if not groups:
            return 0
        oldest = groups[min(groups, key=lambda value: int(value))]
        return sum(1 for sample in oldest if sample.get("reward") is None)

    def _load_previous_progress(self, contract: str) -> dict[str, Any] | None:
        if not self.progress_path.is_file():
            return None
        try:
            payload = json.loads(self.progress_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if (
            payload.get("schema_version") != "analog_harness_auto_close.v1"
            or payload.get("design_id") != self.config.design_id
            or payload.get("measurement_contract") != (contract or None)
        ):
            return None
        return payload

    @staticmethod
    def _pre_layout_pvt_feasible(state: dict[str, Any], contract: str) -> bool:
        evaluation = state.get("performance_evaluation") or {}
        return (
            state.get("closure_level") == "L2_pre_layout_pvt"
            and evaluation.get("evaluated_stage") == "pre_pvt_sim"
            and evaluation.get("measurement_contract") == contract
            and evaluation.get("feasible") is True
        )

    @classmethod
    def _joint_candidate(cls, states: list[dict[str, Any]], contract: str) -> dict[str, Any] | None:
        return next((state for state in states if cls._joint_pass(state, contract)), None)

    @staticmethod
    def _joint_pass(state: dict[str, Any], contract: str) -> bool:
        evaluation = state.get("performance_evaluation") or {}
        return (
            state.get("closure_level") == "L6_post_layout_pvt"
            and state.get("performance_feasible") is True
            and evaluation.get("measurement_contract") == contract
            and evaluation.get("evaluated_stage") == "pvt_sim"
        )

    @staticmethod
    def _best_reward(states: list[dict[str, Any]]) -> float:
        rewards = [float(state["reward"]) for state in states if isinstance(state.get("reward"), (int, float))]
        return max(rewards, default=float("-inf"))

    def _finish(self, progress: dict[str, Any], reason: str, started: float) -> dict[str, Any]:
        progress["termination_reason"] = reason
        self._write_progress(progress, started)
        return progress

    def _write_progress(self, progress: dict[str, Any], started: float) -> None:
        progress["elapsed_seconds"] = round(time.monotonic() - started, 6)
        progress["candidate_count"] = len(self.controller.store.read_candidate_states())
        self.config.run_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.progress_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(progress, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.progress_path)
        lines = [
            "# Automatic GRPO Closure Progress",
            "",
            f"- Design: `{progress['design_id']}`",
            f"- Contract: `{progress.get('measurement_contract')}`",
            f"- Candidates: `{progress.get('candidate_count')}/{progress['candidate_budget']}`",
            f"- Layout runs: `{progress.get('layout_runs')}/{progress['layout_budget']}`",
            f"- Joint acceptance: `{str(progress.get('joint_acceptance', False)).lower()}`",
            f"- Termination: `{progress.get('termination_reason') or 'running'}`",
            "",
            "| Group | Candidates | Pre-PVT feasible | Promoted |",
            "| --- | --- | --- | --- |",
        ]
        for group in progress.get("groups", []):
            lines.append(
                f"| {group['group_index']} | {len(group['candidate_ids'])} | "
                f"{len(group['pre_layout_feasible'])} | {len(group['promoted'])} |"
            )
        self.progress_markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
