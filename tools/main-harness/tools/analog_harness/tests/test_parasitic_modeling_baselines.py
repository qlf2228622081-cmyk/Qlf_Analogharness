from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.analog_harness.parasitic_modeling_baselines import (
    evaluate_unified_parasitic_baselines,
    write_unified_baseline_report,
)


class ParasiticModelingBaselinesTest(unittest.TestCase):
    def test_evaluates_sizing_and_graph_summary_sanity_baselines(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset = _load_unified_dataset(repo_root)

        report = evaluate_unified_parasitic_baselines(dataset)

        self.assertEqual(report["schema_version"], "parasitic_modeling_baselines.v1")
        self.assertEqual(report["dataset_schema"], "parasitic_modeling_dataset.v1")
        self.assertEqual(set(report["models"]), {"sizing_summary_nearest", "graph_summary_nearest"})

        sizing_model = report["models"]["sizing_summary_nearest"]
        self.assertEqual(sizing_model["sample_count"], 14)
        self.assertEqual(
            set(sizing_model["targets"]),
            {"cap_count", "total_cap_ff", "output_node_cap_ff"},
        )
        self.assertEqual(len(sizing_model["predictions"]), 14)

        graph_model = report["models"]["graph_summary_nearest"]
        self.assertEqual(graph_model["sample_count"], 11)
        self.assertEqual(
            set(graph_model["targets"]),
            {"total_cap_ff", "output_node_cap_ff"},
        )
        self.assertEqual(len(graph_model["predictions"]), 11)
        self.assertTrue(all(prediction["graph_available"] for prediction in graph_model["predictions"]))

        for model in report["models"].values():
            for target in model["targets"]:
                self.assertIn("mae", model["metrics"][target])
                self.assertGreaterEqual(model["metrics"][target]["mae"], 0.0)
                self.assertIn("max_abs_error", model["metrics"][target])

    def test_writes_json_csv_and_markdown_report(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset = _load_unified_dataset(repo_root)
        report = evaluate_unified_parasitic_baselines(dataset)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_modeling_baselines_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_unified_baseline_report(report, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("graph_summary_nearest", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("sizing_summary_nearest", outputs["csv"].read_text(encoding="utf-8"))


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
