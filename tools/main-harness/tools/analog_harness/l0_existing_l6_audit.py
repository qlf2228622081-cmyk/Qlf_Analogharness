#!/usr/bin/env python3
"""Backfill L0 ingest-contract evidence for existing L6 PCS state files."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "analog_harness.l0_existing_l6_audit.v1"
RECORD_SCHEMA_VERSION = "analog_harness.l0_ingest_contract_record.v1"
L0_CLOSURE_LEVEL = "L0_ingest_contract_checked"
L6_CLOSURE_LEVEL = "L6_post_layout_pvt"


def audit_existing_l6_states(root: Path) -> dict[str, Any]:
    root = root.resolve()
    records = []
    for state_path in sorted(root.glob("**/state.json")):
        state = _load_json(state_path)
        if not isinstance(state, dict) or state.get("closure_level") != L6_CLOSURE_LEVEL:
            continue
        records.append(_record_for_l6_state(root, state_path, state))
    status_counts = Counter(record["evidence"][0]["status"] for record in records)
    design_counts = Counter(record["design_id"] for record in records)
    return {
        "schema_version": SCHEMA_VERSION,
        "root": str(root),
        "counts": {
            "l6_states": len(records),
            "l0_pass": status_counts["pass"],
            "l0_warn": status_counts["warn"],
            "designs": len(design_counts),
        },
        "design_counts": dict(sorted(design_counts.items())),
        "records": records,
        "notes": [
            "This audit does not rerun layout, DRC, LVS, PEX, or simulation.",
            "It backfills an L0 ingest-contract record for state files that already reached L6_post_layout_pvt.",
            "historical_l6_state_backfill records are weaker than source_state_contract records because old runs predate the formal L0 source-state schema.",
        ],
    }


def write_l0_existing_l6_audit(audit: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_dir / "l0_ingest_contract_records.jsonl"
    summary_json_path = output_dir / "l0_ingest_contract_summary.json"
    summary_md_path = output_dir / "l0_ingest_contract_summary.md"
    jsonl_path.write_text(
        "".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in audit["records"]),
        encoding="utf-8",
    )
    summary_json_path.write_text(
        json.dumps({key: value for key, value in audit.items() if key != "records"}, ensure_ascii=False, indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )
    summary_md_path.write_text(_render_markdown(audit), encoding="utf-8")
    return {
        "jsonl": str(jsonl_path),
        "summary_json": str(summary_json_path),
        "summary_md": str(summary_md_path),
    }


def _record_for_l6_state(root: Path, state_path: Path, state: dict[str, Any]) -> dict[str, Any]:
    evidence = state.get("evidence") if isinstance(state.get("evidence"), list) else []
    optimizer_metadata = state.get("optimizer_metadata") if isinstance(state.get("optimizer_metadata"), dict) else {}
    source_metadata = (
        optimizer_metadata.get("source_optimizer_metadata")
        if isinstance(optimizer_metadata.get("source_optimizer_metadata"), dict)
        else {}
    )
    source_state_path = optimizer_metadata.get("source_state")
    source_state = _load_json(_resolve_existing_path(source_state_path, root)) if source_state_path else None
    if not isinstance(source_state, dict):
        source_state = {}

    source_state_evidence = source_state.get("evidence") if isinstance(source_state.get("evidence"), list) else []
    has_formal_l0_source_state = source_state.get("closure_level") == L0_CLOSURE_LEVEL or any(
        item.get("stage") == "ingest_contract_check" for item in source_state_evidence if isinstance(item, dict)
    )

    config_path = _resolve_existing_path(_nested_get(state, ["artifacts", "config"]), root)
    raw_pex_path = _resolve_existing_path(_raw_pex_from_evidence(evidence), root)
    design_id = str(state.get("design_id") or source_state.get("design_id") or "")
    top_cell = str(state.get("top_cell") or source_state.get("top_cell") or design_id)
    candidate_id = str(state.get("candidate_id") or state_path.parent.name)
    action_names = _first_list(
        source_metadata.get("action_names"),
        _nested_get(source_state, ["optimizer_metadata", "action_names"]),
    )
    action_normalized = state.get("action_normalized") if isinstance(state.get("action_normalized"), list) else []
    action_count = len(action_names) if action_names else len(action_normalized)
    complete_sizing_count = _first_int(
        source_metadata.get("complete_sizing_count"),
        _nested_get(source_state, ["optimizer_metadata", "complete_sizing_count"]),
        len(state.get("assignments", {})) if isinstance(state.get("assignments"), dict) else None,
    )
    provided_sizing_count = _first_int(
        source_metadata.get("provided_sizing_count"),
        _nested_get(source_state, ["optimizer_metadata", "provided_sizing_count"]),
        complete_sizing_count,
    )

    required_ok = bool(design_id and candidate_id and _has_any_stage(evidence, ["pvt_sim", "post_layout_pvt_sim"]))
    status = "pass" if required_ok else "warn"
    source_contract_class = "source_state_contract" if has_formal_l0_source_state else "historical_l6_state_backfill"
    metrics = {
        "closure_level": L0_CLOSURE_LEVEL,
        "source_contract_class": source_contract_class,
        "source_type": source_metadata.get("source_type") or _nested_get(source_state, ["optimizer_metadata", "source_type"]) or state.get("optimizer_source") or "historical_pcs_l6_state",
        "target_design_id": design_id,
        "top_cell": top_cell,
        "source_candidate_id": source_metadata.get("source_candidate") or optimizer_metadata.get("source_candidate") or candidate_id,
        "parent_candidate_id": source_metadata.get("parent_candidate_id") or _nested_get(source_state, ["optimizer_metadata", "parent_candidate_id"]),
        "mapping_contract": source_metadata.get("mapping_contract") or _nested_get(source_state, ["optimizer_metadata", "provenance", "mapping_contract"]),
        "provided_sizing_count": provided_sizing_count,
        "complete_sizing_count": complete_sizing_count,
        "action_name_count": action_count,
        "state_sha256": _sha256(state_path),
        "source_state_path": str(source_state_path) if source_state_path else None,
        "source_state_sha256": _sha256(_resolve_existing_path(source_state_path, root)) if source_state_path else None,
        "config_path": str(config_path) if config_path else None,
        "config_sha256": _sha256(config_path) if config_path else None,
        "raw_pex_path": str(raw_pex_path) if raw_pex_path else None,
        "raw_pex_sha256": _sha256(raw_pex_path) if raw_pex_path else None,
        "l6_stage_count": len(evidence),
        "has_layout_verification": _has_stage(evidence, "layout_verification"),
        "has_post_layout_pvt": _has_any_stage(evidence, ["pvt_sim", "post_layout_pvt_sim"]),
        "performance_feasible": state.get("performance_feasible"),
    }
    return {
        "schema_version": RECORD_SCHEMA_VERSION,
        "sample_id": _sample_id(root, state_path),
        "candidate_id": candidate_id,
        "design_id": design_id,
        "top_cell": top_cell,
        "state_path": str(state_path),
        "closure_level": L0_CLOSURE_LEVEL,
        "l6_closure_level": state.get("closure_level"),
        "evidence": [
            {
                "stage": "ingest_contract_check",
                "status": status,
                "metrics": metrics,
            }
        ],
    }


def _load_json(path: Path | None) -> Any:
    if path is None or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _resolve_existing_path(raw: Any, root: Path) -> Path | None:
    if not raw:
        return None
    path = Path(str(raw))
    if path.is_file():
        return path
    if not path.is_absolute():
        candidate = root / path
        if candidate.is_file():
            return candidate
    marker = "generated/analog_harness/"
    text = str(raw)
    if marker in text:
        suffix = text.split(marker, 1)[1]
        for parent in [root, *root.parents]:
            candidate = parent / marker / suffix
            if candidate.is_file():
                return candidate
    return None


def _raw_pex_from_evidence(evidence: list[Any]) -> str | None:
    for item in evidence:
        if not isinstance(item, dict):
            continue
        artifacts = item.get("artifacts") if isinstance(item.get("artifacts"), dict) else {}
        raw = artifacts.get("raw_extracted_netlist") or artifacts.get("raw_pex_spice")
        if raw:
            return str(raw)
    return None


def _nested_get(mapping: Any, keys: list[str]) -> Any:
    current = mapping
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _has_stage(evidence: list[Any], stage: str) -> bool:
    return any(isinstance(item, dict) and item.get("stage") == stage and item.get("status") == "pass" for item in evidence)


def _has_any_stage(evidence: list[Any], stages: list[str]) -> bool:
    return any(_has_stage(evidence, stage) for stage in stages)


def _first_list(*values: Any) -> list[Any]:
    for value in values:
        if isinstance(value, list):
            return value
    return []


def _first_int(*values: Any) -> int | None:
    for value in values:
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def _sha256(path: Path | None) -> str | None:
    if path is None or not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sample_id(root: Path, state_path: Path) -> str:
    try:
        relative = state_path.relative_to(root)
    except ValueError:
        relative = state_path
    stem = str(relative.parent).replace("/", "__")
    return f"{stem}__{_sha256(state_path)[:12]}"


def _render_markdown(audit: dict[str, Any]) -> str:
    counts = audit["counts"]
    lines = [
        "# Existing L6 L0 Ingest Contract Audit",
        "",
        f"- L6 state files: `{counts['l6_states']}`",
        f"- L0 pass: `{counts['l0_pass']}`",
        f"- L0 warn: `{counts['l0_warn']}`",
        f"- Designs: `{counts['designs']}`",
        "",
        "## Design counts",
        "",
        "| design_id | L6 states |",
        "|---|---:|",
    ]
    for design_id, count in audit["design_counts"].items():
        lines.append(f"| `{design_id}` | {count} |")
    lines.extend(
        [
            "",
            "## Records",
            "",
            "| design_id | candidate_id | source_contract_class | L0 status | state_path |",
            "|---|---|---|---|---|",
        ]
    )
    for record in audit["records"]:
        evidence = record["evidence"][0]
        metrics = evidence["metrics"]
        lines.append(
            f"| `{record['design_id']}` | `{record['candidate_id']}` | "
            f"`{metrics['source_contract_class']}` | `{evidence['status']}` | `{record['state_path']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("generated/analog_harness"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    audit = audit_existing_l6_states(args.root)
    outputs = write_l0_existing_l6_audit(audit, args.output_dir)
    print(json.dumps({"status": "pass", "counts": audit["counts"], "outputs": outputs}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
