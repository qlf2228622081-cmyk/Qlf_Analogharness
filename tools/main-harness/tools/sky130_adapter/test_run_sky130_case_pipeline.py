#!/usr/bin/env python3
"""Tests for the local Sky130 case-pipeline preflight."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from tools.sky130_adapter import run_sky130_case_pipeline as pipeline


class RunSky130CasePipelinePreflightTest(unittest.TestCase):
    def test_shell_pipeline_records_magic_pex_contract_before_drc(self) -> None:
        script = Path(__file__).with_name("run_sky130_case_pipeline.sh").read_text(encoding="utf-8")
        self.assertIn("magic_pex_runtime_contract.json", script)
        self.assertIn('"$SCRIPT_DIR/magic_pex_contract.py"', script)
        self.assertLess(
            script.index('"$SCRIPT_DIR/magic_pex_contract.py"'),
            script.index('echo "RUN: Magic DRC"'),
        )

    def test_shell_pipeline_passes_magical_power_env_into_docker(self) -> None:
        script = Path(__file__).with_name("run_sky130_case_pipeline.sh").read_text(encoding="utf-8")

        self.assertIn("-e MAGICAL_DISABLE_POWER_STRIPE", script)
        self.assertIn("-e MAGICAL_POWER_STRIPE_EXTRA_GRID", script)
        self.assertIn("-e MAGICAL_POWER_STRIPE_EXTRA_DBU", script)
        self.assertIn("-e MAGICAL_SPLIT_POWER_STRIPE_AROUND_PASSIVES", script)
        self.assertIn("-e MAGICAL_POWER_STRIPE_PASSIVE_KEEP_OUT_DBU", script)

    def test_preflight_reports_missing_pyyaml(self) -> None:
        env = {"SKY130A": str(pipeline.DEFAULT_SKY130A)}

        with patch.object(pipeline, "command_path", return_value="/usr/bin/fake"), patch.object(
            pipeline,
            "python_module_available",
            side_effect=lambda _python, name: name != "yaml",
        ), patch("pathlib.Path.is_dir", return_value=True), patch(
            "pathlib.Path.is_file", return_value=True
        ):
            errors = pipeline.preflight(env)

        self.assertTrue(
            any(error.startswith("Host python3 module missing: PyYAML") for error in errors)
        )


if __name__ == "__main__":
    unittest.main()
