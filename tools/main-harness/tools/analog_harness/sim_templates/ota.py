"""Differential OTA AC, power, and transient simulation template."""

from __future__ import annotations

import math
from typing import Any

from ..config import HarnessConfig
from ..design_init.netlist_parser import normalize_netlist_for_ngspice, parse_subcircuit


GROUND_ALIASES = {"0", "GND"}


class OtaSimulationTemplate:
    name = "ota_ac_transient_v1"

    def __init__(self, config: HarnessConfig):
        self.config = config
        self.simulation = dict(config.data.get("simulation", {}))
        self.ports = dict(config.data.get("ports", {}))
        raw_inputs = self.ports.get("inputs", [])
        if isinstance(raw_inputs, dict):
            self.negative_input = str(raw_inputs.get("negative", ""))
            self.positive_input = str(raw_inputs.get("positive", ""))
        else:
            inputs = list(raw_inputs) if isinstance(raw_inputs, (list, tuple)) else []
            self.negative_input = str(inputs[0]) if len(inputs) > 0 else ""
            self.positive_input = str(inputs[1]) if len(inputs) > 1 else ""
        required = {
            "vdd": self.ports.get("vdd"),
            "vss": self.ports.get("vss"),
            "negative input": self.negative_input,
            "positive input": self.positive_input,
            "bias": self.ports.get("bias"),
            "output": self.ports.get("output"),
        }
        self.missing_ports = [name for name, value in required.items() if not value]
        paths = config.data.get("paths", {})
        if isinstance(paths, dict) and paths.get("source_netlist"):
            self.source_ports = list(parse_subcircuit(config.source_netlist, config.top_cell).ports)
        else:
            self.source_ports = []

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
        self._validate_ports()
        bias_source, bias_param = self._bias_source(values)
        bias_mode, bias_value = self._bias_value(values)
        cload = float(self.simulation.get("load_cap_f", 100.0e-15))
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        bias_source_name = "IBIAS_HARNESS" if bias_mode == "current" else "VBIAS_HARNESS"
        bias_current_expression = (
            f"{bias_value * 1.0e-6:.8g}"
            if bias_mode == "current"
            else f"abs(i({bias_source_name}))"
        )
        device_op = self._device_operating_point_command(top_cell)
        return f"""* Differential OTA ACDC testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
.param VDDVAL={vdd:.8g}
.param VCM={vcm:.8g}
{bias_param}
.param CLOAD={cload:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {{VDDVAL}}
{bias_source}
VINP_HARNESS {self.positive_input} {self.vss} DC {{VCM}} AC 0.5
VINN_HARNESS {self.negative_input} {self.vss} DC {{VCM}} AC -0.5
CLOAD_HARNESS {self.output} {self.vss} {{CLOAD}}
XU {' '.join(instance_ports)} {subckt_name}
.control
save all
.options savecurrents
set filetype=ascii
set units=degrees
op
let supply_current = abs(i(VDD_HARNESS))
let bias_current = {bias_current_expression}
let output_dc = v({self.output})
let bias_voltage = v({self.bias})
let power_mw = {vdd:.8g} * supply_current * 1000
wrdata {top_cell}_ACDC_POWER power_mw
wrdata {top_cell}_ACDC_OP output_dc bias_voltage supply_current bias_current
{device_op}
ac dec 20 1 {ac_stop_hz:.8g}
meas ac dcgain_ find vdb({self.output}) at = 1
meas ac gain_bandwidth_product_ when vdb({self.output})=0
meas ac phase_at_unity find vp({self.output}) when vdb({self.output})=0
let phase_margin = 180 + phase_at_unity
wrdata {top_cell}_ACDC_AC dcgain_
wrdata {top_cell}_ACDC_GBW_PM gain_bandwidth_product_ phase_margin
wrdata {top_cell}_ACDC_SWEEP vdb({self.output}) vp({self.output})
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
        mode, bias_value = self._bias_value(values)
        return {
            "bias_mode": mode,
            "bias_direction": "bias_to_vss" if mode == "current" else "bias_referenced_to_vss",
            "expected_bias_current_a": bias_value * 1.0e-6 if mode == "current" else None,
            "load_cap_f": float(self.simulation.get("load_cap_f", 100.0e-15)),
            "vdd_v": vdd,
            "vcm_v": vcm,
            "temp_c": temp_c,
        }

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
        bias_source, bias_param = self._bias_source(values)
        cload = float(self.simulation.get("load_cap_f", 100.0e-15))
        pulse_delta = float(self.simulation.get("input_step_v", 0.005))
        pulse_low = vcm - pulse_delta
        pulse_high = vcm + pulse_delta
        instance_ports = subckt_ports or self.source_ports
        vss_source = "" if self.vss.upper() in GROUND_ALIASES else f"VSS_HARNESS {self.vss} 0 0"
        return f"""* Differential OTA transient testbench for {top_cell}
{include_block}
.temp {temp_c:.8g}
.param VDDVAL={vdd:.8g}
.param VCM={vcm:.8g}
{bias_param}
.param CLOAD={cload:.8g}
{vss_source}
VDD_HARNESS {self.vdd} {self.vss} {{VDDVAL}}
{bias_source}
VINP_HARNESS {self.positive_input} {self.vss} PULSE({pulse_low:.8g} {pulse_high:.8g} {step_time_s:.8g} 1n 1n 100n 200n)
VINN_HARNESS {self.negative_input} {self.vss} DC {{VCM}}
CLOAD_HARNESS {self.output} {self.vss} {{CLOAD}}
XU {' '.join(instance_ports)} {subckt_name}
.control
tran {tran_step_s:.8g} {tran_stop_s:.8g}
wrdata {top_cell}_Tran v({self.output})
.endc
.end
"""

    def proxy_metrics(self, values: dict[str, float | int], vdd: float) -> dict[str, float]:
        input_w = self._first_value(values, ("input_pair_w", "diff_pair_w"), 1.26)
        input_l = self._first_value(values, ("input_pair_l", "diff_pair_l"), 0.15)
        load_w = self._first_value(values, ("load_pmos_w", "second_stage_pmos_w"), input_w)
        tail_w = self._first_value(values, ("tail_nmos_w", "second_stage_nmos_w"), input_w)
        bias_mode, bias_value = self._bias_value(values)
        if bias_mode == "current":
            current_ua = max(bias_value, 0.1)
        else:
            overdrive = max(bias_value - 0.4, 0.05)
            current_ua = max(0.1, 20.0 * tail_w / max(input_l, 0.05) * overdrive * overdrive)
        gm_proxy = math.sqrt(max(input_w * current_ua, 1.0e-9)) / max(input_l, 0.05)
        load_balance = 1.0 / (1.0 + abs(load_w - input_w) / max(load_w + input_w, 1.0e-9))
        gbw = max(1.0e3, 2.5e5 * gm_proxy)
        power_mw = vdd * current_ua / 1000.0
        area = self._area_proxy(values)
        return {
            "dcgain": 18.0 + 10.0 * math.log10(max(input_w * input_l * load_balance, 1.0)),
            "GBW": gbw,
            "phase_margin": 50.0 + 25.0 * load_balance,
            "Power": power_mw,
            "Active_Area": area,
            "settlingTime": 2.2 / gbw,
            "FOML": gbw * 100.0e-15 / max(power_mw * 1.0e-3, 1.0e-15),
            "FOMS": gbw / max(power_mw, 1.0e-15),
        }

    def _bias_source(self, values: dict[str, float | int]) -> tuple[str, str]:
        mode, value = self._bias_value(values)
        if mode == "current":
            return (
                f"IBIAS_HARNESS {self.bias} {self.vss} DC {{BIASVAL}}",
                f".param BIASVAL={value:.8g}u",
            )
        return (
            f"VBIAS_HARNESS {self.bias} {self.vss} DC {{BIASVAL}}",
            f".param BIASVAL={value:.8g}",
        )

    def _device_operating_point_command(self, top_cell: str) -> str:
        audit = self.simulation.get("measurement_audit", {})
        if not isinstance(audit, dict) or not bool(audit.get("capture_device_operating_points", False)):
            return ""
        instances = [str(value).lower() for value in audit.get("operating_point_instances", [])]
        vectors: list[str] = []
        for instance in instances:
            projected = f"m{instance[1:]}" if instance.startswith("x") else instance
            vectors.extend(
                f"@m.xu.{projected}[{field}]"
                for field in ("gm", "gds", "vgs", "vds", "id")
            )
        if not vectors:
            return ""
        return f"wrdata {top_cell}_ACDC_DEVICE_OP {' '.join(vectors)}"

    def _validate_ports(self) -> None:
        if self.missing_ports:
            raise ValueError(
                f"OTA simulation template requires ports: {', '.join(self.missing_ports)}"
            )

    def _bias_value(self, values: dict[str, float | int]) -> tuple[str, float]:
        bias = dict(self.simulation.get("bias", {}))
        mode = str(bias.get("mode", "current")).lower()
        if mode not in {"current", "voltage"}:
            raise ValueError(f"unsupported OTA bias mode: {mode}")
        default_variable = "ibias_current_uA" if mode == "current" else "bias_voltage_v"
        default_value = 10.0 if mode == "current" else 0.8
        variable = str(bias.get("variable", default_variable))
        return mode, float(values.get(variable, bias.get("default", default_value)))

    @staticmethod
    def _first_value(
        values: dict[str, float | int],
        names: tuple[str, ...],
        default: float,
    ) -> float:
        for name in names:
            if name in values:
                return float(values[name])
        return default

    @staticmethod
    def _area_proxy(values: dict[str, float | int]) -> float:
        area = 0.0
        for key, value in values.items():
            if not key.endswith("_w"):
                continue
            area += float(value) * float(values.get(key[:-2] + "_l", 1.0))
        return max(area, 1.0e-9)
