from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.grpo_admission_audit import audit_grpo_admission


class GrpoAdmissionAuditTest(unittest.TestCase):
    def test_audit_counts_l0_invalid_and_pending_replayable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            replayable_manifest = {
                "schema_version": "analog_harness.sizing_candidate_manifest.v1",
                "candidates": [
                    {"candidate_id": "pending_candidate", "source_type": "grpo_export"},
                ],
            }
            (root / "replayable_sizing_manifest.yaml").write_text(
                json.dumps(replayable_manifest),
                encoding="utf-8",
            )
            (root / "physical_closure_failure_labels.jsonl").write_text(
                json.dumps(
                    {
                        "candidate_id": "bad_candidate",
                        "closure_level": "L0_invalid_sizing_for_pcs_config",
                        "failure_stage": "sizing_manifest_validation",
                        "failure_reason": "x above max",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            audit = audit_grpo_admission(root)

        self.assertEqual(audit["counts"]["l0_invalid"], 1)
        self.assertEqual(audit["counts"]["pending_replay"], 1)
        self.assertEqual(audit["counts"]["admitted_graph_samples"], 0)
        self.assertEqual(audit["records"][0]["candidate_id"], "bad_candidate")
        self.assertEqual(audit["records"][1]["candidate_id"], "pending_candidate")
        self.assertEqual(audit["records"][1]["admission_status"], "pending_replay")

    def test_audit_admits_l6_with_raw_pex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pex = root / "candidate.raw.spice"
            pex.write_text("C0 a b 1f\n", encoding="utf-8")
            run_dir = root / "replay_runs" / "good_candidate"
            run_dir.mkdir(parents=True)
            (root / "replayable_sizing_manifest.yaml").write_text(
                json.dumps(
                    {
                        "schema_version": "analog_harness.sizing_candidate_manifest.v1",
                        "candidates": [{"candidate_id": "good_candidate", "source_type": "grpo_export"}],
                    }
                ),
                encoding="utf-8",
            )
            (root / "physical_closure_failure_labels.jsonl").write_text("", encoding="utf-8")
            (run_dir / "summary.json").write_text(
                json.dumps(
                    {
                        "best_candidate": "cand_0001",
                        "best_closure_level": "L6_post_layout_pvt",
                        "best_magic_drc_count": 0,
                        "best_connectivity_lvs_match": True,
                        "best_raw_pex_spice": str(pex),
                        "best_raw_pex_sha256": "a" * 64,
                        "best_pex_cap_count": 1,
                        "best_pex_total_cap_ff": 1.0,
                        "m12_m": 227,
                        "source_run_dir": "runs/cand_0010",
                    }
                ),
                encoding="utf-8",
            )

            audit = audit_grpo_admission(root)

        self.assertEqual(audit["counts"]["admitted_graph_samples"], 1)
        record = audit["records"][0]
        self.assertEqual(record["admission_status"], "admitted_raw_pex_graph")
        self.assertEqual(record["closure_level"], "L6_post_layout_pvt")
        self.assertEqual(record["raw_pex_path"], str(pex))
        self.assertEqual(record["m12_m"], 227)
        self.assertEqual(record["source_run_dir"], "runs/cand_0010")

    def test_audit_preserves_replay_failure_category(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "replay_runs" / "failed_candidate"
            run_dir.mkdir(parents=True)
            (root / "replayable_sizing_manifest.yaml").write_text(
                json.dumps(
                    {
                        "schema_version": "analog_harness.sizing_candidate_manifest.v1",
                        "candidates": [{"candidate_id": "failed_candidate", "source_type": "grpo_export"}],
                    }
                ),
                encoding="utf-8",
            )
            (root / "physical_closure_failure_labels.jsonl").write_text("", encoding="utf-8")
            (run_dir / "summary.json").write_text(
                json.dumps(
                    {
                        "closure_level": "L2_pre_layout_pvt",
                        "drc_count": None,
                        "lvs_match": None,
                        "failure_category": "layout_magical_place_route_fail",
                        "failure_stage": "magical_place_route",
                        "m12_m": 257,
                        "source_run_dir": "runs/cand_0011",
                    }
                ),
                encoding="utf-8",
            )

            audit = audit_grpo_admission(root)

        record = audit["records"][0]
        self.assertEqual(record["admission_status"], "replay_failed_or_incomplete")
        self.assertEqual(record["failure_category"], "layout_magical_place_route_fail")
        self.assertEqual(record["replay_failure_stage"], "magical_place_route")
        self.assertEqual(record["m12_m"], 257)


if __name__ == "__main__":
    unittest.main()
