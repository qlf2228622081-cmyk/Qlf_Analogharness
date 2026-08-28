from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.stage3_amplifier import WAVES, _design_variable_defaults, build_config


class Stage3AmplifierTest(unittest.TestCase):
    def test_design_variable_parser_keeps_capacitor_and_current_units(self) -> None:
        parsed = _design_variable_defaults(".param CAPACITOR_0=1.5p CURRENT_0_BIAS=20u MOSFET_0_M_X=4")
        self.assertEqual(parsed["CAPACITOR_0"], (1.5, "p"))
        self.assertEqual(parsed["CURRENT_0_BIAS"], (20.0, "u"))

    def test_source_units_are_normalized_to_config_units(self) -> None:
        from tools.analog_harness.stage3_amplifier import _sizing_variables

        variables = _sizing_variables(
            {
                "CAPACITOR_0": (347.0, "f"),
                "CURRENT_0_BIAS": (630.0, "n"),
            }
        )
        by_param = {item["param"]: item for item in variables}
        self.assertAlmostEqual(by_param["CAPACITOR_0"]["init"], 0.347)
        self.assertEqual(by_param["CAPACITOR_0"]["step"], 0.001)
        self.assertAlmostEqual(by_param["CURRENT_0_BIAS"]["init"], 0.63)
        self.assertAlmostEqual(by_param["CURRENT_0_BIAS"]["min"], 0.63)

    def test_known_waivers_are_scoped_to_the_matching_source(self) -> None:
        self.assertEqual(
            build_config_for_waiver_test("Alfio_RAFFC_Pin_3"),
            [["xm21", "xm22"], ["xm14", "xm13"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("HoiLee_AFFC_Pin_3"),
            [["xm15", "xm14"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("Leung_DFCFC1_Pin_3"),
            [["xm15", "xm14"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("Leung_DFCFC2_Pin_3"),
            [["xm15", "xm14"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("Leung_NMCNR_Pin_3"),
            [["xm14", "xm13"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("Peng_ACBC_Pin_3"),
            [["xm15", "xm14"]],
        )
        self.assertEqual(
            build_config_for_waiver_test("Tan_CLIA_Pin_3"),
            [["xm12", "xm14"]],
        )

    def test_build_config_uses_default_sizing_and_observation_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            amplifier = root / "AnalogGym" / "Amplifier"
            source_dir = amplifier / "spice_netlist"
            variable_dir = amplifier / "design_variables"
            source_dir.mkdir(parents=True)
            variable_dir.mkdir()
            source_name = "Sau_CFCC_Pin_3"
            (source_dir / source_name).write_text(
                ".subckt sau_cfcc_pin_3 gnda vdda vinn vinp vout\n"
                "xm0 vout vinp gnda gnda sky130_fd_pr__nfet_01v8 l='MOSFET_0_L_X' w='MOSFET_0_W_X' m='MOSFET_0_M_X'\n"
                ".ends sau_cfcc_pin_3\n",
                encoding="utf-8",
            )
            (variable_dir / source_name).write_text(
                ".param MOSFET_0_L_X=1 MOSFET_0_W_X=2 MOSFET_0_M_X=4 CAPACITOR_0=2p CURRENT_0_BIAS=20u CLOAD=500p VCM=300m\n",
                encoding="utf-8",
            )

            config = build_config(root, source_name, "A")

        self.assertEqual(config["performance_reporting"]["mode"], "observation_only")
        self.assertEqual(
            config["layout"]["symmetry_constraint_waivers"],
            [["xm10", "xm7"], ["xm22", "xm23"], ["xm14", "xm13"]],
        )
        self.assertEqual(
            config["layout"]["magical_config_overrides"],
            {"useDeviceProximity": False},
        )
        self.assertEqual(
            config["layout"]["magical_env"]["MAGICAL_ANAROUTE_PYTHONPATH"],
            "/MAGICAL/generated/analog_harness/stage2_pin_shape_repair_v1/preflight/anaroute_release_module",
        )
        self.assertEqual(config["layout"]["required_magic_version"], "8.3.637")
        self.assertEqual(config["performance"], {})
        self.assertEqual(config["ports"]["vdd"], "vdda")
        names = {item["param"] for item in config["sizing_variables"]}
        self.assertNotIn("CLOAD", names)
        self.assertNotIn("VCM", names)
        self.assertIn("CAPACITOR_0", names)
        self.assertIn("CURRENT_0_BIAS", names)

    def test_ramos_uses_narrow_long_net_wire_experiment(self) -> None:
        from tools.analog_harness.stage3_amplifier import MAGICAL_CONFIG_OVERRIDES

        self.assertEqual(
            MAGICAL_CONFIG_OVERRIDES["Ramos_PFC_Pin_3"],
            {
                "useDeviceProximity": False,
                "signalAnalogWireWidthTable": [[0, 0.1]],
                "signalAnalogViaCutsTable": [[0, 2, 1, 2], [80, 4, 2, 2]],
            },
        )

    def test_dfcfc2_uses_narrow_long_net_wire_experiment(self) -> None:
        from tools.analog_harness.stage3_amplifier import MAGICAL_CONFIG_OVERRIDES

        self.assertEqual(
            MAGICAL_CONFIG_OVERRIDES["Leung_DFCFC2_Pin_3"],
            {"signalAnalogWireWidthTable": [[0, 0.1]]},
        )

    def test_qu2017_disables_only_proximity_grouping(self) -> None:
        from tools.analog_harness.stage3_amplifier import MAGICAL_CONFIG_OVERRIDES

        self.assertEqual(
            MAGICAL_CONFIG_OVERRIDES["Qu2017_AZC_Pin_3"],
            {
                "useDeviceProximity": False,
            },
        )

    def test_dfcfc1_uses_narrow_long_net_wire_experiment(self) -> None:
        from tools.analog_harness.stage3_amplifier import MAGICAL_CONFIG_OVERRIDES

        self.assertEqual(
            MAGICAL_CONFIG_OVERRIDES["Leung_DFCFC1_Pin_3"],
            {"signalAnalogWireWidthTable": [[0, 0.1]]},
        )

    def test_yan_uses_narrow_power_wire_experiment(self) -> None:
        from tools.analog_harness.stage3_amplifier import MAGICAL_CONFIG_OVERRIDES

        self.assertEqual(
            MAGICAL_CONFIG_OVERRIDES["Yan_AZ_Pin_3"],
            {"powerWireWidthTable": [[0, 0.3]]},
        )

def build_config_for_waiver_test(source_name: str) -> list[list[str]]:
    """Keep the source-specific waiver registry directly testable."""

    from tools.analog_harness.stage3_amplifier import SYMMETRY_WAIVERS

    return SYMMETRY_WAIVERS.get(source_name, [])
