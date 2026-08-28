# GRPO-to-PEX Admission Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Convert local AnalogGym/AnalogOpt GRPO sizing candidates into PCS/Harness replay inputs, run them through the existing physical acceptance contract, and admit only L6/raw-PEX rows into parasitic graph datasets.

**Architecture:** Keep GRPO generation, PCS physical replay, and graph modeling as separate stages. A converter maps AnalogGym `amp_dfcfc2` candidate exports into the existing `analog_harness.sizing_candidate_manifest.v1` schema for `leung_dfcfc2_pin_3`; replay then uses existing `promote-source-candidate`; an admission audit summarizes pass/fail and never edits sizing or tool behavior.

**Tech Stack:** Python 3, unittest, YAML/JSON manifests, existing `tools.analog_harness.cli prepare-sizing-replay` and `promote-source-candidate`, frozen Magic 8.3.637 PCS runtime.

**Spec:** User-approved T1--T8 flow in chat, plus `docs/sky130_adapter/pcs_physical_test_policy.md`.

## Global Constraints

- Do not hand-tune GRPO model, policy, sizing, MAGICAL, LVS names, or netlists during admission.
- `performance_feasible` is metadata and is not the raw-PEX graph admission gate.
- Graph-training admission requires L6/raw PEX provenance: DRC 0, LVS match, non-empty raw PEX, SHA-256, and parseable capacitor edge table.
- If Docker/Magic image is missing, stop, remind the user to open Docker, and clean only current-turn erroneous build artifacts.
- `MAGICAL_ANAROUTE_PYTHONPATH` must be a container `/MAGICAL/...` path.

---

### Task 1: Workstream and contract documentation

**Files:**
- Create: `agent_workflow/workstreams/2026-08-19_grpo_to_pex_admission/tasks.md`
- Create: `agent_workflow/workstreams/2026-08-19_grpo_to_pex_admission/execution-log.md`

**Interfaces:**
- Consumes: existing physical policy and GRPO candidate export.
- Produces: task-DAG and append-only execution log.

- [ ] Write task DAG with T1--T8, dependencies, artifacts, and verification commands.
- [ ] Append first execution-log entry with timestamp and plan path.
- [ ] Verify both files exist and mention `GRPO-to-PEX admission`.

### Task 2: GRPO export to PCS sizing manifest converter

**Files:**
- Create: `tools/analog_harness/analoggym_grpo_manifest.py`
- Create: `tools/analog_harness/tests/test_analoggym_grpo_manifest.py`

**Interfaces:**
- Consumes: `grpo_sizing_candidates.jsonl` from `analoggym_grpo_candidate_export.py`.
- Produces: `analog_harness.sizing_candidate_manifest.v1` with `source_type=grpo_export`.

- [ ] Write failing tests for mapping `W_M0/L_M0/M_M0/I_Ib/M_C0/M_C1` into `leung_dfcfc2_pin_3` variable names and units.
- [ ] Run targeted unittest and verify RED.
- [ ] Implement explicit mapping with unit conversion: `I_Ib` A → `current_0_bias` uA; `M_C0/M_C1` → `capacitor_0/1` pF-equivalent values using the Stage3 config bounds.
- [ ] Run targeted unittest and verify GREEN.
- [ ] Generate `generated/analog_harness/grpo_admission_20260819_v1/grpo_sizing_manifest.yaml`.
- [ ] Run existing `prepare-sizing-replay` and verify 8 source states plus batch manifest.

### Task 3: Admission result schema and audit

**Files:**
- Create: `tools/analog_harness/grpo_admission_audit.py`
- Create: `tools/analog_harness/tests/test_grpo_admission_audit.py`

**Interfaces:**
- Consumes: batch replay manifest plus per-candidate `summary.json` files.
- Produces: `admission_summary.json`, `admission_summary.md`, and `physical_closure_failure_labels.jsonl`.

- [ ] Write failing tests for L6/raw-PEX admitted sample, failed sample, and pending/missing replay output.
- [ ] Run targeted unittest and verify RED.
- [ ] Implement audit functions and CLI.
- [ ] Run targeted unittest and verify GREEN.

### Task 4: Batch PCS replay

**Files:**
- Read: `generated/analog_harness/grpo_admission_20260819_v1/batch_replay_manifest.json`
- Generate: `generated/analog_harness/grpo_admission_20260819_v1/replay_runs/<candidate_id>/summary.json`

**Interfaces:**
- Consumes: source states and existing `promote-source-candidate` command.
- Produces: concrete closure results for each of the 8 candidates.

- [ ] Verify frozen Magic/Docker runtime before first replay.
- [ ] Run each batch command with isolated `paths.runs_dir` or `ANALOG_HARNESS_RUNS_DIR`.
- [ ] Stop on environment/tool missing; do not repair by modifying sizing/tool behavior.
- [ ] Run admission audit after every completed replay batch.

### Task 5: Raw PEX graph extraction for admitted samples

**Files:**
- Consume: admitted raw `*_extracted.raw.spice`.
- Generate: `generated/analog_harness/grpo_admission_20260819_v1/graph_edges/`.

**Interfaces:**
- Consumes: admission summary rows with raw PEX paths.
- Produces: capacitor edge tables for admitted rows only.

- [ ] Parse raw SPICE capacitor edges for admitted candidates.
- [ ] Verify edge count and total capacitance can be recomputed.

### Task 6: Dataset merge and model smoke

**Files:**
- Consume: current 51-graph dataset and admitted GRPO graph edges.
- Generate: next graph dataset and evaluation folders.

**Interfaces:**
- Consumes: graph edges and source-state sizing.
- Produces: merged `graphs.jsonl` and profile/family evaluation.

- [ ] Merge admitted GRPO graphs only.
- [ ] Run profile comparison and family-aware eval.
- [ ] Verify training scripts consume the new dataset.

### Task 7: Failure-label archive

**Files:**
- Generate: `physical_closure_failure_labels.jsonl`.

**Interfaces:**
- Consumes: failed/pending admission rows.
- Produces: separate closure-failure dataset that is not used as PEX graph labels.

- [ ] Ensure all non-admitted candidates have `failure_stage` and `failure_reason`.
- [ ] Verify no failed candidate appears in graph dataset.

### Task 8: Status and runbook update

**Files:**
- Modify: `docs/analog_harness/CURRENT_STATUS.md`
- Modify: `docs/analog_harness/parasitic_modeling_status_20260816.md`
- Modify: `docs/analog_harness/parasitic_modeling_runbook_20260816.md`
- Append: `agent_workflow/workstreams/2026-08-19_grpo_to_pex_admission/execution-log.md`

**Interfaces:**
- Consumes: all previous artifacts.
- Produces: reproducible handoff.

- [ ] Document exact commands and artifact paths.
- [ ] Document admitted, failed, and pending counts.
- [ ] Run final targeted tests and sanity checks.

