"""Logic-level and transient measurements for a CMOS inverter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import HarnessConfig
from ..design_init.netlist_parser import normalize_netlist_for_ngspice, parse_subcircuit


GROUND_ALIASES = {"0", "GND"}


class InverterSimulationTemplate:
    name = "inverter_logic_transient_v2"

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.ports = dict(config.data.get("ports", {}))
        required = {role: self.ports.get(role) for role in ("vdd", "vss", "input", "output")}
        self.missing_ports = [role for role, value in required.items() if not value]
        self.source_ports = list(parse_subcircuit(config.source_netlist, config.top_cell).ports)

    def normalize_netlist(self, text: str) -> str:
        return normalize_netlist_for_ngspice(text, self.source_ports)

    def render_acdc(self, *, top_cell: str, subckt_name: str, subckt_ports: list[str], include_block: str,
                    values: dict[str, float | int], vdd: float, temp_c: float, vcm: float,
                    ac_stop_hz: float) -> str:
        del values, vcm, ac_stop_hz
        self._validate_ports()
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        step = vdd / 100.0
        return f"""* Inverter DC transfer testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {vdd:.8g}
VIN_HARNESS {self.input} {self.vss} 0
XU {' '.join(instance_ports)} {subckt_name}
.control
dc VIN_HARNESS 0 {vdd:.8g} {step:.8g}
let supply_current = abs(i(VDD_HARNESS))
wrdata {top_cell}_INV_DC v({self.input}) v({self.output}) supply_current
.endc
.end
"""

    def render_transient(self, *, top_cell: str, subckt_name: str, subckt_ports: list[str],
                         include_block: str, values: dict[str, float | int], vdd: float,
                         temp_c: float, vcm: float, step_time_s: float, tran_step_s: float,
                         tran_stop_s: float) -> str:
        del values, vcm
        self._validate_ports()
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        pulse_width = max(20.0e-9, (tran_stop_s - step_time_s) * 0.4)
        period = pulse_width * 2.0
        return f"""* Inverter transient testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {vdd:.8g}
VIN_HARNESS {self.input} {self.vss} PULSE(0 {vdd:.8g} {step_time_s:.8g} 0.1n 0.1n {pulse_width:.8g} {period:.8g})
XU {' '.join(instance_ports)} {subckt_name}
.control
tran {tran_step_s:.8g} {tran_stop_s:.8g}
wrdata {top_cell}_INV_TRAN v({self.input}) v({self.output}) i(VDD_HARNESS)
.endc
.end
"""

    def parse_metrics(self, sim_dir: Path, top_cell: str, values: dict[str, float | int], *,
                      vdd: float) -> dict[str, float]:
        dc = _read_vectors(sim_dir / f"{top_cell}_INV_DC", 3)
        tran = _read_vectors(sim_dir / f"{top_cell}_INV_TRAN", 3)
        if not dc or not tran:
            return {}
        logic_high = dc[0][2]
        logic_low = dc[-1][2]
        input_rises = _crossings(tran, 1, 0.5 * vdd, rising=True)
        input_falls = _crossings(tran, 1, 0.5 * vdd, rising=False)
        output_rises = _crossings(tran, 2, 0.5 * vdd, rising=True)
        output_falls = _crossings(tran, 2, 0.5 * vdd, rising=False)
        delays = _paired_delays(input_rises, output_falls) + _paired_delays(input_falls, output_rises)
        metrics = {
            "logic_high_v": logic_high,
            "logic_low_v": logic_low,
            "output_swing_v": logic_high - logic_low,
            "Power": vdd * _average_abs_current(tran) * 1000.0,
            "Active_Area": _area_proxy(values),
        }
        if delays:
            metrics["prop_delay_s"] = sum(delays) / len(delays)
        return metrics

    def measurement_metadata(self, values: dict[str, float | int], *, vdd: float, temp_c: float,
                             vcm: float) -> dict[str, Any]:
        del values, vcm
        return {"stimulus": "rail_to_rail_pulse", "vdd_v": vdd, "temp_c": temp_c}

    def proxy_metrics(self, values: dict[str, float | int], vdd: float) -> dict[str, float]:
        nmos_w = float(values.get("pull_down_nmos_w", 1.0))
        pmos_w = float(values.get("pull_up_pmos_w", 2.0))
        drive = max(nmos_w + pmos_w, 0.1)
        return {
            "logic_high_v": vdd,
            "logic_low_v": 0.0,
            "output_swing_v": vdd,
            "prop_delay_s": 1.0e-9 / drive,
            "Power": 0.01 * drive,
            "Active_Area": _area_proxy(values),
        }

    @property
    def vdd(self) -> str:
        return str(self.ports["vdd"])

    @property
    def vss(self) -> str:
        return str(self.ports["vss"])

    @property
    def input(self) -> str:
        return str(self.ports["input"])

    @property
    def output(self) -> str:
        return str(self.ports["output"])

    def _validate_ports(self) -> None:
        if self.missing_ports:
            raise ValueError(f"inverter template missing port roles: {', '.join(self.missing_ports)}")


def _read_vectors(path: Path, vector_count: int) -> list[list[float]]:
    rows: list[list[float]] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            raw = [float(item) for item in line.split()]
        except ValueError:
            continue
        if len(raw) >= vector_count * 2:
            rows.append([raw[0], *[raw[index * 2 + 1] for index in range(vector_count)]])
    return rows


def _crossings(rows: list[list[float]], column: int, threshold: float, *, rising: bool) -> list[float]:
    crossings: list[float] = []
    for previous, current in zip(rows, rows[1:]):
        crossed = previous[column] < threshold <= current[column] if rising else previous[column] > threshold >= current[column]
        if crossed:
            delta = current[column] - previous[column]
            fraction = (threshold - previous[column]) / delta if delta else 1.0
            crossings.append(previous[0] + fraction * (current[0] - previous[0]))
    return crossings


def _paired_delays(inputs: list[float], outputs: list[float]) -> list[float]:
    if not inputs or not outputs:
        return []
    return [min(abs(output - input_time) for output in outputs) for input_time in inputs]


def _average_abs_current(rows: list[list[float]]) -> float:
    if len(rows) < 2:
        return 0.0
    charge = 0.0
    for previous, current in zip(rows, rows[1:]):
        delta_t = max(0.0, current[0] - previous[0])
        charge += 0.5 * (abs(previous[3]) + abs(current[3])) * delta_t
    duration = rows[-1][0] - rows[0][0]
    return charge / duration if duration > 0 else 0.0


def _area_proxy(values: dict[str, float | int]) -> float:
    return sum(float(value) * float(values.get(name[:-2] + "_l", 1.0))
               for name, value in values.items() if name.endswith("_w"))
