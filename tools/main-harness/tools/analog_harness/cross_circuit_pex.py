"""Audit and orchestrate the frozen cross-circuit PCS PEX baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from .stage3_amplifier import build_config
from .pex_registry import build_stable_pex_registry


SCHEMA_VERSION = "cross_circuit_pex_audit.v1"
STAGE2_DESIGN_IDS = (
    "smcnr_se_2st_amp",
    "fan_smc_pin_3",
    "leung_nmcf_pin_3",
)


def build_cross_circuit_audit(
    stage3_manifest: Path,
    homogeneous_manifest: Path,
    repo_root: Path,
    analog_bench_root: Path,
) -> dict[str, Any]:
    """Classify the 14 target circuits without launching simulation or layout."""

    repo_root = repo_root.resolve()
    analog_bench_root = analog_bench_root.resolve()
    stage3 = _load_json(stage3_manifest)
    homogeneous = _load_json(homogeneous_manifest)
    stage3_records = stage3.get("circuits", [])
    if not isinstance(stage3_records, list):
        raise ValueError("stage3 manifest circuits must be a list")

    control_cases = {
        str(record.get("design_id")): record
        for record in homogeneous.get("cases", [])
        if isinstance(record, dict) and record.get("design_id")
    }
    control_results = {
        str(record.get("design_id")): record
        for record in homogeneous.get("execution_results", [])
        if isinstance(record, dict) and record.get("design_id")
    }
    control_ids = set(control_cases) & set(control_results)

    circuits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for design_id in STAGE2_DESIGN_IDS:
        circuits.append(
            _control_record(
                design_id,
                control_cases.get(design_id),
                control_results.get(design_id),
                homogeneous_manifest,
                repo_root,
            )
        )
        seen.add(design_id)

    amplifier = analog_bench_root / "AnalogGym" / "Amplifier"
    for raw in stage3_records:
        if not isinstance(raw, dict):
            continue
        design_id = str(raw.get("design_id", "")).strip().lower()
        source_name = str(raw.get("source_name", "")).strip()
        wave = str(raw.get("wave", "")).strip()
        if not design_id or not source_name:
            raise ValueError("stage3 circuit is missing design_id or source_name")
        if design_id in seen:
            raise ValueError(f"duplicate target circuit: {design_id}")
        seen.add(design_id)
        if design_id in control_ids:
            record = _control_record(
                design_id,
                control_cases[design_id],
                control_results[design_id],
                homogeneous_manifest,
                repo_root,
            )
            record.update({"source_name": source_name, "wave": wave, "group": "stage3"})
            circuits.append(record)
            continue

        source_netlist = amplifier / "spice_netlist" / source_name
        design_variables = amplifier / "design_variables" / source_name
        reason_codes: list[str] = []
        if not source_netlist.is_file():
            reason_codes.append("missing_source_netlist")
        if not design_variables.is_file():
            reason_codes.append("missing_design_variables")
        artifacts = {
            "source_netlist": str(source_netlist),
            "design_variables": str(design_variables),
        }
        artifact_hashes = {
            name: _sha256(Path(path))
            for name, path in artifacts.items()
            if Path(path).is_file()
        }
        readiness = "blocked_input" if reason_codes else "ready_full_physical"
        circuits.append(
            {
                "design_id": design_id,
                "source_name": source_name,
                "wave": wave,
                "group": "stage3",
                "readiness": readiness,
                "reason_codes": reason_codes,
                "artifacts": artifacts,
                "artifact_hashes": artifact_hashes,
                "replay_recommendation": (
                    "generate isolated config and run one authoritative default sizing through PCS"
                    if readiness == "ready_full_physical"
                    else "restore the missing public benchmark inputs before execution"
                ),
            }
        )

    if len(circuits) != 14 or len(seen) != 14:
        raise ValueError(f"expected 14 unique target circuits, got {len(seen)}")
    readiness_counts = Counter(str(record["readiness"]) for record in circuits)
    counts = {"circuits": len(circuits), **dict(sorted(readiness_counts.items()))}
    return {
        "schema_version": SCHEMA_VERSION,
        "verification_scope": "mos_only_projection + hybrid passive overlay",
        "repo_root": str(repo_root),
        "analog_bench_root": str(analog_bench_root),
        "stage3_manifest": str(stage3_manifest.resolve()),
        "stage3_manifest_sha256": _sha256(stage3_manifest),
        "homogeneous_manifest": str(homogeneous_manifest.resolve()),
        "homogeneous_manifest_sha256": _sha256(homogeneous_manifest),
        "runtime_contract": dict(homogeneous.get("runtime_contract", {})),
        "circuits": circuits,
        "counts": counts,
    }


def write_audit_outputs(audit: dict[str, Any], output_root: Path) -> None:
    """Write deterministic machine- and human-readable audit artifacts."""

    output_root.mkdir(parents=True, exist_ok=True)
    _write_json(output_root / "audit_manifest.json", audit)
    lines = [
        "# Cross-Circuit PEX Readiness Audit",
        "",
        f"Verification scope: `{audit['verification_scope']}`",
        "",
        "| design_id | group | readiness | reason_codes |",
        "| --- | --- | --- | --- |",
    ]
    for record in audit["circuits"]:
        reasons = ", ".join(record.get("reason_codes", [])) or "none"
        lines.append(
            f"| `{record['design_id']}` | {record.get('group', '')} | "
            f"`{record['readiness']}` | {reasons} |"
        )
    lines.extend(["", "## Counts", ""])
    for name, value in sorted(audit["counts"].items()):
        lines.append(f"- `{name}`: {value}")
    (output_root / "audit_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_execution_plan(
    audit: dict[str, Any],
    output_root: Path,
    analog_bench_root: Path,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Create isolated configs and argv records for runnable non-control cases."""

    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    output_root = output_root.resolve()
    analog_bench_root = analog_bench_root.resolve()
    config_root = output_root / "execution_configs"
    config_root.mkdir(parents=True, exist_ok=True)
    runs: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for record in audit.get("circuits", []):
        design_id = str(record["design_id"])
        if record.get("readiness") != "ready_full_physical":
            skipped.append(
                {
                    "design_id": design_id,
                    "readiness": record.get("readiness"),
                    "reason_codes": list(record.get("reason_codes", [])),
                }
            )
            continue
        config = build_config(
            analog_bench_root,
            str(record["source_name"]),
            str(record["wave"]),
        )
        case_root = output_root / "cases" / design_id
        config["paths"]["runs_dir"] = str(case_root)
        config_path = config_root / f"{design_id}.yaml"
        config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        argv = [
            "python3",
            "-m",
            "tools.analog_harness.cli",
            "run",
            "--config",
            str(config_path),
            "--max-candidates",
            "1",
            "--batch-size",
            "1",
            "--layout-budget",
            "1",
            "--skip-sim",
            "--no-frontend-results",
            "--no-knowledge-archive",
        ]
        runs.append(
            {
                "design_id": design_id,
                "source_name": record["source_name"],
                "wave": record["wave"],
                "config_path": str(config_path),
                "config_sha256": _sha256(config_path),
                "case_root": str(case_root),
                "argv": argv,
                "timeout_seconds": timeout_seconds,
                "status": "pending",
            }
        )
    plan = {
        "schema_version": "cross_circuit_pex_execution_plan.v1",
        "verification_scope": audit["verification_scope"],
        "output_root": str(output_root),
        "runs": runs,
        "skipped": skipped,
        "counts": {"planned": len(runs), "skipped": len(skipped)},
    }
    _write_json(output_root / "execution_plan.json", plan)
    return plan


def execute_cross_circuit_plan(
    plan: dict[str, Any], repo_root: Path, output_root: Path
) -> dict[str, Any]:
    """Execute planned PCS commands serially and checkpoint every transition."""

    repo_root = repo_root.resolve()
    output_root = output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    manifest_path = output_root / "execution_manifest.json"
    existing = _load_json(manifest_path) if manifest_path.is_file() else {}
    previous = {
        str(record.get("design_id")): record
        for record in existing.get("runs", [])
        if isinstance(record, dict) and record.get("design_id")
    }
    manifest: dict[str, Any] = {
        "schema_version": "cross_circuit_pex_execution.v1",
        "verification_scope": plan.get("verification_scope"),
        "runs": [],
    }
    log_root = output_root / "logs"
    log_root.mkdir(exist_ok=True)

    for planned in plan.get("runs", []):
        design_id = str(planned["design_id"])
        old = previous.get(design_id)
        if (
            old
            and old.get("status") in {"completed", "failed", "timeout", "interrupted"}
            and old.get("config_sha256") == planned.get("config_sha256")
            and old.get("argv") == planned.get("argv")
        ):
            manifest["runs"].append(old)
            continue
        if (
            old
            and old.get("status") == "running"
            and old.get("config_sha256") == planned.get("config_sha256")
            and old.get("argv") == planned.get("argv")
        ):
            interrupted = {
                **old,
                "status": "interrupted",
                "returncode": None,
                "reason_codes": ["previous_execution_interrupted"],
            }
            manifest["runs"].append(interrupted)
            _checkpoint_execution(manifest_path, manifest)
            continue

        record = dict(planned)
        record["status"] = "running"
        record["stdout_log"] = str(log_root / f"{design_id}.stdout.log")
        record["stderr_log"] = str(log_root / f"{design_id}.stderr.log")
        manifest["runs"].append(record)
        _checkpoint_execution(manifest_path, manifest)

        config_path = Path(str(record["config_path"]))
        if not config_path.is_file() or _sha256(config_path) != record.get("config_sha256"):
            record.update(
                {
                    "status": "failed",
                    "returncode": None,
                    "reason_codes": ["execution_config_missing_or_changed"],
                }
            )
            _checkpoint_execution(manifest_path, manifest)
            continue

        try:
            with Path(record["stdout_log"]).open("w", encoding="utf-8") as stdout_handle, Path(
                record["stderr_log"]
            ).open("w", encoding="utf-8") as stderr_handle:
                process = subprocess.Popen(
                    list(record["argv"]),
                    cwd=repo_root,
                    stdout=stdout_handle,
                    stderr=stderr_handle,
                    text=True,
                    start_new_session=True,
                )
                try:
                    returncode = process.wait(
                        timeout=float(record.get("timeout_seconds", 600))
                    )
                except subprocess.TimeoutExpired:
                    _terminate_process_group(process)
                    raise
            record["returncode"] = returncode
            record["status"] = "completed" if returncode == 0 else "failed"
            record["reason_codes"] = (
                [] if returncode == 0 else ["pcs_command_failed"]
            )
        except subprocess.TimeoutExpired:
            record.update(
                {
                    "status": "timeout",
                    "returncode": None,
                    "reason_codes": ["pcs_command_timeout"],
                }
            )
        except OSError as exc:
            record.update(
                {
                    "status": "failed",
                    "returncode": None,
                    "reason_codes": ["pcs_command_unavailable"],
                    "error": str(exc),
                }
            )
        _checkpoint_execution(manifest_path, manifest)

    statuses = Counter(str(record.get("status")) for record in manifest["runs"])
    manifest["counts"] = {"runs": len(manifest["runs"]), **dict(sorted(statuses.items()))}
    _checkpoint_execution(manifest_path, manifest)
    return manifest


def publish_cross_circuit_registry(
    audit: dict[str, Any], execution: dict[str, Any], repo_root: Path, output_root: Path
) -> dict[str, Any]:
    """Merge immutable controls with newly classified PCS PEX candidates."""

    repo_root = repo_root.resolve()
    output_root = output_root.resolve()
    case_roots = sorted(
        {
            output_root / "cases" / str(record["design_id"])
            for record in execution.get("runs", [])
            if (output_root / "cases" / str(record["design_id"])).is_dir()
        },
        key=str,
    )
    fresh = build_stable_pex_registry(
        case_roots,
        "sky130_magic_8_3_637_cross_circuit_v1",
        repo_root,
    )
    controls: list[dict[str, Any]] = []
    for record in audit.get("circuits", []):
        if record.get("readiness") != "ready_reextract":
            continue
        result = dict(record.get("control_result", {}))
        controls.append(
            {
                "sample_id": f"control:{record['design_id']}",
                "sample_kind": "immutable_fixed_gds_control",
                "design_id": record["design_id"],
                "baseline_family": "sky130_magic_8_3_637_cross_circuit_v1",
                "verification_scope": audit.get("verification_scope"),
                **result,
            }
        )

    fresh_accepted = [
        {"sample_id": _fresh_sample_id(record), "sample_kind": "fresh_pcs", **record}
        for record in fresh["accepted"]
    ]
    rejected = [
        {"sample_id": _fresh_sample_id(record), "sample_kind": "fresh_pcs", **record}
        for record in fresh["rejected"]
    ]
    rejected_sample_ids = {record["sample_id"] for record in rejected}
    for record in audit.get("circuits", []):
        if record.get("readiness") in {"ready_reextract", "ready_full_physical"}:
            continue
        sample_id = f"blocked:{record['design_id']}"
        rejected.append(
            {
                "sample_id": sample_id,
                "sample_kind": "audit_blocker",
                "design_id": record["design_id"],
                "reasons": list(record.get("reason_codes", [])),
            }
        )
        rejected_sample_ids.add(sample_id)
    for record in execution.get("runs", []):
        if record.get("status") not in {"failed", "timeout", "interrupted"}:
            continue
        design_id = str(record["design_id"])
        if any(item.get("design_id") == design_id for item in rejected):
            continue
        sample_id = f"execution_failed:{design_id}"
        rejected.append(
            {
                "sample_id": sample_id,
                "sample_kind": "pcs_execution_failure",
                "design_id": design_id,
                "reasons": list(record.get("reason_codes", ["pcs_command_failed"])),
            }
        )
        rejected_sample_ids.add(sample_id)

    accepted = controls + fresh_accepted
    accepted_ids = {record["sample_id"] for record in accepted}
    if not accepted_ids.isdisjoint(rejected_sample_ids):
        raise ValueError("accepted and rejected sample IDs overlap")
    registry = {
        "schema_version": "cross_circuit_pex_registry.v1",
        "baseline_family": "sky130_magic_8_3_637_cross_circuit_v1",
        "verification_scope": audit.get("verification_scope"),
        "accepted": accepted,
        "rejected": rejected,
        "counts": {
            "controls": len(controls),
            "fresh_accepted": len(fresh_accepted),
            "accepted": len(accepted),
            "rejected": len(rejected),
        },
    }
    _atomic_write_json(
        output_root / "accepted_registry.json",
        {key: value for key, value in registry.items() if key != "rejected"},
    )
    _atomic_write_json(
        output_root / "rejected_registry.json",
        {key: value for key, value in registry.items() if key != "accepted"},
    )
    return registry


def _control_record(
    design_id: str,
    case: dict[str, Any] | None,
    result: dict[str, Any] | None,
    manifest_path: Path,
    repo_root: Path,
) -> dict[str, Any]:
    reasons: list[str] = []
    if case is None or result is None:
        reasons.append("missing_homogeneous_control")
    else:
        if result.get("runtime_contract_status") != "pass":
            reasons.append("runtime_contract_failed")
        if result.get("drc_count") != 0:
            reasons.append("drc_not_zero")
        if result.get("connectivity_lvs_match") is not True:
            reasons.append("connectivity_lvs_not_matched")
        if int(result.get("pex_caps", 0) or 0) <= 0:
            reasons.append("missing_pex_caps")
    return {
        "design_id": design_id,
        "source_name": design_id,
        "wave": "control",
        "group": "stage2",
        "readiness": "historical_only" if reasons else "ready_reextract",
        "reason_codes": reasons,
        "artifacts": {
            "homogeneous_manifest": _relative_or_absolute(manifest_path, repo_root),
            "source_case_dir": str((case or {}).get("source_case_dir", "")),
            "result_dir": str((result or {}).get("result_dir", "")),
        },
        "artifact_hashes": {"homogeneous_manifest": _sha256(manifest_path)},
        "control_result": dict(result or {}),
        "replay_recommendation": (
            "reuse the immutable fixed-GDS extraction control"
            if not reasons
            else "restore the missing or failed homogeneous control evidence"
        ),
    }


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"expected JSON object in {path}")
    return data


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _relative_or_absolute(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def _checkpoint_execution(path: Path, manifest: dict[str, Any]) -> None:
    _atomic_write_json(path, manifest)


def _terminate_process_group(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            return
        process.wait()


def _fresh_sample_id(record: dict[str, Any]) -> str:
    return f"fresh:{record.get('design_id', 'unknown')}:{record.get('candidate_id', 'unknown')}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage3-manifest", required=True, type=Path)
    parser.add_argument("--homogeneous-manifest", required=True, type=Path)
    parser.add_argument("--analog-bench-root", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--timeout-seconds", type=int, default=600)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args(argv)

    audit = build_cross_circuit_audit(
        args.stage3_manifest,
        args.homogeneous_manifest,
        args.repo_root,
        args.analog_bench_root,
    )
    write_audit_outputs(audit, args.output_root)
    plan = build_execution_plan(
        audit,
        args.output_root,
        args.analog_bench_root,
        timeout_seconds=args.timeout_seconds,
    )
    summary: dict[str, Any] = {"audit": audit["counts"], "plan": plan["counts"]}
    if args.execute:
        execution = execute_cross_circuit_plan(plan, args.repo_root, args.output_root)
        registry = publish_cross_circuit_registry(
            audit, execution, args.repo_root, args.output_root
        )
        summary["execution"] = execution["counts"]
        summary["registry"] = registry["counts"]
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
