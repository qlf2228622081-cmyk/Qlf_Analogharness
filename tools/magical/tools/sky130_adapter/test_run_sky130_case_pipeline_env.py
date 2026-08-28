#!/usr/bin/env python3
"""Static safety tests for Sky130 pipeline environment selection."""

from __future__ import annotations

import unittest
from pathlib import Path


SCRIPT = Path("tools/sky130_adapter/run_sky130_case_pipeline.sh")


class RunSky130CasePipelineEnvTest(unittest.TestCase):
    def test_pipeline_prefers_iot_magic_wrapper_and_checks_minimum_magic_version(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn("IOT_ENV_SCRIPT", text)
        self.assertIn("magical_sky130_env.sh", text)
        self.assertIn("IOT_ENV_BIN", text)
        self.assertIn("scripts/env/bin", text)
        self.assertIn("version_ge", text)
        self.assertIn("magic --version", text)
        self.assertIn("8.3.411", text)
        self.assertIn("Magic version", text)

    def test_pipeline_preserves_detailed_summary_when_late_stage_fails(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn('if [[ -f "$SUMMARY" ]]', text)
        self.assertIn("## FAILURE", text)
        self.assertIn("FAILED_STAGE", text)

    def test_pipeline_marks_power_and_ground_roles_in_pex_summary(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn('--net-role "$VDD_NET=power"', text)
        self.assertIn('--net-role "$VSS_NET=ground"', text)

    def test_pipeline_generates_route_and_lvs_decomposition_diagnostics(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn("MAGICAL_ROUTE_REPORT", text)
        self.assertIn("analyze_magical_route_log.py", text)
        self.assertIn("LVS_DECOMPOSITION_JSON", text)
        self.assertIn("diagnose_lvs_decomposition.py", text)
        self.assertIn("--lvs-decomposition", text)
        self.assertIn("--magic-ext", text)
        self.assertIn("MAGICAL_GR", text)
        self.assertIn("--magical-run-log", text)
        self.assertIn("--magical-gr", text)
        self.assertIn("MAGICAL_RUN_LOG_SNAPSHOT", text)
        self.assertIn('cp "$MAGICAL_RUN_LOG" "$MAGICAL_RUN_LOG_SNAPSHOT"', text)
        self.assertIn('--magical-run-log "$MAGICAL_RUN_LOG_SNAPSHOT"', text)
        self.assertIn("PSUB_GEOMETRY_JSON", text)
        self.assertIn("diagnose_psub_substrate_geometry.py", text)
        self.assertIn("--psub-geometry", text)
        self.assertIn("LAYOUT_SEMANTIC_PATH_JSON", text)
        self.assertIn("summarize_layout_semantic_path.py", text)
        self.assertIn("--path-key psub_to_vdd_path", text)
        self.assertIn("MOS_LAYER_COVERAGE_JSON", text)
        self.assertIn("diagnose_mos_layer_coverage.py", text)
        self.assertIn("TAP_BODY_CONNECTIONS_JSON", text)
        self.assertIn("diagnose_tap_body_connections.py", text)
        self.assertIn("EXTRACTED_DEVICE_MAPPING_JSON", text)
        self.assertIn("diagnose_extracted_device_mapping.py", text)
        self.assertIn("--extracted-device-mapping", text)
        self.assertIn("NWELL_BODY_DOMAINS_JSON", text)
        self.assertIn("diagnose_nwell_body_domains.py", text)
        self.assertIn("VDD_VSS_TRACE_JSON", text)
        self.assertIn("VDD_VSS_NO_DIFF_TRACE_JSON", text)
        self.assertIn("trace_gds_pin_connection.py", text)
        self.assertIn("--exclude-name diff.drawing", text)
        self.assertIn("LAYOUT_ELECTRICAL_SEMANTICS_JSON", text)
        self.assertIn("--layout-electrical-semantics", text)

        psub_start = text.index("diagnose_psub_substrate_geometry.py")
        psub_end = text.index("route_sky130_layer_mapping_args", psub_start)
        psub_block = text[psub_start:psub_end]
        self.assertIn('psub_device_mapping_args=(--device-mapping "$EXTRACTED_DEVICE_MAPPING_JSON")', text)
        self.assertIn('"${psub_device_mapping_args[@]}"', psub_block)

    def test_pipeline_uses_center_pin_markers_for_magic_extraction(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn("--pin-box-mode", text)
        self.assertIn("center", text)
        self.assertIn("--center-marker-width", text)
        self.assertIn("--center-marker-height", text)

    def test_pipeline_splits_tap_like_diffusion_before_magic_extraction(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")

        self.assertIn("TAP_SPLIT_REPORT", text)
        self.assertIn("SKY130_TAP_SPLIT_GDS", text)
        self.assertIn("split_sky130_tap_from_diff.py", text)
        self.assertIn('--input-gds "$SKY130_TAP_SPLIT_GDS"', text)


if __name__ == "__main__":
    unittest.main()
