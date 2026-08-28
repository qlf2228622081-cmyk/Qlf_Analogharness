# Workspace baseline cleanup — 2026-08-21

## Decision

The active PCS / AnalogHarness development baseline is:

```text
/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815
branch: main
head: bf6fd1c docs: define grpo to pex admission protocol
```

This worktree contains the merged senior `origin/main` update, the parasitic
modeling pipeline, the L0/L6/raw-PEX admission registry work, and the GRPO to
PEX admission protocol.

## Retired PCS worktrees

The following linked worktrees were audited as redundant for ongoing PCS work:

| Path | Branch | Head | Main contains head? | Decision |
|---|---|---:|---|---|
| `/home/qlf/IOT/references/pcs-harness` | `agent/publish-analog-harness-progress` | `81e214d` | yes | remove worktree |
| `/home/qlf/IOT/references/pcs-harness-smcnr-trusted-data-factory` | `feature/smcnr-trusted-data-factory` | `c19b600` | yes | remove after migrating unique artifact |

The ancestry check used:

```text
81e214d ancestor_of_main=yes
c19b600 ancestor_of_main=yes
47bc7bc ancestor_of_main=yes
c1e21a0 ancestor_of_main=yes
```

## Migrated unique artifact

One untracked file existed in the retired `pcs-harness-smcnr-trusted-data-factory`
worktree and did not exist in the active baseline:

```text
qu2017_azc_pin_3_flat.spice
```

It was copied into the active baseline:

```text
tools/analog_harness/reproduction_inputs/qu2017_azc_pin_3_flat.spice
```

Integrity:

```text
sha256: 7db5ed0d97032db9dd781799d913789a36d2145866e39a1513bf0a9b649bdf59
lines: 291
```

This file is kept as Qu2017 LVS/connectivity diagnostic evidence, not as a
default training sample.

## Removal outcome

`pcs-harness-smcnr-trusted-data-factory` contained Docker/root-owned generated
artifacts, so normal `git worktree remove --force` could not delete it as user
`qlf`.  After the unique Qu2017 artifact was migrated, the worktree was moved
out of the visible workspace and pruned from Git's worktree registry:

```text
/home/qlf/IOT/references/.codex-archives/retired_worktrees/pcs-harness-smcnr-trusted-data-factory-20260821
```

Size at migration time:

```text
972M
```

It can be deleted later with elevated permissions after confirming the archive
is no longer needed.

`/home/qlf/IOT/references/pcs-harness` was **not** deleted because it owns the
Git common directory used by the active linked worktree:

```text
active gitdir = /home/qlf/IOT/references/pcs-harness/.git/worktrees/pcs-harness-align-origin-main-20260815
active common = /home/qlf/IOT/references/pcs-harness/.git
```

Deleting that directory directly would break the active baseline worktree.
Treat it as a Git metadata anchor, not as the development baseline.

## Directories intentionally kept

| Path | Role |
|---|---|
| `/home/qlf/IOT/references/qlf--diagnostics` | public/private diagnostic snapshot for sharing progress |
| `/home/qlf/IOT/references/AnalogGym-Opt-9f2cbba1463efeb5d6160311630e5d56b297f9bf` | pinned AnalogGym-Opt GRPO source reference |
| `/home/qlf/IOT/references/MAGICAL-` | MAGICAL fork with local adapter/debug changes |
| `/home/qlf/IOT/references/ALIGN-public` | external ALIGN reference checkout |
| `/home/qlf/IOT/references/searching` | conversation/research handoff documents |
| `/home/qlf/IOT/references/Papers` | paper/research references |

## Rule going forward

All PCS / AnalogHarness implementation should happen in:

```text
/home/qlf/IOT/references/pcs-harness-align-origin-main-20260815
```

Other checkouts are read-only references unless a future task explicitly says
otherwise.

## Additional visible-workspace cleanup

The following small, obsolete top-level directories were moved into a recoverable
archive to reduce visible workspace clutter:

```text
/home/qlf/IOT/references/.codex-archives/retired_misc_20260821/MAGICAL-generated
/home/qlf/IOT/references/.codex-archives/retired_misc_20260821/pcs-align-backups-20260815
```

The local branches below were removed after confirming their commits are already
ancestors of the active `main` baseline:

```text
feature/smcnr-trusted-data-factory
align/origin-main-20260815
```
