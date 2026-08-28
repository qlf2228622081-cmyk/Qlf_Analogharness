"""Route evidence failures to the subsystem that can actually repair them."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .models import EvidencePacket
from .performance import pre_post_metric_deltas


class FeedbackRouter:
    def __init__(self, config: HarnessConfig):
        self.config = config

    def build_requests(
        self,
        evidence: list[EvidencePacket],
        reward: float,
        performance_evaluation: dict[str, Any],
        closure_level: str,
    ) -> list[dict[str, Any]]:
        requests: list[dict[str, Any]] = []
        layout = next((packet for packet in evidence if packet.stage == "layout_verification"), None)
        passive = next((packet for packet in evidence if packet.stage == "passive_aware_lvs"), None)
        geometry_mismatch = next(
            (
                packet
                for packet in evidence
                if packet.stage == "post_sim"
                and packet.physical_feedback.get("postlayout_mos_geometry_status") == "mismatch"
            ),
            None,
        )

        if geometry_mismatch is not None:
            mismatch_count = geometry_mismatch.physical_feedback.get("postlayout_mos_geometry_mismatch_count")
            requests.append(
                self._request(
                    "layout_adapter",
                    "repair_mos_gencell_multiplicity",
                    [f"postlayout_mos_geometry_mismatch_count:{mismatch_count}"],
                    closure_level,
                )
            )

        model_failure = next(
            (
                packet
                for packet in evidence
                if packet.stage in {"pre_sim", "post_sim", "pvt_sim"}
                and packet.status in {"fail", "proxy_fallback"}
                and packet.physical_feedback.get("ngspice_failure_category") == "sky130_model_bin_mismatch"
            ),
            None,
        )
        if model_failure is not None:
            requests.append(
                self._request(
                    "sizing_optimizer",
                    "propose_model_safe_sizing",
                    [f"{model_failure.stage}:sky130_model_bin_mismatch"],
                    closure_level,
                )
            )

        if layout is not None and bool(layout.physical_feedback.get("runtime_failure")):
            failed_stage = layout.physical_feedback.get("failed_stage")
            message = layout.physical_feedback.get("message")
            requests.append(
                self._request(
                    "eda_runtime",
                    "fix_eda_environment",
                    [": ".join(str(item) for item in (failed_stage, message) if item) or "layout_runtime_failure"],
                    closure_level,
                )
            )
        elif layout is not None:
            drc_count = layout.metrics.get("drc_count")
            raw_lvs_match = layout.metrics.get("lvs_match")
            lvs_match = str(raw_lvs_match).lower() if raw_lvs_match not in {None, ""} else ""
            failed_stage = str(layout.physical_feedback.get("failed_stage") or "")
            if isinstance(drc_count, int) and drc_count > 0:
                request = self._request(
                    "layout_optimizer",
                    "repair_drc",
                    [f"magic_drc_count:{drc_count}"],
                    closure_level,
                )
                request["artifacts"] = dict(layout.artifacts)
                requests.append(request)
            if (lvs_match and lvs_match != "yes") or failed_stage == "connectivity_lvs":
                request = self._request(
                    "connectivity_adapter",
                    "diagnose_lvs_mismatch",
                    [f"connectivity_lvs_match:{lvs_match or 'pipeline_fail'}"],
                    closure_level,
                )
                request["artifacts"] = dict(layout.artifacts)
                requests.append(request)
            if failed_stage == "magic_extract":
                request = self._request(
                    "extraction_adapter",
                    "repair_extraction",
                    ["layout_verification:magic_extract"],
                    closure_level,
                )
                request["artifacts"] = dict(layout.artifacts)
                requests.append(request)
            if layout.status in {"fail", "unknown"} and not any(
                item["owner"]
                in {"eda_runtime", "layout_optimizer", "connectivity_adapter", "extraction_adapter"}
                for item in requests
            ):
                requests.append(
                    self._request(
                        "layout_optimizer",
                        "diagnose_layout_failure",
                        [f"layout_verification:{layout.status}"],
                        closure_level,
                    )
                )

        sim_failures = [
            packet
            for packet in evidence
            if packet.stage in {"pre_sim", "post_sim", "pvt_sim"} and packet.status == "fail"
        ]
        if sim_failures and model_failure is None:
            failures_by_owner: dict[str, list[EvidencePacket]] = {}
            for packet in sim_failures:
                owner = str(packet.physical_feedback.get("ngspice_failure_owner") or "sizing_optimizer")
                failures_by_owner.setdefault(owner, []).append(packet)
            actions = {
                "eda_runtime": "fix_simulation_environment",
                "testbench_adapter": "repair_measurement_testbench",
                "sizing_optimizer": "repair_simulation_failure",
            }
            for owner, packets in failures_by_owner.items():
                requests.append(
                    self._request(
                        owner,
                        actions.get(owner, "diagnose_simulation_failure"),
                        [
                            f"{packet.stage}:{packet.physical_feedback.get('ngspice_failure_category') or packet.status}"
                            for packet in packets
                        ],
                        closure_level,
                    )
                )

        violations = list(performance_evaluation.get("violations") or [])
        if performance_evaluation.get("feasible") is False and violations:
            stage = str(performance_evaluation.get("evaluated_stage") or "simulation")
            reachability = self._load_reachability_report()
            reachability_request = self.reachability_request(reachability, closure_level)
            objective = str(reachability.get("objective_metric", "")) if reachability else ""
            objective_violated = any(str(item.get("metric")) == objective for item in violations)
            if reachability_request is not None and objective_violated:
                reachability_request["evaluated_stage"] = stage
                reachability_request["violations"] = violations
                requests.append(reachability_request)
            else:
                action = "repair_post_layout_performance" if stage in {"post_sim", "pvt_sim"} else "repair_performance"
                request = self._request(
                    "sizing_optimizer",
                    action,
                    [_violation_reason(item) for item in violations],
                    closure_level,
                )
                request["evaluated_stage"] = stage
                request["violations"] = violations
                request["metric_deltas"] = pre_post_metric_deltas(self.config.performance, evidence)
                requests.append(request)

        if passive is not None and passive.status not in {"pass", "skipped"}:
            passive_config = dict(self.config.data.get("verification", {}).get("passive_aware", {}))
            blocking = bool(passive_config.get("blocking", False))
            request = self._request(
                "passive_adapter",
                "repair_passive_implementation",
                [
                    str(
                        passive.physical_feedback.get("passive_aware_reason")
                        or f"passive_aware_lvs:{passive.status}"
                    )
                ],
                closure_level,
                blocking=blocking,
            )
            request["artifacts"] = dict(passive.artifacts)
            request["passive_metrics"] = dict(passive.metrics)
            requests.append(request)

        repair_threshold = float(self.config.data.get("policy", {}).get("sizing_repair_reward_threshold", -0.05))
        if reward < repair_threshold and not any(item.get("blocking", True) for item in requests):
            requests.append(
                self._request(
                    "sizing_optimizer",
                    "propose_repaired_sizing",
                    [f"reward {reward:.6g} below threshold {repair_threshold:.6g}"],
                    closure_level,
                )
            )
        return requests

    @staticmethod
    def primary_request(requests: list[dict[str, Any]]) -> dict[str, Any] | None:
        return next((request for request in requests if request.get("blocking", True)), None)

    def reachability_request(
        self,
        report: dict[str, Any] | None,
        closure_level: str,
    ) -> dict[str, Any] | None:
        if not isinstance(report, dict) or report.get("recommendation") != "redesign_compensation_or_topology":
            return None
        best = report.get("best_feasible_point") or {}
        metrics = best.get("metrics") or {}
        objective = str(report.get("objective_metric", "performance"))
        achieved = metrics.get(objective)
        target = report.get("objective_target")
        request = self._request(
            "circuit_designer",
            "redesign_compensation_or_topology",
            [
                f"sampled_sizing_envelope:{objective}={achieved}<{target}",
                str(report.get("bound_scope", "sampled_envelope")),
            ],
            closure_level,
        )
        request["objective_metric"] = objective
        request["objective_target"] = target
        request["best_feasible_candidate"] = best.get("candidate_id")
        request["best_feasible_metrics"] = metrics
        request["best_feasible_values"] = best.get("values")
        request["best_to_target_ratio"] = report.get("best_to_target_ratio")
        request["allowed_changes"] = [
            "compensation_capacitance_range",
            "compensation_network",
            "output_stage_device_ratio",
            "amplifier_topology",
        ]
        return request

    def _load_reachability_report(self) -> dict[str, Any] | None:
        run_dir = getattr(self.config, "run_dir", None)
        if not isinstance(run_dir, Path):
            return None
        path = run_dir / "measurement_audit" / "reachability" / "reachability_report.json"
        if not path.is_file():
            return None
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        expected_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        if expected_contract and report.get("measurement_contract") != expected_contract:
            return None
        objective = str(report.get("objective_metric", ""))
        spec = self.config.performance.get(objective, {})
        if not isinstance(spec, dict) or report.get("objective_target") != spec.get("target"):
            return None
        return report

    def _request(
        self,
        owner: str,
        action: str,
        reasons: list[str],
        closure_level: str,
        blocking: bool = True,
    ) -> dict[str, Any]:
        return {
            "owner": owner,
            "action": action,
            "blocking": blocking,
            "reasons": reasons,
            "latest_closure_level": closure_level,
            "verification_scope": self.config.verification_scope,
        }


def _violation_reason(violation: dict[str, Any]) -> str:
    metric = violation.get("metric")
    measured = violation.get("measured")
    target = violation.get("target")
    objective = violation.get("objective")
    if measured is None:
        return f"{metric}:metric_missing"
    operator = "<" if objective == "max" else ">"
    return f"{metric}:{measured:.6g}{operator}{target:.6g}"
