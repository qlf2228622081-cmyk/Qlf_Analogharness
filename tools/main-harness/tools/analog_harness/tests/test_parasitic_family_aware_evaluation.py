from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.analog_harness.parasitic_family_aware_evaluation import (
    build_family_aware_splits,
    evaluate_family_aware_baselines,
    write_family_aware_outputs,
)
from tools.analog_harness.parasitic_graph_baseline import load_graph_jsonl
from tools.analog_harness.parasitic_graph_training_baseline import build_feature_matrix


class ParasiticFamilyAwareEvaluationTest(unittest.TestCase):
    def test_builds_within_smcnr_and_leave_family_out_splits(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        matrix = build_feature_matrix(
            load_graph_jsonl(_graphs_jsonl(repo_root)),
            feature_profile="no_total_cap_leakage",
        )

        split_plan = build_family_aware_splits(matrix, within_design_id="smcnr_se_2st_amp")

        self.assertEqual(split_plan["schema_version"], "parasitic_family_aware_splits.v1")
        self.assertEqual(split_plan["counts"]["within_family_splits"], 1)
        self.assertEqual(split_plan["counts"]["leave_family_out_splits"], 14)
        self.assertEqual(split_plan["counts"]["splits"], 15)

        within = next(
            split
            for split in split_plan["splits"]
            if split["protocol"] == "within_family_even_odd"
        )
        self.assertEqual(within["held_out_family"], "smcnr_se_2st_amp")
        self.assertEqual(len(within["train_graph_ids"]), 9)
        self.assertEqual(len(within["test_graph_ids"]), 9)
        self.assertFalse(set(within["train_graph_ids"]) & set(within["test_graph_ids"]))
        self.assertTrue(
            all(row["design_id"] == "smcnr_se_2st_amp" for row in within["train_rows"])
        )
        self.assertTrue(
            all(row["design_id"] == "smcnr_se_2st_amp" for row in within["test_rows"])
        )
        self.assertTrue(
            all(row["source_family"].startswith("smcnr_sizing") for row in within["train_rows"])
        )
        self.assertTrue(
            all(row["source_family"].startswith("smcnr_sizing") for row in within["test_rows"])
        )

        leave_smcnr = next(
            split
            for split in split_plan["splits"]
            if split["protocol"] == "leave_family_out"
            and split["held_out_family"] == "smcnr_se_2st_amp"
        )
        self.assertTrue(
            all(row["design_id"] != "smcnr_se_2st_amp" for row in leave_smcnr["train_rows"])
        )
        self.assertTrue(
            all(row["design_id"] == "smcnr_se_2st_amp" for row in leave_smcnr["test_rows"])
        )

    def test_evaluates_family_aware_baselines_and_writes_outputs(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        matrix = build_feature_matrix(
            load_graph_jsonl(_graphs_jsonl(repo_root)),
            feature_profile="structure_only",
        )
        split_plan = build_family_aware_splits(matrix, within_design_id="smcnr_se_2st_amp")

        report = evaluate_family_aware_baselines(matrix, split_plan)

        self.assertEqual(report["schema_version"], "parasitic_family_aware_evaluation.v1")
        self.assertEqual(report["feature_profile"], "structure_only")
        self.assertEqual(report["counts"]["splits"], 15)
        self.assertEqual(
            set(report["protocol_summary"]),
            {"within_family_even_odd", "leave_family_out"},
        )
        for protocol in report["protocol_summary"].values():
            for model_name in ("mean_baseline", "nearest_neighbor", "ridge_regression"):
                self.assertIn(model_name, protocol["models"])
                self.assertIn("total_cap_ff", protocol["models"][model_name]["metrics"])
                self.assertGreaterEqual(
                    protocol["models"][model_name]["metrics"]["total_cap_ff"]["mae"],
                    0.0,
                )

        output_dir = repo_root / "generated" / "analog_harness" / "tmp_family_aware_eval_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_family_aware_outputs(report, output_dir)

        self.assertTrue(outputs["metrics_json"].is_file())
        self.assertTrue(outputs["predictions_csv"].is_file())
        self.assertTrue(outputs["summary_csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        metrics = json.loads(outputs["metrics_json"].read_text(encoding="utf-8"))
        self.assertEqual(metrics["schema_version"], "parasitic_family_aware_evaluation.v1")
        self.assertIn("within_family_even_odd", outputs["markdown"].read_text(encoding="utf-8"))

    def test_within_family_split_can_filter_non_smcnr_source_family_prefix(self) -> None:
        matrix = {
            "schema_version": "parasitic_graph_feature_matrix.v1",
            "feature_profile": "structure_only",
            "rows": [
                _row("fan_smc_pin_3:fixed", "fan_smc_pin_3", "stage2_fixed_gds"),
                _row("fan_smc_pin_3:stage3", "fan_smc_pin_3", "stage3_fresh"),
                _row("fan_smc_pin_3:sweep0", "fan_smc_pin_3", "fan_smc_reproduction_sweep_20260817_v1"),
                _row("fan_smc_pin_3:sweep1", "fan_smc_pin_3", "fan_smc_reproduction_sweep_20260817_v1"),
                _row("fan_smc_pin_3:sweep2", "fan_smc_pin_3", "fan_smc_reproduction_sweep_20260817_v1"),
                _row("fan_smc_pin_3:sweep3", "fan_smc_pin_3", "fan_smc_reproduction_sweep_20260817_v1"),
                _row("other:cand", "other", "stage3_fresh"),
            ],
        }

        split_plan = build_family_aware_splits(
            matrix,
            within_design_id="fan_smc_pin_3",
            within_source_family_prefixes=["fan_smc_reproduction_sweep"],
        )

        within = next(
            split
            for split in split_plan["splits"]
            if split["protocol"] == "within_family_even_odd"
        )
        self.assertEqual(len(within["train_rows"]), 2)
        self.assertEqual(len(within["test_rows"]), 2)
        self.assertTrue(
            all(
                row["source_family"].startswith("fan_smc_reproduction_sweep")
                for row in within["train_rows"] + within["test_rows"]
            )
        )


def _row(graph_id: str, design_id: str, source_family: str) -> dict[str, object]:
    return {
        "graph_id": graph_id,
        "design_id": design_id,
        "source_family": source_family,
        "features": {"num_nodes": 1.0},
        "targets": {"cap_count": 1.0, "total_cap_ff": 1.0, "output_node_cap_ff": 0.0},
    }


def _graphs_jsonl(repo_root: Path) -> Path:
    return (
        repo_root
        / "generated"
        / "analog_harness"
        / "parasitic_modeling"
        / "graph_learning_samples_20260817_32graphs_smcnr_combo_v1"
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
