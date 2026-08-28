# LVS Preparation Report

## Outputs

- Input source netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3_cand_0002.layout_mos_only.sp`
- Input Magic raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/layout/leung_nmcf_pin_3_extracted.spice`
- Raw extracted netlist copy: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/layout/leung_nmcf_pin_3_extracted.raw.spice`
- Connectivity source netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/layout/leung_nmcf_pin_3_source.connectivity.spice`
- Connectivity extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/layout/leung_nmcf_pin_3_extracted.connectivity.spice`

## Connectivity Normalization

- Dropped source resistor lines: 0
- Dropped source capacitor lines: 0
- Deleted parasitic capacitor lines: 115
- Removed MOS properties:
  - `ad`: 236
  - `as`: 236
  - `pd`: 236
  - `ps`: 236

## Net Renames

- Net rename enabled: no
- Power-net fixed baseline no longer requires `a_n15_90#` rename.

## Passive Abstraction Diagnostic

- Status: `not_applicable`
- Source passive devices: 0
- Extracted physical passive devices: 0
- Source passive terminals: none
- Covered source passive terminals: none
- Missing source passive terminals: none
- Extracted passives touching source passive terminals: 0
- Extracted passives touching source top ports: 0
- Self-loop extracted passives: 0
- Internal-only extracted passives: 0
- Source passive instances:
  - none
- Extracted passive model counts:
  - none
- Extracted passive examples:
  - none

Interpretation: No source passive devices were found in this source netlist.

## LVS Type

This output is for connectivity LVS, not parasitic-aware LVS.
The raw Magic extraction is preserved separately so parasitic information is not lost.
