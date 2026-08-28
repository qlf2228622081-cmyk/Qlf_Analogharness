# Stage 4 generated backup manifest

- Backup time: 2026-06-21 23:48 Asia/Shanghai
- Original path: `/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1/generated/`
- Backup path: `/home/to/eda/tools/src/MAGICAL_analog_harness_stage4_generated_backup_20260621_2348/generated/`
- File count: 1
- Directory count: 4
- Total size before move: 20K
- Main file: `analog_harness/smcnr_se_2st_amp/knowledge_transfer/warm_start_bank.json`
- Reason: Stage 3 `summarize` smoke output was moved outside the isolated worktree before review and commit.
- Protection check: the source contained no path named `yandiansai`.
- Boundary check: no file in `/home/to/eda/tools/src/MAGICAL` was modified, deleted, or moved.

To restore this smoke output, first confirm that the destination does not contain
valuable local material, then copy the backed-up `generated/` directory back to
`/home/to/eda/tools/src/MAGICAL_analog_harness_integration_stage1/`. This backup
is not the separately protected original-project `generated/yandiansai/` backup.
