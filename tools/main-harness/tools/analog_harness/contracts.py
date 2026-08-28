"""Stable, provider-neutral contracts for the trusted-data factory.

The contracts in this module deliberately contain plain data only.  Optimizer
objects, simulator handles, and provider-specific LLM payloads must not cross
these boundaries.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


ALLOWED_ORCHESTRATION_ACTIONS = (
    "run_grpo",
    "run_layout_repair",
    "diagnose_lvs",
    "repair_extraction",
    "repair_testbench",
    "fix_runtime",
    "accept_candidate",
    "quarantine_candidate",
    "stop",
)


class SerializableContract:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True) + "\n"


@dataclass(frozen=True)
class GRPORunRequest(SerializableContract):
    config_path: str
    run_dir: str
    seed: int = 42
    steps: int = 5
    group_size: int = 4
    source_fixture: str | None = None


@dataclass(frozen=True)
class GRPOCandidate(SerializableContract):
    candidate_id: str
    action: list[float]
    menu_indices: dict[str, int]
    values: dict[str, float | int]
    reward: float
    metrics: dict[str, Any] = field(default_factory=dict)
    metric_validity: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GRPORunResult(SerializableContract):
    status: str
    optimizer_backend: str
    candidates: list[GRPOCandidate] = field(default_factory=list)
    checkpoint_path: str | None = None
    history_path: str | None = None
    artifact_hashes: dict[str, str] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DiagnosticReport(SerializableContract):
    candidate_id: str
    report_version: str
    verification_scope: str
    closure_level: str
    failure_owner: str | None
    allowed_actions: list[str]
    evidence: list[dict[str, Any]] = field(default_factory=list)
    pre_layout_metrics: dict[str, Any] = field(default_factory=dict)
    post_layout_metrics: dict[str, Any] = field(default_factory=dict)
    metric_validity: dict[str, Any] = field(default_factory=dict)
    report_hash: str | None = None


@dataclass(frozen=True)
class OrchestrationDecision(SerializableContract):
    action: str
    reason_code: str
    rationale: str
    candidate_id: str
    report_hash: str
    module: str | None = None
    module_version: str | None = None
    validated: bool = False


@dataclass(frozen=True)
class TrustDecision(SerializableContract):
    candidate_id: str
    usable_for_reward: bool
    usable_for_post_sim: bool
    usable_for_training: bool
    usable_for_parasitic_modeling: bool
    usable_only_as_failure_case: bool
    admitted_profiles: list[str] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)
    verification_scope: str = "unknown"
    decision_version: str = "trust_gate_v1"


@dataclass(frozen=True)
class RuntimeContract(SerializableContract):
    status: str
    pcs_commit: str | None
    analoggym_commit: str | None
    pdk_identity: str | None
    python_version: str
    magic_version: str | None
    netgen_version: str | None
    ngspice_version: str | None
    docker_digest: str | None
    config_hash: str
    input_hashes: dict[str, str] = field(default_factory=dict)
    mismatches: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DatasetManifest(SerializableContract):
    profile: str
    release_id: str
    created_at: str
    samples: list[dict[str, Any]]
    trust_decisions: list[dict[str, Any]]
    quarantine: list[dict[str, Any]]
    file_hashes: dict[str, str]
    manifest_version: str = "dataset_manifest_v1"
