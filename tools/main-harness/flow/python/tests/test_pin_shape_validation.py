import inspect
import unittest

from PnR import PnR


CONTEXT = {
    "top_cell": "top",
    "net_name": "net0",
    "net_index": 0,
    "pin_id": 0,
    "pin_index": 0,
    "node_name": "xm0",
    "node_index": 0,
    "child_circuit": "xm0",
    "internal_net_index": 0,
}


class PinShapeValidationTest(unittest.TestCase):
    def test_valid_shape(self):
        self.assertEqual(
            PnR.validatePinShapeInput(
                [0, 1, 2, 3], [10, 11, 12, 13], 0, 6, CONTEXT
            ),
            ([0, 1, 2, 3], [10, 11, 12, 13], 0),
        )

    def test_missing_shape(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            PnR.validatePinShapeInput(None, [0, 0, 1, 1], 0, 6, CONTEXT)

    def test_shape_needs_four_coordinates(self):
        with self.assertRaisesRegex(ValueError, "exactly four"):
            PnR.validatePinShapeInput([0, 1, 2], [0, 0, 1, 1], 0, 6, CONTEXT)

    def test_reversed_shape(self):
        with self.assertRaisesRegex(ValueError, "reversed"):
            PnR.validatePinShapeInput([2, 0, 1, 1], [2, 0, 1, 1], 0, 6, CONTEXT)

    def test_degenerate_shape(self):
        with self.assertRaisesRegex(ValueError, "degenerate"):
            PnR.validatePinShapeInput([0, 0, 0, 1], [0, 0, 0, 1], 0, 6, CONTEXT)

    def test_negative_layer(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            PnR.validatePinShapeInput([0, 0, 1, 1], [0, 0, 1, 1], -1, 6, CONTEXT)

    def test_invalid_pin_node_and_net_indices(self):
        for label in ("pin", "node", "internal net"):
            with self.subTest(label=label):
                with self.assertRaisesRegex(ValueError, label):
                    PnR.validateIndex(3, 3, label, CONTEXT)

    def test_formal_shape_recovery_records_provenance(self):
        shape, recovery = PnR.resolvePinShape(
            None,
            CONTEXT,
            {"shape": [0, 0, 2, 2], "provenance": "ioPin"},
        )
        self.assertEqual(shape, [0, 0, 2, 2])
        self.assertEqual(recovery["provenance"], "ioPin")

    def test_unproven_recovery_fails_fast(self):
        with self.assertRaisesRegex(ValueError, "provenance"):
            PnR.resolvePinShape(
                None,
                CONTEXT,
                {"shape": [0, 0, 2, 2], "provenance": "guessed"},
            )

    def test_route_failure_raises_diagnostic_runtime_error(self):
        source = inspect.getsource(PnR.runRoute)
        self.assertNotIn("assert(routerPass)", source)
        self.assertIn("Detailed routing failed", source)
        self.assertIn("ROUTE_FAILURE", source)


if __name__ == "__main__":
    unittest.main()
