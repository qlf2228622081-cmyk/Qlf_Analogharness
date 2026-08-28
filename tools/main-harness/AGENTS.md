# MAGICAL Sky130 Adapter Agent Rules

## Project Goal

The long-term goal is to replace MAGICAL's default mockPDK flow with a real
open-source Sky130 PDK flow. MAGICAL should eventually generate layouts using
real Sky130 layer, techfile, LEF, and GDS mappings, then enter Magic DRC and
Netgen LVS verification.

## Current Progress

- `examples/inverter_sky130_try` can run with
  `sky130_fd_pr__nfet_01v8` and `sky130_fd_pr__pfet_01v8` device names.
- `flow/python/DesignDB.py` supports Sky130 MOS device-name recognition.
- `convert_sky130_netlist.py` can convert an xschem Sky130 inverter netlist to
  MAGICAL-readable format.
- `generated/sky130PDK_trial` can be read by MAGICAL and used for the inverter
  trial flow.
- `remap_gds_to_sky130.py` can generate
  `examples/inverter_sky130_try/inverter_core.sky130.gds`.
- MAGICAL `CO` is mapped to Sky130 `licon1.drawing` on GDS `66/44`.
- Local Sky130 `sky130A.lyp` and `sky130A.magicrc` have been found.

## Working Principles

- Prefer small, reversible, verifiable changes.
- Do not do a large MAGICAL flow refactor in one step.
- Do not directly overwrite `examples/mockPDK`.
- Do not directly overwrite `examples/sky130PDK` unless explicitly requested.
- Prefer writing outputs to `generated/` or `docs/`.
- Do not commit automatically.
- After each change, explain which files changed, how to test, and what success
  looks like.

## GitHub Publishing

- Trigger the publishing workflow only when the user explicitly asks to
  commit, push, publish to GitHub, or update `pcs-harness`.
- Before any publishing action, read `docs/GITHUB_PUBLISHING.md` completely
  and follow it as the repository-specific source of truth.
- Run `tools/release/check_github_publish.sh` before presenting the final
  publication checklist and again immediately before committing.
- The only authorized GitHub repository is
  `Computing-Intelligent-Decision-Team/pcs-harness`, and the only authorized
  remote branch is `main`. Validate the complete push URL; do not rely on a
  remote name alone.
- Every publication must contain a meaningful root `README.md` update. Keep
  its five most recent release entries current and archive older entries in
  `docs/RELEASE_HISTORY.md`.
- Show a concise checklist of the target repository and branch, circuit or
  feature changes, README change, selected evidence, exclusions, validation,
  and proposed commit message. Commit and push only after the user confirms
  that checklist.
- Never publish non-project or private material identified by the user or by
  repository exclusion rules, even when it is under `docs/` or `tools/`.
- Publish only task-relevant files and compact evidence by default. Never use
  broad staging commands such as `git add .`, `git add -A`, or
  `git add -f generated/`.
- Do not force-push, delete `main`, rewrite published commits, change remotes,
  or publish local temporary branches without separate explicit authority.

## Analog Harness Session Handoff

- Before starting work under `tools/analog_harness/` or its generated results,
  read `docs/analog_harness/CURRENT_STATUS.md`.
- Treat linked generated evidence as the source of truth; do not replace it
  with assumptions or stale conversation context.
- At the end of each analog harness milestone, update `CURRENT_STATUS.md` with
  verified results, the active blocker or objective, evidence links, test
  status, and the next completion criteria.
- Keep the status file concise. Put detailed logs and candidate history under
  `generated/analog_harness/` and link to them.

## Important Paths

- `examples/inverter_sky130_try/`
- `examples/sky130PDK/`
- `generated/sky130PDK_trial/`
- `docs/analog_harness/CURRENT_STATUS.md`
- `docs/sky130_adapter/`
- `tools/sky130_adapter/`
- `flow/python/DesignDB.py`

## Current Focus

- Magic DRC automation.
- DRC log analysis.
- GDS layer remap validation.
- Magic extraction.
- Netgen LVS.
- Gradual migration from the mockPDK-compatible trial PDK to a real Sky130 PDK
  interface.

## Prohibited Actions

- Do not delete existing test files.
- Do not delete `inverter_core.sky130.gds`.
- Do not modify the Docker image.
- Do not claim real Sky130 DRC-clean adaptation is complete.
- Do not treat layer/datatype remapping as equivalent to DRC clean.
- Do not treat `examples/sky130PDK` remaining a mockPDK copy as the final goal.
