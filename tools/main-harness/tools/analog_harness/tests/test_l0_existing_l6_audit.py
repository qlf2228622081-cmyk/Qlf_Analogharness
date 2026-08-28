from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.l0_existing_l6_audit import audit_existing_l6_states, write_l0_existing_l6_audit


class L0ExistingL6AuditTest(unittest.TestCase):
    def test_audit_backfills_l0_contract_records_for_existing_l6_states(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config.yaml"
            config.write_text("design_id: smcnr_se_2st_amp\n", encoding="utf-8")
            raw_pex = root / "smcnr.raw.spice"
            raw_pex.write_text("C0 vout gnda 1.0f\n", encoding="utf-8")
            state_path = root / "runs" / "smcnr" / "cand_0001" / "state.json"
            state_path.parent.mkdir(parents=True)
            state_path.write_text(
                json.dumps(
                    {
                        "candidate_id": "cand_0001",
                        "design_id": "smcnr_se_2st_amp",
                        "top_cell": "SMCNR_SE_2st_AMP",
                        "closure_level": "L6_post_layout_pvt",
                        "action_normalized": [0.0, 0.5],
                        "artifacts": {"config": str(config)},
                        "evidence": [
                            {
                                "stage": "layout_verification",
                                "status": "pass",
                                "metrics": {
                                    "drc_count": 0,
                                    "lvs_match": "yes",
                                    "pex_caps": 1,
                                    "pex_total_cap_ff": 1.0,
                                },
                                "artifacts": {"raw_extracted_netlist": str(raw_pex)},
                            },
                            {"stage": "post_layout_pvt_sim", "status": "pass", "metrics": {}},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            non_l6 = root / "runs" / "bad" / "cand_0002" / "state.json"
            non_l6.parent.mkdir(parents=True)
            non_l6.write_text(json.dumps({"closure_level": "L4_layout_verified_mos_only"}), encoding="utf-8")

            audit = audit_existing_l6_states(root)

        self.assertEqual(audit["counts"]["l6_states"], 1)
        self.assertEqual(audit["counts"]["l0_pass"], 1)
        record = audit["records"][0]
        self.assertEqual(record["closure_level"], "L0_ingest_contract_checked")
        self.assertEqual(record["l6_closure_level"], "L6_post_layout_pvt")
        evidence = record["evidence"][0]
        self.assertEqual(evidence["stage"], "ingest_contract_check")
        self.assertEqual(evidence["status"], "pass")
        self.assertEqual(evidence["metrics"]["target_design_id"], "smcnr_se_2st_amp")
        self.assertEqual(evidence["metrics"]["source_contract_class"], "historical_l6_state_backfill")
        self.assertEqual(evidence["metrics"]["action_name_count"], 2)
        self.assertEqual(len(evidence["metrics"]["config_sha256"]), 64)
        self.assertEqual(len(evidence["metrics"]["raw_pex_sha256"]), 64)

    def test_writer_emits_jsonl_json_and_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_path = root / "cand_0001" / "state.json"
            state_path.parent.mkdir(parents=True)
            state_path.write_text(
                json.dumps(
                    {
                        "candidate_id": "cand_0001",
                        "design_id": "fan_smc_pin_3",
                        "closure_level": "L6_post_layout_pvt",
                        "evidence": [{"stage": "post_layout_pvt_sim", "status": "pass"}],
                    }
                ),
                encoding="utf-8",
            )
            audit = audit_existing_l6_states(root)
            outputs = write_l0_existing_l6_audit(audit, root / "out")

            jsonl = Path(outputs["jsonl"]).read_text(encoding="utf-8")
            summary = json.loads(Path(outputs["summary_json"]).read_text(encoding="utf-8"))
            markdown = Path(outputs["summary_md"]).read_text(encoding="utf-8")

        self.assertIn('"closure_level": "L0_ingest_contract_checked"', jsonl)
        self.assertEqual(summary["counts"]["l6_states"], 1)
        self.assertIn("fan_smc_pin_3", markdown)


if __name__ == "__main__":
    unittest.main()
