# MAGICAL Provenance

Imported into `tools/magical` as a frozen source snapshot for local SKY130 and
analog harness integration.

- Source path: `references/MAGICAL-`
- Source commit: `77fa037ac58b7194b5c5646fc4e511e9eec16ff9`
- Import date: 2026-08-28
- Included state: current working-tree files, including local SKY130 adapter
  modifications and untracked adapter utilities/tests
- Excluded local artifacts: nested `.git`, `__pycache__`, `generated`, build
  outputs, object files, and shared libraries

This directory is pinned as imported. Do not run ordinary upstream `git pull`
inside it. Any upgrade must happen in a new workstream and must pass the DFCFC2
L0-L6 regression before replacing this snapshot.
