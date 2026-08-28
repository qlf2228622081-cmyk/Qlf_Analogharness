import importlib.util
import pathlib
import unittest


REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
GEOMETRY_UTILS_PATH = (
    REPO_ROOT / "device_generation/device_generation/geometry_utils.py"
)


def load_geometry_utils():
    spec = importlib.util.spec_from_file_location("geometry_utils", GEOMETRY_UTILS_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class GeometryUtilsTest(unittest.TestCase):
    def test_pick_right_edge_prefers_local_right_shape_over_full_width_bar(self):
        utils = load_geometry_utils()
        shapes = [
            ["M1", [-0.05, 0.35], [102.05, 0.45]],
            ["M1", [-0.05, -0.05], [0.05, 0.25]],
            ["M1", [101.95, -0.05], [102.05, 0.25]],
        ]

        picked = utils.pick_shape_near_x_edge(shapes, edge="right")

        self.assertEqual(picked, shapes[2])

    def test_pick_left_edge_prefers_local_left_shape_over_full_width_bar(self):
        utils = load_geometry_utils()
        shapes = [
            ["M1", [-0.05, 0.35], [102.05, 0.45]],
            ["M1", [-0.05, -0.05], [0.05, 0.25]],
            ["M1", [101.95, -0.05], [102.05, 0.25]],
        ]

        picked = utils.pick_shape_near_x_edge(shapes, edge="left")

        self.assertEqual(picked, shapes[1])

    def test_pick_corner_for_single_source_shape_prefers_nearest_cell_edge(self):
        utils = load_geometry_utils()
        left_shape = [["M1", [-0.05, -0.05], [0.05, 0.25]]]
        right_shape = [["M1", [10.15, -0.05], [10.25, 0.25]]]

        self.assertEqual(
            utils.pick_corner_for_pin(left_shape, cell_x1=-0.575, cell_x2=10.775, default_edge="right"),
            "left",
        )
        self.assertEqual(
            utils.pick_corner_for_pin(right_shape, cell_x1=-0.575, cell_x2=10.775, default_edge="left"),
            "right",
        )

    def test_gd_dogleg_avoids_intermediate_source_bus(self):
        utils = load_geometry_utils()
        drain = ["M1", [1.55, -0.25], [24.05, -0.15]]
        gate = ["M1", [-0.05, 1.35], [25.65, 1.45]]
        source = ["M1", [-0.05, 1.15], [25.65, 1.25]]

        lower, vertical, upper = utils.dogleg_around_horizontal_blocker(
            drain, gate, source, width=0.1, spacing=0.15
        )

        self.assertLessEqual(vertical[1][0], source[1][0] - 0.15)
        self.assertLessEqual(lower[1][1], source[1][1])
        self.assertGreaterEqual(upper[0][1], source[2][1])
        self.assertLessEqual(lower[0][0], vertical[0][0])
        self.assertGreaterEqual(upper[1][0], vertical[1][0])

    def test_gd_dogleg_rejects_non_bracketing_shapes(self):
        utils = load_geometry_utils()
        with self.assertRaisesRegex(ValueError, "do not bracket"):
            utils.dogleg_around_horizontal_blocker(
                ["M1", [0, 2], [1, 3]],
                ["M1", [0, 4], [1, 5]],
                ["M1", [0, 1], [10, 1.5]],
                width=0.1,
                spacing=0.15,
            )


if __name__ == "__main__":
    unittest.main()
