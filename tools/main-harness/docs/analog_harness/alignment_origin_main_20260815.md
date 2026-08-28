# PCS harness alignment — 2026-08-15

## Baseline

- Remote: `origin/main`
- Commit: `18c06298da3431ae5a3287c86e20fe66c8c808cd`
- Upstream summary: Stage 3 AnalogGym amplifier regression closes at 11/11
  `L6_post_layout_pvt` under `mos_only_projection + hybrid_passive_overlay`.

## Local integration scope

This worktree keeps the upstream Stage 3 status file as authoritative and
ports local Harness/Magic/PEX support work onto the upstream baseline:

- AnalogHarness runtime/preflight/state helpers.
- corrected post-layout measurement-validity support.
- stable PEX registry and cross-circuit replay helpers.
- upstream L6 replay / GRPO pre-integration scaffolding.
- Magic 8.3.637 / PEX runtime contract helpers.
- PCS physical test-suite classification and GDS diagnostic tools.

Local process logs, superpowers planning drafts, and one-off Qu2017 scratch
SPICE were intentionally not copied into this aligned worktree.

## Verification run locally

- `python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'`
  - result: 204 tests passed.
- `python3 -m tools.sky130_adapter.pcs_physical_test_suites production`
  - result: 92 tests passed, 7 skipped.
- `python3 -m tools.sky130_adapter.pcs_physical_test_suites setup`
  - result: 4 tests passed.
- `python3 -m tools.sky130_adapter.pcs_physical_test_suites diagnostic`
  - result: 34 tests passed.
- `git diff --check`
  - result: passed.

## Evidence boundary

The upstream `stage3_full_regression_20260813_v1` summary and committed logs
are present. A full local rerun of `audit_stage3_closure` is not yet a clean
host-independent check because the committed `state.json` files still contain
absolute artifact paths from `/home/to/eda/tools/src/MAGICAL/...`, and the
corresponding `case/*.sp`, `case/*.json`, and raw extracted artifact files are
not all committed in the public evidence packet.

This is an upstream evidence-packaging boundary, not a code merge conflict.
