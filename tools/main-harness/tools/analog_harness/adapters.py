"""Circuit-kind registry shared by design initialization and simulation."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, Callable

from .config import HarnessConfig
from .design_init.netlist_parser import (
    ParsedSubcircuit,
    infer_bias_mode,
    infer_current_mirror_ports,
    infer_inverter_ports,
    infer_ota_ports,
)


PortInference = Callable[[ParsedSubcircuit], dict[str, Any]]


@dataclass(frozen=True)
class CircuitAdapter:
    kind: str
    template_names: tuple[str, ...]
    template_class: str
    infer_ports_fn: PortInference | None = None
    config_builder: str | None = None

    @property
    def supports_initialization(self) -> bool:
        return self.infer_ports_fn is not None and self.config_builder is not None

    def infer_ports(self, parsed: ParsedSubcircuit) -> dict[str, Any]:
        if self.infer_ports_fn is None:
            raise ValueError(f"circuit kind `{self.kind}` does not support automatic initialization")
        return self.infer_ports_fn(parsed)

    def build_initial_config(self, parsed: ParsedSubcircuit, common: dict[str, Any]) -> dict[str, Any]:
        if self.config_builder is None:
            raise ValueError(f"circuit kind `{self.kind}` does not support automatic initialization")
        generator = importlib.import_module("tools.analog_harness.design_init.generator")
        builder = getattr(generator, self.config_builder)
        kwargs = dict(common)
        if self.kind == "ota":
            kwargs["bias_mode"] = infer_bias_mode(parsed, str(common["ports"]["bias"]))
        return builder(**kwargs)

    def create_simulation_template(self, config: HarnessConfig) -> Any:
        module_name, class_name = self.template_class.rsplit(".", 1)
        template_type = getattr(importlib.import_module(module_name), class_name)
        return template_type(config)


_ADAPTERS = (
    CircuitAdapter(
        kind="ota",
        template_names=("ota", "differential_ota"),
        template_class="tools.analog_harness.sim_templates.ota.OtaSimulationTemplate",
        infer_ports_fn=infer_ota_ports,
        config_builder="_ota_config",
    ),
    CircuitAdapter(
        kind="current_mirror",
        template_names=("current_mirror", "mirror"),
        template_class="tools.analog_harness.sim_templates.current_mirror.CurrentMirrorSimulationTemplate",
        infer_ports_fn=infer_current_mirror_ports,
        config_builder="_current_mirror_config",
    ),
    CircuitAdapter(
        kind="inverter",
        template_names=("inverter", "digital_inverter"),
        template_class="tools.analog_harness.sim_templates.inverter.InverterSimulationTemplate",
        infer_ports_fn=infer_inverter_ports,
        config_builder="_inverter_config",
    ),
    CircuitAdapter(
        kind="two_stage_amplifier",
        template_names=("two_stage_amplifier",),
        template_class="tools.analog_harness.sim_templates.ota.OtaSimulationTemplate",
    ),
    CircuitAdapter(
        kind="analoggym_amplifier",
        template_names=("analoggym_amplifier",),
        template_class=(
            "tools.analog_harness.sim_templates.analoggym_amplifier."
            "AnalogGymAmplifierSimulationTemplate"
        ),
    ),
    CircuitAdapter(
        kind="ldo",
        template_names=("ldo", "ldo_light_heavy_load"),
        template_class="tools.analog_harness.sim_templates.ldo.LdoSimulationTemplate",
    ),
)

_BY_KIND = {adapter.kind: adapter for adapter in _ADAPTERS}
_BY_TEMPLATE = {
    template: adapter
    for adapter in _ADAPTERS
    for template in adapter.template_names
}


def get_circuit_adapter(kind: str) -> CircuitAdapter:
    normalized = kind.strip().lower()
    adapter = _BY_KIND.get(normalized)
    if adapter is None:
        raise ValueError(
            f"unsupported circuit kind `{kind}`; supported kinds: {', '.join(sorted(_BY_KIND))}"
        )
    return adapter


def get_simulation_adapter(config: HarnessConfig) -> CircuitAdapter:
    template = str(config.data.get("simulation", {}).get("template", "")).strip().lower()
    if not template:
        configured = config.circuit_kind.strip().lower()
        return _BY_KIND.get(configured, _BY_KIND["ota"])
    adapter = _BY_TEMPLATE.get(template)
    if adapter is None:
        raise ValueError(f"unsupported simulation template: {template}")
    configured_kind = config.circuit_kind.strip().lower()
    if configured_kind != adapter.kind:
        raise ValueError(
            f"simulation template `{template}` belongs to `{adapter.kind}`, not `{configured_kind}`"
        )
    return adapter


def supported_initialization_kinds() -> tuple[str, ...]:
    return tuple(sorted(adapter.kind for adapter in _ADAPTERS if adapter.supports_initialization))


def registered_circuit_kinds() -> tuple[str, ...]:
    return tuple(sorted(_BY_KIND))
