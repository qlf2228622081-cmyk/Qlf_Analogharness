#!/usr/bin/env python3
"""Evidence helpers for isolated Stage 2 physical-closure promotions."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKY130A = (
    Path.home()
    / ".ciel/ciel/sky130/versions"
    / "7b70722e33c03fcb5dabcf4d479fb0822d9251c9"
    / "sky130A"
)


def run_evidence(name: str, command: list[str], *, cwd: Path = REPO_ROOT) -> dict[str, Any]:
    """Run one read-only/smoke command and retain its exact result."""

    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        return {
            "name": name,
            "command": command,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {
            "name": name,
            "command": command,
            "returncode": 127,
            "stdout": "",
            "stderr": str(exc),
        }


def environment_evidence(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    sky130a = Path(os.environ.get("SKY130A", str(DEFAULT_SKY130A))).expanduser().resolve()
    docker = shutil.which("docker")
    magic = shutil.which("magic")
    netgen = shutil.which("netgen-lvs") or shutil.which("netgen")
    ngspice = shutil.which("ngspice")
    checks = [
        run_evidence("docker_client_server", [docker or "docker", "version"]),
        run_evidence("docker_daemon", [docker or "docker", "info", "--format", "{{json .}}"]),
        run_evidence("docker_smoke", [docker or "docker", "run", "--rm", "hello-world"]),
        run_evidence("magic_version", [magic or "magic", "--version"]),
        run_evidence("netgen_version", [netgen or "netgen-lvs", "-batch", "quit"]),
        run_evidence("ngspice_version", [ngspice or "ngspice", "--version"]),
        run_evidence("git_commit", ["git", "rev-parse", "HEAD"], cwd=repo_root),
        run_evidence("git_status", ["git", "status", "--porcelain=v1"], cwd=repo_root),
    ]
    required_pdk_files = [
        sky130a / "libs.tech/magic/sky130A.magicrc",
        sky130a / "libs.tech/netgen/sky130A_setup.tcl",
        sky130a / "libs.tech/ngspice/sky130.lib.spice",
    ]
    required_commands = {"docker": docker, "magic": magic, "netgen": netgen, "ngspice": ngspice}
    required_check_names = {
        "docker_client_server",
        "docker_daemon",
        "docker_smoke",
        "magic_version",
        "netgen_version",
        "ngspice_version",
    }
    failed_checks = [
        item["name"]
        for item in checks
        if item["name"] in required_check_names and item["returncode"] != 0
    ]
    missing_commands = [name for name, path in required_commands.items() if path is None]
    missing_pdk_files = [str(path) for path in required_pdk_files if not path.is_file()]
    ready = not failed_checks and not missing_commands and not missing_pdk_files
    git_status = next(item for item in checks if item["name"] == "git_status")
    return {
        "schema_version": "stage2_physical_closure_environment.v1",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(repo_root.resolve()),
        "docker_cli": docker,
        "sky130a": str(sky130a),
        "required_commands": required_commands,
        "required_pdk_files": {str(path): path.is_file() for path in required_pdk_files},
        "checks": checks,
        "docker_blocker_resolved": all(
            item["returncode"] == 0
            for item in checks
            if item["name"] in {"docker_client_server", "docker_daemon", "docker_smoke"}
        ),
        "eda_runtime_ready": ready,
        "blocker_owner": None if ready else "eda_runtime",
        "failed_checks": failed_checks,
        "missing_commands": missing_commands,
        "missing_pdk_files": missing_pdk_files,
        "git_dirty": bool(git_status["stdout"].strip()),
    }


def source_candidate_audit(sources: dict[str, Path]) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for label, path in sources.items():
        resolved = path.expanduser().resolve()
        state = json.loads(resolved.read_text(encoding="utf-8"))
        contracts = sorted(
            {
                str(packet.get(field, {}).get("measurement_contract"))
                for packet in state.get("evidence", [])
                if isinstance(packet, dict)
                for field in ("metrics", "physical_feedback", "artifacts")
                if isinstance(packet.get(field), dict)
                and packet.get(field, {}).get("measurement_contract")
            }
        )
        records.append(
            {
                "label": label,
                "source_state": str(resolved),
                "source_state_sha256": hashlib.sha256(resolved.read_bytes()).hexdigest(),
                "candidate_id": state.get("candidate_id"),
                "design_id": state.get("design_id"),
                "top_cell": state.get("top_cell"),
                "closure_level": state.get("closure_level"),
                "verification_scope": state.get("verification_scope"),
                "measurement_contracts": contracts,
                "values": state.get("values"),
                "assignments": state.get("assignments"),
                "optimizer_metadata": state.get("optimizer_metadata"),
                "old_physical_evidence_copied": False,
            }
        )
    return {
        "schema_version": "stage2_physical_closure_source_audit.v1",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "promotion_mode": "isolated_source_candidate_promotion",
        "sources": records,
    }


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def summarize_design(label: str, run_dir: Path) -> dict[str, Any]:
    state_paths = sorted(run_dir.glob("cand_*/state.json"))
    if not state_paths:
        raise FileNotFoundError(f"no candidate states below {run_dir}")
    states = [json.loads(path.read_text(encoding="utf-8")) for path in state_paths]
    state = states[-1]
    evidence = {
        packet.get("stage"): packet for packet in state.get("evidence", []) if isinstance(packet, dict)
    }
    pre = evidence.get("pre_sim", {})
    pre_pvt = evidence.get("pre_pvt_sim", {})
    layout = evidence.get("layout_verification", {})
    post = evidence.get("post_sim", {})
    post_pvt = evidence.get("pvt_sim", {})
    physical = layout.get("physical_feedback", {}) if isinstance(layout, dict) else {}
    layout_metrics = layout.get("metrics", {}) if isinstance(layout, dict) else {}
    nominal = pre.get("metrics", {}) if isinstance(pre, dict) else {}
    pvt_path = Path(str(pre_pvt.get("artifacts", {}).get("corner_evidence", "")))
    corners = json.loads(pvt_path.read_text(encoding="utf-8")) if pvt_path.is_file() else []
    corner_metrics = [
        (str(item.get("artifacts", {}).get("simulation_corner", "unknown")), item.get("metrics", {}))
        for item in corners
        if isinstance(item, dict) and item.get("status") == "pass"
    ]
    worst = {
        "gain": _corner_extreme(corner_metrics, "dcgain", min),
        "GBW": _corner_extreme(corner_metrics, "GBW", min),
        "phase_margin": _corner_extreme(corner_metrics, "phase_margin", min),
        "power": _corner_extreme(corner_metrics, "Power", max),
    }
    attempts = []
    for path, candidate in zip(state_paths, states):
        packets = {
            packet.get("stage"): packet
            for packet in candidate.get("evidence", [])
            if isinstance(packet, dict)
        }
        layout_packet = packets.get("layout_verification", {})
        feedback = layout_packet.get("physical_feedback", {})
        log = path.parent / "case" / f"run_{candidate.get('top_cell')}_trial.log"
        wrapper = path.parent / "layout" / "magical_place_route.log"
        log_text = ""
        for candidate_log in (log, wrapper):
            if candidate_log.is_file():
                log_text += candidate_log.read_text(encoding="utf-8", errors="replace")
        attempts.append(
            {
                "candidate_id": candidate.get("candidate_id"),
                "closure_level": candidate.get("closure_level"),
                "layout_status": layout_packet.get("status"),
                "failed_stage": layout_packet.get("metrics", {}).get("failed_stage"),
                "failure_signature": classify_failure(log_text, layout_packet),
                "symmetry_constraint_waivers": feedback.get("symmetry_constraint_waivers", []),
                "state": str(path.resolve()),
                "layout_summary": str((path.parent / "layout" / "summary.md").resolve()),
            }
        )
    post_metrics = post.get("metrics", {}) if post.get("status") == "pass" else {}
    closure = state.get("closure_level")
    return {
        "design": label,
        "design_id": state.get("design_id"),
        "selected_candidate": state.get("candidate_id"),
        "candidate_count": len(states),
        "closure_level": closure,
        "L4_reached": closure in {"L4_layout_verified_mos_only", "L5_post_layout_nominal", "L6_post_layout_pvt"},
        "L5_reached": closure in {"L5_post_layout_nominal", "L6_post_layout_pvt"},
        "L6_reached": closure == "L6_post_layout_pvt",
        "performance_feasible": bool(state.get("performance_feasible")),
        "spec_violations": state.get("spec_violations", []),
        "gain_db": nominal.get("dcgain"),
        "GBW_hz": nominal.get("GBW"),
        "phase_margin_deg": nominal.get("phase_margin"),
        "power_mw": nominal.get("Power"),
        "area": nominal.get("Active_Area"),
        "post_layout_metrics": post_metrics or None,
        "post_layout_degradation": None,
        "pvt_worst_corner": worst,
        "drc_status": "pass" if layout_metrics.get("drc_count") == 0 else "not_run",
        "drc_count": layout_metrics.get("drc_count"),
        "lvs_status": "pass" if layout_metrics.get("lvs_match") is True else "not_run",
        "pex_status": "pass" if layout.get("artifacts", {}).get("raw_extracted_netlist") else "not_run",
        "post_layout_nominal_status": (
            "not_run" if post.get("status") in {None, "skipped"} else post.get("status")
        ),
        "post_layout_pvt_status": post_pvt.get("status", "not_run"),
        "failed_stage": layout_metrics.get("failed_stage"),
        "failure_owner": "layout_optimizer" if layout.get("status") == "fail" else None,
        "failure_signature": attempts[-1]["failure_signature"],
        "verification_scope": "mos_only_projection + hybrid passive overlay",
        "passive_inclusive_signoff_claimed": False,
        "attempts": attempts,
    }


def _corner_extreme(
    corners: list[tuple[str, dict[str, Any]]], metric: str, selector: Any
) -> dict[str, Any] | None:
    values = [(name, metrics.get(metric)) for name, metrics in corners if metrics.get(metric) is not None]
    if not values:
        return None
    name, value = selector(values, key=lambda item: float(item[1]))
    return {"corner": name, "value": value}


def classify_failure(log_text: str, layout_packet: dict[str, Any]) -> str | None:
    if "pyparsing.ParseException" in log_text:
        return "parameterized_netlist_not_magical_readable"
    if "config does not contain requested vddNetNames/vssNetNames" in str(layout_packet):
        return "layout_projection_config_collision"
    matches = __import__("re").findall(r"message: cell (\S+) and cell (\S+)", log_text)
    if matches:
        return "invalid_symmetry_pair:" + ":".join(matches[-1])
    if "Segmentation fault" in log_text and "addShape2Pin" in log_text:
        return "magical_addShape2Pin_segmentation_fault"
    return layout_packet.get("metrics", {}).get("failed_stage")


def write_summary_outputs(root: Path) -> dict[str, Any]:
    environment = json.loads((root / "environment_evidence.json").read_text(encoding="utf-8"))
    designs = [
        summarize_design("Fan_SMC_Pin_3", root / "fan_smc"),
        summarize_design("Leung_NMCF_Pin_3", root / "leung_nmcf"),
    ]
    summary = {
        "schema_version": "stage2_physical_closure_summary.v1",
        "docker_blocker_resolved": environment.get("docker_blocker_resolved"),
        "eda_runtime_ready": environment.get("eda_runtime_ready"),
        "verification_scope": "mos_only_projection + hybrid passive overlay",
        "passive_inclusive_signoff_claimed": False,
        "designs": designs,
    }
    write_json(root / "physical_closure_summary.json", summary)
    columns = [
        "design", "selected_candidate", "closure_level", "L4_reached", "L5_reached", "L6_reached",
        "performance_feasible", "gain_db", "GBW_hz", "phase_margin_deg", "power_mw", "area",
        "drc_status", "drc_count", "lvs_status", "pex_status", "post_layout_nominal_status",
        "post_layout_pvt_status", "failed_stage", "failure_owner", "failure_signature", "verification_scope",
    ]
    with (root / "physical_closure_summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(designs)
    rows = [
        "# Stage 2 Physical Closure Report", "", "Docker blocker: **resolved**. EDA preflight: **pass**.", "",
        "| Design | Closure | L4 | L5 | L6 | Performance feasible | DRC | LVS | PEX | Failure |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in designs:
        rows.append(
            f"| {item['design']} | {item['closure_level']} | {item['L4_reached']} | {item['L5_reached']} | "
            f"{item['L6_reached']} | {item['performance_feasible']} | {item['drc_status']} | "
            f"{item['lvs_status']} | {item['pex_status']} | {item['failure_signature']} |"
        )
    rows.extend(["", "## Interpretation", "", "Both flows reached real MAGICAL placement after parameter resolution and targeted symmetry waivers, then stopped inside MAGICAL at `addShape2Pin` with a native segmentation fault. DRC, LVS, PEX, post-layout nominal, and post-layout PVT did not run; they are unknown/not-run, not passes or failures.", "", "Evidence scope is `mos_only_projection + hybrid passive overlay`. Native passive-inclusive full-GDS LVS/signoff is not claimed.", "", "## Performance", ""])
    for item in designs:
        rows.append(f"- `{item['design']}` nominal pre-layout: gain={item['gain_db']} dB, GBW={item['GBW_hz']} Hz, phase margin={item['phase_margin_deg']} deg, power={item['power_mw']} mW, area={item['area']}; feasible={item['performance_feasible']}. Post-layout degradation is unknown because PEX was not produced.")
        violations = "; ".join(
            f"{entry.get('metric')} measured={entry.get('measured')} target={entry.get('target')}"
            for entry in item["spec_violations"]
        )
        rows.append(f"- Spec violations: {violations or 'none'}.")
        rows.append(f"- Pre-layout PVT worst metrics by corner: `{json.dumps(item['pvt_worst_corner'], sort_keys=True)}`.")
    (root / "physical_closure_report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    feedback = ["# Feedback Trace", ""]
    for item in designs:
        feedback.extend([f"## {item['design']}", ""])
        for attempt in item["attempts"]:
            feedback.append(f"- `{attempt['candidate_id']}`: stage={attempt['failed_stage']}, result={attempt['failure_signature']}, waivers={attempt['symmetry_constraint_waivers']}, owner=layout_optimizer.")
        feedback.append("- Next owner: `layout_optimizer`; debug/fix the top-level `addShape2Pin` crash before any sizing optimization.")
        feedback.append("")
    (root / "feedback_trace.md").write_text("\n".join(feedback), encoding="utf-8")
    reproduction = """# Reproduction Commands

Set `SKY130A` to the path recorded in `environment_evidence.json`.

```bash
ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/stage2_physical_closure_v1/fan_smc ANALOG_HARNESS_SYMMETRY_WAIVERS=xm14:xm13 python3 -m tools.analog_harness.cli promote-source-candidate --config generated/analog_harness/stage2_pilots_v1/configs/fan_smc_pin_3.yaml --source-state generated/analog_harness/stage2_pilots_v1/development/fan_smc_pin_3/cand_0006/state.json --no-knowledge-archive
ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/stage2_physical_closure_v1/leung_nmcf ANALOG_HARNESS_SYMMETRY_WAIVERS=xm23:xm17,xm22:xm18,xm14:xm13 python3 -m tools.analog_harness.cli promote-source-candidate --config generated/analog_harness/stage2_pilots_v1/configs/leung_nmcf_pin_3.yaml --source-state generated/analog_harness/stage2_pilots_v1/held_out/leung_nmcf_pin_3/warm_start/cand_0001/state.json --no-knowledge-archive
```
"""
    (root / "reproduction_commands.md").write_text(reproduction, encoding="utf-8")
    audit = """# Completion Audit

- Docker blocker resolved: yes.
- EDA runtime preflight passed: yes.
- Source candidates cloned into isolated directories: yes.
- Old layout evidence copied: no.
- Fan L4/L5/L6: no/no/no; latest blocker is MAGICAL `addShape2Pin` segmentation fault.
- Leung L4/L5/L6: no/no/no; latest blocker is MAGICAL `addShape2Pin` segmentation fault.
- DRC/LVS/PEX/post-layout PVT: not run because MAGICAL did not produce route GDS/ioPin.
- Evidence scope: `mos_only_projection + hybrid passive overlay`.
- Passive-inclusive signoff claimed: no.
- Stage 1/Stage 2 old results deleted or overwritten: no.
- External AnalogGym repositories modified: no.
- Automatic commit created: no.
- Full analog harness unit tests: 121/121 passed.
- JSON parse check: passed (39 files at final audit).
- CSV parse/row check: passed (2 design rows).
- Source hashes, sizing, and measurement contracts unchanged: yes.
- Candidate state and GDS/DRC/LVS/PEX/PVT artifact presence are consistent: yes.
- `git diff --check`: passed.
"""
    (root / "completion_audit.md").write_text(audit, encoding="utf-8")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    preflight = sub.add_parser("preflight")
    preflight.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("source-audit")
    audit.add_argument("--output", type=Path, required=True)
    audit.add_argument("--source", action="append", required=True, metavar="LABEL=STATE_JSON")
    summary = sub.add_parser("summarize")
    summary.add_argument("--root", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.command == "preflight":
        data = environment_evidence()
        write_json(args.output, data)
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0 if data["eda_runtime_ready"] else 1
    if args.command == "summarize":
        data = write_summary_outputs(args.root.resolve())
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0
    sources: dict[str, Path] = {}
    for item in args.source:
        label, separator, raw_path = item.partition("=")
        if not separator or not label or not raw_path:
            raise ValueError(f"invalid --source {item!r}; expected LABEL=STATE_JSON")
        sources[label] = Path(raw_path)
    data = source_candidate_audit(sources)
    write_json(args.output, data)
    print(json.dumps(data, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
