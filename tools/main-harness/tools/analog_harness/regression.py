"""Unified regression runner for checked-in analog harness reference designs."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import csv
import copy
import platform
import time
from typing import Any

import yaml

from .config import REPO_ROOT, HarnessConfig, load_harness_config
from .controller import HarnessController
from .frontend import CLOSURE_RANK
from .models import CandidateProposal
from .state import CandidateStore


DEFAULT_REGRESSION_MANIFEST = REPO_ROOT / "tools" / "analog_harness" / "configs" / "regression.yaml"


class HarnessRegression:
    def __init__(self, manifest_path: str | Path = DEFAULT_REGRESSION_MANIFEST):
        path = Path(manifest_path)
        self.manifest_path = path.resolve() if path.is_absolute() else (REPO_ROOT / path).resolve()
        self.manifest = yaml.safe_load(self.manifest_path.read_text(encoding="utf-8")) or {}

    def run(
        self,
        *,
        execute: bool = False,
        designs: list[str] | None = None,
        archive_good_models: bool = False,
        fresh_root: str | Path | None = None,
    ) -> dict[str, Any]:
        resolved_fresh_root = self._resolve_fresh_root(fresh_root) if execute else None
        preflight_errors = execution_preflight() if execute else []
        if preflight_errors:
            report = {
                "status": "fail",
                "mode": "execute",
                "manifest": str(self.manifest_path),
                "case_count": 0,
                "passed_case_count": 0,
                "preflight_errors": preflight_errors,
                "environment": collect_environment_evidence(),
                "cases": [],
            }
            self._write_report(report, resolved_fresh_root)
            return report
        selected = set(designs or [])
        results: list[dict[str, Any]] = []
        for raw_case in self.manifest.get("cases", []):
            case = dict(raw_case)
            case_id = str(case["id"])
            if selected and case_id not in selected:
                continue
            results.append(
                self._run_case(
                    case,
                    execute=execute,
                    archive_good_models=archive_good_models,
                    fresh_root=resolved_fresh_root,
                )
            )
        unknown = sorted(selected - {str(item.get("id")) for item in self.manifest.get("cases", [])})
        if unknown:
            raise ValueError(f"unknown regression designs: {', '.join(unknown)}")
        if not results:
            raise ValueError("regression manifest selected no cases")
        report = {
            "status": "pass" if all(item["status"] == "pass" for item in results) else "fail",
            "mode": "execute" if execute else "existing_evidence",
            "manifest": str(self.manifest_path),
            "case_count": len(results),
            "passed_case_count": sum(item["status"] == "pass" for item in results),
            "total_runtime_s": round(
                sum(float(item.get("total_runtime_s") or 0.0) for item in results), 3
            ),
            "environment": collect_environment_evidence(),
            "cases": results,
        }
        self._write_report(report, resolved_fresh_root)
        return report

    def _run_case(
        self,
        case: dict[str, Any],
        *,
        execute: bool,
        archive_good_models: bool,
        fresh_root: Path | None,
    ) -> dict[str, Any]:
        source_config = load_harness_config(str(case["config"]))
        baseline = str(case["baseline_candidate"])
        candidate_id = baseline
        baseline_path = source_config.run_dir / baseline / "state.json"
        if not baseline_path.is_file():
            return self._missing_state_result(case, source_config, baseline, baseline_path)
        baseline_state = json.loads(baseline_path.read_text(encoding="utf-8"))
        baseline_audit = evaluate_regression_state(source_config, case, baseline_state)
        config = source_config
        commands: list[str] = []
        started = time.monotonic()
        if execute:
            if fresh_root is None:  # pragma: no cover - guarded by _resolve_fresh_root
                raise ValueError("execute mode requires a fresh output root")
            config = _isolated_config(source_config, fresh_root / source_config.design_id)
            if _candidate_ids(config):
                raise FileExistsError(
                    f"fresh output already contains candidates: {config.run_dir}"
                )
            controller = HarnessController(config)
            values = controller.legalizer.legalize_values(dict(baseline_state.get("values") or {}))
            proposal = CandidateProposal(
                source="regression_fresh_baseline",
                action_normalized=controller.legalizer.values_to_normalized(values),
                values=values,
                metadata={
                    "proposal_mode": "regression_fresh_baseline",
                    "source_candidate": baseline,
                    "source_state": str(baseline_path),
                },
            )
            commands.append(_fresh_command(self.manifest_path, fresh_root, str(case["id"])))
            controller.run(
                max_candidates=1,
                batch_size=1,
                layout_budget=1,
                use_frontend_results=False,
                archive_good_models=archive_good_models,
                initial_proposals=[proposal],
            )
            baseline_fresh_id = sorted(_candidate_ids(config))[-1]
            previous_id = baseline_fresh_id
            for transition in case.get("feedback_sequence", []):
                source = baseline_fresh_id if transition.get("from", "previous") == "baseline" else previous_id
                overrides = dict(transition.get("set") or {})
                controller.run_candidate_from_base(
                    source,
                    overrides,
                    archive_good_models=archive_good_models,
                )
                previous_id = sorted(_candidate_ids(config))[-1]
            candidate_id = previous_id
        state_path = config.run_dir / candidate_id / "state.json"
        if not state_path.is_file():
            return self._missing_state_result(case, config, candidate_id, state_path)
        state = json.loads(state_path.read_text(encoding="utf-8"))
        result = evaluate_regression_state(config, case, state)
        run_summary = HarnessController(config).summarize() if execute else {}
        stats = collect_run_statistics(config, state, time.monotonic() - started, run_summary)
        result.update(
            {
                "id": str(case["id"]),
                "config": str(config.path),
                "baseline_candidate": baseline,
                "candidate_id": candidate_id,
                "executed": execute,
                "state": str(state_path),
                "source_state": str(baseline_path),
                "baseline_audit": baseline_audit,
                "run_commands": commands,
                **stats,
            }
        )
        return result

    def _resolve_fresh_root(self, fresh_root: str | Path | None) -> Path:
        if fresh_root is None:
            raise ValueError("--execute requires --fresh-root to protect existing evidence")
        output_dir = Path(fresh_root)
        if not output_dir.is_absolute():
            output_dir = REPO_ROOT / output_dir
        return output_dir.resolve()

    @staticmethod
    def _missing_state_result(
        case: dict[str, Any], config: HarnessConfig, candidate_id: str, state_path: Path
    ) -> dict[str, Any]:
        return {
            "id": str(case["id"]),
            "status": "fail",
            "config": str(config.path),
            "candidate_id": candidate_id,
            "failures": [f"candidate_state_missing:{state_path}"],
        }

    def _write_report(self, report: dict[str, Any], output_override: Path | None = None) -> None:
        if output_override is None:
            raw_output = self.manifest.get("output_dir", "generated/analog_harness/regression")
            output_dir = Path(str(raw_output))
            if not output_dir.is_absolute():
                output_dir = REPO_ROOT / output_dir
        else:
            output_dir = output_override
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "summary.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        lines = [
            "# Analog Harness Regression",
            "",
            f"- Status: **{report['status'].upper()}**",
            f"- Mode: `{report['mode']}`",
            f"- Passed: {report['passed_case_count']}/{report['case_count']}",
            f"- Total runtime: `{report.get('total_runtime_s', 0)} s`",
        ]
        if report.get("preflight_errors"):
            lines.extend(["", "## Preflight", ""])
            lines.extend(f"- {error}" for error in report["preflight_errors"])
        lines.extend(
            [
                "",
                "| Design | Candidate | Status | Contract | Closure | Feasible | Reward | DRC | LVS | PVT | Runtime (s) | Feedback | Warm start | Failures |",
                "| --- | --- | --- | --- | --- | --- | ---: | ---: | --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for item in report["cases"]:
            lines.append(
                f"| {item['id']} | {item.get('candidate_id')} | {item['status']} | "
                f"{item.get('measurement_contract')} | {item.get('closure_level')} | "
                f"{item.get('performance_feasible')} | {item.get('reward')} | "
                f"{item.get('drc_count')} | {item.get('lvs_match')} | "
                f"{item.get('pvt_passed_corners')}/{item.get('pvt_total_corners')} | "
                f"{item.get('total_runtime_s')} | {item.get('feedback_transition_count')} | "
                f"{item.get('entered_warm_start_bank')} | "
                f"{', '.join(item.get('failures', [])) or 'none'} |"
            )
        environment = report.get("environment") or {}
        lines.extend(
            [
                "",
                "## Environment Evidence",
                "",
                f"- Docker daemon: `{environment.get('docker_daemon_available')}`; "
                f"`{(environment.get('docker') or {}).get('output')}`",
                f"- SKY130A: `{environment.get('SKY130A')}`",
                f"- Magic: `{(environment.get('magic') or {}).get('output')}`",
                f"- Netgen: `{_first_line((environment.get('netgen') or {}).get('output'))}`",
                f"- ngspice: `{_ngspice_version((environment.get('ngspice') or {}).get('output'))}`",
                f"- Git commit: `{(environment.get('git_commit') or {}).get('output')}`",
                f"- Git dirty: `{bool((environment.get('git_status') or {}).get('output'))}`",
                "",
                "## Feedback Evidence",
                "",
                "| Design | Trace | Proven / Total | Failure counts |",
                "| --- | --- | ---: | --- |",
            ]
        )
        for item in report["cases"]:
            lines.append(
                f"| {item['id']} | {item.get('feedback_trace_status')} | "
                f"{item.get('feedback_proven_transition_count', 0)} / "
                f"{item.get('feedback_transition_count', 0)} | "
                f"{json.dumps(item.get('failure_counts') or {}, sort_keys=True)} |"
            )
            for transition in item.get("feedback_transitions", []):
                if transition.get("proof_status") != "proven":
                    continue
                lines.extend(
                    [
                        "",
                        f"### {item['id']}: {transition.get('source_candidate')} -> "
                        f"{transition.get('candidate_id')}",
                        "",
                        f"- Router: `{transition.get('feedback_owner')} / "
                        f"{transition.get('feedback_action')}`",
                        f"- Parameter changes: `{json.dumps(transition.get('sizing_changes') or {}, sort_keys=True)}`",
                        f"- Metric changes: `{json.dumps(transition.get('metric_changes') or [], sort_keys=True)}`",
                        f"- Closure: `{transition.get('source_closure_level')} -> "
                        f"{transition.get('candidate_closure_level')}`",
                    ]
                )
        markdown = "\n".join(lines) + "\n"
        (output_dir / "summary.md").write_text(markdown, encoding="utf-8")
        (output_dir / "dac_baseline_report.md").write_text(markdown, encoding="utf-8")
        self._write_csv(output_dir / "summary.csv", report.get("cases", []))

    @staticmethod
    def _write_csv(path: Path, cases: list[dict[str, Any]]) -> None:
        fields = [
            "id", "candidate_id", "status", "measurement_contract", "closure_level",
            "performance_feasible", "reward", "drc_count", "lvs_match",
            "pvt_passed_corners", "pvt_total_corners", "candidate_count",
            "spice_call_count", "layout_call_count", "total_runtime_s",
            "feedback_transition_count", "entered_warm_start_bank", "failure_counts",
            "key_performance",
        ]
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            for case in cases:
                row = {key: case.get(key) for key in fields}
                for key in ("failure_counts", "key_performance"):
                    row[key] = json.dumps(row[key] or {}, sort_keys=True)
                writer.writerow(row)


def evaluate_regression_state(
    config: HarnessConfig,
    case: dict[str, Any],
    state: dict[str, Any],
) -> dict[str, Any]:
    failures: list[str] = []
    closure = str(state.get("closure_level", "L0_candidate_generated"))
    required_closure = str(case.get("required_closure", "L1_pre_layout_nominal"))
    if CLOSURE_RANK.get(closure, -1) < CLOSURE_RANK.get(required_closure, 999):
        failures.append(f"closure:{closure}<{required_closure}")
    evidence = {
        str(packet.get("stage")): packet
        for packet in state.get("evidence", [])
        if isinstance(packet, dict)
    }
    for stage in case.get("required_stages", []):
        status = str(evidence.get(str(stage), {}).get("status", "missing"))
        if status != "pass":
            failures.append(f"{stage}:{status}")
    layout = evidence.get("layout_verification", {})
    layout_metrics = layout.get("metrics", {}) if isinstance(layout, dict) else {}
    drc_count = layout_metrics.get("drc_count")
    lvs_match = layout_metrics.get("lvs_match")
    if case.get("require_drc_zero", True) and drc_count != 0:
        failures.append(f"drc_count:{drc_count}")
    if case.get("require_lvs_match", True) and str(lvs_match).lower() != "yes":
        failures.append(f"lvs_match:{lvs_match}")
    feasible = state.get("performance_feasible")
    if bool(case.get("require_performance_feasible", False)) and feasible is not True:
        failures.append(f"performance_feasible:{feasible}")
    expected_contract = str(config.data.get("simulation", {}).get("measurement_contract", ""))
    measured_contract = _measurement_contract(evidence)
    if bool(case.get("require_measurement_contract", True)) and measured_contract != expected_contract:
        failures.append(f"measurement_contract:{measured_contract}!={expected_contract}")
    return {
        "status": "pass" if not failures else "fail",
        "circuit_kind": config.circuit_kind,
        "closure_level": closure,
        "required_closure": required_closure,
        "performance_feasible": feasible,
        "measurement_contract": measured_contract,
        "drc_count": drc_count,
        "lvs_match": lvs_match,
        "failures": failures,
    }


def _candidate_ids(config: HarnessConfig) -> set[str]:
    return {path.name for path in config.run_dir.glob("cand_*") if path.is_dir()}


def _isolated_config(config: HarnessConfig, run_dir: Path) -> HarnessConfig:
    data = copy.deepcopy(config.data)
    data.setdefault("paths", {})["runs_dir"] = str(run_dir)
    data.setdefault("knowledge_transfer", {})["archive_dir"] = str(
        run_dir / "knowledge_transfer"
    )
    return HarnessConfig(path=config.path, data=data, repo_root=config.repo_root)


def _fresh_command(manifest: Path, fresh_root: Path, design: str) -> str:
    return (
        "SKY130A=$SKY130A python3 -m tools.analog_harness.cli regression "
        f"--manifest {manifest} --execute --fresh-root {fresh_root} --design {design} --archive"
    )


def collect_run_statistics(
    config: HarnessConfig,
    best_state: dict[str, Any],
    elapsed_s: float,
    run_summary: dict[str, Any],
) -> dict[str, Any]:
    states = CandidateStore(config.run_dir).read_candidate_states()
    spice_calls = 0
    layout_calls = 0
    failure_counts: dict[str, int] = {}
    for state in states:
        for packet in state.get("evidence", []):
            if not isinstance(packet, dict):
                continue
            stage = str(packet.get("stage", "unknown"))
            if stage in {"pre_sim", "post_sim"}:
                spice_calls += 1
            elif stage == "pvt_sim":
                metrics = packet.get("metrics") or {}
                spice_calls += int(metrics.get("pvt_total_corners") or 1)
            elif stage == "layout_verification":
                layout_calls += 1
            if packet.get("status") not in {"pass", "skipped"}:
                key = f"stage:{stage}:{packet.get('status')}"
                failure_counts[key] = failure_counts.get(key, 0) + 1
        for request in state.get("feedback_requests", []):
            if not isinstance(request, dict):
                continue
            key = f"{request.get('owner')}:{request.get('action')}"
            failure_counts[key] = failure_counts.get(key, 0) + 1
    evidence = {
        str(packet.get("stage")): packet
        for packet in best_state.get("evidence", [])
        if isinstance(packet, dict)
    }
    pvt_metrics = dict(evidence.get("pvt_sim", {}).get("metrics") or {})
    evaluation_metrics = dict(
        (best_state.get("performance_evaluation") or {}).get("metrics") or {}
    )
    key_performance = {
        name: evaluation_metrics.get(name)
        for name in config.performance
        if name in evaluation_metrics
    }
    bank_path = config.run_dir / "knowledge_transfer" / "warm_start_bank.json"
    bank_ids: set[str] = set()
    if bank_path.is_file():
        try:
            bank = json.loads(bank_path.read_text(encoding="utf-8"))
            bank_ids = {str(item.get("candidate_id")) for item in bank.get("records", [])}
        except (OSError, json.JSONDecodeError):
            pass
    trace_path = config.run_dir / "feedback_trace.json"
    trace: dict[str, Any] = {}
    if trace_path.is_file():
        try:
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {
        "reward": best_state.get("reward"),
        "candidate_count": len(states),
        "spice_call_count": spice_calls,
        "layout_call_count": layout_calls,
        "total_runtime_s": round(elapsed_s, 3),
        "failure_counts": failure_counts,
        "feedback_transition_count": run_summary.get("feedback_trace_transition_count", 0),
        "feedback_proven_transition_count": run_summary.get(
            "feedback_trace_proven_transition_count", 0
        ),
        "feedback_trace_status": run_summary.get("feedback_trace_status"),
        "feedback_transitions": list(trace.get("transitions") or []),
        "entered_warm_start_bank": str(best_state.get("candidate_id")) in bank_ids,
        "warm_start_bank": str(bank_path),
        "pvt_passed_corners": pvt_metrics.get("pvt_passed_corners"),
        "pvt_total_corners": pvt_metrics.get("pvt_total_corners"),
        "key_performance": key_performance,
    }


def collect_environment_evidence() -> dict[str, Any]:
    docker = _command_evidence(["docker", "version", "--format", "client={{.Client.Version}} server={{.Server.Version}}"])
    return {
        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": platform.platform(),
        "python": platform.python_version(),
        "docker": docker,
        "docker_daemon_available": docker["returncode"] == 0,
        "SKY130A": os.environ.get("SKY130A"),
        "magic": _command_evidence(["magic", "--version"]),
        "netgen": _command_evidence([shutil.which("netgen") or shutil.which("netgen-lvs") or "netgen", "-batch"]),
        "ngspice": _command_evidence(["ngspice", "--version"]),
        "git_commit": _command_evidence(["git", "rev-parse", "HEAD"]),
        "git_status": _command_evidence(["git", "status", "--short"]),
    }


def _command_evidence(command: list[str]) -> dict[str, Any]:
    try:
        result = subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            check=False,
            text=True,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"command": command, "returncode": None, "output": str(exc)}
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    return {"command": command, "returncode": result.returncode, "output": output}


def _first_line(value: Any) -> str:
    return str(value or "").splitlines()[0] if value else "unknown"


def _ngspice_version(value: Any) -> str:
    return next(
        (line.strip("* ") for line in str(value or "").splitlines() if "ngspice-" in line),
        "unknown",
    )


def _measurement_contract(evidence: dict[str, dict[str, Any]]) -> str | None:
    for stage in ("pvt_sim", "post_sim", "pre_sim"):
        packet = evidence.get(stage, {})
        contract = packet.get("artifacts", {}).get("measurement_contract")
        if contract:
            return str(contract)
        contract = packet.get("physical_feedback", {}).get("measurement_contract")
        if contract:
            return str(contract)
    return None


def execution_preflight() -> list[str]:
    """Check shared full-closure dependencies before allocating candidates."""

    errors: list[str] = []
    docker = shutil.which("docker")
    if docker is None:
        errors.append("docker_not_found")
    else:
        try:
            result = subprocess.run(
                [docker, "version", "--format", "{{.Server.Version}}"],
                capture_output=True,
                check=False,
                text=True,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"docker_unavailable:{exc}")
        else:
            if result.returncode != 0:
                detail = (result.stderr or result.stdout).strip().splitlines()
                errors.append(f"docker_unavailable:{detail[0] if detail else result.returncode}")
    for label, commands in (
        ("magic", ("magic",)),
        ("netgen", ("netgen", "netgen-lvs")),
        ("ngspice", ("ngspice",)),
    ):
        if not any(shutil.which(command) for command in commands):
            errors.append(f"{label}_not_found")
    raw_sky130a = os.environ.get("SKY130A", "").strip()
    sky130a = Path(raw_sky130a).expanduser()
    if not raw_sky130a or not sky130a.is_dir():
        errors.append("sky130a_not_found:set SKY130A to an installed sky130A directory")
    else:
        for relative in (
            "libs.tech/magic/sky130A.magicrc",
            "libs.tech/netgen/sky130A_setup.tcl",
        ):
            if not (sky130a / relative).is_file():
                errors.append(f"sky130a_file_missing:{relative}")
    return errors
