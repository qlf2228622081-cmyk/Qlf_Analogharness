# GRPO-to-PEX Admission Protocol v1 — 2026-08-21

This protocol defines how upstream GRPO sizing candidates become, or fail to
become, PCS parasitic-modeling graph samples.  It is intentionally downstream of
the optimizer: it does not tune GRPO, edit MAGICAL, clip sizing values, rename
nets, or widen PCS bounds unless a separate evidence-backed contract change is
approved.

## Goal

Keep three responsibilities separate:

```text
GRPO / search backend
  -> proposes sizing candidates

PCS / physical replay
  -> verifies whether one sizing can close through the physical flow

PEX graph dataset
  -> admits only provenance-matched raw-PEX graph samples
```

The key rule is:

> A GRPO sizing candidate is only a candidate source.  It is not a parasitic
> graph-training sample until it passes the same L0/L6/raw-PEX admission gate as
> every other source.

## Required candidate input

A future GRPO export should provide, at minimum:

| Field | Meaning |
|---|---|
| `source_backend` | e.g. `native_grpo_v2`, `analoggym_grpo`, `random_local_search` |
| `source_run_id` | stable run/checkpoint identifier |
| `design_id` | PCS target design or mapped upstream design |
| `candidate_id` | unique candidate identifier within the source run |
| `action_space_id` | exact action-space/config identity |
| `measurement_contract` | performance/spec contract used for reward |
| `raw_action` | raw policy proposal before clipping/legalization |
| `requested_action` | action requested for execution after policy-side transforms |
| `legalized_action` | action after legalizer/bounds/discrete steps |
| `legalized_sizing` | sizing vector sent toward PCS replay |
| `reward_packet` | reward components and feasibility status used by the optimizer |
| `checkpoint_ref` | checkpoint/provenance pointer sufficient for replay audit |

For `native_grpo_v2`, the important distinction is that `raw_action`,
`legalized_action`, and `legalized_sizing` must remain separate.  The PCS
admission layer should never infer raw policy likelihood from a clipped or
legalized sizing vector.

## Admission stages

### A0 — Source completeness

The source export must contain the required candidate fields and a stable source
identity.  Missing source provenance is a source-export failure, not a PCS
layout failure.

Suggested label:

```text
source_export_incomplete
```

### L0 — Ingest-contract check

L0 checks whether a candidate can be mapped into the selected PCS config without
changing the experiment:

- target design and top cell match;
- mapping contract is known;
- sizing variable names, units, and counts match;
- bounds and discrete steps are respected;
- source/config hashes are recorded;
- no silent clipping or widening is applied.

Replayable rows are materialized as source states with:

```text
closure_level = L0_ingest_contract_checked
evidence[0].stage = ingest_contract_check
```

Rows that cannot legally enter the current PCS config are rejected before
physical replay:

```text
closure_level = L0_invalid_sizing_for_pcs_config
admission_status = l0_invalid_sizing
```

### L1--L6 — PCS physical replay

Rows that pass L0 are promoted through the existing PCS physical flow.  The
admission layer records where the candidate stops:

| Label | Meaning |
|---|---|
| `pre_layout_or_pvt_fail` | schematic-level nominal/PVT failed before layout |
| `physical_place_route_fail` | MAGICAL placement/routing did not complete |
| `drc_fail` | Magic DRC produced nonzero errors |
| `connectivity_lvs_fail` | connectivity LVS did not match |
| `pex_missing_or_empty` | raw PEX was absent or unusable |
| `post_sim_or_pvt_fail` | post-layout nominal/PVT simulation failed |
| `l6_physical_closed` | reached `L6_post_layout_pvt` with raw PEX |

For current Stage 3 amplifier evidence, `L6_post_layout_pvt` means MOS-only
projection plus hybrid-passive-overlay physical closure.  Connectivity LVS may
be `yes` while Netgen still reports MOS property differences; that caveat must
remain visible and must not be rewritten as parameter-level signoff.

### G0 — raw-PEX graph parse

An L6 row becomes graph-eligible only if its raw extracted SPICE can be parsed
into capacitor edges:

```text
C... node1 node2 value
```

The graph row must carry a raw PEX SHA256.  Candidate names alone are not stable
join keys because different run directories may reuse names such as `cand_0001`.

### G1 — dataset admission

A row enters the default graph-training dataset only if all conditions hold:

```text
L0 pass
L6_post_layout_pvt
raw PEX available
graph edge table parsed
raw PEX SHA256 matches graph metadata
```

Otherwise it remains useful as diagnostic evidence but is excluded from the
default training matrix.

## Failure attribution rules

Do not collapse every failure into "GRPO failed."  Use these attribution rules:

| Failure class | Attribution |
|---|---|
| missing raw/provenance fields | source-export/provenance issue |
| variable or bound mismatch | GRPO-to-PCS contract mismatch |
| illegal sizing under unchanged PCS config | L0 invalid sizing |
| MAGICAL route/place failure | physical implementation boundary |
| connectivity LVS failure | physical/connectivity boundary |
| post-layout PVT failure | post-layout performance/robustness boundary |
| raw PEX missing | extraction/admission boundary |
| L6 + raw PEX + graph parse | graph-training admitted |

This keeps search effectiveness, physical closure, and dataset construction
separable.

## Retrospective example: 8 exported AnalogGym GRPO candidates

The 2026-08-19 `amp_dfcfc2` GRPO smoke export produced 8 candidates mapped to
`leung_dfcfc2_pin_3`.

Default PCS config result:

```text
8/8 -> L0_invalid_sizing_for_pcs_config
reason: M_M12 maps to mosfet_12_1_m_gmf2_pmos = 227..481,
        while current PCS config max = 50
```

Isolated M12-max500 diagnostic:

```text
2/8 -> L6_post_layout_pvt
5/8 -> physical_place_route_fail
1/8 -> connectivity_lvs_fail
0/8 -> post_sim_or_pvt_fail
```

This diagnostic falsifies the stronger claim that `M12.M > 50` can never enter
the MOS-only PCS physical flow.  It does not prove that the PCS bound should be
changed globally.  The result remains a contract-boundary experiment until the
owner of the PCS config confirms whether `max=50` is a generated default error,
a physical hard bound, or a mapping mismatch.

Machine-readable retrospective:

```text
generated/analog_harness/grpo_to_pex_admission_protocol_20260821_v1/retrospective_8_candidate_audit.json
```

## Current policy

Until the GRPO/PCS experiment contract is reconciled:

1. Keep GRPO as a candidate source, not as automatic graph admission.
2. Do not clip GRPO sizing to PCS bounds silently.
3. Do not widen PCS bounds silently.
4. Use L0 to reject incompatible candidates before physical replay.
5. Use diagnostic configs only when the experiment explicitly says the bound is
   being tested.
6. Admit only L6/raw-PEX/graph-SHA-matched rows to default graph training.

## Next actionable step

For the next real GRPO batch, require a source export that includes the
`native_grpo_v2` raw/legalized provenance fields, then run the unchanged L0
check.  If the batch has non-empty replayable rows, promote them through the
same PCS physical path and merge only admitted raw-PEX graph rows into the
training dataset.
