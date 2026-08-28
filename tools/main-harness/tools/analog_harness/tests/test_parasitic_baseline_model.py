from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.analog_harness.parasitic_baseline_model import (
    evaluate_parasitic_baselines,
    write_baseline_report,
)


class ParasiticBaselineModelTest(unittest.TestCase):
    def test_evaluates_leave_one_out_baselines_for_three_pex_targets(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset_path = (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "baseline_dataset_20260815_v1"
            / "dataset.json"
        )
        dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

        report = evaluate_parasitic_baselines(dataset)

        self.assertEqual(report["schema_version"], "parasitic_baseline_model.v1")
        self.assertEqual(report["evaluation"]["protocol"], "leave_one_out")
        self.assertEqual(report["evaluation"]["record_count"], 14)
        self.assertEqual(
            set(report["targets"]),
            {"cap_count", "total_cap_ff", "output_node_cap_ff"},
        )
        self.assertEqual(set(report["models"]), {"global_mean", "nearest_sizing_summary"})
        for model_name, model in report["models"].items():
            self.assertEqual(model["prediction_count"], 14)
            for target in report["targets"]:
                self.assertIn("mae", model["metrics"][target])
                self.assertGreaterEqual(model["metrics"][target]["mae"], 0.0)
            self.assertEqual(len(model["predictions"]), 14)

    def test_writes_json_csv_and_markdown_report(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset_path = (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "baseline_dataset_20260815_v1"
            / "dataset.json"
        )
        dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
        report = evaluate_parasitic_baselines(dataset)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_baseline_model_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_baseline_report(report, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("nearest_sizing_summary", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("cap_count", outputs["csv"].read_text(encoding="utf-8"))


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
