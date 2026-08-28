#!/usr/bin/env python3
"""Tests for safe staging before a Sky130 existing-GDS re-extraction."""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.sky130_adapter import reextract_existing_gds as reextract


class StageExistingMagicalCaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.source_case = self.root / "source_case"
        self.source_case.mkdir()
        self.top = "SMCNR_SE_2st_AMP"
        (self.source_case / f"{self.top}.route.gds").write_bytes(b"route-gds")
        (self.source_case / f"{self.top}.ioPin").write_text("io-pin\n", encoding="utf-8")
        (self.source_case / f"{self.top}.gr").write_text("gr\n", encoding="utf-8")
        (self.source_case / "design.sp").write_text(
            ".subckt SMCNR_SE_2st_AMP VDD VSS\n.ends\n", encoding="utf-8"
        )
        self.source_config = self.source_case / "case.json"
        self.source_config.write_text(
            json.dumps({"hspice_netlist": "design.sp", "vddNetNames": ["VDD"], "vssNetNames": ["VSS"]}),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_stages_required_inputs_and_records_source_hashes(self) -> None:
        target = self.root / "audit_case"

        staged = reextract.stage_existing_magical_case(
            source_case_dir=self.source_case,
            source_config=self.source_config,
            out_case_dir=target,
            top_cell=self.top,
        )

        self.assertEqual(staged.case_dir, target)
        self.assertEqual((target / f"{self.top}.route.gds").read_bytes(), b"route-gds")
        self.assertEqual((target / f"{self.top}.ioPin").read_text(encoding="utf-8"), "io-pin\n")
        self.assertEqual((target / f"{self.top}.gr").read_text(encoding="utf-8"), "gr\n")
        self.assertEqual((target / "design.sp").read_text(encoding="utf-8"), ".subckt SMCNR_SE_2st_AMP VDD VSS\n.ends\n")
        self.assertEqual(json.loads(staged.config.read_text(encoding="utf-8"))["hspice_netlist"], "design.sp")

        provenance = json.loads((target / "reextraction_input.json").read_text(encoding="utf-8"))
        self.assertEqual(provenance["top_cell"], self.top)
        self.assertEqual(
            provenance["source_sha256"]["route_gds"],
            hashlib.sha256(b"route-gds").hexdigest(),
        )
        self.assertEqual(provenance["source_sha256"]["netlist"], hashlib.sha256((self.source_case / "design.sp").read_bytes()).hexdigest())

    def test_refuses_nonempty_target_without_touching_source(self) -> None:
        target = self.root / "audit_case"
        target.mkdir()
        (target / "keep.txt").write_text("do not overwrite\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "nonempty"):
            reextract.stage_existing_magical_case(
                source_case_dir=self.source_case,
                source_config=self.source_config,
                out_case_dir=target,
                top_cell=self.top,
            )

        self.assertEqual((self.source_case / f"{self.top}.route.gds").read_bytes(), b"route-gds")

    def test_builds_shell_command_that_explicitly_reuses_staged_geometry(self) -> None:
        staged = reextract.stage_existing_magical_case(
            source_case_dir=self.source_case,
            source_config=self.source_config,
            out_case_dir=self.root / "audit_case",
            top_cell=self.top,
        )

        command = reextract.build_reextraction_command(
            staged=staged,
            out_dir=self.root / "audit_output",
            case_name="smcnr_historic_gds_current_env",
            top_cell=self.top,
            vdd="VDD",
            vss="VSS",
            output_node="VOUT",
        )

        self.assertEqual(command[0], str(reextract.SHELL_PIPELINE))
        self.assertEqual(command[command.index("--reuse-existing-magical") + 1], "yes")
        self.assertEqual(command[command.index("--case-dir") + 1], str(staged.case_dir))
        self.assertEqual(command[command.index("--config") + 1], str(staged.config))
        self.assertEqual(command[command.index("--magical-netlist") + 1], str(staged.netlist))
        self.assertEqual(command[command.index("--output-node") + 1], "VOUT")

    def test_runs_the_existing_shell_pipeline_from_repository_root(self) -> None:
        staged = reextract.stage_existing_magical_case(
            source_case_dir=self.source_case,
            source_config=self.source_config,
            out_case_dir=self.root / "audit_case",
            top_cell=self.top,
        )
        command = ["pipeline", "--reuse-existing-magical", "yes"]

        with patch.object(reextract, "build_reextraction_command", return_value=command), patch.object(
            reextract.subprocess, "run", return_value=type("Result", (), {"returncode": 0})()
        ) as run:
            status = reextract.run_reextraction(
                staged=staged,
                out_dir=self.root / "audit_output",
                case_name="smcnr_historic_gds_current_env",
                top_cell=self.top,
                vdd="VDD",
                vss="VSS",
            )

        self.assertEqual(status, 0)
        self.assertEqual(run.call_args.args[0], command)
        self.assertEqual(run.call_args.kwargs["cwd"], reextract.REPO_ROOT)
        self.assertFalse(run.call_args.kwargs["check"])

    def test_main_stages_then_runs_with_cli_values(self) -> None:
        staged = reextract.StagedCase(
            case_dir=self.root / "audit_case",
            config=self.root / "audit_case" / "case.json",
            netlist=self.root / "audit_case" / "design.sp",
        )
        argv = [
            "reextract_existing_gds.py",
            "--source-case-dir", str(self.source_case),
            "--source-config", str(self.source_config),
            "--out-case-dir", str(self.root / "audit_case"),
            "--out-dir", str(self.root / "audit_output"),
            "--case-name", "smcnr_historic_gds_current_env",
            "--top-cell", self.top,
            "--vdd", "VDD",
            "--vss", "VSS",
            "--output-node", "VOUT",
        ]
        with patch("sys.argv", argv), patch.object(
            reextract, "stage_existing_magical_case", return_value=staged
        ) as stage, patch.object(reextract, "run_reextraction", return_value=0) as run:
            status = reextract.main()

        self.assertEqual(status, 0)
        self.assertEqual(stage.call_args.kwargs["top_cell"], self.top)
        self.assertEqual(run.call_args.kwargs["case_name"], "smcnr_historic_gds_current_env")
        self.assertEqual(run.call_args.kwargs["output_node"], "VOUT")


if __name__ == "__main__":
    unittest.main()
