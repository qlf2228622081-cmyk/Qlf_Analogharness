from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.analog_harness.parasitic_modeling_dataset import (
    build_parasitic_modeling_dataset,
    write_parasitic_modeling_dataset,
)


class ParasiticModelingDatasetTest(unittest.TestCase):
    def test_joins_summary_records_with_available_raw_pex_graphs(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        summary_dataset, graph_dataset = _load_inputs(repo_root)

        dataset = build_parasitic_modeling_dataset(summary_dataset, graph_dataset)

        self.assertEqual(dataset["schema_version"], "parasitic_modeling_dataset.v1")
        self.assertEqual(dataset["counts"]["records"], 14)
        self.assertEqual(dataset["counts"]["records_with_graph"], 11)
        self.assertEqual(dataset["counts"]["summary_only_records"], 3)
        self.assertEqual(dataset["counts"]["pex_summary_training_records"], 14)
        self.assertEqual(dataset["counts"]["graph_training_records"], 11)
        self.assertEqual(dataset["counts"]["performance_training_records"], 1)
        self.assertEqual(dataset["counts"]["observation_only_records"], 11)

        by_design = {record["design_id"]: record for record in dataset["records"]}
        smcnr = by_design["smcnr_se_2st_amp"]
        self.assertFalse(smcnr["graph"]["available"])
        self.assertEqual(smcnr["modeling_availability"]["pex_summary"], "usable")
        self.assertEqual(smcnr["modeling_availability"]["capacitor_graph"], "unavailable")
        self.assertEqual(smcnr["modeling_availability"]["performance_degradation"], "trusted")

        qu2017 = by_design["qu2017_azc_pin_3"]
        self.assertTrue(qu2017["graph"]["available"])
        self.assertEqual(qu2017["graph"]["edge_count_all"], 124)
        self.assertEqual(qu2017["graph"]["edge_count_positive"], 101)
        self.assertEqual(qu2017["modeling_availability"]["capacitor_graph"], "usable_with_markdown_provenance")
        self.assertEqual(qu2017["modeling_availability"]["performance_degradation"], "observation_only")
        self.assertTrue(qu2017["graph"]["needs_raw_spice_verification"])

        edges = dataset["graph_edges_by_design"]["qu2017_azc_pin_3"]
        self.assertEqual(len(edges), 124)
        self.assertEqual(edges[0]["design_id"], "qu2017_azc_pin_3")
        self.assertIn("node_1", edges[0])
        self.assertIn("capacitance_ff", edges[0])

    def test_writes_unified_dataset_json_csv_and_markdown(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        summary_dataset, graph_dataset = _load_inputs(repo_root)
        dataset = build_parasitic_modeling_dataset(summary_dataset, graph_dataset)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_modeling_dataset_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_parasitic_modeling_dataset(dataset, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["records_csv"].is_file())
        self.assertTrue(outputs["availability_csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("graph_training_records", outputs["markdown"].read_text(encoding="utf-8"))
        self.assertIn("fan_smc_pin_3", outputs["records_csv"].read_text(encoding="utf-8"))


def _load_inputs(repo_root: Path) -> tuple[dict, dict]:
    summary_dataset = json.loads(
        (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "baseline_dataset_20260815_v1"
            / "dataset.json"
        ).read_text(encoding="utf-8")
    )
    graph_dataset = json.loads(
        (
            repo_root
            / "generated"
            / "analog_harness"
            / "parasitic_modeling"
            / "stage3_raw_pex_graph_20260816_v1"
            / "stage3_raw_pex_graph.json"
        ).read_text(encoding="utf-8")
    )
    return summary_dataset, graph_dataset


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
