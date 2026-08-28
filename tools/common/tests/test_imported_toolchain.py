from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]


class FrozenToolchainTests(unittest.TestCase):
    def test_frozen_toolchain_files(self):
        self.assertTrue((ROOT / "tools/analoggym-grpo/grpo.py").is_file())
        self.assertTrue((ROOT / "tools/magical/tools/sky130_adapter").is_dir())
        self.assertTrue((ROOT / "tools/main-harness/tools/analog_harness/cli.py").is_file())
        self.assertTrue((ROOT / "data/dfcfc2/grpo/checkpoint-step300.pth").is_file())


if __name__ == "__main__":
    unittest.main()
