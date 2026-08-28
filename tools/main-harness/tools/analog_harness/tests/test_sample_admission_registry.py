from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.sample_admission_registry import build_sample_admission_registry, write_sample_admission_registry


class SampleAdmissionRegistryTest(unittest.TestCase):
    def test_registry_joins_l0_l6_and_graph_rows_by_raw_pex_sha(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_sha = "a" * 64
            l0_path = root / "l0.jsonl"
            l0_path.write_text(
                json.dumps(
                    {
                        "sample_id": "l0_sample",
                        "candidate_id": "cand_0001",
                        "design_id": "smcnr",
                        "state_path": str(root / "run" / "cand_0001" / "state.json"),
                        "closure_level": "L0_ingest_contract_checked",
                        "l6_closure_level": "L6_post_layout_pvt",
                        "evidence": [
                            {
                                "stage": "ingest_contract_check",
                                "status": "pass",
                                "metrics": {
                                    "source_type": "controlled_sizing",
                                    "source_contract_class": "source_state_contract",
                                    "raw_pex_sha256": raw_sha,
                                    "raw_pex_path": str(root / "run" / "layout" / "x.raw.spice"),
                                    "state_sha256": "b" * 64,
                                    "source_state_sha256": "c" * 64,
                                    "performance_feasible": True,
                                },
                            }
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            graph_path = root / "graphs.jsonl"
            graph_path.write_text(
                json.dumps(
                    {
                        "graph_id": "smcnr:cand_0001",
                        "design_id": "smcnr",
                        "candidate_id": "cand_0001",
                        "num_nodes": 3,
                        "num_edges": 2,
                        "metadata": {
                            "raw_spice_sha256_reported": raw_sha,
                            "raw_spice_source_verified": True,
                            "source_family": "unit",
                        },
                        "targets": {"cap_count": 2.0, "total_cap_ff": 3.5},
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            registry = build_sample_admission_registry(
                l0_records_jsonl=l0_path,
                graphs_jsonl=graph_path,
            )

        self.assertEqual(registry["counts"]["records"], 1)
        self.assertEqual(registry["counts"]["graph_training_samples"], 1)
        record = registry["records"][0]
        self.assertEqual(record["sample_admission_status"], "graph_training_admitted")
        self.assertTrue(record["l0_pass"])
        self.assertTrue(record["l6_pass"])
        self.assertTrue(record["raw_pex_available"])
        self.assertTrue(record["in_graph_dataset"])
        self.assertEqual(record["graph_id"], "smcnr:cand_0001")
        self.assertEqual(record["source_type"], "controlled_sizing")
        self.assertEqual(record["cap_count"], 2.0)
        self.assertEqual(record["total_cap_ff"], 3.5)

    def test_registry_includes_grpo_default_invalid_and_diagnostic_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            default_admission = root / "default_admission.json"
            default_admission.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "candidate_id": "grpo_0000",
                                "admission_status": "l0_invalid_sizing",
                                "closure_level": "L0_invalid_sizing_for_pcs_config",
                                "failure_stage": "sizing_manifest_validation",
                                "failure_reason": "M above max",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            diagnostic = root / "diag.json"
            diagnostic.write_text(
                json.dumps(
                    {
                        "results": [
                            {
                                "candidate_id": "grpo_0000",
                                "closure_level": "L2_pre_layout_pvt",
                                "failure_category": "layout_magical_place_route_fail",
                                "layout_failed_stage": "magical_place_route",
                                "m12_m": 257,
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            registry = build_sample_admission_registry(
                default_grpo_admission_json=default_admission,
                grpo_diagnostic_json=diagnostic,
            )

        self.assertEqual(registry["counts"]["records"], 2)
        statuses = {record["sample_admission_status"] for record in registry["records"]}
        self.assertEqual(statuses, {"l0_invalid_sizing", "physical_replay_failed"})
        default = next(record for record in registry["records"] if record["source_context"] == "grpo_default_pcs_config")
        diagnostic_record = next(record for record in registry["records"] if record["source_context"] == "grpo_m12_max500_diagnostic")
        self.assertFalse(default["l0_pass"])
        self.assertFalse(default["l6_pass"])
        self.assertEqual(diagnostic_record["failure_stage"], "magical_place_route")
        self.assertEqual(diagnostic_record["m12_m"], 257)

    def test_writer_emits_jsonl_csv_summary_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = {
                "schema_version": "analog_harness.sample_admission_registry.v1",
                "counts": {"records": 1, "graph_training_samples": 0},
                "records": [
                    {
                        "registry_id": "r1",
                        "design_id": "smcnr",
                        "candidate_id": "cand_0001",
                        "sample_admission_status": "l6_not_in_graph_dataset",
                        "source_type": "historical",
                        "l0_pass": True,
                        "l6_pass": True,
                        "raw_pex_available": True,
                        "in_graph_dataset": False,
                    }
                ],
            }

            outputs = write_sample_admission_registry(registry, root / "out")

            self.assertTrue(Path(outputs["json"]).is_file())
            self.assertTrue(Path(outputs["jsonl"]).is_file())
            self.assertTrue(Path(outputs["csv"]).is_file())
            self.assertTrue(Path(outputs["markdown"]).is_file())


if __name__ == "__main__":
    unittest.main()
