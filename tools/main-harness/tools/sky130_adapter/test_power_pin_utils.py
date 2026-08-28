import importlib.util
import unittest
from pathlib import Path


MODULE = Path(__file__).resolve().parents[2] / "flow/python/power_pin_utils.py"


def load_module():
    spec = importlib.util.spec_from_file_location("power_pin_utils", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PowerPinUtilsTest(unittest.TestCase):
    def test_wide_bus_becomes_centered_square(self):
        helper = load_module()
        self.assertEqual(
            helper.compact_power_stack_shape(-50, 1150, 6450, 1250),
            [3150, 1150, 3250, 1250],
        )

    def test_existing_square_is_unchanged(self):
        helper = load_module()
        self.assertEqual(
            helper.compact_power_stack_shape(25950, -650, 26050, -550),
            [25950, -650, 26050, -550],
        )

    def test_tall_rail_is_unchanged(self):
        helper = load_module()
        self.assertEqual(
            helper.compact_power_stack_shape(10, 20, 110, 420),
            [10, 20, 110, 420],
        )

    def test_degenerate_shape_is_rejected(self):
        helper = load_module()
        with self.assertRaisesRegex(ValueError, "positive"):
            helper.compact_power_stack_shape(0, 0, 0, 100)


if __name__ == "__main__":
    unittest.main()
