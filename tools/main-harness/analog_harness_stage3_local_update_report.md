# AnalogHarness Stage 3 local update report

Date: 2026-06-21
Worktree: `/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1`
Branch: `integrate_analog_harness_stage1`
Baseline HEAD: `f7e80e698811228fffed323869dacfbb31b65bd8`

## 1. Isolation and protected workspace

- All Stage 3 source edits and tests ran in the isolated worktree.
- The original `/home/to/eda/tools/src/MAGICAL` status and tracked diffs remain byte-for-byte equal to the Stage 1 WIP evidence backup.
- The original `generated/yandiansai/` remains byte-for-byte equal to `/home/to/eda/tools/src/MAGICAL_yandiansai_backup_20260621_1644/yandiansai/`.
- No merge, rebase, reset, clean, commit, or push was performed.

## 2. Large upstream assets

- The 3,037,661-line `third_party/`/PDK addition was not imported.
- No `third_party/` or `reproducibility/` directory exists in the integration worktree.
- No upstream PDK snapshot, training output, reproducibility package, GDS, raw, log, or ext artifact was added by Stage 3.

## 3. External AnalogGym-Opt

External dependency path:

```text
/home/to/eda/tools/src/_external_repo_audit/CIDT_AnalogGym_Opt_audit
```

- External repository is clean and up to date at `9f2cbba1463efeb5d6160311630e5d56b297f9bf`.
- It remains outside both MAGICAL directories and was not copied or vendored.
- YAML uses `${ANALOG_GYM_ROOT}`.
- Resolution precedence is explicit YAML path, then `ANALOG_GYM_ROOT`, then a non-vendored unavailable placeholder that triggers fallback.
- Missing directory, missing dependency, or missing `grpo.Episode` emits exactly:

```text
GRPO backend unavailable; using fallback proposal mode.
```

- Fallback produces a deterministic legal sizing proposal instead of crashing.

## 4. Adapter migration

Detailed notes: `analog_harness_stage3_adapter_migration_notes.md`.

### `prepare_lvs_netlists.py`

Manual three-way migration combined:

- Original local MOS model normalization, instance normalization, separate resistor/capacitor drop counters, and netlist cleanup.
- Upstream passive dataclasses, source/extracted passive parsers, terminal coverage diagnostics, report status, and public constants/APIs required by passive-aware helper scripts.

The file was not overwritten from upstream. Five focused tests pass, including preservation of the original local behavior. The four harness helper tests that previously failed now pass.

### Other adapter files

- `test_prepare_lvs_netlists.py`: package import plus local-behavior regression test.
- `test_sky130_case_pipeline_helpers.py`: package-qualified import for the required unittest command.
- `run_sky130_case_pipeline.py/.sh`, `sky130_case_pipeline_helpers.py`, and `add_sky130_pin_labels_from_iopin.py`: reviewed but not modified; broader upstream differences remain deferred because Stage 3 did not require them.

## 5. Harness compatibility changes

- `config.py`: external AnalogGym precedence and `/tmp` run-dir override via `ANALOG_HARNESS_RUNS_DIR`.
- `optimizer.py`: explicit GRPO-unavailable warning and fallback.
- `archive.py`: archive override via `ANALOG_HARNESS_ARCHIVE_DIR`.
- `sim.py`: `--skip-sim` returns proxy evidence before reading PDK/model files.
- `layout.py`: Windows drive conversion works on non-Windows hosts before `Path.resolve()`.
- Tests cover all new behavior and the external path setup.

## 6. Syntax check

- Requested `python -m py_compile ...`: could not start because this host has no `python` command (`exit 127`).
- Equivalent `python3 -m py_compile ...` over all ten requested files: **PASS, exit 0**.

This is an interpreter-alias issue, not a Python syntax failure.

## 7. Unit tests

- Analog harness suite: **57 tests, 57 passed**.
- Requested Sky130 adapter lightweight suite: **8 tests, 8 passed**.
- No test failure remains in the requested Stage 3 suites.
- Real Magic, Netgen, Docker, ngspice, SKY130A, DRC, LVS, PEX, and layout closure were not run; they require the external EDA/runtime environment.

## 8. CLI summarize

Command completed with exit 0 and reported `candidate_count: 0` for the isolated `/tmp` run path.

However, the first summarize invocation exposed an independent archive path and created:

```text
generated/analog_harness/smcnr_se_2st_amp/knowledge_transfer/warm_start_bank.json
```

inside the worktree. It was not deleted because Stage 3 explicitly prohibits cleanup. `ANALOG_HARNESS_ARCHIVE_DIR` was added afterward so subsequent smoke output stays in `/tmp`.

## 9. CLI minimal smoke run

Final environment:

```text
ANALOG_GYM_ROOT=/home/to/eda/tools/src/_external_repo_audit/CIDT_AnalogGym_Opt_audit
ANALOG_HARNESS_RUNS_DIR=/tmp/magical_stage3_analog_harness_smoke_20260621_retry
ANALOG_HARNESS_ARCHIVE_DIR=/tmp/magical_stage3_analog_harness_smoke_20260621_retry/knowledge_transfer
```

First run exposed a real bug: `--skip-sim` attempted to read an unresolved `${SKY130A}` model path before honoring skip. A regression test reproduced the failure. The skip branch was moved before PDK/model preparation.

Final run: **PASS, exit 0**.

Verified outputs:

- `cand_0001/state.json`
- candidate SPICE/config
- candidate and global evidence JSONL
- summary JSON/Markdown
- `candidate_id=cand_0001`
- `optimizer_source=analoggym_grpo`
- `proposal_mode=cold_start_grpo_contract`
- evidence status `proxy_fallback`
- no Magic, Netgen, Docker, ngspice, or layout invocation

All successful smoke artifacts are outside the repository under `/tmp`.

## 10. Forbidden directory/file checks

### Directories

`stage3_forbidden_dirs_check.txt` reports one directory:

```text
./generated
```

This is the summarize-created archive described above. It was not imported from upstream and was not deleted.

### Files

`stage3_forbidden_files_check.txt` reports 13 GDS files. All 13 are tracked, pre-existing MAGICAL baseline files under `examples/adc1/stdcell` and `examples/adc2/stdcell`; none was introduced by Stage 1/2B/3.

No integration-added `.gds`, `.raw`, `.log`, `.ext`, `.ckpt`, `.pth`, or `.pt` file was found.

## 11. Absolute path check

`stage3_absolute_path_check.txt` reports 20 matches:

- One generic cross-platform test fixture: `/mnt/e/project/example.sp`; it is not a personal/default runtime path.
- Nineteen pre-existing baseline documentation references under `docs/sky130_adapter/` that point to the original MAGICAL generated area.

The imported/modified runtime configuration contains no new personal machine path, Windows E-drive default, or path to the original MAGICAL generated directory. External locations are supplied through environment variables.

## 12. Remaining issues and isolation decision

All requested syntax, unit, adapter, summarize, and minimal CLI smoke checks now pass, subject to using `python3`. There are no remaining Stage 3 test failures.

**The current worktree still does not meet the conditions for cancelling isolation**, because:

1. The summarize-created `./generated/.../warm_start_bank.json` remains and Stage 3 forbids deleting it.
2. No clean, reviewable local commit exists; committing was explicitly forbidden for this stage.
3. `tools/analog_harness/README.md` still describes the upstream vendored-third_party default and should be aligned with the external dependency strategy.
4. Real EDA integration and the deferred pipeline three-way migration have not been validated.

Recommended next step: after explicit approval, either create a fresh clean review worktree and transfer only the reviewed source/report files, or authorize removal/relocation of the single Stage 3-generated warm-start file. Then update the harness README, re-run the same tests/smoke checks, inspect the final diff, and create one local review commit for cherry-pick or patch transfer. Do not merge `upstream/main`.

## 13. Operation boundary confirmation

- No merge.
- No rebase.
- No reset.
- No clean.
- No commit.
- No push.
- Original MAGICAL source/worktree was not modified.
- Original `generated/yandiansai/` was not touched.
- No wholesale third_party, reproducibility, generated, PDK, or training output was imported.
