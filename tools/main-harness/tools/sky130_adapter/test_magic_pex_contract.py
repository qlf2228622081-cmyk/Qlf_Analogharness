#!/usr/bin/env python3
from __future__ import annotations

import unittest
from pathlib import Path

try:
    from tools.sky130_adapter.magic_pex_contract import inspect_magic_pex_contract
except ModuleNotFoundError:  # Supports direct execution from this directory.
    from magic_pex_contract import inspect_magic_pex_contract


IMAGE = "local/pcs-magic:8.3.637-v1"
IMAGE_ID = "sha256:40e8dde111991567ad99d5389edb0f5f02b229fc40744a8d44c5461855f688fc"
MAGICRC_HASH = "65ce2bcbe761cf3dce9dee45b888f9de6dbbcfd8bf4e779ba799c555a4f38d89"
PDK_ROOT = Path("/fixtures/sky130-version")


class FakeRunner:
    def __init__(self, *, image_id: str = IMAGE_ID, version: str = "8.3.637", pdk_result: str | None = None, pdk_code: int = 0) -> None:
        self.image_id = image_id
        self.version = version
        self.pdk_result = pdk_result or f"{MAGICRC_HASH}  /pdk/sky130A/libs.tech/magic/sky130A.magicrc"
        self.pdk_code = pdk_code
        self.commands: list[list[str]] = []

    def __call__(self, command: list[str]) -> tuple[int, str]:
        self.commands.append(command)
        if command[:4] == ["docker", "image", "inspect", IMAGE]:
            return 0, self.image_id
        if command[-1:] == ["--version"]:
            return 0, self.version
        return self.pdk_code, self.pdk_result


class MagicPexContractTest(unittest.TestCase):
    def _inspect(self, runner: FakeRunner) -> dict[str, object]:
        return inspect_magic_pex_contract(
            image=IMAGE,
            expected_image_id=IMAGE_ID,
            pdk_root=PDK_ROOT,
            expected_magic_version="8.3.637",
            expected_magicrc_sha256=MAGICRC_HASH,
            runner=runner,
        )

    def test_accepts_verified_image_version_and_container_pdk(self) -> None:
        runner = FakeRunner()
        report = self._inspect(runner)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["checks"]["image_id"], "pass")
        self.assertEqual(report["checks"]["magic_version"], "pass")
        self.assertEqual(report["checks"]["container_magicrc"], "pass")
        pdk_command = runner.commands[-1]
        self.assertIn("/pdk/sky130A/libs.tech/magic/sky130A.magicrc", pdk_command[-1])
        self.assertIn("type=bind,src=/fixtures/sky130-version,dst=/pdk,readonly", pdk_command)

    def test_rejects_retagged_image(self) -> None:
        report = self._inspect(FakeRunner(image_id="sha256:wrong"))
        self.assertEqual(report["status"], "fail")
        self.assertIn("image_id", report["failures"])

    def test_rejects_non_637_magic(self) -> None:
        report = self._inspect(FakeRunner(version="8.3.483"))
        self.assertEqual(report["status"], "fail")
        self.assertIn("magic_version", report["failures"])

    def test_rejects_missing_container_pdk_path(self) -> None:
        report = self._inspect(FakeRunner(pdk_result="missing magicrc", pdk_code=1))
        self.assertEqual(report["status"], "fail")
        self.assertIn("container_magicrc", report["failures"])

    def test_rejects_wrong_container_magicrc_hash(self) -> None:
        report = self._inspect(FakeRunner(pdk_result="deadbeef  /pdk/sky130A/libs.tech/magic/sky130A.magicrc"))
        self.assertEqual(report["status"], "fail")
        self.assertIn("magicrc_sha256", report["failures"])


if __name__ == "__main__":
    unittest.main()
