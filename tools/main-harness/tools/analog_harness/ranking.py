"""Shared candidate ranking helpers for closure and sizing reuse."""

from __future__ import annotations

from typing import Any

from .frontend import CLOSURE_RANK


def candidate_priority(
    state: dict[str, Any],
    required_measurement_contract: str = "",
) -> tuple[bool, int, bool, bool, float]:
    """Rank trustworthy closure before feasibility and scalar reward."""

    evaluation = state.get("performance_evaluation") or {}
    measurement_current = (
        not required_measurement_contract
        or evaluation.get("measurement_contract") == required_measurement_contract
    )
    closure_rank = CLOSURE_RANK.get(str(state.get("closure_level")), 0)
    return (
        measurement_current,
        closure_rank,
        _physical_verification_passed(state),
        bool(state.get("performance_feasible", evaluation.get("feasible", False))),
        _reward(state.get("reward")),
    )


def _physical_verification_passed(state: dict[str, Any]) -> bool:
    for packet in state.get("evidence", []):
        if not isinstance(packet, dict) or packet.get("stage") != "layout_verification":
            continue
        metrics = packet.get("metrics") or {}
        return (
            packet.get("status") == "pass"
            and metrics.get("drc_count") == 0
            and str(metrics.get("lvs_match", "")).lower() == "yes"
        )
    return False


def _reward(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) else -1.0e9
