from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.stage3_raw_spice_graph_audit import (
    audit_stage3_raw_spice_graphs,
    write_stage3_raw_spice_graph_audit,
)


class Stage3RawSpiceGraphAuditTest(unittest.TestCase):
    def test_reports_all_current_stage3_raw_spice_files_as_missing(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graph_dataset_path = (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "stage3_raw_pex_graph_20260816_v1"
            / "stage3_raw_pex_graph.json"
        )
        graph_dataset = json.loads(graph_dataset_path.read_text(encoding="utf-8"))

        audit = audit_stage3_raw_spice_graphs(graph_dataset, repo_root=repo_root)

        self.assertEqual(audit["schema_version"], "stage3_raw_spice_graph_audit.v1")
        self.assertEqual(audit["audit_status"], "blocked_missing_raw_spice")
        self.assertEqual(audit["counts"]["designs_expected"], 11)
        self.assertEqual(audit["counts"]["raw_spice_available"], 0)
        self.assertEqual(audit["counts"]["raw_spice_missing"], 11)
        self.assertEqual(audit["counts"]["graph_matches"], 0)
        self.assertEqual(len(audit["missing_raw_spice"]), 11)
        self.assertEqual(audit["design_audits"][0]["status"], "missing_raw_spice")

    def test_compares_available_raw_spice_edges_against_markdown_graph_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "toy_extracted.raw.spice"
            raw_path.write_text(
                "\n".join(
                    [
                        "* tiny magic extraction",
                        "C0 out gnda 1.25f",
                        "C1 out net1 2.0f",
                        "C2 net1 gnda 0",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            graph_dataset = {
                "schema_version": "stage3_raw_pex_graph.v1",
                "graph_summaries": [
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "raw_spice_path_reported": "toy_extracted.raw.spice",
                        "raw_spice_sha256_reported": "will_be_replaced",
                        "edge_count_all": 3,
                        "edge_count_positive": 2,
                        "edge_count_zero": 1,
                        "total_cap_ff": 3.25,
                    }
                ],
                "edges": [
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C0",
                        "node_1": "out",
                        "node_2": "gnda",
                        "capacitance_ff": 1.25,
                    },
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C1",
                        "node_1": "out",
                        "node_2": "net1",
                        "capacitance_ff": 2.0,
                    },
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C2",
                        "node_1": "net1",
                        "node_2": "gnda",
                        "capacitance_ff": 0.0,
                    },
                ],
            }
            graph_dataset["graph_summaries"][0]["raw_spice_sha256_reported"] = _sha256(raw_path)

            audit = audit_stage3_raw_spice_graphs(graph_dataset, repo_root=tmp_path)

            self.assertEqual(audit["audit_status"], "raw_spice_graph_match")
            self.assertEqual(audit["counts"]["raw_spice_available"], 1)
            self.assertEqual(audit["counts"]["graph_matches"], 1)
            self.assertEqual(audit["design_audits"][0]["status"], "match")
            self.assertEqual(audit["design_audits"][0]["raw_summary"]["edge_count_all"], 3)
            self.assertAlmostEqual(audit["design_audits"][0]["raw_summary"]["total_cap_ff"], 3.25)

    def test_treats_reordered_magic_capacitor_ids_as_graph_equivalent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "toy_extracted.raw.spice"
            raw_path.write_text(
                "\n".join(
                    [
                        "* capacitor ids are Magic output-order labels, not graph identity",
                        "C0 out gnda 1.25f",
                        "C1 out net1 2.0f",
                        "C2 net1 gnda 0",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            graph_dataset = {
                "schema_version": "stage3_raw_pex_graph.v1",
                "graph_summaries": [
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "raw_spice_path_reported": "toy_extracted.raw.spice",
                        "raw_spice_sha256_reported": _sha256(raw_path),
                        "edge_count_all": 3,
                        "edge_count_positive": 2,
                        "edge_count_zero": 1,
                        "total_cap_ff": 3.25,
                    }
                ],
                "edges": [
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C0",
                        "node_1": "out",
                        "node_2": "net1",
                        "capacitance_ff": 2.0,
                    },
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C1",
                        "node_1": "gnda",
                        "node_2": "out",
                        "capacitance_ff": 1.25,
                    },
                    {
                        "design_id": "toy_amp",
                        "candidate_id": "cand_0001",
                        "cap_id": "C2",
                        "node_1": "net1",
                        "node_2": "gnda",
                        "capacitance_ff": 0.0,
                    },
                ],
            }

            audit = audit_stage3_raw_spice_graphs(graph_dataset, repo_root=tmp_path)

            self.assertEqual(audit["audit_status"], "raw_spice_graph_match")
            self.assertEqual(audit["counts"]["graph_matches"], 1)
            design_audit = audit["design_audits"][0]
            self.assertEqual(design_audit["status"], "match")
            self.assertFalse(design_audit["edge_comparison"]["strict_cap_id_equivalent"])
            self.assertTrue(design_audit["edge_comparison"]["graph_equivalent"])

    def test_writes_audit_json_csv_manifests_and_markdown(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graph_dataset_path = (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "stage3_raw_pex_graph_20260816_v1"
            / "stage3_raw_pex_graph.json"
        )
        graph_dataset = json.loads(graph_dataset_path.read_text(encoding="utf-8"))
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_raw_spice_graph_audit_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        audit = audit_stage3_raw_spice_graphs(graph_dataset, repo_root=repo_root)
        outputs = write_stage3_raw_spice_graph_audit(audit, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["missing_manifest"].is_file())
        self.assertTrue(outputs["sha256_manifest"].is_file())
        self.assertTrue(outputs["edge_equivalence"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("blocked_missing_raw_spice", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("alfio_raffc_pin_3", outputs["missing_manifest"].read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _remove_tree(path: Path) -> None:
    if not path.exists():
        return
    for child in sorted(path.glob("**/*"), reverse=True):
        if child.is_file() or child.is_symlink():
            child.unlink()
        elif child.is_dir():
            child.rmdir()
    path.rmdir()


if __name__ == "__main__":
    unittest.main()
