from __future__ import annotations

import unittest
from pathlib import Path

from tools.analog_harness.parasitic_graph_baseline import load_graph_jsonl
from tools.analog_harness.parasitic_graph_training_baseline import (
    build_feature_matrix,
    evaluate_graph_training_baselines,
    filter_graphs_by_admission_registry,
    write_graph_training_baseline_outputs,
)


class ParasiticGraphTrainingBaselineTest(unittest.TestCase):
    def test_builds_feature_matrix_and_evaluates_three_training_baselines(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))

        matrix = build_feature_matrix(graphs)
        report = evaluate_graph_training_baselines(matrix)

        self.assertEqual(matrix["schema_version"], "parasitic_graph_training_matrix.v1")
        self.assertEqual(matrix["feature_profile"], "no_total_cap_leakage")
        self.assertEqual(matrix["sample_count"], 11)
        self.assertGreaterEqual(len(matrix["feature_names"]), 12)
        self.assertNotIn("edge_total_cap_ff", matrix["feature_names"])
        self.assertEqual(len(matrix["rows"]), 11)
        self.assertEqual(len(matrix["rows"][0]["features"]), len(matrix["feature_names"]))
        self.assertEqual(
            set(matrix["target_names"]),
            {"cap_count", "total_cap_ff", "output_node_cap_ff"},
        )

        self.assertEqual(report["schema_version"], "parasitic_graph_training_baseline.v1")
        self.assertEqual(report["matrix_schema"], "parasitic_graph_training_matrix.v1")
        self.assertEqual(report["feature_profile"], "no_total_cap_leakage")
        self.assertTrue(any("11 graph samples" in warning for warning in report["warnings"]))
        self.assertEqual(
            set(report["models"]),
            {"mean_baseline", "nearest_neighbor", "ridge_regression"},
        )
        for model in report["models"].values():
            self.assertEqual(model["sample_count"], 11)
            self.assertEqual(len(model["predictions"]), 11)
            for target in matrix["target_names"]:
                self.assertIn("mae", model["metrics"][target])
                self.assertGreaterEqual(model["metrics"][target]["mae"], 0.0)

    def test_no_total_cap_leakage_profile_removes_direct_cap_sum_features(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))

        matrix = build_feature_matrix(graphs, feature_profile="no_total_cap_leakage")
        report = evaluate_graph_training_baselines(matrix)

        self.assertEqual(matrix["feature_profile"], "no_total_cap_leakage")
        self.assertEqual(report["feature_profile"], "no_total_cap_leakage")
        self.assertFalse(any("is included" in warning for warning in report["warnings"]))
        self.assertTrue(any("excluded" in warning for warning in report["warnings"]))
        self.assertNotIn("edge_total_cap_ff", matrix["feature_names"])
        self.assertNotIn("node_incident_cap_mean_ff", matrix["feature_names"])
        self.assertNotIn("node_incident_cap_max_ff", matrix["feature_names"])
        self.assertIn("num_edges", matrix["feature_names"])
        self.assertIn("edge_positive_count", matrix["feature_names"])
        self.assertEqual(len(matrix["rows"][0]["features"]), len(matrix["feature_names"]))

    def test_leaky_smoke_profile_keeps_direct_cap_sum_features(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))

        matrix = build_feature_matrix(graphs, feature_profile="leaky_smoke_test")
        report = evaluate_graph_training_baselines(matrix)

        self.assertEqual(matrix["feature_profile"], "leaky_smoke_test")
        self.assertEqual(report["feature_profile"], "leaky_smoke_test")
        self.assertIn("edge_total_cap_ff", matrix["feature_names"])
        self.assertTrue(any("leaks" in warning for warning in report["warnings"]))

    def test_structure_only_profile_removes_all_capacitance_value_features(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))

        matrix = build_feature_matrix(graphs, feature_profile="structure_only")
        report = evaluate_graph_training_baselines(matrix)

        self.assertEqual(matrix["feature_profile"], "structure_only")
        self.assertEqual(report["feature_profile"], "structure_only")
        self.assertFalse(any("cap" in feature_name for feature_name in matrix["feature_names"]))
        self.assertIn("num_nodes", matrix["feature_names"])
        self.assertIn("num_edges", matrix["feature_names"])
        self.assertIn("node_degree_mean", matrix["feature_names"])
        self.assertIn("node_degree_max", matrix["feature_names"])
        self.assertIn("power_node_count", matrix["feature_names"])
        self.assertIn("output_like_node_count", matrix["feature_names"])
        self.assertTrue(any("topology" in warning for warning in report["warnings"]))

    def test_writes_training_matrix_predictions_metrics_and_report(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))
        matrix = build_feature_matrix(graphs)
        report = evaluate_graph_training_baselines(matrix)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_graph_training_baseline_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_graph_training_baseline_outputs(matrix, report, output_dir)

        self.assertTrue(outputs["train_matrix_csv"].is_file())
        self.assertTrue(outputs["predictions_csv"].is_file())
        self.assertTrue(outputs["metrics_json"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("ridge_regression", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertNotIn("edge_total_cap_ff", outputs["train_matrix_csv"].read_text(encoding="utf-8"))
        self.assertIn("nearest_neighbor", outputs["predictions_csv"].read_text(encoding="utf-8"))

    def test_filters_default_training_graphs_by_admission_registry(self) -> None:
        graphs = [
            {
                "graph_id": "good_graph",
                "design_id": "smcnr",
                "metadata": {},
                "edge_attr": [],
                "nodes": [],
                "num_nodes": 0,
                "num_edges": 0,
                "targets": {},
            },
            {
                "graph_id": "graph_only_warning",
                "design_id": "tan",
                "metadata": {},
                "edge_attr": [],
                "nodes": [],
                "num_nodes": 0,
                "num_edges": 0,
                "targets": {},
            },
        ]
        registry = {
            "records": [
                {
                    "graph_id": "good_graph",
                    "sample_admission_status": "graph_training_admitted",
                },
                {
                    "graph_id": "graph_only_warning",
                    "sample_admission_status": "graph_without_l0_match",
                },
            ]
        }

        filtered, summary = filter_graphs_by_admission_registry(graphs, registry)

        self.assertEqual([graph["graph_id"] for graph in filtered], ["good_graph"])
        self.assertEqual(summary["input_graphs"], 2)
        self.assertEqual(summary["kept_graphs"], 1)
        self.assertEqual(summary["excluded_graphs"], 1)
        self.assertEqual(summary["status_counts"], {"graph_training_admitted": 1, "graph_without_l0_match": 1})
        self.assertEqual(summary["excluded_status_counts"], {"graph_without_l0_match": 1})

    def test_feature_matrix_records_admission_filter_summary(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        graphs = load_graph_jsonl(_graphs_jsonl(repo_root))
        registry = {
            "records": [
                {"graph_id": graph["graph_id"], "sample_admission_status": "graph_training_admitted"}
                for graph in graphs[:-1]
            ]
            + [{"graph_id": graphs[-1]["graph_id"], "sample_admission_status": "graph_without_l0_match"}]
        }
        filtered, admission_filter = filter_graphs_by_admission_registry(graphs, registry)

        matrix = build_feature_matrix(filtered, admission_filter=admission_filter)
        report = evaluate_graph_training_baselines(matrix)

        self.assertEqual(matrix["sample_count"], len(graphs) - 1)
        self.assertEqual(matrix["admission_filter"]["excluded_graphs"], 1)
        self.assertEqual(matrix["admission_filter"]["included_statuses"], ["graph_training_admitted"])
        self.assertTrue(any(f"{len(graphs) - 1} graph samples" in warning for warning in report["warnings"]))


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
