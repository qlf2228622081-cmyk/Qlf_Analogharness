from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.sky130_adapter.pcs_physical_acceptance import inspect_physical_acceptance


class PcsPhysicalAcceptanceTest(unittest.TestCase):
    def _layout(self, root: Path, *, drc: int = 0, lvs: str = "yes", pex: bytes = b"C0 out 0 1f\n") -> Path:
        layout = root / "layout"
        layout.mkdir()
        (layout / "summary.md").write_text(
            "| Field | Value |\n"
            "| --- | --- |\n"
            f"| DRC_COUNT | {drc} |\n"
            f"| CONNECTIVITY_LVS_MATCH | {lvs} |\n"
            "| PEX_CAPS | 1 |\n",
            encoding="utf-8",
        )
        (layout / "amp_extracted.raw.spice").write_bytes(pex)
        (layout / "magic_pex_runtime_contract.json").write_text(
            json.dumps(
                {
                    "status": "pass",
                    "profile": "pcs_pex_8_3_637",
                    "actual_magic_version": "8.3.637",
                    "actual_image_id": "sha256:image",
                    "expected_image_id": "sha256:image",
                    "actual_magicrc_sha256": "sha256:magicrc",
                    "expected_magicrc_sha256": "sha256:magicrc",
                    "checks": {
                        "image_id": "pass",
                        "magic_version": "pass",
                        "container_magicrc": "pass",
                        "magicrc_sha256": "pass",
                    },
                }
            ),
            encoding="utf-8",
        )
        return layout

    def test_accepts_complete_evidence_and_records_hash_as_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            layout = self._layout(Path(tmpdir))
            report = inspect_physical_acceptance(layout)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["raw_pex_hash_role"], "provenance")
        self.assertEqual(report["magic_version"], "8.3.637")
        self.assertEqual(len(report["raw_pex_sha256"]), 64)

    def test_matching_expected_hash_is_a_deterministic_reextract_gate(self) -> None:
        content = b"C0 out 0 1f\n"
        expected = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as tmpdir:
            layout = self._layout(Path(tmpdir), pex=content)
            report = inspect_physical_acceptance(layout, expected_raw_pex_sha256=expected)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["raw_pex_hash_role"], "deterministic_reextract_gate")

    def test_rejects_hash_mismatch_only_when_expected_hash_is_supplied(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            layout = self._layout(Path(tmpdir))
            report = inspect_physical_acceptance(layout, expected_raw_pex_sha256="0" * 64)

        self.assertEqual(report["status"], "fail")
        self.assertIn("raw_pex_sha256_mismatch", report["failures"])

    def test_rejects_failed_gates_and_empty_pex(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            layout = self._layout(Path(tmpdir), drc=2, lvs="no", pex=b"")
            report = inspect_physical_acceptance(layout)

        self.assertEqual(report["status"], "fail")
        self.assertEqual(
            report["failures"],
            ["drc_not_zero", "connectivity_lvs_not_matched", "raw_pex_empty"],
        )

    def test_rejects_runtime_report_with_actual_expected_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            layout = self._layout(Path(tmpdir))
            contract_path = layout / "magic_pex_runtime_contract.json"
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
            contract["actual_image_id"] = "sha256:retagged"
            contract_path.write_text(json.dumps(contract), encoding="utf-8")
            report = inspect_physical_acceptance(layout)

        self.assertEqual(report["status"], "fail")
        self.assertIn("magic_pex_runtime_contract_not_matched", report["failures"])


if __name__ == "__main__":
    unittest.main()
