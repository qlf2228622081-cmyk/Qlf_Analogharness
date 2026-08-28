import subprocess
import sys
import unittest
from pathlib import Path

from tools.common.iot_workspace.paths import (
    load_toolchain_lock,
    repo_root,
    workspace_paths,
)


class WorkspacePathsTests(unittest.TestCase):
    def test_workspace_paths_resolve_current_single_repo_layout(self):
        root = repo_root()
        paths = workspace_paths(root)

        self.assertEqual(paths.root, root)
        self.assertEqual(paths.main_harness, root / "tools" / "main-harness")
        self.assertEqual(paths.analoggym_grpo, root / "tools" / "analoggym-grpo")
        self.assertEqual(paths.magical, root / "tools" / "magical")
        self.assertEqual(paths.dfcfc2_modeling, root / "data" / "dfcfc2" / "modeling")
        self.assertEqual(paths.dfcfc2_grpo, root / "data" / "dfcfc2" / "grpo")

        missing = paths.missing_required_paths()
        self.assertEqual(missing, [])

    def test_toolchain_lock_records_frozen_versions_and_runtime_payloads(self):
        lock = load_toolchain_lock(repo_root())

        self.assertEqual(lock["tools"]["analoggym_grpo"]["commit"], "9f2cbba1463efeb5d6160311630e5d56b297f9bf")
        self.assertEqual(lock["tools"]["magical"]["commit"], "77fa037ac58b7194b5c5646fc4e511e9eec16ff9")
        self.assertEqual(
            lock["runtime_data"]["dfcfc2_step300_checkpoint"]["sha256"],
            "60845248dd6d87870ee9ec0ca0c5c5a2b88f64f4bfc94ea3323c6f090586f10a",
        )

    def test_doctor_reports_ok_for_imported_toolchain_and_dfcfc2_data(self):
        result = subprocess.run(
            [str(repo_root() / "tools" / "doctor")],
            check=False,
            cwd=repo_root(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("IOT doctor: OK", result.stdout)
        self.assertIn("dfcfc2 modeling: records=95", result.stdout)
        self.assertIn("main-harness: OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
