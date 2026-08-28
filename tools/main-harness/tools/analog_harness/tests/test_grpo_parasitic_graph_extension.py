from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.grpo_parasitic_graph_extension import (
    build_graph_from_admitted_grpo_record,
    extend_graph_dataset_with_grpo_admission,
)


class GrpoParasiticGraphExtensionTest(unittest.TestCase):
    def test_builds_graph_from_admitted_raw_pex_record(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "candidate.raw.spice"
            raw.write_text("C0 vout gnda 1f\nC1 vout net1 2f\n", encoding="utf-8")
            state = root / "source_state.json"
            state.write_text(
                json.dumps(
                    {
                        "values": {"mosfet_12_1_m_gmf2_pmos": 227},
                        "optimizer_metadata": {
                            "action_space_contract_id": "leung_dfcfc2_pin_3.analoggym_action_space_v1"
                        },
                    }
                ),
                encoding="utf-8",
            )
            record = {
                "candidate_id": "grpo_leung_dfcfc2_0001",
                "admission_status": "admitted_raw_pex_graph",
                "raw_pex_path": str(raw),
                "raw_pex_sha256": "a" * 64,
                "pex_cap_count": 2,
                "pex_total_cap_ff": 3.0,
                "m12_m": 227,
            }

            graph = build_graph_from_admitted_grpo_record(
                record,
                source_state_path=state,
                design_id="leung_dfcfc2_pin_3",
                source_family="grpo_admission_20260821_analoggym_contract_v1",
            )

        self.assertEqual(graph["graph_id"], "grpo_admission_20260821_analoggym_contract_v1/grpo_leung_dfcfc2_0001")
        self.assertEqual(graph["design_id"], "leung_dfcfc2_pin_3")
        self.assertEqual(graph["candidate_id"], "grpo_leung_dfcfc2_0001")
        self.assertEqual(graph["num_edges"], 2)
        self.assertEqual(graph["targets"]["cap_count"], 2.0)
        self.assertEqual(graph["targets"]["total_cap_ff"], 3.0)
        self.assertEqual(graph["metadata"]["sample_admission_status"], "graph_training_admitted")
        self.assertEqual(graph["metadata"]["action_space_contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")
        self.assertEqual(graph["sizing"]["mosfet_12_1_m_gmf2_pmos"], 227)

    def test_extends_dataset_with_only_admitted_grpo_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "base.jsonl"
            base.write_text(
                json.dumps(
                    {
                        "graph_id": "existing:a",
                        "design_id": "existing",
                        "candidate_id": "a",
                        "num_nodes": 0,
                        "num_edges": 0,
                        "nodes": [],
                        "edge_index": [],
                        "edge_attr": [],
                        "targets": {"cap_count": 0.0, "total_cap_ff": 0.0, "output_node_cap_ff": 0.0},
                        "metadata": {},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            raw = root / "candidate.raw.spice"
            raw.write_text("C0 vout gnda 1f\n", encoding="utf-8")
            source_dir = root / "source_states"
            source_dir.mkdir()
            (source_dir / "grpo_leung_dfcfc2_0001.source_state.json").write_text(
                json.dumps({"values": {"x": 1}, "optimizer_metadata": {}}),
                encoding="utf-8",
            )
            admission = {
                "records": [
                    {
                        "candidate_id": "grpo_leung_dfcfc2_0000",
                        "admission_status": "replay_failed_or_incomplete",
                    },
                    {
                        "candidate_id": "grpo_leung_dfcfc2_0001",
                        "admission_status": "admitted_raw_pex_graph",
                        "raw_pex_path": str(raw),
                        "raw_pex_sha256": "b" * 64,
                        "pex_cap_count": 1,
                        "pex_total_cap_ff": 1.0,
                    },
                ]
            }
            summary = extend_graph_dataset_with_grpo_admission(
                base_graphs_jsonl=base,
                admission_summary=admission,
                source_state_dir=source_dir,
                output_dir=root / "out",
                design_id="leung_dfcfc2_pin_3",
                source_family="grpo_admission_20260821_analoggym_contract_v1",
            )

            output_lines = (root / "out" / "graphs.jsonl").read_text(encoding="utf-8").splitlines()

        self.assertEqual(summary["counts"]["base_graphs"], 1)
        self.assertEqual(summary["counts"]["added_grpo_graphs"], 1)
        self.assertEqual(summary["counts"]["graphs"], 2)
        self.assertEqual(len(output_lines), 2)


if __name__ == "__main__":
    unittest.main()
