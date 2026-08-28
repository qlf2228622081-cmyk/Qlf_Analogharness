from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.action_space_contract import (
    apply_action_space_contract_to_config,
    load_action_space_contract,
)


class ActionSpaceContractTest(unittest.TestCase):
    def test_loads_leung_dfcfc2_analoggym_contract_with_m12_reference_and_range(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        contract_path = (
            repo_root
            / "tools/analog_harness/action_space_contracts/"
            / "leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml"
        )

        contract = load_action_space_contract(contract_path)

        self.assertEqual(contract["contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")
        self.assertEqual(contract["target_design_id"], "leung_dfcfc2_pin_3")
        m12 = contract["variables"]["M_M12"]
        self.assertEqual(m12["pcs_name"], "mosfet_12_1_m_gmf2_pmos")
        self.assertEqual(m12["instance"], "XM12")
        self.assertEqual(m12["initial_reference"], 4)
        self.assertEqual(m12["min"], 100)
        self.assertEqual(m12["max"], 500)
        self.assertEqual(m12["step"], 1)
        self.assertTrue(m12["integer"])

    def test_applies_contract_without_mutating_source_config(self) -> None:
        source_config = {
            "design_id": "leung_dfcfc2_pin_3",
            "top_cell": "leung_dfcfc2_pin_3",
            "sizing_variables": [
                {"name": "mosfet_12_1_m_gmf2_pmos", "init": 4, "min": 1, "max": 50, "step": 1, "integer": True},
                {"name": "current_0_bias", "init": 20.0, "min": 1.0, "max": 50.0, "step": 0.1},
            ],
        }
        contract = {
            "schema_version": "analog_harness.action_space_contract.v1",
            "contract_id": "leung_dfcfc2_pin_3.analoggym_action_space_v1",
            "target_design_id": "leung_dfcfc2_pin_3",
            "source_backend": "analoggym_grpo",
            "source_commit": "9f2cbba1463efeb5d6160311630e5d56b297f9bf",
            "mapping_contract": "amp_dfcfc2_to_stage3_leung_dfcfc2_v1",
            "variables": {
                "M_M12": {
                    "pcs_name": "mosfet_12_1_m_gmf2_pmos",
                    "instance": "XM12",
                    "physical_parameter": "m",
                    "initial_reference": 4,
                    "min": 100,
                    "max": 500,
                    "step": 1,
                    "integer": True,
                    "unit": "count",
                }
            },
        }

        aligned = apply_action_space_contract_to_config(source_config, contract)

        source_m12 = source_config["sizing_variables"][0]
        self.assertEqual(source_m12["max"], 50)
        self.assertNotIn("action_space_contract_id", source_config)
        self.assertEqual(aligned["action_space_contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")
        aligned_m12 = aligned["sizing_variables"][0]
        self.assertEqual(aligned_m12["min"], 100)
        self.assertEqual(aligned_m12["max"], 500)
        self.assertEqual(aligned_m12["init"], 4)
        self.assertEqual(aligned_m12["initial_reference"], 4)
        self.assertEqual(aligned_m12["provenance"]["source_commit"], "9f2cbba1463efeb5d6160311630e5d56b297f9bf")

    def test_writes_config_that_makes_grpo_m12_257_l0_legal(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        base_config_path = (
            repo_root
            / "generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/leung_dfcfc2_pin_3.yaml"
        )
        contract_path = (
            repo_root
            / "tools/analog_harness/action_space_contracts/"
            / "leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml"
        )
        base_config = yaml.safe_load(base_config_path.read_text(encoding="utf-8"))
        contract = load_action_space_contract(contract_path)

        aligned = apply_action_space_contract_to_config(base_config, contract)

        with tempfile.TemporaryDirectory() as tmp:
            aligned_path = Path(tmp) / "aligned.yaml"
            aligned_path.write_text(yaml.safe_dump(aligned, sort_keys=False), encoding="utf-8")
            loaded = yaml.safe_load(aligned_path.read_text(encoding="utf-8"))
        variables = {item["name"]: item for item in loaded["sizing_variables"]}
        self.assertLessEqual(variables["mosfet_12_1_m_gmf2_pmos"]["min"], 257)
        self.assertGreaterEqual(variables["mosfet_12_1_m_gmf2_pmos"]["max"], 257)


if __name__ == "__main__":
    unittest.main()
