#!/usr/bin/env python3
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.adapters import (
    get_circuit_adapter,
    get_simulation_adapter,
    registered_circuit_kinds,
    supported_initialization_kinds,
)
from tools.analog_harness.config import HarnessConfig, load_harness_config
from tools.analog_harness.design_init.generator import initialize_design
from tools.analog_harness.design_init.netlist_parser import (
    infer_bias_mode,
    infer_current_mirror_ports,
    infer_inverter_ports,
    infer_ota_ports,
    normalize_netlist_for_ngspice,
    parse_subcircuit,
    resolve_parameterized_mos_dimensions,
)
from tools.analog_harness.sim_templates.current_mirror import CurrentMirrorSimulationTemplate
from tools.analog_harness.sim_templates.inverter import InverterSimulationTemplate
from tools.analog_harness.sim_templates.ldo import LdoSimulationTemplate
from tools.analog_harness.sim_templates.ota import OtaSimulationTemplate
from tools.analog_harness.sim import normalize_sky130_wrapper_units


OTA_NETLIST = Path("examples/ota_core_sky130_try/ota_core_magical.sp")
CURRENT_MIRROR_NETLIST = Path("examples/current_mirror_sky130_try/current_mirror_magical.sp")
INVERTER_NETLIST = Path("examples/inverter_sky130_try/inverter_clean.sp")
INVERTER_CONFIG = Path("examples/inverter_sky130_try/inverter.json")


class OtaDesignInitTest(unittest.TestCase):
    def test_parameterized_mos_dimensions_resolve_before_sky130_unit_normalization(self) -> None:
        source = (
            ".param WIDTH=2 LENGTH=0.5\n"
            ".subckt demo d g s b\n"
            "XM0 d g s b sky130_fd_pr__nfet_01v8 l='LENGTH' w='WIDTH*2' m=1\n"
            ".ends demo\n"
        )
        resolved = resolve_parameterized_mos_dimensions(source)
        self.assertIn("l=0.5", resolved)
        self.assertIn("w=4", resolved)

    def test_bare_parameterized_mos_dimensions_resolve(self) -> None:
        source = (
            ".param W_M1=2.02 L_M1=0.5\n"
            ".subckt demo d g s b\n"
            "XM1 d g s b sky130_fd_pr__nfet_01v8 L=L_M1 W=W_M1\n"
            ".ends demo\n"
        )
        resolved = resolve_parameterized_mos_dimensions(source)
        self.assertIn("L=0.5", resolved)
        self.assertIn("W=2.02", resolved)

    def test_circuit_adapter_registry_covers_reference_and_pilot_kinds(self) -> None:
        self.assertEqual(
            registered_circuit_kinds(),
            ("analoggym_amplifier", "current_mirror", "inverter", "ldo", "ota", "two_stage_amplifier"),
        )
        self.assertEqual(supported_initialization_kinds(), ("current_mirror", "inverter", "ota"))
        self.assertFalse(get_circuit_adapter("two_stage_amplifier").supports_initialization)
        self.assertFalse(get_circuit_adapter("analoggym_amplifier").supports_initialization)
        self.assertFalse(get_circuit_adapter("ldo").supports_initialization)
        for config_path in (
            "tools/analog_harness/configs/smcnr_se_2st_amp.yaml",
            "tools/analog_harness/configs/ota_core.yaml",
            "tools/analog_harness/configs/current_mirror_core.yaml",
            "tools/analog_harness/configs/inverter_core.yaml",
        ):
            config = load_harness_config(config_path)
            self.assertEqual(get_simulation_adapter(config).kind, config.circuit_kind)

    def test_init_design_generates_inverter_roles_and_template(self) -> None:
        parsed = parse_subcircuit(INVERTER_NETLIST, "inverter_core")
        self.assertEqual(
            infer_inverter_ports(parsed),
            {"vdd": "VPWR", "vss": "VGND", "input": "A", "output": "Y"},
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "inverter.yaml"
            manifest = initialize_design(
                netlist=INVERTER_NETLIST,
                source_config=INVERTER_CONFIG,
                top_cell="inverter_core",
                kind="inverter",
                output=output,
            )
            config = yaml.safe_load(output.read_text(encoding="utf-8"))

            self.assertEqual(manifest["circuit_kind"], "inverter")
            self.assertIsNone(manifest["bias_mode"])
            self.assertEqual(config["simulation"]["template"], "inverter")
            self.assertEqual(config["simulation"]["measurement_contract"], "inverter_logic_transient_v2")
            self.assertEqual(len(config["sizing_variables"]), 8)

    def test_inverter_template_parses_logic_levels_and_delay(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/inverter_core.yaml")
        template = InverterSimulationTemplate(config)
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "inverter_core_INV_DC").write_text(
                "0 0 0 1.8 0 1e-6\n1.8 1.8 1.8 0 1.8 1e-6\n",
                encoding="utf-8",
            )
            (root / "inverter_core_INV_TRAN").write_text(
                "0 0 0 1.8 0 0\n"
                "1e-8 1.8 1e-8 1.8 1e-8 -1e-6\n"
                "1.1e-8 1.8 1.1e-8 0 1.1e-8 -2e-6\n"
                "5e-8 0 5e-8 0 5e-8 -1e-6\n"
                "5.1e-8 0 5.1e-8 1.8 5.1e-8 -2e-6\n",
                encoding="utf-8",
            )

            metrics = template.parse_metrics(
                root,
                "inverter_core",
                {"pull_down_nmos_w": 1.0, "pull_down_nmos_l": 0.15},
                vdd=1.8,
            )

            self.assertEqual(metrics["logic_high_v"], 1.8)
            self.assertEqual(metrics["logic_low_v"], 0.0)
            self.assertAlmostEqual(metrics["prop_delay_s"], 1.0e-9)

    def test_init_design_generates_current_mirror_roles_and_measurement_contract(self) -> None:
        parsed = parse_subcircuit(CURRENT_MIRROR_NETLIST, "current_mirror_core")
        self.assertEqual(
            infer_current_mirror_ports(parsed),
            {"vdd": "VDD", "vss": "GND", "bias": "IBIAS", "output": "IOUT"},
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "current_mirror.yaml"
            manifest = initialize_design(
                netlist=CURRENT_MIRROR_NETLIST,
                top_cell="current_mirror_core",
                kind="current_mirror",
                output=output,
            )
            config = yaml.safe_load(output.read_text(encoding="utf-8"))
            variables = {item["name"]: item for item in config["sizing_variables"]}

            self.assertEqual(manifest["circuit_kind"], "current_mirror")
            self.assertEqual(config["simulation"]["template"], "current_mirror")
            self.assertEqual(config["simulation"]["measurement_contract"], "current_mirror_dc_balance_v1")
            self.assertEqual(variables["reference_nmos_w"]["instances"], ["m0"])
            self.assertEqual(variables["output_nmos_w"]["instances"], ["m1"])
            self.assertEqual(variables["reference_pmos_w"]["instances"], ["m2"])
            self.assertEqual(variables["output_pmos_w"]["instances"], ["m3"])

    def test_current_mirror_template_renders_balance_measurement(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "current_mirror.yaml"
            initialize_design(
                netlist=CURRENT_MIRROR_NETLIST,
                top_cell="current_mirror_core",
                kind="current_mirror",
                output=output,
            )
            template = CurrentMirrorSimulationTemplate(load_harness_config(output))
            testbench = template.render_acdc(
                top_cell="current_mirror_core",
                subckt_name="current_mirror_core",
                subckt_ports=template.source_ports,
                include_block='.include "mirror.sp"',
                values={"bias_voltage_v": 0.8},
                vdd=1.8,
                temp_c=27.0,
                vcm=0.9,
                ac_stop_hz=1.0e9,
            )

            self.assertIn("VOUT_FORCE IOUT GND 0.9", testbench)
            self.assertIn("let mirror_error_fraction", testbench)
            self.assertIn("wrdata current_mirror_core_MIRROR", testbench)

    def test_checked_in_current_mirror_config_loads(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/current_mirror_core.yaml")

        self.assertEqual(config.circuit_kind, "current_mirror")
        self.assertEqual(config.data["simulation"]["measurement_contract"], "current_mirror_dc_balance_v1")
        self.assertTrue(config.data["simulation"]["pvt"]["enabled"])
        self.assertEqual(len(config.variables), 17)

    def test_current_bias_source_sinks_from_bias_pin_to_vss(self) -> None:
        template = OtaSimulationTemplate.__new__(OtaSimulationTemplate)
        template.simulation = {"bias": {"mode": "current", "variable": "ibias_current_uA"}}
        template.ports = {"vdd": "vdda", "vss": "gnda", "bias": "ibias"}

        source, parameter = template._bias_source({"ibias_current_uA": 10.0})

        self.assertEqual(source, "IBIAS_HARNESS ibias gnda DC {BIASVAL}")
        self.assertEqual(parameter, ".param BIASVAL=10u")

    def test_parser_infers_ota_roles_and_voltage_bias(self) -> None:
        parsed = parse_subcircuit(OTA_NETLIST, "ota_core")
        ports = infer_ota_ports(parsed)

        self.assertEqual(parsed.name, "ota_core")
        self.assertEqual(len(parsed.mos_devices), 5)
        self.assertEqual(ports["inputs"], ["VINM", "VINP"])
        self.assertEqual(ports["output"], "VOUT")
        self.assertEqual(infer_bias_mode(parsed, ports["bias"]), "voltage")

    def test_init_design_generates_runnable_ota_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "auto_config.yaml"
            manifest = initialize_design(
                netlist=OTA_NETLIST,
                top_cell="ota_core",
                kind="ota",
                output=output,
            )
            config = yaml.safe_load(output.read_text(encoding="utf-8"))

            self.assertEqual(manifest["bias_mode"], "voltage")
            self.assertEqual(config["circuit_kind"], "ota")
            self.assertEqual(config["simulation"]["template"], "ota")
            self.assertFalse(config["verification"]["passive_aware"]["enabled"])
            variables = {item["name"]: item for item in config["sizing_variables"]}
            self.assertEqual(variables["input_pair_w"]["instances"], ["m6", "m2"])
            self.assertEqual(variables["load_pmos_w"]["instances"], ["m7", "m8"])
            self.assertEqual(variables["tail_nmos_w"]["instances"], ["m1"])
            self.assertIn("bias_voltage_v", variables)
            self.assertNotIn("&id", output.read_text(encoding="utf-8"))

    def test_checked_in_ota_config_loads(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/ota_core.yaml")

        self.assertEqual(config.circuit_kind, "ota")
        self.assertEqual(config.data["simulation"]["bias"]["mode"], "voltage")
        self.assertEqual(len(config.variables), 13)

    def test_ota_template_normalizes_magical_dialect_and_restores_pex_ports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "auto_config.yaml"
            initialize_design(
                netlist=OTA_NETLIST,
                top_cell="ota_core",
                kind="ota",
                output=output,
            )
            template = OtaSimulationTemplate(load_harness_config(output))
            magical = OTA_NETLIST.read_text(encoding="utf-8")
            normalized = template.normalize_netlist(magical)

            self.assertIn(".subckt ota_core VINP VINM IB VDD VOUT GND", normalized)
            self.assertIn("X6 net1 VINP net2 GND sky130_fd_pr__nfet_01v8", normalized)
            extracted = normalize_netlist_for_ngspice(
                ".subckt ota_core_flat\nX0 VOUT VINM GND GND sky130_fd_pr__nfet_01v8 w=1u l=0.15u\n.ends\n",
                template.source_ports,
            )
            self.assertIn(".subckt ota_core_flat VINP VINM IB VDD VOUT GND", extracted)

            testbench = template.render_acdc(
                top_cell="ota_core",
                subckt_name="ota_core",
                subckt_ports=template.source_ports,
                include_block='.include "ota.sp"',
                values={"bias_voltage_v": 0.8},
                vdd=1.8,
                temp_c=27.0,
                vcm=0.9,
                ac_stop_hz=1.0e9,
            )
            self.assertIn("VBIAS_HARNESS IB GND DC {BIASVAL}", testbench)
            self.assertIn(
                "wrdata ota_core_ACDC_OP output_dc bias_voltage supply_current bias_current",
                testbench,
            )
            self.assertIn("VINP_HARNESS VINP GND", testbench)
            self.assertIn("XU VINP VINM IB VDD VOUT GND ota_core", testbench)

    def test_sky130_wrapper_dimensions_are_rendered_in_microns(self) -> None:
        normalized = normalize_sky130_wrapper_units(
            "X1 d g s b sky130_fd_pr__nfet_01v8 l=150n w=1.26u nf=2\n"
        )

        self.assertIn("l=0.15 w=1.26", normalized)

    def test_ldo_template_keeps_independent_light_and_heavy_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "ldo.sp"
            source.write_text(
                ".subckt ldo Vdd vinp vinn Vb Vss Vreg\n.ends ldo\n",
                encoding="utf-8",
            )
            config = HarnessConfig(
                path=root / "ldo.yaml",
                repo_root=root,
                data={
                    "design_id": "ldo",
                    "top_cell": "ldo",
                    "paths": {"source_netlist": str(source)},
                    "ports": {
                        "vdd": "Vdd", "vss": "Vss", "feedback": "vinp",
                        "reference": "vinn", "bias": "Vb", "output": "Vreg",
                    },
                    "simulation": {
                        "reference_v": 1.8, "bias_voltage_v": 1.2,
                        "light_load_a": 1e-5, "heavy_load_a": 1e-2,
                    },
                },
            )
            template = LdoSimulationTemplate(config)
            testbench = template.render_acdc(
                top_cell="ldo", subckt_name="ldo", subckt_ports=template.source_ports,
                include_block='.include "ldo.sp"', values={"bias_voltage_v": 1.2},
                vdd=2.0, temp_c=27.0, vcm=1.8, ac_stop_hz=1e9,
            )
            self.assertIn("ILOAD_H out_h 0 0.01", testbench)
            self.assertIn("ILOAD_L out_l 0 1e-05", testbench)
            self.assertIn("phase_heavy_deg", testbench)
            self.assertIn("phase_light_deg", testbench)


if __name__ == "__main__":
    unittest.main()
