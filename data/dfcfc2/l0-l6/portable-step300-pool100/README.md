# Portable DFCFC2 Step300 Pool100 L0-L6 input

This directory is the repository-owned entry point for replaying the trained Step300 GRPO DFCFC2 candidates through `tools/main-harness`.

- `batch_replay_manifest.json`: portable 100-candidate manifest with no legacy `references/` paths.
- `config/leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml`: base harness config using `data/dfcfc2/circuit/Leung_DFCFC2_Pin_3.spice`.
- `source_states/`: 100 GRPO candidate source states.

Run from repository root through:

```bash
tools/main-harness/bin/run-dfcfc2 --limit 1
```

Use `--dry-run` to prepare and validate the run plan without launching physical closure subprocesses.
