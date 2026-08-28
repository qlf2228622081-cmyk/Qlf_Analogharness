#!/usr/bin/env python3
"""Audit GRPO-to-PCS admission results."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


SCHEMA_VERSION = "analog_harness.grpo_admission_audit.v1"


def audit_grpo_admission(admission_dir: Path) -> dict[str, Any]:
    admission_dir = admission_dir.resolve()
    replayable = _load_replayable_candidates(admission_dir / "replayable_sizing_manifest.yaml")
    invalid = _load_invalid_labels(admission_dir / "physical_closure_failure_labels.jsonl")
    records: list[dict[str, Any]] = []
    for label in invalid:
        records.append(
            {
                "candidate_id": label["candidate_id"],
                "admission_status": "l0_invalid_sizing",
                "admitted_to_pex_graph_dataset": False,
                "closure_level": label.get("closure_level"),
                "failure_stage": label.get("failure_stage"),
                "failure_reason": label.get("failure_reason"),
                "raw_pex_path": None,
                "raw_pex_sha256": None,
                "source": "physical_closure_failure_labels",
            }
        )
    for candidate in replayable:
        records.append(_audit_replayable_candidate(admission_dir, candidate))
    counts = Counter(record["admission_status"] for record in records)
    return {
        "schema_version": SCHEMA_VERSION,
        "admission_dir": str(admission_dir),
        "counts": {
            "records": len(records),
            "l0_invalid": counts["l0_invalid_sizing"],
            "pending_replay": counts["pending_replay"],
            "replay_failed_or_incomplete": counts["replay_failed_or_incomplete"],
            "admitted_graph_samples": counts["admitted_raw_pex_graph"],
        },
        "records": records,
        "notes": [
            "Only admitted_raw_pex_graph records may enter parasitic graph training datasets.",
            "performance_feasible is metadata and is not used as this admission gate.",
        ],
    }


def write_grpo_admission_audit(audit: dict[str, Any], output_dir: Path) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "admission_summary.json"
    md_path = output_dir / "admission_summary.md"
    failure_path = output_dir / "physical_closure_failure_labels.merged.jsonl"
    json_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(_render_markdown(audit), encoding="utf-8")
    failure_path.write_text(
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            for record in audit["records"]
            if not record["admitted_to_pex_graph_dataset"]
        ),
        encoding="utf-8",
    )
    return {
        "json": str(json_path),
        "markdown": str(md_path),
        "failure_labels": str(failure_path),
    }


def _audit_replayable_candidate(admission_dir: Path, candidate: dict[str, Any]) -> dict[str, Any]:
    candidate_id = str(candidate["candidate_id"])
    summary_path = admission_dir / "replay_runs" / candidate_id / "summary.json"
    if not summary_path.is_file():
        return {
            "candidate_id": candidate_id,
            "admission_status": "pending_replay",
            "admitted_to_pex_graph_dataset": False,
            "closure_level": None,
            "failure_stage": "pcs_replay",
            "failure_reason": "replay summary.json not found",
            "raw_pex_path": None,
            "raw_pex_sha256": None,
            "source": "replayable_manifest",
        }
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    raw_pex_path = summary.get("best_raw_pex_spice") or summary.get("raw_pex_path")
    raw_pex = Path(str(raw_pex_path)) if raw_pex_path else None
    closure_level = summary.get("best_closure_level") or summary.get("closure_level")
    drc_clean = summary.get("best_magic_drc_count") == 0 or summary.get("drc_count") == 0
    lvs_match = summary.get("best_connectivity_lvs_match") is True or summary.get("lvs_match") is True
    raw_ok = bool(raw_pex and raw_pex.is_file() and raw_pex.stat().st_size > 0)
    sha = summary.get("best_raw_pex_sha256") or (_sha256(raw_pex) if raw_ok else None)
    admitted = closure_level == "L6_post_layout_pvt" and drc_clean and lvs_match and raw_ok and bool(sha)
    if admitted:
        status = "admitted_raw_pex_graph"
        failure_stage = None
        failure_reason = None
    else:
        status = "replay_failed_or_incomplete"
        failure_stage = _failure_stage(closure_level, drc_clean, lvs_match, raw_ok)
        failure_reason = f"closure_level={closure_level}, drc_clean={drc_clean}, lvs_match={lvs_match}, raw_pex_available={raw_ok}"
    return {
        "candidate_id": candidate_id,
        "admission_status": status,
        "admitted_to_pex_graph_dataset": admitted,
        "closure_level": closure_level,
        "failure_stage": failure_stage,
        "failure_category": summary.get("failure_category"),
        "replay_failure_stage": summary.get("failure_stage"),
        "failure_reason": failure_reason,
        "raw_pex_path": str(raw_pex) if raw_pex else None,
        "raw_pex_sha256": sha,
        "pex_cap_count": summary.get("best_pex_cap_count"),
        "pex_total_cap_ff": summary.get("best_pex_total_cap_ff"),
        "m12_m": summary.get("m12_m"),
        "source_run_dir": summary.get("source_run_dir"),
        "action_space_contract_id": summary.get("action_space_contract_id"),
        "summary_path": str(summary_path),
        "source": "replay_summary",
    }


def _load_replayable_candidates(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return []
    candidates = data.get("candidates", [])
    return candidates if isinstance(candidates, list) else []


def _load_invalid_labels(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    labels = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            labels.append(json.loads(line))
    return labels


def _failure_stage(closure_level: Any, drc_clean: bool, lvs_match: bool, raw_ok: bool) -> str:
    if closure_level != "L6_post_layout_pvt":
        return "pcs_replay_closure"
    if not drc_clean:
        return "magic_drc"
    if not lvs_match:
        return "netgen_lvs"
    if not raw_ok:
        return "raw_pex"
    return "admission_contract"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _render_markdown(audit: dict[str, Any]) -> str:
    counts = audit["counts"]
    lines = [
        "# GRPO Admission Summary",
        "",
        f"- Records: `{counts['records']}`",
        f"- L0 invalid sizing: `{counts['l0_invalid']}`",
        f"- Pending replay: `{counts['pending_replay']}`",
        f"- Replay failed/incomplete: `{counts['replay_failed_or_incomplete']}`",
        f"- Admitted raw-PEX graph samples: `{counts['admitted_graph_samples']}`",
        "",
        "| candidate_id | status | closure_level | M12.M | failure_category | failure_stage | reason |",
        "|---|---|---|---:|---|---|---|",
    ]
    for record in audit["records"]:
        lines.append(
            f"| `{record['candidate_id']}` | `{record['admission_status']}` | "
            f"`{record.get('closure_level')}` | {record.get('m12_m') or ''} | "
            f"`{record.get('failure_category')}` | `{record.get('failure_stage')}` | "
            f"{record.get('failure_reason') or ''} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admission-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    audit = audit_grpo_admission(args.admission_dir)
    output_dir = args.output_dir or args.admission_dir
    outputs = write_grpo_admission_audit(audit, output_dir)
    print(json.dumps({"status": "pass", "counts": audit["counts"], "outputs": outputs}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
