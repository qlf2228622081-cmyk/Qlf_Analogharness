# AnalogHarness Stage 3 adapter migration notes

## Scope

All changes were made in `/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1`. No upstream file was restored wholesale over a local file. The three comparison points were:

1. Git baseline `f7e80e698811228fffed323869dacfbb31b65bd8`.
2. The original MAGICAL working copy's uncommitted adapter changes, preserved in `/home/to/eda/tools/src/MAGICAL_local_wip_backup_20260621_stage1/tracked_unstaged.patch`.
3. `upstream/main=7cab668aace02e00c37caa88c2660c13e90ba552`.

## Modified adapter files

### `tools/sky130_adapter/prepare_lvs_netlists.py`

Why it was required:

- Newly imported passive-aware helpers import `SourcePassive`, `ExtractedPassive`, passive model constants, `mos_model_alias`, `parse_source_passives`, `parse_extracted_physical_passives`, and `parse_first_subckt_ports` from this module.
- Four harness tests failed because the baseline file lacked those APIs and its report lacked a passive-abstraction status section.

Upstream logic migrated manually:

- Source/extracted passive dataclasses and parsers.
- Sky130 extracted passive model recognition.
- Passive terminal coverage diagnostic and status classification.
- Passive abstraction report section used by harness evidence parsing.
- Broader MOS alias constants/API needed by the newly added passive-aware scripts.

Local logic deliberately preserved:

- Local `normalize_source_model()` and `normalize_source_inst_name()` behavior.
- Local conversion of `xm1`/`m1` to `X1`.
- Local MOS normalization to `sky130_fd_pr__nfet_01v8` / `sky130_fd_pr__pfet_01v8`.
- Separate dropped source resistor and capacitor counts.
- The local five-value `source_to_connectivity()` return contract.
- Existing extracted-netlist cleanup, explicit net renames, raw-copy preservation, and connectivity report sections.

Validation:

- Five focused `test_prepare_lvs_netlists` tests pass, including a test copied conceptually from the original working copy to lock local MOS/passive behavior.
- Four previously failing harness passive-helper tests pass.

### `tools/sky130_adapter/test_prepare_lvs_netlists.py`

- Changed the import to the package-qualified path required by the Stage 3 unittest command.
- Added a regression test that preserves the original working copy's MOS normalization and separate passive-drop counters.
- Retained the upstream passive parser/diagnostic tests.

### `tools/sky130_adapter/test_sky130_case_pipeline_helpers.py`

- Changed only the import to `tools.sky130_adapter.sky130_case_pipeline_helpers` so the required package-style unittest invocation works.
- Production helper behavior was not changed.

## Reviewed but not modified

- `tools/sky130_adapter/run_sky130_case_pipeline.py`
- `tools/sky130_adapter/run_sky130_case_pipeline.sh`
- `tools/sky130_adapter/sky130_case_pipeline_helpers.py`
- `tools/sky130_adapter/add_sky130_pin_labels_from_iopin.py`

These files differ between baseline and upstream, but Stage 3 unit/CLI smoke requirements did not require their broader changes. Automatically taking them would risk overwriting the original workspace's separately verified Sky130 pipeline work. Their upstream changes remain deferred for a dedicated three-way review before any real layout/DRC/LVS run.

## Harness-side compatibility fixes made alongside the adapter migration

- `config.py`: YAML path takes precedence, then `ANALOG_GYM_ROOT`; added `ANALOG_HARNESS_RUNS_DIR` for isolated smoke output.
- `optimizer.py`: missing/broken external GRPO emits `GRPO backend unavailable; using fallback proposal mode.` and returns fallback sizing proposals.
- `archive.py`: added `ANALOG_HARNESS_ARCHIVE_DIR` so smoke archives stay outside the worktree.
- `sim.py`: `--skip-sim` now returns deterministic proxy evidence before reading Sky130 model files.
- `layout.py`: Windows drive paths are recognized before host `Path.resolve()`.
- Corresponding harness tests were added or corrected for portable Python command discovery.

## Unresolved/manual items

- No real Magic, Netgen, Docker, ngspice, SKY130A, DRC, LVS, PEX, or layout pipeline was run in Stage 3.
- The broader upstream changes to the pipeline shell/Python wrappers and pin-label flow remain unmerged.
- `tools/analog_harness/README.md` still describes the upstream vendored-third_party default and should be updated before handoff.
- The first summarize invocation created an ignored worktree `generated/analog_harness/.../warm_start_bank.json` before archive-path isolation was added. It was not deleted because Stage 3 forbids cleanup; this blocks cancellation of isolation for the current worktree state.
