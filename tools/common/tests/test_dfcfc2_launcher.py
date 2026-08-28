import json
import subprocess
import unittest

from tools.common.iot_workspace.paths import repo_root


class Dfcfc2LauncherTests(unittest.TestCase):
    def test_print_command_uses_portable_single_repo_inputs(self):
        result = subprocess.run(
            [
                str(repo_root() / "tools" / "main-harness" / "bin" / "run-dfcfc2"),
                "--print-command",
                "--limit",
                "1",
                "--output-dir",
                "runs/launcher-smoke",
            ],
            check=False,
            cwd=repo_root(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )

        self.assertEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)
        command_text = " ".join(payload["command"])
        self.assertIn("tools.analog_harness.grpo_to_pcs_admission_runner", command_text)
        self.assertIn("data/dfcfc2/l0-l6/portable-step300-pool100/batch_replay_manifest.json", command_text)
        self.assertIn("runs/launcher-smoke", command_text)
        self.assertNotIn("/references/", command_text)
        self.assertNotIn("references/pcs-harness", command_text)

    def test_portable_manifest_has_one_hundred_jobs_and_no_legacy_references(self):
        manifest = (
            repo_root()
            / "data"
            / "dfcfc2"
            / "l0-l6"
            / "portable-step300-pool100"
            / "batch_replay_manifest.json"
        )

        text = manifest.read_text(encoding="utf-8")
        payload = json.loads(text)

        self.assertEqual(len(payload["jobs"]), 100)
        self.assertNotIn("/references/", text)
        self.assertNotIn("references/pcs-harness", text)
        self.assertEqual(
            payload["config"],
            "data/dfcfc2/l0-l6/portable-step300-pool100/config/leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml",
        )
        self.assertEqual(
            payload["jobs"][0]["source_state"],
            "data/dfcfc2/l0-l6/portable-step300-pool100/source_states/grpo_leung_dfcfc2_0000.source_state.json",
        )


if __name__ == "__main__":
    unittest.main()
