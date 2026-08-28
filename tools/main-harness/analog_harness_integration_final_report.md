# AnalogHarness integration final report

Date: 2026-06-21
Worktree: `/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1`

1. **Stage 4:** completed in the isolated worktree and prepared as one local review commit.
2. **Generated output:** removed from the worktree by moving it intact, not deleting it.
3. **Generated backup:** `/home/to/eda/tools/src/MAGICAL_analog_harness_stage4_generated_backup_20260621_2348/generated/` (1 file, 20K).
4. **Documentation:** root `README.md` gained a minimal integration note; `tools/analog_harness/README.md` now consistently describes external AnalogGym-Opt and Sky130 PDK paths.
5. **Syntax:** the requested `python` command could not start because the host has no `python` alias (exit 127); the complete equivalent `python3 -m py_compile` command passed (exit 0).
6. **Unit tests:** AnalogHarness 57/57 passed; requested lightweight Sky130 adapter tests 8/8 passed.
7. **CLI summarize:** passed with exit 0 and `candidate_count: 0` using an external `/tmp` run/archive directory.
8. **CLI smoke run:** passed with exit 0, created one fallback candidate under `/tmp`, and did not regenerate worktree `generated/`. Its proxy/fallback evidence is not signoff.
9. **Forbidden dirs/files:** no `third_party/`, `reproducibility/`, or `generated/` directory remains. The scan lists 13 pre-existing, tracked baseline GDS files in `examples/adc1/stdcell` and `examples/adc2/stdcell`; none is part of the integration delta.
10. **Absolute paths:** scan found one generic `/mnt/e/project/example.sp` test fixture and 19 pre-existing Sky130 experiment-document references to the original generated area. No new runtime default points to a personal path. The root README labels the local AnalogGym path as an example only.
11. **third_party:** not introduced.
12. **reproducibility:** not introduced.
13. **PDK/artifacts:** no bundled PDK or integration-added GDS/raw/log/ext/checkpoint artifact was introduced.
14. **Original MAGICAL:** not modified during Stage 4; only read-only status checks are permitted after commit.
15. **Protected yandiansai:** original `generated/yandiansai/` was not read, moved, renamed, cleaned, overwritten, or deleted in Stage 4.
16. **Isolation decision:** conditions for cancelling active implementation isolation are met after the local commit: verified source, reviewable commit, and no generated runtime output in the worktree. Preserve the worktree until review/cherry-pick is accepted.
17. **Integration advice:** review the commit, cleanly preserve or commit the original workspace's unrelated changes, then run `git -C /home/to/eda/tools/src/MAGICAL cherry-pick <commit_hash>`. Do not cherry-pick automatically while the original workspace is dirty.

Real Magic, Netgen, Docker, ngspice, SKY130A, layout, DRC, LVS, PEX, and PVT
closure were not exercised by this Stage 4 smoke run and remain a separate
signoff activity.
