import pathlib
import sys
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEVICE_GEN_ROOT = REPO_ROOT / "device_generation"
if str(DEVICE_GEN_ROOT) not in sys.path:
    sys.path.insert(0, str(DEVICE_GEN_ROOT))

try:
    import gdspy  # noqa: F401
    from device_generation.Mosfet import Mosfet
    from device_generation.basic import basic
    from device_generation.glovar import tsmc40_glovar as glovar
    HAVE_GDSPY = True
except ModuleNotFoundError:
    HAVE_GDSPY = False


@unittest.skipUnless(HAVE_GDSPY, "gdspy is required for leaf geometry regression tests")
class MosfetLeafRegressionTest(unittest.TestCase):
    @staticmethod
    def _pin_component_roots(mos, pin):
        by_spec = mos.cell.get_polygons(by_spec=True)
        boxes = []
        for layer_name in ("M1", "M2", "VIA1"):
            for polygon in by_spec.get((glovar.layer[layer_name], 0), []):
                boxes.append(
                    (
                        layer_name,
                        [
                            float(min(point[0] for point in polygon)),
                            float(min(point[1] for point in polygon)),
                            float(max(point[0] for point in polygon)),
                            float(max(point[1] for point in polygon)),
                        ],
                    )
                )
        parent = list(range(len(boxes)))

        def find(index):
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        def union(left, right):
            left, right = find(left), find(right)
            if left != right:
                parent[right] = left

        def touch(left, right):
            return (
                max(left[0], right[0]) <= min(left[2], right[2])
                and max(left[1], right[1]) <= min(left[3], right[3])
            )

        for left in range(len(boxes)):
            for right in range(left):
                left_layer, left_box = boxes[left]
                right_layer, right_box = boxes[right]
                same_metal = left_layer == right_layer and left_layer != "VIA1"
                via_bridge = (
                    left_layer == "VIA1" and right_layer in {"M1", "M2"}
                ) or (
                    right_layer == "VIA1" and left_layer in {"M1", "M2"}
                )
                if (same_metal or via_bridge) and touch(left_box, right_box):
                    union(left, right)

        roots = set()
        for shape in pin.shape:
            shape_box = [shape[1][0], shape[1][1], shape[2][0], shape[2][1]]
            roots.update(
                find(index)
                for index, (layer_name, box) in enumerate(boxes)
                if layer_name == "M1" and touch(box, shape_box)
            )
        return roots

    def test_corner_nwell_square_with_extension_contains_contact(self):
        cell = basic.nwell_square("NP", [1], 1)
        polys = cell.get_polygons(by_spec=True)

        self.assertIn((glovar.layer["CO"], 0), polys)
        self.assertGreaterEqual(len(polys[(glovar.layer["CO"], 0)]), 1)

    def test_corner_nwell_square_without_extension_keeps_no_contact(self):
        cell = basic.nwell_square("NP", [], 1)
        polys = cell.get_polygons(by_spec=True)

        self.assertNotIn((glovar.layer["CO"], 0), polys)

    def test_pmos_gd_keeps_logical_drain_on_right_and_source_on_left(self):
        mos = Mosfet(
            False,
            "pmos_gd_regress",
            0.22,
            10.0,
            1,
            ["mac"],
            spectre=False,
            pinConType="GD",
            bulkCon=[2],
            guardRingBottomTopMet=0,
        )

        drain_shape = mos.drain.shape[0]
        source_shape = mos.source.shape[0]

        self.assertGreater(drain_shape[1][0], source_shape[1][0])
        self.assertGreater(drain_shape[2][0], source_shape[2][0])

    def test_nmos_gd_keeps_logical_drain_on_right_and_source_on_left(self):
        mos = Mosfet(
            True,
            "nmos_gd_regress",
            1.5,
            10.0,
            1,
            ["mac"],
            spectre=False,
            pinConType="GD",
            bulkCon=[],
        )

        drain_shape = mos.drain.shape[0]
        source_shape = mos.source.shape[0]

        self.assertGreater(drain_shape[1][0], source_shape[1][0])
        self.assertGreater(drain_shape[2][0], source_shape[2][0])

    def test_multifinger_pmos_gd_connects_gate_drain_but_not_source(self):
        mos = Mosfet(
            False,
            "pmos_gd_multifinger_connectivity",
            4.0,
            1.0,
            4,
            ["mac"],
            spectre=False,
            pinConType="GD",
            bulkCon=[2],
            guardRingBottomTopMet=0,
        )

        drain = self._pin_component_roots(mos, mos.drain)
        gate = self._pin_component_roots(mos, mos.gate)
        source = self._pin_component_roots(mos, mos.source)

        self.assertTrue(drain & gate)
        self.assertFalse((drain & gate) & source)

    def test_multifinger_nmos_gd_connects_gate_drain_but_not_source(self):
        mos = Mosfet(
            True,
            "nmos_gd_multifinger_connectivity",
            4.0,
            1.0,
            4,
            ["mac"],
            spectre=False,
            pinConType="GD",
            bulkCon=[],
        )

        drain = self._pin_component_roots(mos, mos.drain)
        gate = self._pin_component_roots(mos, mos.gate)
        source = self._pin_component_roots(mos, mos.source)

        self.assertTrue(drain & gate)
        self.assertFalse((drain & gate) & source)


if __name__ == "__main__":
    unittest.main()
