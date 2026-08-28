# Main Harness Provenance

Imported into `tools/main-harness` as the source-sized harness used by the IOT
DFCFC2 flow.

- Source path: `references/pcs-harness-align-origin-main-20260815`
- Source identity: filesystem snapshot imported on 2026-08-28
- Note: the source `.git` file points at
  `/home/qlf/IOT/references/pcs-harness/.git/worktrees/pcs-harness-align-origin-main-20260815`,
  which is not available as a normal repository in this checkout. Treat this
  import as a frozen snapshot rather than a live upstream branch.
- Excluded local artifacts: nested `.git`, `__pycache__`, `generated`,
  nested `references`, build outputs, object files, and shared libraries
- DFCFC2 runtime inputs: `data/dfcfc2/circuit`, `data/dfcfc2/grpo`, and
  `data/dfcfc2/l0-l6`

This directory is the canonical `main-harness` location. Any upgrade must happen
in a new workstream and must pass the DFCFC2 L0-L6 regression before replacing
this snapshot.
