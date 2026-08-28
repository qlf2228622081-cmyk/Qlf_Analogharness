# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/ramos_pfc_pin_3/cand_0001/layout/ramos_pfc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 114
- Total listed capacitance: 1758.08 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 997.731 fF |
| `vdda` | 17 | 631.197 fF |
| `VB4` | 13 | 306.094 fF |
| `net050` | 13 | 288.861 fF |
| `net31` | 13 | 271.744 fF |
| `VB3` | 17 | 193.072 fF |
| `net049` | 11 | 118.34 fF |
| `vout` | 8 | 114.514 fF |
| `net1` | 17 | 94.5903 fF |
| `DM_2` | 14 | 90.894 fF |
| `net063` | 13 | 90.5127 fF |
| `vinn` | 11 | 83.8641 fF |
| `vinp` | 10 | 83.1606 fF |
| `net54` | 11 | 39.4005 fF |
| `net56` | 10 | 39.1752 fF |
| `VOUTN` | 13 | 37.2148 fF |
| `DM_1` | 11 | 18.5644 fF |
| `net043` | 9 | 17.2403 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 8 | 114.514 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C113` | `vdda` | `gnda` | 293.36 fF |
| `C102` | `VB4` | `gnda` | 237.11 fF |
| `C35` | `net050` | `vdda` | 191.7 fF |
| `C112` | `net31` | `gnda` | 116.94 fF |
| `C109` | `net049` | `gnda` | 82.572 fF |
| `C106` | `VB3` | `gnda` | 75.545 fF |
| `C36` | `vdda` | `net1` | 65.681 fF |
| `C68` | `net31` | `vinn` | 57.4979 fF |
| `C93` | `net31` | `vinp` | 57.4979 fF |
| `C111` | `net050` | `gnda` | 41.4319 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
