"""Directed pre-layout PVT screening for physical feedback candidates."""

from __future__ import annotations

import copy
import itertools
import json
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .legalizer import SizingLegalizer
from .sim import AnalogGymTemplateSimulator
from .spice import SpiceCandidateCompiler


class PVTDirectedSearch:
    """Search small configured sizing slices using worst-corner metrics."""

    def __init__(self, config: HarnessConfig):
        self.source_config = config
        self.output_dir = config.run_dir / "measurement_audit" / "pvt_directed"
        data = copy.deepcopy(config.data)
        data.setdefault("simulation", {}).setdefault("measurement_audit", {})[
            "capture_device_operating_points"
        ] = True
        self.config = HarnessConfig(path=config.path, data=data, repo_root=config.repo_root)
        self.legalizer = SizingLegalizer(self.config.variables)
        self.compiler = SpiceCandidateCompiler(self.config, self.legalizer)
        self.simulator = AnalogGymTemplateSimulator(self.config)
        self.settings = dict(self.config.data.get("pvt_directed_search", {}))

    def run(self, *, base_candidate: str | None = None) -> dict[str, Any]:
        stages = self.settings.get("stages", [])
        if not isinstance(stages, list) or not stages:
            raise ValueError("pvt_directed_search.stages must contain at least one search stage")
        current = self._base_values(base_candidate)
        points: list[dict[str, Any]] = []
        stage_summaries: list[dict[str, Any]] = []
        for stage_index, stage in enumerate(stages, start=1):
            stage_points = self._run_stage(stage_index, stage, current)
            points.extend(stage_points)
            best = max(stage_points, key=self._rank_key)
            current = dict(best["values"])
            stage_summaries.append(
                {
                    "name": str(stage.get("name", f"stage_{stage_index}")),
                    "point_count": len(stage_points),
                    "qualified_count": sum(bool(point["qualified_for_layout"]) for point in stage_points),
                    "best_point": best,
                }
            )

        ranked = sorted(points, key=self._rank_key, reverse=True)
        top_k = max(1, int(self.settings.get("top_k", 5)))
        qualified = [point for point in ranked if point["qualified_for_layout"]]
        report = {
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "measurement_contract": self.simulator.measurement_contract,
            "base_candidate": base_candidate,
            "screen_constraints": self._constraint_names(),
            "sampled_point_count": len(points),
            "qualified_point_count": len(qualified),
            "recommendation": "promote_top_pvt_candidates" if qualified else "continue_directed_pvt_sizing",
            "top_candidates": ranked[:top_k],
            "stages": stage_summaries,
            "points": points,
        }
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "pvt_directed_search.json"
        markdown_path = self.output_dir / "pvt_directed_search.md"
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(self._render_markdown(report), encoding="utf-8")
        return {
            "design_id": report["design_id"],
            "measurement_contract": report["measurement_contract"],
            "sampled_point_count": report["sampled_point_count"],
            "qualified_point_count": report["qualified_point_count"],
            "recommendation": report["recommendation"],
            "top_candidates": report["top_candidates"],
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
            raise ValueError(f"PVT search stage {stage_index} has no axes")
        unknown = sorted(set(axes) - set(self.legalizer.by_name))
        if unknown:
            raise ValueError(f"unknown PVT search variables: {', '.join(unknown)}")
        names = list(axes)
        points: list[dict[str, Any]] = []
        for point_index, combination in enumerate(itertools.product(*(axes[name] for name in names)), start=1):
            values = dict(base)
            values.update(dict(zip(names, combination)))
            legal = self.legalizer.legalize_values(values)
            candidate_id = f"pvt_s{stage_index:02d}_p{point_index:04d}"
            compiled = self.compiler.compile(
                candidate_id,
                legal,
                self.legalizer.values_to_normalized(legal),
                run_dir=self.output_dir / "runs",
            )
            packet = self.simulator.evaluate_pre_layout_pvt(compiled, skip_sim=False)
            violations = self._violations(packet.metrics, packet.status)
            score = self._score(packet.metrics, packet.status)
            points.append(
                {
                    "candidate_id": candidate_id,
                    "stage": str(stage.get("name", f"stage_{stage_index}")),
                    "status": packet.status,
                    "values": legal,
                    "metrics": packet.metrics,
                    "qualified_for_layout": not violations,
                    "constraint_violations": violations,
                    "rank_score": score,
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
        configured = self.settings.get("screen_constraints", [])
        if configured:
            return [str(name) for name in configured]
        return [name for name, spec in self.config.performance.items() if isinstance(spec, dict)]

    def _violations(self, metrics: dict[str, Any], status: str) -> list[dict[str, Any]]:
        violations: list[dict[str, Any]] = []
        if status != "pass":
            violations.append({"metric": "simulation", "reason": f"status:{status}"})
        for name in self._constraint_names():
            spec = self.config.performance.get(name, {})
            value = metrics.get(name)
            if not isinstance(spec, dict) or not isinstance(value, (int, float)):
                violations.append({"metric": name, "reason": "metric_missing", "measured": value})
                continue
            target = float(spec["target"])
            objective = str(spec.get("objective", "max"))
            satisfied = float(value) <= target if objective == "min" else float(value) >= target
            if not satisfied:
                violations.append(
                    {"metric": name, "reason": "target_not_met", "measured": float(value), "target": target}
                )
        return violations

    def _score(self, metrics: dict[str, Any], status: str) -> float:
        if status != "pass":
            return -1.0e30
        ratios: list[float] = []
        for name in self._constraint_names():
            spec = self.config.performance.get(name, {})
            value = metrics.get(name)
            if not isinstance(spec, dict) or not isinstance(value, (int, float)):
                return -1.0e30
            target = float(spec["target"])
            objective = str(spec.get("objective", "max"))
            if objective == "min":
                ratio = target / max(float(value), 1.0e-30)
            else:
                ratio = float(value) / max(abs(target), 1.0e-30)
            ratios.append(ratio)
        return min(ratios) + 0.05 * sum(min(ratio, 2.0) for ratio in ratios) / max(len(ratios), 1)

    @staticmethod
    def _rank_key(point: dict[str, Any]) -> tuple[int, int, float]:
        return (
            int(bool(point.get("qualified_for_layout"))),
            -len(point.get("constraint_violations", [])),
            float(point.get("rank_score", -1.0e30)),
        )

    @staticmethod
    def _render_markdown(report: dict[str, Any]) -> str:
        lines = [
            "# Directed Pre-layout PVT Search",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Measurement contract: `{report['measurement_contract']}`",
            f"- Base candidate: `{report.get('base_candidate') or 'initial'}`",
            f"- Sampled points: {report['sampled_point_count']}",
            f"- Qualified for layout: {report['qualified_point_count']}",
            f"- Recommendation: **{report['recommendation']}**",
            "",
            "## Top Candidates",
            "",
            "| Candidate | Stage | Qualified | Violations | Gain (dB) | GBW (Hz) | PM (deg) | Bias headroom (V) | Score |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for point in report["top_candidates"]:
            metrics = point["metrics"]
            lines.append(
                f"| {point['candidate_id']} | {point['stage']} | {point['qualified_for_layout']} | "
                f"{len(point['constraint_violations'])} | {_fmt(metrics.get('dcgain'))} | "
                f"{_fmt(metrics.get('GBW'))} | {_fmt(metrics.get('phase_margin'))} | "
                f"{_fmt(metrics.get('op_bias_headroom_min_v'))} | {_fmt(point.get('rank_score'))} |"
            )
        lines.extend(["", "Only the configured sampled envelope is ranked; this is not a global optimum proof."])
        return "\n".join(lines) + "\n"


def _fmt(value: Any) -> str:
    return "n/a" if not isinstance(value, (int, float)) else f"{float(value):.8g}"
