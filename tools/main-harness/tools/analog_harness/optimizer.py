"""Sizing optimizer adapters, including the AnalogGym GRPO bridge."""

from __future__ import annotations

import importlib
import json
import os
import random
import sys
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .legalizer import SizingLegalizer
from .models import CandidateProposal, EvidencePacket
from .native_grpo import NativeGRPOPolicy, PendingSample
from .native_grpo_v2 import NativeGRPOV2Policy, PendingSampleV2, infer_parameter_blocks
from .random_local_search import LocalSearchSample, RandomLocalSearchPolicy
from .optimizer_metadata import complete_metadata
from .performance import evaluate_learning_reward, evaluate_performance_reward
from .ranking import candidate_priority


SCOPED_POSITIVE_EVIDENCE_STATUSES = {
    "formal_abstraction_pass",
    "formal_abstraction_with_full_gds_mos_pass",
    "formal_abstraction_with_gds_mos_bridge_pass",
}


class SizingOptimizerAdapter:
    def initialize(self, contract: dict[str, Any], history: list[dict[str, Any]]) -> None:
        raise NotImplementedError

    def propose(self, context: dict[str, Any], batch_size: int) -> list[CandidateProposal]:
        raise NotImplementedError

    def observe(
        self,
        candidate_id: str,
        evidence: list[EvidencePacket],
        values: dict[str, float | int] | None = None,
        performance_evaluation: dict[str, Any] | None = None,
    ) -> None:
        raise NotImplementedError

    def update_constraints(self, redesign_request: dict[str, Any]) -> None:
        raise NotImplementedError

    def warm_start(self, candidate_seeds: list[dict[str, Any]]) -> None:
        raise NotImplementedError

    def prepare_long_training_interface(self, archive_dir: Path, steps: int) -> dict[str, Any]:
        raise NotImplementedError


class AnalogGymGRPOAdapter(SizingOptimizerAdapter):
    """Bridge from the harness contract to AnalogGym's GRPO artifacts."""

    def __init__(self, config: HarnessConfig, legalizer: SizingLegalizer):
        self.config = config
        self.legalizer = legalizer
        opt_config = dict(config.data.get("optimizer", {}))
        optimizer_root = os.path.expandvars(str(opt_config.get("repository", config.analog_gym_root)))
        self.optimizer_root = Path(optimizer_root).expanduser().resolve()
        self.requested_backend = str(opt_config.get("backend", "analoggym_grpo"))
        self.backend_version = str(opt_config.get("backend_version", "unknown"))
        checkpoint = opt_config.get("checkpoint")
        self.checkpoint = str(checkpoint) if checkpoint else None
        self.random = random.Random(int(opt_config.get("random_seed", 152)))
        self.cold_start_sigma = float(opt_config.get("cold_start_sigma", 0.35))
        self.model_safe_repair_values = dict(opt_config.get("model_safe_repair_values", {}))
        self.deterministic_feedback_enabled = bool(opt_config.get("deterministic_feedback_enabled", True))
        self.deterministic_repair_scale = float(opt_config.get("deterministic_repair_scale", 0.2))
        self.layout_repair_interpolation = max(
            0.0,
            min(0.9, float(opt_config.get("layout_repair_interpolation", 0.0))),
        )
        self.backend_status: dict[str, Any] = {"backend": "analoggym_grpo", "imported_grpo": False}
        self.episode_cls: Any = None
        self.history: list[dict[str, Any]] = []
        self.observed: list[dict[str, Any]] = []
        self.seed_values: list[dict[str, float | int]] = []
        self.pending_values: list[dict[str, float | int]] = []
        self.last_sensitivity_guidance: dict[str, Any] | None = None
        self.native_policy: NativeGRPOPolicy | None = None
        self.native_policy_v2: NativeGRPOV2Policy | None = None
        self.auto_local_policy: RandomLocalSearchPolicy | None = None
        self.native_pending: list[PendingSample | PendingSampleV2] = []
        self.native_pending_metadata: list[dict[str, Any]] = []
        self.auto_local_pending: list[LocalSearchSample] = []
        self.auto_local_metadata: list[dict[str, Any]] = []

    def _proposal_metadata(self, proposal_mode: str, context: dict[str, Any]) -> dict[str, Any]:
        return complete_metadata({
            "backend_status": dict(self.backend_status),
            "proposal_mode": proposal_mode,
            "context_keys": sorted(context.keys()),
        }, requested_backend=self.requested_backend, backend_version=self.backend_version, checkpoint=self.checkpoint)

    def initialize(self, contract: dict[str, Any], history: list[dict[str, Any]]) -> None:
        self.history = list(history)
        analog_root = self.optimizer_root
        self.backend_status["optimizer_repository"] = str(analog_root)
        self._load_configured_seed_state()
        latest_repair = self._latest_redesign_request(history)
        if latest_repair is not None:
            self.backend_status["last_redesign_request"] = latest_repair
        if self.requested_backend == "auto":
            checkpoint = self.config.run_dir / "optimizer" / "auto_random_local_search.json"
            self.checkpoint = str(checkpoint)
            self.auto_local_policy = RandomLocalSearchPolicy(
                design_id=self.config.design_id,
                measurement_contract=str(
                    self.config.data.get("simulation", {}).get("measurement_contract", "")
                ),
                variable_names=[variable.name for variable in self.legalizer.variables],
                initial_mean=self._native_initial_normalized(),
                checkpoint_path=checkpoint,
                random_seed=int(self.config.data.get("optimizer", {}).get("random_seed", 152)),
                sigma=float(self.config.data.get("optimizer", {}).get("grpo_sigma", 0.25)),
            )
            self.backend_status.update({
                "backend": "auto",
                "auto_selected_backend": "random_local_search",
                "native_grpo_v2_validation_status": "validation_incomplete",
                "auto_grpo_invocation_allowed": False,
                "selection_reason": "native_grpo_v2_has_not_passed_formal_ab_admission",
            })
        elif self.requested_backend in {"native_grpo", "native_grpo_v2"}:
            checkpoint = Path(self.checkpoint).expanduser().resolve() if self.checkpoint else (
                self.config.run_dir / "optimizer" / (
                    "native_grpo_v2_policy.json"
                    if self.requested_backend == "native_grpo_v2"
                    else "native_grpo_policy.json"
                )
            )
            self.checkpoint = str(checkpoint)
            common = dict(
                design_id=self.config.design_id,
                measurement_contract=str(
                    self.config.data.get("simulation", {}).get("measurement_contract", "")
                ),
                variable_names=[variable.name for variable in self.legalizer.variables],
                initial_mean=self._native_initial_normalized(),
                checkpoint_path=checkpoint,
                random_seed=int(self.config.data.get("optimizer", {}).get("random_seed", 152)),
                sigma=float(self.config.data.get("optimizer", {}).get("grpo_sigma", 0.25)),
                learning_rate=float(self.config.data.get("optimizer", {}).get("grpo_learning_rate", 0.05)),
                clip_epsilon=float(self.config.data.get("optimizer", {}).get("grpo_clip_epsilon", 0.2)),
                update_epochs=int(self.config.data.get("optimizer", {}).get("grpo_update_epochs", 4)),
                max_policy_step=float(self.config.data.get("optimizer", {}).get("grpo_max_policy_step", 0.25)),
                min_sigma=float(self.config.data.get("optimizer", {}).get("grpo_min_sigma", 0.03)),
            )
            if self.requested_backend == "native_grpo_v2":
                names = [variable.name for variable in self.legalizer.variables]
                raw_blocks = self.config.data.get("optimizer", {}).get("grpo_blocks")
                blocks = _configured_blocks(raw_blocks, names) if raw_blocks else infer_parameter_blocks(names)
                self.native_policy_v2 = NativeGRPOV2Policy(
                    **common,
                    blocks=blocks,
                    max_sigma=float(self.config.data.get("optimizer", {}).get("grpo_max_sigma", 0.5)),
                    sigma_expand=float(self.config.data.get("optimizer", {}).get("grpo_sigma_expand", 1.03)),
                    sigma_shrink=float(self.config.data.get("optimizer", {}).get("grpo_sigma_shrink", 0.9)),
                    fallback_patience=int(self.config.data.get("optimizer", {}).get("grpo_fallback_patience", 4)),
                    global_exploration_fraction=float(self.config.data.get("optimizer", {}).get("grpo_global_fraction", 0.125)),
                    correlated_fraction=float(self.config.data.get("optimizer", {}).get("grpo_correlated_fraction", 0.5)),
                )
                self.backend_status.update({
                    "native_grpo_v2_ready": True,
                    "imported_grpo": False,
                    "native_grpo_v2": self.native_policy_v2.status(),
                    "validation_status": "experimental_not_validated",
                })
            else:
                self.native_policy = NativeGRPOPolicy(
                    **common,
                    action_dim=self.legalizer.action_dim,
                    sigma_decay=float(self.config.data.get("optimizer", {}).get("grpo_sigma_decay", 0.98)),
                )
                self.backend_status.update({
                    "native_grpo_ready": True,
                    "imported_grpo": False,
                    "native_grpo": self.native_policy.status(),
                })
            self._reconcile_native_pending(history)
        elif self.requested_backend == "random_local_search":
            self.backend_status.update({
                "backend": "random_local_search",
                "imported_grpo": False,
                "policy_learning": False,
                "proposal_source": "benchmark_external_proposals",
            })
        else:
            self._initialize_external_grpo(analog_root)
        self.warm_start([item for item in history if item.get("values")])

    def _load_configured_seed_state(self) -> None:
        raw_path = self.config.data.get("optimizer", {}).get("seed_state")
        if not raw_path:
            return
        path = self.config.resolve_path(str(raw_path))
        if not path.is_file():
            raise FileNotFoundError(f"native GRPO seed state not found: {path}")
        state = json.loads(path.read_text(encoding="utf-8"))
        if state.get("design_id") != self.config.design_id:
            raise ValueError("native GRPO seed design_id mismatch")
        if state.get("top_cell") not in {None, "", self.config.top_cell}:
            raise ValueError("native GRPO seed top_cell mismatch")
        values = state.get("values")
        if not isinstance(values, dict) or set(values) != set(self.legalizer.by_name):
            raise ValueError("native GRPO seed sizing variable set mismatch")
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        source_contract = str((state.get("performance_evaluation") or {}).get("measurement_contract") or "")
        allow_change = bool(self.config.data.get("optimizer", {}).get("allow_seed_contract_change", False))
        if required_contract and source_contract != required_contract and not allow_change:
            raise ValueError(
                "native GRPO seed measurement contract mismatch: "
                f"expected {required_contract}, got {source_contract or 'missing'}"
            )
        self.seed_values.append(self.legalizer.legalize_values(values))
        self.backend_status["configured_seed"] = {
            "state": str(path),
            "candidate_id": state.get("candidate_id"),
            "closure_level": state.get("closure_level"),
            "performance_feasible": state.get("performance_feasible"),
            "source_measurement_contract": source_contract or None,
            "required_measurement_contract": required_contract or None,
            "contract_change_authorized": allow_change,
        }

    def _initialize_external_grpo(self, analog_root: Path) -> None:
        try:
            if not analog_root.is_dir():
                raise FileNotFoundError(f"AnalogGym root not found: {analog_root}")
            if str(analog_root) not in sys.path:
                sys.path.insert(0, str(analog_root))
            grpo = importlib.import_module("grpo")
            self.episode_cls = getattr(grpo, "Episode", None)
            if self.episode_cls is None:
                raise ImportError(f"AnalogGym grpo.Episode not found in {analog_root}")
            self.backend_status["imported_grpo"] = self.episode_cls is not None
            self.backend_status["grpo_file"] = str(Path(getattr(grpo, "__file__", "")).resolve())
        except Exception as exc:  # pragma: no cover - optional local ML deps
            self.backend_status["import_error"] = str(exc)
            warning = "GRPO backend unavailable; using fallback proposal mode."
            self.backend_status["warning"] = warning
            print(warning, file=sys.stderr)

    def propose(self, context: dict[str, Any], batch_size: int) -> list[CandidateProposal]:
        if self.auto_local_policy is not None:
            return self._propose_auto_local(context, batch_size)
        if self.native_policy_v2 is not None:
            return self._propose_native_grpo_v2(context, batch_size)
        if self.native_policy is not None:
            return self._propose_native_grpo(context, batch_size)
        base_norm = self._base_normalized()
        proposals: list[CandidateProposal] = []
        for index in range(batch_size):
            layout_repair_metadata: dict[str, Any] = {}
            if index == 0 and self._needs_model_safe_repair():
                values = self._model_safe_values()
                action = self.legalizer.values_to_normalized(values)
                proposal_mode = "model_safe_sizing_repair"
                self.pending_values.append(values)
                proposals.append(
                    CandidateProposal(
                        source="analoggym_grpo",
                        action_normalized=action,
                        values=values,
                        metadata=self._proposal_metadata(proposal_mode, context),
                    )
                )
                continue
            if index == 0 and self._needs_deterministic_performance_repair():
                base_candidate = self._latest_candidate_id()
                values, changes = self._deterministic_performance_values()
                action = self.legalizer.values_to_normalized(values)
                self.pending_values.append(values)
                proposals.append(
                    CandidateProposal(
                        source="deterministic_sizing_fallback",
                        action_normalized=action,
                        values=values,
                        metadata={
                            **self._proposal_metadata("deterministic_performance_repair", context),
                            "base_candidate": base_candidate,
                            "deterministic_changes": changes,
                            "sensitivity_guidance": self.last_sensitivity_guidance,
                            "repair_metrics": self._repair_metrics(),
                        },
                    )
                )
                continue
            if index == 0 and self._needs_layout_safe_repair():
                repair_values, layout_repair_metadata = self._layout_repair_values()
                action = self.legalizer.values_to_normalized(repair_values)
                proposal_mode = "layout_safe_sizing_repair"
            elif index == 0 and not self.observed:
                action = list(base_norm)
                proposal_mode = "cold_start_grpo_contract"
            else:
                sigma = max(0.01, self.cold_start_sigma * (0.98 ** len(self.observed)))
                action = [
                    max(-1.0, min(1.0, value + self.random.gauss(0.0, sigma)))
                    for value in base_norm
                ]
                proposal_mode = "cold_start_grpo_contract"
            values = self.legalizer.legalize_normalized(action)
            self.pending_values.append(values)
            metadata = self._proposal_metadata(proposal_mode, context)
            if proposal_mode == "layout_safe_sizing_repair":
                base_values = self._latest_candidate_values()
                metadata["base_candidate"] = self._latest_candidate_id()
                metadata["legalized_changes"] = {
                    name: {"before": base_values.get(name), "after": value}
                    for name, value in values.items()
                    if isinstance(base_values, dict) and value != base_values.get(name)
                }
                metadata.update(layout_repair_metadata)
            proposals.append(
                CandidateProposal(
                    source="analoggym_grpo",
                    action_normalized=self.legalizer.values_to_normalized(values),
                    values=values,
                    metadata=metadata,
                )
            )
        return proposals

    def _propose_auto_local(self, context: dict[str, Any], batch_size: int) -> list[CandidateProposal]:
        samples = self.auto_local_policy.pending_unobserved()
        resumed = bool(samples)
        if not samples:
            samples = self.auto_local_policy.sample_group(batch_size)
        self.auto_local_pending.extend(samples)
        proposals: list[CandidateProposal] = []
        for sample in samples:
            requested = list(sample.action)
            values = self.legalizer.legalize_normalized(requested)
            action = self.legalizer.values_to_normalized(values)
            self.auto_local_policy.set_legalized_action(sample.group_id, sample.sample_id, action)
            metadata = self._proposal_metadata("auto_random_local_search", context)
            metadata.update({
                "algorithm": "grouped_best_so_far_random_local_search",
                "policy_learning": False,
                "group_id": sample.group_id,
                "sample_id": sample.sample_id,
                "requested_action": requested,
                "legalized_action": action,
                "legalized_sizing": dict(values),
                "resume_candidate_id": sample.candidate_id,
                "resumed_incomplete_group": resumed,
                "auto_grpo_invocation_allowed": False,
            })
            self.auto_local_metadata.append(metadata)
            proposals.append(CandidateProposal(
                source="random_local_search", action_normalized=action,
                values=values, metadata=metadata,
            ))
        return proposals

    def _propose_native_grpo_v2(self, context: dict[str, Any], batch_size: int) -> list[CandidateProposal]:
        samples = self.native_policy_v2.pending_unobserved()
        resumed = bool(samples)
        if not samples:
            samples = self.native_policy_v2.sample_group(batch_size)
        self.native_pending.extend(samples)
        proposals: list[CandidateProposal] = []
        for sample in samples:
            values = self.legalizer.legalize_normalized(sample.requested_action)
            action = self.legalizer.values_to_normalized(values)
            self.native_policy_v2.set_legalized(
                sample.group_id, sample.sample_id, action, values
            )
            self.pending_values.append(values)
            metadata = self._proposal_metadata("native_grpo_v2_group_sample", context)
            metadata.update({
                "algorithm": "native_grpo_v2_block_correlated",
                "algorithm_version": "2",
                "grpo_group_id": sample.group_id,
                "grpo_sample_id": sample.sample_id,
                "grpo_group_size": len(samples),
                "grpo_old_log_prob": sample.old_log_prob,
                "grpo_resumed_incomplete_group": resumed,
                "resume_candidate_id": sample.candidate_id,
                "requested_action": list(sample.requested_action),
                "legalized_action": action,
                "legalized_sizing": dict(values),
                "active_block": sample.active_block,
                "active_variables": [self.legalizer.variables[i].name for i in sample.active_indices],
                "behavior_sigma": sample.behavior_sigma,
                "used_correlated_direction": sample.used_correlated_direction,
                "native_grpo_v2_status": self.native_policy_v2.status(),
            })
            self.native_pending_metadata.append(metadata)
            proposals.append(CandidateProposal(
                source="native_grpo_v2", action_normalized=action, values=values, metadata=metadata
            ))
        return proposals

    def _propose_native_grpo(self, context: dict[str, Any], batch_size: int) -> list[CandidateProposal]:
        samples = self.native_policy.pending_unobserved()
        resumed = bool(samples)
        if not samples:
            samples = self.native_policy.sample_group(batch_size)
        self.native_pending.extend(samples)
        proposals: list[CandidateProposal] = []
        for sample in samples:
            requested_action = list(sample.action)
            values = self.legalizer.legalize_normalized(requested_action)
            action = self.legalizer.values_to_normalized(values)
            self.native_policy.set_legalized_action(sample.group_id, sample.sample_id, action)
            self.pending_values.append(values)
            metadata = self._proposal_metadata("native_grpo_group_sample", context)
            metadata.update({
                "grpo_group_id": sample.group_id,
                "grpo_sample_id": sample.sample_id,
                "grpo_group_size": max(item.sample_id for item in samples) + 1,
                "grpo_old_log_prob": sample.old_log_prob,
                "grpo_resumed_incomplete_group": resumed,
                "resume_candidate_id": sample.candidate_id,
                "requested_action": requested_action,
                "legalized_action": action,
                "legalized_sizing": dict(values),
                "native_grpo_status": self.native_policy.status(),
            })
            self.native_pending_metadata.append(metadata)
            proposals.append(CandidateProposal(
                source="native_grpo",
                action_normalized=action,
                values=values,
                metadata=metadata,
            ))
        return proposals

    def bind_candidate(self, proposal: CandidateProposal, candidate_id: str) -> None:
        if self.auto_local_policy is not None and proposal.source == "random_local_search":
            self.auto_local_policy.bind_candidate(
                int(proposal.metadata["group_id"]), int(proposal.metadata["sample_id"]), candidate_id
            )
            return
        if self.native_policy_v2 is not None and proposal.source == "native_grpo_v2":
            group_id = proposal.metadata.get("grpo_group_id")
            sample_id = proposal.metadata.get("grpo_sample_id")
            if not isinstance(group_id, int) or not isinstance(sample_id, int):
                raise ValueError("native GRPO v2 proposal is missing group/sample identity")
            self.native_policy_v2.bind_candidate(group_id, sample_id, candidate_id)
            proposal.metadata["grpo_candidate_id"] = candidate_id
            return
        if self.native_policy is None or proposal.source != "native_grpo":
            return
        group_id = proposal.metadata.get("grpo_group_id")
        sample_id = proposal.metadata.get("grpo_sample_id")
        if not isinstance(group_id, int) or not isinstance(sample_id, int):
            raise ValueError("native GRPO proposal is missing group/sample identity")
        self.native_policy.bind_candidate(group_id, sample_id, candidate_id)
        proposal.metadata["grpo_candidate_id"] = candidate_id

    def observe(
        self,
        candidate_id: str,
        evidence: list[EvidencePacket],
        values: dict[str, float | int] | None = None,
        performance_evaluation: dict[str, Any] | None = None,
    ) -> None:
        reward_mode = str(self.config.data.get("optimizer", {}).get("learning_reward", "strict_capped"))
        learning_evaluation = evaluate_learning_reward(
            self.config.performance, evidence, mode=reward_mode
        )
        reward = float(learning_evaluation["scalar"])
        performance = flatten_evidence(evidence)
        pending_values = self.pending_values.pop(0) if self.pending_values else None
        observed_values = values if isinstance(values, dict) else pending_values
        record = {
            "candidate_id": candidate_id,
            "reward": reward,
            "performance": performance,
            "closure_level": performance.get("closure_level"),
            "verification_mask": performance.get("verification_mask", {}),
            "performance_evaluation": dict(performance_evaluation or {}),
            "learning_reward_evaluation": learning_evaluation,
        }
        if observed_values is not None:
            record["values"] = dict(observed_values)
        if self.episode_cls is not None:
            record["grpo_episode"] = self.episode_cls(
                circuit_spec=self.config.design_id,
                reward=reward,
                performance=performance,
                evaluation_source="analog_harness",
            )
        self.observed.append(record)
        if self.auto_local_policy is not None:
            if not self.auto_local_pending:
                raise RuntimeError("auto random-local observation has no pending action")
            pending = self.auto_local_pending.pop(0)
            metadata = self.auto_local_metadata.pop(0)
            if pending.candidate_id != candidate_id:
                raise ValueError("auto random-local candidate/sample binding mismatch")
            if _infrastructure_evidence(evidence):
                update = self.auto_local_policy.discard_invalid_sample(
                    pending.group_id, pending.sample_id, "infrastructure_or_parser_failure"
                )
            elif pending.group_id in self.auto_local_policy.invalid_group_ids:
                update = self.auto_local_policy.discard_invalid_sample(
                    pending.group_id, pending.sample_id, "remaining_sample_of_invalid_group"
                )
            else:
                update = self.auto_local_policy.observe(
                    pending.group_id, pending.sample_id, reward
                )
            metadata["local_search_observe"] = update
            metadata["learning_reward"] = reward
            metadata["learning_reward_evaluation"] = learning_evaluation
        elif self.native_policy_v2 is not None:
            if not self.native_pending:
                raise RuntimeError("native GRPO v2 observation has no pending action")
            pending = self.native_pending.pop(0)
            metadata = self.native_pending_metadata.pop(0)
            if pending.candidate_id != candidate_id:
                raise ValueError("native GRPO v2 observation order/candidate binding mismatch")
            if _infrastructure_evidence(evidence):
                update = self.native_policy_v2.invalidate_group(
                    pending.group_id, "infrastructure_or_parser_failure",
                    sample_id=pending.sample_id,
                )
            elif pending.group_id in self.native_policy_v2.invalid_group_ids:
                update = self.native_policy_v2.discard_invalid_sample(
                    pending.group_id, pending.sample_id
                )
            else:
                update = self.native_policy_v2.observe(
                    pending.group_id, pending.sample_id, candidate_id, reward,
                    acceptance=performance_evaluation,
                )
            record["grpo_group_id"] = pending.group_id
            record["grpo_update"] = update
            metadata["learning_reward"] = reward
            metadata["learning_reward_evaluation"] = learning_evaluation
            metadata["grpo_update"] = update
            metadata["native_grpo_v2_status_after_observe"] = self.native_policy_v2.status()
            self.backend_status["native_grpo_v2"] = self.native_policy_v2.status()
        elif self.native_policy is not None:
            if not self.native_pending:
                raise RuntimeError("native GRPO observation has no pending action")
            pending = self.native_pending.pop(0)
            metadata = self.native_pending_metadata.pop(0)
            update = self.native_policy.observe(
                pending.group_id,
                pending.action,
                reward,
                sample_id=pending.sample_id,
            )
            record["grpo_group_id"] = pending.group_id
            record["grpo_update"] = update
            self.backend_status["native_grpo"] = self.native_policy.status()
            metadata["grpo_update"] = update
            metadata["native_grpo_status_after_observe"] = self.native_policy.status()

    def _reconcile_native_pending(self, history: list[dict[str, Any]]) -> None:
        if self.native_policy is None and self.native_policy_v2 is None:
            return
        by_id = {
            str(state.get("candidate_id")): state
            for state in history
            if state.get("candidate_id")
        }
        policy = self.native_policy_v2 or self.native_policy
        for sample in list(policy.pending_unobserved()):
            if not sample.candidate_id or sample.candidate_id not in by_id:
                continue
            state = by_id[sample.candidate_id]
            packets = [
                EvidencePacket(**packet)
                for packet in state.get("evidence", [])
                if isinstance(packet, dict)
            ]
            if not packets:
                continue
            if self.native_policy_v2 is not None:
                if _infrastructure_evidence(packets):
                    self.native_policy_v2.invalidate_group(
                        sample.group_id, "resume_infrastructure_failure", sample_id=sample.sample_id
                    )
                    break
                reward = float(evaluate_learning_reward(
                    self.config.performance, packets,
                    mode=str(self.config.data.get("optimizer", {}).get("learning_reward", "strict_capped")),
                )["scalar"])
                self.native_policy_v2.observe(
                    sample.group_id, sample.sample_id, sample.candidate_id, reward,
                    acceptance=state.get("performance_evaluation"),
                )
            else:
                reward = aggregate_reward(self.config.performance, packets)
                self.native_policy.observe(
                    sample.group_id, sample.action, reward, sample_id=sample.sample_id,
                )

    def update_constraints(self, redesign_request: dict[str, Any]) -> None:
        self.backend_status["last_redesign_request"] = dict(redesign_request)

    def _needs_layout_safe_repair(self) -> bool:
        request = self.backend_status.get("last_redesign_request")
        if not isinstance(request, dict):
            return False
        reasons = " ".join(str(item) for item in request.get("reasons", []))
        return "layout_verification" in reasons or "magic_drc" in reasons or "drc" in reasons.lower()

    def _needs_model_safe_repair(self) -> bool:
        request = self.backend_status.get("last_redesign_request")
        if not isinstance(request, dict):
            return False
        reasons = " ".join(str(item) for item in request.get("reasons", []))
        action = str(request.get("action", ""))
        return "sky130_model_bin_mismatch" in reasons or action == "propose_model_safe_sizing"

    def _needs_deterministic_performance_repair(self) -> bool:
        if not self.deterministic_feedback_enabled or self.episode_cls is not None or self.native_policy is not None:
            return False
        request = self.backend_status.get("last_redesign_request")
        if not isinstance(request, dict) or request.get("owner") != "sizing_optimizer":
            return False
        return str(request.get("action", "")) in {
            "repair_performance",
            "repair_post_layout_performance",
            "propose_repaired_sizing",
        }

    def _repair_metrics(self) -> list[str]:
        request = self.backend_status.get("last_redesign_request")
        if not isinstance(request, dict):
            return []
        return [
            str(item.get("metric"))
            for item in request.get("violations", [])
            if isinstance(item, dict) and item.get("metric")
        ]

    def _deterministic_performance_values(self) -> tuple[dict[str, float | int], dict[str, dict[str, float | int]]]:
        base = self.legalizer.initial_values()
        latest = self._latest_candidate_values()
        if latest is not None:
            base.update(latest)
        requested_metrics = set(self._repair_metrics())
        scale = max(0.02, min(0.5, self.deterministic_repair_scale))
        post_layout_repair = self._is_post_layout_performance_repair()
        if post_layout_repair:
            repaired = self._post_layout_performance_values(base, requested_metrics, scale)
            if repaired is not None:
                return repaired
        else:
            reachable = self._reachability_guided_values(base, requested_metrics)
            if reachable is not None:
                return reachable
            guided = self._sensitivity_guided_values(base, requested_metrics, scale)
            if guided is not None:
                return guided
        self.last_sensitivity_guidance = None
        proposed: dict[str, float | int] = dict(base)

        def adjust(predicate: Any, factor: float) -> None:
            for name, value in list(proposed.items()):
                if predicate(name):
                    proposed[name] = float(value) * factor

        if "dcgain" in requested_metrics:
            adjust(lambda name: name.endswith("_l") and not name.startswith("comp_"), 1.0 + scale * 0.5)
            adjust(
                lambda name: name.endswith("_w") and any(role in name for role in ("diff", "input", "load", "second_stage")),
                1.0 + scale * 0.5,
            )
        if requested_metrics & {"GBW", "settlingTime"}:
            adjust(
                lambda name: name.endswith("_w") and any(role in name for role in ("diff", "input", "second_stage")),
                1.0 + scale,
            )
            adjust(lambda name: "ibias" in name and "current" in name, 1.0 + scale)
            adjust(lambda name: name in {"comp_cap_nr", "comp_cap_multi"}, 1.0 - scale * 0.5)
            adjust(lambda name: name == "comp_res_series", 1.0 - scale * 0.25)
        if "phase_margin" in requested_metrics:
            adjust(lambda name: name in {"comp_cap_nr", "comp_cap_multi"}, 1.0 + scale * 0.5)
            adjust(lambda name: name == "comp_res_series", 1.0 + scale * 0.25)
        if "Power" in requested_metrics:
            adjust(lambda name: "ibias" in name and "current" in name, 1.0 - scale)
            if self.config.circuit_kind == "current_mirror" and "bias_voltage_v" in proposed:
                proposed["bias_voltage_v"] = float(proposed["bias_voltage_v"]) + 0.2 * scale
                adjust(lambda name: name.endswith("_w") and "pmos" in name, 1.0 - 0.25 * scale)
        if requested_metrics & {"mirror_error_fraction", "output_balance_error_uA"}:
            for polarity in ("nmos", "pmos"):
                for parameter in ("w", "l", "nf", "multi"):
                    reference = f"reference_{polarity}_{parameter}"
                    output = f"output_{polarity}_{parameter}"
                    if reference in proposed and output in proposed:
                        proposed[output] = proposed[reference]
        if self.config.circuit_kind == "inverter":
            if "prop_delay_s" in requested_metrics:
                adjust(lambda name: name in {"pull_down_nmos_w", "pull_up_pmos_w"}, 1.0 + scale)
            if "logic_high_v" in requested_metrics:
                adjust(lambda name: name == "pull_up_pmos_w", 1.0 + scale)
            if "logic_low_v" in requested_metrics:
                adjust(lambda name: name == "pull_down_nmos_w", 1.0 + scale)
            if "output_swing_v" in requested_metrics:
                adjust(lambda name: name in {"pull_down_nmos_w", "pull_up_pmos_w"}, 1.0 + scale * 0.5)
            if "Power" in requested_metrics:
                adjust(lambda name: name in {"pull_down_nmos_w", "pull_up_pmos_w"}, 1.0 - scale * 0.25)
        if "Active_Area" in requested_metrics:
            adjust(lambda name: name.endswith("_w") or name.endswith("_multi"), 1.0 - scale * 0.5)

        legal = self.legalizer.legalize_values(proposed)
        changes = {
            name: {"before": base[name], "after": value}
            for name, value in legal.items()
            if value != base.get(name)
        }
        if not changes and self.legalizer.variables:
            variable = self.legalizer.variables[0]
            step = variable.step or max((variable.maximum - variable.minimum) * 0.05, 1.0e-6)
            proposed[variable.name] = float(base[variable.name]) + step
            legal = self.legalizer.legalize_values(proposed)
            if legal[variable.name] != base[variable.name]:
                changes[variable.name] = {"before": base[variable.name], "after": legal[variable.name]}
        return legal, changes

    def _is_post_layout_performance_repair(self) -> bool:
        request = self.backend_status.get("last_redesign_request")
        return isinstance(request, dict) and request.get("action") == "repair_post_layout_performance"

    def _post_layout_performance_values(
        self,
        base: dict[str, float | int],
        requested_metrics: set[str],
        scale: float,
    ) -> tuple[dict[str, float | int], dict[str, dict[str, float | int]]] | None:
        """Make a conservative repair from the failed physical sizing point."""

        proposed: dict[str, float | int] = dict(base)

        def multiply(name: str, factor: float) -> None:
            if name in proposed:
                proposed[name] = float(proposed[name]) * factor

        if "phase_margin" in requested_metrics:
            multiply("comp_cap_nr", 1.0 + 2.0 * scale)
            multiply("comp_cap_multi", 1.0 + 2.0 * scale)
            multiply("comp_res_series", max(0.25, 1.0 - 3.0 * scale))
        if "dcgain" in requested_metrics:
            for name in proposed:
                if name.endswith("_l") and not name.startswith("comp_"):
                    proposed[name] = float(proposed[name]) * (1.0 + 0.5 * scale)
        if "GBW" in requested_metrics:
            multiply("diff_pair_w", 1.0 + scale)
            multiply("second_stage_nmos_w", 1.0 + scale)
            multiply("second_stage_pmos_w", 1.0 + scale)
        if "op_bias_headroom_min_v" in requested_metrics:
            multiply("ibias_current_uA", 1.0 - scale)
            multiply("bias_pmos_w", 1.0 + scale)
        if "Power" in requested_metrics and self.config.circuit_kind == "current_mirror":
            if "bias_voltage_v" in proposed:
                proposed["bias_voltage_v"] = float(proposed["bias_voltage_v"]) + 0.2 * scale
            for name in proposed:
                if name.endswith("_w") and "pmos" in name:
                    proposed[name] = float(proposed[name]) * (1.0 - 0.25 * scale)
        if requested_metrics & {"mirror_error_fraction", "output_balance_error_uA"}:
            for polarity in ("nmos", "pmos"):
                for parameter in ("w", "l", "nf", "multi"):
                    reference = f"reference_{polarity}_{parameter}"
                    output = f"output_{polarity}_{parameter}"
                    if reference in proposed and output in proposed:
                        proposed[output] = proposed[reference]
        if self.config.circuit_kind == "inverter":
            if "prop_delay_s" in requested_metrics:
                multiply("pull_down_nmos_w", 1.0 + scale)
                multiply("pull_up_pmos_w", 1.0 + scale)
            if "logic_high_v" in requested_metrics:
                multiply("pull_up_pmos_w", 1.0 + scale)
            if "logic_low_v" in requested_metrics:
                multiply("pull_down_nmos_w", 1.0 + scale)
            if "output_swing_v" in requested_metrics:
                multiply("pull_down_nmos_w", 1.0 + 0.5 * scale)
                multiply("pull_up_pmos_w", 1.0 + 0.5 * scale)
            if "Power" in requested_metrics:
                multiply("pull_down_nmos_w", 1.0 - 0.25 * scale)
                multiply("pull_up_pmos_w", 1.0 - 0.25 * scale)

        legal = self.legalizer.legalize_values(proposed)
        changes = {
            name: {"before": base[name], "after": value}
            for name, value in legal.items()
            if value != base.get(name)
        }
        if not changes:
            return None
        self.last_sensitivity_guidance = {
            "source": "post_layout_deterministic_repair",
            "requested_metrics": sorted(requested_metrics),
            "policy": {
                "phase_margin": "increase_compensation_capacitance_and_reduce_series_resistance",
                "dcgain": "increase_mos_channel_lengths",
                "GBW": "increase_input_and_second_stage_widths",
                "op_bias_headroom_min_v": "reduce_bias_current_and_increase_bias_device_width",
            },
        }
        return legal, changes

    def _reachability_guided_values(
        self,
        base: dict[str, float | int],
        requested_metrics: set[str],
    ) -> tuple[dict[str, float | int], dict[str, dict[str, float | int]]] | None:
        report_path = self.config.run_dir / "measurement_audit" / "reachability" / "reachability_report.json"
        if not report_path.is_file():
            return None
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        objective = str(report.get("objective_metric", ""))
        if objective not in requested_metrics or report.get("classification") != "target_reached":
            return None
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        if required_contract and report.get("measurement_contract") != required_contract:
            return None
        best = report.get("best_feasible_point")
        values = best.get("values") if isinstance(best, dict) else None
        if not isinstance(values, dict):
            return None
        legal = self.legalizer.legalize_values(values)
        changes = {
            name: {"before": base[name], "after": value}
            for name, value in legal.items()
            if value != base.get(name)
        }
        if not changes:
            return None
        self.last_sensitivity_guidance = {
            "source": "reachability_target_reached",
            "report": str(report_path),
            "measurement_contract": report.get("measurement_contract"),
            "objective_metric": objective,
            "objective_target": report.get("objective_target"),
            "best_candidate": best.get("candidate_id"),
            "best_metrics": best.get("metrics"),
        }
        return legal, changes

    def _sensitivity_guided_values(
        self,
        base: dict[str, float | int],
        requested_metrics: set[str],
        scale: float,
    ) -> tuple[dict[str, float | int], dict[str, dict[str, float | int]]] | None:
        report_path = self.config.run_dir / "measurement_audit" / "sensitivity_report.json"
        if not report_path.is_file() or not requested_metrics:
            return None
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        if required_contract and report.get("measurement_contract") != required_contract:
            return None

        decisions: dict[str, dict[str, Any]] = {}
        rows = [row for row in report.get("sensitivities", []) if isinstance(row, dict)]
        for metric in requested_metrics:
            choices: list[tuple[float, str, int, float]] = []
            for row in rows:
                variable = str(row.get("variable", ""))
                if variable not in self.legalizer.by_name:
                    continue
                metric_data = (row.get("metrics") or {}).get(metric)
                if not isinstance(metric_data, dict):
                    continue
                effect = metric_data.get("increase_effect")
                elasticity = metric_data.get("elasticity")
                if effect not in {"improves", "worsens"} or not isinstance(elasticity, (int, float)):
                    continue
                direction = 1 if effect == "improves" else -1
                sizing_variable = self.legalizer.by_name[variable]
                current_value = float(base[variable])
                if direction > 0 and current_value >= sizing_variable.maximum:
                    continue
                if direction < 0 and current_value <= sizing_variable.minimum:
                    continue
                utility = abs(float(elasticity))
                area_data = (row.get("metrics") or {}).get("Active_Area", {})
                area_effect = area_data.get("increase_effect") if isinstance(area_data, dict) else None
                if (direction > 0 and area_effect == "worsens") or (
                    direction < 0 and area_effect == "improves"
                ):
                    utility *= 0.5
                choices.append((utility, variable, direction, float(elasticity)))
            if not choices:
                continue
            utility, variable, direction, elasticity = max(choices)
            current = decisions.setdefault(
                variable,
                {"direction_score": 0.0, "metrics": [], "utility": 0.0},
            )
            current["direction_score"] += direction * utility
            current["utility"] += utility
            current["metrics"].append({"metric": metric, "elasticity": elasticity})

        if not decisions:
            return None
        proposed = dict(base)
        for name, decision in decisions.items():
            variable = self.legalizer.by_name[name]
            direction = 1.0 if decision["direction_score"] >= 0 else -1.0
            current = float(base[name])
            delta = max(abs(current) * scale * 0.5, variable.step or 0.0)
            if delta <= 0:
                delta = (variable.maximum - variable.minimum) * scale * 0.05
            proposed[name] = current + direction * delta
            decision["direction"] = "increase" if direction > 0 else "decrease"

        legal = self.legalizer.legalize_values(proposed)
        changes = {
            name: {"before": base[name], "after": value}
            for name, value in legal.items()
            if value != base.get(name)
        }
        if not changes:
            return None
        self.last_sensitivity_guidance = {
            "report": str(report_path),
            "measurement_contract": report.get("measurement_contract"),
            "decisions": decisions,
        }
        return legal, changes

    def _latest_candidate_values(self) -> dict[str, float | int] | None:
        for state in reversed(self.observed):
            values = state.get("values")
            if isinstance(values, dict):
                return self.legalizer.legalize_values(values)
        for state in reversed(self.history):
            values = state.get("values")
            if isinstance(values, dict):
                return self.legalizer.legalize_values(values)
        if self.seed_values:
            return dict(self.seed_values[-1])
        return None

    def _latest_candidate_id(self) -> str | None:
        for state in reversed([*self.history, *self.observed]):
            if state.get("candidate_id"):
                return str(state["candidate_id"])
        return None

    def _model_safe_values(self) -> dict[str, float | int]:
        base = self.legalizer.initial_values()
        best = self._best_observed_values()
        if best is not None:
            base.update(best)
        elif self.seed_values:
            base.update(self.seed_values[-1])
        base.update(self.model_safe_repair_values)
        return self.legalizer.legalize_values(base)

    @staticmethod
    def _latest_redesign_request(history: list[dict[str, Any]]) -> dict[str, Any] | None:
        for state in reversed(history):
            request = state.get("redesign_request")
            if isinstance(request, dict):
                return request
        return None

    def warm_start(self, candidate_seeds: list[dict[str, Any]]) -> None:
        for seed in candidate_seeds:
            values = seed.get("values")
            if isinstance(values, dict):
                self.seed_values.append(self.legalizer.legalize_values(values))

    def prepare_long_training_interface(self, archive_dir: Path, steps: int = 300) -> dict[str, Any]:
        archive_dir.mkdir(parents=True, exist_ok=True)
        entrypoint = self.config.analog_gym_root / "main_AMP_grpo.py"
        warm_start_bank = archive_dir / "warm_start_bank.json"
        feedback_dataset = archive_dir / "proxy_feedback_dataset.jsonl"
        manifest_path = archive_dir / "grpo_warm_start_training_manifest.json"
        powershell_script = archive_dir / "run_grpo_warm_start_training.ps1"
        bash_script = archive_dir / "run_grpo_warm_start_training.sh"
        command = f"python {entrypoint.name}"
        manifest = {
            "design_id": self.config.design_id,
            "top_cell": self.config.top_cell,
            "analog_gym_root": str(self.config.analog_gym_root),
            "entrypoint": str(entrypoint),
            "requested_steps": int(steps),
            "warm_start_bank": str(warm_start_bank),
            "proxy_feedback_dataset": str(feedback_dataset),
            "backend_status": dict(self.backend_status),
            "status": "prepared_not_executed",
            "suggested_command": command,
            "environment": {
                "ANALOG_HARNESS_WARM_START_BANK": str(warm_start_bank),
                "ANALOG_HARNESS_PROXY_FEEDBACK_DATASET": str(feedback_dataset),
                "ANALOG_HARNESS_REQUESTED_STEPS": str(int(steps)),
                "ANALOG_HARNESS_DESIGN_ID": self.config.design_id,
            },
            "notes": [
                "This interface intentionally does not start long training.",
                "AnalogGym main_AMP_grpo.py currently owns its internal QUICK_CONFIG; use this manifest as the warm-start contract for a long-run wrapper or future AnalogGym patch.",
            ],
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        powershell_script.write_text(
            "\n".join(
                [
                    "$ErrorActionPreference = 'Stop'",
                    f"Set-Location -LiteralPath {json.dumps(str(self.config.analog_gym_root))}",
                    f"$env:ANALOG_HARNESS_WARM_START_BANK = {json.dumps(str(warm_start_bank))}",
                    f"$env:ANALOG_HARNESS_PROXY_FEEDBACK_DATASET = {json.dumps(str(feedback_dataset))}",
                    f"$env:ANALOG_HARNESS_REQUESTED_STEPS = {json.dumps(str(int(steps)))}",
                    f"$env:ANALOG_HARNESS_DESIGN_ID = {json.dumps(self.config.design_id)}",
                    "python main_AMP_grpo.py",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        bash_script.write_text(
            "\n".join(
                [
                    "#!/usr/bin/env bash",
                    "set -euo pipefail",
                    f"cd {json.dumps(str(self.config.analog_gym_root))}",
                    f"export ANALOG_HARNESS_WARM_START_BANK={json.dumps(str(warm_start_bank))}",
                    f"export ANALOG_HARNESS_PROXY_FEEDBACK_DATASET={json.dumps(str(feedback_dataset))}",
                    f"export ANALOG_HARNESS_REQUESTED_STEPS={json.dumps(str(int(steps)))}",
                    f"export ANALOG_HARNESS_DESIGN_ID={json.dumps(self.config.design_id)}",
                    "python main_AMP_grpo.py",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        manifest["manifest"] = str(manifest_path)
        manifest["powershell_script"] = str(powershell_script)
        manifest["bash_script"] = str(bash_script)
        return manifest

    def _base_normalized(self) -> list[float]:
        best_values = self._best_observed_values()
        if best_values is not None:
            return self.legalizer.values_to_normalized(best_values)
        if self.seed_values:
            return self.legalizer.values_to_normalized(self.seed_values[-1])
        return self.legalizer.initial_normalized()

    def _native_initial_normalized(self) -> list[float]:
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        candidates = [
            state
            for state in self.history
            if isinstance(state.get("values"), dict)
            and (
                not required_contract
                or (state.get("performance_evaluation") or {}).get("measurement_contract")
                == required_contract
            )
        ]
        feasible = [state for state in candidates if state.get("performance_feasible") is True]
        physical = [state for state in candidates if state.get("closure_level") == "L6_post_layout_pvt"]
        pool = feasible or physical or candidates
        if pool:
            selected = max(
                pool,
                key=lambda state: (
                    float(state.get("reward")) if isinstance(state.get("reward"), (int, float)) else -1.0e9
                ),
            )
            return self.legalizer.values_to_normalized(selected["values"])
        if self.seed_values:
            return self.legalizer.values_to_normalized(self.seed_values[-1])
        return self.legalizer.initial_normalized()

    def _best_observed_values(self) -> dict[str, float | int] | None:
        best_state: dict[str, Any] | None = None
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        for state in [*self.history, *self.observed]:
            values = state.get("values")
            if not isinstance(values, dict):
                continue
            if best_state is None or candidate_priority(
                state, required_contract
            ) > candidate_priority(best_state, required_contract):
                best_state = state
        values = None if best_state is None else best_state.get("values")
        return values if isinstance(values, dict) else None

    def _best_layout_safe_values(self) -> dict[str, float | int] | None:
        state = self._best_layout_safe_state()
        values = None if state is None else state.get("values")
        return self.legalizer.legalize_values(values) if isinstance(values, dict) else None

    def _best_layout_safe_state(self) -> dict[str, Any] | None:
        best_state: dict[str, Any] | None = None
        required_contract = str(self.config.data.get("simulation", {}).get("measurement_contract", ""))
        for state in [*self.history, *self.observed]:
            values = state.get("values")
            if not isinstance(values, dict) or not _state_has_physical_closure(state):
                continue
            if best_state is None or candidate_priority(
                state, required_contract
            ) > candidate_priority(best_state, required_contract):
                best_state = state
        return best_state

    def _layout_repair_values(self) -> tuple[dict[str, float | int], dict[str, Any]]:
        safe_state = self._best_layout_safe_state()
        safe_values = self._best_layout_safe_values() or self.legalizer.initial_values()
        failed_values = self._latest_candidate_values()
        factor = self.layout_repair_interpolation if isinstance(failed_values, dict) else 0.0
        proposed = dict(safe_values)
        if factor > 0.0 and isinstance(failed_values, dict):
            for name, safe_value in safe_values.items():
                failed_value = failed_values.get(name)
                if isinstance(safe_value, (int, float)) and isinstance(failed_value, (int, float)):
                    proposed[name] = float(safe_value) + factor * (float(failed_value) - float(safe_value))
        values = self.legalizer.legalize_values(proposed)
        return values, {
            "layout_safe_candidate": None if safe_state is None else safe_state.get("candidate_id"),
            "layout_repair_interpolation": factor,
            "layout_failed_candidate": self._latest_candidate_id(),
        }


def flatten_evidence(evidence: list[EvidencePacket]) -> dict[str, Any]:
    merged: dict[str, Any] = {
        "verification_mask": {},
        "verification_native_pass_mask": {},
        "verification_status_mask": {},
        "verification_scope_mask": {},
        "post_layout_metrics": {},
    }
    for packet in evidence:
        merged[f"{packet.stage}_status"] = packet.status
        merged["verification_mask"][packet.fidelity] = _evidence_status_is_positive(packet)
        merged["verification_native_pass_mask"][packet.fidelity] = packet.status == "pass"
        merged["verification_status_mask"][packet.fidelity] = packet.status
        merged["verification_scope_mask"][packet.fidelity] = packet.verification_scope
        merged.update(packet.metrics)
        for key, value in packet.metrics.items():
            merged[f"{packet.stage}_{key}"] = value
        if packet.stage in {"post_sim", "pvt_sim"}:
            merged["post_layout_metrics"][packet.stage] = dict(packet.metrics)
        for key, value in packet.physical_feedback.items():
            merged[f"physical_{key}"] = value
    merged["closure_level"] = closure_level_from_evidence(evidence)
    return merged


def _state_has_physical_closure(state: dict[str, Any]) -> bool:
    if str(state.get("closure_level")) in {
        "L4_layout_verified_mos_only",
        "L5_post_layout_nominal",
        "L6_post_layout_pvt",
    }:
        return True
    verification = state.get("verification_mask") or {}
    return verification.get("E2") is True


def _evidence_status_is_positive(packet: EvidencePacket) -> bool:
    if packet.status == "pass":
        return True
    if packet.status in SCOPED_POSITIVE_EVIDENCE_STATUSES:
        return str(packet.verification_scope).startswith("formal_passive_abstraction")
    return False


def closure_level_from_evidence(evidence: list[EvidencePacket]) -> str:
    statuses = {packet.stage: packet.status for packet in evidence}
    invalid_post_geometry = any(
        packet.stage == "post_sim"
        and packet.physical_feedback.get("postlayout_mos_geometry_status") == "mismatch"
        for packet in evidence
    )
    if invalid_post_geometry:
        layout = next((packet for packet in evidence if packet.stage == "layout_verification"), None)
        return "L4_layout_verified_mos_only" if layout and layout.status == "pass" else "L1_pre_layout_nominal"
    if statuses.get("pvt_sim") == "pass":
        return "L6_post_layout_pvt"
    if statuses.get("post_sim") == "pass":
        return "L5_post_layout_nominal"
    layout = next((packet for packet in evidence if packet.stage == "layout_verification"), None)
    if layout and layout.status == "pass":
        return "L4_layout_verified_mos_only"
    if statuses.get("pre_pvt_sim") == "pass":
        return "L2_pre_layout_pvt"
    if statuses.get("pre_sim") in {"pass", "proxy_fallback"}:
        return "L1_pre_layout_nominal"
    return "L0_candidate_generated"


def aggregate_reward(performance_contract: dict[str, Any], evidence: list[EvidencePacket]) -> float:
    return float(evaluate_performance_reward(performance_contract, evidence)["scalar"])


def _configured_blocks(raw: Any, variable_names: list[str]) -> dict[str, list[int]]:
    if not isinstance(raw, dict):
        raise ValueError("optimizer.grpo_blocks must map block names to variable-name lists")
    by_name = {name: index for index, name in enumerate(variable_names)}
    blocks: dict[str, list[int]] = {}
    for block, names in raw.items():
        if not isinstance(names, list) or any(name not in by_name for name in names):
            raise ValueError(f"native GRPO v2 block contains unknown variables: {block}")
        blocks[str(block)] = [by_name[name] for name in names]
    return blocks


def _infrastructure_evidence(evidence: list[EvidencePacket]) -> bool:
    for packet in evidence:
        feedback = packet.physical_feedback or {}
        category = str(feedback.get("ngspice_failure_category") or "").lower()
        if (
            feedback.get("runtime_failure")
            or feedback.get("ngspice_failure_owner") == "eda_runtime"
            or "parse" in category
            or packet.status in {"runtime_failure", "infrastructure_failure"}
        ):
            return True
    return False
