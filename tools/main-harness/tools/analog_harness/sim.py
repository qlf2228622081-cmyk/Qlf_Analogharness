"""Template-driven nominal and post-layout simulator wrapper."""

from __future__ import annotations

import json
import hashlib
import math
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import HarnessConfig
from .design_init.netlist_parser import (
    _safe_parameter_expression,
    logical_lines,
    parse_subcircuit,
    spice_value,
)
from .models import CompiledCandidate, EvidencePacket
from .sim_templates import load_simulation_template


SUBCKT_RE = re.compile(r"^\s*\.subckt\s+(\S+)", re.IGNORECASE)
MAGIC_MOS_PARAM_RE = re.compile(
    r"\b(?P<name>l|w|ad|as|pd|ps)=(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?=\s|$)",
    re.IGNORECASE,
)
MODEL_BIN_RE = re.compile(
    r"^\s*\.model\s+(?P<name>sky130_fd_pr__(?P<device>[pn]fet_01v8)__model\.\d+)\s+[pn]mos",
    re.IGNORECASE,
)
MODEL_BOUND_RE = re.compile(r"\b(?P<key>lmin|lmax|wmin|wmax)\s*=\s*(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)")
SKY130_EXTERNAL_PARAM_RE = re.compile(
    r"\b(?P<name>mc_[A-Za-z0-9_]+|sky130_fd_pr__[pn]fet_01v8__[A-Za-z0-9_]+)\b",
    re.IGNORECASE,
)
SKY130_DIRECT_MODEL_LOCAL_DEFAULTS = {
    "l": "1u",
    "w": "1u",
    "mult": "1",
}
MAGICAL_NMOS_ALIASES = {"nmos", "nch", "nch_mac"}
MAGICAL_PMOS_ALIASES = {"pmos", "pch", "pch_mac"}
MAGICAL_RESISTOR_ALIASES = {"rppoly", "rppoly_m", "rppolywo_m", "rppolywo"}
MAGICAL_CAPACITOR_ALIASES = {"cfmom", "cfmom_2t"}


@dataclass(frozen=True)
class SimulationCorner:
    name: str
    model_corner: str = "tt"
    vdd: float = 1.8
    temp_c: float = 27.0
    vcm: float | None = None


@dataclass(frozen=True)
class Sky130ModelBin:
    lmin_um: float
    lmax_um: float
    wmin_um: float
    wmax_um: float
    model_name: str = ""
    model_lines: tuple[str, ...] = ()

    @property
    def center_l_um(self) -> float:
        return (self.lmin_um + self.lmax_um) * 0.5

    @property
    def center_w_um(self) -> float:
        return (self.wmin_um + self.wmax_um) * 0.5

    def contains_interior(self, l_um: float, w_um: float) -> bool:
        return self.lmin_um < l_um < self.lmax_um and self.wmin_um < w_um < self.wmax_um

    def contains_boundary(self, l_um: float, w_um: float, tolerance: float = 1.0e-9) -> bool:
        return (
            self.lmin_um - tolerance <= l_um <= self.lmax_um + tolerance
            and self.wmin_um - tolerance <= w_um <= self.wmax_um + tolerance
        )


def read_subckt_name(netlist: Path) -> str | None:
    """Return the first subckt name in a SPICE netlist."""

    for line in netlist.read_text(encoding="utf-8", errors="replace").splitlines():
        match = SUBCKT_RE.match(line)
        if match:
            return match.group(1)
    return None


class AnalogGymTemplateSimulator:
    """Runs configured circuit simulation templates and collects evidence."""

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.sim_config = dict(config.data.get("simulation", {}))
        self.ngspice = str(self.sim_config.get("ngspice_binary", "ngspice"))
        self.run_ngspice = bool(self.sim_config.get("run_ngspice", True))
        self.allow_proxy_fallback = bool(self.sim_config.get("allow_proxy_fallback", True))
        self.sky130_model_corner = str(self.sim_config.get("sky130_model_corner", "tt"))
        self.snap_sky130_model_bins = bool(self.sim_config.get("snap_sky130_mos_to_model_bins", True))
        self.direct_sky130_model_projection = bool(self.sim_config.get("project_sky130_primitives_to_direct_models", True))
        self.macro_projection_enabled = bool(self.sim_config.get("project_magical_macros_to_sky130", True))
        self.ac_stop_hz = float(self.sim_config.get("ac_stop_hz", 1.0e12))
        self.tran_stop_s = float(self.sim_config.get("tran_stop_s", 300.0e-9))
        self.tran_step_s = float(self.sim_config.get("tran_step_s", 1.0e-9))
        self.step_time_s = float(self.sim_config.get("step_time_s", 10.0e-9))
        self.settling_tolerance_fraction = float(self.sim_config.get("settling_tolerance_fraction", 0.01))
        self.pvt_config = dict(self.sim_config.get("pvt", {}))
        self.pvt_enabled = bool(self.pvt_config.get("enabled", False))
        self.template = load_simulation_template(config)
        self.measurement_contract = str(
            self.sim_config.get("measurement_contract", f"{self.template.name}_v1")
        )
        raw_model_lib = self.sim_config.get("sky130_model_lib")
        self.sky130_model_lib = (
            config.resolve_path(str(raw_model_lib))
            if raw_model_lib
            else config.analog_gym_root / "simulation_files" / "sky130_pdk" / "libs.tech" / "ngspice" / "sky130.lib.spice"
        )
        self._model_bins_by_corner: dict[str, dict[str, list[Sky130ModelBin]]] = {}

    def evaluate_pre_layout(self, compiled: CompiledCandidate, skip_sim: bool = False) -> EvidencePacket:
        return self._evaluate(compiled, compiled.netlist_path, "pre_layout", "E0", skip_sim, stage="pre_sim")

    def evaluate_pre_layout_pvt(
        self,
        compiled: CompiledCandidate,
        skip_sim: bool = False,
    ) -> EvidencePacket:
        corners = self._pvt_corners()
        corner_packets = [
            self._evaluate(
                compiled,
                compiled.netlist_path,
                f"pre_layout_pvt/{corner.name}",
                "E1",
                skip_sim,
                stage="pre_pvt_corner",
                corner=corner,
            )
            for corner in corners
        ]
        return self._pvt_packet(
            compiled,
            corners,
            corner_packets,
            phase="pre_layout_pvt",
            stage="pre_pvt_sim",
            fidelity="E1",
        )

    def evaluate_pre_layout_at(
        self,
        compiled: CompiledCandidate,
        *,
        vcm: float,
        vdd: float | None = None,
        temp_c: float | None = None,
        skip_sim: bool = False,
    ) -> EvidencePacket:
        corner = SimulationCorner(
            name=f"audit_vcm_{vcm:.6g}",
            model_corner=str(self.sky130_model_corner),
            vdd=float(vdd if vdd is not None else self.sim_config.get("vdd", 1.8)),
            temp_c=float(temp_c if temp_c is not None else self.sim_config.get("temp_c", 27.0)),
            vcm=float(vcm),
        )
        return self._evaluate(
            compiled,
            compiled.netlist_path,
            "pre_layout",
            "E0",
            skip_sim,
            stage="pre_sim",
            corner=corner,
        )

    def evaluate_post_layout(
        self,
        compiled: CompiledCandidate,
        extracted_netlist: Path | None,
        skip_sim: bool = False,
    ) -> EvidencePacket:
        if extracted_netlist is None:
            return EvidencePacket(
                candidate_id=compiled.candidate_id,
                stage="post_sim",
                fidelity="E3",
                status="skipped",
                verification_scope=self.config.verification_scope,
                messages=["no extracted netlist available for post-layout simulation"],
            )
        return self._evaluate(compiled, extracted_netlist, "post_layout", "E3", skip_sim, stage="post_sim")

    def evaluate_post_layout_pvt(
        self,
        compiled: CompiledCandidate,
        extracted_netlist: Path | None,
        skip_sim: bool = False,
    ) -> EvidencePacket:
        if extracted_netlist is None:
            return EvidencePacket(
                candidate_id=compiled.candidate_id,
                stage="pvt_sim",
                fidelity="E4",
                status="skipped",
                verification_scope=self.config.verification_scope,
                messages=["no extracted netlist available for PVT simulation"],
            )
        corners = self._pvt_corners()
        if not corners:
            return EvidencePacket(
                candidate_id=compiled.candidate_id,
                stage="pvt_sim",
                fidelity="E4",
                status="skipped",
                verification_scope=self.config.verification_scope,
                messages=["no PVT corners configured"],
            )
        corner_packets: list[EvidencePacket] = []
        for corner in corners:
            packet = self._evaluate(
                compiled,
                extracted_netlist,
                f"post_layout_pvt/{corner.name}",
                "E4",
                skip_sim,
                stage="pvt_corner",
                corner=corner,
            )
            corner_packets.append(packet)
        return self._pvt_packet(compiled, corners, corner_packets)

    def evaluate_pre_layout_ac(
        self,
        compiled: CompiledCandidate,
        skip_sim: bool = False,
    ) -> EvidencePacket:
        """Run only the unchanged nominal ACDC testbench for fast sizing screens.

        This is an optimization-screening fidelity, not performance-closure
        evidence: transient settling and PVT must still pass before a candidate
        can be promoted to layout.
        """

        return self._evaluate(
            compiled,
            compiled.netlist_path,
            "pre_layout_ac",
            "E0A",
            skip_sim,
            stage="pre_ac_screen",
            run_transient=False,
        )

    def _evaluate(
        self,
        compiled: CompiledCandidate,
        netlist: Path,
        phase: str,
        fidelity: str,
        skip_sim: bool,
        stage: str,
        corner: SimulationCorner | None = None,
        run_transient: bool = True,
    ) -> EvidencePacket:
        sim_dir = compiled.candidate_dir / "sim" / phase
        sim_dir.mkdir(parents=True, exist_ok=True)
        active_corner = corner or SimulationCorner(
            name=str(self.sky130_model_corner),
            model_corner=str(self.sky130_model_corner),
            vdd=float(self.sim_config.get("vdd", 1.8)),
            temp_c=float(self.sim_config.get("temp_c", 27.0)),
            vcm=self.sim_config.get("vcm"),
        )
        if skip_sim or not self.run_ngspice:
            artifacts = {
                "netlist": str(netlist),
                "measurement_contract": self.measurement_contract,
                "simulation_corner": active_corner.name,
                "simulation_model_corner": active_corner.model_corner,
                "simulation_vdd": str(active_corner.vdd),
                "simulation_temp_c": str(active_corner.temp_c),
            }
            metrics = self._proxy_metrics(compiled.values, active_corner.vdd)
            return self._packet(
                compiled,
                stage,
                fidelity,
                "proxy_fallback",
                metrics,
                artifacts,
                ["ngspice execution skipped"],
            )
        evaluation_netlist = netlist
        overlay_feedback: dict[str, Any] = {}
        if stage in {"post_sim", "pvt_corner"}:
            evaluation_netlist, overlay_feedback = self._overlay_projected_passives(
                sim_dir,
                netlist,
                compiled.netlist_path,
            )
            overlay_feedback.update(
                compare_source_extracted_mos_geometry(compiled.netlist_path, netlist)
            )
        netlist_for_sim, projection_feedback = self._prepare_netlist_for_sim(
            sim_dir,
            evaluation_netlist,
            active_corner,
        )
        projection_feedback.update(overlay_feedback)
        parsed_subckt = parse_subcircuit(netlist_for_sim)
        subckt_name = parsed_subckt.name
        subckt_ports = list(parsed_subckt.ports)
        include_block, model_lib = self._include_block(
            netlist_for_sim,
            include_sky130_lib=not bool(projection_feedback.get("simulation_direct_model_projection")),
            corner=active_corner.model_corner,
        )
        acdc = self._write_acdc_testbench(
            sim_dir,
            compiled,
            subckt_name,
            subckt_ports,
            include_block,
            active_corner,
        )
        tran = (
            self._write_tran_testbench(
                sim_dir,
                compiled,
                subckt_name,
                subckt_ports,
                include_block,
                active_corner,
            )
            if run_transient
            else None
        )

        artifacts = {
            "acdc_testbench": str(acdc),
            "netlist": str(netlist),
            "measurement_contract": self.measurement_contract,
            "simulation_netlist": str(netlist_for_sim),
            "instantiated_subckt": subckt_name,
            "instantiated_subckt_ports": ",".join(subckt_ports),
            "simulation_template": self.template.name,
            "simulation_corner": active_corner.name,
            "simulation_model_corner": active_corner.model_corner,
            "simulation_vdd": str(active_corner.vdd),
            "simulation_temp_c": str(active_corner.temp_c),
        }
        if tran is not None:
            artifacts["tran_testbench"] = str(tran)
        vcm = float(active_corner.vcm if active_corner.vcm is not None else active_corner.vdd * 0.5)
        metadata = self.template.measurement_metadata(
            compiled.values,
            vdd=active_corner.vdd,
            temp_c=active_corner.temp_c,
            vcm=vcm,
        )
        artifacts.update(
            {
                f"measurement_{key}": str(value)
                for key, value in metadata.items()
                if value is not None
            }
        )
        artifacts.update({key: str(value) for key, value in projection_feedback.items()})
        if model_lib is not None:
            artifacts["sky130_model_lib"] = str(model_lib)
        ngspice_path = shutil.which(self.ngspice)
        if ngspice_path is None:
            if not self.allow_proxy_fallback:
                return self._packet(compiled, stage, fidelity, "fail", {}, artifacts, ["ngspice not found"])
            metrics = self._proxy_metrics(compiled.values, active_corner.vdd)
            return self._packet(compiled, stage, fidelity, "proxy_fallback", metrics, artifacts, ["ngspice not found; used deterministic proxy metrics"])

        messages: list[str] = []
        circuits = [(acdc, "ACDC.log")]
        if tran is not None:
            circuits.append((tran, "Tran.log"))
        for circuit, log_name in circuits:
            result = subprocess.run(
                [ngspice_path, "-b", "-o", log_name, circuit.name],
                cwd=sim_dir,
                check=False,
                capture_output=True,
                text=True,
            )
            artifacts[log_name] = str(sim_dir / log_name)
            if result.returncode != 0:
                messages.append(f"{circuit.name} failed with exit status {result.returncode}")

        metrics = self._parse_metrics(sim_dir, compiled.values, active_corner)
        if messages:
            failure_feedback = self._failure_feedback(sim_dir)
            if self.allow_proxy_fallback:
                metrics = self._proxy_metrics(compiled.values, active_corner.vdd)
                return self._packet(
                    compiled,
                    stage,
                    fidelity,
                    "proxy_fallback",
                    metrics,
                    artifacts,
                    messages + ["ngspice failure; used deterministic proxy metrics"],
                    failure_feedback,
                )
            return self._packet(compiled, stage, fidelity, "fail", metrics, artifacts, messages, failure_feedback)
        if not metrics:
            if self.allow_proxy_fallback:
                metrics = self._proxy_metrics(compiled.values, active_corner.vdd)
                return self._packet(compiled, stage, fidelity, "proxy_fallback", metrics, artifacts, messages + ["metric files missing; used proxy metrics"])
            return self._packet(compiled, stage, fidelity, "fail", {}, artifacts, messages + ["metric files missing"])
        simulated_metric_fields = sorted(metrics)
        proxy_fields = self._fill_inferred_metrics(metrics, compiled.values)
        artifacts["simulated_metric_fields"] = ",".join(simulated_metric_fields)
        if proxy_fields:
            artifacts["proxy_metric_fields"] = ",".join(proxy_fields)
        return self._packet(compiled, stage, fidelity, "pass", metrics, artifacts, messages, projection_feedback)

    def _packet(
        self,
        compiled: CompiledCandidate,
        stage: str,
        fidelity: str,
        status: str,
        metrics: dict[str, Any],
        artifacts: dict[str, str],
        messages: list[str],
        physical_feedback: dict[str, Any] | None = None,
    ) -> EvidencePacket:
        feedback = {
            "simulation_template": self.template.name,
            "measurement_contract": self.measurement_contract,
        }
        if physical_feedback:
            feedback.update(physical_feedback)
        artifact_hashes: dict[str, str] = {}
        for name, raw_path in artifacts.items():
            try:
                path = Path(raw_path)
                if path.is_file():
                    artifact_hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            except (OSError, TypeError, ValueError):
                continue
        metric_validity = self._metric_validity(metrics, status=status)
        for name in str(artifacts.get("proxy_metric_fields", "")).split(","):
            if name:
                metric_validity[name] = {
                    "valid": False,
                    "reason": "inferred_proxy_metric",
                }
        return EvidencePacket(
            candidate_id=compiled.candidate_id,
            stage=stage,
            fidelity=fidelity,
            status=status,
            verification_scope=self.config.verification_scope,
            metrics=metrics,
            metric_validity=metric_validity,
            physical_feedback=feedback,
            artifacts=artifacts,
            artifact_hashes=artifact_hashes,
            provenance={
                "measurement_contract": self.measurement_contract,
                "simulation_template": self.template.name,
            },
            messages=messages,
        )

    def _pvt_packet(
        self,
        compiled: CompiledCandidate,
        corners: list[SimulationCorner],
        corner_packets: list[EvidencePacket],
        *,
        phase: str = "post_layout_pvt",
        stage: str = "pvt_sim",
        fidelity: str = "E4",
    ) -> EvidencePacket:
        corner_payload = [packet.to_dict() for packet in corner_packets]
        pvt_dir = compiled.candidate_dir / "sim" / phase
        pvt_dir.mkdir(parents=True, exist_ok=True)
        corner_evidence_path = pvt_dir / "corner_evidence.json"
        corner_evidence_path.write_text(
            json.dumps(corner_payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        passed = [packet for packet in corner_packets if packet.status == "pass"]
        require_all = bool(self.pvt_config.get("require_all_corners", True))
        all_passed = len(passed) == len(corner_packets)
        any_passed = bool(passed)
        status = "pass" if (all_passed if require_all else any_passed) else "fail"
        metrics = self._aggregate_pvt_metrics(corner_packets)
        metric_validity = self._aggregate_pvt_metric_validity(corners, corner_packets, metrics)
        metrics["pvt_total_corners"] = len(corner_packets)
        metrics["pvt_passed_corners"] = len(passed)
        feedback = {
            "simulation_template": self.template.name,
            "measurement_contract": self.measurement_contract,
            "pvt_require_all_corners": require_all,
            "pvt_corners": [corner.__dict__ for corner in corners],
            "pvt_corner_statuses": {corner.name: packet.status for corner, packet in zip(corners, corner_packets)},
        }
        messages: list[str] = []
        for corner, packet in zip(corners, corner_packets):
            if packet.status != "pass":
                messages.append(f"{corner.name}:{packet.status}")
                messages.extend(f"{corner.name}: {message}" for message in packet.messages)
        return EvidencePacket(
            candidate_id=compiled.candidate_id,
            stage=stage,
            fidelity=fidelity,
            status=status,
            verification_scope=self.config.verification_scope,
            metrics=metrics,
            metric_validity=metric_validity,
            physical_feedback=feedback,
            artifacts={
                "corner_evidence": str(corner_evidence_path),
                "measurement_contract": self.measurement_contract,
                "corner_dirs": json.dumps(
                    {
                        corner.name: str(compiled.candidate_dir / "sim" / "post_layout_pvt" / corner.name)
                        if phase == "post_layout_pvt"
                        else str(compiled.candidate_dir / "sim" / phase / corner.name)
                        for corner in corners
                    },
                    sort_keys=True,
                ),
            },
            messages=messages,
        )

    def _aggregate_pvt_metrics(self, corner_packets: list[EvidencePacket]) -> dict[str, float]:
        metrics: dict[str, float] = {}
        numeric_by_key: dict[str, list[float]] = {}
        for packet in corner_packets:
            if packet.status != "pass":
                continue
            for key, value in packet.metrics.items():
                if isinstance(value, (int, float)):
                    numeric_by_key.setdefault(key, []).append(float(value))
        for key, values in numeric_by_key.items():
            if not values:
                continue
            metrics[f"pvt_min_{key}"] = min(values)
            metrics[f"pvt_max_{key}"] = max(values)
            spec = self.config.performance.get(key, {})
            objective = str(spec.get("objective", "max")) if isinstance(spec, dict) else "max"
            metrics[key] = max(values) if objective == "min" else min(values)
        return metrics

    def _aggregate_pvt_metric_validity(
        self,
        corners: list[SimulationCorner],
        corner_packets: list[EvidencePacket],
        metrics: dict[str, float],
    ) -> dict[str, dict[str, Any]]:
        """Retain a PVT scalar only when every required corner measured it."""

        names = set(self.config.performance)
        for packet in corner_packets:
            names.update(packet.metric_validity)
        summary: dict[str, dict[str, Any]] = {}
        for name in sorted(names):
            invalid_corners: dict[str, str] = {}
            for corner, packet in zip(corners, corner_packets):
                validity = packet.metric_validity.get(name)
                if packet.status != "pass":
                    invalid_corners[corner.name] = f"simulation_status_{packet.status}"
                elif not isinstance(validity, dict) or not validity.get("valid", False):
                    invalid_corners[corner.name] = str(
                        (validity or {}).get("reason", "metric_missing")
                    )
            if invalid_corners:
                metrics.pop(name, None)
                metrics.pop(f"pvt_min_{name}", None)
                metrics.pop(f"pvt_max_{name}", None)
                summary[name] = {
                    "valid": False,
                    "reason": "pvt_corner_metric_invalid",
                    "invalid_corners": invalid_corners,
                }
            else:
                summary[name] = {
                    "valid": True,
                    "reason": "measured_all_pvt_corners",
                }
        return summary

    def _pvt_corners(self) -> list[SimulationCorner]:
        raw_corners = self.pvt_config.get("corners")
        if not raw_corners:
            raw_corners = [
                {"name": "tt_1v8_27C", "model_corner": "tt", "vdd": 1.8, "temp_c": 27.0},
                {"name": "ss_1v62_125C", "model_corner": "ss", "vdd": 1.62, "temp_c": 125.0},
                {"name": "ff_1v98_-25C", "model_corner": "ff", "vdd": 1.98, "temp_c": -25.0},
            ]
        corners: list[SimulationCorner] = []
        default_vcm = self.sim_config.get("vcm")
        for item in raw_corners:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("model_corner") or f"corner_{len(corners)}")
            corners.append(
                SimulationCorner(
                    name=name,
                    model_corner=str(item.get("model_corner", item.get("corner", "tt"))),
                    vdd=float(item.get("vdd", 1.8)),
                    temp_c=float(item.get("temp_c", item.get("temp", 27.0))),
                    vcm=float(item["vcm"])
                    if "vcm" in item and item["vcm"] is not None
                    else float(default_vcm)
                    if default_vcm is not None
                    else None,
                )
            )
        return corners

    def _write_acdc_testbench(
        self,
        sim_dir: Path,
        compiled: CompiledCandidate,
        subckt_name: str,
        subckt_ports: list[str],
        include_block: str,
        corner: SimulationCorner,
    ) -> Path:
        path = sim_dir / f"{self.config.top_cell}_ACDC.cir"
        vcm = float(corner.vcm if corner.vcm is not None else corner.vdd * 0.5)
        text = self.template.render_acdc(
            top_cell=self.config.top_cell,
            subckt_name=subckt_name,
            subckt_ports=subckt_ports,
            include_block=include_block,
            values=compiled.values,
            vdd=corner.vdd,
            temp_c=corner.temp_c,
            vcm=vcm,
            ac_stop_hz=self.ac_stop_hz,
        )
        path.write_text(text, encoding="utf-8")
        return path

    def _write_tran_testbench(
        self,
        sim_dir: Path,
        compiled: CompiledCandidate,
        subckt_name: str,
        subckt_ports: list[str],
        include_block: str,
        corner: SimulationCorner,
    ) -> Path:
        path = sim_dir / f"{self.config.top_cell}_Tran.cir"
        vcm = float(corner.vcm if corner.vcm is not None else corner.vdd * 0.5)
        text = self.template.render_transient(
            top_cell=self.config.top_cell,
            subckt_name=subckt_name,
            subckt_ports=subckt_ports,
            include_block=include_block,
            values=compiled.values,
            vdd=corner.vdd,
            temp_c=corner.temp_c,
            vcm=vcm,
            step_time_s=self.step_time_s,
            tran_step_s=self.tran_step_s,
            tran_stop_s=self.tran_stop_s,
        )
        path.write_text(text, encoding="utf-8")
        return path

    def _parse_metrics(
        self,
        sim_dir: Path,
        values: dict[str, float | int],
        corner: SimulationCorner | None = None,
    ) -> dict[str, float]:
        template_parser = getattr(self.template, "parse_metrics", None)
        if callable(template_parser):
            active_vdd = float(
                corner.vdd if corner is not None else self.sim_config.get("vdd", 1.8)
            )
            metrics = template_parser(
                sim_dir,
                self.config.top_cell,
                values,
                vdd=active_vdd,
            )
            if metrics:
                self._fill_derived_metrics(metrics, values)
            return metrics
        metrics = self._parse_wrdata_metrics(sim_dir)
        sweep_metrics = self._parse_sweep_metrics(sim_dir)
        if sweep_metrics:
            # The sampled sweep is the authoritative record of whether a
            # unity crossing exists and of its phase.  Scalar ngspice ``meas``
            # output alone cannot distinguish an out-of-range raw phase from
            # an accepted phase-margin value.
            for key in ("GBW", "phase_margin", "phase_at_unity_raw_deg"):
                metrics.pop(key, None)
            metrics.update(sweep_metrics)
        tran_metrics = self._parse_tran_metrics(sim_dir)
        metrics.update({key: value for key, value in tran_metrics.items() if key not in metrics})
        self._fill_operating_point_checks(metrics, values, corner)
        if metrics:
            self._fill_derived_metrics(metrics, values)
            return metrics
        metrics_path = sim_dir / f"{self.config.top_cell}_harness_metrics.txt"
        if not metrics_path.is_file():
            return {}
        metrics = {}
        for line in metrics_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            try:
                metrics[key.strip()] = float(value.strip())
            except ValueError:
                continue
        return metrics

    def _parse_wrdata_metrics(self, sim_dir: Path) -> dict[str, float]:
        metrics: dict[str, float] = {}
        ac_rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_AC")
        if ac_rows and len(ac_rows[0]) >= 2:
            metrics["dcgain"] = abs(ac_rows[0][-1])
        gbw_pm_rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_GBW_PM")
        if gbw_pm_rows and len(gbw_pm_rows[0]) >= 4:
            metrics["GBW"] = abs(gbw_pm_rows[0][1])
            raw_phase = gbw_pm_rows[0][3]
            metrics["phase_at_unity_raw_deg"] = raw_phase
            phase_margin = _analoggym_phase_margin(raw_phase)
            if phase_margin is not None:
                metrics["phase_margin"] = phase_margin
        power_rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_POWER")
        if power_rows and len(power_rows[0]) >= 2:
            metrics["Power"] = abs(power_rows[0][-1])
        op_rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_OP")
        if op_rows and len(op_rows[0]) >= 8:
            row = op_rows[0]
            metrics.update(
                {
                    "op_output_dc_v": row[1],
                    "op_bias_voltage_v": row[3],
                    "op_supply_current_a": abs(row[5]),
                    "op_bias_current_a": abs(row[7]),
                }
            )
        device_rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_DEVICE_OP")
        audit = self.sim_config.get("measurement_audit", {})
        instances = audit.get("operating_point_instances", []) if isinstance(audit, dict) else []
        if device_rows and instances:
            row = device_rows[0]
            fields = ("gm_s", "gds_s", "vgs_v", "vds_v", "id_a")
            values = row[1::2]
            for index, instance in enumerate(instances):
                offset = index * len(fields)
                for field_index, field in enumerate(fields):
                    if offset + field_index < len(values):
                        metrics[f"op_{str(instance).lower()}_{field}"] = values[offset + field_index]
        return metrics

    def _fill_operating_point_checks(
        self,
        metrics: dict[str, float],
        values: dict[str, float | int],
        corner: SimulationCorner | None,
    ) -> None:
        if not {"op_output_dc_v", "op_supply_current_a", "op_bias_current_a"}.issubset(metrics):
            return
        active = corner or SimulationCorner(
            name=str(self.sky130_model_corner),
            model_corner=str(self.sky130_model_corner),
            vdd=float(self.sim_config.get("vdd", 1.8)),
            temp_c=float(self.sim_config.get("temp_c", 27.0)),
        )
        vcm = float(active.vcm if active.vcm is not None else active.vdd * 0.5)
        metadata = self.template.measurement_metadata(
            values,
            vdd=active.vdd,
            temp_c=active.temp_c,
            vcm=vcm,
        )
        output = float(metrics["op_output_dc_v"])
        metrics["op_output_headroom_low_v"] = output
        metrics["op_output_headroom_high_v"] = active.vdd - output
        metrics["op_output_headroom_min_v"] = min(output, active.vdd - output)
        bias_voltage = metrics.get("op_bias_voltage_v")
        if isinstance(bias_voltage, (int, float)):
            metrics["op_bias_headroom_min_v"] = min(
                float(bias_voltage), active.vdd - float(bias_voltage)
            )
        power_from_supply = active.vdd * float(metrics["op_supply_current_a"]) * 1000.0
        metrics["op_power_from_supply_mw"] = power_from_supply
        if isinstance(metrics.get("Power"), (int, float)):
            metrics["op_power_consistency_error_fraction"] = abs(
                float(metrics["Power"]) - power_from_supply
            ) / max(abs(power_from_supply), 1.0e-15)
        expected_bias = metadata.get("expected_bias_current_a")
        if isinstance(expected_bias, (int, float)):
            metrics["op_expected_bias_current_a"] = float(expected_bias)
            metrics["op_bias_current_error_fraction"] = abs(
                float(metrics["op_bias_current_a"]) - float(expected_bias)
            ) / max(abs(float(expected_bias)), 1.0e-15)

    def _parse_sweep_metrics(self, sim_dir: Path) -> dict[str, float]:
        rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_ACDC_SWEEP")
        if not rows:
            return {}
        sweep = _parse_ac_sweep_rows(rows)
        if not sweep:
            return {}
        metrics: dict[str, float] = {}
        first_freq, first_gain, _ = sweep[0]
        if first_freq >= 0:
            metrics["dcgain"] = abs(first_gain)
        crossing = _unity_gain_crossing(sweep)
        if crossing is not None:
            metrics["GBW"] = crossing.frequency_hz
            metrics["phase_at_unity_raw_deg"] = crossing.raw_phase_deg
            if crossing.phase_margin_deg is not None:
                metrics["phase_margin"] = crossing.phase_margin_deg
        else:
            closest = min(_unwrap_phase_sweep(sweep), key=lambda item: abs(item[1]))
            metrics["GBW_lower_bound"] = max(item[0] for item in sweep)
            metrics["phase_at_closest_unity_raw_deg"] = closest[2]
            phase_margin = _analoggym_phase_margin(closest[2])
            if phase_margin is not None:
                metrics["phase_margin_at_closest_unity"] = phase_margin
        return metrics

    @staticmethod
    def _metric_validity(
        metrics: dict[str, Any],
        *,
        status: str,
    ) -> dict[str, dict[str, Any]]:
        validity: dict[str, dict[str, Any]] = {}
        valid_simulation = status == "pass"
        failure_reason = (
            "simulation_runtime_failure"
            if status == "fail"
            else "proxy_metric"
            if status == "proxy_fallback"
            else f"simulation_status_{status}"
        )
        for name, value in metrics.items():
            finite = isinstance(value, (int, float)) and math.isfinite(float(value))
            validity[name] = {
                "valid": bool(valid_simulation and finite),
                "reason": "measured" if valid_simulation and finite else failure_reason,
            }
        if "GBW_lower_bound" in metrics and "GBW" not in metrics:
            validity["GBW"] = {
                "valid": False,
                "reason": "no_unity_gain_crossing",
                "reported_as": "GBW_lower_bound",
            }
            validity["phase_margin"] = {
                "valid": False,
                "reason": "no_unity_gain_crossing",
                "reported_as": "phase_margin_at_closest_unity",
            }
        elif "phase_at_unity_raw_deg" in metrics and "phase_margin" not in metrics:
            validity["phase_margin"] = {
                "valid": False,
                "reason": "phase_margin_outside_range",
                "reported_as": "phase_at_unity_raw_deg",
            }
        if "settlingTime_lower_bound" in metrics and "settlingTime" not in metrics:
            validity["settlingTime"] = {
                "valid": False,
                "reason": "not_settled_in_simulation_window",
                "reported_as": "settlingTime_lower_bound",
            }
        return validity

    def _parse_tran_metrics(self, sim_dir: Path) -> dict[str, float]:
        rows = _read_numeric_rows(sim_dir / f"{self.config.top_cell}_Tran")
        settling = _settling_time_from_rows(rows, self.step_time_s, self.settling_tolerance_fraction)
        if settling is not None:
            return {"settlingTime": settling}
        lower_bound = _settling_time_lower_bound_from_rows(rows, self.step_time_s)
        return {} if lower_bound is None else {"settlingTime_lower_bound": lower_bound}

    def _fill_inferred_metrics(
        self,
        metrics: dict[str, float],
        values: dict[str, float | int],
    ) -> list[str]:
        inferred = self._proxy_metrics(values)
        inferred_fields: list[str] = []
        for key in ("Power", "Active_Area", "settlingTime", "FOML", "FOMS"):
            if key not in metrics and key in inferred:
                metrics[key] = inferred[key]
                inferred_fields.append(key)
        return inferred_fields

    def _fill_derived_metrics(self, metrics: dict[str, float], values: dict[str, float | int]) -> None:
        gbw = metrics.get("GBW")
        power_mw = metrics.get("Power")
        if isinstance(gbw, (int, float)) and isinstance(power_mw, (int, float)) and power_mw > 0:
            power_w = float(power_mw) * 1.0e-3
            metrics.setdefault("FOML", float(gbw) * 100.0e-15 / max(power_w, 1e-15))
            metrics.setdefault("FOMS", float(gbw) / max(float(power_mw), 1e-15))

    @staticmethod
    def _failure_feedback(sim_dir: Path) -> dict[str, Any]:
        text_parts: list[str] = []
        for name in ("ACDC.log", "Tran.log"):
            path = sim_dir / name
            if path.is_file():
                text_parts.append(path.read_text(encoding="utf-8", errors="replace"))
        text = "\n".join(text_parts).lower()
        if "could not find a valid modelname" in text:
            return {
                "ngspice_failure_category": "sky130_model_bin_mismatch",
                "ngspice_failure_owner": "sizing_optimizer",
                "ngspice_failure_note": "Sky130 ngspice binned model did not cover at least one extracted MOS W/L.",
            }
        if "unknown subckt" in text:
            return {
                "ngspice_failure_category": "unknown_subckt",
                "ngspice_failure_owner": "eda_runtime",
            }
        return {"ngspice_failure_category": "ngspice_runtime_failure", "ngspice_failure_owner": "eda_runtime"}

    def _include_block(self, netlist: Path, include_sky130_lib: bool = True, corner: str | None = None) -> tuple[str, Path | None]:
        lines: list[str] = []
        model_lib: Path | None = None
        if include_sky130_lib and self._uses_sky130_primitives(netlist) and self.sky130_model_lib.is_file():
            model_lib = self.sky130_model_lib.resolve()
            model_lib_spice_path = str(model_lib).replace("\\", "/")
            lines.append(f'.lib "{model_lib_spice_path}" {corner or self.sky130_model_corner}')
        include_path = str(netlist).replace("\\", "/")
        lines.append(f'.include "{include_path}"')
        return "\n".join(lines), model_lib

    def _prepare_netlist_for_sim(
        self,
        sim_dir: Path,
        netlist: Path,
        corner: SimulationCorner,
    ) -> tuple[Path, dict[str, Any]]:
        text = self.template.normalize_netlist(
            netlist.read_text(encoding="utf-8", errors="replace")
        )
        feedback: dict[str, Any] = {}
        if self.macro_projection_enabled:
            text, macro_feedback = project_magical_macros_to_sky130(
                text,
                dict(self.sim_config.get("macro_projection", {})),
            )
            feedback.update(macro_feedback)
        if "sky130_fd_pr__" not in text:
            if feedback:
                projected = sim_dir / f"{netlist.stem}.macro_projected{netlist.suffix}"
                projected.write_text(text, encoding="utf-8")
                return projected, feedback
            return netlist, {}
        normalized = sim_dir / f"{netlist.stem}.ngspice_units{netlist.suffix}"
        if self.direct_sky130_model_projection or self.snap_sky130_model_bins:
            text = normalize_magic_extracted_units(text)
        else:
            text = normalize_sky130_wrapper_units(text)
        if self.direct_sky130_model_projection:
            text, snapped_count, model_count = project_sky130_primitives_to_direct_models(text, self._model_bins(corner.model_corner))
            feedback["simulation_model_projection"] = "direct_nearest_sky130_bin"
            feedback["simulation_model_projection_snapped_mos"] = snapped_count
            feedback["simulation_direct_model_projection"] = True
            feedback["simulation_direct_model_count"] = model_count
        elif self.snap_sky130_model_bins:
            text, snapped_count = snap_magic_extracted_model_bins(text, self._model_bins(corner.model_corner))
            feedback["simulation_model_projection"] = "nearest_sky130_bin"
            feedback["simulation_model_projection_snapped_mos"] = snapped_count
        normalized.write_text(text, encoding="utf-8")
        return normalized, feedback

    def _overlay_projected_passives(
        self,
        sim_dir: Path,
        extracted_netlist: Path,
        source_netlist: Path,
    ) -> tuple[Path, dict[str, Any]]:
        extracted_text = extracted_netlist.read_text(encoding="utf-8", errors="replace")
        source_text = source_netlist.read_text(encoding="utf-8", errors="replace")
        projected_source, _ = project_magical_macros_to_sky130(
            source_text,
            dict(self.sim_config.get("macro_projection", {})),
        )
        passive_lines = _subckt_passive_lines(projected_source)
        bias_source_lines = _subckt_bias_source_lines(projected_source)
        overlay_lines = [*passive_lines, *bias_source_lines]
        manifest_path = sim_dir / "passive_overlay_manifest.json"
        if not overlay_lines:
            manifest_path.write_text(
                json.dumps(
                    {
                        "manifest_version": "smcnr_passive_overlay_v1",
                        "status": "incomplete",
                        "reason": "source_netlist_contains_no_projectable_passives_or_bias_sources",
                        "verification_scope": "hybrid_passive_overlay",
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            return extracted_netlist, {
                "postlayout_passive_overlay": False,
                "postlayout_passive_overlay_reason": "source_netlist_contains_no_projectable_passives_or_bias_sources",
                "postlayout_passive_overlay_manifest": str(manifest_path),
            }
        required_nodes = _passive_nodes_connected_to_active_devices(projected_source, overlay_lines)
        missing_nodes = sorted(node for node in required_nodes if not _netlist_contains_node(extracted_text, node))
        if missing_nodes:
            manifest_path.write_text(
                json.dumps(
                    {
                        "manifest_version": "smcnr_passive_overlay_v1",
                        "status": "incomplete",
                        "reason": "extracted_internal_node_labels_missing",
                        "missing_nodes": missing_nodes,
                        "verification_scope": "hybrid_passive_overlay",
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            return extracted_netlist, {
                "postlayout_passive_overlay": False,
                "postlayout_passive_overlay_reason": "extracted_internal_node_labels_missing",
                "postlayout_passive_overlay_missing_nodes": ",".join(missing_nodes),
                "postlayout_passive_overlay_manifest": str(manifest_path),
            }
        collapsed_pairs = _passive_component_boundary_pairs(projected_source, passive_lines)
        deduplicated_text, removed_collapsed_caps = _remove_collapsed_passive_capacitors(
            extracted_text,
            collapsed_pairs,
        )
        namespaced_overlay_lines = _namespace_overlay_devices(overlay_lines)
        parameter_lines = _global_parameter_lines(projected_source)
        hybrid_text = _insert_global_lines_before_first_subckt(
            deduplicated_text,
            parameter_lines,
        )
        hybrid_text = _insert_before_first_subckt_end(
            hybrid_text,
            namespaced_overlay_lines,
        )
        hybrid = sim_dir / f"{extracted_netlist.stem}.hybrid_passives{extracted_netlist.suffix}"
        hybrid.write_text(hybrid_text, encoding="utf-8")
        overlay_manifest = {
            "manifest_version": "smcnr_passive_overlay_v1",
            "status": "complete",
            "verification_scope": "hybrid_passive_overlay",
            "source_netlist": str(source_netlist),
            "source_netlist_sha256": hashlib.sha256(source_netlist.read_bytes()).hexdigest(),
            "extracted_netlist": str(extracted_netlist),
            "extracted_netlist_sha256": hashlib.sha256(extracted_netlist.read_bytes()).hexdigest(),
            "hybrid_netlist": str(hybrid),
            "hybrid_netlist_sha256": hashlib.sha256(hybrid.read_bytes()).hexdigest(),
            "source_passives": [
                {
                    "instance": line.split()[0],
                    "line_sha256": hashlib.sha256(line.encode("utf-8")).hexdigest(),
                }
                for line in passive_lines
            ],
            "extracted_parasitics_preserved": True,
            "deduplication": {
                "removed_collapsed_cap_count": len(removed_collapsed_caps),
                "removed_collapsed_caps": removed_collapsed_caps,
            },
        }
        manifest_path.write_text(
            json.dumps(overlay_manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return hybrid, {
            "postlayout_passive_overlay": True,
            "postlayout_passive_overlay_count": len(passive_lines),
            "postlayout_bias_source_overlay_count": len(bias_source_lines),
            "postlayout_passive_overlay_parameter_line_count": len(parameter_lines),
            "postlayout_passive_overlay_scope": "extracted_mos_parasitics_with_deduplicated_projected_source_passives_and_internal_bias_sources",
            "postlayout_passive_overlay_source": str(source_netlist),
            "postlayout_passive_overlay_collapsed_cap_count": len(removed_collapsed_caps),
            "postlayout_passive_overlay_collapsed_caps": removed_collapsed_caps,
            "postlayout_passive_overlay_manifest": str(manifest_path),
        }

    def _model_bins(self, corner: str | None = None) -> dict[str, list[Sky130ModelBin]]:
        model_corner = str(corner or self.sky130_model_corner)
        if model_corner in self._model_bins_by_corner:
            return self._model_bins_by_corner[model_corner]
        pdk_root = self.sky130_model_lib.resolve().parents[2]
        spice_dir = pdk_root / "libs.ref" / "sky130_fd_pr" / "spice"
        self._model_bins_by_corner[model_corner] = {
            "sky130_fd_pr__pfet_01v8": parse_sky130_model_bins(
                _corner_model_path(spice_dir, "sky130_fd_pr__pfet_01v8", model_corner)
            ),
            "sky130_fd_pr__nfet_01v8": parse_sky130_model_bins(
                _corner_model_path(spice_dir, "sky130_fd_pr__nfet_01v8", model_corner)
            ),
        }
        return self._model_bins_by_corner[model_corner]

    @staticmethod
    def _uses_sky130_primitives(netlist: Path) -> bool:
        text = netlist.read_text(encoding="utf-8", errors="replace")
        return "sky130_fd_pr__" in text

    def _proxy_metrics(
        self,
        values: dict[str, float | int],
        vdd: float | None = None,
    ) -> dict[str, float]:
        return self.template.proxy_metrics(
            values,
            float(vdd if vdd is not None else self.sim_config.get("vdd", 1.8)),
        )

    @staticmethod
    def _area_proxy(values: dict[str, float | int]) -> float:
        area = 0.0
        for key, value in values.items():
            if key.endswith("_w"):
                prefix = key[:-2]
                length = float(values.get(prefix + "_l", 1.0))
                area += float(value) * length
            if key == "comp_cap_nr":
                area += float(value) * 0.05
            if key == "comp_res_series":
                area += float(value) * 0.02
        return max(area, 1e-9)


def _read_numeric_rows(path: Path) -> list[list[float]]:
    if not path.is_file():
        return []
    rows: list[list[float]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = [float(item) for item in line.split()]
        except ValueError:
            continue
        if row:
            rows.append(row)
    return rows


def _parse_ac_sweep_rows(rows: list[list[float]]) -> list[tuple[float, float, float]]:
    sweep: list[tuple[float, float, float]] = []
    for row in rows:
        if len(row) >= 4:
            freq, gain_db, phase = row[0], row[1], row[3]
        elif len(row) >= 3:
            freq, gain_db, phase = row[0], row[1], row[2]
        else:
            continue
        if freq > 0.0 and all(math.isfinite(value) for value in (freq, gain_db, phase)):
            sweep.append((freq, gain_db, phase))
    return sweep


@dataclass(frozen=True)
class UnityGainCrossing:
    """One sweep-derived unity-gain crossing with its unmodified AC phase."""

    frequency_hz: float
    raw_phase_deg: float
    phase_margin_deg: float | None


def _unity_gain_crossing(sweep: list[tuple[float, float, float]]) -> UnityGainCrossing | None:
    unwrapped = _unwrap_phase_sweep(sweep)
    for index, (left, right) in enumerate(zip(unwrapped, unwrapped[1:])):
        f0, g0, p0 = left
        f1, g1, p1 = right
        if g0 == 0.0:
            raw_phase = p0
            return UnityGainCrossing(
                frequency_hz=f0,
                raw_phase_deg=raw_phase,
                phase_margin_deg=_analoggym_phase_margin(raw_phase),
            )
        if (g0 > 0.0 >= g1) or (g0 < 0.0 <= g1):
            span = g1 - g0
            ratio = 0.0 if span == 0.0 else (0.0 - g0) / span
            if f0 > 0.0 and f1 > 0.0:
                log_freq = math.log10(f0) + ratio * (math.log10(f1) - math.log10(f0))
                freq = 10.0 ** log_freq
            else:
                freq = f0 + ratio * (f1 - f0)
            raw_phase = p0 + ratio * (p1 - p0)
            return UnityGainCrossing(
                frequency_hz=freq,
                raw_phase_deg=raw_phase,
                phase_margin_deg=_analoggym_phase_margin(raw_phase),
            )
    return None


def _analoggym_phase_margin(raw_phase_deg: float) -> float | None:
    """Convert unity-gain open-loop phase to the amplifier PM contract.

    The AnalogGym amplifier AC deck measures ``vp(vout)`` at unity gain and
    defines phase margin as ``180 + phase_at_unity``.  Keep that formula in
    the sampled-sweep parser so scalar and sweep evidence agree.
    """

    phase_margin = 180.0 + raw_phase_deg
    if not math.isfinite(phase_margin) or not 0.0 <= phase_margin <= 180.0:
        return None
    return phase_margin


def _unwrap_phase_sweep(
    sweep: list[tuple[float, float, float]],
) -> list[tuple[float, float, float]]:
    """Remove +/-180 degree display wraps while preserving phase continuity."""

    unwrapped: list[tuple[float, float, float]] = []
    previous: float | None = None
    for frequency, gain_db, raw_phase in sweep:
        phase = raw_phase
        if previous is not None:
            while phase - previous > 180.0:
                phase -= 360.0
            while phase - previous < -180.0:
                phase += 360.0
        unwrapped.append((frequency, gain_db, phase))
        previous = phase
    return unwrapped


def _settling_time_from_rows(
    rows: list[list[float]],
    step_time_s: float,
    tolerance_fraction: float,
) -> float | None:
    # AnalogGym amplifier transient files contain output and input as two
    # wrdata vectors: time, output, time, input.  Match the public reference
    # implementation by measuring the rising and falling edges separately.
    if rows and all(len(row) >= 4 for row in rows):
        wave = [(row[0], row[1], row[3]) for row in rows]
        input_span = max(item[2] for item in wave) - min(item[2] for item in wave)
        edge_threshold = max(abs(input_span) * 0.25, 1.0e-12)
        rising_index = next(
            (index for index in range(len(wave) - 1) if wave[index + 1][2] - wave[index][2] > edge_threshold),
            None,
        )
        falling_index = next(
            (index for index in range(len(wave) - 1) if wave[index + 1][2] - wave[index][2] < -edge_threshold),
            None,
        )
        if rising_index is None or falling_index is None or falling_index <= rising_index:
            return None
        rising_start = wave[rising_index][0]
        falling_start = wave[falling_index][0]
        low_values = [item[2] for item in wave[: rising_index + 1]]
        high_values = [item[2] for item in wave[rising_index + 1 : falling_index + 1]]
        if not low_values or not high_values:
            return None
        low_target = sorted(low_values)[len(low_values) // 2]
        high_target = sorted(high_values)[len(high_values) // 2]

        def edge_settling_time(
            segment: list[tuple[float, float, float]],
            start_time: float,
            target: float,
        ) -> float | None:
            tolerance = max(abs(target) * tolerance_fraction, 1.0e-6)
            for index, (time_s, value, _) in enumerate(segment):
                if all(abs(item[1] - target) < tolerance for item in segment[index:]):
                    return max(0.0, time_s - start_time)
            return None

        rising = edge_settling_time(
            wave[rising_index : falling_index + 1],
            rising_start,
            high_target,
        )
        falling = edge_settling_time(
            wave[falling_index:],
            falling_start,
            low_target,
        )
        if rising is None or falling is None:
            return None
        return max(rising, falling)

    wave = [(row[0], row[1]) for row in rows if len(row) >= 2 and row[0] >= step_time_s]
    if len(wave) < 3:
        return None
    final_value = wave[-1][1]
    initial_value = wave[0][1]
    tolerance = max(abs(final_value - initial_value) * tolerance_fraction, 1.0e-6)
    for index, (time_s, value) in enumerate(wave):
        if abs(value - final_value) <= tolerance and all(abs(item[1] - final_value) <= tolerance for item in wave[index:]):
            return max(0.0, time_s - step_time_s)
    return None


def _settling_time_lower_bound_from_rows(
    rows: list[list[float]],
    step_time_s: float,
) -> float | None:
    """Return elapsed observed window after the last required step edge.

    This is evidence that settling exceeded the returned duration, not an
    estimate of settling time.  The two-edge AnalogGym testbench is bounded
    by its falling edge; generic single-edge data is bounded by `step_time_s`.
    """

    if not rows:
        return None
    if all(len(row) >= 4 for row in rows):
        wave = [(row[0], row[3]) for row in rows]
        input_span = max(value for _, value in wave) - min(value for _, value in wave)
        edge_threshold = max(abs(input_span) * 0.25, 1.0e-12)
        falling_index = next(
            (
                index
                for index in range(len(wave) - 1)
                if wave[index + 1][1] - wave[index][1] < -edge_threshold
            ),
            None,
        )
        start_time = wave[falling_index][0] if falling_index is not None else step_time_s
        return max(0.0, wave[-1][0] - start_time)
    time_values = [row[0] for row in rows if len(row) >= 2]
    if not time_values:
        return None
    return max(0.0, max(time_values) - step_time_s)


def normalize_magic_extracted_units(netlist_text: str) -> str:
    """Add ngspice units to Magic raw-extracted Sky130 MOS dimensions."""

    lines: list[str] = []
    for line in netlist_text.splitlines():
        stripped = line.lstrip()
        if not stripped.lower().startswith("x") or "sky130_fd_pr__" not in line:
            lines.append(line)
            continue
        lines.append(MAGIC_MOS_PARAM_RE.sub(_magic_mos_param_replacement, line))
    return "\n".join(lines) + "\n"


def normalize_sky130_wrapper_units(netlist_text: str) -> str:
    """Render X-device L/W in microns for Sky130 wrappers using scale=1u."""

    lines: list[str] = []
    for line in netlist_text.splitlines():
        stripped = line.lstrip()
        if not stripped.lower().startswith("x") or "sky130_fd_pr__" not in line:
            lines.append(line)
            continue
        tokens: list[str] = []
        for token in line.split():
            if token.lower().startswith(("l=", "w=")):
                key, raw_value = token.split("=", 1)
                value_um = _spice_value_to_um(raw_value)
                tokens.append(f"{key}={value_um:.8g}")
            else:
                tokens.append(token)
        lines.append(" ".join(tokens))
    return "\n".join(lines) + "\n"


def _magic_mos_param_replacement(match: re.Match[str]) -> str:
    name = match.group("name")
    value = match.group("value")
    if float(value) == 0.0:
        return f"{name}={value}"
    unit = "p" if name.lower() in {"ad", "as"} else "u"
    return f"{name}={value}{unit}"


def project_magical_macros_to_sky130(
    netlist_text: str,
    options: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Project MAGICAL macro devices into ngspice-compatible Sky130 primitives."""

    projection_options = options or {}
    lines: list[str] = []
    projected_mos = 0
    projected_resistors = 0
    projected_capacitors = 0
    for line in netlist_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            lines.append(line)
            continue
        tokens = stripped.replace("(", " ").replace(")", " ").split()
        if not tokens or not tokens[0].lower().startswith("x"):
            lines.append(line)
            continue
        model_index = _find_macro_model_index(tokens)
        if model_index is None:
            lines.append(line)
            continue
        model = tokens[model_index].lower()
        if model in MAGICAL_NMOS_ALIASES or model in MAGICAL_PMOS_ALIASES:
            if model_index < 5:
                lines.append(line)
                continue
            sky_model = "sky130_fd_pr__nfet_01v8" if model in MAGICAL_NMOS_ALIASES else "sky130_fd_pr__pfet_01v8"
            params = [_normalize_instance_param_token(token) for token in tokens[model_index + 1 :]]
            lines.append(" ".join([tokens[0], *tokens[1:model_index], sky_model, *params]))
            projected_mos += 1
            continue
        if model in MAGICAL_RESISTOR_ALIASES:
            if model_index < 3:
                lines.append(line)
                continue
            resistance = _estimate_macro_resistance(tokens[model_index + 1 :], projection_options)
            lines.append(f"R{tokens[0][1:]} {tokens[1]} {tokens[2]} {resistance:.8g}")
            projected_resistors += 1
            continue
        if model in MAGICAL_CAPACITOR_ALIASES:
            if model_index < 3:
                lines.append(line)
                continue
            capacitance = _estimate_macro_capacitance(tokens[model_index + 1 :], projection_options)
            lines.append(f"C{tokens[0][1:]} {tokens[1]} {tokens[2]} {capacitance:.8g}")
            projected_capacitors += 1
            continue
        lines.append(line)
    feedback: dict[str, Any] = {}
    total = projected_mos + projected_resistors + projected_capacitors
    if total:
        feedback.update(
            {
                "prelayout_macro_projection": True,
                "prelayout_projected_mos": projected_mos,
                "prelayout_projected_resistors": projected_resistors,
                "prelayout_projected_capacitors": projected_capacitors,
                "prelayout_projection_scope": "macro_to_sky130_approximation",
            }
        )
    return "\n".join(lines) + "\n", feedback


def _subckt_passive_lines(netlist_text: str) -> list[str]:
    passives: list[str] = []
    in_subckt = False
    for line in netlist_text.splitlines():
        stripped = line.strip()
        lowered = stripped.lower()
        if lowered.startswith(".subckt"):
            in_subckt = True
            continue
        if in_subckt and lowered.startswith(".ends"):
            break
        if in_subckt and stripped and stripped[0].lower() in {"r", "c"}:
            passives.append(stripped)
    return passives


def _subckt_bias_source_lines(netlist_text: str) -> list[str]:
    """Return independent current sources lost by the MOS-only layout projection."""

    sources: list[str] = []
    in_subckt = False
    for line in netlist_text.splitlines():
        stripped = line.strip()
        lowered = stripped.lower()
        if lowered.startswith(".subckt"):
            in_subckt = True
            continue
        if in_subckt and lowered.startswith(".ends"):
            break
        if in_subckt and stripped and stripped[0].lower() == "i":
            sources.append(stripped)
    return sources


def _passive_nodes_connected_to_active_devices(
    projected_source: str,
    passive_lines: list[str],
) -> set[str]:
    active_nodes: set[str] = set()
    in_subckt = False
    for line in projected_source.splitlines():
        tokens = line.strip().split()
        if not tokens:
            continue
        first = tokens[0].lower()
        if first == ".subckt":
            in_subckt = True
            active_nodes.update(tokens[2:])
            continue
        if in_subckt and first == ".ends":
            break
        if not in_subckt or first[0] not in {"x", "m"}:
            continue
        model_index = next(
            (index for index, token in enumerate(tokens[1:], start=1) if token.lower().startswith("sky130_fd_pr__")),
            None,
        )
        if model_index is not None:
            active_nodes.update(tokens[1:model_index])
        elif first.startswith("m") and len(tokens) >= 6:
            active_nodes.update(tokens[1:5])
    passive_nodes = {
        node
        for line in passive_lines
        for node in line.split()[1:3]
    }
    return passive_nodes & active_nodes


def _passive_component_boundary_pairs(
    projected_source: str,
    passive_lines: list[str],
) -> set[frozenset[str]]:
    active_nodes = {
        node.lower()
        for node in _passive_nodes_connected_to_active_devices(projected_source, passive_lines)
    }
    adjacency: dict[str, set[str]] = {}
    capacitor_nodes: set[str] = set()
    for line in passive_lines:
        tokens = line.split()
        if len(tokens) < 3:
            continue
        left, right = tokens[1].lower(), tokens[2].lower()
        adjacency.setdefault(left, set()).add(right)
        adjacency.setdefault(right, set()).add(left)
        if tokens[0].lower().startswith("c"):
            capacitor_nodes.update((left, right))

    pairs: set[frozenset[str]] = set()
    unseen = set(adjacency)
    while unseen:
        stack = [unseen.pop()]
        component: set[str] = set()
        while stack:
            node = stack.pop()
            if node in component:
                continue
            component.add(node)
            neighbors = adjacency.get(node, set()) - component
            stack.extend(neighbors)
            unseen.difference_update(neighbors)
        boundaries = component & active_nodes
        if len(boundaries) == 2 and component & capacitor_nodes:
            pairs.add(frozenset(boundaries))
    return pairs


def _remove_collapsed_passive_capacitors(
    extracted_text: str,
    boundary_pairs: set[frozenset[str]],
) -> tuple[str, list[str]]:
    if not boundary_pairs:
        return extracted_text, []
    output: list[str] = []
    removed: list[str] = []
    in_subckt = False
    for line in extracted_text.splitlines():
        stripped = line.strip()
        lowered = stripped.lower()
        if lowered.startswith(".subckt"):
            in_subckt = True
        elif in_subckt and lowered.startswith(".ends"):
            in_subckt = False
        tokens = stripped.split()
        is_capacitor = bool(tokens) and tokens[0].lower().startswith("c")
        if (
            in_subckt
            and is_capacitor
            and len(tokens) >= 4
            and frozenset((tokens[1].lower(), tokens[2].lower())) in boundary_pairs
        ):
            removed.append(stripped)
            continue
        output.append(line)
    return "\n".join(output) + ("\n" if extracted_text.endswith("\n") else ""), removed


def _netlist_contains_node(netlist_text: str, node: str) -> bool:
    token_pattern = re.compile(r"(?<!\S)" + re.escape(node) + r"(?!\S)", re.IGNORECASE)
    return bool(token_pattern.search(netlist_text))


def _global_parameter_lines(netlist_text: str) -> list[str]:
    return [
        line.strip()
        for line in logical_lines(netlist_text)
        if line.lstrip().lower().startswith(".param")
    ]


def _namespace_overlay_devices(device_lines: list[str]) -> list[str]:
    namespaced: list[str] = []
    for index, line in enumerate(device_lines):
        tokens = line.split(maxsplit=1)
        if len(tokens) != 2:
            raise ValueError(f"invalid projected overlay device line: {line}")
        prefix = tokens[0][0].upper()
        namespaced.append(f"{prefix}_harness_overlay_{index} {tokens[1]}")
    return namespaced


def _insert_global_lines_before_first_subckt(
    netlist_text: str,
    global_lines: list[str],
) -> str:
    if not global_lines:
        return netlist_text
    output: list[str] = []
    inserted = False
    for line in netlist_text.splitlines():
        if not inserted and line.strip().lower().startswith(".subckt"):
            output.extend(["* Harness source parameter dependencies", *global_lines])
            inserted = True
        output.append(line)
    if not inserted:
        raise ValueError("cannot preserve passive parameters: extracted netlist has no .subckt line")
    return "\n".join(output) + ("\n" if netlist_text.endswith("\n") else "")


def _insert_before_first_subckt_end(netlist_text: str, device_lines: list[str]) -> str:
    output: list[str] = []
    inserted = False
    for line in netlist_text.splitlines():
        if not inserted and line.strip().lower().startswith(".ends"):
            output.extend(["* Harness hybrid passive overlay", *device_lines])
            inserted = True
        output.append(line)
    if not inserted:
        raise ValueError("cannot overlay passives: extracted netlist has no .ends line")
    return "\n".join(output) + "\n"


def compare_source_extracted_mos_geometry(source_netlist: Path, extracted_netlist: Path) -> dict[str, Any]:
    source_records = _mos_geometry_records(source_netlist.read_text(encoding="utf-8", errors="replace"), source=True)
    extracted_records = _mos_geometry_records(
        extracted_netlist.read_text(encoding="utf-8", errors="replace"), source=False
    )
    source = _aggregate_mos_geometry_records(source_records)
    extracted = _aggregate_mos_geometry_records(extracted_records)
    if not source or not extracted:
        return {"postlayout_mos_geometry_status": "unknown"}
    extracted_by_key = {record["key"]: record for record in extracted}
    mismatches: list[dict[str, Any]] = []
    unmatched: list[str] = []
    for record in source:
        physical = extracted_by_key.get(record["key"])
        if physical is None:
            unmatched.append(record["instance"])
            continue
        width_ratio = physical["effective_width_um"] / max(record["effective_width_um"], 1.0e-30)
        length_ratio = physical["length_um"] / max(record["length_um"], 1.0e-30)
        if abs(width_ratio - 1.0) > 0.05 or abs(length_ratio - 1.0) > 0.05:
            mismatches.append(
                {
                    "source_instance": record["instance"],
                    "source_effective_width_um": record["effective_width_um"],
                    "extracted_effective_width_um": physical["effective_width_um"],
                    "width_ratio": width_ratio,
                    "source_length_um": record["length_um"],
                    "extracted_length_um": physical["length_um"],
                    "length_ratio": length_ratio,
                }
            )
    status = "pass" if not mismatches and not unmatched and len(source) == len(extracted) else "mismatch"
    return {
        "postlayout_mos_geometry_status": status,
        "postlayout_mos_geometry_source_count": len(source_records),
        "postlayout_mos_geometry_extracted_count": len(extracted_records),
        "postlayout_mos_geometry_mismatch_count": len(mismatches),
        "postlayout_mos_geometry_unmatched_instances": unmatched,
        "postlayout_mos_geometry_mismatches": mismatches,
    }


def _mos_geometry_records(netlist_text: str, *, source: bool) -> list[dict[str, Any]]:
    parameters = _global_parameter_values(netlist_text)
    records: list[dict[str, Any]] = []
    for line in logical_lines(netlist_text):
        tokens = line.strip().replace("(", " ").replace(")", " ").split()
        if len(tokens) < 6 or not tokens[0].lower().startswith("x"):
            continue
        model_index = next(
            (
                index
                for index, token in enumerate(tokens[1:], start=1)
                if token.lower() in MAGICAL_NMOS_ALIASES | MAGICAL_PMOS_ALIASES
                or token.lower().startswith("sky130_fd_pr__nfet_01v8")
                or token.lower().startswith("sky130_fd_pr__pfet_01v8")
            ),
            None,
        )
        if model_index is None or model_index < 5:
            continue
        model = tokens[model_index].lower()
        polarity = "n" if model in MAGICAL_NMOS_ALIASES or "nfet" in model else "p"
        drain, gate, source_node, bulk = tokens[1:5]
        params = _param_dict(tokens[model_index + 1 :])
        width_um = _mos_dimension_um(
            params.get("w", "1"),
            source=source,
            parameters=parameters,
        )
        length_um = _mos_dimension_um(
            params.get("l", "1"),
            source=source,
            parameters=parameters,
        )
        multiplier = 1.0
        for name in ("multi", "m", "nf"):
            multiplier *= _safe_parameter_expression(
                str(params.get(name, "1")),
                parameters,
            )
        records.append(
            {
                "instance": tokens[0],
                "key": (polarity, gate.lower(), bulk.lower(), tuple(sorted((drain.lower(), source_node.lower())))),
                "effective_width_um": width_um * multiplier,
                "length_um": length_um,
            }
        )
    return records


def _aggregate_mos_geometry_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aggregated: dict[tuple[Any, ...], dict[str, Any]] = {}
    for record in records:
        current = aggregated.get(record["key"])
        if current is None:
            aggregated[record["key"]] = dict(record)
            continue
        current["instance"] = f'{current["instance"]},{record["instance"]}'
        current["effective_width_um"] += record["effective_width_um"]
    return list(aggregated.values())


def _global_parameter_values(netlist_text: str) -> dict[str, float]:
    parameters: dict[str, float] = {}
    token_re = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^\s]+)")
    for line in logical_lines(netlist_text):
        if not line.lstrip().lower().startswith(".param"):
            continue
        for match in token_re.finditer(line):
            try:
                parameters[match.group(1).lower()] = _global_parameter_value(
                    match.group(2),
                    parameters,
                )
            except ValueError:
                # Non-MOS values such as 5p and 30u are irrelevant here.
                # A symbolic MOS dimension that depends on one still fails
                # explicitly when that dimension is evaluated below.
                continue
    return parameters


def _global_parameter_value(expression: str, parameters: dict[str, float]) -> float:
    try:
        return _safe_parameter_expression(expression, parameters)
    except ValueError:
        cleaned = expression.strip().strip("'\"")
        if cleaned.lower().endswith("count"):
            return spice_value(cleaned[:-5], target_unit="")
        return spice_value(cleaned, target_unit="u")


def _mos_dimension_um(
    raw: str,
    *,
    source: bool,
    parameters: dict[str, float] | None = None,
) -> float:
    value = raw.strip().strip("'\"").lower()
    if value.endswith("u"):
        return float(value[:-1])
    if value.endswith("n"):
        return float(value[:-1]) * 1.0e-3
    numeric = _safe_parameter_expression(value, parameters or {})
    return numeric * 1.0e6 if source and abs(numeric) < 1.0e-3 else numeric


def _find_macro_model_index(tokens: list[str]) -> int | None:
    models = MAGICAL_NMOS_ALIASES | MAGICAL_PMOS_ALIASES | MAGICAL_RESISTOR_ALIASES | MAGICAL_CAPACITOR_ALIASES
    for index, token in enumerate(tokens[1:], start=1):
        if token.split("=", 1)[0].lower() in models:
            return index
    return None


def _normalize_instance_param_token(token: str) -> str:
    key = token.split("=", 1)[0].lower()
    if key == "multi":
        return "m=" + token.split("=", 1)[1] if "=" in token else token
    return token


def _estimate_macro_resistance(tokens: list[str], options: dict[str, Any]) -> float:
    params = _param_dict(tokens)
    sheet = float(options.get("rppolywo_sheet_ohms", 48.0))
    lr = _spice_value_to_si(params.get("lr", "1u"))
    wr = _spice_value_to_si(params.get("wr", "1u"))
    series = float(params.get("series", 1.0))
    return max(sheet * max(lr, 1e-12) / max(wr, 1e-12) * max(series, 1.0), 1e-3)


def _estimate_macro_capacitance(tokens: list[str], options: dict[str, Any]) -> float:
    params = _param_dict(tokens)
    unit_cap_f = float(options.get("cfmom_unit_cap_f", 1.0e-15))
    nr = float(params.get("nr", 1.0))
    multi = float(params.get("multi", params.get("m", 1.0)))
    return max(unit_cap_f * max(nr, 1.0) * max(multi, 1.0), 1e-18)


def _param_dict(tokens: list[str]) -> dict[str, str]:
    params: dict[str, str] = {}
    for token in tokens:
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        params[key.lower()] = value
    return params


def _spice_value_to_si(value: str) -> float:
    match = re.match(r"^\s*(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?P<unit>[A-Za-z]*)\s*$", str(value))
    if not match:
        return 0.0
    number = float(match.group("number"))
    unit = match.group("unit").lower()
    scale = {
        "f": 1e-15,
        "p": 1e-12,
        "n": 1e-9,
        "u": 1e-6,
        "m": 1e-3,
        "k": 1e3,
        "meg": 1e6,
        "g": 1e9,
    }.get(unit, 1.0)
    return number * scale


def parse_sky130_model_bins(path: Path) -> list[Sky130ModelBin]:
    bins: list[Sky130ModelBin] = []
    current: dict[str, float] | None = None
    current_name: str = ""
    current_lines: list[str] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        model_match = MODEL_BIN_RE.match(line)
        if model_match:
            _append_model_bin(bins, current, current_name, current_lines)
            current = {}
            current_name = model_match.group("name")
            current_lines = [line]
            continue
        if current is not None and line.strip().lower().startswith(".ends"):
            _append_model_bin(bins, current, current_name, current_lines)
            current = None
            current_name = ""
            current_lines = []
            continue
        if current is None:
            continue
        current_lines.append(line)
        for match in MODEL_BOUND_RE.finditer(line):
            current[match.group("key").lower()] = float(match.group("value"))
    _append_model_bin(bins, current, current_name, current_lines)
    return bins


def _append_model_bin(
    bins: list[Sky130ModelBin],
    bounds: dict[str, float] | None,
    model_name: str,
    model_lines: list[str],
) -> None:
    if not bounds:
        return
    required = ("lmin", "lmax", "wmin", "wmax")
    if not all(key in bounds for key in required):
        return
    bins.append(
        Sky130ModelBin(
            lmin_um=bounds["lmin"] * 1e6,
            lmax_um=bounds["lmax"] * 1e6,
            wmin_um=bounds["wmin"] * 1e6,
            wmax_um=bounds["wmax"] * 1e6,
            model_name=model_name,
            model_lines=tuple(model_lines),
        )
    )


def _corner_model_path(spice_dir: Path, device: str, corner: str) -> Path:
    corner_path = spice_dir / f"{device}__{corner}.pm3.spice"
    if corner_path.is_file():
        return corner_path
    return spice_dir / f"{device}.pm3.spice"


def snap_magic_extracted_model_bins(
    netlist_text: str,
    bins_by_device: dict[str, list[Sky130ModelBin]],
) -> tuple[str, int]:
    lines: list[str] = []
    snapped_count = 0
    for line in netlist_text.splitlines():
        stripped = line.lstrip()
        if not stripped.lower().startswith("x") or "sky130_fd_pr__" not in line:
            lines.append(line)
            continue
        projected, snapped = _snap_primitive_line(line, bins_by_device)
        lines.append(projected)
        snapped_count += int(snapped)
    return "\n".join(lines) + "\n", snapped_count


def project_sky130_primitives_to_direct_models(
    netlist_text: str,
    bins_by_device: dict[str, list[Sky130ModelBin]],
) -> tuple[str, int, int]:
    lines: list[str] = []
    model_definitions: dict[str, list[str]] = {}
    snapped_count = 0
    for line in netlist_text.splitlines():
        stripped = line.lstrip()
        if not stripped.lower().startswith("x") or "sky130_fd_pr__" not in line:
            lines.append(line)
            continue
        projected, snapped, alias, model_lines = _project_primitive_line_to_direct_model(line, bins_by_device)
        lines.append(projected)
        snapped_count += int(snapped)
        if alias and model_lines and alias not in model_definitions:
            model_definitions[alias] = _renamed_model_lines(alias, model_lines)
    if not model_definitions:
        return "\n".join(lines) + "\n", snapped_count, 0
    prelude = ["* Harness-generated direct Sky130 model projection for ngspice compatibility"]
    prelude.extend(_direct_model_compat_param_lines(model_definitions))
    for definition in model_definitions.values():
        prelude.extend(definition)
    return "\n".join(prelude + ["", *lines]) + "\n", snapped_count, len(model_definitions)


def _snap_primitive_line(
    line: str,
    bins_by_device: dict[str, list[Sky130ModelBin]],
) -> tuple[str, bool]:
    tokens = line.split()
    model_index = next((index for index, token in enumerate(tokens) if token in bins_by_device), None)
    if model_index is None:
        return line, False
    params: dict[str, str] = {}
    for token in tokens[model_index + 1 :]:
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        params[key.lower()] = value
    if "l" not in params or "w" not in params:
        return line, False
    current_l = _spice_value_to_um(params["l"])
    current_w = _spice_value_to_um(params["w"])
    model_bins = bins_by_device[tokens[model_index]]
    if _containing_model_bin(current_l, current_w, model_bins) is not None:
        return line, False
    nearest = _nearest_model_bin(current_l, current_w, model_bins)
    if nearest is None:
        return line, False
    snapped = not (
        math.isclose(current_l, nearest.center_l_um, rel_tol=1e-6, abs_tol=1e-9)
        and math.isclose(current_w, nearest.center_w_um, rel_tol=1e-6, abs_tol=1e-9)
    )
    if not snapped:
        return line, False
    updated: list[str] = []
    for token in tokens:
        if token.lower().startswith("l="):
            updated.append(f"l={nearest.center_l_um:.8g}u")
        elif token.lower().startswith("w="):
            updated.append(f"w={nearest.center_w_um:.8g}u")
        else:
            updated.append(token)
    return " ".join(updated), True


def _project_primitive_line_to_direct_model(
    line: str,
    bins_by_device: dict[str, list[Sky130ModelBin]],
) -> tuple[str, bool, str | None, tuple[str, ...]]:
    tokens = line.split()
    model_index = next((index for index, token in enumerate(tokens) if token in bins_by_device), None)
    if model_index is None:
        return line, False, None, ()
    nodes = tokens[1:model_index]
    if len(nodes) != 4:
        return line, False, None, ()
    params: dict[str, str] = {}
    for token in tokens[model_index + 1 :]:
        if "=" not in token:
            continue
        key, value = token.split("=", 1)
        params[key.lower()] = value
    if "l" not in params or "w" not in params:
        return line, False, None, ()
    current_l = _spice_value_to_um(params["l"])
    current_w = _spice_value_to_um(params["w"])
    selected = _containing_model_bin(current_l, current_w, bins_by_device[tokens[model_index]])
    snapped = False
    if selected is None:
        selected = _nearest_model_bin(current_l, current_w, bins_by_device[tokens[model_index]])
        snapped = selected is not None
    if selected is None or not selected.model_lines:
        return line, False, None, ()
    alias = _model_alias(tokens[model_index], selected)
    instance = "M" + tokens[0][1:]
    updated_params: list[str] = []
    for token in tokens[model_index + 1 :]:
        if snapped and token.lower().startswith("l="):
            updated_params.append(f"l={selected.center_l_um:.8g}u")
        elif snapped and token.lower().startswith("w="):
            updated_params.append(f"w={selected.center_w_um:.8g}u")
        elif token.lower().startswith("multi="):
            updated_params.append("m=" + token.split("=", 1)[1])
        elif token.lower().startswith("mult="):
            updated_params.append("m=" + token.split("=", 1)[1])
        else:
            updated_params.append(token)
    return " ".join([instance, *nodes, alias, *updated_params]), snapped, alias, selected.model_lines


def _containing_model_bin(l_um: float, w_um: float, bins: list[Sky130ModelBin]) -> Sky130ModelBin | None:
    for model_bin in bins:
        if model_bin.contains_interior(l_um, w_um):
            return model_bin
    return next((model_bin for model_bin in bins if model_bin.contains_boundary(l_um, w_um)), None)


def _model_alias(device: str, model_bin: Sky130ModelBin) -> str:
    suffix = model_bin.model_name.rsplit(".", 1)[-1] if model_bin.model_name else "compat"
    short_device = device.replace("sky130_fd_pr__", "").replace("_01v8", "")
    return f"sky130_harness_{short_device}_{suffix}"


def _renamed_model_lines(alias: str, model_lines: tuple[str, ...]) -> list[str]:
    if not model_lines:
        return []
    renamed = [re.sub(r"^(\s*\.model\s+)\S+", rf"\1{alias}", model_lines[0], flags=re.IGNORECASE)]
    renamed.extend(model_lines[1:])
    return renamed


def _direct_model_compat_param_lines(model_definitions: dict[str, list[str]]) -> list[str]:
    """Define Sky130 corner parameters lost when copying selected .model blocks."""

    param_names: set[str] = set()
    for definition in model_definitions.values():
        for line in definition:
            for match in SKY130_EXTERNAL_PARAM_RE.finditer(line):
                name = match.group("name").lower()
                if "__model" not in name:
                    param_names.add(name)
    local_defaults = [
        f".param {name}={value}"
        for name, value in SKY130_DIRECT_MODEL_LOCAL_DEFAULTS.items()
    ]
    external_defaults = [f".param {name}=0" for name in sorted(param_names)]
    return local_defaults + external_defaults


def _nearest_model_bin(l_um: float, w_um: float, bins: list[Sky130ModelBin]) -> Sky130ModelBin | None:
    if not bins or l_um <= 0.0 or w_um <= 0.0:
        return None

    def score(model_bin: Sky130ModelBin) -> float:
        l_target = min(max(l_um, model_bin.lmin_um), model_bin.lmax_um)
        w_target = min(max(w_um, model_bin.wmin_um), model_bin.wmax_um)
        return abs(math.log(l_um / l_target)) + abs(math.log(w_um / w_target))

    return min(bins, key=score)


def _spice_value_to_um(value: str) -> float:
    match = re.match(r"^\s*(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?P<unit>[A-Za-z]*)\s*$", value)
    if not match:
        return 0.0
    number = float(match.group("number"))
    unit = match.group("unit").lower()
    if unit in {"u", "um"}:
        return number
    if unit == "n":
        return number / 1000.0
    if unit == "m":
        return number * 1000.0
    if unit == "":
        return number
    return number
