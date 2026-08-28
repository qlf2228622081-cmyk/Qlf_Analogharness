# AnalogHarness integration state

- Stage: 4, ready for local review commit
- Worktree: `/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1`
- Branch: `integrate_analog_harness_stage1`
- Base: `f7e80e698811228fffed323869dacfbb31b65bd8`
- Upstream reference reviewed: `upstream/main` at `7cab668aace02e00c37caa88c2660c13e90ba552`
- AnalogHarness core, GRPO/sizing adapter, legalizer, controller, CLI, evidence models, and focused Sky130 passive-aware adapter helpers are present.
- AnalogGym-Opt remains an external dependency selected with `ANALOG_GYM_ROOT`.
- Bundled PDK, `third_party/`, `reproducibility/`, and generated runtime artifacts are excluded.
- Real EDA signoff remains outside this smoke-test stage.

The isolated worktree should be preserved until the user has reviewed the local
commit and decided whether to cherry-pick it into the original dirty worktree.
