"""Simulation-template selection for supported circuit kinds."""

from __future__ import annotations

from ..adapters import get_simulation_adapter
from ..config import HarnessConfig
from .analoggym_amplifier import AnalogGymAmplifierSimulationTemplate
from .current_mirror import CurrentMirrorSimulationTemplate
from .inverter import InverterSimulationTemplate
from .ldo import LdoSimulationTemplate
from .ota import OtaSimulationTemplate


def load_simulation_template(config: HarnessConfig) -> OtaSimulationTemplate | CurrentMirrorSimulationTemplate | InverterSimulationTemplate | AnalogGymAmplifierSimulationTemplate | LdoSimulationTemplate:
    return get_simulation_adapter(config).create_simulation_template(config)


__all__ = ["AnalogGymAmplifierSimulationTemplate", "CurrentMirrorSimulationTemplate", "InverterSimulationTemplate", "LdoSimulationTemplate", "OtaSimulationTemplate", "load_simulation_template"]
