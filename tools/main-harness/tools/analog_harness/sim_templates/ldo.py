"""Light/heavy-load Sky130 LDO simulation template."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any

from ..config import HarnessConfig
from ..design_init.netlist_parser import (
    normalize_netlist_for_ngspice,
    parse_subcircuit,
    resolve_parameterized_mos_dimensions,
)


class LdoSimulationTemplate:
    name = "ldo_light_heavy_load_reference_v1"

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.simulation = dict(config.data.get("simulation", {}))
        self.ports = dict(config.data.get("ports", {}))
        required = ("vdd", "vss", "reference", "feedback", "bias", "output")
        self.missing_ports = [name for name in required if not self.ports.get(name)]
        self.source_ports = list(parse_subcircuit(config.source_netlist, config.top_cell).ports)

    def normalize_netlist(self, text: str) -> str:
        normalized = normalize_netlist_for_ngspice(text, self.source_ports)
        return resolve_parameterized_mos_dimensions(normalized)

    def render_acdc(
        self,
        *,
        top_cell: str,
        subckt_name: str,
        subckt_ports: list[str],
        include_block: str,
        values: dict[str, float | int],
        vdd: float,
        temp_c: float,
        vcm: float,
        ac_stop_hz: float,
    ) -> str:
        self._validate_ports()
        ref = float(self.simulation.get("reference_v", 1.8))
        bias = float(values.get("bias_voltage_v", self.simulation.get("bias_voltage_v", 1.2)))
        light = float(self.simulation.get("light_load_a", 10.0e-6))
        heavy = float(self.simulation.get("heavy_load_a", 10.0e-3))
        cload = float(self.simulation.get("load_cap_f", 45.0e-9))
        instances = {
            "H": self._instance_nodes("vdd_h", "fb_h", "ref_h", "bias_h", "0", "out_h"),
            "L": self._instance_nodes("vdd_l", "fb_l", "ref_l", "bias_l", "0", "out_l"),
            "PH": self._instance_nodes("vdd_ph", "out_ph", "ref_ph", "bias_ph", "0", "out_ph"),
            "PL": self._instance_nodes("vdd_pl", "out_pl", "ref_pl", "bias_pl", "0", "out_pl"),
        }
        return f"""* LDO light/heavy-load ACDC testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
.param VDDVAL={vdd:.8g} VREF={ref:.8g} VBIAS={bias:.8g} CLOAD={cload:.8g}
VDD_H vdd_h 0 {{VDDVAL}}
VDD_L vdd_l 0 {{VDDVAL}}
VDD_PH vdd_ph 0 {{VDDVAL}} AC 1
VDD_PL vdd_pl 0 {{VDDVAL}} AC 1
VREF_H ref_h 0 {{VREF}}
VREF_L ref_l 0 {{VREF}}
VREF_PH ref_ph 0 {{VREF}}
VREF_PL ref_pl 0 {{VREF}}
VBIAS_H bias_h 0 {{VBIAS}}
VBIAS_L bias_l 0 {{VBIAS}}
VBIAS_PH bias_ph 0 {{VBIAS}}
VBIAS_PL bias_pl 0 {{VBIAS}}
VAC_H sig_h 0 DC {{VREF}} AC 1
VAC_L sig_l 0 DC {{VREF}} AC 1
LFB_H out_h fb_h 1T
LFB_L out_l fb_l 1T
CFB_H fb_h sig_h 1T
CFB_L fb_l sig_l 1T
CLOAD_H out_h 0 {{CLOAD}}
CLOAD_L out_l 0 {{CLOAD}}
CLOAD_PH out_ph 0 {{CLOAD}}
CLOAD_PL out_pl 0 {{CLOAD}}
ILOAD_H out_h 0 {heavy:.8g}
ILOAD_L out_l 0 {light:.8g}
ILOAD_PH out_ph 0 {heavy:.8g}
ILOAD_PL out_pl 0 {light:.8g}
XH {' '.join(instances['H'])} {subckt_name}
XL {' '.join(instances['L'])} {subckt_name}
XPH {' '.join(instances['PH'])} {subckt_name}
XPL {' '.join(instances['PL'])} {subckt_name}
.control
save all
.options savecurrents
set filetype=ascii
set units=degrees
op
let output_heavy_v = v(out_h)
let output_light_v = v(out_l)
let regulation_error_heavy_v = abs(v(out_h)-{ref:.8g})
let regulation_error_light_v = abs(v(out_l)-{ref:.8g})
let power_heavy_mw = {vdd:.8g}*abs(i(VDD_H))*1000
let power_light_mw = {vdd:.8g}*abs(i(VDD_L))*1000
print output_heavy_v output_light_v regulation_error_heavy_v regulation_error_light_v power_heavy_mw power_light_mw
ac dec 20 0.1 {ac_stop_hz:.8g}
meas ac gbw_heavy_hz when vdb(out_h)=0
meas ac phase_heavy_deg find vp(out_h) when vdb(out_h)=0
meas ac gbw_light_hz when vdb(out_l)=0
meas ac phase_light_deg find vp(out_l) when vdb(out_l)=0
meas ac psrr_heavy_db find vdb(out_ph) at=0.1
meas ac psrr_light_db find vdb(out_pl) at=0.1
print gbw_heavy_hz phase_heavy_deg gbw_light_hz phase_light_deg psrr_heavy_db psrr_light_db
wrdata {top_cell}_ACDC_SWEEP vdb(out_h) vp(out_h)
.endc
.end
"""

    def render_transient(
        self,
        *,
        top_cell: str,
        subckt_name: str,
        subckt_ports: list[str],
        include_block: str,
        values: dict[str, float | int],
        vdd: float,
        temp_c: float,
        vcm: float,
        step_time_s: float,
        tran_step_s: float,
        tran_stop_s: float,
    ) -> str:
        self._validate_ports()
        ref = float(self.simulation.get("reference_v", 1.8))
        bias = float(values.get("bias_voltage_v", self.simulation.get("bias_voltage_v", 1.2)))
        light = float(self.simulation.get("light_load_a", 10.0e-6))
        heavy = float(self.simulation.get("heavy_load_a", 10.0e-3))
        cload = float(self.simulation.get("load_cap_f", 45.0e-9))
        nodes = self._instance_nodes("vdd_t", "out_t", "ref_t", "bias_t", "0", "out_t")
        pulse_width = float(self.simulation.get("load_pulse_width_s", 50.0e-6))
        period = float(self.simulation.get("load_pulse_period_s", 1.0))
        return f"""* LDO load-step transient testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
VDD_T vdd_t 0 {vdd:.8g}
VREF_T ref_t 0 {ref:.8g}
VBIAS_T bias_t 0 {bias:.8g}
CLOAD_T out_t 0 {cload:.8g}
ILOAD_T out_t 0 PULSE({light:.8g} {heavy:.8g} {step_time_s:.8g} 1n 1n {pulse_width:.8g} {period:.8g})
XT {' '.join(nodes)} {subckt_name}
.control
tran {tran_step_s:.8g} {tran_stop_s:.8g}
wrdata {top_cell}_Tran v(out_t)
.endc
.end
"""

    def measurement_metadata(
        self,
        values: dict[str, float | int],
        *,
        vdd: float,
        temp_c: float,
        vcm: float,
    ) -> dict[str, Any]:
        return {
            "vdd_v": vdd,
            "reference_v": float(self.simulation.get("reference_v", 1.8)),
            "bias_voltage_v": float(values.get("bias_voltage_v", 1.2)),
            "light_load_a": float(self.simulation.get("light_load_a", 10.0e-6)),
            "heavy_load_a": float(self.simulation.get("heavy_load_a", 10.0e-3)),
            "load_cap_f": float(self.simulation.get("load_cap_f", 45.0e-9)),
            "temp_c": temp_c,
        }

    def parse_metrics(
        self,
        sim_dir: Path,
        top_cell: str,
        values: dict[str, float | int],
        *,
        vdd: float,
    ) -> dict[str, float]:
        metrics = _named_log_values(sim_dir / "ACDC.log")
        rows = _numeric_rows(sim_dir / f"{top_cell}_Tran")
        if rows:
            output = [row[-1] for row in rows if len(row) >= 2]
            ref = float(self.simulation.get("reference_v", 1.8))
            if output:
                metrics["load_step_undershoot_v"] = max(0.0, ref - min(output))
                metrics["load_step_overshoot_v"] = max(0.0, max(output) - ref)
        heavy_phase = metrics.get("phase_heavy_deg")
        light_phase = metrics.get("phase_light_deg")
        if heavy_phase is not None:
            metrics["phase_margin_heavy_deg"] = _phase_margin(heavy_phase)
        if light_phase is not None:
            metrics["phase_margin_light_deg"] = _phase_margin(light_phase)
        if "gbw_heavy_hz" in metrics and "gbw_light_hz" in metrics:
            metrics["GBW"] = min(metrics["gbw_heavy_hz"], metrics["gbw_light_hz"])
        if "power_heavy_mw" in metrics:
            metrics["Power"] = metrics["power_heavy_mw"]
        metrics["Active_Area"] = _area_proxy(values)
        return metrics

    def proxy_metrics(self, values: dict[str, float | int], vdd: float) -> dict[str, float]:
        return {"Active_Area": _area_proxy(values), "Power": 1.0, "GBW": 1.0e3}

    def _instance_nodes(self, vdd: str, feedback: str, reference: str, bias: str, vss: str, output: str) -> list[str]:
        roles = {
            str(self.ports["vdd"]).lower(): vdd,
            str(self.ports["feedback"]).lower(): feedback,
            str(self.ports["reference"]).lower(): reference,
            str(self.ports["bias"]).lower(): bias,
            str(self.ports["vss"]).lower(): vss,
            str(self.ports["output"]).lower(): output,
        }
        return [roles.get(port.lower(), port) for port in self.source_ports]

    def _validate_ports(self) -> None:
        if self.missing_ports:
            raise ValueError("LDO template requires ports: " + ", ".join(self.missing_ports))


def _named_log_values(path: Path) -> dict[str, float]:
    if not path.is_file():
        return {}
    values: dict[str, float] = {}
    pattern = re.compile(
        r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$"
    )
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = pattern.match(line)
        if match:
            values[match.group(1).lower()] = float(match.group(2))
    return values


def _numeric_rows(path: Path) -> list[list[float]]:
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


def _phase_margin(phase_deg: float) -> float:
    phase = ((float(phase_deg) + 180.0) % 360.0) - 180.0
    return 180.0 + phase if phase <= 0.0 else 180.0 - phase


def _area_proxy(values: dict[str, float | int]) -> float:
    area = 0.0
    for key, value in values.items():
        if key.endswith("_w"):
            area += float(value) * float(values.get(key[:-2] + "_l", 1.0))
    return max(area, 1.0e-9)
