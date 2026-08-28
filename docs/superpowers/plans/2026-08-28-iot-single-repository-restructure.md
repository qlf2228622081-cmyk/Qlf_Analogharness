# IOT Single-Repository Restructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convert IOT into one clean Git repository while preserving a runnable pinned GRPO-to-main-harness DFCFC2 L0-L6 flow, 95 parasitic-modeling samples, two web products, and concise reproducible environment documentation.

**Architecture:** Build and verify the replacement paths before retiring any source path. A small `iot_workspace` Python package owns root discovery, locked-environment checks, DFCFC2 data inspection/export, and launcher preflight; `main-harness`, pinned GRPO, and MAGICAL remain separate directory boundaries but are controlled by the root Git repository. The final deletion gate is allowed only after data, unit, web, and real L0-L6 checks pass.

**Tech Stack:** Bash, Python 3.12, PyYAML, PyTorch, Ngspice, Docker, MAGICAL, Magic 8.3.637, Netgen 1.5.133, Sky130A, React/Vite/Vitest, Git.

**Spec:** `docs/superpowers/specs/2026-08-28-iot-single-repository-restructure-design.md`

## Global Constraints

- **Test-runner ruling:** The current Python environments do not provide `pytest`; use standard-library `unittest` for every new repository Python test. Where a test path cannot be imported as a module (for example, paths below `tools/main-harness`), use `python3 -m unittest discover` with that directory as the start directory. Do not install pytest.
- Preserve the current working contents of the Rongzhixin site, Agent showcase, MAGICAL fork, and AnalogCoderPro before removing nested Git metadata.
- Pin AnalogGym-Opt to commit `9f2cbba1463efeb5d6160311630e5d56b297f9bf`; do not upgrade GRPO, MAGICAL, the PDK, or the toolchain.
- Keep exactly 95 canonical DFCFC2 modeling records, 95 readable raw PEX files, 95 readable state files, and a valid 64-ID Step300 split.
- Do not create archives, Git bundles, legacy-history backups, or recovery copies.
- Do not delete an old runtime/data path until its replacement passes its task verification and the final L0-L6 gate.
- Do not overwrite or discard unrelated current working-tree edits; import the current filesystem contents, not only committed HEADs.
- Use TDD for new path, data, doctor, launcher, and application integration behavior.
- Append each completed task and its verification output immediately to the active execution log.
- Large data and `runs/` remain local and ignored; source, schema, README, manifest, and checksum files are tracked.

## Target File Map

- `tools/common/iot_workspace/paths.py`: stable IOT-root and configured-path discovery.
- `tools/common/iot_workspace/lockfile.py`: typed loader for `config/toolchain.lock.yaml`.
- `tools/common/iot_workspace/data.py`: DFCFC2 inspection, checksum validation, and derived CSV export.
- `tools/common/iot_workspace/doctor.py`: environment/tool/data checks with explicit PASS/FAIL results.
- `tools/common/tests/`: focused unit tests for the four modules.
- `tools/doctor`: executable doctor entry point.
- `tools/data`: executable data entry point.
- `tools/main-harness/bin/run-dfcfc2`: supported GRPO-to-L6 launcher.
- `config/env.example`: documented environment-variable template.
- `config/toolchain.lock.yaml`: frozen commits, versions, images, and hashes.
- `data/dfcfc2/`: circuit, GRPO, modeling, and L0-L6 regression inputs.
- `apps/agent-showcase/`: renamed Agent UI with the stable launcher contract.
- `docs/{README,architecture,environment,data}.md`: current human documentation.
- `memory/`: concise durable project context and active workstreams.

---

### Task 1: Capture Pre-Migration Invariants

**Files:**
- Create: `tools/common/tests/test_workspace_invariants.py`
- Create: `memory/workstreams/2026-08-28_iot_single_repository_restructure/tasks.md`
- Create: `memory/workstreams/2026-08-28_iot_single_repository_restructure/execution-log.md`
- Modify: `agent_workflow/workstreams/2026-08-26_iot_workspace_restructure/tasks.md`

**Interfaces:**
- Consumes: current dataset links, pinned GRPO checkout, PCS source tree, app working trees.
- Produces: executable invariant checks and the final workstream log location used by all later tasks.

- [ ] **Step 1: Write the failing invariant test**

```python
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]


class PreMigrationWorkspaceInvariantTests(unittest.TestCase):
    def test_dfcfc2_sources_are_complete(self):
        dataset = json.loads((ROOT / "datasets/dfcfc2_parasitic/current/dataset.json").read_text())
        self.assertEqual(len(dataset["samples"]), 95)
        self.assertTrue(all(Path(row["provenance"]["raw_pex"]).is_file() for row in dataset["samples"]))
        self.assertTrue(all(Path(row["provenance"]["state_path"]).is_file() for row in dataset["samples"]))

    def test_pinned_grpo_source_and_step300_checkpoint_exist(self):
        self.assertTrue((ROOT / "references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf/grpo.py").is_file())
        self.assertTrue((ROOT / "references/.codex-worktrees/analoggym-dfcfc2-grpo-checkpoint/training_saves/grpo_amp_dfcfc2_20260825-013651/grpo_policy_step_300.pth").is_file())
```

- [ ] **Step 2: Run the test and record the current result**

Run: `python3 -m unittest tools.common.tests.test_workspace_invariants -v`

Expected: PASS for 95 source records and the pinned GRPO/checkpoint.

- [ ] **Step 3: Record source identities and current statuses**

Run: `git rev-parse HEAD && git status --short && git worktree list --porcelain && git -C references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf rev-parse HEAD && sha256sum references/.codex-worktrees/analoggym-dfcfc2-grpo-checkpoint/training_saves/grpo_amp_dfcfc2_20260825-013651/grpo_policy_step_300.pth`

Expected: root commit/status, all registered worktrees, the exact pinned GRPO commit, and the checkpoint hash are appended immediately to the new execution log.

- [ ] **Step 4: Commit the invariant task**

```bash
git add tools/common/tests/test_workspace_invariants.py memory/workstreams/2026-08-28_iot_single_repository_restructure agent_workflow/workstreams/2026-08-26_iot_workspace_restructure/tasks.md
git commit -m "test: capture IOT restructure invariants"
```

### Task 2: Build Canonical DFCFC2 Data Layout

**Files:**
- Create: `tools/common/iot_workspace/__init__.py`
- Create: `tools/common/iot_workspace/data.py`
- Create: `tools/common/tests/test_dfcfc2_data.py`
- Create: `tools/data`
- Create: `data/dfcfc2/README.md`
- Create: `data/dfcfc2/modeling/schema.json`
- Create: `data/dfcfc2/modeling/summary.json`
- Create: `data/dfcfc2/modeling/splits/all.txt`
- Create: `data/dfcfc2/modeling/splits/step300.txt`
- Create: `data/dfcfc2/modeling/checksums.sha256`
- Create: `data/dfcfc2/modeling/samples.jsonl`
- Create: `data/dfcfc2/modeling/samples/<sample-id>/pex.spice`
- Create: `data/dfcfc2/modeling/samples/<sample-id>/state.json`

**Interfaces:**
- Produces: `inspect_dfcfc2(root: Path) -> InspectionReport`, `export_dfcfc2(root: Path, output: Path, format: str) -> Path`.
- Produces CLI: `tools/data inspect-dfcfc2` and `tools/data export-dfcfc2 --format csv --output <path>`.
- Later tasks consume `InspectionReport.ok`, `record_count`, `pex_count`, `state_count`, `step300_count`, and `checksum_failures`.

- [ ] **Step 1: Write failing data-layout tests**

```python
from pathlib import Path
import unittest
from tools.common.iot_workspace.data import inspect_dfcfc2

ROOT = Path(__file__).resolve().parents[3]


class Dfcfc2DataTests(unittest.TestCase):
    def test_canonical_dfcfc2_dataset_is_complete(self):
        report = inspect_dfcfc2(ROOT)
        self.assertTrue(report.ok)
        self.assertEqual(report.record_count, 95)
        self.assertEqual(report.pex_count, 95)
        self.assertEqual(report.state_count, 95)
        self.assertEqual(report.step300_count, 64)
        self.assertEqual(report.checksum_failures, [])
```

- [ ] **Step 2: Run the focused test and verify RED**

Run: `python3 -m unittest tools.common.tests.test_dfcfc2_data -v`

Expected: FAIL because `tools.common.iot_workspace.data` or the canonical data tree does not exist.

- [ ] **Step 3: Implement the report type and inspector**

```python
@dataclass(frozen=True)
class InspectionReport:
    ok: bool
    record_count: int
    pex_count: int
    state_count: int
    step300_count: int
    checksum_failures: list[str]
```

The inspector reads only `data/dfcfc2/modeling/samples.jsonl`, verifies unique stable IDs, resolves relative `pex` and `state` paths below the dataset root, validates `splits/step300.txt`, and checks every line in `checksums.sha256`.

- [ ] **Step 4: Materialize the 95 paired samples**

Use a deterministic migration command that reads the old `dataset.json`, assigns IDs `dfcfc2-0001` through `dfcfc2-0095` in current record order, copies each existing raw PEX/state pair, writes relative paths into `samples.jsonl`, and writes checksums. Do not change numeric record content, graph features, or observations.

Run: `python3 -m tools.common.iot_workspace.data migrate-legacy --source datasets/dfcfc2_parasitic/current/dataset.json --step300-source datasets/dfcfc2_parasitic/step300_64/dataset.json --destination data/dfcfc2/modeling`

Expected: summary reports `records=95 pex=95 states=95 step300=64 checksum_failures=0`.

- [ ] **Step 5: Implement and verify derived CSV export**

Run: `./tools/data export-dfcfc2 --format csv --output runs/data-export-smoke`

Expected: generated CSV files exist under the ignored `runs/` tree and canonical data files remain unchanged.

- [ ] **Step 6: Run GREEN and integrity commands**

Run: `python3 -m unittest tools.common.tests.test_dfcfc2_data -v && ./tools/data inspect-dfcfc2`

Expected: PASS and the exact 95/95/95/64 counts.

- [ ] **Step 7: Commit canonical data tooling and tracked metadata**

```bash
git add tools/common/iot_workspace tools/common/tests/test_dfcfc2_data.py tools/data data/dfcfc2/README.md data/dfcfc2/modeling/schema.json data/dfcfc2/modeling/summary.json data/dfcfc2/modeling/splits data/dfcfc2/modeling/checksums.sha256
git commit -m "feat: establish canonical DFCFC2 data layout"
```

### Task 3: Import Frozen GRPO, MAGICAL, and Main Harness

**Files:**
- Create: `tools/analoggym-grpo/`
- Create: `tools/analoggym-grpo/PROVENANCE.md`
- Create: `tools/magical/`
- Create: `tools/magical/PROVENANCE.md`
- Create: `tools/main-harness/`
- Create: `tools/main-harness/README.md`
- Create: `data/dfcfc2/circuit/`
- Create: `data/dfcfc2/grpo/`
- Create: `data/dfcfc2/l0-l6/`
- Create: `tools/common/tests/test_imported_toolchain.py`

**Interfaces:**
- Produces stable paths `tools/analoggym-grpo`, `tools/magical`, and `tools/main-harness`.
- Produces DFCFC2 checkpoint/config/reference inputs used by the launcher and doctor.

- [ ] **Step 1: Write failing frozen-toolchain tests**

```python
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[3]


class FrozenToolchainTests(unittest.TestCase):
    def test_frozen_toolchain_files(self):
        self.assertTrue((ROOT / "tools/analoggym-grpo/grpo.py").is_file())
        self.assertTrue((ROOT / "tools/magical/tools/sky130_adapter").is_dir())
        self.assertTrue((ROOT / "tools/main-harness/tools/analog_harness/cli.py").is_file())
        self.assertTrue((ROOT / "data/dfcfc2/grpo/checkpoint-step300.pth").is_file())
```

- [ ] **Step 2: Run the test and verify RED**

Run: `python3 -m unittest tools.common.tests.test_imported_toolchain -v`

Expected: FAIL on missing new paths.

- [ ] **Step 3: Import current source trees without generated data or nested Git**

Copy the pinned AnalogGym source, current MAGICAL working contents, and current PCS source/config/test/examples while excluding `.git`, `generated`, caches, build outputs, and local environments. Import current filesystem contents so uncommitted MAGICAL adaptations are preserved.

Expected: no `tools/**/.git` marker exists and `du -sh tools/main-harness` remains source-sized rather than tens of gigabytes.

- [ ] **Step 4: Import DFCFC2 runtime inputs**

Copy the source netlist, simulation/config contract, Step300 checkpoint, final policy, 100-candidate export, and one known L6 reference candidate. Rewrite only storage/provenance paths; do not change tensors, sizing values, or circuit metrics.

- [ ] **Step 5: Write provenance and frozen-identity files**

Each `PROVENANCE.md` records source URL/path, pinned commit or working-tree identity, import date, deliberate local modifications, and the rule that upgrades require a new workstream and L0-L6 regression.

- [ ] **Step 6: Run imported upstream and harness tests**

Run: `python3 -m unittest tools.common.tests.test_imported_toolchain -v && python3 -m unittest discover -s tools/main-harness/tools/analog_harness/tests -p 'test*.py' -v`

Expected: imported-path test PASS; harness test suite PASS or produce a logged, scoped fix task for path failures.

- [ ] **Step 7: Commit imported sources and light runtime inputs**

```bash
git add tools/analoggym-grpo tools/magical tools/main-harness data/dfcfc2/circuit data/dfcfc2/grpo data/dfcfc2/l0-l6 tools/common/tests/test_imported_toolchain.py
git commit -m "feat: import frozen DFCFC2 toolchain"
```

### Task 4: Add Stable Paths and Locked Environment Doctor

**Files:**
- Create: `tools/common/iot_workspace/paths.py`
- Create: `tools/common/iot_workspace/lockfile.py`
- Create: `tools/common/iot_workspace/doctor.py`
- Create: `tools/common/tests/test_paths.py`
- Create: `tools/common/tests/test_doctor.py`
- Create: `tools/doctor`
- Create: `config/env.example`
- Create: `config/toolchain.lock.yaml`
- Modify: `.gitignore`

**Interfaces:**
- Produces `WorkspacePaths.discover(start: Path) -> WorkspacePaths`.
- Produces `run_checks(paths: WorkspacePaths, environ: Mapping[str, str]) -> list[CheckResult]`.
- `CheckResult` has `name: str`, `ok: bool`, `detail: str`; CLI exits 0 only when all required checks pass.

- [ ] **Step 1: Write failing root-discovery and doctor tests**

```python
from pathlib import Path
import unittest

from tools.common.iot_workspace.doctor import run_checks
from tools.common.iot_workspace.paths import WorkspacePaths


ROOT = Path(__file__).resolve().parents[3]


class WorkspacePathsAndDoctorTests(unittest.TestCase):
    def test_discovery_is_independent_of_cwd(self):
        paths = WorkspacePaths.discover(ROOT / "tools/main-harness/bin")
        self.assertEqual(paths.root, ROOT)
        self.assertEqual(paths.grpo_root, ROOT / "tools/analoggym-grpo")

    def test_doctor_reports_missing_pdk_without_fallback(self):
        paths = WorkspacePaths.discover(ROOT)
        results = run_checks(paths, {"SKY130A": "/missing"})
        pdk = next(item for item in results if item.name == "sky130a")
        self.assertFalse(pdk.ok)
        self.assertIn("sky130A_setup.tcl", pdk.detail)
```

- [ ] **Step 2: Run tests and verify RED**

Run: `python3 -m unittest tools.common.tests.test_paths tools.common.tests.test_doctor -v`

Expected: FAIL because path and doctor modules do not exist.

- [ ] **Step 3: Implement root discovery and lock loading**

Discovery walks parents for `AGENTS.md` plus `config/toolchain.lock.yaml`; it never embeds `/home/qlf/IOT`. Lock loading validates required `grpo`, `magical`, `python`, `torch`, `ngspice`, `magic`, `netgen`, `docker_images`, and `sky130a` mappings.

- [ ] **Step 4: Implement explicit doctor checks**

Check executable paths/versions, GRPO/checkpoint hashes, locked data counts, Docker image IDs, and Sky130A critical files. Format one `PASS` or `FAIL` line per result; do not substitute another tool/version.

- [ ] **Step 5: Run GREEN and live doctor**

Run: `python3 -m unittest tools.common.tests.test_paths tools.common.tests.test_doctor -v && ./tools/doctor`

Expected: unit tests PASS. Live doctor either fully passes or reports exact environment mismatches that become explicit fix tasks before Task 7.

- [ ] **Step 6: Commit environment foundation**

```bash
git add tools/common/iot_workspace tools/common/tests tools/doctor config/env.example config/toolchain.lock.yaml .gitignore
git commit -m "feat: lock and diagnose IOT toolchain"
```

### Task 5: Create the Supported DFCFC2 L0-L6 Launcher

**Files:**
- Create: `tools/main-harness/bin/run-dfcfc2`
- Create: `tools/main-harness/tests/test_run_dfcfc2.py`
- Modify: `tools/main-harness/tools/analog_harness/config.py`
- Modify: `tools/main-harness/tools/analog_harness/configs/leung_dfcfc2_pin_3*.yaml`
- Modify: path-bearing files found by `rg -n '/home/qlf/IOT|references/|\.codex-worktrees' tools/main-harness tools/analoggym-grpo tools/magical`

**Interfaces:**
- Produces CLI `run-dfcfc2 [--run-root PATH] [--preflight-only]`.
- Consumes `WorkspacePaths`, `tools/doctor`, pinned GRPO inputs, and main-harness CLI.
- Writes exclusively below `runs/dfcfc2/<run-id>` unless `--run-root` is explicit.

- [ ] **Step 1: Write the failing launcher contract tests**

```python
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]


class RunDfcfc2Tests(unittest.TestCase):
    def test_preflight_builds_command_from_new_paths(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            result = subprocess.run(
                [ROOT / "tools/main-harness/bin/run-dfcfc2", "--preflight-only", "--run-root", temporary_directory],
                text=True,
                capture_output=True,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("tools/analoggym-grpo", result.stdout)
        self.assertIn("tools/main-harness", result.stdout)
        self.assertNotIn("references/", result.stdout)
```

- [ ] **Step 2: Run the test and verify RED**

Run: `python3 -m unittest discover -s tools/main-harness/tests -p 'test_run_dfcfc2.py' -v`

Expected: FAIL because the launcher is absent.

- [ ] **Step 3: Implement minimal launcher and relative configs**

The shell entry resolves the root from its own location, loads `config/local.env` when present, exports `ANALOG_GYM_ROOT`, `ANALOG_BENCH_ROOT`, `ANALOG_HARNESS_RUNS_DIR`, and `SKY130A`, runs doctor, then invokes the main-harness CLI with the DFCFC2 case. `--preflight-only` prints resolved identities and exits without simulation.

- [ ] **Step 4: Remove old runtime-path dependencies**

Run: `rg -n '/home/qlf/IOT|references/|\.codex-worktrees|\.cursor/worktrees' tools/main-harness tools/analoggym-grpo tools/magical`

Expected: no runtime/config hits; historical prose or tests must use neutral fixtures rather than live old paths.

- [ ] **Step 5: Run GREEN and harness unit suite**

Run: `python3 -m unittest discover -s tools/main-harness/tests -p 'test_run_dfcfc2.py' -v && python3 -m unittest discover -s tools/main-harness/tools/analog_harness/tests -p 'test*.py' -v`

Expected: PASS.

- [ ] **Step 6: Commit launcher**

```bash
git add tools/main-harness
git commit -m "feat: add stable DFCFC2 L0-L6 launcher"
```

### Task 6: Consolidate Applications and Optional Tools

**Files:**
- Rename: `apps/pcs-harness-workflow/` to `apps/agent-showcase/`
- Modify: `apps/agent-showcase/backend/app.py`
- Modify: `apps/agent-showcase/backend/run_service.py`
- Modify: `apps/agent-showcase/scripts/start-recording-demo.sh`
- Modify: `apps/agent-showcase/backend/tests/test_api.py`
- Create: `tools/integrations/analog-coder-pro/`
- Create: `tools/integrations/analog-coder-pro/PROVENANCE.md`
- Create: `tools/design/web-design-skill/`
- Create: `tools/design/web-design-skill/PROVENANCE.md`

**Interfaces:**
- Agent backend consumes `tools/main-harness/bin/run-dfcfc2` and `runs/dfcfc2`.
- Rongzhixin app remains behaviorally unchanged.

- [ ] **Step 1: Update tests first for the new launcher contract**

Add a backend test asserting the launched command begins with the root-relative `tools/main-harness/bin/run-dfcfc2`, the run root is under `runs/dfcfc2`, and no hidden worktree path appears.

- [ ] **Step 2: Run app tests and verify RED**

Run: `python3 -m unittest discover -s apps/pcs-harness-workflow/backend/tests -v`

Expected: FAIL against the old hidden-worktree launcher behavior.

- [ ] **Step 3: Rename the Agent app and implement the new path**

Preserve all current modified/untracked Agent app files. Update package/readme/scripts/backend references from `pcs-harness-workflow` to `agent-showcase` where they describe the app path or product name; retain protocol names only where they are public compatibility contracts.

- [ ] **Step 4: Import optional tools without nested Git metadata**

Copy current AnalogCoderPro and Web Design Skill contents to their final paths excluding `.git`, caches, node_modules, and build outputs. Record upstream identity in `PROVENANCE.md`.

Before staging the Rongzhixin app in the root repository, record its current commit/status in the execution log, preserve its current filesystem contents, then remove only `apps/analog-circuit-platform/.git`. Confirm the app files remain byte-identical outside the removed metadata.

- [ ] **Step 5: Run both web test/build suites**

Run: `python3 -m unittest discover -s apps/agent-showcase/backend/tests -v && npm --prefix apps/agent-showcase test -- --run && npm --prefix apps/agent-showcase run build && npm --prefix apps/analog-circuit-platform test && npm --prefix apps/analog-circuit-platform run build`

Expected: all tests and builds PASS.

- [ ] **Step 6: Commit apps and optional tools**

```bash
git add apps/analog-circuit-platform apps/agent-showcase tools/integrations/analog-coder-pro tools/design/web-design-skill
git commit -m "feat: consolidate IOT apps and integrations"
```

### Task 7: Write Current Documentation and Memory

**Files:**
- Replace: `README.md`
- Replace: `AGENTS.md`
- Create: `docs/README.md`
- Create: `docs/architecture.md`
- Create: `docs/environment.md`
- Create: `docs/data.md`
- Create: `memory/{README,project,roadmap,architecture-decisions,history-summary}.md`
- Move/update: active task records into `memory/workstreams/`
- Modify: `.github/skills/` paths that reference old runtime locations

**Interfaces:**
- Documentation exposes only the supported paths and commands created by Tasks 2-6.
- AGENTS routes future work to `memory/workstreams` and retains the repository's development and patent workflow rules without pointing at removed paths.

- [ ] **Step 1: Write documentation link tests**

Create a test that extracts repository-relative Markdown links from the current docs and asserts every local target exists. Add a path-lint assertion that current docs contain no `references/`, `projects/`, `datasets/`, `experiments/`, or `.codex-worktrees` runtime instructions.

- [ ] **Step 2: Run the doc tests and verify RED**

Run: `python3 -m unittest tools.common.tests.test_current_docs -v`

Expected: FAIL on old links and old runtime paths.

- [ ] **Step 3: Write the four current docs and concise memory**

Keep environment setup in one `docs/environment.md`; describe `samples.jsonl` and paired PEX/state samples in `docs/data.md`; summarize old decisions rather than copying historical document trees.

- [ ] **Step 4: Update repository instructions and skills**

Change workstream paths to `memory/workstreams`, update task/log schemas and validation commands, and remove the old patent-output default if patent materials are no longer in this repository. Do not weaken TDD, verification, review, or logging requirements.

- [ ] **Step 5: Run doc tests and Markdown checks**

Run: `python3 -m unittest tools.common.tests.test_current_docs -v && git diff --check`

Expected: PASS.

- [ ] **Step 6: Commit current documentation**

```bash
git add README.md AGENTS.md docs memory .github/skills tools/common/tests/test_current_docs.py
git commit -m "docs: establish current IOT operating guide"
```

### Task 8: Pass the Pre-Deletion Verification Gate

**Files:**
- Modify: `memory/workstreams/2026-08-28_iot_single_repository_restructure/execution-log.md`
- Create as runtime output: `runs/dfcfc2/<run-id>/`

**Interfaces:**
- Consumes every new path.
- Produces the explicit gate decision required before Task 9.

- [ ] **Step 1: Run static and unit verification**

Run: `./tools/doctor && ./tools/data inspect-dfcfc2 && python3 -m unittest discover -s tools/common/tests -p 'test*.py' -v && python3 -m unittest discover -s tools/main-harness/tools/analog_harness/tests -p 'test*.py' -v && python3 -m unittest discover -s tools/main-harness/tests -p 'test*.py' -v`

Expected: doctor PASS; data counts 95/95/95/64; all tests PASS.

- [ ] **Step 2: Run both web verification suites**

Run: `python3 -m unittest discover -s apps/agent-showcase/backend/tests -v && npm --prefix apps/agent-showcase test -- --run && npm --prefix apps/agent-showcase run build && npm --prefix apps/analog-circuit-platform test && npm --prefix apps/analog-circuit-platform run build`

Expected: PASS.

- [ ] **Step 3: Run real pinned GRPO through L0-L6**

Run: `./tools/main-harness/bin/run-dfcfc2`

Expected: a fresh `runs/dfcfc2/<run-id>` whose terminal state is `L6_post_layout_pvt`, with DRC, LVS, PEX, and post-layout outputs present. A replay-only or synthetic trace does not satisfy this gate.

- [ ] **Step 4: Scan for forbidden runtime dependencies and nested Git**

Run: `rg -n '/home/qlf/IOT/references|\.codex-worktrees|\.cursor/worktrees' apps/analog-circuit-platform apps/agent-showcase tools config docs README.md AGENTS.md; test -z "$(find apps/analog-circuit-platform apps/agent-showcase tools -mindepth 2 -name .git -print)"`

Expected: no runtime-path hits and no nested Git markers. Any explanatory migration-history text is reviewed manually and must not be executable configuration.

- [ ] **Step 5: Record gate result and commit logs**

```bash
git add memory/workstreams/2026-08-28_iot_single_repository_restructure/execution-log.md
git commit -m "test: verify new IOT runtime before cleanup"
```

### Task 9: Remove Legacy Trees and Worktrees

**Files:**
- Delete after exact existence checks: `references/`, `projects/`, `external/`, `generated/`, `experiments/`, `datasets/`, `archives/`, old `agent_workflow/`, old `plans/`, old `scripts/`, `virtuoso-bridge-lite/`, `apps/analog-optimizer-web/`, top-level paper-minimal AnalogGym directory, and obsolete root scratch/index files.
- Delete/unregister: registered Cursor/Codex worktrees after required current contents have been imported.
- Modify: `.gitignore`

**Interfaces:**
- Consumes: successful Task 8 gate record.
- Produces: approved final top-level layout and one root Git repository.

- [ ] **Step 1: Resolve and print exact deletion targets**

Run a non-mutating script that uses literal repository-root child paths, rejects `/`, the repository root itself, `$HOME`, `~`, globs, and unresolved variables, then prints size and existence for each target.

Expected: every target matches the approved deletion scope and no final-layout directory is listed.

- [ ] **Step 2: Unregister Git worktrees correctly**

Use `git worktree remove <exact-path>` for registered worktrees whose required content has passed Task 8, then `git worktree prune`. Detached Cursor worktrees are removed only after confirming they point at the old commit and contain no unique required current source.

- [ ] **Step 3: Delete approved legacy paths**

Delete only the literal targets printed in Step 1. Do not create archives or recovery copies. If root-owned files cannot be removed non-interactively, record their exact paths and continue verifying everything else.

- [ ] **Step 4: Verify final top level and Git boundary**

Run: `find . -mindepth 1 -maxdepth 1 -printf '%f\n' | sort && find . -mindepth 2 -name .git -print && git worktree list --porcelain`

Expected: approved top-level entries, no nested `.git`, and only the active root worktree.

- [ ] **Step 5: Commit cleanup**

```bash
git add -A
git commit -m "chore: retire legacy IOT workspace layout"
```

### Task 10: Final Regression and Completion Review

**Files:**
- Modify: `memory/workstreams/2026-08-28_iot_single_repository_restructure/tasks.md`
- Modify: `memory/workstreams/2026-08-28_iot_single_repository_restructure/execution-log.md`

**Interfaces:**
- Produces final evidence for completion and branch finishing.

- [ ] **Step 1: Re-run all verification after deletion**

Run: `./tools/doctor && ./tools/data inspect-dfcfc2 && python3 -m unittest discover -s tools/common/tests -p 'test*.py' -v && python3 -m unittest discover -s tools/main-harness/tools/analog_harness/tests -p 'test*.py' -v && python3 -m unittest discover -s tools/main-harness/tests -p 'test*.py' -v`

Expected: PASS with 95/95/95/64 data counts.

- [ ] **Step 2: Re-run web tests/builds after deletion**

Run: `python3 -m unittest discover -s apps/agent-showcase/backend/tests -v && npm --prefix apps/agent-showcase test -- --run && npm --prefix apps/agent-showcase run build && npm --prefix apps/analog-circuit-platform test && npm --prefix apps/analog-circuit-platform run build`

Expected: PASS.

- [ ] **Step 3: Re-run or validate the fresh post-deletion L0-L6 result**

Run: `./tools/main-harness/bin/run-dfcfc2`

Expected: fresh terminal state `L6_post_layout_pvt`; no output path references a removed tree.

- [ ] **Step 4: Run structured code review and repository audit**

Review the implementation against the spec and this plan. Block completion for missing acceptance criteria, stale runtime paths, silent fallbacks, dataset count/hash drift, nested repositories, or unrecorded test failures.

- [ ] **Step 5: Update task/log state immediately**

Mark every completed task, append exact commands and key outputs, record any root-owned residuals, and run `git diff --check`.

- [ ] **Step 6: Commit final evidence**

```bash
git add memory/workstreams/2026-08-28_iot_single_repository_restructure
git commit -m "docs: record IOT restructure verification"
```

- [ ] **Step 7: Use branch-finishing workflow**

Invoke `superpowers:requesting-code-review`, `superpowers:verification-before-completion`, and `superpowers:finishing-a-development-branch`. Do not push, delete a remote branch, or merge externally without the user's authority.
