from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from tools.analog_harness.grpo_to_pcs_admission_runner import (
    CandidateRunPlan,
    PolicyProvenanceError,
    _stop_timeout_containers_for_run,
    _run_one_plan,
    build_admission_summary,
    load_environment_script,
    prepare_candidate_configs,
    run_admission_batch,
    validate_grpo_policy_provenance,
    validate_runtime_environment,
)


class GrpoToPcsAdmissionRunnerTest(unittest.TestCase):
    def test_grpo_policy_provenance_requires_trained_step300_by_default(self) -> None:
        """Production DFCFC2 PCS admission must not accept short update-policy GRPO pools."""

        short_pool = {
            "design_id": "leung_dfcfc2_pin_3",
            "family_id": "leung_dfcfc2_pin_3__grpo_export_20260828_v14_selected10_empirical_l6_range",
            "jobs": [{"candidate_id": "c0", "source_state": "states/c0.json"}],
        }
        with self.assertRaises(PolicyProvenanceError):
            validate_grpo_policy_provenance(short_pool)

        trained_pool = {
            "design_id": "leung_dfcfc2_pin_3",
            "family_id": "leung_dfcfc2_pin_3__grpo_trained_step300_pool100_20260825",
            "jobs": [{"candidate_id": "c0", "source_state": "states/c0.json"}],
        }
        report = validate_grpo_policy_provenance(trained_pool)

        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["trained_step"], 300)

    def test_timeout_container_cleanup_stops_only_matching_candidate_run(self) -> None:
        """Timeout cleanup stops a Docker container whose command targets this run only."""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "generated/batch/runs/c0"
            run_dir.mkdir(parents=True)
            listed = __import__("subprocess").CompletedProcess(
                [],
                0,
                stdout=(
                    "match\tpython /MAGICAL/generated/batch/runs/c0/case/run.py\n"
                    "other\tpython /MAGICAL/generated/batch/runs/c1/case/run.py\n"
                ),
                stderr="",
            )
            stopped = __import__("subprocess").CompletedProcess([], 0, stdout="match\n", stderr="")
            with patch(
                "tools.analog_harness.grpo_to_pcs_admission_runner.subprocess.run",
                side_effect=[listed, stopped],
            ) as run:
                container_ids = _stop_timeout_containers_for_run(
                    run_dir=run_dir,
                    repo_root=root,
                    environment={"PATH": os.environ["PATH"]},
                )

            self.assertEqual(container_ids, ["match"])
            self.assertEqual(run.call_args_list[1].args[0], ["docker", "stop", "--timeout", "60", "match"])

    def test_noninteractive_admission_child_receives_devnull_stdin(self) -> None:
        """A detached physical-flow child must not be stopped by terminal input."""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "logs").mkdir()
            plan = CandidateRunPlan(
                candidate_id="c0",
                config_path=root / "config.yaml",
                source_state_path=root / "state.json",
                run_dir=root / "run",
                command=["python3", "-c", "print('ok')"],
            )
            completed = __import__("subprocess").CompletedProcess([], 0, stdout="{}\n", stderr="")
            with patch("tools.analog_harness.grpo_to_pcs_admission_runner.subprocess.run", return_value=completed) as run:
                _run_one_plan(
                    plan,
                    timeout_s=1800,
                    kill_after_s=60,
                    logs_dir=root / "logs",
                    cwd=root,
                    environment={"PATH": os.environ["PATH"]},
                )

            self.assertIs(run.call_args.kwargs["stdin"], __import__("subprocess").DEVNULL)

    def test_environment_script_supplies_process_environment_and_validates_config(self) -> None:
        """A replay must not depend on variables exported in the caller's shell."""

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bench = root / "bench"
            netlist = bench / "AnalogGym/Amplifier/spice_netlist/Leung_DFCFC2_Pin_3"
            netlist.parent.mkdir(parents=True)
            netlist.write_text(".subckt Leung_DFCFC2_Pin_3\n.ends\n", encoding="utf-8")
            sky130a = root / "sky130A"
            (sky130a / "libs.tech/magic").mkdir(parents=True)
            (sky130a / "libs.tech/netgen").mkdir(parents=True)
            (sky130a / "libs.tech/magic/sky130A.magicrc").write_text("", encoding="utf-8")
            (sky130a / "libs.tech/netgen/sky130A_setup.tcl").write_text("", encoding="utf-8")
            magic_bin = root / "bin"
            magic_bin.mkdir()
            magic = magic_bin / "magic"
            magic.write_text("#!/bin/sh\nprintf '8.3.637\\n'\n", encoding="utf-8")
            magic.chmod(0o755)
            script = root / "environment.sh"
            script.write_text(
                "\n".join(
                    [
                        f"export ANALOG_BENCH_ROOT={bench}",
                        f"export ANALOG_GYM_ROOT={bench}",
                        f"export SKY130A={sky130a}",
                        f"export PATH={magic_bin}:$PATH",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            config = root / "config.yaml"
            config.write_text(
                yaml.safe_dump(
                    {
                        "paths": {
                            "analog_gym_root": "${ANALOG_GYM_ROOT}",
                            "source_netlist": "${ANALOG_BENCH_ROOT}/AnalogGym/Amplifier/spice_netlist/Leung_DFCFC2_Pin_3",
                        },
                        "layout": {"sky130a": "${SKY130A}", "required_magic_version": "8.3.637"},
                    }
                ),
                encoding="utf-8",
            )

            environment = load_environment_script(script, base_environment={"PATH": os.environ["PATH"]})
            report = validate_runtime_environment(config, environment, check_docker=False)

            self.assertEqual(environment["ANALOG_BENCH_ROOT"], str(bench))
            self.assertEqual(report["status"], "pass")
            self.assertEqual(report["magic_version"], "8.3.637")

    def test_environment_loader_exports_plain_assignments_from_local_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "local.env"
            script.write_text("ANALOG_GYM_ROOT=/tmp/analoggym\n", encoding="utf-8")

            environment = load_environment_script(script, base_environment={"PATH": os.environ["PATH"]})

            self.assertEqual(environment["ANALOG_GYM_ROOT"], "/tmp/analoggym")

    def test_environment_validation_fails_before_layout_for_unresolved_source_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config.yaml"
            config.write_text(
                yaml.safe_dump({"paths": {"source_netlist": "${ANALOG_BENCH_ROOT}/missing"}}),
                encoding="utf-8",
            )

            report = validate_runtime_environment(config, {"PATH": os.environ["PATH"]}, check_docker=False)

            self.assertEqual(report["status"], "fail")
            self.assertIn("ANALOG_BENCH_ROOT", "\n".join(report["failures"]))

    def test_prepare_candidate_configs_isolates_runs_dir_per_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base_config = root / "base.yaml"
            base_config.write_text(
                yaml.safe_dump(
                    {
                        "design_id": "leung_dfcfc2_pin_3",
                        "top_cell": "leung_dfcfc2_pin_3",
                        "paths": {"runs_dir": "generated/old"},
                    },
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
            manifest = {
                "config": str(base_config),
                "design_id": "leung_dfcfc2_pin_3",
                "family_id": "family_v1",
                "jobs": [
                    {"candidate_id": "c0", "source_state": "states/c0.json", "expected_flow": {"run_post_sim": True}},
                    {"candidate_id": "c1", "source_state": "states/c1.json", "expected_flow": {"run_post_sim": True}},
                ],
            }

            plans = prepare_candidate_configs(manifest, output_dir=root / "batch")

            self.assertEqual([plan.candidate_id for plan in plans], ["c0", "c1"])
            self.assertEqual(
                yaml.safe_load((root / "batch/configs/c0.yaml").read_text(encoding="utf-8"))["paths"]["runs_dir"],
                str((root / "batch/runs/c0").resolve()),
            )
            self.assertEqual(
                yaml.safe_load((root / "batch/configs/c1.yaml").read_text(encoding="utf-8"))["paths"]["runs_dir"],
                str((root / "batch/runs/c1").resolve()),
            )
            self.assertEqual(
                yaml.safe_load(base_config.read_text(encoding="utf-8"))["paths"]["runs_dir"],
                "generated/old",
            )

    def test_dry_run_writes_reproducible_plan_without_running_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bench = root / "bench"
            bench.mkdir()
            source = root / "data" / "dfcfc2" / "circuit" / "d.spice"
            source.parent.mkdir(parents=True)
            source.write_text(".subckt d\n.ends\n", encoding="utf-8")
            sky130a = root / "sky130A"
            (sky130a / "libs.tech/magic").mkdir(parents=True)
            (sky130a / "libs.tech/netgen").mkdir(parents=True)
            (sky130a / "libs.tech/magic/sky130A.magicrc").write_text("", encoding="utf-8")
            (sky130a / "libs.tech/netgen/sky130A_setup.tcl").write_text("", encoding="utf-8")
            magic_bin = root / "bin"
            magic_bin.mkdir()
            (magic_bin / "magic").write_text("#!/bin/sh\nprintf '8.3.637\\n'\n", encoding="utf-8")
            (magic_bin / "magic").chmod(0o755)
            (magic_bin / "docker").write_text("#!/bin/sh\nprintf 'sha256:test\\n'\n", encoding="utf-8")
            (magic_bin / "docker").chmod(0o755)
            environment_script = root / "environment.sh"
            environment_script.write_text(
                "\n".join(
                    [
                        f"export ANALOG_BENCH_ROOT={bench}",
                        f"export ANALOG_GYM_ROOT={bench}",
                        f"export SKY130A={sky130a}",
                        "export MAGICAL_PEX_MAGIC_VERSION=8.3.637",
                        "export MAGICAL_DOCKER_IMAGE=jayl940712/magical:latest",
                        "export MAGICAL_PEX_MAGIC_DOCKER_IMAGE=local/pcs-magic:8.3.637-v1",
                        f"export PATH={magic_bin}:$PATH",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            base_config = root / "base.yaml"
            base_config.write_text(
                yaml.safe_dump(
                    {
                        "design_id": "d",
                        "top_cell": "d",
                        "paths": {
                            "runs_dir": "old",
                            "analog_gym_root": "${ANALOG_GYM_ROOT}",
                            "source_netlist": "${IOT_ROOT}/data/dfcfc2/circuit/d.spice",
                        },
                        "layout": {"sky130a": "${SKY130A}", "required_magic_version": "8.3.637"},
                    }
                ),
                encoding="utf-8",
            )
            batch_manifest = root / "batch_replay_manifest.json"
            batch_manifest.write_text(
                json.dumps(
                    {
                        "config": str(base_config),
                        "design_id": "d",
                        "family_id": "leung_dfcfc2_pin_3__grpo_trained_step300_test",
                        "jobs": [
                            {
                                "candidate_id": "c0",
                                "source_state": "source_states/c0.source_state.json",
                                "expected_flow": {"run_post_sim": False},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            result = run_admission_batch(
                batch_replay_manifest=batch_manifest,
                output_dir=root / "out",
                timeout_s=1800,
                kill_after_s=60,
                dry_run=True,
                repo_root=root,
                environment_script=environment_script,
            )

            self.assertEqual(result["status"], "dry_run")
            self.assertEqual(result["total"], 1)
            plan = json.loads((root / "out/run_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["jobs"][0]["candidate_id"], "c0")
            self.assertIn("--skip-sim", plan["jobs"][0]["command"])
            self.assertEqual(json.loads((root / "out/promotion_progress.json").read_text())["status"], "dry_run")

    def test_dry_run_resolves_relative_manifest_paths_against_explicit_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bench = root / "bench"
            source = bench / "AnalogGym/Amplifier/spice_netlist/d"
            source.parent.mkdir(parents=True)
            source.write_text(".subckt d\n.ends\n", encoding="utf-8")
            sky130a = root / "sky130A"
            (sky130a / "libs.tech/magic").mkdir(parents=True)
            (sky130a / "libs.tech/netgen").mkdir(parents=True)
            (sky130a / "libs.tech/magic/sky130A.magicrc").write_text("", encoding="utf-8")
            (sky130a / "libs.tech/netgen/sky130A_setup.tcl").write_text("", encoding="utf-8")
            magic_bin = root / "bin"
            magic_bin.mkdir()
            (magic_bin / "magic").write_text("#!/bin/sh\nprintf '8.3.637\\n'\n", encoding="utf-8")
            (magic_bin / "magic").chmod(0o755)
            (magic_bin / "docker").write_text("#!/bin/sh\nprintf 'sha256:test\\n'\n", encoding="utf-8")
            (magic_bin / "docker").chmod(0o755)
            environment_script = root / "environment.sh"
            environment_script.write_text(
                "\n".join(
                    [
                        f"export ANALOG_BENCH_ROOT={bench}",
                        f"export ANALOG_GYM_ROOT={bench}",
                        f"export SKY130A={sky130a}",
                        "export MAGICAL_PEX_MAGIC_VERSION=8.3.637",
                        "export MAGICAL_DOCKER_IMAGE=test/magical:latest",
                        "export MAGICAL_PEX_MAGIC_DOCKER_IMAGE=test/pcs-magic:latest",
                        f"export PATH={magic_bin}:$PATH",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            config = root / "config" / "base.yaml"
            config.parent.mkdir()
            config.write_text(
                yaml.safe_dump(
                    {
                        "design_id": "d",
                        "top_cell": "d",
                        "paths": {
                            "runs_dir": "old",
                            "analog_gym_root": "${ANALOG_GYM_ROOT}",
                            "source_netlist": "${ANALOG_BENCH_ROOT}/AnalogGym/Amplifier/spice_netlist/d",
                        },
                        "layout": {"sky130a": "${SKY130A}", "required_magic_version": "8.3.637"},
                    }
                ),
                encoding="utf-8",
            )
            state = root / "states" / "c0.source_state.json"
            state.parent.mkdir()
            state.write_text(json.dumps({"values": {}}), encoding="utf-8")
            manifest = root / "batch.json"
            manifest.write_text(
                json.dumps(
                    {
                        "config": "config/base.yaml",
                        "design_id": "d",
                        "family_id": "leung_dfcfc2_pin_3__grpo_trained_step300_test",
                        "jobs": [
                            {
                                "candidate_id": "c0",
                                "source_state": "states/c0.source_state.json",
                                "expected_flow": {"run_post_sim": False},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            harness_cwd = root / "tools" / "main-harness"
            harness_cwd.mkdir(parents=True)
            old_cwd = Path.cwd()
            try:
                os.chdir(harness_cwd)
                result = run_admission_batch(
                    batch_replay_manifest=manifest,
                    output_dir=root / "out",
                    dry_run=True,
                    repo_root=root,
                    environment_script=environment_script,
                )
            finally:
                os.chdir(old_cwd)

            self.assertEqual(result["status"], "dry_run")
            plan = json.loads((root / "out/run_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["jobs"][0]["source_state_path"], str(state.resolve()))

    def test_build_admission_summary_classifies_l6_lvs_fail_and_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_dir = root / "batch"
            source_dir = output_dir / "l0/source_states"
            source_dir.mkdir(parents=True)
            for cid in ("c_l6", "c_lvs", "c_timeout"):
                (source_dir / f"{cid}.source_state.json").write_text(
                    json.dumps({"values": {"mosfet_12_1_m_gmf2_pmos": 100}, "optimizer_metadata": {}}),
                    encoding="utf-8",
                )

            def write_layout(cid: str, closure: str | None, status: str | None, raw: bool) -> None:
                run = output_dir / "runs" / cid
                if closure is not None:
                    run.mkdir(parents=True)
                    (run / "summary.json").write_text(json.dumps({"best_closure_level": closure}), encoding="utf-8")
                layout = run / "cand_0001/layout"
                layout.mkdir(parents=True)
                if status:
                    (layout / "summary.md").write_text(status, encoding="utf-8")
                if raw:
                    (layout / "d_extracted.raw.spice").write_text("C0 vout gnda 2f\n", encoding="utf-8")

            write_layout("c_l6", "L6_post_layout_pvt", None, True)
            write_layout(
                "c_lvs",
                "L2_pre_layout_pvt",
                "| FAILED_STAGE | connectivity_lvs |\n",
                True,
            )
            write_layout(
                "c_timeout",
                None,
                "| MAGICAL_RESULT | pass |\n| DRC_COUNT | 0 |\n| PEX_CAPS | 1 |\n",
                True,
            )
            (output_dir / "promotion_results.jsonl").write_text(
                "\n".join(
                    [
                        json.dumps({"candidate_id": "c_l6", "returncode": 0, "summary": {"best_closure_level": "L6_post_layout_pvt"}}),
                        json.dumps({"candidate_id": "c_lvs", "returncode": 0, "summary": {"best_closure_level": "L2_pre_layout_pvt"}}),
                        json.dumps({"candidate_id": "c_timeout", "returncode": 124, "summary": None}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            manifest = {
                "design_id": "d",
                "family_id": "family",
                "config": "config.yaml",
                "jobs": [
                    {"candidate_id": "c_l6", "source_state": str(source_dir / "c_l6.source_state.json")},
                    {"candidate_id": "c_lvs", "source_state": str(source_dir / "c_lvs.source_state.json")},
                    {"candidate_id": "c_timeout", "source_state": str(source_dir / "c_timeout.source_state.json")},
                ],
            }

            summary = build_admission_summary(
                output_dir=output_dir,
                batch_manifest=manifest,
                source_state_dir=source_dir,
                timeout_s=1800,
                kill_after_s=60,
            )

            self.assertEqual(summary["counts"]["l6_admitted_raw_pex_graph"], 1)
            self.assertEqual(summary["counts"]["raw_pex_available_not_l6"], 1)
            self.assertEqual(summary["counts"]["simulation_timeout_or_hang"], 1)
            statuses = {row["candidate_id"]: row["admission_status"] for row in summary["records"]}
            self.assertEqual(statuses["c_l6"], "admitted_raw_pex_graph")
            self.assertEqual(statuses["c_lvs"], "raw_pex_available_not_l6")
            self.assertEqual(statuses["c_timeout"], "simulation_timeout_or_hang")


if __name__ == "__main__":
    unittest.main()
