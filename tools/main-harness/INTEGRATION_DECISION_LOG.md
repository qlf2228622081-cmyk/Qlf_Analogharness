# AnalogHarness integration decision log

1. Imported the harness core and only the reviewed lightweight Sky130 adapter source/tests; did not merge `upstream/main` wholesale.
2. Kept AnalogGym-Opt external through `ANALOG_GYM_ROOT`; did not vendor its repository or training outputs.
3. Rejected upstream bundled PDK, `third_party/`, and `reproducibility/` trees, which account for the misleading multi-million-line bulk.
4. Migrated `prepare_lvs_netlists.py` manually so local MOS/passive cleanup behavior and upstream passive-evidence APIs coexist.
5. Added deterministic fallback behavior when the optional GRPO backend is unavailable.
6. Treated `--skip-layout --skip-sim` results as control-flow smoke evidence only, never as DRC/LVS/PEX or performance signoff.
7. Moved the one Stage 3 generated warm-start file outside the worktree instead of deleting it.
8. Kept the original MAGICAL worktree and its protected `generated/yandiansai/` untouched.
