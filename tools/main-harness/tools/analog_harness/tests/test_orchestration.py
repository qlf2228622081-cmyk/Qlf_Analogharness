#!/usr/bin/env python3
from __future__ import annotations

import unittest

from tools.analog_harness.contracts import DiagnosticReport
from tools.analog_harness.orchestration import (
    ORCHESTRATION_DECISION_SCHEMA,
    validate_decision,
)


class RestrictedOrchestrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.report = DiagnosticReport(
            candidate_id="cand_0001",
            report_version="diagnostic_report_v1",
            verification_scope="mos_only_projection",
            closure_level="L2_pre_layout_pvt",
            failure_owner="connectivity_adapter",
            allowed_actions=["diagnose_lvs", "quarantine_candidate", "stop"],
            report_hash="a" * 64,
        )
        self.valid = {
            "action": "diagnose_lvs",
            "reason_code": "lvs_network_mismatch",
            "rationale": "Inspect the classified connectivity mismatch.",
            "candidate_id": "cand_0001",
            "report_hash": "a" * 64,
        }

    def test_schema_is_closed_and_exposes_only_decision_fields(self) -> None:
        self.assertFalse(ORCHESTRATION_DECISION_SCHEMA["additionalProperties"])
        self.assertNotIn("values", ORCHESTRATION_DECISION_SCHEMA["properties"])
        self.assertNotIn("coordinates", ORCHESTRATION_DECISION_SCHEMA["properties"])
        self.assertNotIn("patch", ORCHESTRATION_DECISION_SCHEMA["properties"])

    def test_valid_decision_is_bound_to_report_and_allowed_action(self) -> None:
        decision = validate_decision(self.report, self.valid)
        self.assertTrue(decision.validated)
        self.assertEqual(decision.action, "diagnose_lvs")

    def test_rejects_sizes_coordinates_unknown_action_and_code_patch(self) -> None:
        forbidden_payloads = [
            {**self.valid, "values": {"load_nmos_l": 10.0}},
            {**self.valid, "coordinates": {"x": 1, "y": 2}},
            {**self.valid, "action": "invent_new_optimizer"},
            {**self.valid, "code_patch": "diff --git a/x b/x"},
            {**self.valid, "netlist_patch": "xm0 ..."},
        ]
        for payload in forbidden_payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    validate_decision(self.report, payload)

    def test_rejects_stale_report_hash_and_candidate(self) -> None:
        with self.assertRaises(ValueError):
            validate_decision(self.report, {**self.valid, "report_hash": "b" * 64})
        with self.assertRaises(ValueError):
            validate_decision(self.report, {**self.valid, "candidate_id": "cand_9999"})


if __name__ == "__main__":
    unittest.main()
