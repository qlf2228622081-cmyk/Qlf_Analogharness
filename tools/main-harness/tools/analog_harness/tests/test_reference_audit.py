import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.config import HarnessConfig
from tools.analog_harness.reference import ReferenceAudit


class ReferenceAuditTest(unittest.TestCase):
    def test_comparison_verdict_rejects_cross_circuit_target(self) -> None:
        verdict = ReferenceAudit._comparison_verdict(
            {
                "original_reference": {"model_library_available": False},
                "transferred_target": {"same_topology": False},
            }
        )

        self.assertFalse(verdict["original_model_reproducible"])
        self.assertFalse(verdict["transferred_target_is_same_circuit"])
        self.assertFalse(verdict["target_can_be_claimed_as_original_smc_spec"])
        self.assertEqual(verdict["classification"], "exploratory cross-circuit target")

    def test_reference_audit_requires_conditions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = HarnessConfig(
                path=root / "config.yaml",
                repo_root=root,
                data={
                    "design_id": "demo",
                    "top_cell": "demo",
                    "paths": {"runs_dir": str(root / "runs")},
                    "sizing_variables": [
                        {"name": "width", "min": 1.0, "max": 2.0, "init": 1.0}
                    ],
                    "reference_audit": {},
                },
            )

            with self.assertRaisesRegex(ValueError, "reference_audit.conditions"):
                ReferenceAudit(config).run()
