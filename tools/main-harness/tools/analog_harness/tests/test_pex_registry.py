from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path


class StablePexRegistryTest(unittest.TestCase):
    def _candidate(
        self,
        root: Path,
        *,
        scope: str = "mos_only_projection",
        drc_count: int = 0,
        lvs_match: str = "yes",
        pex_caps: int = 3,
        raw_pex: bool = True,
    ) -> Path:
        candidate = root / "amp" / "cand_0001"
        case = candidate / "case"
        layout = candidate / "layout"
        case.mkdir(parents=True)
        layout.mkdir()
        (case / "amp_cand_0001.sp").write_text(".subckt amp vdd vss\n.ends amp\n", encoding="utf-8")
        (layout / "summary.md").write_text(
            "| Field | Value |\n"
            "| --- | --- |\n"
            f"| DRC_COUNT | {drc_count} |\n"
            f"| CONNECTIVITY_LVS_MATCH | {lvs_match} |\n"
            f"| PEX_CAPS | {pex_caps} |\n"
            "| PEX_TOTAL_CAP_FF | 12.5 fF |\n",
            encoding="utf-8",
        )
        if raw_pex:
            (layout / "amp_extracted.raw.spice").write_text("C0 vout vss 1f\n", encoding="utf-8")
        (candidate / "state.json").write_text(
            json.dumps(
                {
                    "candidate_id": "cand_0001",
                    "design_id": "amp",
                    "closure_level": "L6_post_layout_pvt",
                    "verification_scope": scope,
                    "values": {"width": 1.2},
                }
            ),
            encoding="utf-8",
        )
        return candidate

    def test_registry_accepts_candidate_with_complete_mos_only_pex_evidence(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            self._candidate(root)
            registry = build_stable_pex_registry([root], "sky130_current_pipeline_v1", root)

        self.assertEqual(registry["counts"], {"accepted": 1, "rejected": 0, "scanned": 1})
        record = registry["accepted"][0]
        self.assertEqual(record["design_id"], "amp")
        self.assertEqual(record["pex_caps"], 3)
        self.assertEqual(record["pex_total_cap_ff"], 12.5)
        self.assertEqual(record["baseline_family"], "sky130_current_pipeline_v1")
        self.assertEqual(record["raw_pex_path"], "amp/cand_0001/layout/amp_extracted.raw.spice")
        self.assertIn("source_netlist_sha256", record)
        self.assertIn("raw_pex_sha256", record)

    def test_registry_rejects_candidate_without_raw_pex(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            self._candidate(root, raw_pex=False)
            registry = build_stable_pex_registry([root], "sky130_current_pipeline_v1", root)

        self.assertEqual(registry["counts"], {"accepted": 0, "rejected": 1, "scanned": 1})
        self.assertEqual(registry["rejected"][0]["reasons"], ["missing_raw_pex"])

    def test_registry_distinguishes_unrun_physical_gates_from_failed_gates(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            candidate = self._candidate(root, raw_pex=False)
            (candidate / "layout" / "summary.md").write_text(
                "| Field | Value |\n"
                "| --- | --- |\n"
                "| STATUS | FAIL |\n"
                "| FAILED_STAGE | magical_place_route |\n",
                encoding="utf-8",
            )
            registry = build_stable_pex_registry(
                [candidate], "sky130_current_pipeline_v1", root
            )

        self.assertEqual(
            registry["rejected"][0]["reasons"],
            [
                "missing_drc_result",
                "missing_connectivity_lvs_result",
                "missing_pex_caps",
                "missing_raw_pex",
            ],
        )

    def test_registry_recovers_completed_stage_evidence_from_dedicated_reports(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            candidate = self._candidate(root)
            layout = candidate / "layout"
            (layout / "summary.md").write_text(
                "| Field | Value |\n"
                "| --- | --- |\n"
                "| STATUS | FAIL |\n"
                "| FAILED_STAGE | connectivity_lvs |\n",
                encoding="utf-8",
            )
            (layout / "magic_drc.log").write_text(
                "Total DRC errors found: 0\n", encoding="utf-8"
            )
            (layout / "lvs_result_summary.md").write_text(
                "- LVS status: **FAIL**\n- Circuits match uniquely: no\n",
                encoding="utf-8",
            )
            (layout / "pex_summary.md").write_text(
                "- Parasitic capacitor count: 126\n"
                "- Total listed capacitance: 128.985 fF\n",
                encoding="utf-8",
            )
            registry = build_stable_pex_registry(
                [candidate], "sky130_current_pipeline_v1", root
            )

        record = registry["rejected"][0]
        self.assertEqual(record["reasons"], ["connectivity_lvs_not_matched"])
        self.assertEqual(record["pex_caps"], 126)
        self.assertEqual(record["pex_total_cap_ff"], 128.985)

    def test_registry_prefers_mos_only_source_netlist_when_candidate_keeps_both(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            candidate = self._candidate(root)
            (candidate / "case" / "amp_cand_0001.layout_mos_only.sp").write_text(
                ".subckt amp vdd vss\n.ends amp\n",
                encoding="utf-8",
            )
            registry = build_stable_pex_registry([root], "sky130_current_pipeline_v1", root)

        self.assertEqual(registry["counts"], {"accepted": 1, "rejected": 0, "scanned": 1})
        self.assertEqual(
            registry["accepted"][0]["source_netlist_path"],
            "amp/cand_0001/case/amp_cand_0001.layout_mos_only.sp",
        )

    def test_registry_rejects_non_mos_scope_and_failed_physical_gates(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            candidate = self._candidate(
                root,
                scope="full_passive",
                drc_count=2,
                lvs_match="no",
                pex_caps=0,
            )
            registry = build_stable_pex_registry([candidate], "sky130_current_pipeline_v1", root)

        self.assertEqual(registry["counts"], {"accepted": 0, "rejected": 1, "scanned": 1})
        self.assertEqual(
            registry["rejected"][0]["reasons"],
            ["non_mos_only_scope", "drc_not_zero", "connectivity_lvs_not_matched", "missing_pex_caps"],
        )

    def test_registry_requires_explicit_baseline_family(self) -> None:
        from tools.analog_harness.pex_registry import build_stable_pex_registry

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            self._candidate(root)
            with self.assertRaisesRegex(ValueError, "baseline_family"):
                build_stable_pex_registry([root], "", root)

    def test_cli_writes_manifest(self) -> None:
        from tools.analog_harness.pex_registry import main

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            self._candidate(root)
            output = root / "registry" / "manifest.json"
            result = main(
                [
                    "--root",
                    str(root),
                    "--baseline-family",
                    "sky130_current_pipeline_v1",
                    "--output",
                    str(output),
                    "--repo-root",
                    str(root),
                ]
            )
            manifest = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(result, 0)
        self.assertEqual(manifest["counts"], {"accepted": 1, "rejected": 0, "scanned": 1})


if __name__ == "__main__":
    unittest.main()
