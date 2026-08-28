"""Replay the eleven physical L6 baselines published at upstream c19b600."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


TARGET_COMMIT = "c19b6004dab1c97c29f05d75d6cfddc74ce87d90"
VERIFICATION_SCOPE = "mos_only_projection + hybrid passive overlay"

PUBLISHED_L6_STATES = (
    ("smcnr_se_2st_amp", "generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/state.json"),
    ("fan_smc_pin_3", "generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/state.json"),
    ("leung_nmcf_pin_3", "generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/state.json"),
    ("alfio_raffc_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/alfio_raffc_pin_3/cand_0001/state.json"),
    ("sau_cfcc_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3/cand_0006/state.json"),
    ("ramos_pfc_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/ramos_pfc_pin_3/cand_0013/state.json"),
    ("leung_dfcfc1_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/leung_dfcfc1_pin_3/cand_0004/state.json"),
    ("leung_dfcfc2_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/leung_dfcfc2_pin_3/cand_0005/state.json"),
    ("hoilee_affc_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/hoilee_affc_pin_3/cand_0003/state.json"),
    ("peng_acbc_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/a/peng_acbc_pin_3/cand_0003/state.json"),
    ("yan_az_pin_3", "generated/analog_harness/stage3_amplifier_coverage_v1/c/yan_az_pin_3/cand_0003/state.json"),
)

FIXED_GDS_IDS = {
    "smcnr_se_2st_amp",
    "fan_smc_pin_3",
    "leung_nmcf_pin_3",
    "alfio_raffc_pin_3",
    "sau_cfcc_pin_3",
}

STAGE3_CONFIGS = {
    design_id: f"generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/{design_id}.yaml"
    for design_id in (
        "ramos_pfc_pin_3",
        "leung_dfcfc1_pin_3",
        "leung_dfcfc2_pin_3",
        "hoilee_affc_pin_3",
        "peng_acbc_pin_3",
        "yan_az_pin_3",
    )
}


def build_upstream_l6_inventory(
    repo_root: Path,
    homogeneous_manifest: Path,
) -> dict[str, Any]:
    """Return a fail-closed inventory for the eleven published L6 states."""

    repo_root = repo_root.resolve()
    homogeneous_manifest = homogeneous_manifest.resolve()
    homogeneous = _load_json(homogeneous_manifest)
    fixed_cases = {
        str(record.get("design_id")): record
        for record in homogeneous.get("cases", [])
        if isinstance(record, dict) and record.get("design_id")
    }
    fixed_results = {
        str(record.get("design_id")): record
        for record in homogeneous.get("execution_results", [])
        if isinstance(record, dict) and record.get("design_id")
    }

    records: list[dict[str, Any]] = []
    for design_id, relative_state in PUBLISHED_L6_STATES:
        state_path = repo_root / relative_state
        state = _load_json(state_path)
        if str(state.get("design_id")) != design_id:
            raise ValueError(f"published state design mismatch for {design_id}")
        if state.get("closure_level") != "L6_post_layout_pvt":
            raise ValueError(f"published state is not L6 for {design_id}")
        values = state.get("values")
        if not isinstance(values, dict) or not values:
            raise ValueError(f"published state has no sizing values for {design_id}")
        record: dict[str, Any] = {
            "design_id": design_id,
            "source_commit": TARGET_COMMIT,
            "source_state": relative_state,
            "source_state_sha256": _sha256(state_path),
            "source_candidate_id": state.get("candidate_id"),
            "closure_level": state.get("closure_level"),
            "values_sha256": _canonical_sha256(values),
            "verification_scope": VERIFICATION_SCOPE,
        }
        historical = _layout_metrics(state)
        if historical:
            record["historical_physical_evidence"] = historical

        if design_id in FIXED_GDS_IDS:
            fixed_case = fixed_cases.get(design_id)
            fixed_result = fixed_results.get(design_id)
            if fixed_case is None or fixed_result is None:
                raise ValueError(f"missing fixed-GDS manifest evidence for {design_id}")
            packet_path = homogeneous_manifest.parent / "staged_inputs" / design_id / "reextraction_input.json"
            packet = _load_json(packet_path)
            if packet.get("top_cell") != fixed_case.get("top_cell"):
                raise ValueError(f"fixed-GDS top-cell mismatch for {design_id}")
            record.update(
                {
                    "replay_method": "fixed_gds_reextract",
                    "reextraction_input": _relative(packet_path, repo_root),
                    "reextraction_input_sha256": _sha256(packet_path),
                    "fixed_gds_case": dict(fixed_case),
                    "historical_reextraction_result": dict(fixed_result),
                }
            )
        else:
            config_path = repo_root / STAGE3_CONFIGS[design_id]
            if not config_path.is_file():
                raise ValueError(f"missing Stage 3 config for {design_id}: {config_path}")
            record.update(
                {
                    "replay_method": "exact_candidate_physical",
                    "stage3_config": _relative(config_path, repo_root),
                    "stage3_config_sha256": _sha256(config_path),
                }
            )
        records.append(record)

    ids = [record["design_id"] for record in records]
    if len(records) != 11 or len(set(ids)) != 11:
        raise ValueError("published L6 inventory must contain eleven unique designs")
    method_counts = Counter(record["replay_method"] for record in records)
    return {
        "schema_version": "upstream_c19_l6_replay_inventory.v1",
        "source_commit": TARGET_COMMIT,
        "verification_scope": VERIFICATION_SCOPE,
        "runtime_profile": "pcs_pex_8_3_637",
        "homogeneous_manifest": _relative(homogeneous_manifest, repo_root),
        "homogeneous_manifest_sha256": _sha256(homogeneous_manifest),
        "baselines": records,
        "counts": {
            "baselines": len(records),
            "exact_candidate_physical": method_counts["exact_candidate_physical"],
            "fixed_gds_reextract": method_counts["fixed_gds_reextract"],
        },
    }


def write_replay_inventory(inventory: dict[str, Any], output_root: Path) -> None:
    """Write the inventory as deterministic JSON and a compact replay plan."""

    output_root.mkdir(parents=True, exist_ok=True)
    _write_json(output_root / "replay_manifest.json", inventory)
    lines = [
        "# Upstream c19 L6 Replay Plan",
        "",
        f"Source commit: `{inventory['source_commit']}`",
        "",
        "| design_id | source candidate | replay method | historical PEX |",
        "| --- | --- | --- | --- |",
    ]
    for record in inventory["baselines"]:
        historical = record.get("historical_physical_evidence", {})
        pex = (
            f"{historical.get('pex_caps')} caps / {historical.get('pex_total_cap_ff')} fF"
            if historical.get("pex_caps") is not None
            else "recorded in fixed-GDS packet"
        )
        lines.append(
            f"| `{record['design_id']}` | `{record['source_candidate_id']}` | "
            f"`{record['replay_method']}` | {pex} |"
        )
    lines.extend(
        [
            "",
            "Admission requires Magic 8.3.637 runtime preflight, DRC 0, connectivity LVS match, and hashed raw PEX.",
            "L6 and observation-only performance are not performance-signoff claims.",
        ]
    )
    (output_root / "replay_plan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_upstream_l6_execution_plan(
    inventory: dict[str, Any],
    repo_root: Path,
    output_root: Path,
    timeout_seconds: int = 1800,
) -> dict[str, Any]:
    """Create isolated argv records for the five GDS and six physical replays."""

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    repo_root = repo_root.resolve()
    output_root = output_root.resolve()
    config_root = output_root / "execution_configs"
    config_root.mkdir(parents=True, exist_ok=True)
    runs: list[dict[str, Any]] = []
    method_counts: Counter[str] = Counter()

    for baseline in inventory.get("baselines", []):
        design_id = str(baseline["design_id"])
        method = str(baseline["replay_method"])
        method_counts[method] += 1
        case_root = output_root / "cases" / design_id
        if method == "fixed_gds_reextract":
            fixed = baseline["fixed_gds_case"]
            packet_path = _resolve(str(baseline["reextraction_input"]), repo_root)
            source_case_dir = _resolve(str(fixed["source_case_dir"]), repo_root)
            source_config = _resolve(str(fixed["source_config"]), repo_root)
            argv = [
                "python3",
                "-m",
                "tools.sky130_adapter.reextract_existing_gds",
                "--source-case-dir",
                str(source_case_dir),
                "--source-config",
                str(source_config),
                "--out-case-dir",
                str(case_root / "staged"),
                "--out-dir",
                str(case_root / "result"),
                "--case-name",
                f"upstream_c19_{design_id}",
                "--top-cell",
                str(fixed["top_cell"]),
                "--vdd",
                str(fixed["vdd"]),
                "--vss",
                str(fixed["vss"]),
            ]
            if fixed.get("output_node"):
                argv.extend(["--output-node", str(fixed["output_node"])])
            config_path = packet_path
        elif method == "exact_candidate_physical":
            source_config = _resolve(str(baseline["stage3_config"]), repo_root)
            config = yaml.safe_load(source_config.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                raise ValueError(f"Stage 3 config is not a mapping: {source_config}")
            config.setdefault("paths", {})["runs_dir"] = str(case_root)
            config.setdefault("layout", {})["required_magic_version"] = "8.3.637"
            config_path = config_root / f"{design_id}.yaml"
            config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            source_state = _resolve(str(baseline["source_state"]), repo_root)
            argv = [
                "python3",
                "-m",
                "tools.analog_harness.cli",
                "promote-source-candidate",
                "--config",
                str(config_path),
                "--source-state",
                str(source_state),
                "--skip-sim",
                "--no-knowledge-archive",
            ]
        else:
            raise ValueError(f"unknown replay method for {design_id}: {method}")

        runs.append(
            {
                "design_id": design_id,
                "source_candidate_id": baseline.get("source_candidate_id"),
                "source_state_sha256": baseline.get("source_state_sha256"),
                "replay_method": method,
                "verification_scope": baseline.get("verification_scope"),
                "case_root": str(case_root),
                "config_path": str(config_path),
                "config_sha256": _sha256(config_path),
                "argv": argv,
                "timeout_seconds": timeout_seconds,
                "status": "pending",
            }
        )

    if len(runs) != 11:
        raise ValueError(f"expected eleven replay commands, got {len(runs)}")
    plan = {
        "schema_version": "upstream_c19_l6_execution_plan.v1",
        "source_commit": inventory.get("source_commit"),
        "verification_scope": inventory.get("verification_scope"),
        "output_root": str(output_root),
        "runs": runs,
        "counts": {
            "planned": len(runs),
            "exact_candidate_physical": method_counts["exact_candidate_physical"],
            "fixed_gds_reextract": method_counts["fixed_gds_reextract"],
        },
    }
    _write_json(output_root / "execution_plan.json", plan)
    return plan


def publish_upstream_l6_registry(
    inventory: dict[str, Any],
    execution: dict[str, Any],
    repo_root: Path,
    output_root: Path,
) -> dict[str, Any]:
    """Apply runtime/DRC/LVS/raw-PEX gates and publish replay evidence."""

    repo_root = repo_root.resolve()
    output_root = output_root.resolve()
    execution_by_id = {
        str(record.get("design_id")): record
        for record in execution.get("runs", [])
        if isinstance(record, dict) and record.get("design_id")
    }
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for baseline in inventory.get("baselines", []):
        design_id = str(baseline["design_id"])
        method = str(baseline["replay_method"])
        reasons: list[str] = []
        command = execution_by_id.get(design_id)
        if command is None or command.get("status") != "completed" or command.get("returncode") != 0:
            reasons.append("replay_command_not_completed")

        if method == "fixed_gds_reextract":
            evidence = _fixed_gds_evidence(output_root / "cases" / design_id / "result")
            historical = baseline.get("historical_reextraction_result", {})
            replay_candidate_id = baseline.get("source_candidate_id")
        elif method == "exact_candidate_physical":
            evidence = _exact_candidate_evidence(
                output_root / "cases" / design_id,
                str(baseline.get("source_candidate_id")),
                str(baseline.get("values_sha256")),
            )
            historical = baseline.get("historical_physical_evidence", {})
            replay_candidate_id = evidence.get("candidate_id")
            reasons.extend(evidence.pop("provenance_reasons", []))
        else:
            evidence = {}
            historical = {}
            replay_candidate_id = None
            reasons.append("unknown_replay_method")

        if evidence.get("runtime_contract_status") != "pass":
            reasons.append("runtime_contract_failed")
        if evidence.get("drc_count") != 0:
            reasons.append("drc_not_zero")
        if evidence.get("connectivity_lvs_match") is not True:
            reasons.append("connectivity_lvs_not_matched")
        if int(evidence.get("pex_caps", 0) or 0) <= 0:
            reasons.append("missing_pex_caps")
        raw_pex = Path(str(evidence.get("raw_pex_path", "")))
        if not raw_pex.is_file():
            reasons.append("missing_raw_pex")

        historical_caps = historical.get("pex_caps")
        historical_total = historical.get("pex_total_cap_ff")
        current_caps = evidence.get("pex_caps")
        current_total = evidence.get("pex_total_cap_ff")
        record = {
            "sample_id": f"c19:{design_id}:{method}",
            "design_id": design_id,
            "source_commit": inventory.get("source_commit"),
            "source_candidate_id": baseline.get("source_candidate_id"),
            "replay_candidate_id": replay_candidate_id,
            "replay_method": method,
            "source_state": baseline.get("source_state"),
            "source_state_sha256": baseline.get("source_state_sha256"),
            "values_sha256": baseline.get("values_sha256"),
            "verification_scope": inventory.get("verification_scope"),
            "historical_pex_caps": historical_caps,
            "historical_pex_total_cap_ff": historical_total,
            **evidence,
            "pex_caps_delta": (
                int(current_caps) - int(historical_caps)
                if current_caps is not None and historical_caps is not None
                else None
            ),
            "pex_total_cap_ff_delta": (
                float(current_total) - float(historical_total)
                if current_total is not None and historical_total is not None
                else None
            ),
        }
        if raw_pex.is_file():
            record["raw_pex_path"] = _relative(raw_pex, repo_root)
            record["raw_pex_sha256"] = _sha256(raw_pex)
        if reasons:
            record["reasons"] = sorted(set(reasons))
            rejected.append(record)
        else:
            accepted.append(record)

    accepted_ids = {record["sample_id"] for record in accepted}
    rejected_ids = {record["sample_id"] for record in rejected}
    if not accepted_ids.isdisjoint(rejected_ids):
        raise ValueError("accepted and rejected replay IDs overlap")
    if len(accepted) + len(rejected) != 11:
        raise ValueError("replay registry must classify exactly eleven baselines")
    registry = {
        "schema_version": "upstream_c19_l6_replay_registry.v1",
        "source_commit": inventory.get("source_commit"),
        "baseline_family": "sky130_magic_8_3_637_upstream_c19_l6_v1",
        "verification_scope": inventory.get("verification_scope"),
        "accepted": accepted,
        "rejected": rejected,
        "counts": {"accepted": len(accepted), "rejected": len(rejected)},
    }
    _write_json(
        output_root / "accepted_registry.json",
        {key: value for key, value in registry.items() if key != "rejected"},
    )
    _write_json(
        output_root / "rejected_registry.json",
        {key: value for key, value in registry.items() if key != "accepted"},
    )
    _write_reproduction_report(registry, output_root / "reproduction_report.md")
    return registry


def _layout_metrics(state: dict[str, Any]) -> dict[str, Any]:
    for packet in state.get("evidence", []):
        if not isinstance(packet, dict) or packet.get("stage") != "layout_verification":
            continue
        metrics = packet.get("metrics")
        if not isinstance(metrics, dict):
            return {}
        return {
            key: metrics.get(key)
            for key in ("drc_count", "lvs_match", "pex_caps", "pex_total_cap_ff")
            if key in metrics
        }
    return {}


def _fixed_gds_evidence(result_dir: Path) -> dict[str, Any]:
    fields = _summary_fields(result_dir / "summary.md")
    runtime_path = result_dir / "magic_pex_runtime_contract.json"
    runtime = _load_json(runtime_path) if runtime_path.is_file() else {}
    raw_paths = sorted(result_dir.glob("*_extracted.raw.spice"))
    return {
        "runtime_contract_status": runtime.get("status"),
        "runtime_contract_path": str(runtime_path),
        "drc_count": _optional_int(fields.get("DRC_COUNT")),
        "connectivity_lvs_match": str(fields.get("CONNECTIVITY_LVS_MATCH", "")).lower() == "yes",
        "pex_caps": _optional_int(fields.get("PEX_CAPS")),
        "pex_total_cap_ff": _optional_float(fields.get("PEX_TOTAL_CAP_FF")),
        "raw_pex_path": str(raw_paths[0]) if len(raw_paths) == 1 else "",
    }


def _exact_candidate_evidence(
    case_root: Path,
    source_candidate_id: str,
    values_sha256: str,
) -> dict[str, Any]:
    candidates: list[tuple[Path, dict[str, Any]]] = []
    for state_path in sorted(case_root.glob("cand_*/state.json")):
        state = _load_json(state_path)
        metadata = state.get("optimizer_metadata", {})
        if not isinstance(metadata, dict) or str(metadata.get("source_candidate")) != source_candidate_id:
            continue
        if not isinstance(state.get("values"), dict) or _canonical_sha256(state["values"]) != values_sha256:
            continue
        candidates.append((state_path, state))
    if len(candidates) != 1:
        return {
            "provenance_reasons": ["exact_replay_candidate_not_unique"],
            "runtime_contract_status": None,
        }
    state_path, state = candidates[0]
    layout = next(
        (
            packet
            for packet in state.get("evidence", [])
            if isinstance(packet, dict) and packet.get("stage") == "layout_verification"
        ),
        {},
    )
    metrics = layout.get("metrics", {}) if isinstance(layout.get("metrics"), dict) else {}
    artifacts = layout.get("artifacts", {}) if isinstance(layout.get("artifacts"), dict) else {}
    raw_pex = Path(str(artifacts.get("raw_extracted_netlist", "")))
    layout_dir = state_path.parent / "layout"
    runtime_path = layout_dir / "magic_pex_runtime_contract.json"
    runtime = _load_json(runtime_path) if runtime_path.is_file() else {}
    reasons: list[str] = []
    if layout.get("status") != "pass":
        reasons.append("layout_evidence_not_pass")
    return {
        "candidate_id": state.get("candidate_id"),
        "candidate_state": str(state_path),
        "candidate_state_sha256": _sha256(state_path),
        "closure_level": state.get("closure_level"),
        "runtime_contract_status": runtime.get("status"),
        "runtime_contract_path": str(runtime_path),
        "drc_count": metrics.get("drc_count"),
        "connectivity_lvs_match": str(metrics.get("lvs_match", "")).lower() == "yes",
        "pex_caps": metrics.get("pex_caps"),
        "pex_total_cap_ff": metrics.get("pex_total_cap_ff"),
        "raw_pex_path": str(raw_pex),
        "provenance_reasons": reasons,
    }


def _summary_fields(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    fields: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and cells[0] and cells[0] not in {"Field", "---"}:
            fields[cells[0]] = cells[1]
    return fields


def _optional_int(value: Any) -> int | None:
    try:
        return int(str(value).split()[0])
    except (TypeError, ValueError, IndexError):
        return None


def _optional_float(value: Any) -> float | None:
    try:
        return float(str(value).split()[0])
    except (TypeError, ValueError, IndexError):
        return None


def _write_reproduction_report(registry: dict[str, Any], path: Path) -> None:
    lines = [
        "# Upstream c19 Eleven-Baseline PEX Reproduction",
        "",
        f"Source commit: `{registry['source_commit']}`",
        "",
        f"Accepted: **{registry['counts']['accepted']}**; rejected: **{registry['counts']['rejected']}**.",
        "",
        "| design_id | method | current PEX | historical PEX | delta |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for record in registry["accepted"] + registry["rejected"]:
        current = f"{record.get('pex_caps')} / {record.get('pex_total_cap_ff')} fF"
        historical = f"{record.get('historical_pex_caps')} / {record.get('historical_pex_total_cap_ff')} fF"
        delta = f"{record.get('pex_caps_delta')} / {record.get('pex_total_cap_ff_delta')} fF"
        lines.append(
            f"| `{record['design_id']}` | `{record['replay_method']}` | {current} | {historical} | {delta} |"
        )
    lines.extend(
        [
            "",
            "Admission requires the frozen Magic 8.3.637 runtime contract, DRC 0, connectivity LVS match, and a hashed raw PEX netlist.",
            "The six exact-candidate runs intentionally skip performance simulation; their fresh closure level is L4, while their source states remain the published L6 sizing provenance.",
            "This is MOS-only projection plus hybrid-passive-overlay scope, not native-passive full-GDS signoff or a performance-feasibility claim.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"required replay artifact not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"expected JSON object in {path}")
    return data


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_sha256(data: dict[str, Any]) -> str:
    payload = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _relative(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def _resolve(path: str, repo_root: Path) -> Path:
    candidate = Path(path)
    return candidate.resolve() if candidate.is_absolute() else (repo_root / candidate).resolve()


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
