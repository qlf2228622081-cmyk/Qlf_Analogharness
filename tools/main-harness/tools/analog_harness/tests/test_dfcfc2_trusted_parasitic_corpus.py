from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.dfcfc2_trusted_parasitic_corpus import (
    build_dfcfc2_trusted_corpus,
    write_dfcfc2_corpus_outputs,
)


class Dfcfc2TrustedParasiticCorpusTest(unittest.TestCase):
    def test_collects_only_l6_candidates_with_physical_gates_and_parseable_pex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._write_harness_root(Path(tmp))

            dataset = build_dfcfc2_trusted_corpus(root)

            self.assertEqual(dataset["schema_version"], "dfcfc2_trusted_parasitic_corpus.v1")
            self.assertEqual(dataset["counts"]["source_l6_records"], 4)
            self.assertEqual(dataset["counts"]["samples"], 2)
            self.assertEqual(dataset["counts"]["rejected_l6_records"], 2)
            self.assertEqual(dataset["counts"]["capacitor_edges_all"], 5)
            self.assertEqual(dataset["counts"]["capacitor_edges_positive"], 4)
            self.assertEqual(dataset["counts"]["explicit_resistor_edges"], 0)
            self.assertEqual(
                dataset["rejection_summary"],
                {"connectivity_lvs_not_pass": 1, "raw_pex_missing_or_unparseable": 1},
            )
            self.assertEqual(
                [sample["sample_id"] for sample in dataset["samples"]],
                ["batch_a/run_0001/cand_0001", "batch_b/run_0003/cand_0001"],
            )
            first = dataset["samples"][0]
            self.assertEqual(first["sizing"]["names"], ["w0", "l0"])
            self.assertEqual(first["sizing"]["values"], [2.0, 0.5])
            self.assertAlmostEqual(first["targets"]["total_cap_ff"], 2001.5)
            self.assertAlmostEqual(first["targets"]["output_node_incident_cap_ff"], 2001.5)
            self.assertTrue(first["trust"]["drc_pass"])
            self.assertTrue(first["trust"]["connectivity_lvs_pass"])
            self.assertTrue(first["trust"]["raw_pex_parseable"])

    def test_writes_statistics_and_sizing_baseline_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dataset = build_dfcfc2_trusted_corpus(self._write_harness_root(tmp_path))
            output_dir = tmp_path / "corpus"

            outputs = write_dfcfc2_corpus_outputs(dataset, output_dir, create_archive=True)

            self.assertTrue((output_dir / "dataset.json").is_file())
            self.assertTrue((output_dir / "samples.csv").is_file())
            self.assertTrue((output_dir / "statistics.json").is_file())
            self.assertTrue((output_dir / "STATISTICS.md").is_file())
            self.assertTrue((output_dir / "baseline" / "metrics.json").is_file())
            self.assertTrue((output_dir / "baseline" / "predictions.csv").is_file())
            self.assertTrue((output_dir / "baseline" / "train_matrix.csv").is_file())
            self.assertTrue((output_dir / "SHA256SUMS").is_file())
            self.assertTrue(outputs["archive"].is_file())
            self.assertTrue(outputs["archive_sha256"])
            stats = json.loads((output_dir / "statistics.json").read_text(encoding="utf-8"))
            self.assertEqual(stats["counts"]["samples"], 2)
            self.assertEqual(stats["target_ranges"]["total_cap_ff"]["min"], 7.0)
            self.assertEqual(stats["target_ranges"]["total_cap_ff"]["max"], 2001.5)
            metrics = json.loads((output_dir / "baseline" / "metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(metrics["schema_version"], "dfcfc2_sizing_parasitic_baseline.v1")
            self.assertEqual(metrics["evaluation"]["sample_count"], 2)
            self.assertIn("ridge_regression", metrics["models"])
            with (output_dir / "baseline" / "predictions.csv").open(newline="", encoding="utf-8") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 18)

    @staticmethod
    def _write_harness_root(root: Path) -> Path:
        harness_root = root / "generated" / "analog_harness"
        _write_candidate(
            harness_root / "batch_a" / "runs" / "run_0001" / "cand_0001",
            values=[2.0, 0.5],
            normalized=[0.25, -0.5],
            raw_lines=["C0 vout gnda 1.5f", "C1 vout net1 2p", "C2 net1 gnda 0"],
            lvs_match="yes",
        )
        _write_candidate(
            harness_root / "batch_a" / "runs" / "run_0002" / "cand_0001",
            values=[3.0, 0.5],
            normalized=[0.5, -0.5],
            raw_lines=["C0 vout gnda 5f"],
            lvs_match="no",
        )
        _write_candidate(
            harness_root / "batch_b" / "runs" / "run_0003" / "cand_0001",
            values=[4.0, 0.6],
            normalized=[0.75, -0.25],
            raw_lines=["C0 vout gnda 3f", "C1 net2 gnda 4f"],
            lvs_match="yes",
        )
        _write_candidate(
            harness_root / "batch_b" / "runs" / "run_0004" / "cand_0001",
            values=[5.0, 0.7],
            normalized=[1.0, 0.0],
            raw_lines=[],
            lvs_match="yes",
        )
        _write_candidate(
            harness_root / "batch_b" / "runs" / "run_0005" / "cand_0001",
            values=[6.0, 0.8],
            normalized=[1.0, 0.25],
            raw_lines=["C0 vout gnda 9f"],
            lvs_match="yes",
            closure_level="L2_pre_layout_pvt",
        )
        return harness_root


def _write_candidate(
    candidate: Path,
    *,
    values: list[float],
    normalized: list[float],
    raw_lines: list[str],
    lvs_match: str,
    closure_level: str = "L6_post_layout_pvt",
) -> None:
    (candidate / "layout").mkdir(parents=True)
    (candidate / "case").mkdir()
    if raw_lines:
        (candidate / "layout" / "leung_dfcfc2_pin_3_extracted.raw.spice").write_text(
            "\n".join(raw_lines) + "\n", encoding="utf-8"
        )
    (candidate / "case" / "leung_dfcfc2_pin_3_cand_0001.sp").write_text(
        ".subckt leung_dfcfc2_pin_3 vout gnda\n.ends\n", encoding="utf-8"
    )
    state = {
        "candidate_id": "cand_0001",
        "design_id": "leung_dfcfc2_pin_3",
        "circuit_kind": "analoggym_amplifier",
        "closure_level": closure_level,
        "action_normalized": normalized,
        "optimizer_metadata": {
            "source_optimizer_metadata": {
                "action_names": ["w0", "l0"],
                "action_vector": values,
                "sizing_units": {"w0": "u", "l0": "u"},
                "provenance": {"grpo_reward": -1.0},
            }
        },
        "evidence": [
            {
                "stage": "layout_verification",
                "status": "pass" if lvs_match == "yes" else "fail",
                "metrics": {
                    "drc_count": 0,
                    "lvs_match": lvs_match,
                    "pex_output_node": "vout",
                },
                "artifacts": {
                    "raw_extracted_netlist": str(
                        candidate / "layout" / "leung_dfcfc2_pin_3_extracted.raw.spice"
                    ),
                },
            }
        ],
        "verification_scope": "mos_only_projection",
    }
    (candidate / "state.json").write_text(json.dumps(state), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
