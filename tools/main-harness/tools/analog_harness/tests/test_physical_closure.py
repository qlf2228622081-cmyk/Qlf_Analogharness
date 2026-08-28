#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.analog_harness.physical_closure import classify_failure, environment_evidence, source_candidate_audit
from tools.analog_harness.layout_projection import build_magical_mos_projection


class PhysicalClosureEvidenceTest(unittest.TestCase):
    def test_failure_classifier_distinguishes_symmetry_and_pin_shape_crash(self) -> None:
        symmetry = classify_failure(
            "message: cell amp_xm14 and cell amp_xm13",
            {"metrics": {"failed_stage": "magical_place_route"}},
        )
        pin_shape = classify_failure(
            "addShape2Pin 15 0\nSegmentation fault",
            {"metrics": {"failed_stage": "magical_place_route"}},
        )

        self.assertEqual(symmetry, "invalid_symmetry_pair:amp_xm14:amp_xm13")
        self.assertEqual(pin_shape, "magical_addShape2Pin_segmentation_fault")

    def test_parameterized_layout_projection_is_mos_only_and_numeric(self) -> None:
        projected, report = build_magical_mos_projection(
            ".param WN=1.2 LN=0.5 MN=4\n"
            ".subckt amp vss vdd vin vout\n"
            "xm0 vout vin vss vss sky130_fd_pr__nfet_01v8 w='WN*2' l='LN' m='MN'\n"
            "C0 vout vin 5p\n"
            "I0 vdd vss 20u\n"
            ".ends amp\n",
            "amp",
        )

        self.assertNotIn(".param", projected)
        self.assertIn("l=0.5u w=2.4u multi=4 nf=1", projected)
        self.assertNotIn("C0", projected)
        self.assertNotIn("I0", projected)
        self.assertEqual(report["mos_device_count"], 1)
        self.assertEqual(report["dropped_passive_count"], 1)
        self.assertEqual(report["ignored_nonphysical_source_count"], 1)

    def test_layout_projection_accepts_count_unit_parameters(self) -> None:
        projected, _ = build_magical_mos_projection(
            ".param wn=0.9 ln=5 mn=363count\n"
            ".subckt amp vss vdd vin vout\n"
            "xm0 vout vin vdd vdd sky130_fd_pr__pfet_01v8 w='WN*1' l='LN' m='MN'\n"
            ".ends amp\n",
            "amp",
        )

        self.assertIn("l=5u w=0.9u multi=363 nf=1", projected)

    def test_source_audit_keeps_provenance_but_not_old_physical_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            state = Path(tmpdir) / "state.json"
            state.write_text(
                json.dumps(
                    {
                        "candidate_id": "cand_0006",
                        "design_id": "fan",
                        "top_cell": "fan",
                        "closure_level": "L2_pre_layout_pvt",
                        "verification_scope": "mos_only_projection",
                        "values": {"w": 1.0},
                        "assignments": {},
                        "optimizer_metadata": {"backend": "test"},
                        "evidence": [
                            {
                                "stage": "layout_verification",
                                "status": "fail",
                                "metrics": {"measurement_contract": "fan_v1"},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            audit = source_candidate_audit({"fan": state})

        record = audit["sources"][0]
        self.assertEqual(record["measurement_contracts"], ["fan_v1"])
        self.assertFalse(record["old_physical_evidence_copied"])
        self.assertNotIn("evidence", record)

    def test_environment_failure_is_owned_by_eda_runtime(self) -> None:
        def fake_run(name: str, command: list[str], **_: object) -> dict[str, object]:
            return {
                "name": name,
                "command": command,
                "returncode": 1 if name == "docker_smoke" else 0,
                "stdout": "",
                "stderr": "down" if name == "docker_smoke" else "",
            }

        with patch("tools.analog_harness.physical_closure.shutil.which", return_value="/bin/tool"), patch(
            "tools.analog_harness.physical_closure.Path.is_file", return_value=True
        ), patch(
            "tools.analog_harness.physical_closure.run_evidence",
            side_effect=fake_run,
        ):
            evidence = environment_evidence(Path("/repo"))

        self.assertFalse(evidence["eda_runtime_ready"])
        self.assertEqual(evidence["blocker_owner"], "eda_runtime")
        self.assertIn("docker_smoke", evidence["failed_checks"])


if __name__ == "__main__":
    unittest.main()
