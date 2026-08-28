from __future__ import annotations

import unittest
from pathlib import Path

from tools.analog_harness.parasitic_dataset import (
    build_parasitic_baseline_dataset,
    write_parasitic_dataset,
)


class ParasiticDatasetTest(unittest.TestCase):
    def test_builds_fourteen_baseline_records_from_committed_evidence(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]

        dataset = build_parasitic_baseline_dataset(repo_root)

        records = dataset["records"]
        self.assertEqual(dataset["schema_version"], "parasitic_baseline_dataset.v1")
        self.assertEqual(dataset["counts"]["records"], 14)
        self.assertEqual(dataset["counts"]["stage2_fixed_gds"], 3)
        self.assertEqual(dataset["counts"]["stage3_fresh"], 11)
        self.assertEqual(len(records), 14)
        self.assertEqual(len({record["record_id"] for record in records}), 14)

        by_design = {record["design_id"]: record for record in records}
        for design_id in ("smcnr_se_2st_amp", "fan_smc_pin_3", "leung_nmcf_pin_3"):
            self.assertEqual(by_design[design_id]["source_family"], "stage2_fixed_gds")
        self.assertEqual(by_design["qu2017_azc_pin_3"]["source_family"], "stage3_fresh")
        self.assertEqual(by_design["tan_clia_pin_3"]["source_family"], "stage3_fresh")
        self.assertEqual(by_design["leung_nmcnr_pin_3"]["source_family"], "stage3_fresh")

        for record in records:
            self.assertTrue(record["sizing"]["values"])
            self.assertEqual(record["flow_validity"]["closure_level"], "L6_post_layout_pvt")
            self.assertEqual(record["flow_validity"]["drc_count"], 0)
            self.assertEqual(record["flow_validity"]["connectivity_lvs"], "yes")
            self.assertGreater(record["pex"]["cap_count"], 0)
            self.assertGreater(record["pex"]["total_cap_ff"], 0.0)
            self.assertIn("largest_caps", record["pex"])
            self.assertIn("per_node", record["pex"])
            self.assertIn("pre_layout", record["performance"])
            self.assertIn("post_layout", record["performance"])
            self.assertIn("pvt", record["performance"])
            self.assertIn("performance_label_validity", record)

        self.assertFalse(by_design["fan_smc_pin_3"]["performance_label_validity"]["trusted_for_training"])
        self.assertFalse(by_design["leung_nmcf_pin_3"]["performance_label_validity"]["trusted_for_training"])
        self.assertIn("missing_or_legacy_bias_overlay", by_design["fan_smc_pin_3"]["performance_label_validity"]["reasons"])
        self.assertEqual(by_design["alfio_raffc_pin_3"]["performance_label_validity"]["mode"], "observation_only")
        self.assertEqual(by_design["smcnr_se_2st_amp"]["pex"]["output_node_estimate"][0]["node"], "vout")
        self.assertEqual(by_design["alfio_raffc_pin_3"]["pex"]["output_node_estimate"][0]["node"], "vout")

    def test_writes_json_csv_and_markdown_outputs(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        dataset = build_parasitic_baseline_dataset(repo_root)
        output_dir = repo_root / "generated" / "analog_harness" / "tmp_parasitic_dataset_test"
        self.addCleanup(lambda: _remove_tree(output_dir))

        outputs = write_parasitic_dataset(dataset, output_dir)

        self.assertTrue(outputs["json"].is_file())
        self.assertTrue(outputs["csv"].is_file())
        self.assertTrue(outputs["markdown"].is_file())
        self.assertIn("fan_smc_pin_3", outputs["csv"].read_text(encoding="utf-8"))
        self.assertIn("14", outputs["markdown"].read_text(encoding="utf-8"))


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
