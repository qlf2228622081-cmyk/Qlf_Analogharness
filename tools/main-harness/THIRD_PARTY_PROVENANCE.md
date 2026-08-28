# Third-party source provenance

`anaroute/` and `device_generation/` are vendored source snapshots in this
repository so that one parent commit contains the complete Analog Harness
implementation. They are intentionally ordinary directories, not Git
submodules.

## Anaroute

- Original upstream: `https://github.com/baloneymath/anaroute.git`
- Baseline commit: `9ef33c2a71db6da82d7ecf58f7ad9cc86c9114db`
- Imported branch: `agent/publish-analog-harness-progress`
- Local additions: Python API input guards, pin-index iterator repair, route
  failure propagation/diagnostics, GDS export mapping support, and directed
  guard/failure-path tests.

## Device generation

- Original upstream: `https://github.com/jayl940712/device_generation.git`
- Baseline commit: `4b4bd1f5513abffeb2e9eaf944d087b72dcd6af1`
- Imported branch: `agent/publish-analog-harness-progress`
- Local additions: logical MOS pin preservation, guard-ring/power-pin layer
  controls, connection geometry fixes, and reusable geometry helpers.

## Update policy

Future upstream synchronization must be deliberate:

1. Fetch or clone the upstream repository outside this working tree.
2. Diff the desired upstream revision against the baseline recorded above.
3. Apply and review the change inside the vendored directory.
4. Run the Analog Harness, PnR, Anaroute guard/failure-path, device geometry,
   and Sky130 adapter tests together.
5. Update this file with the new upstream baseline commit.

Do not restore nested `.git` metadata inside these directories. If the
dependencies later need independent release lifecycles, record that
architecture decision before converting them back to submodules.
