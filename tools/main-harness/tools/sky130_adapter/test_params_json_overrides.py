import importlib.util
import pathlib
import importlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
PARAMS_PATH = REPO_ROOT / "flow/python/Params.py"
DEVICE_GEN_ROOT = REPO_ROOT / "device_generation"


def load_params_class():
    spec = importlib.util.spec_from_file_location("magical_params", PARAMS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.Params


class ParamsJsonOverridesTest(unittest.TestCase):
    def test_json_can_override_route_tables(self):
        Params = load_params_class()
        params = Params()
        params.fromJson(
            {
                "smallModuleAreaThreshold": 123,
                "powerWireWidthTable": [[0, 0.2]],
                "powerViaCutsTable": [[0, 2, 1, 2]],
                "signalAnalogWireWidthTable": [[0, 0.08], [50, 0.12]],
                "signalAnalogViaCutsTable": [[0, 1, 1, 1]],
                "blockSpacingFromAreaTableX": [[0.0, 0.5]],
                "blockSpacingFromAreaTableY": [[0.0, 0.6]],
                "usePowerStripe": False,
                "stackPowerPinsToTop": False,
                "skipTopLevelNwellBulkPins": True,
                "nwellBulkBottomTopLayer": 1,
            }
        )

        self.assertEqual(params.smallModuleAreaThreshold, 123)
        self.assertEqual(params.powerWireWidthTable, [[0, 0.2]])
        self.assertEqual(params.powerViaCutsTable, [[0, 2, 1, 2]])
        self.assertEqual(params.signalAnalogWireWidthTable, [[0, 0.08], [50, 0.12]])
        self.assertEqual(params.signalAnalogViaCutsTable, [[0, 1, 1, 1]])
        self.assertEqual(params.blockSpacingFromAreaTableX, [[0.0, 0.5]])
        self.assertEqual(params.blockSpacingFromAreaTableY, [[0.0, 0.6]])
        self.assertFalse(params.usePowerStripe)
        self.assertFalse(params.stackPowerPinsToTop)
        self.assertTrue(params.skipTopLevelNwellBulkPins)
        self.assertEqual(params.nwellBulkBottomTopLayer, 1)

    @unittest.skipUnless(importlib.util.find_spec("gdspy") is not None, "gdspy not installed in host test env")
    def test_pmos_bulk_pin_can_drop_to_m1(self):
        sys.path.insert(0, str(DEVICE_GEN_ROOT))
        try:
            from device_generation.Mosfet import Mosfet

            mos = Mosfet(
                False,
                "pmos_test",
                0.22,
                10.0,
                1,
                ["mac"],
                spectre=False,
                guardRingBottomTopMet=1,
            )
        finally:
            sys.path.pop(0)

        self.assertEqual(mos.bulk.shape[0][0], "M1")


if __name__ == "__main__":
    unittest.main()
