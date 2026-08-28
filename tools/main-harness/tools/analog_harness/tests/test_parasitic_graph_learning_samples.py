from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.analog_harness.parasitic_graph_learning_samples import (
    build_graph_learning_samples,
    write_graph_learning_samples,
)


class ParasiticGraphLearningSamplesTest(unittest.TestCase):
    def test_builds_one_graph_learning_sample_per_stage3_design(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset = _load_unified_dataset(repo_root)

        graph_dataset = build_graph_learning_samples(dataset)

        self.assertEqual(graph_dataset["schema_version"], "parasitic_graph_learning_samples.v1")
        self.assertEqual(graph_dataset["counts"]["graphs"], 11)
        self.assertEqual(graph_dataset["counts"]["edges_all"], 1360)
        self.assertEqual(graph_dataset["counts"]["edges_positive"], 1196)
        self.assertEqual(graph_dataset["counts"]["zero_edges"], 164)
        self.assertEqual(graph_dataset["counts"]["raw_spice_available"], 0)

        by_design = {graph["design_id"]: graph for graph in graph_dataset["graphs"]}
        qu2017 = by_design["qu2017_azc_pin_3"]
        self.assertEqual(qu2017["graph_id"], "qu2017_azc_pin_3:cand_0001")
        self.assertEqual(qu2017["candidate_id"], "cand_0001")
        self.assertEqual(qu2017["num_nodes"], 21)
        self.assertEqual(qu2017["num_edges"], 124)
        self.assertEqual(len(qu2017["nodes"]), 21)
        self.assertEqual(len(qu2017["edge_index"]), 124)
        self.assertEqual(len(qu2017["edge_attr"]), 124)
        self.assertEqual(sorted(node["node_id"] for node in qu2017["nodes"]), list(range(21)))
        self.assertEqual(qu2017["targets"]["cap_count"], 124.0)
        self.assertAlmostEqual(qu2017["targets"]["total_cap_ff"], 162.41758, places=5)
        self.assertIn("output_node_cap_ff", qu2017["targets"])
        self.assertEqual(qu2017["metadata"]["closure_level"], "L6_post_layout_pvt")
        self.assertEqual(qu2017["metadata"]["performance_label"], "observation_only")
        self.assertTrue(qu2017["metadata"]["needs_raw_spice_verification"])
        self.assertTrue(qu2017["sizing"]["values"])

        first_edge = qu2017["edge_attr"][0]
        self.assertIn("capacitance_ff", first_edge)
        self.assertIn("is_zero", first_edge)
        self.assertIn("is_power_edge", first_edge)
        self.assertIn("cap_id", first_edge)
        self.assertEqual(len(qu2017["edge_index"][0]), 2)

    def test_writes_graph_json_jsonl_manifest_and_markdown(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset = _load_unified_dataset(repo_root)
        graph_dataset = build_graph_learning_samples(dataset)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_graph_learning_samples_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_graph_learning_samples(graph_dataset, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["jsonl"].is_file())
        self.assertTrue(outputs["manifest_csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertEqual(len(outputs["jsonl"].read_text(encoding="utf-8").splitlines()), 11)
        self.assertIn("alfio_raffc_pin_3", outputs["manifest_csv"].read_text(encoding="utf-8"))
        self.assertIn("graph-learning", outputs["markdown"].read_text(encoding="utf-8"))


def _load_unified_dataset(repo_root: Path) -> dict:
    return json.loads(
        (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "unified_dataset_20260816_v1"
            / "parasitic_modeling_dataset.json"
        ).read_text(encoding="utf-8")
    )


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
