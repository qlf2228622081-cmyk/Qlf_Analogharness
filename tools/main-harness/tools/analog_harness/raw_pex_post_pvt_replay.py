"""Replay post-layout simulation/PVT from existing raw PEX artifacts.

This utility is intentionally narrow: it does not rerun layout, DRC, LVS, or
Magic extraction.  It is for candidates that already have a raw extracted
SPICE path recorded by an admission run, but were not promoted to L6 by the
original controller path.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .config import HarnessConfig, load_harness_config
from .models import CandidateProposal, CompiledCandidate, EvidencePacket
from .optimizer import closure_level_from_evidence
from .performance import (
    evaluate_learning_reward,
    evaluate_performance_contract,
    evaluate_performance_reward,
)
from .sim import AnalogGymTemplateSimulator


def load_records(path: Path, candidate_ids: set[str] | None = None) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if candidate_ids and record.get("candidate_id") not in candidate_ids:
            continue
        records.append(record)
    return records


def replay_one(
    record: dict[str, Any],
    output_root: Path,
    *,
    config: HarnessConfig,
    skip_pvt: bool = False,
) -> dict[str, Any]:
    simulator = AnalogGymTemplateSimulator(config)

    raw_pex = Path(record["raw_pex_path"])
    if not raw_pex.is_file():
        raise FileNotFoundError(f"raw PEX not found: {raw_pex}")
    candidate_id = str(record["candidate_id"])
    original_candidate_dir = Path(record["source_run_dir"]) / "cand_0001"
    source_state_path = original_candidate_dir / "state.json"
    if not source_state_path.is_file():
        source_state_path = Path(record["source_state_path"])
    source_state = json.loads(source_state_path.read_text(encoding="utf-8"))
    original_artifacts = source_state.get("artifacts", {})
    source_netlist = Path(original_artifacts.get("netlist", original_candidate_dir / "case" / f"{config.top_cell}_cand_0001.sp"))
    source_config = Path(original_artifacts.get("config", original_candidate_dir / "case" / f"{config.top_cell}_cand_0001.json"))
    source_case_dir = Path(original_artifacts.get("case_dir", original_candidate_dir / "case"))
    source_layout_dir = Path(original_artifacts.get("layout_out_dir", original_candidate_dir / "layout"))

    replay_candidate_dir = output_root / "runs" / candidate_id / "cand_0001"
    replay_candidate_dir.mkdir(parents=True, exist_ok=True)
    compiled = CompiledCandidate(
        candidate_id="cand_0001",
        candidate_dir=replay_candidate_dir,
        case_dir=source_case_dir,
        out_dir=source_layout_dir,
        netlist_path=source_netlist,
        config_path=source_config,
        action_normalized=list(source_state.get("action_normalized") or []),
        values=dict(source_state.get("values") or {}),
        assignments=dict(source_state.get("assignments") or {}),
        net_identity_audit_path=(
            Path(original_artifacts["net_identity_audit"])
            if original_artifacts.get("net_identity_audit")
            else None
        ),
    )

    preserved = [
        EvidencePacket(**packet)
        for packet in source_state.get("evidence", [])
        if isinstance(packet, dict) and packet.get("stage") in {"pre_sim", "pre_pvt_sim", "layout_verification"}
    ]
    post = simulator.evaluate_post_layout(compiled, raw_pex, skip_sim=False)
    evidence = [*preserved, post]
    pvt = None
    if not skip_pvt and post.status == "pass" and simulator.pvt_enabled:
        pvt = simulator.evaluate_post_layout_pvt(compiled, raw_pex, skip_sim=False)
        evidence.append(pvt)

    performance_evaluation = evaluate_performance_contract(config.performance, evidence)
    reward_evaluation = evaluate_performance_reward(config.performance, evidence)
    learning_reward_evaluation = evaluate_learning_reward(
        config.performance,
        evidence,
        mode=str(config.data.get("optimizer", {}).get("learning_reward", "strict_capped")),
    )
    closure_level = closure_level_from_evidence(evidence)
    proposal = CandidateProposal(
        source="raw_pex_post_pvt_replay",
        action_normalized=compiled.action_normalized,
        values=compiled.values,
        metadata={
            "source_record": dict(record),
            "source_state": str(source_state_path),
            "source_raw_pex": str(raw_pex),
            "does_not_rerun_layout_drc_lvs_pex": True,
        },
    )
    replay_state = {
        "candidate_id": candidate_id,
        "design_id": config.design_id,
        "top_cell": config.top_cell,
        "circuit_kind": config.circuit_kind,
        "optimizer_source": proposal.source,
        "optimizer_metadata": proposal.metadata,
        "action_normalized": compiled.action_normalized,
        "values": compiled.values,
        "assignments": compiled.assignments,
        "reward": float(reward_evaluation["scalar"]),
        "acceptance_reward": float(reward_evaluation["scalar"]),
        "reward_evaluation": reward_evaluation,
        "acceptance_reward_evaluation": reward_evaluation,
        "learning_reward": float(learning_reward_evaluation["scalar"]),
        "learning_reward_evaluation": learning_reward_evaluation,
        "closure_level": closure_level,
        "performance_evaluation": performance_evaluation,
        "performance_feasible": performance_evaluation.get("feasible"),
        "spec_violations": list(performance_evaluation.get("violations") or []),
        "verification_scope": config.verification_scope,
        "artifacts": {
            "candidate_dir": str(compiled.candidate_dir),
            "case_dir": str(compiled.case_dir),
            "layout_out_dir": str(compiled.out_dir),
            "netlist": str(compiled.netlist_path),
            "config": str(compiled.config_path),
            "raw_pex_reused": str(raw_pex),
        },
        "evidence": [packet.to_dict() for packet in evidence],
    }
    state_path = replay_candidate_dir / "state.json"
    state_path.write_text(json.dumps(replay_state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    result = {
        "candidate_id": candidate_id,
        "source_state_path": str(source_state_path),
        "raw_pex_path": str(raw_pex),
        "replay_state_path": str(state_path),
        "post_status": post.status,
        "pvt_status": None if pvt is None else pvt.status,
        "closure_level": closure_level,
        "performance_feasible": performance_evaluation.get("feasible"),
        "pex_cap_count": record.get("pex_cap_count"),
        "pex_total_cap_ff": record.get("pex_total_cap_ff"),
        "messages": {
            "post": post.messages,
            "pvt": None if pvt is None else pvt.messages,
        },
    }
    (replay_candidate_dir / "replay_result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-jsonl", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--candidate-id", action="append", default=[])
    parser.add_argument("--skip-pvt", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    candidate_ids = set(args.candidate_id) if args.candidate_id else None
    records = load_records(args.records_jsonl, candidate_ids)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        rows = []
        for record in records:
            raw_path = Path(record.get("raw_pex_path") or "")
            rows.append({
                "candidate_id": record.get("candidate_id"),
                "raw_pex_path": str(raw_path),
                "raw_pex_exists": raw_path.is_file(),
                "source_state_path": record.get("source_state_path"),
            })
        print(json.dumps({"records": rows, "count": len(rows)}, indent=2, sort_keys=True))
        return 0

    config = load_harness_config(args.config)
    results = [
        replay_one(record, args.output_dir, config=config, skip_pvt=bool(args.skip_pvt))
        for record in records
    ]
    summary = {
        "schema_version": "raw_pex_post_pvt_replay.v1",
        "records": results,
        "counts": {
            "records": len(results),
            "l6_promoted": sum(1 for row in results if row["closure_level"] == "L6_post_layout_pvt"),
            "post_pass": sum(1 for row in results if row["post_status"] == "pass"),
            "pvt_pass": sum(1 for row in results if row["pvt_status"] == "pass"),
        },
    }
    (args.output_dir / "replay_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
