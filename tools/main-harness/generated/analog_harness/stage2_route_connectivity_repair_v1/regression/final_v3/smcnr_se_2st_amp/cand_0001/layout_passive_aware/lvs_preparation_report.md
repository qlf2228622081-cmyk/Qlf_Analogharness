# LVS Preparation Report

## Outputs

- Input source netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/case/SMCNR_SE_2st_AMP_cand_0001.sp`
- Input Magic raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/layout_passive_aware/SMCNR_SE_2st_AMP_extracted.spice`
- Raw extracted netlist copy: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/layout_passive_aware/SMCNR_SE_2st_AMP_extracted.raw.spice`
- Connectivity source netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/layout_passive_aware/SMCNR_SE_2st_AMP_source.connectivity.spice`
- Connectivity extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/layout_passive_aware/SMCNR_SE_2st_AMP_extracted.connectivity.spice`

## Connectivity Normalization

- Dropped source resistor lines: 1
- Dropped source capacitor lines: 1
- Deleted parasitic capacitor lines: 34
- Removed MOS properties:
  - `ad`: 35
  - `as`: 35
  - `pd`: 35
  - `ps`: 35

## Net Renames

- Net rename enabled: no
- Power-net fixed baseline no longer requires `a_n15_90#` rename.

## Passive Abstraction Diagnostic

- Status: `no_extracted_physical_passives`
- Source passive devices: 2
- Extracted physical passive devices: 0
- Source passive terminals: `gnda`, `net027`, `outn`, `vout`
- Covered source passive terminals: none
- Missing source passive terminals: `gnda`, `net027`, `outn`, `vout`
- Extracted passives touching source passive terminals: 0
- Extracted passives touching source top ports: 0
- Self-loop extracted passives: 0
- Internal-only extracted passives: 0
- Source passive instances:
  - `xr0` `rppolywo_m` terminals: `net027`, `vout`, `gnda`
  - `xc0` `cfmom_2t` terminals: `outn`, `net027`
- Extracted passive model counts:
  - none
- Extracted passive examples:
  - none

Interpretation: Source passives exist, but Magic did not extract matching physical passive devices.

## LVS Type

This output is for connectivity LVS, not parasitic-aware LVS.
The raw Magic extraction is preserved separately so parasitic information is not lost.
