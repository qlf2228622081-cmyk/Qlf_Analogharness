#!/usr/bin/env python3
"""Tests for generic Sky130 case pipeline helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.sky130_adapter.sky130_case_pipeline_helpers import (
    check_power_nets,
    normalize_config_layout_paths,
    subckt_ports,
)


class Sky130CasePipelineHelpersTest(unittest.TestCase):
    def test_check_power_nets_accepts_explicit_vdd_vss_arrays(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Path(tmpdir) / "case.json"
            config.write_text(
                '{"vddNetNames": ["VDD"], "vssNetNames": ["GND"]}\n',
                encoding="utf-8",
            )

            result = check_power_nets(config, "VDD", "GND")

        self.assertEqual(result.vdd_present, True)
        self.assertEqual(result.vss_present, True)
        self.assertEqual(result.missing, [])

    def test_check_power_nets_reports_missing_net(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Path(tmpdir) / "case.json"
            config.write_text(
                '{"vddNetNames": ["VDD"], "vssNetNames": []}\n',
                encoding="utf-8",
            )

            result = check_power_nets(config, "VDD", "GND")

        self.assertEqual(result.vdd_present, True)
        self.assertEqual(result.vss_present, False)
        self.assertEqual(result.missing, ["GND"])

    def test_subckt_ports_extracts_raw_magic_ports(self) -> None:
        ports = subckt_ports(".subckt ota_core_flat VINP VINM IB VDD VOUT GND")

        self.assertEqual(ports, "VINP VINM IB VDD VOUT GND")

    def test_normalize_config_layout_paths_rewrites_example_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            sky130_dir = repo_root / "examples/sky130PDK"
            sky130_dir.mkdir(parents=True)
            (sky130_dir / "sky130.techfile").write_text("", encoding="utf-8")
            (sky130_dir / "sky130.techfile.simple").write_text("", encoding="utf-8")
            (sky130_dir / "sky130.lef").write_text("", encoding="utf-8")
            case_dir = repo_root / "generated/demo/case_work"
            case_dir.mkdir(parents=True)
            config = case_dir / "case.json"
            config.write_text(
                (
                    "{\n"
                    '  "techfile": "../sky130PDK/sky130.techfile",\n'
                    '  "simple_tech_file": "../sky130PDK/sky130.techfile.simple",\n'
                    '  "lef": "../sky130PDK/sky130.lef"\n'
                    "}\n"
                ),
                encoding="utf-8",
            )

            changed = normalize_config_layout_paths(config, repo_root)
            normalized = config.read_text(encoding="utf-8")

        self.assertTrue(changed)
        self.assertIn('"techfile": "../../../examples/sky130PDK/sky130.techfile"', normalized)
        self.assertIn(
            '"simple_tech_file": "../../../examples/sky130PDK/sky130.techfile.simple"',
            normalized,
        )
        self.assertIn('"lef": "../../../examples/sky130PDK/sky130.lef"', normalized)

    def test_normalize_config_layout_paths_preserves_existing_repo_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            sky130_dir = repo_root / "examples/sky130PDK"
            sky130_dir.mkdir(parents=True)
            (sky130_dir / "sky130.techfile").write_text("", encoding="utf-8")
            (sky130_dir / "sky130.techfile.simple").write_text("", encoding="utf-8")
            (sky130_dir / "sky130.lef").write_text("", encoding="utf-8")
            case_dir = repo_root / "generated/demo/case_work"
            case_dir.mkdir(parents=True)
            config = case_dir / "case.json"
            original = (
                "{\n"
                '  "techfile": "../../../examples/sky130PDK/sky130.techfile",\n'
                '  "simple_tech_file": "../../../examples/sky130PDK/sky130.techfile.simple",\n'
                '  "lef": "../../../examples/sky130PDK/sky130.lef"\n'
                "}\n"
            )
            config.write_text(original, encoding="utf-8")

            changed = normalize_config_layout_paths(config, repo_root)
            normalized = config.read_text(encoding="utf-8")

        self.assertFalse(changed)
        self.assertEqual(normalized, original)


if __name__ == "__main__":
    unittest.main()
