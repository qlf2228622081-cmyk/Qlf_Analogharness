# PCS Sky130 Physical Test Policy

Last verified: 2026-08-10

## Purpose

This policy separates tests that gate every PCS physical-production change
from setup generators and diagnostic/experimental utilities. GRPO candidate
generation is upstream of this boundary and does not weaken these gates.

The executable registry is
`tools/sky130_adapter/pcs_physical_test_suites.py`. Its self-test requires
every `tools/sky130_adapter/test_*.py` module to be classified exactly once.

## Suites

### Production

Run before accepting changes to candidate promotion, layout projection,
Sky130 conversion, hybrid passive abstraction, DRC/LVS, or PEX:

```bash
conda run -n analoggym python -m tools.sky130_adapter.pcs_physical_test_suites production -v
```

This suite includes the shared pipeline wrapper, runtime GDS remap, ioPin/LVS
construction, frozen Magic contract, historical-GDS re-extraction, PEX
summarization, and the hybrid-passive evidence path used by Analog Harness.

### Setup

Run when the trial MAGICAL-compatible PDK or its export map changes:

```bash
conda run -n analoggym python -m tools.sky130_adapter.pcs_physical_test_suites setup -v
```

`generate_magical_sky130_pdk.py`, including its low-level text writer, is a
setup-time generator. Its failure must be repaired but does not mean a frozen
existing extraction input failed the production PEX contract.

### Diagnostic

Run when inspectors, one-off repair utilities, native-passive probes, or
evidence collectors change:

```bash
conda run -n analoggym python -m tools.sky130_adapter.pcs_physical_test_suites diagnostic -v
```

`inspect_gds_pin_shapes.py` is diagnostic and is not invoked by
`run_sky130_case_pipeline.sh`. Production pin-label and pin-shape mappings are
tested separately from this inspector.

### Complete adapter regression

```bash
conda run -n analoggym python -m tools.sky130_adapter.pcs_physical_test_suites all -v
bash tools/sky130_adapter/test_magic_profile_dispatch.sh
```

The shell profile test is listed separately because Python `unittest`
discovery cannot execute it.

## Physical Acceptance Contract

A newly generated layout is accepted as a PCS MOS-only physical closure only
when the frozen runtime contract matches, the pipeline exits successfully,
Magic DRC count is zero, connectivity LVS matches, and a non-empty raw PEX
file plus its SHA-256 are recorded. Hybrid passive overlay remains explicitly
separate from native-passive signoff.

Raw PEX hash equality is required only when the extraction input GDS, Tcl,
Magic image/version, PDK root/magicrc, and extraction options are identical.
A new sizing may produce a new layout and therefore a different valid hash;
that hash is then provenance, not a historical equality gate.
