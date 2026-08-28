"""Constrained sampled-envelope search for analog performance targets."""

from __future__ import annotations

import copy
import itertools
import json
import math
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .feedback import FeedbackRouter
from .legalizer import SizingLegalizer
from .sim import AnalogGymTemplateSimulator
from .spice import SpiceCandidateCompiler


class ReachabilityAudit:
    """Search configured sizing slices while enforcing non-objective constraints."""

    def __init__(self, config: HarnessConfig):
        self.source_config = config
        self.output_dir = config.run_dir / "measurement_audit" / "reachability"
        data = copy.deepcopy(config.data)
        data.setdefault("paths", {})["runs_dir"] = str(self.output_dir / "runs")
        data.setdefault("simulation", {}).setdefault("measurement_audit", {})[
            "capture_device_operating_points"
        ] = True
        self.config = HarnessConfig(path=config.path, data=data, repo_root=config.repo_root)
        self.legalizer = SizingLegalizer(self.config.variables)
        self.compiler = SpiceCandidateCompiler(self.config, self.legalizer)
        self.simulator = AnalogGymTemplateSimulator(self.config)
        self.settings = dict(self.config.data.get("reachability_audit", {}))
        self.objective_metric = str(self.settings.get("objective_metric", "GBW"))
        objective_spec = self.config.performance.get(self.objective_metric, {})
        self.objective_target = float(self.settings.get("target", objective_spec.get("target", 0.0)))

    def run(self, *, base_candidate: str | None = None) -> dict[str, Any]:
        stages = self.settings.get("stages", [])
        if not isinstance(stages, list) or not stages:
            raise ValueError("reachability_audit.stages must contain at least one search stage")
        base = self._base_values(base_candidate)
        points: list[dict[str, Any]] = []
        stage_summaries: list[dict[str, Any]] = []
        current = dict(base)
        for stage_index, stage in enumerate(stages, start=1):
            stage_points = self._run_stage(stage_index, stage, current)
            points.extend(stage_points)
            feasible = [point for point in stage_points if point["constraints_feasible"]]
            best = self._best_point(feasible or stage_points)
            if best is not None:
                current = dict(best["values"])
            stage_summaries.append(
                {
                    "name": str(stage.get("name", f"stage_{stage_index}")),
                    "point_count": len(stage_points),
                    "constraint_feasible_count": len(feasible),
                    "best_point": best,
                }
            )

        feasible_points = [point for point in points if point["constraints_feasible"]]
        best = self._best_point(feasible_points)
        achieved = float(best["metrics"].get(self.objective_metric, 0.0)) if best else 0.0
        ratio = achieved / self.objective_target if self.objective_target > 0.0 else math.inf
        threshold = float(self.settings.get("continue_sizing_ratio_threshold", 0.8))
        if achieved >= self.objective_target:
            classification = "target_reached"
            recommendation = "continue_sizing"
        elif ratio >= threshold:
            classification = "near_target_in_sampled_envelope"
            recommendation = "continue_sizing"
        else:
            classification = "target_outside_sampled_sizing_envelope"
            recommendation = "redesign_compensation_or_topology"

        report = {
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "measurement_contract": self.simulator.measurement_contract,
            "base_candidate": base_candidate,
            "objective_metric": self.objective_metric,
            "objective_target": self.objective_target,
            "hard_constraints": self._constraint_names(),
            "sampled_point_count": len(points),
            "constraint_feasible_point_count": len(feasible_points),
            "best_feasible_point": best,
            "best_to_target_ratio": ratio,
            "classification": classification,
            "recommendation": recommendation,
            "bound_scope": "sampled_configured_sizing_envelope_not_global_proof",
            "stages": stage_summaries,
            "points": points,
        }
        report["feedback_request"] = FeedbackRouter(self.config).reachability_request(report, "L1_pre_layout_nominal")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "reachability_report.json"
        markdown_path = self.output_dir / "reachability_report.md"
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(self._render_markdown(report), encoding="utf-8")
        return {
            "design_id": report["design_id"],
            "measurement_contract": report["measurement_contract"],
            "sampled_point_count": report["sampled_point_count"],
            "constraint_feasible_point_count": report["constraint_feasible_point_count"],
            "best_feasible_point": report["best_feasible_point"],
            "best_to_target_ratio": report["best_to_target_ratio"],
            "classification": report["classification"],
            "recommendation": report["recommendation"],
            "feedback_request": report["feedback_request"],
            "report_json": str(json_path),
            "report_markdown": str(markdown_path),
        }

    def _run_stage(
        self,
        stage_index: int,
        stage: dict[str, Any],
        base: dict[str, float | int],
    ) -> list[dict[str, Any]]:
        axes = stage.get("axes", {})
        if not isinstance(axes, dict) or not axes:
            raise ValueError(f"reachability stage {stage_index} has no axes")
        unknown = [name for name in axes if name not in self.legalizer.by_name]
        if unknown:
            raise ValueError(f"unknown reachability variables: {', '.join(unknown)}")
        names = list(axes)
        values_by_axis = [list(axes[name]) for name in names]
        points: list[dict[str, Any]] = []
        for point_index, combination in enumerate(itertools.product(*values_by_axis), start=1):
            values = dict(base)
            values.update(dict(zip(names, combination)))
            legal = self.legalizer.legalize_values(values)
            candidate_id = f"reach_s{stage_index:02d}_p{point_index:04d}"
            compiled = self.compiler.compile(
                candidate_id,
                legal,
                self.legalizer.values_to_normalized(legal),
                run_dir=self.output_dir / "runs",
            )
            packet = self.simulator.evaluate_pre_layout(compiled, skip_sim=False)
            diagnostics = self._diagnostics(packet.metrics)
            violations = self._constraint_violations(packet.metrics, packet.status, diagnostics)
            points.append(
                {
                    "candidate_id": candidate_id,
                    "stage": str(stage.get("name", f"stage_{stage_index}")),
                    "status": packet.status,
                    "values": legal,
                    "metrics": packet.metrics,
                    "diagnostics": diagnostics,
                    "constraints_feasible": not violations,
                    "constraint_violations": violations,
                    "artifacts": packet.artifacts,
                    "messages": packet.messages,
                }
            )
        return points

    def _base_values(self, base_candidate: str | None) -> dict[str, float | int]:
        if not base_candidate:
            values = self.legalizer.initial_values()
        else:
            state_path = self.source_config.run_dir / base_candidate / "state.json"
            if not state_path.is_file():
                raise FileNotFoundError(f"candidate state not found: {state_path}")
            state = json.loads(state_path.read_text(encoding="utf-8"))
            values = state.get("values") if isinstance(state, dict) else None
            if not isinstance(values, dict):
                raise ValueError(f"candidate state has no sizing values: {state_path}")
        values.update(dict(self.settings.get("base_overrides", {})))
        return self.legalizer.legalize_values(values)

    def _constraint_names(self) -> list[str]:
        configured = self.settings.get("hard_constraints", [])
        if configured:
            return [str(name) for name in configured]
        return [name for name in self.config.performance if name != self.objective_metric]

    def _constraint_violations(
        self,
        metrics: dict[str, Any],
        status: str,
        diagnostics: dict[str, Any],
    ) -> list[dict[str, Any]]:
        violations: list[dict[str, Any]] = []
        if status != "pass":
            violations.append({"metric": "simulation", "reason": f"status:{status}"})
        for name in self._constraint_names():
            spec = self.config.performance.get(name, {})
            measured = metrics.get(name)
            if not isinstance(spec, dict) or not isinstance(measured, (int, float)):
                violations.append({"metric": name, "reason": "metric_missing", "measured": measured})
                continue
            target = float(spec["target"])
            objective = str(spec.get("objective", "max"))
            satisfied = float(measured) <= target if objective == "min" else float(measured) >= target
            if not satisfied:
                violations.append(
                    {"metric": name, "reason": "target_not_met", "measured": float(measured), "target": target}
                )
        mismatch_limit = self.settings.get("max_output_stage_current_mismatch_fraction")
        mismatch = diagnostics.get("output_stage_current_mismatch_fraction")
        if isinstance(mismatch_limit, (int, float)) and (
            not isinstance(mismatch, (int, float)) or float(mismatch) > float(mismatch_limit)
        ):
            violations.append(
                {
                    "metric": "output_stage_current_mismatch_fraction",
                    "reason": "limit_exceeded",
                    "measured": mismatch,
                    "target": float(mismatch_limit),
                }
            )
        return violations

    def _diagnostics(self, metrics: dict[str, Any]) -> dict[str, Any]:
        audit = self.config.data.get("simulation", {}).get("measurement_audit", {})
        pair = audit.get("output_stage_instances", ["xm4", "xm5"])
        left = _metric_abs(metrics, f"op_{pair[0]}_id_a") if len(pair) > 0 else None
        right = _metric_abs(metrics, f"op_{pair[1]}_id_a") if len(pair) > 1 else None
        mismatch = None
        if left is not None and right is not None:
            mismatch = abs(left - right) / max(left, right, 1.0e-30)
        return {
            "output_stage_pull_down_current_a": left,
            "output_stage_pull_up_current_a": right,
            "output_stage_current_mismatch_fraction": mismatch,
        }

    def _best_point(self, points: list[dict[str, Any]]) -> dict[str, Any] | None:
        return max(
            points,
            key=lambda point: float(point["metrics"].get(self.objective_metric, -math.inf)),
            default=None,
        )

    @staticmethod
    def _render_markdown(report: dict[str, Any]) -> str:
        best = report.get("best_feasible_point") or {}
        metrics = best.get("metrics", {})
        lines = [
            "# Constrained Performance Reachability Audit",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Measurement contract: `{report['measurement_contract']}`",
            f"- Objective: `{report['objective_metric']} >= {report['objective_target']:.8g}`",
            f"- Sampled points: {report['sampled_point_count']}",
            f"- Constraint-feasible points: {report['constraint_feasible_point_count']}",
            f"- Classification: **{report['classification']}**",
            f"- Recommendation: **{report['recommendation']}**",
            f"- Bound scope: `{report['bound_scope']}`",
            "",
            "## Best Feasible Point",
            "",
            f"- Candidate: `{best.get('candidate_id', 'none')}`",
            f"- GBW: `{_fmt(metrics.get('GBW'))}` Hz",
            f"- Gain: `{_fmt(metrics.get('dcgain'))}` dB",
            f"- Phase margin: `{_fmt(metrics.get('phase_margin'))}` deg",
            f"- Power: `{_fmt(metrics.get('Power'))}` mW",
            f"- Output headroom: `{_fmt(metrics.get('op_output_headroom_min_v'))}` V",
            f"- Output current mismatch: `{_fmt((best.get('diagnostics') or {}).get('output_stage_current_mismatch_fraction'))}`",
            "",
            "## Search Stages",
            "",
            "| Stage | Points | Feasible | Best GBW (Hz) |",
            "| --- | ---: | ---: | ---: |",
        ]
        for stage in report["stages"]:
            stage_metrics = (stage.get("best_point") or {}).get("metrics", {})
            lines.append(
                f"| {stage['name']} | {stage['point_count']} | {stage['constraint_feasible_count']} | "
                f"{_fmt(stage_metrics.get('GBW'))} |"
            )
        lines.extend(
            [
                "",
                "This is a bound over the configured sampled sizing envelope. It is not a proof of the global circuit limit.",
            ]
        )
        return "\n".join(lines) + "\n"


def _metric_abs(metrics: dict[str, Any], key: str) -> float | None:
    value = metrics.get(key)
    return abs(float(value)) if isinstance(value, (int, float)) else None


def _fmt(value: Any) -> str:
    return "n/a" if not isinstance(value, (int, float)) else f"{float(value):.8g}"
