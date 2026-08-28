"""Performance-contract evaluation for measured harness evidence."""

from __future__ import annotations

import math
import json
from pathlib import Path
from typing import Any

from .models import EvidencePacket


PERFORMANCE_STAGE_PRIORITY = ("pvt_sim", "post_sim", "pre_pvt_sim", "pre_sim")


def evaluate_performance_reward(
    performance_contract: dict[str, Any],
    evidence: list[EvidencePacket],
) -> dict[str, Any]:
    """Return a strict, traceable reward from the same packet used for acceptance.

    Required missing metrics are explicit penalties.  Passing margins are
    recorded, but they cannot offset any hard violation.  PVT packets already
    contain objective-aware worst-case aggregate values; when corner evidence
    is available, the exact corner owning each metric is recorded as well.
    """

    evaluation = evaluate_performance_contract(performance_contract, evidence)
    packet = _selected_packet(evidence)
    if not performance_contract:
        return {
            "scalar": -1.0,
            "evaluated_stage": evaluation.get("evaluated_stage"),
            "measurement_contract": evaluation.get("measurement_contract"),
            "feasible": None,
            "observation_only": True,
            "components": [],
            "physical_bonus": 0.0,
            "reason": "performance_contract_unavailable",
        }

    metrics = {} if packet is None else dict(packet.metrics)
    corners = _corner_metric_records(packet)
    components: list[dict[str, Any]] = []
    hard_failure = packet is None or packet.status != "pass"
    negative_total = 0.0
    positive_total = 0.0
    scored_count = 0
    for metric, raw_spec in performance_contract.items():
        if not isinstance(raw_spec, dict):
            continue
        target = raw_spec.get("target")
        if not isinstance(target, (int, float)) or not math.isfinite(float(target)):
            continue
        scored_count += 1
        target_value = float(target)
        objective = str(raw_spec.get("objective", "max")).lower()
        required = bool(raw_spec.get("required", True))
        hard = bool(raw_spec.get("hard", True))
        measured = metrics.get(metric)
        component: dict[str, Any] = {
            "metric": metric,
            "target": target_value,
            "objective": objective,
            "required": required,
            "hard": hard,
            "evaluated_stage": None if packet is None else packet.stage,
        }
        if not isinstance(measured, (int, float)) or not math.isfinite(float(measured)):
            penalty = -1.0 if required else 0.0
            component.update({
                "measured": None,
                "satisfied": False if required else None,
                "normalized_margin": None,
                "reward_component": penalty,
                "reason": "metric_missing" if packet is not None else "simulation_evidence_missing",
                "worst_corner": None,
            })
            if required:
                negative_total += penalty
                hard_failure = hard_failure or hard
            components.append(component)
            continue

        value = float(measured)
        denom = max(abs(target_value), 1.0e-12)
        margin = (target_value - value) / denom if objective == "min" else (value - target_value) / denom
        satisfied = margin >= 0.0
        reward_component = max(-2.0, min(0.25, margin))
        if reward_component < 0.0:
            negative_total += reward_component
        else:
            positive_total += reward_component
        if hard and not satisfied:
            hard_failure = True
        component.update({
            "measured": value,
            "satisfied": satisfied,
            "normalized_margin": margin,
            "reward_component": reward_component,
            "reason": "target_met" if satisfied else "target_not_met",
            "worst_corner": _worst_corner(metric, objective, corners),
        })
        components.append(component)

    divisor = max(1, scored_count)
    physical_bonus = _physical_bonus(evidence) if not hard_failure else 0.0
    if hard_failure:
        scalar = min(-1.0e-9, negative_total / divisor)
    else:
        scalar = (positive_total + negative_total) / divisor + physical_bonus
    return {
        "scalar": float(scalar),
        "evaluated_stage": evaluation.get("evaluated_stage"),
        "evidence_status": evaluation.get("evidence_status"),
        "measurement_contract": evaluation.get("measurement_contract"),
        "feasible": evaluation.get("feasible"),
        "observation_only": False,
        "hard_failure": hard_failure,
        "components": components,
        "physical_bonus": physical_bonus,
        "pvt_corner_statuses": None if packet is None else packet.physical_feedback.get("pvt_corner_statuses"),
        "pvt_source": None if packet is None or packet.stage not in {"pre_pvt_sim", "pvt_sim"} else "objective_aware_worst_corner",
    }


def evaluate_learning_reward(
    performance_contract: dict[str, Any],
    evidence: list[EvidencePacket],
    *,
    mode: str = "log_scaled_normalized_deficit",
) -> dict[str, Any]:
    """Score search progress without changing hard-contract acceptance.

    Every passing hard metric contributes zero, so surplus margin can never
    cancel a violation.  The returned acceptance field is always produced by
    :func:`evaluate_performance_contract` and is independent of shaping mode.
    """

    supported = {
        "strict_capped", "uncapped_normalized_deficit",
        "log_scaled_normalized_deficit", "worst_violation_aware",
    }
    if mode not in supported:
        raise ValueError(f"unsupported learning reward mode: {mode}")
    if mode == "strict_capped":
        result = evaluate_performance_reward(performance_contract, evidence)
        return {**result, "mode": mode, "acceptance": evaluate_performance_contract(performance_contract, evidence)}

    acceptance = evaluate_performance_contract(performance_contract, evidence)
    packet = _selected_packet(evidence)
    metrics = {} if packet is None else dict(packet.metrics)
    corners = _corner_metric_records(packet)
    failure_category = _simulation_failure_category(packet or _highest_simulation_packet(evidence))
    components: list[dict[str, Any]] = []
    deficits: list[float] = []
    hard_violation_count = 0
    for metric, raw_spec in performance_contract.items():
        if not isinstance(raw_spec, dict) or not isinstance(raw_spec.get("target"), (int, float)):
            continue
        target = float(raw_spec["target"])
        objective = str(raw_spec.get("objective", "max")).lower()
        hard = bool(raw_spec.get("hard", True))
        required = bool(raw_spec.get("required", True))
        measured = metrics.get(metric)
        if isinstance(measured, (int, float)) and math.isfinite(float(measured)):
            value = float(measured)
            raw_deficit = value - target if objective == "min" else target - value
            deficit = max(0.0, raw_deficit / max(abs(target), 1.0e-12))
            reason = "target_met" if deficit == 0.0 else "target_not_met"
        elif required:
            value = None
            deficit = _missing_metric_penalty(failure_category)
            reason = failure_category
        else:
            value = None
            deficit = 0.0
            reason = "optional_metric_missing"
        if hard and deficit > 0.0:
            hard_violation_count += 1
        if hard:
            deficits.append(deficit)
        components.append({
            "metric": metric,
            "target": target,
            "objective": objective,
            "required": required,
            "hard": hard,
            "measured": value,
            "satisfied": deficit == 0.0 if required else None,
            "normalized_deficit": deficit,
            "reason": reason,
            "worst_corner": _worst_corner(metric, objective, corners),
        })
    total = sum(deficits)
    maximum = max(deficits, default=0.0)
    if mode == "uncapped_normalized_deficit":
        scalar = -total
    elif mode == "log_scaled_normalized_deficit":
        scalar = -sum(math.log1p(value) for value in deficits)
    else:
        # Lexicographic intent represented at useful continuous scales: reducing
        # violation count dominates maximum deficit, which dominates the tail.
        scalar = -(2.0 * hard_violation_count + math.log1p(maximum) + 0.1 * math.log1p(total))
    return {
        "scalar": float(scalar),
        "mode": mode,
        "evaluated_stage": acceptance.get("evaluated_stage"),
        "measurement_contract": acceptance.get("measurement_contract"),
        "acceptance": acceptance,
        "feasible": acceptance.get("feasible"),
        "hard_violation_count": hard_violation_count,
        "normalized_deficit_total": total,
        "maximum_normalized_deficit": maximum,
        "failure_category": failure_category,
        "components": components,
    }


def _simulation_failure_category(packet: EvidencePacket | None) -> str:
    if packet is None:
        return "simulation_evidence_missing"
    feedback = packet.physical_feedback or {}
    if feedback.get("runtime_failure") or feedback.get("ngspice_failure_owner") == "eda_runtime":
        return "infrastructure_failure"
    category = str(feedback.get("ngspice_failure_category") or "").lower()
    if "parse" in category:
        return "parser_failure"
    if "timeout" in category:
        return "simulation_timeout"
    if packet.status != "pass":
        return "simulation_failure"
    return "metric_missing"


def _highest_simulation_packet(evidence: list[EvidencePacket]) -> EvidencePacket | None:
    for stage in PERFORMANCE_STAGE_PRIORITY:
        packet = next((item for item in evidence if item.stage == stage), None)
        if packet is not None:
            return packet
    return None


def _missing_metric_penalty(category: str) -> float:
    return {
        "metric_missing": 1.0,
        "simulation_timeout": 2.0,
        "simulation_failure": 2.5,
        "simulation_evidence_missing": 3.0,
        "parser_failure": 4.0,
        "infrastructure_failure": 4.0,
    }.get(category, 1.0)


def evaluate_performance_contract(
    performance_contract: dict[str, Any],
    evidence: list[EvidencePacket],
) -> dict[str, Any]:
    """Evaluate hard specifications at the highest available simulation fidelity."""

    # An empty contract is intentionally used by physical-coverage campaigns.
    # It must remain distinct from a passing performance contract: there is no
    # specification to evaluate, while the collected simulation metrics are
    # still retained in the evidence packets for later analysis.
    if not performance_contract:
        packet = _selected_packet(evidence)
        return {
            "evaluated_stage": None if packet is None else packet.stage,
            "evidence_status": None if packet is None else packet.status,
            "measurement_contract": (
                None if packet is None else packet.artifacts.get("measurement_contract")
            ),
            "feasible": None,
            "observation_only": True,
            "violations": [],
            "metrics": {} if packet is None else dict(packet.metrics),
        }

    packet = _selected_packet(evidence)
    if packet is None:
        return {
            "evaluated_stage": None,
            "evidence_status": None,
            "measurement_contract": None,
            "feasible": False,
            "violations": [
                {
                    "metric": "simulation_evidence",
                    "reason": "no_passing_simulation_evidence",
                    "hard": True,
                }
            ],
            "metrics": {},
        }

    violations: list[dict[str, Any]] = []
    metrics = dict(packet.metrics)
    for metric, raw_spec in performance_contract.items():
        if not isinstance(raw_spec, dict):
            continue
        target = raw_spec.get("target")
        if not isinstance(target, (int, float)):
            continue
        hard = bool(raw_spec.get("hard", True))
        required = bool(raw_spec.get("required", True))
        measured = metrics.get(metric)
        if not isinstance(measured, (int, float)) or not math.isfinite(float(measured)):
            if required:
                violations.append(
                    {
                        "metric": metric,
                        "target": float(target),
                        "objective": str(raw_spec.get("objective", "max")),
                        "measured": None,
                        "normalized_deficit": None,
                        "reason": "metric_missing",
                        "hard": hard,
                    }
                )
            continue

        value = float(measured)
        objective = str(raw_spec.get("objective", "max")).lower()
        satisfied = value <= float(target) if objective == "min" else value >= float(target)
        if satisfied:
            continue
        deficit = value - float(target) if objective == "min" else float(target) - value
        violations.append(
            {
                "metric": metric,
                "target": float(target),
                "objective": objective,
                "measured": value,
                "deficit": deficit,
                "normalized_deficit": deficit / max(abs(float(target)), 1.0e-12),
                "reason": "target_not_met",
                "hard": hard,
            }
        )

    hard_violations = [item for item in violations if item.get("hard", True)]
    return {
        "evaluated_stage": packet.stage,
        "evidence_status": packet.status,
        "measurement_contract": packet.artifacts.get("measurement_contract"),
        "feasible": packet.status == "pass" and not hard_violations,
        "violations": violations,
        "metrics": metrics,
    }


def pre_post_metric_deltas(
    performance_contract: dict[str, Any],
    evidence: list[EvidencePacket],
) -> list[dict[str, Any]]:
    """Return measured pre/post-layout changes with objective-aware degradation."""

    pre = next((packet for packet in evidence if packet.stage == "pre_sim" and packet.status == "pass"), None)
    post = next((packet for packet in evidence if packet.stage == "post_sim" and packet.status == "pass"), None)
    if pre is None or post is None:
        return []
    deltas: list[dict[str, Any]] = []
    for metric, raw_spec in performance_contract.items():
        if not isinstance(raw_spec, dict):
            continue
        pre_value = pre.metrics.get(metric)
        post_value = post.metrics.get(metric)
        if not isinstance(pre_value, (int, float)) or not isinstance(post_value, (int, float)):
            continue
        before = float(pre_value)
        after = float(post_value)
        objective = str(raw_spec.get("objective", "max")).lower()
        signed_delta = after - before
        degradation = signed_delta if objective == "min" else -signed_delta
        deltas.append(
            {
                "metric": metric,
                "pre_layout": before,
                "post_layout": after,
                "delta": signed_delta,
                "relative_degradation": max(0.0, degradation) / max(abs(before), 1.0e-12),
            }
        )
    return deltas


def _selected_packet(evidence: list[EvidencePacket]) -> EvidencePacket | None:
    invalid_post_geometry = any(
        item.stage == "post_sim"
        and item.physical_feedback.get("postlayout_mos_geometry_status") == "mismatch"
        for item in evidence
    )
    for stage in PERFORMANCE_STAGE_PRIORITY:
        if invalid_post_geometry and stage in {"pvt_sim", "post_sim"}:
            continue
        packet = next((item for item in evidence if item.stage == stage and item.status == "pass"), None)
        if packet is not None:
            return packet
    return None


def _physical_bonus(evidence: list[EvidencePacket]) -> float:
    bonus = 0.0
    for packet in evidence:
        if packet.stage == "layout_verification" and packet.status == "pass":
            bonus += 0.25
        elif packet.stage == "post_sim" and packet.status == "pass":
            bonus += 0.15
        elif packet.stage == "pvt_sim" and packet.status == "pass":
            bonus += 0.2
    return bonus


def _corner_metric_records(packet: EvidencePacket | None) -> list[dict[str, Any]]:
    if packet is None or packet.stage not in {"pre_pvt_sim", "pvt_sim"}:
        return []
    raw_path = packet.artifacts.get("corner_evidence")
    if not raw_path:
        return []
    try:
        payload = json.loads(Path(raw_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in payload if isinstance(item, dict) and item.get("status") == "pass"]


def _worst_corner(metric: str, objective: str, corners: list[dict[str, Any]]) -> str | None:
    measured: list[tuple[float, str]] = []
    for item in corners:
        value = (item.get("metrics") or {}).get(metric)
        name = (item.get("artifacts") or {}).get("simulation_corner")
        if isinstance(value, (int, float)) and math.isfinite(float(value)) and name:
            measured.append((float(value), str(name)))
    if not measured:
        return None
    selected = max(measured) if objective == "min" else min(measured)
    return selected[1]
