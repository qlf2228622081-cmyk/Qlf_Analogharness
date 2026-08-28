# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/alfio_raffc_pin_3/cand_0001/layout/alfio_raffc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 130
- Total listed capacitance: 99.3231 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 70.7138 fF |
| `vdda` | 17 | 46.9346 fF |
| `VB4` | 17 | 22.9385 fF |
| `VOUTN` | 15 | 11.839 fF |
| `VB3` | 16 | 9.1089 fF |
| `net043` | 16 | 6.23667 fF |
| `net050` | 17 | 4.32883 fF |
| `net1` | 17 | 4.22202 fF |
| `DM_2` | 17 | 3.89477 fF |
| `net54` | 11 | 3.5112 fF |
| `net063` | 14 | 3.47488 fF |
| `net31` | 13 | 3.22659 fF |
| `net013` | 14 | 2.90481 fF |
| `net56` | 10 | 1.98616 fF |
| `DM_1` | 13 | 1.52203 fF |
| `vout` | 11 | 0.80601 fF |
| `vinn` | 14 | 0.55802 fF |
| `vinp` | 11 | 0.43941 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 11 | 0.80601 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C129` | `vdda` | `gnda` | 33.4134 fF |
| `C127` | `VB4` | `gnda` | 17.5575 fF |
| `C8` | `vdda` | `VOUTN` | 7.40578 fF |
| `C122` | `net043` | `gnda` | 3.7837 fF |
| `C123` | `VB3` | `gnda` | 3.52644 fF |
| `C117` | `VOUTN` | `gnda` | 2.82832 fF |
| `C60` | `net1` | `vdda` | 2.13782 fF |
| `C128` | `net31` | `gnda` | 1.63596 fF |
| `C124` | `net063` | `gnda` | 1.50251 fF |
| `C2` | `vdda` | `net050` | 1.3789 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
