import sys
import unittest
from pathlib import Path


FLOW_PYTHON = Path(__file__).resolve().parents[2] / "flow/python"
if str(FLOW_PYTHON) not in sys.path:
    sys.path.insert(0, str(FLOW_PYTHON))

from signal_path_utils import filter_signal_paths
from signal_path_utils import valid_net_indices


class SignalPathUtilsTest(unittest.TestCase):
    def test_valid_net_indices_skips_invalid_leaf_nets(self):
        class FakePin:
            def __init__(self, net_idx, valid):
                self.netIdx = net_idx
                self.valid = valid

        class FakeSubckt:
            def __init__(self):
                self._pins = [
                    FakePin(0, True),
                    FakePin(1, True),
                    FakePin(2, False),
                    FakePin(3, True),
                ]

            def numPins(self):
                return len(self._pins)

            def numNets(self):
                return 4

            def pin(self, idx):
                return self._pins[idx]

        self.assertEqual([0, 1, 3], valid_net_indices(FakeSubckt()))

    def test_filter_signal_paths_drops_paths_with_invalid_points(self):
        pin_paths = [["2", "0", "2"], ["0", "1"]]
        cell_paths = [["xm6", "xm0", "xm1"], ["xm2", "xm3"]]
        valid_lookup = {
            ("xm6", "2"): False,
            ("xm0", "0"): True,
            ("xm1", "2"): True,
            ("xm2", "0"): True,
            ("xm3", "1"): True,
        }

        kept_pin_paths, kept_cell_paths = filter_signal_paths(pin_paths, cell_paths, valid_lookup)

        self.assertEqual([["0", "1"]], kept_pin_paths)
        self.assertEqual([["xm2", "xm3"]], kept_cell_paths)

    def test_filter_signal_paths_drops_unknown_points_too(self):
        pin_paths = [["0", "1"]]
        cell_paths = [["xm2", "xm_missing"]]
        valid_lookup = {
            ("xm2", "0"): True,
        }

        kept_pin_paths, kept_cell_paths = filter_signal_paths(pin_paths, cell_paths, valid_lookup)

        self.assertEqual([], kept_pin_paths)
        self.assertEqual([], kept_cell_paths)


if __name__ == "__main__":
    unittest.main()
