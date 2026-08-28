import os
import unittest

import anaroutePy


LEF = os.environ.get("ANAROUTE_TEST_LEF", "/MAGICAL/examples/mockPDK/mock.lef")


class AddShape2PinGuardTest(unittest.TestCase):
    def setUp(self):
        self.router = anaroutePy.AnaroutePy()
        self.router.parseLef(LEF)
        self.assertGreater(self.router.numRoutingLayers(), 0)
        self.router.init()
        self.pin_index = self.router.addPin("p0", False, False)

    def test_valid_pin_layer_and_box(self):
        self.router.addShape2Pin(self.pin_index, 0, 0, 0, 100, 100)
        self.router.addShape2Pin("p0", 0, 100, 100, 200, 200)

    def test_pin_index_out_of_range(self):
        with self.assertRaisesRegex(IndexError, "pinIdx"):
            self.router.addShape2Pin(99, 0, 0, 0, 100, 100)

    def test_pin_name_does_not_exist(self):
        with self.assertRaisesRegex(IndexError, "does not exist"):
            self.router.addShape2Pin("missing", 0, 0, 0, 100, 100)

    def test_layer_index_out_of_range(self):
        with self.assertRaisesRegex(IndexError, "routing layer index"):
            self.router.addShape2Pin(
                self.pin_index,
                self.router.numRoutingLayers(),
                0,
                0,
                100,
                100,
            )

    def test_reversed_box(self):
        with self.assertRaisesRegex(ValueError, "lower coordinates"):
            self.router.addShape2Pin(self.pin_index, 0, 100, 0, 0, 100)

    def test_degenerate_box(self):
        with self.assertRaisesRegex(ValueError, "degenerate"):
            self.router.addShape2Pin(self.pin_index, 0, 0, 0, 0, 100)


if __name__ == "__main__":
    unittest.main()
