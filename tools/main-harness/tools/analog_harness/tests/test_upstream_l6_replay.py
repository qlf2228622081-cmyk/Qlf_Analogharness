from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.upstream_l6_replay import (
    TARGET_COMMIT,
    build_upstream_l6_execution_plan,
    build_upstream_l6_inventory,
    publish_upstream_l6_registry,
    write_replay_inventory,
)


class UpstreamL6ReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.repo_root = Path(self._temporary.name) / "repo"
        self.repo_root.mkdir()
        self.homogeneous_manifest = (
            self.repo_root
            / "generated/analog_harness/parasitic_modeling/homogeneous_pex_baseline_v1/baseline_manifest.json"
        )
        self._write_source_fixture()

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def test_inventory_requires_exactly_eleven_published_l6_baselines(self) -> None:
        inventory = build_upstream_l6_inventory(
            self.repo_root,
            self.homogeneous_manifest,
        )

        expected_ids = {
            "smcnr_se_2st_amp",
            "fan_smc_pin_3",
            "leung_nmcf_pin_3",
            "alfio_raffc_pin_3",
            "sau_cfcc_pin_3",
            "ramos_pfc_pin_3",
            "leung_dfcfc1_pin_3",
            "leung_dfcfc2_pin_3",
            "hoilee_affc_pin_3",
            "peng_acbc_pin_3",
            "yan_az_pin_3",
        }
        records = inventory["baselines"]
        self.assertEqual({record["design_id"] for record in records}, expected_ids)
        self.assertEqual(inventory["source_commit"], TARGET_COMMIT)
        self.assertEqual(
            inventory["counts"],
            {"baselines": 11, "exact_candidate_physical": 6, "fixed_gds_reextract": 5},
        )
        self.assertTrue(all(record["closure_level"] == "L6_post_layout_pvt" for record in records))
        self.assertTrue(all(len(record["source_state_sha256"]) == 64 for record in records))
        self.assertTrue(all(len(record["values_sha256"]) == 64 for record in records))
        self.assertTrue(
            all(record["verification_scope"] == "mos_only_projection + hybrid passive overlay" for record in records)
        )

        by_id = {record["design_id"]: record for record in records}
        self.assertEqual(by_id["smcnr_se_2st_amp"]["replay_method"], "fixed_gds_reextract")
        self.assertIn("reextraction_input_sha256", by_id["smcnr_se_2st_amp"])
        self.assertEqual(by_id["ramos_pfc_pin_3"]["replay_method"], "exact_candidate_physical")
        self.assertEqual(by_id["ramos_pfc_pin_3"]["source_candidate_id"], "cand_0013")
        self.assertEqual(by_id["yan_az_pin_3"]["source_candidate_id"], "cand_0003")
        self.assertIn("stage3_config_sha256", by_id["ramos_pfc_pin_3"])

    def test_writer_emits_machine_and_human_inventory(self) -> None:
        inventory = build_upstream_l6_inventory(
            self.repo_root,
            self.homogeneous_manifest,
        )
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            write_replay_inventory(inventory, output_root)

            manifest = (output_root / "replay_manifest.json").read_text(encoding="utf-8")
            report = (output_root / "replay_plan.md").read_text(encoding="utf-8")

        self.assertIn('"baselines": 11', manifest)
        self.assertIn("ramos_pfc_pin_3", report)
        self.assertIn("fixed_gds_reextract", report)
        self.assertIn("exact_candidate_physical", report)

    def test_execution_plan_reextracts_five_and_promotes_six_exact_states(self) -> None:
        inventory = build_upstream_l6_inventory(
            self.repo_root,
            self.homogeneous_manifest,
        )
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            plan = build_upstream_l6_execution_plan(
                inventory,
                self.repo_root,
                output_root,
                timeout_seconds=1800,
            )
            ramos = next(record for record in plan["runs"] if record["design_id"] == "ramos_pfc_pin_3")
            smcnr = next(record for record in plan["runs"] if record["design_id"] == "smcnr_se_2st_amp")
            ramos_config = yaml.safe_load(Path(ramos["config_path"]).read_text(encoding="utf-8"))

        self.assertEqual(
            plan["counts"],
            {"planned": 11, "exact_candidate_physical": 6, "fixed_gds_reextract": 5},
        )
        self.assertEqual(ramos["replay_method"], "exact_candidate_physical")
        self.assertIn("promote-source-candidate", ramos["argv"])
        self.assertIn("--skip-sim", ramos["argv"])
        self.assertIn("cand_0013/state.json", " ".join(ramos["argv"]))
        self.assertEqual(ramos_config["layout"]["required_magic_version"], "8.3.637")
        self.assertEqual(
            ramos_config["layout"]["magical_config_overrides"]["signalAnalogWireWidthTable"],
            [[0, 0.1]],
        )
        self.assertEqual(smcnr["replay_method"], "fixed_gds_reextract")
        self.assertIn("tools.sky130_adapter.reextract_existing_gds", smcnr["argv"])
        self.assertEqual(smcnr["timeout_seconds"], 1800)

    def test_publisher_accepts_only_eleven_complete_runtime_drc_lvs_pex_records(self) -> None:
        replay_root = (
            self.repo_root
            / "generated/analog_harness/parasitic_modeling/upstream_c19_l6_replay_v1"
        )
        inventory = build_upstream_l6_inventory(
            self.repo_root,
            self.homogeneous_manifest,
        )
        execution = self._write_completed_replay_fixture(inventory, replay_root)

        registry = publish_upstream_l6_registry(
            inventory,
            execution,
            self.repo_root,
            replay_root,
        )

        self.assertEqual(registry["counts"], {"accepted": 11, "rejected": 0})
        self.assertEqual(len({record["sample_id"] for record in registry["accepted"]}), 11)
        self.assertTrue(all(record["runtime_contract_status"] == "pass" for record in registry["accepted"]))
        self.assertTrue(all(record["drc_count"] == 0 for record in registry["accepted"]))
        self.assertTrue(all(record["connectivity_lvs_match"] is True for record in registry["accepted"]))
        self.assertTrue(all(record["pex_caps"] > 0 for record in registry["accepted"]))
        self.assertTrue(all(len(record["raw_pex_sha256"]) == 64 for record in registry["accepted"]))
        self.assertTrue(all(record["pex_caps_delta"] == 0 for record in registry["accepted"]))
        self.assertTrue(all(record["pex_total_cap_ff_delta"] == 0.0 for record in registry["accepted"]))
        self.assertTrue((replay_root / "accepted_registry.json").is_file())
        self.assertTrue((replay_root / "rejected_registry.json").is_file())
        self.assertTrue((replay_root / "reproduction_report.md").is_file())

    def _write_source_fixture(self) -> None:
        states = {
            "smcnr_se_2st_amp": ("cand_0001", "generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/state.json"),
            "fan_smc_pin_3": ("cand_0008", "generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/state.json"),
            "leung_nmcf_pin_3": ("cand_0002", "generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/state.json"),
            "alfio_raffc_pin_3": ("cand_0001", "generated/analog_harness/stage3_amplifier_coverage_v1/a/alfio_raffc_pin_3/cand_0001/state.json"),
            "sau_cfcc_pin_3": ("cand_0006", "generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3/cand_0006/state.json"),
            "ramos_pfc_pin_3": ("cand_0013", "generated/analog_harness/stage3_amplifier_coverage_v1/a/ramos_pfc_pin_3/cand_0013/state.json"),
            "leung_dfcfc1_pin_3": ("cand_0004", "generated/analog_harness/stage3_amplifier_coverage_v1/a/leung_dfcfc1_pin_3/cand_0004/state.json"),
            "leung_dfcfc2_pin_3": ("cand_0005", "generated/analog_harness/stage3_amplifier_coverage_v1/a/leung_dfcfc2_pin_3/cand_0005/state.json"),
            "hoilee_affc_pin_3": ("cand_0003", "generated/analog_harness/stage3_amplifier_coverage_v1/a/hoilee_affc_pin_3/cand_0003/state.json"),
            "peng_acbc_pin_3": ("cand_0003", "generated/analog_harness/stage3_amplifier_coverage_v1/a/peng_acbc_pin_3/cand_0003/state.json"),
            "yan_az_pin_3": ("cand_0003", "generated/analog_harness/stage3_amplifier_coverage_v1/c/yan_az_pin_3/cand_0003/state.json"),
        }
        fixed_ids = list(states)[:5]
        cases = []
        results = []
        for index, (design_id, (candidate_id, relative_state)) in enumerate(states.items(), start=1):
            pex_caps = 100 + index
            pex_total = 200.0 + index
            state_path = self.repo_root / relative_state
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(
                json.dumps(
                    {
                        "candidate_id": candidate_id,
                        "design_id": design_id,
                        "top_cell": design_id,
                        "closure_level": "L6_post_layout_pvt",
                        "values": {"width": float(index)},
                        "evidence": [
                            {
                                "stage": "layout_verification",
                                "status": "pass",
                                "metrics": {
                                    "drc_count": 0,
                                    "lvs_match": "yes",
                                    "pex_caps": pex_caps,
                                    "pex_total_cap_ff": pex_total,
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            if design_id in fixed_ids:
                source_case = self.repo_root / "fixed_sources" / design_id
                source_case.mkdir(parents=True)
                source_config = source_case / f"{design_id}.json"
                source_config.write_text("{}\n", encoding="utf-8")
                cases.append(
                    {
                        "design_id": design_id,
                        "top_cell": design_id,
                        "source_case_dir": str(source_case.relative_to(self.repo_root)),
                        "source_config": str(source_config.relative_to(self.repo_root)),
                        "vdd": "vdda",
                        "vss": "gnda",
                        "output_node": "vout",
                    }
                )
                results.append(
                    {
                        "design_id": design_id,
                        "runtime_contract_status": "pass",
                        "drc_count": 0,
                        "connectivity_lvs_match": True,
                        "pex_caps": pex_caps,
                        "pex_total_cap_ff": pex_total,
                    }
                )
                packet = self.homogeneous_manifest.parent / "staged_inputs" / design_id / "reextraction_input.json"
                packet.parent.mkdir(parents=True, exist_ok=True)
                packet.write_text(json.dumps({"top_cell": design_id}), encoding="utf-8")
            else:
                config = (
                    self.repo_root
                    / "generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs"
                    / f"{design_id}.yaml"
                )
                config.parent.mkdir(parents=True, exist_ok=True)
                overrides = {"signalAnalogWireWidthTable": [[0, 0.1]]} if design_id == "ramos_pfc_pin_3" else {}
                config.write_text(
                    yaml.safe_dump(
                        {
                            "design_id": design_id,
                            "paths": {"runs_dir": "old"},
                            "layout": {
                                "required_magic_version": "8.3.637",
                                "magical_config_overrides": overrides,
                            },
                        },
                        sort_keys=False,
                    ),
                    encoding="utf-8",
                )
        self.homogeneous_manifest.parent.mkdir(parents=True, exist_ok=True)
        self.homogeneous_manifest.write_text(
            json.dumps({"cases": cases, "execution_results": results}),
            encoding="utf-8",
        )

    def _write_completed_replay_fixture(
        self,
        inventory: dict[str, object],
        replay_root: Path,
    ) -> dict[str, object]:
        runs = []
        for baseline in inventory["baselines"]:  # type: ignore[index]
            design_id = baseline["design_id"]
            historical = (
                baseline["historical_reextraction_result"]
                if baseline["replay_method"] == "fixed_gds_reextract"
                else baseline["historical_physical_evidence"]
            )
            pex_caps = historical["pex_caps"]
            pex_total = historical["pex_total_cap_ff"]
            if baseline["replay_method"] == "fixed_gds_reextract":
                result = replay_root / "cases" / design_id / "result"
                result.mkdir(parents=True, exist_ok=True)
                (result / "summary.md").write_text(
                    "| Field | Value |\n| --- | --- |\n"
                    f"| DRC_COUNT | 0 |\n| CONNECTIVITY_LVS_MATCH | yes |\n"
                    f"| PEX_CAPS | {pex_caps} |\n| PEX_TOTAL_CAP_FF | {pex_total} fF |\n",
                    encoding="utf-8",
                )
                (result / f"{design_id}_extracted.raw.spice").write_text("C0 a b 1f\n", encoding="utf-8")
                (result / "magic_pex_runtime_contract.json").write_text(
                    json.dumps({"status": "pass"}), encoding="utf-8"
                )
            else:
                candidate = replay_root / "cases" / design_id / "cand_0001"
                layout = candidate / "layout"
                layout.mkdir(parents=True, exist_ok=True)
                raw_pex = layout / f"{design_id}_extracted.raw.spice"
                raw_pex.write_text("C0 a b 1f\n", encoding="utf-8")
                (layout / "magic_pex_runtime_contract.json").write_text(
                    json.dumps({"status": "pass"}), encoding="utf-8"
                )
                source_state = json.loads((self.repo_root / baseline["source_state"]).read_text(encoding="utf-8"))
                (candidate / "state.json").write_text(
                    json.dumps(
                        {
                            "candidate_id": "cand_0001",
                            "design_id": design_id,
                            "closure_level": "L4_layout_verified_mos_only",
                            "values": source_state["values"],
                            "optimizer_metadata": {"source_candidate": baseline["source_candidate_id"]},
                            "evidence": [
                                {
                                    "stage": "layout_verification",
                                    "status": "pass",
                                    "metrics": {
                                        "drc_count": 0,
                                        "lvs_match": "yes",
                                        "pex_caps": pex_caps,
                                        "pex_total_cap_ff": pex_total,
                                    },
                                    "artifacts": {"raw_extracted_netlist": str(raw_pex)},
                                }
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
            runs.append({"design_id": design_id, "status": "completed", "returncode": 0})
        execution = {"runs": runs, "counts": {"runs": 11, "completed": 11}}
        replay_root.mkdir(parents=True, exist_ok=True)
        (replay_root / "execution_manifest.json").write_text(json.dumps(execution), encoding="utf-8")
        return execution


if __name__ == "__main__":
    unittest.main()
