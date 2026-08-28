# Integration imported files

## Harness core (19 files)

```text
tools/analog_harness/README.md
tools/analog_harness/__init__.py
tools/analog_harness/archive.py
tools/analog_harness/cli.py
tools/analog_harness/config.py
tools/analog_harness/configs/smcnr_se_2st_amp.yaml
tools/analog_harness/controller.py
tools/analog_harness/frontend.py
tools/analog_harness/layout.py
tools/analog_harness/legalizer.py
tools/analog_harness/models.py
tools/analog_harness/optimizer.py
tools/analog_harness/sim.py
tools/analog_harness/spice.py
tools/analog_harness/state.py
tools/analog_harness/tests/test_config_legalizer_spice.py
tools/analog_harness/tests/test_frontend_archive.py
tools/analog_harness/tests/test_layout_optimizer_state.py
requirements-grpo.txt
```

## Added or migrated Sky130 adapter source/tests (43 files)

The integration adds 41 lightweight passive-aware source/test modules listed by
the commit under `tools/sky130_adapter/`, and migrates these two tracked files:

```text
tools/sky130_adapter/prepare_lvs_netlists.py
tools/sky130_adapter/test_sky130_case_pipeline_helpers.py
```

The complete authoritative list is the `tools/sky130_adapter/` portion of
`git show --name-status` for the containing commit. No PDK, binary GDS, runtime
output, `third_party/`, or `reproducibility/` file is imported.

## Documentation and audit records

```text
README.md
analog_harness_stage3_adapter_migration_notes.md
analog_harness_stage3_local_update_report.md
INTEGRATION_STATE.md
INTEGRATION_DECISION_LOG.md
INTEGRATION_BLOCKERS.md
INTEGRATION_IMPORTED_FILES.md
analog_harness_integration_final_report.md
stage4_generated_backup_manifest.md
```
