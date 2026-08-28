from __future__ import annotations

import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.grpo_trusted_parasitic_dataset import (
    build_modeling_dataset,
    write_modeling_dataset,
)


class GrpoTrustedParasiticDatasetTest(unittest.TestCase):
    def test_preserves_each_run_as_a_unique_sizing_to_capacitor_graph_sample(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_dir = self._write_export(Path(tmp))

            dataset = build_modeling_dataset(export_dir)

            self.assertEqual(dataset["schema_version"], "grpo_trusted_parasitic_dataset.v1")
            self.assertEqual(dataset["counts"]["samples"], 2)
            self.assertEqual(dataset["counts"]["capacitor_edges_all"], 5)
            self.assertEqual(dataset["counts"]["capacitor_edges_positive"], 4)
            self.assertEqual(dataset["counts"]["explicit_resistor_edges"], 0)
            self.assertEqual(dataset["cohort_audit"]["source_run_dirs"], 3)
            self.assertEqual(dataset["cohort_audit"]["candidate_states"], 2)
            self.assertEqual(dataset["cohort_audit"]["missing_candidate_state"], ["run_0003"])
            self.assertEqual(
                [sample["sample_id"] for sample in dataset["samples"]],
                ["run_0001/cand_0001", "run_0002/cand_0001"],
            )

            first = dataset["samples"][0]
            self.assertEqual(first["sizing"]["names"], ["w0", "l0"])
            self.assertEqual(first["sizing"]["values"], [2.0, 0.5])
            self.assertEqual(first["sizing"]["normalized"], [0.25, -0.5])
            self.assertEqual(first["sizing"]["units"], ["u", "u"])
            self.assertEqual(first["graph"]["edge_count_all"], 3)
            self.assertEqual(first["graph"]["edge_count_positive"], 2)
            self.assertEqual(first["graph"]["edge_count_zero"], 1)
            self.assertEqual(first["graph"]["node_count"], 3)
            self.assertAlmostEqual(first["targets"]["total_cap_ff"], 2001.5)
            self.assertAlmostEqual(first["targets"]["output_node_incident_cap_ff"], 2001.5)
            self.assertEqual(first["trust"]["verification_scope"], "mos_only_projection")
            self.assertEqual(first["observations"]["grpo_reward"], -1.25)
            self.assertEqual(first["observations"]["stage_metrics"]["post_sim"]["GBW"], 12.0)

            edges = [edge for edge in dataset["capacitor_edges"] if edge["sample_id"] == first["sample_id"]]
            self.assertEqual(edges[0]["node_1"], "vout")
            self.assertEqual(edges[0]["capacitance_ff"], 1.5)
            self.assertEqual(edges[1]["capacitance_ff"], 2000.0)
            nodes = {row["node"]: row for row in dataset["node_features"] if row["sample_id"] == first["sample_id"]}
            self.assertAlmostEqual(nodes["vout"]["incident_cap_ff"], 2001.5)
            self.assertEqual(nodes["vout"]["degree_all"], 2)

    def test_writes_training_tables_checksums_and_portable_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dataset = build_modeling_dataset(self._write_export(tmp_path))
            output_dir = tmp_path / "modeling"

            outputs = write_modeling_dataset(dataset, output_dir, create_archive=True)

            self.assertEqual(len((output_dir / "samples.jsonl").read_text().splitlines()), 2)
            with (output_dir / "samples.csv").open(newline="", encoding="utf-8") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 2)
            with (output_dir / "capacitor_edges.csv").open(newline="", encoding="utf-8") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 5)
            self.assertTrue((output_dir / "node_features.csv").is_file())
            self.assertTrue((output_dir / "AUDIT_REPORT.json").is_file())
            self.assertTrue((output_dir / "SHA256SUMS").is_file())
            self.assertTrue(outputs["archive"].is_file())
            self.assertTrue(outputs["archive_sha256"])

    @staticmethod
    def _write_export(root: Path) -> Path:
        export_dir = root / "trusted_export"
        source_batch = root / "source_batch"
        for run_id in ("run_0001", "run_0002", "run_0003"):
            (source_batch / "runs" / run_id).mkdir(parents=True)
        for run_id in ("run_0001", "run_0002"):
            state = source_batch / "runs" / run_id / "cand_0001" / "state.json"
            state.parent.mkdir()
            state.write_text("{}\n", encoding="utf-8")
        (source_batch / "promotion_progress.json").write_text(
            json.dumps({"total": 3, "completed": 3, "status": "finished", "returncodes": {"0": 2, "124": 1}}),
            encoding="utf-8",
        )
        trusted_root = export_dir / "trusted_candidates" / "root_00" / "runs"
        candidates = []
        for index, raw_lines in enumerate(
            (
                ["C0 vout gnda 1.5f", "C1 vout net1 2p", "C2 net1 gnda 0"],
                ["C0 vout gnda 3f", "C1 net2 gnda 4f"],
            ),
            start=1,
        ):
            run_id = f"run_{index:04d}"
            candidate = trusted_root / run_id / "cand_0001"
            (candidate / "layout").mkdir(parents=True)
            (candidate / "case").mkdir()
            raw_pex = candidate / "layout" / "toy_extracted.raw.spice"
            raw_pex.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
            source = candidate / "case" / "toy.sp"
            source.write_text(".subckt toy vout gnda\n.ends\n", encoding="utf-8")
            state = {
                "candidate_id": "cand_0001",
                "design_id": "toy",
                "closure_level": "L6_post_layout_pvt",
                "action_normalized": [0.25, -0.5],
                "optimizer_metadata": {
                    "source_optimizer_metadata": {
                        "action_names": ["w0", "l0"],
                        "action_vector": [2.0 + index - 1, 0.5],
                        "sizing_units": {"w0": "u", "l0": "u"},
                        "provenance": {"grpo_reward": -1.25, "grpo_pm_feasible": False},
                    }
                },
                "evidence": [
                    {"stage": "layout_verification", "metrics": {"drc_count": 0, "lvs_match": "yes"}},
                    {"stage": "post_sim", "status": "pass", "metrics": {"GBW": 12.0}},
                ],
            }
            (candidate / "state.json").write_text(json.dumps(state), encoding="utf-8")
            candidates.append(
                {
                    "candidate_dir": f"/source/runs/{run_id}/cand_0001",
                    "candidate_id": "cand_0001",
                    "design_id": "toy",
                    "closure_level": "L6_post_layout_pvt",
                    "trusted": True,
                    "drc_pass": True,
                    "lvs_pass": True,
                    "lineage_pass": True,
                    "verification_scope": "mos_only_projection",
                    "raw_pex_path": f"/source/runs/{run_id}/cand_0001/layout/toy_extracted.raw.spice",
                    "source_netlist_path": f"/source/runs/{run_id}/cand_0001/case/toy.sp",
                    "raw_pex_sha256": hashlib.sha256(raw_pex.read_bytes()).hexdigest(),
                    "source_netlist_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                }
            )
        export_dir.mkdir(exist_ok=True)
        (export_dir / "MANIFEST.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "roots": [str(source_batch)],
                    "counts": {"discovered": 2, "in_window": 2, "trusted": 2, "rejected": 0},
                    "candidates": candidates,
                }
            ),
            encoding="utf-8",
        )
        return export_dir


if __name__ == "__main__":
    unittest.main()
