from __future__ import annotations

import unittest
from pathlib import Path

from tools.sky130_adapter import pcs_physical_test_suites as suites


class PcsPhysicalTestSuitesTest(unittest.TestCase):
    def test_every_adapter_python_test_is_classified_once(self) -> None:
        adapter_dir = Path(__file__).resolve().parent
        discovered = {
            f"tools.sky130_adapter.{path.stem}"
            for path in adapter_dir.glob("test_*.py")
            if path.name != Path(__file__).name
        }
        classified = [module for names in suites.SUITES.values() for module in names]

        self.assertEqual(len(classified), len(set(classified)))
        self.assertEqual(discovered, set(classified))

    def test_formal_production_gate_contains_runtime_contracts(self) -> None:
        production = set(suites.SUITES["production"])
        self.assertIn("tools.sky130_adapter.test_run_sky130_case_pipeline", production)
        self.assertIn("tools.sky130_adapter.test_remap_gds_to_sky130", production)
        self.assertIn("tools.sky130_adapter.test_magic_pex_contract", production)
        self.assertIn("tools.sky130_adapter.test_reextract_existing_gds", production)
        self.assertIn("tools.sky130_adapter.test_prepare_lvs_netlists", production)
        self.assertIn("tools.sky130_adapter.test_summarize_magic_pex", production)

    def test_setup_and_diagnostic_tools_do_not_block_production_gate(self) -> None:
        production = set(suites.SUITES["production"])
        setup = set(suites.SUITES["setup"])
        diagnostic = set(suites.SUITES["diagnostic"])

        self.assertIn("tools.sky130_adapter.test_generate_magical_sky130_pdk", setup)
        self.assertIn("tools.sky130_adapter.test_sky130_pin_layer_maps", diagnostic)
        self.assertNotIn("tools.sky130_adapter.test_generate_magical_sky130_pdk", production)
        self.assertNotIn("tools.sky130_adapter.test_sky130_pin_layer_maps", production)


if __name__ == "__main__":
    unittest.main()
