"""DC balance and compliance measurements for a self-biased current mirror."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import HarnessConfig
from ..design_init.netlist_parser import normalize_netlist_for_ngspice, parse_subcircuit


GROUND_ALIASES = {"0", "GND"}


class CurrentMirrorSimulationTemplate:
    name = "current_mirror_dc_balance_v1"

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.simulation = dict(config.data.get("simulation", {}))
        self.ports = dict(config.data.get("ports", {}))
        required = {role: self.ports.get(role) for role in ("vdd", "vss", "bias", "output")}
        self.missing_ports = [role for role, value in required.items() if not value]
        self.source_ports = list(parse_subcircuit(config.source_netlist, config.top_cell).ports)

    def normalize_netlist(self, text: str) -> str:
        return normalize_netlist_for_ngspice(text, self.source_ports)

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
        del ac_stop_hz
        self._validate_ports()
        bias = float(values.get("bias_voltage_v", self.simulation.get("bias_voltage_v", 0.8)))
        output_voltage = float(self.simulation.get("output_voltage_v", vcm))
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        return f"""* Current mirror DC balance testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {vdd:.8g}
VBIAS_HARNESS {self.bias} {self.vss} {bias:.8g}
VOUT_FORCE {self.output} {self.vss} {output_voltage:.8g}
XU {' '.join(instance_ports)} {subckt_name}
.control
save all
op
let supply_current = abs(i(VDD_HARNESS))
let reference_current = supply_current / 2
let output_balance_error = abs(i(VOUT_FORCE))
let mirror_error_fraction = output_balance_error / (reference_current + 1e-18)
let output_voltage = v({self.output})
let bias_voltage = v({self.bias})
wrdata {top_cell}_MIRROR reference_current output_balance_error mirror_error_fraction output_voltage bias_voltage supply_current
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
        bias = float(values.get("bias_voltage_v", self.simulation.get("bias_voltage_v", 0.8)))
        output_voltage = float(self.simulation.get("output_voltage_v", vcm))
        delta = float(self.simulation.get("output_step_v", 0.05))
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        return f"""* Current mirror output-compliance transient for {top_cell}
{include_block}
.temp {temp_c:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {vdd:.8g}
VBIAS_HARNESS {self.bias} {self.vss} {bias:.8g}
VOUT_FORCE {self.output} {self.vss} PULSE({output_voltage - delta:.8g} {output_voltage + delta:.8g} {step_time_s:.8g} 1n 1n 100n 200n)
XU {' '.join(instance_ports)} {subckt_name}
.control
tran {tran_step_s:.8g} {tran_stop_s:.8g}
wrdata {top_cell}_Tran i(VOUT_FORCE)
.endc
.end
"""

    def parse_metrics(
        self,
        sim_dir: Path,
        top_cell: str,
        values: dict[str, float | int],
        *,
        vdd: float,
    ) -> dict[str, float]:
        rows = _read_numeric_rows(sim_dir / f"{top_cell}_MIRROR")
        if not rows or len(rows[0]) < 12:
            return {}
        row = rows[0]
        reference_current = abs(row[1])
        output_error = abs(row[3])
        output_voltage = row[7]
        bias_voltage = row[9]
        supply_current = abs(row[11])
        return {
            "reference_current_uA": reference_current * 1.0e6,
            "output_balance_error_uA": output_error * 1.0e6,
            "mirror_error_fraction": abs(row[5]),
            "op_output_dc_v": output_voltage,
            "op_output_headroom_min_v": min(output_voltage, vdd - output_voltage),
            "op_bias_voltage_v": bias_voltage,
            "op_bias_headroom_min_v": min(bias_voltage, vdd - bias_voltage),
            "op_supply_current_a": supply_current,
            "Power": vdd * supply_current * 1000.0,
            "Active_Area": _area_proxy(values),
        }

    def measurement_metadata(
        self,
        values: dict[str, float | int],
        *,
        vdd: float,
        temp_c: float,
        vcm: float,
    ) -> dict[str, Any]:
        return {
            "bias_mode": "voltage",
            "bias_voltage_v": float(values.get("bias_voltage_v", 0.8)),
            "output_voltage_v": float(self.simulation.get("output_voltage_v", vcm)),
            "vdd_v": vdd,
            "temp_c": temp_c,
        }

    def proxy_metrics(self, values: dict[str, float | int], vdd: float) -> dict[str, float]:
        ref_w = float(values.get("reference_nmos_w", 1.26))
        out_w = float(values.get("output_nmos_w", ref_w))
        ref_l = float(values.get("reference_nmos_l", 0.15))
        out_l = float(values.get("output_nmos_l", ref_l))
        ratio = (out_w / max(out_l, 1.0e-12)) / (ref_w / max(ref_l, 1.0e-12))
        error = abs(ratio - 1.0)
        current_ua = max(0.1, 10.0 * max(vdd - float(values.get("bias_voltage_v", 0.8)) - 0.4, 0.05) ** 2)
        output_voltage = float(self.simulation.get("output_voltage_v", vdd * 0.5))
        return {
            "reference_current_uA": current_ua,
            "output_balance_error_uA": current_ua * error,
            "mirror_error_fraction": error,
            "op_output_headroom_min_v": min(output_voltage, vdd - output_voltage),
            "op_bias_headroom_min_v": min(float(values.get("bias_voltage_v", 0.8)), vdd - float(values.get("bias_voltage_v", 0.8))),
            "Power": vdd * current_ua / 1000.0,
            "Active_Area": _area_proxy(values),
        }

    @property
    def vdd(self) -> str:
        return str(self.ports["vdd"])

    @property
    def vss(self) -> str:
        return str(self.ports["vss"])

    @property
    def bias(self) -> str:
        return str(self.ports["bias"])

    @property
    def output(self) -> str:
        return str(self.ports["output"])

    def _validate_ports(self) -> None:
        if self.missing_ports:
            raise ValueError(f"current mirror template missing port roles: {', '.join(self.missing_ports)}")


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


def _area_proxy(values: dict[str, float | int]) -> float:
    area = 0.0
    for name, value in values.items():
        if name.endswith("_w"):
            area += float(value) * float(values.get(name[:-2] + "_l", 1.0))
    return max(area, 1.0e-9)
