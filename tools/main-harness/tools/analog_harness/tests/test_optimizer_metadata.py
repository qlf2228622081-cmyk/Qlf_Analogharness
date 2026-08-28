from __future__ import annotations

import unittest

from tools.analog_harness.optimizer_metadata import complete_metadata


class OptimizerMetadataTest(unittest.TestCase):
    def test_distinguishes_all_backend_classes(self) -> None:
        cases = (
            ({"proposal_mode": "deterministic_performance_repair"}, "analoggym_grpo", None, "deterministic_fallback", True),
            ({"proposal_mode": "cold_start_grpo_contract", "backend_status": {"imported_grpo": False}}, "analoggym_grpo", None, "random", True),
            ({"proposal_mode": "cold_start_grpo_contract", "backend_status": {"imported_grpo": True}}, "grpo_demo", None, "grpo_demo", False),
            ({"proposal_mode": "cold_start_grpo_contract", "backend_status": {"imported_grpo": True}}, "grpo_trained", "policy.pth", "grpo_trained", False),
            ({"proposal_mode": "native_grpo_group_sample", "backend_status": {"native_grpo_ready": True}}, "native_grpo", "policy.json", "grpo_online", False),
        )
        for metadata, requested, checkpoint, expected, fallback in cases:
            with self.subTest(expected=expected):
                result = complete_metadata(
                    metadata,
                    requested_backend=requested,
                    backend_version="abc123",
                    checkpoint=checkpoint,
                )
                self.assertEqual(result["optimizer_backend"], expected)
                self.assertEqual(result["fallback_occurred"], fallback)
                self.assertEqual(result["checkpoint"], checkpoint)


if __name__ == "__main__":
    unittest.main()
