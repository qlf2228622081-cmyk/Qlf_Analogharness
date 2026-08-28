# Legacy AnalogHarness Retirement Audit — 2026-08-09

## Decision

The aligned PCS worktree is the sole active workspace for subsequent formal
PEX production:

`/home/qlf/IOT/references/pcs-harness-smcnr-trusted-data-factory`

The legacy checkout is frozen and retired from active development:

`/home/qlf/IOT/references/AnalogHarness`

PCS replaces the execution role of the legacy checkout. It does not make the
legacy dirty tree or generated evidence recoverable from Git, so removal is
gated on a full external archive and an independent restore test.

## Frozen Source Identity

| Field | Value |
|---|---|
| Origin | `https://github.com/Computing-Intelligent-Decision-Team/AnalogHarness.git` |
| Branch | `qlf/pex-lvs-diagnostics` |
| HEAD | `7fa055f9281ca7d713185807af65877509a82049` |
| HEAD date | `2026-06-25T16:59:58+08:00` |
| Tracking branch | `diagnostics/qlf/pex-lvs-diagnostics` |
| Total size | 12 GB |
| Regular files | 74,440 |
| Tracked modifications | 15 |
| Untracked paths | 226 |

## Assets That Prevent Direct Deletion

| Asset | Size / count | Recovery risk without archive |
|---|---:|---|
| `.venv-ml/` | 8.4 GB / 24,370 files | Local environment is not stored in Git |
| `generated/` | 2.5 GB / 43,133 files | GDS, PEX and diagnostic evidence are largely ignored by Git |
| `.git/` | 110 MB | Contains local refs and complete repository state |
| `third_party/` | 110 MB / 3,212 files | Bundled runtime/source inputs |
| `reproducibility/` | 17 MB / 193 files | Curated reproducibility evidence |
| `tools/` | 8.4 MB / 518 files | Includes 156 untracked tool paths |
| `docs/` | 2.5 MB / 208 files | Includes 46 untracked document paths |

The legacy repository has 3,596 tracked paths with no same-path counterpart in
the aligned PCS checkout. Of its 15 modified tracked files, four are absent
from PCS and eleven differ. This is an inventory fact, not a claim that every
legacy file should be migrated into PCS. The complete archive is the selected
preservation mechanism; only subsequently reviewed assets should be promoted
into the active repository.

## Archive Contract

Verified archive:

`/home/qlf/IOT/references/.codex-archives/AnalogHarness-retired-20260809/AnalogHarness-full-20260810-v2.tar.gz`

SHA-256:

`f41fa76a591d59460a7c0903dcbc1013f61360ed5040d8764711f2be16e83ece`

The archive includes the top-level `AnalogHarness/` directory, `.git`, dirty
tracked files, untracked files, ignored artifacts, generated evidence, and the
local virtual environment. Symlinks are preserved as symlinks.

Removal is forbidden until all of these checks pass:

1. `tar -tzf` lists the archive successfully.
2. A persisted SHA-256 checksum validates with `sha256sum -c`.
3. A clean temporary directory can extract the archive.
4. Restored Git HEAD and dirty-state counts match the frozen source.
5. Restored key directories exist.

## Restore Procedure

From `/home/qlf/IOT/references`:

```bash
sha256sum -c .codex-archives/AnalogHarness-retired-20260809/AnalogHarness-full-20260810-v2.tar.gz.sha256
tar -xzf .codex-archives/AnalogHarness-retired-20260809/AnalogHarness-full-20260810-v2.tar.gz
git -C AnalogHarness status --short --branch
git -C AnalogHarness rev-parse HEAD
```

## Final Verification

Archive validation and independent restoration passed before source removal:

- `pigz -t`: pass.
- `tar -tzf`: pass.
- `sha256sum -c`: pass.
- Restored `git fsck --full --no-dangling`: pass.
- Restored HEAD: `7fa055f9281ca7d713185807af65877509a82049`.
- Restored dirty state: 15 tracked modifications and 226 untracked paths.
- Restored regular files: 74,440, exactly matching the source count.

The source checkout was removed from its active path with `gio trash` after
all recovery gates passed. This is intentionally recoverable until the system
trash is emptied. The temporary restore tree and rejected incomplete archive
were retired by the same mechanism.

Final checks:

- `/home/qlf/IOT/references/AnalogHarness`: absent.
- Temporary restore path: absent.
- Rejected incomplete archive path: absent.
- Verified archive: present, 6,070,909,982 bytes.
- Fresh `sha256sum -c`: pass.
- Active PCS branch: `feature/smcnr-trusted-data-factory`.
- Active PCS HEAD: `c19b6004dab1c97c29f05d75d6cfddc74ce87d90`.

The legacy repository is now retired. Future formal PEX production must use
the aligned PCS worktree. Legacy assets should be restored only for a scoped
provenance audit or selective migration.
