#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.analog_harness.config import load_harness_config
from tools.analog_harness.contracts import (
    ALLOWED_ORCHESTRATION_ACTIONS,
    GRPORunRequest,
    RuntimeContract,
)
from tools.analog_harness.models import EvidencePacket
from tools.analog_harness.runtime import audit_runtime
from tools.analog_harness.state import CandidateStore


class ContractsAndStateTest(unittest.TestCase):
    def test_grpo_request_and_runtime_contract_are_json_serializable(self) -> None:
        request = GRPORunRequest(
            config_path="tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml",
            run_dir="generated/test",
            seed=42,
            steps=5,
            group_size=4,
        )
        self.assertEqual(request.to_dict()["seed"], 42)

        contract = RuntimeContract(
            status="runtime_blocked",
            pcs_commit="81e214d",
            analoggym_commit=None,
            pdk_identity=None,
            python_version="3.12",
            magic_version=None,
            netgen_version=None,
            ngspice_version=None,
            docker_digest=None,
            config_hash="abc",
            input_hashes={"source": "def"},
            mismatches=["AnalogGym-Opt is missing"],
        )
        self.assertEqual(json.loads(contract.to_json())["status"], "runtime_blocked")
        self.assertEqual(
            ALLOWED_ORCHESTRATION_ACTIONS,
            (
                "run_grpo",
                "run_layout_repair",
                "diagnose_lvs",
                "repair_extraction",
                "repair_testbench",
                "fix_runtime",
                "accept_candidate",
                "quarantine_candidate",
                "stop",
            ),
        )

    def test_evidence_packet_keeps_new_fields_backward_compatible(self) -> None:
        packet = EvidencePacket(
            candidate_id="cand_0001",
            stage="pre_sim",
            fidelity="E0",
            status="pass",
            verification_scope="mos_only_projection",
        )
        payload = packet.to_dict()
        self.assertEqual(payload["metric_validity"], {})
        self.assertEqual(payload["artifact_hashes"], {})
        self.assertEqual(payload["provenance"], {})

    def test_candidate_attempts_are_append_only_and_completed_attempt_is_immutable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = CandidateStore(Path(tmpdir))
            first = store.create_attempt("cand_0001")
            self.assertEqual(first, "attempt_0001")
            store.write_attempt_state(
                "cand_0001",
                first,
                {"status": "completed", "candidate_id": "cand_0001"},
            )
            with self.assertRaises(FileExistsError):
                store.write_attempt_state(
                    "cand_0001",
                    first,
                    {"status": "completed", "candidate_id": "cand_0001"},
                )

            second = store.create_attempt("cand_0001")
            self.assertEqual(second, "attempt_0002")
            states = store.read_attempt_states("cand_0001")
            self.assertEqual(states[0]["attempt_id"], "attempt_0001")

    def test_trusted_factory_config_is_strict_and_fixture_has_no_pass_state(self) -> None:
        config = load_harness_config(
            "tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml"
        )
        self.assertEqual(config.data["optimizer"]["backend"], "smcnr_grpo_trained")
        self.assertFalse(config.data["simulation"]["allow_proxy_fallback"])
        self.assertFalse(config.data["frontend_results"]["enabled"])
        self.assertFalse(
            config.data["verification"]["passive_aware"]["run_full_extraction_probe"]
        )
        fixture_path = Path(
            "tools/analog_harness/reproduction_inputs/cand_0031.source_state.json"
        )
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["source_candidate_id"], "cand_0031")
        self.assertIn("values", fixture)
        self.assertNotIn("status", fixture)
        self.assertNotIn("evidence", fixture)
        self.assertNotIn("closure_level", fixture)

    def test_runtime_audit_fails_closed_on_commit_or_tool_mismatch(self) -> None:
        config = load_harness_config(
            "tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml"
        )
        contract = audit_runtime(
            config,
            detected={
                "pcs_commit": "wrong",
                "analoggym_commit": "wrong",
                "pdk_identity": None,
                "python_version": "3.12.0",
                "magic_version": None,
                "netgen_version": None,
                "ngspice_version": None,
                "docker_digest": None,
            },
        )
        self.assertEqual(contract.status, "runtime_blocked")
        self.assertTrue(any("PCS commit mismatch" in item for item in contract.mismatches))
        self.assertTrue(any("AnalogGym commit mismatch" in item for item in contract.mismatches))
        self.assertRegex(contract.config_hash, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
