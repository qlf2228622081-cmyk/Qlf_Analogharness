"""Reference-contract and transferred-target audit for analog designs."""

from __future__ import annotations

import copy
import json
from typing import Any

from .config import HarnessConfig
from .legalizer import SizingLegalizer
from .sim import AnalogGymTemplateSimulator
from .spice import SpiceCandidateCompiler


class ReferenceAudit:
    """Compare one sizing point across documented measurement conditions."""

    def __init__(self, config: HarnessConfig):
        self.source_config = config
        self.output_dir = config.run_dir / "measurement_audit" / "reference_comparison"
        self.legalizer = SizingLegalizer(config.variables)

    def run(self, *, base_candidate: str | None = None) -> dict[str, Any]:
        audit = self.source_config.data.get("reference_audit", {})
        conditions = audit.get("conditions", []) if isinstance(audit, dict) else []
        if not conditions:
            raise ValueError("reference_audit.conditions must contain at least one condition")

        values = self._base_values(base_candidate)
        points = [self._evaluate_condition(condition, values) for condition in conditions]
        report = {
            "design_id": self.source_config.design_id,
            "top_cell": self.source_config.top_cell,
            "base_candidate": base_candidate,
            "reference": copy.deepcopy(audit.get("original_reference", {})),
            "transferred_target": copy.deepcopy(audit.get("transferred_target", {})),
            "comparison_verdict": self._comparison_verdict(audit),
            "sky130_condition_matrix": points,
            "output_dir": str(self.output_dir),
        }
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "reference_comparison.json"
        markdown_path = self.output_dir / "reference_comparison.md"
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

    def _evaluate_condition(
        self,
        condition: dict[str, Any],
        base_values: dict[str, float | int],
    ) -> dict[str, Any]:
        name = str(condition["name"])
        vcm = float(condition["vcm_v"])
        load_cap_f = float(condition["load_cap_f"])
        bias_current_ua = float(condition["bias_current_uA"])
        data = copy.deepcopy(self.source_config.data)
        data.setdefault("paths", {})["runs_dir"] = str(self.output_dir / "runs")
        simulation = data.setdefault("simulation", {})
        simulation["vcm"] = vcm
        simulation["load_cap_f"] = load_cap_f
        simulation["measurement_contract"] = (
            f"{simulation.get('measurement_contract', 'reference')}_audit_{name}"
        )
        simulation.setdefault("measurement_audit", {})["capture_device_operating_points"] = True
        config = HarnessConfig(path=self.source_config.path, data=data, repo_root=self.source_config.repo_root)
        legalizer = SizingLegalizer(config.variables)
        values = dict(base_values)
        bias_variable = str(simulation.get("bias", {}).get("variable", "ibias_current_uA"))
        if bias_variable in legalizer.by_name:
            values[bias_variable] = bias_current_ua
        values = legalizer.legalize_values(values)
        candidate_id = f"reference_{name}"
        compiled = SpiceCandidateCompiler(config, legalizer).compile(
            candidate_id,
            values,
            legalizer.values_to_normalized(values),
            run_dir=self.output_dir / "runs",
        )
        packet = AnalogGymTemplateSimulator(config).evaluate_pre_layout(compiled, skip_sim=False)
        return {
            "name": name,
            "description": str(condition.get("description", "")),
            "vcm_v": vcm,
            "load_cap_f": load_cap_f,
            "bias_current_uA": bias_current_ua,
            "status": packet.status,
            "operating_point_valid": self._operating_point_valid(packet.metrics, condition),
            "metrics": packet.metrics,
            "artifacts": packet.artifacts,
            "messages": packet.messages,
        }

    @staticmethod
    def _operating_point_valid(metrics: dict[str, Any], condition: dict[str, Any]) -> bool:
        minimum = float(condition.get("min_output_headroom_v", 0.05))
        output = metrics.get("op_output_dc_v")
        low = metrics.get("op_output_headroom_low_v")
        high = metrics.get("op_output_headroom_high_v")
        return (
            isinstance(output, (int, float))
            and isinstance(low, (int, float))
            and isinstance(high, (int, float))
            and float(low) >= minimum
            and float(high) >= minimum
        )

    @staticmethod
    def _comparison_verdict(audit: dict[str, Any]) -> dict[str, Any]:
        reference = audit.get("original_reference", {})
        target = audit.get("transferred_target", {})
        same_topology = bool(target.get("same_topology", False))
        model_available = bool(reference.get("model_library_available", False))
        return {
            "original_model_reproducible": model_available,
            "transferred_target_is_same_circuit": same_topology,
            "target_can_be_claimed_as_original_smc_spec": model_available and same_topology,
            "classification": (
                "same-circuit reference"
                if model_available and same_topology
                else "exploratory cross-circuit target"
            ),
        }

    @staticmethod
    def _render_markdown(report: dict[str, Any]) -> str:
        reference = report["reference"]
        target = report["transferred_target"]
        verdict = report["comparison_verdict"]
        lines = [
            "# SMC Reference Comparison",
            "",
            f"- Design: `{report['design_id']}`",
            f"- Base candidate: `{report['base_candidate'] or 'initial sizing'}`",
            f"- Original process: `{reference.get('process', 'unknown')}`",
            f"- Original model library available: `{reference.get('model_library_available', False)}`",
            f"- Transferred target source: `{target.get('source_design', 'unknown')}`",
            f"- Classification: **{verdict['classification']}**",
            "",
            "The original foundry model is unavailable in the public source snapshot, so this audit does not "
            "claim a reproduced TSMC180 result. The table isolates test-condition effects on the current "
            "Sky130 projection at one fixed sizing point.",
            "",
            "## Sky130 Condition Matrix",
            "",
            "| Condition | VCM (V) | External load (pF) | Bias (uA) | OP valid | Gain (dB) | GBW (Hz) | PM (deg) | Output (V) |",
            "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
        ]
        for point in report["sky130_condition_matrix"]:
            metrics = point["metrics"]
            lines.append(
                f"| {point['name']} | {point['vcm_v']:.6g} | {point['load_cap_f'] * 1e12:.6g} | "
                f"{point['bias_current_uA']:.6g} | {point['operating_point_valid']} | "
                f"{_metric(metrics, 'dcgain')} | {_metric(metrics, 'GBW')} | "
                f"{_metric(metrics, 'phase_margin')} | {_metric(metrics, 'op_output_dc_v')} |"
            )
        lines.extend(
            [
                "",
                "## Target Provenance",
                "",
                f"- Target GBW: `{target.get('GBW_hz', 'unknown')}`",
                f"- Target gain: `{target.get('dcgain_db', 'unknown')}` dB",
                f"- Same topology: `{target.get('same_topology', False)}`",
                f"- Source process: `{target.get('process', 'unknown')}`",
                f"- Source external load: `{target.get('load_cap_f', 'unknown')}` F",
                f"- Gain provenance: `{target.get('dcgain_provenance', 'unknown')}`",
                f"- GBW provenance: `{target.get('GBW_provenance', 'unknown')}`",
                "- Conclusion: the transferred target is useful as an optimization challenge, but is not evidence of the original SMC requirement.",
            ]
        )
        return "\n".join(lines) + "\n"


def _metric(metrics: dict[str, Any], name: str) -> str:
    value = metrics.get(name)
    return f"{float(value):.8g}" if isinstance(value, (int, float)) else "n/a"
