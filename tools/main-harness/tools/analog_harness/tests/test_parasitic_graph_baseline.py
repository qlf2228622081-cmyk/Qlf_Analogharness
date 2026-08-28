from __future__ import annotations

import unittest
from pathlib import Path

from tools.analog_harness.parasitic_graph_baseline import (
    evaluate_graph_jsonl_baseline,
    load_graph_jsonl,
    write_graph_baseline_report,
)


class ParasiticGraphBaselineTest(unittest.TestCase):
    def test_loads_graphs_jsonl_and_evaluates_aggregate_feature_baseline(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs_jsonl = _graphs_jsonl(repo_root)

        graphs = load_graph_jsonl(graphs_jsonl)
        report = evaluate_graph_jsonl_baseline(graphs)

        self.assertEqual(len(graphs), 11)
        self.assertEqual(report["schema_version"], "parasitic_graph_baseline.v1")
        self.assertEqual(report["input_format"], "parasitic_graph_learning_samples.v1/jsonl")
        self.assertEqual(report["evaluation"]["protocol"], "leave_one_out_nearest_neighbor")
        self.assertEqual(report["evaluation"]["graph_count"], 11)
        self.assertEqual(
            set(report["targets"]),
            {"cap_count", "total_cap_ff", "output_node_cap_ff"},
        )
        self.assertIn("edge_node_aggregate_nearest", report["models"])
        model = report["models"]["edge_node_aggregate_nearest"]
        self.assertEqual(model["sample_count"], 11)
        self.assertEqual(len(model["predictions"]), 11)
        self.assertIn("edge_total_cap_ff", model["feature_names"])
        self.assertIn("node_incident_cap_max_ff", model["feature_names"])
        for target in report["targets"]:
            self.assertIn("mae", model["metrics"][target])
            self.assertGreaterEqual(model["metrics"][target]["mae"], 0.0)

    def test_writes_graph_baseline_json_csv_and_markdown(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))
        report = evaluate_graph_jsonl_baseline(graphs)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_graph_baseline_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_graph_baseline_report(report, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("edge_node_aggregate_nearest", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("total_cap_ff", outputs["csv"].read_text(encoding="utf-8"))


def _graphs_jsonl(repo_root: Path) -> Path:
    return (
        repo_root
        / "generated"
        / "analog_harness"
        / "parasitic_modeling"
        / "graph_learning_samples_20260816_v1"
        / "graphs.jsonl"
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
