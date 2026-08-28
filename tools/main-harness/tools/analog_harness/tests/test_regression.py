#!/usr/bin/env python3
from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from tools.analog_harness.config import load_harness_config
from tools.analog_harness.regression import (
    HarnessRegression,
    _isolated_config,
    evaluate_regression_state,
)


class HarnessRegressionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.config = load_harness_config(
            "tools/analog_harness/configs/current_mirror_core.yaml"
        )
        self.case = {
            "required_closure": "L6_post_layout_pvt",
            "required_stages": [
                "pre_sim",
                "layout_verification",
                "post_sim",
                "pvt_sim",
            ],
            "require_drc_zero": True,
            "require_lvs_match": True,
            "require_performance_feasible": True,
            "require_measurement_contract": True,
        }

    def test_complete_matching_closure_passes(self) -> None:
        result = evaluate_regression_state(self.config, self.case, self._state())

        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["failures"], [])

    def test_physical_and_performance_regressions_are_reported(self) -> None:
        state = self._state()
        state["performance_feasible"] = False
        state["evidence"][1]["metrics"]["drc_count"] = 2
        state["evidence"][1]["metrics"]["lvs_match"] = "no"

        result = evaluate_regression_state(self.config, self.case, state)

        self.assertEqual(result["status"], "fail")
        self.assertIn("drc_count:2", result["failures"])
        self.assertIn("lvs_match:no", result["failures"])
        self.assertIn("performance_feasible:False", result["failures"])

    def test_isolated_config_redirects_run_and_archive_together(self) -> None:
        with tempfile.TemporaryDirectory() as raw_root:
            run_dir = Path(raw_root) / "current_mirror_core"
            isolated = _isolated_config(self.config, run_dir)

            self.assertEqual(isolated.run_dir, run_dir.resolve())
            self.assertEqual(
                isolated.resolve_path(isolated.data["knowledge_transfer"]["archive_dir"]),
                (run_dir / "knowledge_transfer").resolve(),
            )
            self.assertEqual(self.config.run_dir.name, "current_mirror_core")

    def test_execute_requires_explicit_fresh_root(self) -> None:
        regression = HarnessRegression()
        with self.assertRaisesRegex(ValueError, "fresh-root"):
            regression.run(execute=True)

    def _state(self) -> dict[str, object]:
        contract = self.config.data["simulation"]["measurement_contract"]
        return {
            "closure_level": "L6_post_layout_pvt",
            "performance_feasible": True,
            "evidence": [
                {
                    "stage": "pre_sim",
                    "status": "pass",
                    "artifacts": {"measurement_contract": contract},
                },
                {
                    "stage": "layout_verification",
                    "status": "pass",
                    "metrics": {"drc_count": 0, "lvs_match": "yes"},
                },
                {
                    "stage": "post_sim",
                    "status": "pass",
                    "artifacts": {"measurement_contract": contract},
                },
                {
                    "stage": "pvt_sim",
                    "status": "pass",
                    "artifacts": {"measurement_contract": contract},
                },
            ],
        }


if __name__ == "__main__":
    unittest.main()
