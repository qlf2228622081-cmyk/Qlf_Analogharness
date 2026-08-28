from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.cross_circuit_pex import (
    build_cross_circuit_audit,
    build_execution_plan,
    execute_cross_circuit_plan,
    publish_cross_circuit_registry,
    write_audit_outputs,
)
from tools.analog_harness.stage3_amplifier import WAVES


class CrossCircuitPexAuditTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        self.repo_root = self.root / "repo"
        self.repo_root.mkdir()
        self.bench_root = self.root / "bench"
        self.output_root = self.repo_root / "generated" / "cross"
        self.stage3_manifest = self.repo_root / "stage3_manifest.json"
        self.homogeneous_manifest = self.repo_root / "homogeneous_manifest.json"
        self._write_stage3_fixture()
        self._write_homogeneous_fixture()

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def test_audit_contains_fourteen_unique_circuits_and_classifies_controls(self) -> None:
        audit = build_cross_circuit_audit(
            self.stage3_manifest,
            self.homogeneous_manifest,
            self.repo_root,
            self.bench_root,
        )

        by_id = {record["design_id"]: record for record in audit["circuits"]}
        self.assertEqual(audit["counts"]["circuits"], 14)
        self.assertEqual(len(by_id), 14)
        self.assertEqual(by_id["smcnr_se_2st_amp"]["readiness"], "ready_reextract")
        self.assertEqual(by_id["alfio_raffc_pin_3"]["readiness"], "ready_reextract")
        self.assertEqual(by_id["ramos_pfc_pin_3"]["readiness"], "ready_full_physical")
        self.assertEqual(audit["counts"]["ready_reextract"], 5)
        self.assertEqual(audit["counts"]["ready_full_physical"], 9)

    def test_missing_design_variables_fail_closed_for_only_that_circuit(self) -> None:
        missing = (
            self.bench_root
            / "AnalogGym"
            / "Amplifier"
            / "design_variables"
            / "Ramos_PFC_Pin_3"
        )
        missing.unlink()

        audit = build_cross_circuit_audit(
            self.stage3_manifest,
            self.homogeneous_manifest,
            self.repo_root,
            self.bench_root,
        )
        ramos = next(row for row in audit["circuits"] if row["design_id"] == "ramos_pfc_pin_3")

        self.assertEqual(ramos["readiness"], "blocked_input")
        self.assertIn("missing_design_variables", ramos["reason_codes"])
        self.assertEqual(audit["counts"]["blocked_input"], 1)

    def test_execution_plan_excludes_controls_and_writes_isolated_configs(self) -> None:
        audit = build_cross_circuit_audit(
            self.stage3_manifest,
            self.homogeneous_manifest,
            self.repo_root,
            self.bench_root,
        )

        plan = build_execution_plan(audit, self.output_root, self.bench_root)

        self.assertEqual(plan["counts"], {"planned": 9, "skipped": 5})
        planned_ids = {record["design_id"] for record in plan["runs"]}
        self.assertNotIn("smcnr_se_2st_amp", planned_ids)
        self.assertNotIn("alfio_raffc_pin_3", planned_ids)
        self.assertIn("ramos_pfc_pin_3", planned_ids)
        ramos = next(record for record in plan["runs"] if record["design_id"] == "ramos_pfc_pin_3")
        config_path = Path(ramos["config_path"])
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        self.assertEqual(config["layout"]["required_magic_version"], "8.3.637")
        self.assertEqual(
            Path(config["paths"]["runs_dir"]),
            self.output_root / "cases" / "ramos_pfc_pin_3",
        )
        self.assertEqual(ramos["argv"][0:4], ["python3", "-m", "tools.analog_harness.cli", "run"])
        self.assertIn("--skip-sim", ramos["argv"])
        self.assertEqual(ramos["timeout_seconds"], 600)

    def test_audit_outputs_are_machine_and_human_readable(self) -> None:
        audit = build_cross_circuit_audit(
            self.stage3_manifest,
            self.homogeneous_manifest,
            self.repo_root,
            self.bench_root,
        )

        write_audit_outputs(audit, self.output_root)

        manifest = json.loads((self.output_root / "audit_manifest.json").read_text(encoding="utf-8"))
        report = (self.output_root / "audit_report.md").read_text(encoding="utf-8")
        self.assertEqual(manifest["counts"]["circuits"], 14)
        self.assertIn("ramos_pfc_pin_3", report)
        self.assertIn("ready_full_physical", report)

    def test_executor_checkpoints_each_subprocess_and_resumes_without_repeating(self) -> None:
        counter = self.root / "counter.txt"
        worker = self.root / "worker.py"
        worker.write_text(
            "from pathlib import Path\n"
            "import sys\n"
            "counter = Path(sys.argv[1])\n"
            "value = int(counter.read_text()) if counter.exists() else 0\n"
            "counter.write_text(str(value + 1))\n"
            "raise SystemExit(int(sys.argv[2]))\n",
            encoding="utf-8",
        )
        plan = {
            "schema_version": "cross_circuit_pex_execution_plan.v1",
            "verification_scope": "mos_only_projection + hybrid passive overlay",
            "runs": [
                {
                    "design_id": "pass_case",
                    "config_path": str(worker),
                    "config_sha256": _sha256(worker),
                    "case_root": str(self.output_root / "cases" / "pass_case"),
                    "argv": [sys.executable, str(worker), str(counter), "0"],
                    "status": "pending",
                },
                {
                    "design_id": "fail_case",
                    "config_path": str(worker),
                    "config_sha256": _sha256(worker),
                    "case_root": str(self.output_root / "cases" / "fail_case"),
                    "argv": [sys.executable, str(worker), str(counter), "7"],
                    "status": "pending",
                },
            ],
        }

        result = execute_cross_circuit_plan(plan, self.repo_root, self.output_root)

        self.assertEqual([row["status"] for row in result["runs"]], ["completed", "failed"])
        self.assertEqual([row["returncode"] for row in result["runs"]], [0, 7])
        self.assertEqual(counter.read_text(encoding="utf-8"), "2")
        self.assertTrue((self.output_root / "execution_manifest.json").is_file())

        resumed = execute_cross_circuit_plan(plan, self.repo_root, self.output_root)

        self.assertEqual(counter.read_text(encoding="utf-8"), "2")
        self.assertEqual([row["status"] for row in resumed["runs"]], ["completed", "failed"])

    def test_executor_records_timeout_and_does_not_retry_stale_running_case(self) -> None:
        marker = self.root / "orphan_marker.txt"
        started = self.root / "child_started.txt"
        child = self.root / "child.py"
        child.write_text(
            "from pathlib import Path\n"
            "import sys, time\n"
            "time.sleep(0.4)\n"
            "Path(sys.argv[1]).write_text('orphan survived')\n",
            encoding="utf-8",
        )
        sleeper = self.root / "sleeper.py"
        sleeper.write_text(
            "import subprocess, sys, time\n"
            f"subprocess.Popen([sys.executable, {str(child)!r}, {str(marker)!r}])\n"
            f"open({str(started)!r}, 'w').write('started')\n"
            "time.sleep(5)\n",
            encoding="utf-8",
        )
        timeout_plan = {
            "schema_version": "cross_circuit_pex_execution_plan.v1",
            "verification_scope": "mos_only_projection + hybrid passive overlay",
            "runs": [
                {
                    "design_id": "timeout_case",
                    "config_path": str(sleeper),
                    "config_sha256": _sha256(sleeper),
                    "case_root": str(self.output_root / "cases" / "timeout_case"),
                    "argv": [sys.executable, str(sleeper)],
                    "timeout_seconds": 0.2,
                    "status": "pending",
                }
            ],
        }

        timed_out = execute_cross_circuit_plan(timeout_plan, self.repo_root, self.output_root)

        self.assertEqual(timed_out["runs"][0]["status"], "timeout")
        self.assertEqual(timed_out["runs"][0]["reason_codes"], ["pcs_command_timeout"])
        self.assertTrue(started.exists(), "timeout happened before the child process started")
        time.sleep(0.5)
        self.assertFalse(marker.exists(), "timed-out subprocess left a live descendant")

        stale_root = self.root / "stale"
        stale_root.mkdir()
        stale_manifest = {
            "schema_version": "cross_circuit_pex_execution.v1",
            "runs": [{**timeout_plan["runs"][0], "status": "running"}],
        }
        (stale_root / "execution_manifest.json").write_text(
            json.dumps(stale_manifest), encoding="utf-8"
        )

        interrupted = execute_cross_circuit_plan(timeout_plan, self.repo_root, stale_root)

        self.assertEqual(interrupted["runs"][0]["status"], "interrupted")
        self.assertEqual(
            interrupted["runs"][0]["reason_codes"], ["previous_execution_interrupted"]
        )

    def test_registry_merges_five_controls_and_separates_fresh_rejects(self) -> None:
        audit = build_cross_circuit_audit(
            self.stage3_manifest,
            self.homogeneous_manifest,
            self.repo_root,
            self.bench_root,
        )
        valid = self.output_root / "cases" / "ramos_pfc_pin_3" / "cand_0001"
        invalid = self.output_root / "cases" / "yan_az_pin_3" / "cand_0001"
        self._write_candidate(valid, design_id="ramos_pfc_pin_3", raw_pex=True)
        self._write_candidate(invalid, design_id="yan_az_pin_3", raw_pex=False)
        execution = {
            "runs": [
                {"design_id": "ramos_pfc_pin_3", "status": "completed", "returncode": 0},
                {"design_id": "yan_az_pin_3", "status": "completed", "returncode": 0},
            ]
        }

        registry = publish_cross_circuit_registry(
            audit,
            execution,
            self.repo_root,
            self.output_root,
        )

        accepted_ids = {row["sample_id"] for row in registry["accepted"]}
        rejected_ids = {row["sample_id"] for row in registry["rejected"]}
        self.assertEqual(registry["counts"]["controls"], 5)
        self.assertEqual(registry["counts"]["fresh_accepted"], 1)
        self.assertIn("fresh:ramos_pfc_pin_3:cand_0001", accepted_ids)
        self.assertIn("fresh:yan_az_pin_3:cand_0001", rejected_ids)
        self.assertTrue(accepted_ids.isdisjoint(rejected_ids))
        self.assertTrue((self.output_root / "accepted_registry.json").is_file())
        self.assertTrue((self.output_root / "rejected_registry.json").is_file())

    def _write_stage3_fixture(self) -> None:
        source_dir = self.bench_root / "AnalogGym" / "Amplifier" / "spice_netlist"
        variable_dir = self.bench_root / "AnalogGym" / "Amplifier" / "design_variables"
        source_dir.mkdir(parents=True)
        variable_dir.mkdir()
        circuits = []
        for wave, names in WAVES.items():
            for source_name in names:
                design_id = source_name.lower()
                (source_dir / source_name).write_text(
                    f".subckt {design_id} gnda vdda vinn vinp vout\n"
                    "xm0 vout vinp gnda gnda sky130_fd_pr__nfet_01v8 l='MOSFET_0_L_X' w='MOSFET_0_W_X' m='MOSFET_0_M_X'\n"
                    f".ends {design_id}\n",
                    encoding="utf-8",
                )
                (variable_dir / source_name).write_text(
                    ".param MOSFET_0_L_X=1 MOSFET_0_W_X=2 MOSFET_0_M_X=4 CURRENT_0_BIAS=20u\n",
                    encoding="utf-8",
                )
                circuits.append(
                    {
                        "wave": wave,
                        "source_name": source_name,
                        "design_id": design_id,
                        "source_ready": True,
                    }
                )
        self.stage3_manifest.write_text(
            json.dumps({"schema_version": "stage3_amplifier_manifest.v1", "circuits": circuits}),
            encoding="utf-8",
        )

    def _write_homogeneous_fixture(self) -> None:
        control_ids = [
            "smcnr_se_2st_amp",
            "fan_smc_pin_3",
            "leung_nmcf_pin_3",
            "alfio_raffc_pin_3",
            "sau_cfcc_pin_3",
        ]
        cases = []
        results = []
        for index, design_id in enumerate(control_ids, start=1):
            evidence = self.repo_root / "controls" / design_id
            evidence.mkdir(parents=True)
            source = evidence / "source.sp"
            source.write_text(f"* {design_id}\n", encoding="utf-8")
            cases.append(
                {
                    "design_id": design_id,
                    "source_case_dir": str(evidence),
                    "source_config": str(source),
                }
            )
            results.append(
                {
                    "design_id": design_id,
                    "runtime_contract_status": "pass",
                    "drc_count": 0,
                    "connectivity_lvs_match": True,
                    "pex_caps": 30 + index,
                    "pex_total_cap_ff": float(100 + index),
                    "raw_pex_sha256": f"hash-{index}",
                    "result_dir": f"results/{design_id}",
                }
            )
        self.homogeneous_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "homogeneous_pex_baseline.v1",
                    "runtime_contract": {"magic_version": "8.3.637"},
                    "cases": cases,
                    "execution_results": results,
                }
            ),
            encoding="utf-8",
        )

    def _write_candidate(self, candidate: Path, *, design_id: str, raw_pex: bool) -> None:
        layout = candidate / "layout"
        case = candidate / "case"
        layout.mkdir(parents=True)
        case.mkdir()
        (candidate / "state.json").write_text(
            json.dumps(
                {
                    "candidate_id": "cand_0001",
                    "design_id": design_id,
                    "closure_level": "L4_pex_extracted",
                    "verification_scope": "mos_only_projection",
                    "values": {"m": 4},
                }
            ),
            encoding="utf-8",
        )
        (layout / "summary.md").write_text(
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| DRC_COUNT | 0 |\n"
            "| CONNECTIVITY_LVS_MATCH | yes |\n"
            "| PEX_CAPS | 12 |\n"
            "| PEX_TOTAL_CAP_FF | 42.5 |\n",
            encoding="utf-8",
        )
        if raw_pex:
            (layout / f"{design_id}_extracted.raw.spice").write_text(
                "C0 vout gnda 42.5f\n", encoding="utf-8"
            )
        (case / f"{design_id}_cand_0001.layout_mos_only.sp").write_text(
            f".subckt {design_id} gnda vdda vinn vinp vout\n.ends\n",
            encoding="utf-8",
        )


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
