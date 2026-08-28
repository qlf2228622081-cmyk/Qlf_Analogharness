"""Finite-difference measurement audit for analog sizing variables."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .legalizer import SizingLegalizer, SizingVariable
from .sim import AnalogGymTemplateSimulator
from .spice import SpiceCandidateCompiler


class SensitivityAudit:
    """Measure a baseline and one-variable low/high perturbations."""

    def __init__(self, config: HarnessConfig):
        self.source_config = config
        self.output_dir = config.run_dir / "measurement_audit"
        data = copy.deepcopy(config.data)
        data.setdefault("paths", {})["runs_dir"] = str(self.output_dir)
        audit = data.setdefault("simulation", {}).setdefault("measurement_audit", {})
        audit["capture_device_operating_points"] = True
        self.config = HarnessConfig(path=config.path, data=data, repo_root=config.repo_root)
        self.legalizer = SizingLegalizer(self.config.variables)
        self.compiler = SpiceCandidateCompiler(self.config, self.legalizer)
        self.simulator = AnalogGymTemplateSimulator(self.config)

    def run(
        self,
        *,
        variables: list[str] | None = None,
        fraction: float = 0.1,
        base_candidate: str | None = None,
    ) -> dict[str, Any]:
        fraction = max(0.001, min(0.5, float(fraction)))
        base_values = self._base_values(base_candidate)
        selected = self._selected_variables(variables)
        baseline = self._evaluate("baseline", base_values)
        rows: list[dict[str, Any]] = []
        for index, variable in enumerate(selected, start=1):
            low_value, high_value = self._perturbation(variable, base_values[variable.name], fraction)
            if low_value == high_value:
                continue
            low_values = dict(base_values)
            high_values = dict(base_values)
            low_values[variable.name] = low_value
            high_values[variable.name] = high_value
            low = self._evaluate(f"s{index:02d}_{variable.name}_low", low_values)
            high = self._evaluate(f"s{index:02d}_{variable.name}_high", high_values)
            rows.append(self._sensitivity_row(variable, base_values, baseline, low, high))

        report = {
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "measurement_contract": self.simulator.measurement_contract,
            "fraction": fraction,
            "base_candidate": base_candidate,
            "baseline": baseline,
            "measurement_checks": self._measurement_checks(baseline),
            "sensitivities": rows,
            "output_dir": str(self.output_dir),
        }
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "sensitivity_report.json"
        markdown_path = self.output_dir / "sensitivity_report.md"
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(self._render_markdown(report), encoding="utf-8")
        report["report_json"] = str(json_path)
        report["report_markdown"] = str(markdown_path)
        return report

    def _base_values(self, base_candidate: str | None) -> dict[str, float | int]:
        if not base_candidate:
            return self.legalizer.initial_values()
        state_path = self.source_config.run_dir / base_candidate / "state.json"
        if not state_path.is_file():
            raise FileNotFoundError(f"candidate state not found: {state_path}")
        payload = json.loads(state_path.read_text(encoding="utf-8"))
        values = payload.get("values") if isinstance(payload, dict) else None
        if not isinstance(values, dict):
            raise ValueError(f"candidate state has no sizing values: {state_path}")
        return self.legalizer.legalize_values(values)

    def _selected_variables(self, requested: list[str] | None) -> list[SizingVariable]:
        audit = self.config.data.get("simulation", {}).get("measurement_audit", {})
        configured = audit.get("variables", []) if isinstance(audit, dict) else []
        names = requested or [str(value) for value in configured]
        if not names:
            names = [variable.name for variable in self.legalizer.variables]
        unknown = [name for name in names if name not in self.legalizer.by_name]
        if unknown:
            raise ValueError(f"unknown sensitivity variables: {', '.join(unknown)}")
        return [self.legalizer.by_name[name] for name in names]

    def _evaluate(self, candidate_id: str, values: dict[str, float | int]) -> dict[str, Any]:
        legal = self.legalizer.legalize_values(values)
        compiled = self.compiler.compile(
            candidate_id,
            legal,
            self.legalizer.values_to_normalized(legal),
            run_dir=self.output_dir,
        )
        packet = self.simulator.evaluate_pre_layout(compiled, skip_sim=False)
        return {
            "candidate_id": candidate_id,
            "status": packet.status,
            "values": legal,
            "metrics": packet.metrics,
            "artifacts": packet.artifacts,
            "messages": packet.messages,
        }

    def _perturbation(
        self,
        variable: SizingVariable,
        base_value: float | int,
        fraction: float,
    ) -> tuple[float | int, float | int]:
        minimum_delta = variable.step or (variable.maximum - variable.minimum) * 0.01
        delta = max(abs(float(base_value)) * fraction, minimum_delta)
        low = self.legalizer.legalize_values({variable.name: float(base_value) - delta})[variable.name]
        high = self.legalizer.legalize_values({variable.name: float(base_value) + delta})[variable.name]
        return low, high

    def _sensitivity_row(
        self,
        variable: SizingVariable,
        base_values: dict[str, float | int],
        baseline: dict[str, Any],
        low: dict[str, Any],
        high: dict[str, Any],
    ) -> dict[str, Any]:
        low_value = float(low["values"][variable.name])
        high_value = float(high["values"][variable.name])
        base_value = float(base_values[variable.name])
        metric_rows: dict[str, Any] = {}
        keys = sorted(
            set(self.config.performance)
            & set(baseline["metrics"])
            & set(low["metrics"])
            & set(high["metrics"])
        )
        for metric in keys:
            base_metric = baseline["metrics"].get(metric)
            low_metric = low["metrics"].get(metric)
            high_metric = high["metrics"].get(metric)
            if not all(isinstance(value, (int, float)) for value in (base_metric, low_metric, high_metric)):
                continue
            slope = (float(high_metric) - float(low_metric)) / max(high_value - low_value, 1.0e-30)
            elasticity = None
            if abs(float(base_metric)) > 1.0e-30:
                elasticity = slope * base_value / float(base_metric)
            spec = self.config.performance.get(metric, {})
            objective = str(spec.get("objective", "max")) if isinstance(spec, dict) else None
            increase_effect = None
            if objective in {"min", "max"}:
                improves = slope < 0 if objective == "min" else slope > 0
                increase_effect = "improves" if improves else "worsens" if slope != 0 else "neutral"
            metric_rows[metric] = {
                "baseline": float(base_metric),
                "low": float(low_metric),
                "high": float(high_metric),
                "slope_per_variable_unit": slope,
                "elasticity": elasticity,
                "objective": objective,
                "increase_effect": increase_effect,
            }
        return {
            "variable": variable.name,
            "unit": variable.unit,
            "baseline_value": base_value,
            "low_value": low_value,
            "high_value": high_value,
            "low_status": low["status"],
            "high_status": high["status"],
            "metrics": metric_rows,
        }

    def _measurement_checks(self, baseline: dict[str, Any]) -> dict[str, Any]:
        metrics = baseline.get("metrics", {})
        artifacts = baseline.get("artifacts", {})
        output = metrics.get("op_output_dc_v")
        bias_voltage = metrics.get("op_bias_voltage_v")
        low_headroom = metrics.get("op_output_headroom_low_v")
        high_headroom = metrics.get("op_output_headroom_high_v")
        vdd = _as_float(artifacts.get("measurement_vdd_v"))
        audit = self.config.data.get("simulation", {}).get("measurement_audit", {})
        minimum_headroom = float(audit.get("min_output_headroom_v", 0.05)) if isinstance(audit, dict) else 0.05
        bias_inside_rails = (
            isinstance(bias_voltage, (int, float))
            and isinstance(vdd, float)
            and 0.0 < float(bias_voltage) < vdd
        )
        output_inside_rails = (
            isinstance(output, (int, float))
            and isinstance(vdd, float)
            and 0.0 < float(output) < vdd
        )
        output_headroom_healthy = all(
            isinstance(value, (int, float)) and float(value) >= minimum_headroom
            for value in (low_headroom, high_headroom)
        )
        return {
            "simulation_passed": baseline.get("status") == "pass",
            "measurement_contract_current": artifacts.get("measurement_contract")
            == self.simulator.measurement_contract,
            "bias_direction": artifacts.get("measurement_bias_direction"),
            "bias_current_matches_source": metrics.get("op_bias_current_error_fraction", 1.0) <= 1.0e-6,
            "power_is_self_consistent": metrics.get("op_power_consistency_error_fraction", 1.0) <= 1.0e-6,
            "bias_node_inside_supply_rails": bias_inside_rails,
            "output_inside_supply_rails": output_inside_rails,
            "output_headroom_healthy": output_headroom_healthy,
            "minimum_output_headroom_v": minimum_headroom,
            "operating_point_valid": bias_inside_rails and output_inside_rails and output_headroom_healthy,
            "device_operating_point_metric_count": sum(
                1 for key in metrics if key.startswith("op_x")
            ),
        }

    def _render_markdown(self, report: dict[str, Any]) -> str:
        baseline = report["baseline"]
        lines = [
            "# Measurement Sensitivity Audit",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Measurement contract: `{report['measurement_contract']}`",
            f"- Baseline status: `{baseline['status']}`",
            "",
            "## Measurement Checks",
            "",
            "| Check | Value |",
            "| --- | --- |",
        ]
        for key, value in report["measurement_checks"].items():
            lines.append(f"| {key} | {value} |")
        lines.extend(
            [
                "",
                "## Baseline Metrics",
                "",
                "| Metric | Value |",
                "| --- | ---: |",
            ]
        )
        for metric, value in sorted(baseline["metrics"].items()):
            if isinstance(value, (int, float)):
                lines.append(f"| {metric} | {value:.8g} |")
        lines.extend(
            [
                "",
                "## Key Sensitivities",
                "",
                "| Variable | Low | Base | High | Gain elasticity | GBW elasticity | Area elasticity |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in report["sensitivities"]:
            metrics = row["metrics"]
            cells = []
            for metric in ("dcgain", "GBW", "Active_Area"):
                value = metrics.get(metric, {}).get("elasticity")
                cells.append("" if value is None else f"{value:.5g}")
            lines.append(
                f"| {row['variable']} | {row['low_value']:.8g} | {row['baseline_value']:.8g} | "
                f"{row['high_value']:.8g} | {' | '.join(cells)} |"
            )
        return "\n".join(lines) + "\n"


class OperatingPointSweep(SensitivityAudit):
    """Scan common-mode voltage and bias current for a valid DC operating region."""

    def run(
        self,
        *,
        vcm_values: list[float] | None = None,
        bias_values_ua: list[float] | None = None,
        base_candidate: str | None = None,
    ) -> dict[str, Any]:
        audit = self.config.data.get("simulation", {}).get("measurement_audit", {})
        configured_vcm = audit.get("vcm_values_v", []) if isinstance(audit, dict) else []
        configured_bias = audit.get("bias_values_uA", []) if isinstance(audit, dict) else []
        vcms = [float(value) for value in (vcm_values or configured_vcm or [0.3, 0.6, 0.9, 1.2, 1.5])]
        biases = [float(value) for value in (bias_values_ua or configured_bias or [0.05, 0.1, 0.2, 0.5, 1.0])]
        base_values = self._base_values(base_candidate)
        bias_config = self.config.data.get("simulation", {}).get("bias", {})
        bias_variable = str(bias_config.get("variable", "ibias_current_uA"))
        if bias_variable not in self.legalizer.by_name:
            raise ValueError(f"bias variable is not a sizing variable: {bias_variable}")

        points: list[dict[str, Any]] = []
        for vcm in vcms:
            for bias in biases:
                values = dict(base_values)
                values[bias_variable] = bias
                legal = self.legalizer.legalize_values(values)
                candidate_id = f"op_vcm_{_id_number(vcm)}_bias_{_id_number(float(legal[bias_variable]))}"
                compiled = self.compiler.compile(
                    candidate_id,
                    legal,
                    self.legalizer.values_to_normalized(legal),
                    run_dir=self.output_dir / "operating_point_sweep",
                )
                packet = self.simulator.evaluate_pre_layout_at(compiled, vcm=vcm, skip_sim=False)
                points.append(
                    {
                        "candidate_id": candidate_id,
                        "vcm_v": vcm,
                        "bias_current_uA": legal[bias_variable],
                        "status": packet.status,
                        "metrics": packet.metrics,
                        "diagnostics": self._point_diagnostics(packet.metrics),
                        "artifacts": packet.artifacts,
                        "messages": packet.messages,
                    }
                )

        ranked = sorted(
            points,
            key=lambda point: (
                bool(point["diagnostics"].get("operating_point_valid")),
                float(point["metrics"].get("op_output_headroom_min_v", -1.0e9)),
                float(point["metrics"].get("dcgain", -1.0e9)),
            ),
            reverse=True,
        )
        report = {
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "measurement_contract": self.simulator.measurement_contract,
            "base_candidate": base_candidate,
            "vcm_values_v": vcms,
            "bias_values_uA": biases,
            "point_count": len(points),
            "valid_point_count": sum(
                1 for point in points if point["diagnostics"].get("operating_point_valid")
            ),
            "best_point": ranked[0] if ranked else None,
            "points": points,
        }
        output_dir = self.output_dir / "operating_point_sweep"
        output_dir.mkdir(parents=True, exist_ok=True)
        json_path = output_dir / "op_sweep_report.json"
        markdown_path = output_dir / "op_sweep_report.md"
        json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        markdown_path.write_text(self._render_op_markdown(report), encoding="utf-8")
        return {
            "design_id": report["design_id"],
            "measurement_contract": report["measurement_contract"],
            "point_count": report["point_count"],
            "valid_point_count": report["valid_point_count"],
            "best_point": report["best_point"],
            "report_json": str(json_path),
            "report_markdown": str(markdown_path),
        }

    def _point_diagnostics(self, metrics: dict[str, Any]) -> dict[str, Any]:
        audit = self.config.data.get("simulation", {}).get("measurement_audit", {})
        minimum_headroom = float(audit.get("min_output_headroom_v", 0.05)) if isinstance(audit, dict) else 0.05
        output_pair = audit.get("output_stage_instances", ["xm4", "xm5"]) if isinstance(audit, dict) else ["xm4", "xm5"]
        input_pair = audit.get("input_pair_instances", ["xm0", "xm2"]) if isinstance(audit, dict) else ["xm0", "xm2"]
        tail_instance = str(audit.get("tail_instance", "xm6")) if isinstance(audit, dict) else "xm6"
        pull_down = _metric_abs(metrics, f"op_{output_pair[0]}_id_a") if len(output_pair) > 0 else None
        pull_up = _metric_abs(metrics, f"op_{output_pair[1]}_id_a") if len(output_pair) > 1 else None
        input_currents = [_metric_abs(metrics, f"op_{instance}_id_a") for instance in input_pair]
        tail_current = _metric_abs(metrics, f"op_{tail_instance}_id_a")
        input_sum = sum(value for value in input_currents if value is not None)
        output_mismatch = _relative_mismatch(pull_down, pull_up)
        input_mismatch = _relative_mismatch(input_sum, tail_current)
        output_headroom = metrics.get("op_output_headroom_min_v")
        bias_headroom = metrics.get("op_bias_headroom_min_v")
        return {
            "minimum_output_headroom_v": minimum_headroom,
            "output_stage_pull_down_current_a": pull_down,
            "output_stage_pull_up_current_a": pull_up,
            "output_stage_current_mismatch_fraction": output_mismatch,
            "input_pair_current_sum_a": input_sum,
            "tail_current_a": tail_current,
            "input_stage_kcl_mismatch_fraction": input_mismatch,
            "operating_point_valid": (
                isinstance(output_headroom, (int, float))
                and float(output_headroom) >= minimum_headroom
                and isinstance(bias_headroom, (int, float))
                and float(bias_headroom) > 0.0
            ),
        }

    def _render_op_markdown(self, report: dict[str, Any]) -> str:
        lines = [
            "# VCM and Bias Operating-Point Sweep",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Measurement contract: `{report['measurement_contract']}`",
            f"- Points: {report['point_count']}",
            f"- Valid points: {report['valid_point_count']}",
            "",
            "| VCM (V) | Bias (uA) | Valid | Vout (V) | Headroom (V) | Gain (dB) | GBW (Hz) | Output mismatch | Input KCL mismatch |",
            "| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for point in sorted(report["points"], key=lambda item: (item["vcm_v"], item["bias_current_uA"])):
            metrics = point["metrics"]
            diagnostics = point["diagnostics"]
            lines.append(
                f"| {point['vcm_v']:.6g} | {point['bias_current_uA']:.6g} | "
                f"{diagnostics['operating_point_valid']} | {_fmt(metrics.get('op_output_dc_v'))} | "
                f"{_fmt(metrics.get('op_output_headroom_min_v'))} | {_fmt(metrics.get('dcgain'))} | "
                f"{_fmt(metrics.get('GBW'))} | {_fmt(diagnostics.get('output_stage_current_mismatch_fraction'))} | "
                f"{_fmt(diagnostics.get('input_stage_kcl_mismatch_fraction'))} |"
            )
        return "\n".join(lines) + "\n"


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _metric_abs(metrics: dict[str, Any], key: str) -> float | None:
    value = metrics.get(key)
    return abs(float(value)) if isinstance(value, (int, float)) else None


def _relative_mismatch(left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    return abs(left - right) / max(abs(left), abs(right), 1.0e-30)


def _id_number(value: float) -> str:
    return f"{value:.6g}".replace("-", "m").replace(".", "p")


def _fmt(value: Any) -> str:
    return "" if not isinstance(value, (int, float)) else f"{float(value):.8g}"
