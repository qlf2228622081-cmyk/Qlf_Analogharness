"""Optimizer metadata schema and reproducible migration helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DETERMINISTIC_MODES = {
    "model_safe_sizing_repair",
    "deterministic_performance_repair",
    "layout_safe_sizing_repair",
}


def classify_backend(metadata: dict[str, Any], requested_backend: str) -> str:
    mode = str(metadata.get("proposal_mode", ""))
    status = metadata.get("backend_status", {})
    imported = bool(status.get("imported_grpo")) if isinstance(status, dict) else False
    if mode in DETERMINISTIC_MODES or requested_backend == "deterministic_fallback":
        return "deterministic_fallback"
    if requested_backend in {"native_grpo", "native_grpo_v2"} and bool(
        status.get("native_grpo_ready") or status.get("native_grpo_v2_ready")
    ):
        return "grpo_online"
    if requested_backend == "auto" and status.get("auto_selected_backend") == "random_local_search":
        return "random_local_search"
    if not imported:
        return "random"
    return "grpo_trained" if metadata.get("checkpoint") else "grpo_demo"


def complete_metadata(
    metadata: dict[str, Any],
    *,
    requested_backend: str,
    backend_version: str,
    checkpoint: str | None,
    mark_backfilled: bool = False,
) -> dict[str, Any]:
    result = dict(metadata)
    result["checkpoint"] = checkpoint
    actual = classify_backend(result, requested_backend)
    requested_grpo = requested_backend in {
        "analoggym_grpo", "grpo_demo", "grpo_trained", "native_grpo", "native_grpo_v2"
    }
    fallback = requested_grpo and actual not in {"grpo_demo", "grpo_trained", "grpo_online"}
    status = result.get("backend_status", {})
    reason = None
    if fallback:
        reason = status.get("import_error") if isinstance(status, dict) else None
        reason = reason or f"proposal mode {result.get('proposal_mode')} selected {actual}"
    result.update(
        {
            "optimizer_backend": actual,
            "requested_optimizer_backend": requested_backend,
            "backend_version": backend_version,
            "checkpoint": checkpoint,
            "fallback_occurred": fallback,
            "fallback_reason": reason,
        }
    )
    if mark_backfilled:
        result["metadata_backfilled_from_existing_proposal"] = True
    return result


def backfill_states(
    root: Path,
    *,
    requested_backend: str,
    backend_version: str,
    checkpoint: str | None = None,
) -> int:
    changed = 0
    for state_path in sorted(root.rglob("state.json")):
        state = json.loads(state_path.read_text(encoding="utf-8"))
        metadata = state.get("optimizer_metadata")
        if not isinstance(metadata, dict) or "optimizer_backend" in metadata:
            continue
        state["optimizer_metadata"] = complete_metadata(
            metadata,
            requested_backend=requested_backend,
            backend_version=backend_version,
            checkpoint=checkpoint,
            mark_backfilled=True,
        )
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        changed += 1
    return changed
