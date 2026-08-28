from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.sizing_candidate_manifest import (
    SizingManifestError,
    load_and_validate_manifest,
    prepare_sizing_candidate_replay,
)


class SizingCandidateManifestTest(unittest.TestCase):
    def test_validates_candidates_and_exports_source_states_and_batch_manifest(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        config_path = repo_root / "tools" / "analog_harness" / "configs" / "smcnr_se_2st_amp.yaml"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            manifest_path = tmp_path / "sizing_manifest.yaml"
            output_dir = tmp_path / "prepared"
            manifest = {
                "schema_version": "analog_harness.sizing_candidate_manifest.v1",
                "design_id": "smcnr_se_2st_amp",
                "family_id": "smcnr_se_2st_amp",
                "config": str(config_path),
                "expected_flow": {
                    "run_layout": True,
                    "run_drc": True,
                    "run_lvs": True,
                    "run_pex": True,
                    "run_post_sim": False,
                },
                "candidates": [
                    {
                        "candidate_id": "smcnr_variant_0001",
                        "source_type": "controlled_sizing",
                        "parent_candidate_id": "cand_0001",
                        "sizing": {
                            "values": {
                                "diff_pair_w": 7.52,
                                "diff_pair_l": 8.24,
                                "diff_pair_multi": 1,
                                "diff_pair_nf": 1,
                            },
                            "units": {
                                "diff_pair_w": "u",
                                "diff_pair_l": "u",
                                "diff_pair_multi": "count",
                                "diff_pair_nf": "count",
                            },
                            "action_names": [
                                "diff_pair_w",
                                "diff_pair_l",
                                "diff_pair_multi",
                                "diff_pair_nf",
                            ],
                            "action_vector": [7.52, 8.24, 1, 1],
                        },
                        "provenance": {"generator": "unit_test"},
                    },
                    {
                        "candidate_id": "smcnr_variant_0002",
                        "source_type": "controlled_sizing",
                        "parent_candidate_id": "cand_0001",
                        "sizing": {
                            "values": {"load_nmos_w": 1.6, "load_nmos_l": 10.0},
                            "units": {"load_nmos_w": "u", "load_nmos_l": "u"},
                            "action_names": ["load_nmos_w", "load_nmos_l"],
                            "action_vector": [1.6, 10.0],
                        },
                        "provenance": {"generator": "unit_test"},
                    },
                ],
            }
            manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")

            prepared = prepare_sizing_candidate_replay(manifest_path, output_dir=output_dir)

            self.assertEqual(prepared["status"], "pass")
            self.assertEqual(prepared["counts"]["candidates"], 2)
            self.assertEqual(prepared["counts"]["source_states"], 2)
            self.assertTrue((output_dir / "source_states" / "smcnr_variant_0001.source_state.json").is_file())
            batch = json.loads((output_dir / "batch_replay_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(batch["schema_version"], "analog_harness.batch_replay_manifest.v1")
            self.assertEqual(len(batch["jobs"]), 2)
            self.assertEqual(batch["jobs"][0]["command"][0:3], ["python3", "-m", "tools.analog_harness.cli"])
            self.assertIn("promote-source-candidate", batch["jobs"][0]["command"])
            self.assertIn("--skip-sim", batch["jobs"][0]["command"])
            state = json.loads(
                (output_dir / "source_states" / "smcnr_variant_0001.source_state.json").read_text(encoding="utf-8")
            )
            self.assertEqual(state["schema_version"], "analog_harness.sizing_source_state.v1")
            self.assertEqual(state["candidate_id"], "smcnr_variant_0001")
            self.assertEqual(state["design_id"], "smcnr_se_2st_amp")
            self.assertEqual(state["top_cell"], "SMCNR_SE_2st_AMP")
            self.assertEqual(state["closure_level"], "L0_ingest_contract_checked")
            self.assertEqual(state["values"]["diff_pair_w"], 7.52)
            self.assertIn("second_stage_pmos_w", state["values"])
            self.assertEqual(state["optimizer_metadata"]["source_type"], "controlled_sizing")
            self.assertEqual(state["optimizer_metadata"]["provided_sizing_count"], 4)
            self.assertGreater(state["optimizer_metadata"]["complete_sizing_count"], 4)
            ingest_evidence = state["evidence"][0]
            self.assertEqual(ingest_evidence["stage"], "ingest_contract_check")
            self.assertEqual(ingest_evidence["status"], "pass")
            self.assertEqual(ingest_evidence["metrics"]["closure_level"], "L0_ingest_contract_checked")
            self.assertEqual(ingest_evidence["metrics"]["source_type"], "controlled_sizing")
            self.assertEqual(ingest_evidence["metrics"]["target_design_id"], "smcnr_se_2st_amp")
            self.assertEqual(ingest_evidence["metrics"]["provided_sizing_count"], 4)
            self.assertIn("config_sha256", ingest_evidence["metrics"])

    def test_rejects_unknown_sizing_variable(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        config_path = repo_root / "tools" / "analog_harness" / "configs" / "smcnr_se_2st_amp.yaml"
        manifest = {
            "schema_version": "analog_harness.sizing_candidate_manifest.v1",
            "design_id": "smcnr_se_2st_amp",
            "family_id": "smcnr_se_2st_amp",
            "config": str(config_path),
            "candidates": [
                {
                    "candidate_id": "bad",
                    "source_type": "controlled_sizing",
                    "sizing": {
                        "values": {"not_a_real_variable": 1.0},
                        "units": {"not_a_real_variable": "u"},
                    },
                }
            ],
        }

        with self.assertRaisesRegex(SizingManifestError, "unknown sizing variable"):
            load_and_validate_manifest(manifest, repo_root=repo_root)

    def test_rejects_missing_units_for_numeric_sizing(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        config_path = repo_root / "tools" / "analog_harness" / "configs" / "smcnr_se_2st_amp.yaml"
        manifest = {
            "schema_version": "analog_harness.sizing_candidate_manifest.v1",
            "design_id": "smcnr_se_2st_amp",
            "family_id": "smcnr_se_2st_amp",
            "config": str(config_path),
            "candidates": [
                {
                    "candidate_id": "bad",
                    "source_type": "controlled_sizing",
                    "sizing": {"values": {"diff_pair_w": 7.52}, "units": {}},
                }
            ],
        }

        with self.assertRaisesRegex(SizingManifestError, "missing unit"):
            load_and_validate_manifest(manifest, repo_root=repo_root)


if __name__ == "__main__":
    unittest.main()
