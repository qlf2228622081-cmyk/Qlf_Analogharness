"""AnalogGym five-pin amplifier measurement contract.

The public amplifier netlists contain their bias source inside the subcircuit,
so they cannot use the six-pin OTA template.  This template follows the
benchmark's ACDC and unity-feedback transient topology while keeping the
controller and evidence pipeline circuit-independent.
"""

from __future__ import annotations

import math
from typing import Any

from ..config import HarnessConfig
from ..design_init.netlist_parser import (
    normalize_netlist_for_ngspice,
    parse_subcircuit,
    resolve_parameterized_mos_dimensions,
)


GROUND_ALIASES = {"0", "GND"}


class AnalogGymAmplifierSimulationTemplate:
    name = "analoggym_amplifier_reference_v1"

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.simulation = dict(config.data.get("simulation", {}))
        self.ports = dict(config.data.get("ports", {}))
        inputs = self.ports.get("inputs", {})
        if isinstance(inputs, dict):
            self.negative_input = str(inputs.get("negative", ""))
            self.positive_input = str(inputs.get("positive", ""))
        else:
            values = list(inputs) if isinstance(inputs, (list, tuple)) else []
            self.negative_input = str(values[0]) if values else ""
            self.positive_input = str(values[1]) if len(values) > 1 else ""
        required = {
            "vdd": self.ports.get("vdd"),
            "vss": self.ports.get("vss"),
            "negative input": self.negative_input,
            "positive input": self.positive_input,
            "output": self.ports.get("output"),
        }
        self.missing_ports = [name for name, value in required.items() if not value]
        self.source_ports = list(parse_subcircuit(config.source_netlist, config.top_cell).ports)

    @property
    def vdd(self) -> str:
        return str(self.ports["vdd"])

    @property
    def vss(self) -> str:
        return str(self.ports["vss"])

    @property
    def output(self) -> str:
        return str(self.ports["output"])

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
        cload = float(self.simulation.get("load_cap_f", 500.0e-12))
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        return f"""* AnalogGym amplifier ACDC reference testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
.param VDDVAL={vdd:.8g}
.param VCM={vcm:.8g}
.param CLOAD={cload:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {{VDDVAL}}
VINP_DC {self.positive_input} {self.vss} DC {{VCM}}
VIN_AC signal_in {self.vss} DC {{VCM}} AC 1
LFB_HARNESS {self.output} {self.negative_input} 1T
CIN_HARNESS {self.negative_input} signal_in 1T
CLOAD_HARNESS {self.output} {self.vss} {{CLOAD}}
XU {' '.join(instance_ports)} {subckt_name}
.control
save all
.options savecurrents
set filetype=ascii
set units=degrees
op
let supply_current = abs(i(VDD_HARNESS))
let output_dc = v({self.output})
let power_mw = {vdd:.8g} * supply_current * 1000
wrdata {top_cell}_ACDC_POWER power_mw
wrdata {top_cell}_ACDC_OP output_dc output_dc supply_current supply_current
ac dec 20 0.1 {ac_stop_hz:.8g}
meas ac dcgain_ find vdb({self.output}) at=0.1
meas ac gain_bandwidth_product_ when vdb({self.output})=0
meas ac phase_at_unity find vp({self.output}) when vdb({self.output})=0
let phase_margin = 180 + phase_at_unity
wrdata {top_cell}_ACDC_AC dcgain_
wrdata {top_cell}_ACDC_GBW_PM gain_bandwidth_product_ phase_margin
wrdata {top_cell}_ACDC_SWEEP vdb({self.output}) vp({self.output})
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
        cload = float(self.simulation.get("load_cap_f", 500.0e-12))
        pulse_low = float(self.simulation.get("transient_low_v", 0.3))
        pulse_high = float(self.simulation.get("transient_high_v", 0.5))
        pulse_width = float(self.simulation.get("transient_pulse_width_s", 200.0e-6))
        pulse_period = float(self.simulation.get("transient_pulse_period_s", 1.0))
        formal_ports = subckt_ports or self.source_ports
        nodes = [self.output if port.lower() == self.negative_input.lower() else port for port in formal_ports]
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        return f"""* AnalogGym amplifier unity-feedback transient testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
.param VDDVAL={vdd:.8g}
.param CLOAD={cload:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {{VDDVAL}}
VIN_STEP {self.positive_input} {self.vss} PULSE({pulse_low:.8g} {pulse_high:.8g} {step_time_s:.8g} 1n 1n {pulse_width:.8g} {pulse_period:.8g})
CLOAD_HARNESS {self.output} {self.vss} {{CLOAD}}
XU {' '.join(nodes)} {subckt_name}
.control
tran {tran_step_s:.8g} {tran_stop_s:.8g}
wrdata {top_cell}_Tran v({self.output}) v({self.positive_input})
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
            "bias_mode": "internal_current_source",
            "load_cap_f": float(self.simulation.get("load_cap_f", 500.0e-12)),
            "vdd_v": vdd,
            "vcm_v": vcm,
            "temp_c": temp_c,
            "ac_feedback": "1T_inductor_parallel_path_with_1T_series_capacitor",
            "transient_feedback": "unity_gain",
            "transient_pulse_width_s": float(
                self.simulation.get("transient_pulse_width_s", 200.0e-6)
            ),
        }

    def proxy_metrics(self, values: dict[str, float | int], vdd: float) -> dict[str, float]:
        widths = [float(value) for key, value in values.items() if key.lower().endswith("_w")]
        bias = float(values.get("bias_current_ua", 10.0))
        scale = max(sum(widths), 1.0)
        return {
            "dcgain": 20.0 * math.log10(scale),
            "GBW": 1.0e5 * math.sqrt(scale * max(bias, 0.1)),
            "phase_margin": 60.0,
            "Power": vdd * bias / 1000.0,
            "Active_Area": scale,
        }

    def _validate_ports(self) -> None:
        if self.missing_ports:
            raise ValueError(
                "AnalogGym amplifier template requires ports: " + ", ".join(self.missing_ports)
            )
