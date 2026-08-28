import unittest
from pathlib import Path

from tools.common.iot_workspace.paths import repo_root


EXPECTED_MAGIC_VERSION = "8.3.637"
EXPECTED_PEX_IMAGE_ID = "sha256:09c1c5f465142e1d0de0c3488bc650bd334c29feb9ab828093121a549ad2b8b8"
LEGACY_MAGIC_VERSION = "8.3.411"
LEGACY_PEX_IMAGE_ID = "sha256:bdb139d7df8672eca411bc7a109917d4435b839f67c80d9a393d5848370d8814"


class EdaVersionContractTests(unittest.TestCase):
    def test_no_legacy_magic_or_pex_image_defaults_remain_in_current_contract(self):
        root = repo_root()
        searched_roots = [
            root / "config",
            root / "data" / "dfcfc2" / "l0-l6",
            root / "tools" / "runtime",
            root / "tools" / "main-harness" / "tools" / "analog_harness",
            root / "tools" / "main-harness" / "tools" / "sky130_adapter",
            root / "tools" / "main-harness" / "docs" / "environment",
        ]
        suffixes = {".py", ".sh", ".yaml", ".yml", ".md", ".json", ".example"}

        offenders: list[str] = []
        for base in searched_roots:
            for path in base.rglob("*"):
                if not path.is_file() or path.suffix not in suffixes:
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                if LEGACY_MAGIC_VERSION in text or LEGACY_PEX_IMAGE_ID in text:
                    offenders.append(str(path.relative_to(root)))

        self.assertEqual(offenders, [])

    def test_runtime_defaults_match_project_successful_dfcfc2_run(self):
        root = repo_root()
        env_example = (root / "config" / "magical_sky130.env.example").read_text(encoding="utf-8")
        magic_wrapper = (root / "tools" / "runtime" / "bin" / "magic_pex_8_3_637").read_text(encoding="utf-8")
        run_preflight = (
            root / "data" / "dfcfc2" / "l0-l6" / "v12-step300-pool100-admission" / "environment_preflight.json"
        ).read_text(encoding="utf-8")

        for text in (env_example, magic_wrapper, run_preflight):
            self.assertIn(EXPECTED_MAGIC_VERSION, text)
            self.assertIn(EXPECTED_PEX_IMAGE_ID, text)


if __name__ == "__main__":
    unittest.main()
