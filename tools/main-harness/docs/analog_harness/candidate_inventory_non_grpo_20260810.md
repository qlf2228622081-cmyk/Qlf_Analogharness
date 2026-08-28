# PCS Candidate Provenance Before GRPO Integration

Last verified: 2026-08-10

## Decision

The existing PCS physical-closure candidates are **not GRPO output**. They are
retained as environment, topology, sizing, and physical-flow baselines. They
must not be labelled as historical GRPO search records or used to imply that
PCS already has a connected GRPO producer.

This decision is supported by both the project-owner clarification that GRPO
has not yet been connected and the local evidence below:

- `docs/analog_harness/CURRENT_STATUS.md` states that Stage 3 used default
  sizing and physical coverage only, with no GRPO or sizing search;
- a scan of the current generated candidate states found 43 `state.json`
  files: 0 contain `imported_grpo=true`, 41 explicitly contain
  `imported_grpo=false`, and 2 do not contain that field;
- the six freshly promoted c19 replay states explicitly combine
  `imported_grpo=false`, `optimizer_backend=deterministic_fallback`, and
  `optimizer_source=isolated_source_candidate_promotion`;
- the eleven accepted c19 baselines reproduce PCS physical evidence under the
  frozen extraction environment; they do not establish optimizer provenance.

## Existing Inventory Snapshot

The 2026-08-09 read-only inventory at
`/home/qlf/IOT/references/searching/candidate_inventory.md` has SHA-256
`1b6784eb21ee98b2b20a317ec964bd85f882a8f03a22f1fce38b4d541176803d`.
Within its original search scope it classified 32 completed-PEX state files,
representing 19 deduplicated sizing groups, as `pcs_existing_non_grpo`.

That inventory remains a dated audit snapshot. It is not a future GRPO input
manifest and its statement about unavailable checkpoints applies only to the
search roots recorded at that time.

## Eleven Physical Baselines

The authoritative current replay packet is
`generated/analog_harness/parasitic_modeling/upstream_c19_l6_replay_v1/`.
Its eleven records are accepted only as:

`pcs_default_or_controlled_physical_closure`

Five records re-extract authenticated historical GDS inputs and six replay
the exact published sizing and circuit-local physical controls. All eleven
match their published capacitor count and total capacitance at recorded
precision. The new six `--skip-sim` states stop at L4; historical L6 provenance
must not be presented as a fresh post-layout performance rerun.

## Future GRPO Boundary

GRPO is a separate candidate producer. A future candidate may enter PCS only
through a versioned manifest that contains, at minimum:

- repository revision, run/checkpoint identifier, and selection method;
- circuit identifier and immutable configuration hash;
- complete ordered action vector, real sizing values, and units;
- an explicit origin such as `historical_grpo_search` or `new_inference`.

PCS remains the consumer that validates the manifest and runs layout, DRC,
connectivity LVS, PEX, and optional post-layout simulation. Missing actions or
ambiguous provenance fail closed; deterministic fallback is never relabelled
as GRPO.
