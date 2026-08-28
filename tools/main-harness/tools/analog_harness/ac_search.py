"""Directed nominal-AC sizing screens for amplifier performance repair."""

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


class ACDirectedSearch:
    """Search configured sizing grids with the unchanged ACDC testbench only.

    This inexpensive screen is deliberately insufficient for candidate
    promotion.  Its report identifies points that still need nominal transient
    and all-corner PVT verification before they can reach layout.
    """

    def __init__(self, config: HarnessConfig):
        self.source_config = config
        self.output_dir = config.run_dir / "measurement_audit" / "ac_directed"
        self.config = HarnessConfig(path=config.path, data=copy.deepcopy(config.data), repo_root=config.repo_root)
        self.legalizer = SizingLegalizer(self.config.variables)
        self.compiler = SpiceCandidateCompiler(self.config, self.legalizer)
        self.simulator = AnalogGymTemplateSimulator(self.config)
        self.settings = dict(self.config.data.get("ac_directed_search", {}))

    def run(
        self,
        *,
        base_candidate: str | None = None,
        stages_override: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        stages = stages_override if stages_override is not None else self.settings.get("stages", [])
        if not isinstance(stages, list) or not stages:
            raise ValueError("ac_directed_search.stages must contain at least one search stage")
        current = self._base_values(base_candidate)
        points: list[dict[str, Any]] = []
        summaries: list[dict[str, Any]] = []
        for stage_index, stage in enumerate(stages, start=1):
            stage_points = self._run_stage(stage_index, stage, current)
            points.extend(stage_points)
            current = dict(max(stage_points, key=self._rank_key)["values"])
            summaries.append(
                {
                    "name": str(stage.get("name", f"stage_{stage_index}")),
                    "point_count": len(stage_points),
                    "ac_qualified_count": sum(bool(point["ac_qualified"]) for point in stage_points),
                    "best_point": max(stage_points, key=self._rank_key),
                }
            )
        ranked = sorted(points, key=self._rank_key, reverse=True)
        qualified = [point for point in ranked if point["ac_qualified"]]
        report = {
            "design_id": self.config.design_id,
            "measurement_contract": self.simulator.measurement_contract,
            "base_candidate": base_candidate,
            "screen_constraints": self._constraint_names(),
            "screen_scope": "nominal_ac_only_not_promotion_evidence",
            "sampled_point_count": len(points),
            "ac_qualified_point_count": len(qualified),
            "recommendation": "run_nominal_transient_and_pvt" if qualified else "continue_directed_ac_sizing",
            "top_candidates": ranked[: max(1, int(self.settings.get("top_k", 10)))],
            "stages": summaries,
            "points": points,
        }
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "ac_directed_search.json"
        markdown_path = self.output_dir / "ac_directed_search.md"
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(self._render_markdown(report), encoding="utf-8")
        return {
            "design_id": report["design_id"],
            "sampled_point_count": report["sampled_point_count"],
            "ac_qualified_point_count": report["ac_qualified_point_count"],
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
        candidates = stage.get("candidates", [])
        if axes and candidates:
            raise ValueError(f"AC search stage {stage_index} cannot use both axes and candidates")
        if axes:
            if not isinstance(axes, dict):
                raise ValueError(f"AC search stage {stage_index} axes must be a mapping")
            point_overrides = [dict(zip(list(axes), combination)) for combination in itertools.product(*(axes[name] for name in axes))]
        elif candidates:
            if not isinstance(candidates, list) or not all(isinstance(item, dict) for item in candidates):
                raise ValueError(f"AC search stage {stage_index} candidates must be a list of mappings")
            point_overrides = [dict(item) for item in candidates]
        else:
            raise ValueError(f"AC search stage {stage_index} has no axes or candidates")
        unknown = sorted({name for overrides in point_overrides for name in overrides} - set(self.legalizer.by_name))
        if unknown:
            raise ValueError(f"unknown AC search variables: {', '.join(unknown)}")
        points: list[dict[str, Any]] = []
        for point_index, overrides in enumerate(point_overrides, start=1):
            values = dict(base)
            values.update(overrides)
            legal = self.legalizer.legalize_values(values)
            candidate_id = f"ac_s{stage_index:02d}_p{point_index:04d}"
            compiled = self.compiler.compile(
                candidate_id,
                legal,
                self.legalizer.values_to_normalized(legal),
                run_dir=self.output_dir / "runs",
            )
            packet = self.simulator.evaluate_pre_layout_ac(compiled, skip_sim=False)
            violations = self._violations(packet.metrics, packet.status)
            points.append(
                {
                    "candidate_id": candidate_id,
                    "stage": str(stage.get("name", f"stage_{stage_index}")),
                    "status": packet.status,
                    "values": legal,
                    "metrics": packet.metrics,
                    "ac_qualified": not violations,
                    "constraint_violations": violations,
                    "rank_score": self._score(packet.metrics, packet.status),
                    "artifacts": packet.artifacts,
                    "messages": packet.messages,
                }
            )
        return points

    def _base_values(self, base_candidate: str | None) -> dict[str, float | int]:
        values = self.legalizer.initial_values()
        if base_candidate:
            state_path = self.source_config.run_dir / base_candidate / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            loaded = state.get("values") if isinstance(state, dict) else None
            if not isinstance(loaded, dict):
                raise ValueError(f"candidate state has no sizing values: {state_path}")
            values = loaded
        values.update(dict(self.settings.get("base_overrides", {})))
        return self.legalizer.legalize_values(values)

    def _constraint_names(self) -> list[str]:
        configured = self.settings.get("screen_constraints", [])
        return [str(name) for name in configured] if configured else ["dcgain", "GBW", "phase_margin", "Power", "Active_Area"]

    def _violations(self, metrics: dict[str, Any], status: str) -> list[dict[str, Any]]:
        violations: list[dict[str, Any]] = []
        if status != "pass":
            return [{"metric": "simulation", "reason": f"status:{status}"}]
        for name in self._constraint_names():
            spec = self.config.performance.get(name, {})
            value = metrics.get(name)
            if not isinstance(spec, dict) or not isinstance(value, (int, float)):
                violations.append({"metric": name, "reason": "metric_missing", "measured": value})
                continue
            target = float(spec["target"])
            objective = str(spec.get("objective", "max"))
            passed = float(value) <= target if objective == "min" else float(value) >= target
            if not passed:
                violations.append({"metric": name, "reason": "target_not_met", "measured": float(value), "target": target})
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
            ratio = target / max(float(value), 1.0e-30) if str(spec.get("objective", "max")) == "min" else float(value) / max(abs(target), 1.0e-30)
            ratios.append(ratio)
        return min(ratios) + 0.02 * sum(min(value, 2.0) for value in ratios) / max(len(ratios), 1)

    @staticmethod
    def _rank_key(point: dict[str, Any]) -> tuple[int, int, float]:
        return (int(bool(point.get("ac_qualified"))), -len(point.get("constraint_violations", [])), float(point.get("rank_score", -1.0e30)))

    @staticmethod
    def _render_markdown(report: dict[str, Any]) -> str:
        lines = [
            "# Directed Nominal AC Search",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Screen scope: `{report['screen_scope']}`",
            f"- Sampled points: {report['sampled_point_count']}",
            f"- AC-qualified points: {report['ac_qualified_point_count']}",
            f"- Recommendation: **{report['recommendation']}**",
            "",
            "## Top Candidates",
            "",
            "| Candidate | Qualified | Violations | Gain (dB) | GBW (Hz) | PM (deg) | Power (mW) |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for point in report["top_candidates"]:
            metrics = point["metrics"]
            lines.append(
                f"| `{point['candidate_id']}` | {point['ac_qualified']} | {len(point['constraint_violations'])} | "
                f"{_fmt(metrics.get('dcgain'))} | {_fmt(metrics.get('GBW'))} | "
                f"{_fmt(metrics.get('phase_margin'))} | {_fmt(metrics.get('Power'))} |"
            )
        return "\n".join(lines) + "\n"


def _fmt(value: Any) -> str:
    return "-" if not isinstance(value, (int, float)) else f"{float(value):.7g}"
