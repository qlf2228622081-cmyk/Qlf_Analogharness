# Proposed commit plan — align local Harness/Magic/PEX work onto upstream main

Date: 2026-08-15
Working branch: `align/origin-main-20260815`
Base: `origin/main@18c06298da3431ae5a3287c86e20fe66c8c808cd`

This is a staging checklist only. No commit or push has been made.

## Recommended commit structure

### Commit 1 — Runtime, preflight, and state contracts

Purpose: make PCS runs fail closed before expensive EDA work and keep runtime
provenance explicit.

Include:

- `tools/analog_harness/contracts.py`
- `tools/analog_harness/runtime.py`
- `tools/analog_harness/preflight.py`
- `tools/analog_harness/state.py`
- `tools/analog_harness/models.py`
- `tools/analog_harness/controller.py`
- `tools/analog_harness/cli.py`
- `tools/analog_harness/configs/smcnr_trusted_data_factory_v1.yaml`
- `tools/analog_harness/tests/test_contracts_state.py`
- `tools/analog_harness/tests/test_preflight_metric_validity.py`
- related updates in:
  - `tools/analog_harness/tests/test_layout_optimizer_state.py`
  - `tools/analog_harness/tests/test_design_init_ota.py`

Suggested message:

```text
feat: add AnalogHarness runtime and preflight contracts
```

### Commit 2 — Post-layout measurement validity and replay audits

Purpose: preserve internal bias overlays, correctly separate invalid metrics
from measured metrics, and prevent bad Fan/Leung labels from entering the PEX
dataset.

Include:

- `tools/analog_harness/sim.py`
- `tools/analog_harness/sim_templates/analoggym_amplifier.py`
- `tools/analog_harness/fresh_performance_audit.py`
- `tools/analog_harness/post_layout_validity_audit.py`
- `tools/analog_harness/upstream_l6_replay.py`
- `tools/analog_harness/tests/test_fresh_performance_audit.py`
- `tools/analog_harness/tests/test_post_layout_validity_audit.py`
- `tools/analog_harness/tests/test_upstream_l6_replay.py`
- `docs/analog_harness/candidate_inventory_non_grpo_20260810.md`

Suggested message:

```text
feat: audit post-layout metric validity for PEX baselines
```

### Commit 3 — Stable PEX registry and cross-circuit orchestration

Purpose: classify PEX-complete candidates, keep baseline-family provenance, and
prepare for GRPO sizing inputs without changing the published PCS physical
flow.

Include:

- `tools/analog_harness/pex_registry.py`
- `tools/analog_harness/cross_circuit_pex.py`
- `tools/analog_harness/orchestration.py`
- `tools/analog_harness/diagnostics/__init__.py`
- `tools/analog_harness/diagnostics/physical.py`
- `tools/analog_harness/tests/test_pex_registry.py`
- `tools/analog_harness/tests/test_cross_circuit_pex.py`
- `tools/analog_harness/tests/test_orchestration.py`
- `tools/analog_harness/tests/test_diagnostics.py`

Suggested message:

```text
feat: add stable PEX registry and replay orchestration
```

### Commit 4 — GRPO pre-integration scaffolding

Purpose: prepare a narrow interface for upstream GRPO candidate replay while
making missing GRPO backends explicit fallback behavior.

Include:

- `tools/analog_harness/grpo/__init__.py`
- `tools/analog_harness/grpo/environment.py`
- `tools/analog_harness/grpo/runner.py`
- `tools/analog_harness/tests/test_grpo_trusted_backend.py`
- `tools/analog_harness/reproduction_inputs/cand_0031.source_state.json`

Suggested message:

```text
feat: scaffold GRPO candidate replay interface
```

### Commit 5 — Magic 8.3.637 / PCS physical acceptance contracts

Purpose: freeze the extraction/runtime contract used for reproducible
MOS-only PEX and separate production tests from setup/diagnostic tests.

Include:

- `tools/sky130_adapter/magic_pex_contract.py`
- `tools/sky130_adapter/pcs_physical_acceptance.py`
- `tools/sky130_adapter/pcs_physical_test_suites.py`
- `tools/sky130_adapter/reextract_existing_gds.py`
- `tools/sky130_adapter/run_sky130_case_pipeline.sh`
- `tools/sky130_adapter/generate_magical_sky130_pdk.py`
- `tools/sky130_adapter/inspect_gds_pin_shapes.py`
- `tools/sky130_adapter/test_magic_pex_contract.py`
- `tools/sky130_adapter/test_magic_profile_dispatch.sh`
- `tools/sky130_adapter/test_pcs_physical_acceptance.py`
- `tools/sky130_adapter/test_pcs_physical_test_suites.py`
- `tools/sky130_adapter/test_reextract_existing_gds.py`
- related updates in:
  - `tools/sky130_adapter/test_run_sky130_case_pipeline.py`
  - `tools/sky130_adapter/test_generate_magical_sky130_pdk.py`
  - `tools/sky130_adapter/test_remap_gds_to_sky130.py`
  - `tools/sky130_adapter/test_sky130_pin_layer_maps.py`

Suggested message:

```text
feat: add PCS Magic PEX runtime acceptance gates
```

### Commit 6 — Power-short and well/substrate diagnostics

Purpose: keep Qu2017-style GDS connectivity diagnosis available as diagnostic
tooling without promoting it into the production gate.

Include:

- `tools/sky130_adapter/diagnose_power_short_gds.py`
- `tools/sky130_adapter/diagnose_well_substrate_ext.py`
- `tools/sky130_adapter/test_diagnose_power_short_gds.py`
- `tools/sky130_adapter/test_diagnose_well_substrate_ext.py`

Suggested message:

```text
feat: add GDS power and well extraction diagnostics
```

### Commit 7 — Documentation and policy

Purpose: document what changed, what is intentionally frozen, and what is not a
signoff claim.

Include:

- `docs/analog_harness/alignment_origin_main_20260815.md`
- `docs/analog_harness/legacy_analogharness_retirement_audit_20260809.md`
- `docs/environment/frozen_magic_pex_runtime.md`
- `docs/sky130_adapter/pcs_physical_test_policy.md`
- this file: `docs/analog_harness/proposed_commit_plan_20260815.md`

Suggested message:

```text
docs: record PCS alignment and physical test policy
```

## Items intentionally excluded for now

The following local files were not copied into this aligned worktree and should
remain out of the formal commit unless a separate archival decision is made:

- `agent_workflow/workstreams/**`
- `docs/superpowers/plans/**`
- `docs/superpowers/specs/**`
- `qu2017_azc_pin_3_flat.spice`

Rationale: these are process logs, planning drafts, or one-off scratch
diagnostics rather than reusable PCS Harness source/evidence.

## Verification commands

Run before committing:

```bash
git diff --check
python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'
python3 -m tools.sky130_adapter.pcs_physical_test_suites production
python3 -m tools.sky130_adapter.pcs_physical_test_suites setup
python3 -m tools.sky130_adapter.pcs_physical_test_suites diagnostic
```

Current local verification from this aligned worktree:

- AnalogHarness unit suite: `204` tests passed.
- PCS adapter production suite: `92` tests passed, `7` skipped.
- PCS adapter setup suite: `4` tests passed.
- PCS adapter diagnostic suite: `34` tests passed.
- `git diff --check`: passed.

## Publishing boundary

Do not publish yet without a separate checklist that follows `AGENTS.md` and
`docs/GITHUB_PUBLISHING.md`. In particular, every publication to
`Computing-Intelligent-Decision-Team/pcs-harness:main` requires explicit user
confirmation and a root `README.md` update.
