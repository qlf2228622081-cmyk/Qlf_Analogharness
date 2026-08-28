# Execution Log

## 2026-08-28 — T001 started

- Method: Superpowers brainstorming/TDD process, with the recorded characterization-guard ruling.
- Decision: use standard-library `unittest`; pytest is unavailable in the current environment. The pre-migration invariant test must pass against the existing source state rather than manufacture a RED result.
- Artifact: `tools/common/tests/test_workspace_invariants.py`.
- Pending verification: run the focused unittest module and append source identity evidence immediately afterwards.

## 2026-08-28T19:05:33+08:00 — T001 completed

- Method: Superpowers TDD characterization-guard exception and verification-before-completion.
- Verification: `python3 -m unittest tools.common.tests.test_workspace_invariants -v` exited 0: 2 tests ran in 0.246s; both the 95-record DFCFC2 source-pair test and pinned GRPO/checkpoint test passed.
- Source identity command: `git rev-parse HEAD && git status --short && git worktree list --porcelain && git -C references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf rev-parse HEAD && sha256sum references/.codex-worktrees/analoggym-dfcfc2-grpo-checkpoint/training_saves/grpo_amp_dfcfc2_20260825-013651/grpo_policy_step_300.pth`.
- Root identity: `f6592f552651623b0ebcabb7707a84c3cfdc09d5` on `iot-workspace-sync-20260827` before this task commit.
- Status: dirty baseline retained without modification; it included pre-existing PCS harness edits and numerous untracked migration-source directories. This task added only its invariant test, active-memory workstream files, and T012 status update.
- Registered worktrees: root `/home/qlf/IOT` at `f6592f552651623b0ebcabb7707a84c3cfdc09d5` (`iot-workspace-sync-20260827`); detached Cursor worktrees `iga`, `lye`, `rbl`, `uus`, and `xfc`, each at `8b52cd85a284760369df5f241415cb34c48252e9`.
- Pinned GRPO revision: `9f2cbba1463efeb5d6160311630e5d56b297f9bf`.
- Step300 checkpoint SHA256: `60845248dd6d87870ee9ec0ca0c5c5a2b88f64f4bfc94ea3323c6f090586f10a`.
- Artifact paths: `tools/common/tests/test_workspace_invariants.py`; `memory/workstreams/2026-08-28_iot_single_repository_restructure/`.
