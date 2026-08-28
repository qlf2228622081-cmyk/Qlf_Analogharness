from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.analog_harness.analoggym_grpo_manifest import (
    build_sizing_manifest_from_grpo_export,
    map_amp_dfcfc2_action_to_leung_dfcfc2_sizing,
    split_manifest_by_config_legality,
)


class AnalogGymGrpoManifestTest(unittest.TestCase):
    def test_maps_amp_dfcfc2_action_names_to_stage3_leung_dfcfc2_sizing(self) -> None:
        record = {
            "candidate_id": "amp_dfcfc2_grpo_smoke_seed42_step0001_design0002",
            "action_names": [
                "W_M0",
                "L_M0",
                "M_M0",
                "I_Ib",
                "M_C0",
                "M_C1",
            ],
            "action_real": [8.4, 0.5, 12, 0.00002, 10, 11],
            "action_normalized": [0.0, -1.0, -0.5, 0.3, -0.1, 0.0],
            "performance": {"dcgain": 111.0},
            "reward": -0.75,
            "pm_feasible": True,
        }

        mapped = map_amp_dfcfc2_action_to_leung_dfcfc2_sizing(record)

        self.assertEqual(mapped["values"]["mosfet_0_8_w_biascm_pmos"], 8.4)
        self.assertEqual(mapped["values"]["mosfet_0_8_l_biascm_pmos"], 0.5)
        self.assertEqual(mapped["values"]["mosfet_0_8_m_biascm_pmos"], 12)
        self.assertEqual(mapped["values"]["current_0_bias"], 20.0)
        self.assertEqual(mapped["values"]["capacitor_0"], 10.0)
        self.assertEqual(mapped["values"]["capacitor_1"], 11.0)
        self.assertEqual(mapped["units"]["current_0_bias"], "u")
        self.assertEqual(mapped["units"]["capacitor_0"], "p")
        self.assertEqual(mapped["action_names"][0], "mosfet_0_8_w_biascm_pmos")
        self.assertEqual(len(mapped["action_names"]), 6)

    def test_builds_replay_manifest_with_grpo_export_provenance(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        config = repo_root / "generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/leung_dfcfc2_pin_3.yaml"
        action_names = [
            "W_M0",
            "L_M0",
            "M_M0",
            "W_M8",
            "L_M8",
            "M_M8",
            "W_M10",
            "L_M10",
            "M_M10",
            "W_M11",
            "L_M11",
            "M_M11",
            "W_M12",
            "L_M12",
            "M_M12",
            "W_M18",
            "L_M18",
            "M_M18",
            "W_M23",
            "L_M23",
            "M_M23",
            "W_M25",
            "L_M25",
            "M_M25",
            "I_Ib",
            "M_C0",
            "M_C1",
        ]
        action_real = [
            1.0,
            1.0,
            4,
            1.1,
            1.2,
            5,
            1.3,
            1.4,
            6,
            1.5,
            1.6,
            7,
            1.7,
            1.8,
            120,
            1.9,
            2.0,
            8,
            2.1,
            2.2,
            9,
            2.3,
            2.4,
            10,
            0.000012,
            13,
            14,
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            export = tmp_path / "grpo.jsonl"
            export.write_text(
                json.dumps(
                    {
                        "candidate_id": "amp_dfcfc2_grpo_smoke_seed42_step0001_design0000",
                        "source": {"repo": "/repo", "seed": 42},
                        "action_names": action_names,
                        "action_real": action_real,
                        "action_normalized": [0.0] * 27,
                        "performance": {"dcgain": 120.0},
                        "reward": -0.75,
                        "pm_feasible": True,
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            manifest = build_sizing_manifest_from_grpo_export(
                export,
                config_path=config,
                family_id="leung_dfcfc2_pin_3__grpo_export",
                action_space_contract_id="leung_dfcfc2_pin_3.analoggym_action_space_v1",
            )

        self.assertEqual(manifest["schema_version"], "analog_harness.sizing_candidate_manifest.v1")
        self.assertEqual(manifest["design_id"], "leung_dfcfc2_pin_3")
        self.assertEqual(manifest["config"], str(config))
        self.assertEqual(manifest["action_space_contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")
        self.assertEqual(manifest["expected_flow"]["run_pex"], True)
        self.assertEqual(manifest["expected_flow"]["run_post_sim"], True)
        self.assertEqual(len(manifest["candidates"]), 1)
        candidate = manifest["candidates"][0]
        self.assertEqual(candidate["source_type"], "grpo_export")
        self.assertEqual(candidate["action_space_contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")
        self.assertEqual(candidate["sizing"]["values"]["mosfet_12_1_m_gmf2_pmos"], 120)
        self.assertEqual(candidate["sizing"]["values"]["current_0_bias"], 12.0)
        self.assertEqual(candidate["provenance"]["original_candidate_id"], "amp_dfcfc2_grpo_smoke_seed42_step0001_design0000")
        self.assertEqual(candidate["provenance"]["grpo_reward"], -0.75)
        self.assertEqual(candidate["provenance"]["action_space_contract_id"], "leung_dfcfc2_pin_3.analoggym_action_space_v1")

    def test_split_manifest_records_l0_invalid_sizing_without_clipping(self) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        config = repo_root / "generated/analog_harness/stage3_amplifier_coverage_v1/preflight/configs/leung_dfcfc2_pin_3.yaml"
        manifest = {
            "schema_version": "analog_harness.sizing_candidate_manifest.v1",
            "design_id": "leung_dfcfc2_pin_3",
            "family_id": "leung_dfcfc2_pin_3__grpo_export",
            "config": str(config),
            "candidates": [
                {
                    "candidate_id": "bad_m12",
                    "source_type": "grpo_export",
                    "sizing": {
                        "values": {"mosfet_12_1_m_gmf2_pmos": 257},
                        "units": {"mosfet_12_1_m_gmf2_pmos": "count"},
                    },
                    "provenance": {"original_candidate_id": "orig_bad"},
                },
                {
                    "candidate_id": "good_m12",
                    "source_type": "grpo_export",
                    "sizing": {
                        "values": {"mosfet_12_1_m_gmf2_pmos": 40},
                        "units": {"mosfet_12_1_m_gmf2_pmos": "count"},
                    },
                    "provenance": {"original_candidate_id": "orig_good"},
                },
            ],
        }

        split = split_manifest_by_config_legality(manifest, config)

        self.assertEqual(len(split["replayable_manifest"]["candidates"]), 1)
        self.assertEqual(split["replayable_manifest"]["candidates"][0]["candidate_id"], "good_m12")
        self.assertEqual(len(split["invalid_labels"]), 1)
        invalid = split["invalid_labels"][0]
        self.assertEqual(invalid["candidate_id"], "bad_m12")
        self.assertEqual(invalid["closure_level"], "L0_invalid_sizing_for_pcs_config")
        self.assertEqual(invalid["failure_stage"], "sizing_manifest_validation")
        self.assertIn("above max", invalid["failure_reason"])


if __name__ == "__main__":
    unittest.main()
