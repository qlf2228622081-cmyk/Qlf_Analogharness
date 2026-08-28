"""Build human-readable proof of feedback-driven sizing transitions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .frontend import CLOSURE_RANK


def write_feedback_trace(
    run_dir: Path,
    states: list[dict[str, Any]],
    performance_contract: dict[str, Any],
) -> dict[str, Any]:
    report = build_feedback_trace(states, performance_contract)
    run_dir.mkdir(parents=True, exist_ok=True)
    json_path = run_dir / "feedback_trace.json"
    markdown_path = run_dir / "feedback_trace.md"
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    markdown_path.write_text(_markdown(report), encoding="utf-8")
    report["json"] = str(json_path)
    report["markdown"] = str(markdown_path)
    return report


def build_feedback_trace(
    states: list[dict[str, Any]],
    performance_contract: dict[str, Any],
) -> dict[str, Any]:
    by_id = {
        str(state.get("candidate_id")): state
        for state in states
        if isinstance(state, dict) and state.get("candidate_id")
    }
    ordered_ids = list(by_id)
    transitions: list[dict[str, Any]] = []
    for index, candidate_id in enumerate(ordered_ids):
        target = by_id[candidate_id]
        metadata = target.get("optimizer_metadata") or {}
        source_id = str(metadata.get("base_candidate") or "")
        if not source_id and index > 0:
            source_id = ordered_ids[index - 1]
        source = by_id.get(source_id)
        changes = _sizing_changes(metadata, source, target)
        if not changes:
            continue
        request = (source or {}).get("redesign_request") or {}
        metric_changes = _metric_changes(source, target, performance_contract, request)
        improved_metrics = [
            item for item in metric_changes if item.get("improved") is True
        ]
        sizing_proven = (
            request.get("owner") == "sizing_optimizer"
            and bool(changes)
            and bool(improved_metrics)
        )
        physical_recovery_proven = (
            request.get("owner") == "layout_optimizer"
            and CLOSURE_RANK.get(str(target.get("closure_level")), 0) >= 4
            and CLOSURE_RANK.get(str(source.get("closure_level")), 0) < 4
        ) if isinstance(source, dict) else False
        proven = sizing_proven or physical_recovery_proven
        transitions.append(
            {
                "source_candidate": source_id or None,
                "candidate_id": candidate_id,
                "feedback_owner": request.get("owner"),
                "feedback_action": request.get("action"),
                "feedback_reasons": list(request.get("reasons") or []),
                "sizing_changes": changes,
                "metric_changes": metric_changes,
                "source_closure_level": (source or {}).get("closure_level"),
                "candidate_closure_level": target.get("closure_level"),
                "proof_kind": (
                    "sizing_metric_response"
                    if sizing_proven
                    else "physical_closure_recovery"
                    if physical_recovery_proven
                    else None
                ),
                "proof_status": "proven" if proven else "incomplete",
            }
        )
    return {
        "status": "proven" if any(item["proof_status"] == "proven" for item in transitions) else "incomplete",
        "transition_count": len(transitions),
        "proven_transition_count": sum(item["proof_status"] == "proven" for item in transitions),
        "transitions": transitions,
    }


def _sizing_changes(
    metadata: dict[str, Any],
    source: dict[str, Any] | None,
    target: dict[str, Any],
) -> dict[str, Any]:
    for key in ("deterministic_changes", "legalized_changes"):
        value = metadata.get(key)
        if isinstance(value, dict) and value:
            return value
    if metadata.get("proposal_mode") == "layout_safe_sizing_repair" and isinstance(source, dict):
        before = source.get("values") or {}
        after = target.get("values") or {}
        return {
            name: {"before": before.get(name), "after": value}
            for name, value in after.items()
            if value != before.get(name)
        }
    return {}


def _metric_changes(
    source: dict[str, Any] | None,
    target: dict[str, Any],
    performance_contract: dict[str, Any],
    request: dict[str, Any],
) -> list[dict[str, Any]]:
    before = _metrics(source)
    after = _metrics(target)
    requested = {
        str(item.get("metric"))
        for item in request.get("violations", [])
        if isinstance(item, dict) and item.get("metric")
    }
    names = requested or {
        str(name) for name, spec in performance_contract.items() if isinstance(spec, dict)
    }
    changes: list[dict[str, Any]] = []
    for name in sorted(names):
        before_value = before.get(name)
        after_value = after.get(name)
        if not isinstance(before_value, (int, float)) or not isinstance(after_value, (int, float)):
            continue
        changes.append(
            {
                "metric": name,
                "before": before_value,
                "after": after_value,
                "delta": float(after_value) - float(before_value),
                "changed": float(after_value) != float(before_value),
                "objective": str(
                    (performance_contract.get(name) or {}).get("objective", "max")
                ).lower(),
                "improved": (
                    float(after_value) < float(before_value)
                    if str((performance_contract.get(name) or {}).get("objective", "max")).lower()
                    == "min"
                    else float(after_value) > float(before_value)
                ),
            }
        )
    return changes


def _metrics(state: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(state, dict):
        return {}
    evaluation = state.get("performance_evaluation") or {}
    metrics = evaluation.get("metrics")
    return metrics if isinstance(metrics, dict) else {}


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Feedback Trace",
        "",
        f"- Status: **{str(report['status']).upper()}**",
        f"- Proven transitions: {report['proven_transition_count']}/{report['transition_count']}",
        "",
        "| Source | Candidate | Owner / Action | Sizing changes | Metric changes | Proof |",
        "| --- | --- | --- | ---: | ---: | --- |",
    ]
    for item in report["transitions"]:
        lines.append(
            f"| {item.get('source_candidate')} | {item['candidate_id']} | "
            f"{item.get('feedback_owner')} / {item.get('feedback_action')} | "
            f"{len(item['sizing_changes'])} | {len(item['metric_changes'])} | "
            f"{item['proof_status']} |"
        )
    lines.extend(["", "## Transitions", ""])
    for item in report["transitions"]:
        lines.extend(
            [
                f"### {item.get('source_candidate')} -> {item['candidate_id']}",
                "",
                f"- Feedback: `{item.get('feedback_owner')} / {item.get('feedback_action')}`",
                f"- Closure: `{item.get('source_closure_level')} -> {item.get('candidate_closure_level')}`",
                f"- Proof: **{str(item['proof_status']).upper()}**",
                f"- Proof kind: `{item.get('proof_kind')}`",
                "",
                "| Sizing variable | Before | After |",
                "| --- | ---: | ---: |",
            ]
        )
        for name, change in item["sizing_changes"].items():
            lines.append(f"| {name} | {change.get('before')} | {change.get('after')} |")
        lines.extend(["", "| Metric | Before | After | Delta | Improved |", "| --- | ---: | ---: | ---: | --- |"])
        for change in item["metric_changes"]:
            lines.append(
                f"| {change['metric']} | {change['before']} | {change['after']} | "
                f"{change['delta']} | {change.get('improved')} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"
