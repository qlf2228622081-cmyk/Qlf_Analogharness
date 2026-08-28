import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]


class WorkspaceInvariantTests(unittest.TestCase):
    def test_dfcfc2_sources_are_complete(self) -> None:
        samples_path = ROOT / "data/dfcfc2/modeling/samples.jsonl"
        samples = [
            json.loads(line)
            for line in samples_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

        self.assertEqual(len(samples), 95)
        self.assertTrue(
            all((ROOT / "data/dfcfc2/modeling" / row["provenance"]["raw_pex"]).is_file() for row in samples)
        )
        self.assertTrue(
            all((ROOT / "data/dfcfc2/modeling" / row["provenance"]["state_path"]).is_file() for row in samples)
        )

    def test_pinned_grpo_source_and_step300_checkpoint_exist(self) -> None:
        self.assertTrue((ROOT / "tools/analoggym-grpo/grpo.py").is_file())
        self.assertTrue((ROOT / "data/dfcfc2/grpo/checkpoint-step300.pth").is_file())


if __name__ == "__main__":
    unittest.main()
