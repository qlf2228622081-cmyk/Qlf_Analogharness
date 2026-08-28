#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.analog_harness.config import HarnessConfig, load_harness_config
from tools.analog_harness.legalizer import SizingLegalizer
from tools.analog_harness.spice import (
    SpiceCandidateCompiler,
    rewrite_global_params,
    rewrite_instance_params,
)


class ConfigLegalizerSpiceTest(unittest.TestCase):

    def test_rewrite_global_params_updates_and_inserts_symbolic_values(self):
        source = ".param WIDTH=1 CURRENT=20u\n.subckt demo a b\nR0 a b 1k\n.ends demo\n"
        rewritten = rewrite_global_params(
            source,
            {
                "width": (2.5, "u"),
                "CURRENT": (40, "u"),
                "COMP": (5, "p"),
            },
        )
        self.assertIn("WIDTH=2.5u", rewritten)
        self.assertIn("CURRENT=40u", rewritten)
        self.assertIn(".param COMP=5p\n.subckt", rewritten)
    def test_run_dir_allows_environment_override_for_isolated_smoke_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            configured = root / "configured-runs"
            overridden = root / "isolated-smoke-runs"
            config = HarnessConfig(
                path=root / "harness.yaml",
                data={"paths": {"runs_dir": str(configured)}},
                repo_root=root,
            )

            with patch.dict(os.environ, {"ANALOG_HARNESS_RUNS_DIR": str(overridden)}):
                self.assertEqual(config.run_dir, overridden)

    def test_analog_gym_root_prefers_yaml_then_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            yaml_root = root / "yaml-AnalogGym-Opt"
            env_root = root / "env-AnalogGym-Opt"
            data = {"paths": {"analog_gym_root": str(yaml_root)}}
            config = HarnessConfig(path=root / "harness.yaml", data=data, repo_root=root)

            with patch.dict(os.environ, {"ANALOG_GYM_ROOT": str(env_root)}):
                self.assertEqual(config.analog_gym_root, yaml_root)
                del data["paths"]["analog_gym_root"]
                self.assertEqual(config.analog_gym_root, env_root)

    def test_default_config_uses_external_analoggym_and_sky130_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            analog_gym_root = root / "AnalogGym-Opt"
            sky130a = root / "sky130A"

            with patch.dict(
                os.environ,
                {"ANALOG_GYM_ROOT": str(analog_gym_root), "SKY130A": str(sky130a)},
            ):
                config = load_harness_config("tools/analog_harness/configs/smcnr_se_2st_amp.yaml")

                self.assertEqual(config.analog_gym_root, analog_gym_root)
                self.assertEqual(config.resolve_path(config.data["layout"]["sky130a"]), sky130a)
                self.assertEqual(
                    config.resolve_path(config.data["simulation"]["sky130_model_lib"]),
                    sky130a / "libs.tech/ngspice/sky130.lib.spice",
                )

    def test_default_config_loads_and_legalizes_initial_action(self) -> None:
        config = load_harness_config("tools/analog_harness/configs/smcnr_se_2st_amp.yaml")
        legalizer = SizingLegalizer(config.variables)

        values = legalizer.legalize_normalized(legalizer.initial_normalized())

        self.assertEqual(legalizer.action_dim, len(config.variables))
        self.assertEqual(values["diff_pair_w"], 7.52)
        self.assertEqual(values["second_stage_pmos_multi"], 10)
        self.assertIn("xm0", legalizer.device_assignments(values))

    def test_rewrite_instance_params_updates_grouped_devices(self) -> None:
        source = (
            ".subckt amp vdd vss in out\n"
            "xm0 out in vss vss nch_mac l=1u w=2u multi=1 nf=1\n"
            "xm1 out in vdd vdd pch_mac l=1u w=2u multi=1 nf=1\n"
            ".ends amp\n"
        )
        rewritten = rewrite_instance_params(
            source,
            {"xm0": {"w": 3.25, "multi": 4}},
            {("xm0", "w"): "u"},
        )

        self.assertIn("xm0 out in vss vss nch_mac l=1u w=3.25u multi=4 nf=1", rewritten)
        self.assertIn("xm1 out in vdd vdd", rewritten)

    def test_compile_writes_candidate_netlist_and_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "source.sp"
            source.write_text(
                ".subckt amp vdd vss in out\n"
                "xm0 out in vss vss nch_mac l=1u w=2u multi=1 nf=1\n"
                ".ends amp\n",
                encoding="utf-8",
            )
            tech = root / "tech"
            tech.mkdir()
            for name in ("sky130.techfile", "sky130.techfile.simple", "sky130.lef"):
                (tech / name).write_text("", encoding="utf-8")
            source_config = root / "source.json"
            source_config.write_text(
                json.dumps(
                    {
                        "hspice_netlist": "source.sp",
                        "techfile": "tech/sky130.techfile",
                        "simple_tech_file": "tech/sky130.techfile.simple",
                        "lef": "tech/sky130.lef",
                    }
                ),
                encoding="utf-8",
            )
            harness_config = root / "harness.yaml"
            harness_config.write_text(
                f"""
design_id: test_amp
top_cell: amp
paths:
  source_netlist: {source}
  source_config: {source_config}
  runs_dir: {root / "runs"}
ports: {{vdd: vdd, vss: vss, output: out}}
layout:
  magical_config_overrides:
    signalAnalogWireWidthTable: [[0, 0.1], [160, 0.2]]
    resultDir: ignored-by-compiler
sizing_variables:
  - {{name: m0_w, kind: device, instances: [xm0], param: w, min: 1, max: 4, init: 2, step: 0.5, unit: u}}
""",
                encoding="utf-8",
            )
            config = load_harness_config(harness_config)
            legalizer = SizingLegalizer(config.variables)
            compiled = SpiceCandidateCompiler(config, legalizer).compile(
                "cand_0001",
                {"m0_w": 3.0},
                [0.0],
            )

            self.assertIn("w=3u", compiled.netlist_path.read_text(encoding="utf-8"))
            generated_config = json.loads(compiled.config_path.read_text(encoding="utf-8"))
            self.assertEqual(generated_config["hspice_netlist"], "amp_cand_0001.sp")
            self.assertEqual(generated_config["resultDir"], "./")
            self.assertEqual(
                generated_config["signalAnalogWireWidthTable"],
                [[0, 0.1], [160, 0.2]],
            )

    def test_compile_preserves_spectre_config_kind_for_ota(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            source = root / "ota.sp"
            source.write_text(
                "subckt ota VINP VINM IB VDD VOUT GND\n"
                "M1 (VOUT VINP GND GND) sky130_fd_pr__nfet_01v8 l=150n w=1u\n"
                "ends ota\n",
                encoding="utf-8",
            )
            source_config = root / "ota.json"
            source_config.write_text(
                json.dumps({"spectre_netlist": "ota.sp", "resultDir": "./"}),
                encoding="utf-8",
            )
            harness = root / "harness.yaml"
            harness.write_text(
                f"""
design_id: ota
top_cell: ota
paths:
  source_netlist: {source}
  source_config: {source_config}
  runs_dir: {root / 'runs'}
ports: {{vdd: VDD, vss: GND, inputs: [VINM, VINP], bias: IB, output: VOUT}}
sizing_variables:
  - {{name: input_w, kind: device, instances: [m1], param: w, min: 0.42, max: 4, init: 1, step: 0.02, unit: u}}
""",
                encoding="utf-8",
            )
            config = load_harness_config(harness)
            legalizer = SizingLegalizer(config.variables)
            compiled = SpiceCandidateCompiler(config, legalizer).compile(
                "cand_0001",
                {"input_w": 1.2},
                [0.0],
            )

            generated = json.loads(compiled.config_path.read_text(encoding="utf-8"))
            self.assertEqual(generated["spectre_netlist"], "ota_cand_0001.sp")
            self.assertNotIn("hspice_netlist", generated)


if __name__ == "__main__":
    unittest.main()
