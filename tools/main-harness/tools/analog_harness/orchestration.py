"""Restricted, replayable orchestration boundary for a future LLM provider."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from .config import HarnessConfig
from .contracts import (
    ALLOWED_ORCHESTRATION_ACTIONS,
    DiagnosticReport,
    OrchestrationDecision,
)
from .feedback import FeedbackRouter
from .models import EvidencePacket
from .optimizer import closure_level_from_evidence
from .performance import evaluate_performance_contract


ORCHESTRATION_DECISION_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "OrchestrationDecision",
    "type": "object",
    "additionalProperties": False,
    "required": [
        "action",
        "reason_code",
        "rationale",
        "candidate_id",
        "report_hash",
    ],
    "properties": {
        "action": {
            "type": "string",
            "enum": list(ALLOWED_ORCHESTRATION_ACTIONS),
        },
        "reason_code": {"type": "string", "minLength": 1},
        "rationale": {"type": "string", "minLength": 1},
        "candidate_id": {"type": "string", "pattern": r"^cand_[0-9]+$"},
        "report_hash": {"type": "string", "pattern": r"^[0-9a-f]{64}$"},
        "module": {"type": ["string", "null"]},
        "module_version": {"type": ["string", "null"]},
    },
}


class OrchestrationProvider(Protocol):
    """A provider receives a report and may return only the closed decision."""

    def decide(self, report: DiagnosticReport) -> dict[str, Any]: ...


def _report_hash(report: DiagnosticReport) -> str:
    payload = report.to_dict()
    payload["report_hash"] = None
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _packets_from_state(path: Path) -> list[EvidencePacket]:
    state = json.loads(path.read_text(encoding="utf-8"))
    packets: list[EvidencePacket] = []
    known = set(EvidencePacket.__dataclass_fields__)
    for raw in state.get("evidence", []):
        if isinstance(raw, dict):
            packets.append(EvidencePacket(**{key: value for key, value in raw.items() if key in known}))
    return packets


def _allowed_actions(
    requests: list[dict[str, Any]],
    evidence: list[EvidencePacket],
) -> tuple[list[str], str | None]:
    owner_to_action = {
        "sizing_optimizer": "run_grpo",
        "layout_optimizer": "run_layout_repair",
        "layout_adapter": "run_layout_repair",
        "connectivity_adapter": "diagnose_lvs",
        "extraction_adapter": "repair_extraction",
        "testbench_adapter": "repair_testbench",
        "eda_runtime": "fix_runtime",
    }
    actions: list[str] = []
    failure_owner: str | None = None
    for request in requests:
        owner = str(request.get("owner") or "")
        action = owner_to_action.get(owner)
        if action and action not in actions:
            actions.append(action)
        if failure_owner is None and request.get("blocking", True):
            failure_owner = owner or None
    if not any(packet.status in {"fail", "unknown", "runtime_blocked"} for packet in evidence):
        actions.append("accept_candidate")
    actions.extend(["quarantine_candidate", "stop"])
    return list(dict.fromkeys(actions)), failure_owner


def build_diagnostic_report(
    candidate_id: str,
    *,
    config: HarnessConfig,
    run_root: Path | None = None,
    evidence: list[EvidencePacket] | None = None,
    output_path: Path | None = None,
) -> DiagnosticReport:
    if evidence is None:
        root = run_root or config.run_dir
        state_path = root / candidate_id / "state.json"
        if not state_path.is_file():
            raise FileNotFoundError(f"candidate state not found: {state_path}")
        evidence = _packets_from_state(state_path)
    closure = closure_level_from_evidence(evidence)
    performance = evaluate_performance_contract(config.performance, evidence)
    router = FeedbackRouter(config)
    requests = router.build_requests(
        evidence,
        reward=0.0,
        performance_evaluation=performance,
        closure_level=closure,
    )
    allowed, owner = _allowed_actions(requests, evidence)
    pre = next((packet for packet in evidence if packet.stage == "pre_sim"), None)
    post = next((packet for packet in evidence if packet.stage == "post_sim"), None)
    validity: dict[str, Any] = {}
    if pre:
        validity["pre_sim"] = pre.metric_validity
    if post:
        validity["post_sim"] = post.metric_validity
    report = DiagnosticReport(
        candidate_id=candidate_id,
        report_version="diagnostic_report_v1",
        verification_scope=config.verification_scope,
        closure_level=closure,
        failure_owner=owner,
        allowed_actions=allowed,
        evidence=[packet.to_dict() for packet in evidence],
        pre_layout_metrics={} if pre is None else dict(pre.metrics),
        post_layout_metrics={} if post is None else dict(post.metrics),
        metric_validity=validity,
    )
    report = replace(report, report_hash=_report_hash(report))
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report.to_json(), encoding="utf-8")
    return report


def validate_decision(
    report: DiagnosticReport,
    decision: OrchestrationDecision | dict[str, Any],
) -> OrchestrationDecision:
    if isinstance(decision, OrchestrationDecision):
        payload = {
            key: value
            for key, value in decision.to_dict().items()
            if key != "validated"
        }
    elif isinstance(decision, dict):
        payload = dict(decision)
    else:
        raise ValueError("decision must be an object")

    properties = set(ORCHESTRATION_DECISION_SCHEMA["properties"])
    unknown = sorted(set(payload) - properties)
    if unknown:
        raise ValueError("decision contains forbidden fields: " + ", ".join(unknown))
    missing = [
        key for key in ORCHESTRATION_DECISION_SCHEMA["required"] if key not in payload
    ]
    if missing:
        raise ValueError("decision is missing required fields: " + ", ".join(missing))
    for key in ("action", "reason_code", "rationale", "candidate_id", "report_hash"):
        if not isinstance(payload.get(key), str) or not payload[key].strip():
            raise ValueError(f"decision.{key} must be a non-empty string")
    action = payload["action"]
    if action not in ALLOWED_ORCHESTRATION_ACTIONS:
        raise ValueError(f"unknown orchestration action: {action}")
    if action not in report.allowed_actions:
        raise ValueError(f"action is not allowed by this report: {action}")
    if payload["candidate_id"] != report.candidate_id:
        raise ValueError("decision candidate_id does not match report")
    if payload["report_hash"] != report.report_hash:
        raise ValueError("decision report_hash is stale or incorrect")
    forbidden_fragments = ("diff --git", "@@ ", ".subckt ", "apply_patch")
    if any(fragment in payload["rationale"].lower() for fragment in forbidden_fragments):
        raise ValueError("decision rationale must not contain a code or netlist patch")
    return OrchestrationDecision(
        action=action,
        reason_code=payload["reason_code"],
        rationale=payload["rationale"],
        candidate_id=payload["candidate_id"],
        report_hash=payload["report_hash"],
        module=payload.get("module"),
        module_version=payload.get("module_version"),
        validated=True,
    )


def save_validated_decision(
    report: DiagnosticReport,
    raw_decision: dict[str, Any],
    output_path: Path,
) -> OrchestrationDecision:
    decision = validate_decision(report, raw_decision)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "decision_contract": decision.to_dict(),
        "decision_raw": raw_decision,
        "diagnostic_report_hash": report.report_hash,
        "validation": {"status": "pass", "schema": "OrchestrationDecision"},
    }
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return decision
