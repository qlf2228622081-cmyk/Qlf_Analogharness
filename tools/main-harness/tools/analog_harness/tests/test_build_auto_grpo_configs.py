from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from tools.analog_harness import build_auto_grpo_configs as builder


class BuildAutoGRPOConfigsTest(unittest.TestCase):
    def test_builds_isolated_config_and_tan_unavailable_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "source"
            output_dir = root / "output"
            runs_root = root / "runs"
            old_run = root / "old" / "demo"
            (old_run / "cand_0001").mkdir(parents=True)
            (old_run / "cand_0001" / "state.json").write_text(json.dumps({
                "candidate_id": "cand_0001",
                "design_id": "demo",
                "top_cell": "demo",
                "values": {"width": 1.0},
                "closure_level": "L2_pre_layout_pvt",
                "performance_evaluation": {
                    "measurement_contract": "contract_v1",
                    "evaluated_stage": "pre_pvt_sim",
                },
                "evidence": [{
                    "candidate_id": "cand_0001",
                    "stage": "pre_pvt_sim",
                    "fidelity": "E1P",
                    "status": "pass",
                    "verification_scope": "test",
                    "metrics": {"GBW": 0.5},
                    "artifacts": {"measurement_contract": "contract_v1"},
                }],
            }), encoding="utf-8")
            source_dir.mkdir()
            filename = "demo.yaml"
            (source_dir / filename).write_text(yaml.safe_dump({
                "design_id": "demo",
                "top_cell": "demo",
                "paths": {"runs_dir": str(old_run)},
                "simulation": {"measurement_contract": "contract_v1"},
                "performance": {"GBW": {"target": 1.0}},
                "sizing_variables": [{"name": "width", "min": 0.5, "max": 2.0}],
            }), encoding="utf-8")

            with patch.object(builder, "CONTRACTED_STAGE3_CONFIGS", (filename,)):
                manifest = builder.build(source_dir, output_dir, runs_root)

            generated = yaml.safe_load((output_dir / filename).read_text())
            self.assertEqual(manifest["ready_count"], 1)
            self.assertEqual(generated["optimizer"]["backend"], "native_grpo")
            self.assertTrue(generated["automation"]["enabled"])
            self.assertNotEqual(generated["paths"]["runs_dir"], str(old_run))
            tan = json.loads((output_dir / "tan_clia_pin_3.unavailable.json").read_text())
            self.assertEqual(tan["status"], "unavailable")
            self.assertFalse(tan["automatic_training_started"])


if __name__ == "__main__":
    unittest.main()
