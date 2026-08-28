from __future__ import annotations

import unittest
from pathlib import Path

from tools.analog_harness.stage3_raw_pex_graph import (
    build_stage3_raw_pex_graph_dataset,
    write_stage3_raw_pex_graph_dataset,
)


class Stage3RawPexGraphTest(unittest.TestCase):
    def test_parses_stage3_answer_markdown_into_capacitor_graph_edges(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        source_markdown = (
            repo_root.parent
            / "searching"
            / "补全师兄那次 stage3_full_regression_20260813_v1 的 11 条 fresh L6 证据包_回答版_v2.md"
        )

        dataset = build_stage3_raw_pex_graph_dataset(source_markdown)

        self.assertEqual(dataset["schema_version"], "stage3_raw_pex_graph.v1")
        self.assertEqual(dataset["counts"]["designs"], 11)
        self.assertEqual(dataset["counts"]["edges_all"], 1360)
        self.assertEqual(dataset["counts"]["edges_positive"], 1196)
        self.assertEqual(dataset["counts"]["edges_zero"], 164)
        self.assertFalse(dataset["source"]["raw_spice_available"])
        self.assertEqual(dataset["source"]["source_commit"], "18c06298da3431ae5a3287c86e20fe66c8c808cd")

        by_design = {summary["design_id"]: summary for summary in dataset["graph_summaries"]}
        self.assertEqual(by_design["alfio_raffc_pin_3"]["edge_count_all"], 130)
        self.assertEqual(by_design["alfio_raffc_pin_3"]["edge_count_positive"], 111)
        self.assertAlmostEqual(by_design["alfio_raffc_pin_3"]["total_cap_ff"], 99.32308, places=5)
        self.assertEqual(
            by_design["alfio_raffc_pin_3"]["raw_spice_sha256_reported"],
            "90290965a98b824e8239dce195fe6e09d8097edebfbd0076cf0420f237472cea",
        )
        self.assertAlmostEqual(by_design["ramos_pfc_pin_3"]["total_cap_ff"], 1758.0844, places=4)

        first_edge = dataset["edges"][0]
        self.assertEqual(first_edge["design_id"], "alfio_raffc_pin_3")
        self.assertEqual(first_edge["candidate_id"], "cand_0001")
        self.assertEqual(first_edge["cap_id"], "C0")
        self.assertEqual(first_edge["node_1"], "net043")
        self.assertEqual(first_edge["node_2"], "DM_2")
        self.assertAlmostEqual(first_edge["capacitance_ff"], 0.2232)
        self.assertEqual(first_edge["source_type"], "markdown_extracted_edge_table")
        self.assertTrue(first_edge["needs_raw_spice_verification"])

    def test_writes_graph_json_csv_and_markdown_outputs(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        source_markdown = (
            repo_root.parent
            / "searching"
            / "补全师兄那次 stage3_full_regression_20260813_v1 的 11 条 fresh L6 证据包_回答版_v2.md"
        )
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_stage3_raw_pex_graph_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        dataset = build_stage3_raw_pex_graph_dataset(source_markdown)
        outputs = write_stage3_raw_pex_graph_dataset(dataset, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["edges_csv"].is_file())
        self.assertTrue(outputs["summary_csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("qu2017_azc_pin_3", outputs["edges_csv"].read_text(encoding="utf-8"))
        self.assertIn("1360", outputs["markdown"].read_text(encoding="utf-8"))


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
