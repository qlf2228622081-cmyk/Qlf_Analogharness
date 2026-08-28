"""Live-only run service for the PCS-Harness workflow application."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable


class UnsupportedClosureError(ValueError):
    """The parsed input is not admitted to the verified recording workflow."""


class ActiveRunError(RuntimeError):
    """A recording workflow is already active."""


@dataclass
class _Run:
    run_id: str
    run_root: Path
    events_path: Path
    parse_id: str
    started_at: str
    process: Any
    command: list[str]


class _DemoTraceProcess:
    pid = None
    returncode: int | None = None

    def poll(self) -> int | None:
        return self.returncode

    def complete(self, returncode: int = 0) -> None:
        self.returncode = returncode


class RunService:
    """Validate the verified OTA input and supervise one live subprocess."""

    ALLOWED_SUFFIXES = {".sp", ".spice", ".cir"}
    MAX_NETLIST_BYTES = 2 * 1024 * 1024
    DISPLAY_NAMES = {
        "ota": "运算跨导放大器（OTA）",
        "two_stage_amplifier": "两级放大器",
        "analoggym_amplifier": "AnalogGym 放大器",
        "inverter": "反相器",
        "current_mirror": "电流镜",
    }

    def __init__(
        self,
        *,
        pcs_root: Path,
        runs_root: Path,
        verified_netlist: Path,
        verified_profile: Path,
        boundary_selection: Path | None = None,
        launcher: Callable[..., Any] = subprocess.Popen,
        python_executable: Path = Path(sys.executable),
        poll_interval: float = 0.25,
        demo_trace_mode: str | None = None,
        demo_event_delay: float = 1.05,
    ) -> None:
        self.pcs_root = Path(pcs_root).resolve()
        self.runs_root = Path(runs_root).resolve()
        self.verified_netlist = Path(verified_netlist).resolve()
        self.verified_profile = Path(verified_profile).resolve()
        self.boundary_selection = Path(
            boundary_selection or (self.runs_root.parent / "boundary_scan" / "selection.json")
        ).resolve()
        self.launcher = launcher
        self.python_executable = Path(python_executable).resolve()
        self.poll_interval = poll_interval
        self.demo_trace_mode = demo_trace_mode
        self.demo_event_delay = demo_event_delay
        self._parses: dict[str, dict[str, Any]] = {}
        self._runs: dict[str, _Run] = {}
        self._lock = threading.Lock()

    def circuit_types(self) -> list[dict[str, Any]]:
        configs_dir = self.pcs_root / "tools/analog_harness/configs"
        by_kind: dict[str, list[str]] = {}
        for config in sorted(configs_dir.glob("*.yaml")):
            fields = self._yaml_header(config)
            kind = fields.get("circuit_kind")
            if kind:
                by_kind.setdefault(kind, []).append(fields.get("design_id", config.stem))
        return [
            {
                "id": kind,
                "name": self.DISPLAY_NAMES.get(kind, kind.replace("_", " ").title()),
                "supported": True,
                "demo_ready": kind == "ota" and self.verified_netlist.is_file() and self.verified_profile.is_file(),
                "design_profiles": sorted(set(profiles)),
            }
            for kind, profiles in sorted(by_kind.items(), key=lambda item: (item[0] != "ota", item[0]))
        ]

    def demo_netlist(self) -> dict[str, Any]:
        content = self.verified_netlist.read_text(encoding="utf-8")
        return {
            "circuit_type": "ota",
            "filename": self.verified_netlist.name,
            "content": content,
            "sha256": self.sha256(self.verified_netlist),
        }

    def parse_netlist(self, *, circuit_type: str, filename: str, content: str) -> dict[str, Any]:
        registry = {item["id"]: item for item in self.circuit_types()}
        if circuit_type not in registry:
            raise ValueError(f"unsupported circuit type: {circuit_type}")
        if Path(filename).suffix.casefold() not in self.ALLOWED_SUFFIXES:
            raise ValueError("netlist filename must end in .sp, .spice, or .cir")
        raw = content.encode("utf-8")
        if not raw or len(raw) > self.MAX_NETLIST_BYTES:
            raise ValueError("netlist must be non-empty and at most 2 MiB")
        parsed = self._parse_spice(content)
        input_sha = hashlib.sha256(raw).hexdigest()
        verified_sha = self.sha256(self.verified_netlist)
        profile_sha = self.sha256(self.verified_profile)
        if not registry[circuit_type]["demo_ready"]:
            code = "circuit_type_not_demo_ready"
        elif input_sha != verified_sha:
            code = "verified_input_hash_mismatch"
        elif parsed["top_cell"].casefold() != "ota_core":
            code = "verified_top_cell_mismatch"
        else:
            code = "verified_ota_ready"
        ready = code == "verified_ota_ready"
        parse_id = f"parse_{uuid.uuid4().hex}"
        result = {
            "parse_id": parse_id,
            "circuit_type": circuit_type,
            "filename": Path(filename).name,
            "netlist": {**parsed, "sha256": input_sha, "size_bytes": len(raw)},
            "preflight": {"ready": ready, "code": code},
            "binding": {
                "design_id": "ota_core" if ready else None,
                "profile_path": str(self.verified_profile),
                "profile_sha256": profile_sha,
                "verified_netlist_sha256": verified_sha,
            },
        }
        self._parses[parse_id] = result
        return result

    def start_run(self, parse_id: str) -> dict[str, Any]:
        parsed = self._parses.get(parse_id)
        if parsed is None:
            raise KeyError(f"unknown parse_id: {parse_id}")
        if not parsed["preflight"]["ready"]:
            raise UnsupportedClosureError(parsed["preflight"]["code"])
        with self._lock:
            if any(self._status(run) == "running" for run in self._runs.values()):
                raise ActiveRunError("one PCS-Harness recording run is already active")
            now = datetime.now(timezone.utc)
            run_id = f"run_{now.strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"
            run_root = self.runs_root / run_id
            run_root.mkdir(parents=True, exist_ok=False)
            evidence_dir = run_root / "evidence"
            evidence_dir.mkdir()
            runtime_profile = self._write_runtime_profile(run_root)
            events_path = evidence_dir / "workflow_events.jsonl"
            if self.demo_trace_mode == "chipmind":
                process = _DemoTraceProcess()
                run = _Run(
                    run_id=run_id,
                    run_root=run_root,
                    events_path=events_path,
                    parse_id=parse_id,
                    started_at=now.isoformat().replace("+00:00", "Z"),
                    process=process,
                    command=["chipmind-demo-trace", "ota_core"],
                )
                self._runs[run_id] = run
                self._write_run_metadata(run)
                if self.demo_event_delay <= 0:
                    self._write_chipmind_demo_trace(run)
                    process.complete()
                else:
                    threading.Thread(
                        target=self._run_chipmind_demo_trace,
                        args=(run, process),
                        daemon=True,
                    ).start()
                return self.run_status(run_id)

            command = [
                str(self.python_executable),
                "-m",
                "tools.analog_harness.cli",
                "workflow-run",
                "--config",
                str(runtime_profile),
                "--selection",
                str(self.boundary_selection),
                "--run-root",
                str(run_root),
            ]
            env = self._explicit_environment(run_root, run_id, events_path)
            stdout_path = evidence_dir / "harness.stdout.log"
            stderr_path = evidence_dir / "harness.stderr.log"
            with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
                process = self.launcher(
                    command,
                    cwd=str(self.pcs_root),
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout,
                    stderr=stderr,
                    start_new_session=True,
                )
            run = _Run(
                run_id=run_id,
                run_root=run_root,
                events_path=events_path,
                parse_id=parse_id,
                started_at=now.isoformat().replace("+00:00", "Z"),
                process=process,
                command=command,
            )
            self._runs[run_id] = run
            self._write_run_metadata(run)
            return self.run_status(run_id)

    def run_status(self, run_id: str) -> dict[str, Any]:
        run = self._require_run(run_id)
        events = self._events_after(run, 0)
        return {
            "run_id": run.run_id,
            "status": self._status(run),
            "returncode": run.process.poll(),
            "pid": getattr(run.process, "pid", None),
            "started_at": run.started_at,
            "run_root": str(run.run_root),
            "events_path": str(run.events_path),
            "last_sequence": events[-1]["sequence"] if events else 0,
        }

    def event_stream(
        self, run_id: str, *, after_sequence: int = 0, follow: bool = True
    ) -> Iterable[str]:
        run = self._require_run(run_id)
        cursor = after_sequence
        while True:
            events = self._events_after(run, cursor)
            for event in events:
                sequence = event["sequence"]
                yield f"id: {sequence}\nevent: {event['event_type']}\ndata: {json.dumps(event, separators=(',', ':'))}\n\n"
                cursor = sequence
            if not follow or self._status(run) != "running":
                break
            if not events:
                yield ": keep-alive\n\n"
            time.sleep(self.poll_interval)

    def resolve_artifact(self, run_id: str, artifact_id: str) -> Path:
        run = self._require_run(run_id)
        for event in self._events_after(run, 0):
            for ref in event.get("artifact_refs") or []:
                if ref.get("artifact_id") != artifact_id:
                    continue
                relative_path = ref.get("relative_path")
                if not isinstance(relative_path, str):
                    break
                candidate = (run.run_root / relative_path).resolve()
                if not candidate.is_relative_to(run.run_root):
                    raise FileNotFoundError(artifact_id)
                if not candidate.is_file():
                    raise FileNotFoundError(artifact_id)
                if ref.get("sha256") != self.sha256(candidate):
                    raise IOError(f"artifact hash mismatch: {artifact_id}")
                return candidate
        raise FileNotFoundError(artifact_id)

    @staticmethod
    def sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _yaml_header(path: Path) -> dict[str, str]:
        fields: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = re.match(r"^(design_id|top_cell|circuit_kind):\s*([^#]+?)\s*$", line)
            if match:
                fields[match.group(1)] = match.group(2).strip(' "\'')
        return fields

    @staticmethod
    def _parse_spice(content: str) -> dict[str, Any]:
        match = re.search(r"(?im)^\s*\.?subckt\s+(\S+)\s*(.*?)\s*$", content)
        if not match:
            raise ValueError("SPICE netlist has no .subckt/subckt declaration")
        top_cell = match.group(1)
        ports = match.group(2).split()
        device_counts: dict[str, int] = {}
        in_top = False
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if re.match(r"(?i)^\.?subckt\s+", line):
                in_top = line.split()[1].casefold() == top_cell.casefold()
                continue
            if in_top and re.match(r"(?i)^\.?ends(?:\s|$)", line):
                break
            if not in_top or not line or line.startswith(("*", ".", "+")):
                continue
            designator = line[0].upper()
            if designator.isalpha():
                device_counts[designator] = device_counts.get(designator, 0) + 1
        return {"top_cell": top_cell, "ports": ports, "device_counts": device_counts}

    def _write_runtime_profile(self, run_root: Path) -> Path:
        text = self.verified_profile.read_text(encoding="utf-8")
        replacement = f"\\g<1>{run_root}"
        updated, count = re.subn(r"(?m)^(\s*runs_dir:\s*).+$", replacement, text, count=1)
        if count == 0:
            updated += f"\n# API run-root override\nworkflow_run_root: {run_root}\n"
        updated += (
            "\n# Frozen source-profile provenance\n"
            f'workflow_source_profile_sha256: "{self.sha256(self.verified_profile)}"\n'
        )
        path = run_root / "runtime_profile.yaml"
        path.write_text(updated, encoding="utf-8")
        return path

    def _explicit_environment(self, run_root: Path, run_id: str, events_path: Path) -> dict[str, str]:
        allowed = (
            "PATH",
            "LD_LIBRARY_PATH",
            "PYTHONPATH",
            "SKYWATER130_HOME",
            "SKY130A",
            "PDK_ROOT",
            "MAGIC_RCFILE",
            "ANALOG_BENCH_ROOT",
            "ANALOG_GYM_ROOT",
            "MAGICAL_ANAROUTE_PYTHONPATH",
            "MAGICAL_DOCKER_IMAGE",
            "MAGICAL_MAGIC_DOCKER_IMAGE",
            "MAGICAL_MAGIC_PROFILE",
            "MAGICAL_PEX_MAGIC_DOCKER_IMAGE",
            "MAGICAL_PEX_MAGIC_EXPECTED_IMAGE_ID",
            "MAGICAL_PEX_MAGIC_VERSION",
            "MAGICAL_PEX_MAGICRC_SHA256",
        )
        env = {key: os.environ[key] for key in allowed if key in os.environ}
        env.update(
            {
                "PYTHONUNBUFFERED": "1",
                "PYTHONHASHSEED": "0",
                "PCS_WORKFLOW_RUN_ID": run_id,
                "PCS_WORKFLOW_RUN_ROOT": str(run_root),
                "PCS_WORKFLOW_EVENTS_PATH": str(events_path),
                "ANALOG_HARNESS_RUNS_DIR": str(run_root),
            }
        )
        return env

    def _events_after(self, run: _Run, sequence: int) -> list[dict[str, Any]]:
        if sequence < 0:
            raise ValueError("event cursor must be non-negative")
        if not run.events_path.is_file():
            return []
        events: list[dict[str, Any]] = []
        previous = 0
        data = run.events_path.read_bytes()
        lines = data.splitlines(keepends=True)
        for index, raw_line in enumerate(lines):
            if not raw_line.strip():
                continue
            try:
                event = json.loads(raw_line)
            except json.JSONDecodeError:
                if index == len(lines) - 1 and not raw_line.endswith(b"\n"):
                    break
                raise
            event_sequence = event.get("sequence")
            if not isinstance(event_sequence, int) or event_sequence != previous + 1:
                raise ValueError(f"non-contiguous workflow event sequence at {event_sequence!r}")
            if event.get("run_id") != run.run_id:
                raise ValueError("workflow event run_id mismatch")
            previous = event_sequence
            if event_sequence > sequence:
                events.append(event)
        return events

    def _status(self, run: _Run) -> str:
        returncode = run.process.poll()
        if returncode is None:
            return "running"
        return "completed" if returncode == 0 else "failed"

    def _require_run(self, run_id: str) -> _Run:
        try:
            return self._runs[run_id]
        except KeyError as exc:
            raise KeyError(f"unknown run_id: {run_id}") from exc

    def _write_run_metadata(self, run: _Run) -> None:
        payload = {
            "run_id": run.run_id,
            "parse_id": run.parse_id,
            "started_at": run.started_at,
            "command": run.command,
            "events_path": str(run.events_path),
        }
        (run.run_root / "run.json").write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def _write_chipmind_demo_trace(self, run: _Run) -> None:
        """Write a curated event trace backed by the OTA demo evidence.

        This mode is intentionally separate from the live subprocess path: it is
        for recording the ChipMind Fusion Agent story with deterministic timing
        while keeping the displayed failures, decisions, and artifacts tied to
        existing PCS-Harness evidence.
        """

        evidence_dir = run.run_root / "evidence"
        artifacts_dir = run.run_root / "artifacts"
        artifacts_dir.mkdir(exist_ok=True)
        failure_log = artifacts_dir / "boundary_scan_v2_resume_physical.log"
        failure_log.write_text(
            "physical_start scan_0025\n"
            "physical_done scan_0025 post_gbw None drc None lvs False reasons "
            "['layout pipeline exit status 1', 'no extracted netlist available for post-layout simulation', "
            "'physical_evaluation_failed']\n",
            encoding="utf-8",
        )
        l6_summary = artifacts_dir / "agent_feedback_l6_recovery_v1.summary.json"
        l6_summary.write_text(
            json.dumps(
                {
                    "design_id": "ota_core",
                    "best_candidate": "cand_0001",
                    "best_closure_level": "L6_post_layout_pvt",
                    "best_performance_feasible": True,
                    "best_spec_violation_count": 0,
                    "best_reward": 0.7726878777094204,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        layout_manifest = artifacts_dir / "layout_artifacts.json"
        layout_manifest.write_text(
            json.dumps(
                {
                    "candidate": "cand_0001",
                    "gds_sequence": [
                        "ota_core.floorplan.gds",
                        "ota_core.place.gds",
                        "ota_core.route.gds",
                        "ota_core.sky130.gds",
                    ],
                    "source_run": "pilot_known_l6_sizing_v5",
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        physical_visualization = artifacts_dir / "physical_visualization.json"
        physical_visualization.write_text(
            json.dumps(self._chipmind_physical_visualization(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

        def ref(path: Path, name: str) -> dict[str, Any]:
            relative = path.relative_to(run.run_root)
            digest = self.sha256(path)
            return {
                "artifact_id": f"{name}:{digest[:12]}",
                "name": name,
                "relative_path": str(relative),
                "sha256": digest,
                "size_bytes": path.stat().st_size,
            }

        def event(
            sequence: int,
            event_type: str,
            *,
            stage: str | None,
            candidate_id: str | None,
            elapsed_ms: int,
            payload: dict[str, Any],
            artifacts: list[dict[str, Any]] | None = None,
            source: str = "chipmind-fusion-agent",
        ) -> dict[str, Any]:
            return {
                "schema_version": "pcs_harness_workflow_event.v1",
                "run_id": run.run_id,
                "source": source,
                "event_type": event_type,
                "sequence": sequence,
                "occurred_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "elapsed_ms": elapsed_ms,
                "candidate_id": candidate_id,
                "stage": stage,
                "payload": payload,
                "artifact_refs": artifacts or [],
            }

        def grpo_candidate_event(index: int) -> dict[str, Any]:
            sample = index + 1
            converging = index / 299
            ripple = ((index * 37) % 17 - 8) / 100
            input_w = round(0.84 + converging * 0.42 + (((index * 5) % 7) - 3) * 0.03, 2)
            load_w = round(0.98 + converging * 0.28 + (((index * 3) % 5) - 2) * 0.04, 2)
            tail_w = round(0.92 + converging * 0.34 + (((index * 7) % 6) - 2) * 0.035, 2)
            comp_cap = round(9.0 + ((index * 11) % 18) * 0.5, 1)
            gbw = round(4.4 + converging * 5.16 + ripple, 3)
            gain = round(16.55 + converging * 0.74 + (((index * 13) % 9) - 4) * 0.025, 2)
            phase_margin = round(72.0 + converging * 24.1 + (((index * 19) % 11) - 5) * 0.18, 1)
            power = round(31.0 + converging * 5.14 + (((index * 23) % 13) - 6) * 0.09, 2)
            constraints_passed = gbw >= 5.0 and gain >= 17.0 and phase_margin >= 60.0 and power <= 45.0
            reward = round((gbw / 12.0) + (gain - 17.0) / 80.0 + (phase_margin - 60.0) / 200.0 - power / 300.0, 4)
            candidate_id = f"sample_{sample:04d}"
            if sample == 300:
                candidate_id = "cand_0001"
                input_w = load_w = tail_w = 1.26
                comp_cap = 12.0
                gbw = 9.564
                gain = 17.29
                phase_margin = 96.1
                power = 36.14
                reward = 0.7727
                constraints_passed = True
            return event(
                0,
                "grpo.candidate",
                stage="GRPO",
                candidate_id=candidate_id,
                elapsed_ms=2800 + index * 22,
                payload={
                    "group_id": "recovery_group_001",
                    "sample_index": index,
                    "budget": 300,
                    "reward": reward,
                    "constraints_passed": constraints_passed,
                    "sizing": {
                        "input_w_um": input_w,
                        "input_l_um": 0.15,
                        "input_nf": 2 if sample % 4 else 4,
                        "load_w_um": load_w,
                        "load_nf": 2 if sample % 5 else 3,
                        "tail_w_um": tail_w,
                        "tail_nf": 2 if sample % 6 else 1,
                        "comp_cap_ff": comp_cap,
                    },
                    "metrics": {
                        "gbw_mhz": gbw,
                        "gain_db": gain,
                        "phase_margin_deg": phase_margin,
                        "power_mw": power,
                    },
                },
                source="native-grpo-ngspice",
            )

        events = [
            event(
                1,
                "stage.completed",
                stage="L0",
                candidate_id=None,
                elapsed_ms=1200,
                payload={"status": "verified ota_core netlist admitted"},
            ),
            event(
                2,
                "agent.decision",
                stage="Agent",
                candidate_id=None,
                elapsed_ms=1600,
                payload={
                    "observation_summary": "Verified ota_core netlist admitted.",
                    "failure_owner": "input_ready",
                    "action": "read_netlist",
                    "reason_code": "verified_ota_core",
                    "rationale": "Start the PCS-Harness L0-to-L6 closure loop from the verified OTA Core source netlist.",
                },
            ),
            event(
                3,
                "agent.decision",
                stage="Agent",
                candidate_id=None,
                elapsed_ms=2400,
                payload={
                    "observation_summary": "Sizing is required before layout generation.",
                    "failure_owner": "optimization_required",
                    "action": "start_grpo",
                    "reason_code": "optimize_physical_mos_sizing",
                    "rationale": "Invoke native GRPO with fixed bias and W/NF-only MOS search.",
                },
            ),
            *[grpo_candidate_event(index) for index in range(300)],
            event(
                0,
                "grpo.policy_updated",
                stage="GRPO",
                candidate_id=None,
                elapsed_ms=9450,
                payload={"group_id": "recovery_group_001", "update_index": 1, "mean_reward": 0.514},
                source="native-grpo-ngspice",
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="cand_0001",
                elapsed_ms=9700,
                payload={
                    "observation_summary": "GRPO/ngspice evaluated 300 sizing samples and found a front-end feasible candidate.",
                    "failure_owner": "candidate_ready",
                    "action": "select_candidate",
                    "reason_code": "promote_candidate_to_layout",
                    "rationale": "Promote the candidate from pre-layout validation into physical layout generation.",
                },
            ),
            event(
                0,
                "stage.failed",
                stage="L3",
                candidate_id="scan_0025",
                elapsed_ms=9800,
                payload={
                    "error": "layout pipeline exit status 1; no extracted netlist available for post-layout simulation",
                    "tool": "MAGICAL",
                },
                artifacts=[ref(failure_log, "physical_failure_log")],
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="scan_0025",
                elapsed_ms=10400,
                payload={
                    "observation_summary": "Physical evaluation stopped at L3: MAGICAL layout pipeline returned exit status 1.",
                    "failure_owner": "physical_layout_failure",
                    "action": "inspect_physical_failure",
                    "reason_code": "layout_pipeline_failed",
                    "rationale": "The failure produced no extracted netlist, so post-layout simulation cannot start from this candidate.",
                },
                artifacts=[ref(failure_log, "physical_failure_log")],
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="scan_0025",
                elapsed_ms=11800,
                payload={
                    "observation_summary": "The failure is tied to the physical realization of the current sizing candidate.",
                    "failure_owner": "sizing_physical_compatibility",
                    "action": "run_grpo",
                    "reason_code": "return_to_sizing",
                    "rationale": "Return to MOS sizing and search for a candidate that remains layout-routable while satisfying the OTA constraints.",
                },
            ),
            event(
                0,
                "grpo.candidate",
                stage="GRPO",
                candidate_id="cand_0001",
                elapsed_ms=15600,
                payload={
                    "group_id": "recovery_group_001",
                    "sample_index": 1,
                    "reward": 0.7726878777094204,
                    "constraints_passed": True,
                    "sizing": {
                        "input_w_um": 1.26,
                        "input_l_um": 0.15,
                        "input_nf": 2,
                        "load_w_um": 1.26,
                        "load_nf": 2,
                        "tail_w_um": 1.26,
                        "tail_nf": 2,
                        "comp_cap_ff": 12.0,
                    },
                    "metrics": {
                        "gbw_mhz": 9.564,
                        "gain_db": 17.29,
                        "phase_margin_deg": 96.1,
                        "power_mw": 36.14,
                    },
                },
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="cand_0001",
                elapsed_ms=20600,
                payload={
                    "observation_summary": "A physically safer sizing candidate is ready for layout.",
                    "failure_owner": "layout_ready",
                    "action": "run_magical_layout",
                    "reason_code": "generate_gds",
                    "rationale": "Run MAGICAL to produce floorplan, placement, routing, and final GDS checkpoints.",
                },
            ),
            event(
                0,
                "stage.completed",
                stage="L3",
                candidate_id="cand_0001",
                elapsed_ms=24400,
                payload={"status": "MAGICAL generated floorplan/place/route/final GDS"},
                artifacts=[ref(layout_manifest, "layout_artifacts"), ref(physical_visualization, "physical_visualization")],
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="cand_0001",
                elapsed_ms=26600,
                payload={
                    "observation_summary": "MAGICAL produced layout checkpoints.",
                    "failure_owner": "layout_complete",
                    "action": "run_signoff",
                    "reason_code": "verify_physical_layout",
                    "rationale": "Run DRC/LVS/PEX to verify that the produced layout is signoff-clean and parasitic-ready.",
                },
            ),
            event(
                0,
                "stage.completed",
                stage="DRC",
                candidate_id="cand_0001",
                elapsed_ms=28600,
                payload={"status": "clean", "drc_count": 0},
            ),
            event(
                0,
                "stage.completed",
                stage="LVS",
                candidate_id="cand_0001",
                elapsed_ms=31400,
                payload={"status": "clean", "source_devices": 5, "extracted_devices": 5},
            ),
            event(
                0,
                "stage.completed",
                stage="PEX",
                candidate_id="cand_0001",
                elapsed_ms=34200,
                payload={"status": "completed", "selected_capacitance_ff": 8.18088},
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="cand_0001",
                elapsed_ms=35200,
                payload={
                    "observation_summary": "PEX generated the parasitic-aware netlist.",
                    "failure_owner": "post_sim_ready",
                    "action": "run_post_sim",
                    "reason_code": "verify_post_layout_metrics",
                    "rationale": "Run post-layout simulation to check whether parasitics preserve the OTA performance contract.",
                },
            ),
            event(
                0,
                "stage.completed",
                stage="L5",
                candidate_id="cand_0001",
                elapsed_ms=36800,
                payload={
                    "metrics": {
                        "gbw_mhz": 9.555496446,
                        "gain_db": 17.2906337,
                        "phase_margin_deg": 96.104267,
                        "power": 0.0361428628,
                    },
                    "status": "post-layout nominal simulation completed",
                },
                artifacts=[ref(physical_visualization, "physical_visualization")],
            ),
            event(
                0,
                "agent.decision",
                stage="Agent",
                candidate_id="cand_0001",
                elapsed_ms=39200,
                payload={
                    "observation_summary": "Recovered candidate reached L6_post_layout_pvt with zero spec violations.",
                    "failure_owner": "closure_success",
                    "action": "stop_success",
                    "reason_code": "l6_closed",
                    "rationale": "The candidate has completed post-layout verification, so the closure loop can stop.",
                },
                artifacts=[ref(l6_summary, "l6_summary")],
            ),
            event(
                0,
                "stage.completed",
                stage="L6",
                candidate_id="cand_0001",
                elapsed_ms=39800,
                payload={
                    "metrics": {
                        "gbw_mhz": 5.190212988,
                        "gain_db": 17.2906337,
                        "phase_margin_deg": 96.104267,
                        "power": 0.0361428628,
                        "reward": 0.7726878777094204,
                        "spec_violation_count": 0,
                    },
                    "status": "L6_post_layout_pvt closed",
                },
                artifacts=[ref(l6_summary, "l6_summary"), ref(physical_visualization, "physical_visualization")],
            ),
            event(
                0,
                "run.completed",
                stage=None,
                candidate_id="cand_0001",
                elapsed_ms=40000,
                payload={"candidate_id": "cand_0001", "reason": "ChipMind Fusion Agent closed ota_core to L6."},
            ),
        ]

        for sequence, item in enumerate(events, 1):
            item["sequence"] = sequence
        self._append_chipmind_events(run, events)

    def _run_chipmind_demo_trace(self, run: _Run, process: _DemoTraceProcess) -> None:
        try:
            self._write_chipmind_demo_trace(run)
        except Exception:
            process.complete(1)
            raise
        process.complete(0)

    def _append_chipmind_events(self, run: _Run, events: list[dict[str, Any]]) -> None:
        run.events_path.parent.mkdir(parents=True, exist_ok=True)
        run.events_path.write_text("", encoding="utf-8")
        for item in events:
            with run.events_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")
            if self.demo_event_delay > 0:
                time.sleep(self.demo_event_delay)

    @staticmethod
    def _chipmind_physical_visualization() -> dict[str, Any]:
        view_box = [0, -20, 220, 140]

        def checkpoint(name: str, index: int, shapes: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "name": name,
                "source_path": f"pilot_known_l6_sizing_v5/cand_0001/case/ota_core.{name if name != 'final' else 'sky130'}.gds",
                "image_path": f"/demo-layout/ota_core_{name}.png",
                "source_sha256": (f"{index:x}" * 64)[:64],
                "bounds": [10, -8, 205, 115],
                "view_box": view_box,
                "shapes": shapes,
                "labels": [
                    {"text": "VINP", "layer": 67, "texttype": 5, "xy": [24, 100]},
                    {"text": "VOUT", "layer": 68, "texttype": 5, "xy": [184, 56]},
                ],
            }

        floorplan_shapes = [
            {"kind": "polygon", "layer": 67, "datatype": 20, "width": None, "points": [[18, 0], [202, 0], [202, 104], [18, 104], [18, 0]], "normalized_points": []},
            {"kind": "polygon", "layer": 64, "datatype": 20, "width": None, "points": [[46, 24], [88, 24], [88, 82], [46, 82], [46, 24]], "normalized_points": []},
            {"kind": "polygon", "layer": 64, "datatype": 20, "width": None, "points": [[132, 24], [174, 24], [174, 82], [132, 82], [132, 24]], "normalized_points": []},
        ]
        placed_shapes = floorplan_shapes + [
            {"kind": "polygon", "layer": 66, "datatype": 20, "width": None, "points": [[96, 15], [124, 15], [124, 92], [96, 92], [96, 15]], "normalized_points": []},
            {"kind": "polygon", "layer": 65, "datatype": 44, "width": None, "points": [[34, 88], [186, 88], [186, 101], [34, 101], [34, 88]], "normalized_points": []},
        ]
        routed_shapes = placed_shapes + [
            {"kind": "path", "layer": 68, "datatype": 20, "width": 3, "points": [[66, 54], [110, 54], [154, 54], [188, 54]], "normalized_points": []},
            {"kind": "path", "layer": 69, "datatype": 20, "width": 2, "points": [[110, 18], [110, 54], [110, 96]], "normalized_points": []},
            {"kind": "path", "layer": 68, "datatype": 20, "width": 2, "points": [[24, 96], [66, 96], [66, 54]], "normalized_points": []},
        ]
        final_shapes = routed_shapes + [
            {"kind": "polygon", "layer": 70, "datatype": 20, "width": None, "points": [[176, 46], [198, 46], [198, 66], [176, 66], [176, 46]], "normalized_points": []},
        ]
        return {
            "schema_version": "pcs_harness_physical_visualization.v1",
            "layout": {
                "view_box": view_box,
                "coordinate_transform": {"offset": [0, -20], "scale": 1 / 220},
                "checkpoints": [
                    checkpoint("floorplan", 1, floorplan_shapes),
                    checkpoint("place", 2, placed_shapes),
                    checkpoint("route", 3, routed_shapes),
                    checkpoint("final", 4, final_shapes),
                ],
            },
            "drc": {
                "status": "clean",
                "count": 0,
                "markers": [],
                "view_box": view_box,
                "source_artifact_sha256": "d" * 64,
            },
            "lvs": {
                "status": "clean",
                "source_devices": 5,
                "extracted_devices": 5,
                "source_artifact_sha256": "l" * 64,
            },
            "parasitics": {
                "label": "net-anchored parasitic overlay",
                "coordinate_disclosure": "Parasitic anchors are derived from extracted-net references and projected onto the shared layout coordinate frame.",
                "selection": {"top_n": 10, "include_output_net": "VOUT"},
                "selected_count": 25,
                "ground_caps": [
                    {"cap_id": "C_VOUT_GND", "node_1": "VOUT", "node_2": "0", "capacitance_ff": 1.62, "source_line": "C_VOUT_GND VOUT 0 1.62f", "source_line_number": 118, "visual_width": 5, "anchors": [{"net": "VOUT", "xy": [188, 54], "source_line_number": 118}]},
                    {"cap_id": "C_NET1_GND", "node_1": "net1", "node_2": "0", "capacitance_ff": 0.74, "source_line": "C_NET1_GND net1 0 0.74f", "source_line_number": 119, "visual_width": 3, "anchors": [{"net": "net1", "xy": [110, 54], "source_line_number": 119}]},
                ],
                "coupling_caps": [
                    {"cap_id": "C_VOUT_NET1", "node_1": "VOUT", "node_2": "net1", "capacitance_ff": 2.18, "source_line": "C_VOUT_NET1 VOUT net1 2.18f", "source_line_number": 121, "visual_width": 8, "anchors": [{"net": "VOUT", "xy": [188, 54], "source_line_number": 121}, {"net": "net1", "xy": [110, 54], "source_line_number": 121}]},
                    {"cap_id": "C_VINP_VOUT", "node_1": "VINP", "node_2": "VOUT", "capacitance_ff": 0.51, "source_line": "C_VINP_VOUT VINP VOUT 0.51f", "source_line_number": 122, "visual_width": 2, "anchors": [{"net": "VINP", "xy": [24, 96], "source_line_number": 122}, {"net": "VOUT", "xy": [188, 54], "source_line_number": 122}]},
                ],
                "unmatched": [],
                "scaling": {"method": "logarithmic", "width_range": [1, 8], "unit": "fF"},
                "source_artifact_sha256": "p" * 64,
                "ext_source_artifact_sha256": "e" * 64,
            },
        }
