from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.post_layout_validity_audit import audit_revision


class PostLayoutValidityAuditTest(unittest.TestCase):
    def test_flags_gbw_reported_at_ac_sweep_upper_bound(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            subprocess.run(["git", "init", "-q"], cwd=repo_root, check=True)
            subprocess.run(["git", "config", "user.email", "audit@test.invalid"], cwd=repo_root, check=True)
            subprocess.run(["git", "config", "user.name", "Audit Test"], cwd=repo_root, check=True)
            candidate = Path("generated/analog_harness/demo/cand_0001")
            candidate_dir = repo_root / candidate
            (candidate_dir / "case").mkdir(parents=True)
            (candidate_dir / "layout").mkdir()
            (candidate_dir / "sim/pre_layout").mkdir(parents=True)
            (candidate_dir / "sim/post_layout").mkdir()
            state = {
                "candidate_id": "cand_0001",
                "design_id": "demo",
                "evidence": [
                    {
                        "stage": "pre_sim",
                        "artifacts": {
                            "measurement_contract": "demo_contract_v1",
                            "simulation_template": "demo_template_v1",
                        },
                        "metrics": {"GBW": 10.0, "dcgain": 40.0},
                    },
                    {
                        "stage": "post_sim",
                        "artifacts": {
                            "measurement_contract": "demo_contract_v1",
                            "simulation_template": "demo_template_v1",
                        },
                        "metrics": {"GBW": 100.0, "dcgain": 40.0},
                    },
                ],
            }
            (candidate_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
            (candidate_dir / "case/demo_cand_0001.sp").write_text(
                ".subckt demo vdd vss\nI0 vdd vss 1u\n.ends demo\n",
                encoding="utf-8",
            )
            (candidate_dir / "layout/demo_extracted.raw.spice").write_text(".end\n", encoding="utf-8")
            (candidate_dir / "sim/post_layout/demo_extracted.raw.hybrid_passives.spice").write_text(".end\n", encoding="utf-8")
            (candidate_dir / "sim/pre_layout/demo_ACDC.cir").write_text(".end\n", encoding="utf-8")
            (candidate_dir / "sim/post_layout/demo_ACDC.cir").write_text(".end\n", encoding="utf-8")
            (candidate_dir / "sim/pre_layout/ACDC.log").write_text("ok\n", encoding="utf-8")
            (candidate_dir / "sim/post_layout/ACDC.log").write_text("ok\n", encoding="utf-8")
            (candidate_dir / "sim/post_layout/demo_ACDC_SWEEP").write_text(
                "1 40 1 -90\n10 20 10 -100\n100 0 100 -120\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=repo_root, check=True)
            subprocess.run(["git", "commit", "-qm", "fixture"], cwd=repo_root, check=True)

            report = audit_revision("HEAD", [str(candidate)], repo_root)

            record = report["records"][0]
            self.assertEqual(record["classification"], "needs_diagnosis")
            self.assertIn("gbw_at_sweep_upper_bound", record["reason_codes"])
            self.assertIn("source_current_overlay_missing", record["reason_codes"])


if __name__ == "__main__":
    unittest.main()
