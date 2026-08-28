import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]


class PreMigrationWorkspaceInvariantTests(unittest.TestCase):
    def test_dfcfc2_sources_are_complete(self) -> None:
        dataset = json.loads(
            (ROOT / "datasets/dfcfc2_parasitic/current/dataset.json").read_text()
        )

        self.assertEqual(len(dataset["samples"]), 95)
        self.assertTrue(
            all(Path(row["provenance"]["raw_pex"]).is_file() for row in dataset["samples"])
        )
        self.assertTrue(
            all(Path(row["provenance"]["state_path"]).is_file() for row in dataset["samples"])
        )

    def test_pinned_grpo_source_and_step300_checkpoint_exist(self) -> None:
        self.assertTrue(
            (
                ROOT
                / "references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf/grpo.py"
            ).is_file()
        )
        self.assertTrue(
            (
                ROOT
                / "references/.codex-worktrees/analoggym-dfcfc2-grpo-checkpoint"
                / "training_saves/grpo_amp_dfcfc2_20260825-013651/grpo_policy_step_300.pth"
            ).is_file()
        )


if __name__ == "__main__":
    unittest.main()
