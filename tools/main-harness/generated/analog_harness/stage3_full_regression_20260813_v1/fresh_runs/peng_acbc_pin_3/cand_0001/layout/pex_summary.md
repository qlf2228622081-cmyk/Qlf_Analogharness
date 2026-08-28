# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/peng_acbc_pin_3/cand_0001/layout/peng_acbc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 127
- Total listed capacitance: 251.969 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 18 | 169.5 fF |
| `vdda` | 18 | 87.9553 fF |
| `VB4` | 14 | 63.2102 fF |
| `VB3` | 17 | 44.6108 fF |
| `net013` | 17 | 21.5307 fF |
| `DM_2` | 16 | 18.2963 fF |
| `net063` | 18 | 17.9722 fF |
| `net31` | 12 | 10.8013 fF |
| `net050` | 16 | 10.6132 fF |
| `VOUTN` | 11 | 9.23938 fF |
| `net043` | 14 | 9.04116 fF |
| `net54` | 7 | 8.06171 fF |
| `net56` | 10 | 8.00054 fF |
| `net049` | 11 | 6.56254 fF |
| `net1` | 10 | 6.16746 fF |
| `DM_1` | 14 | 5.05533 fF |
| `vout` | 10 | 2.68355 fF |
| `vinn` | 12 | 2.36332 fF |
| `vinp` | 9 | 2.27407 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 10 | 2.68355 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C126` | `vdda` | `gnda` | 56.8312 fF |
| `C124` | `VB4` | `gnda` | 50.8225 fF |
| `C120` | `VB3` | `gnda` | 17.8037 fF |
| `C99` | `vdda` | `net013` | 14.4659 fF |
| `C122` | `net063` | `gnda` | 7.20411 fF |
| `C119` | `net043` | `gnda` | 6.64349 fF |
| `C123` | `DM_2` | `gnda` | 6.33966 fF |
| `C105` | `VB3` | `net063` | 5.0566 fF |
| `C12` | `VB3` | `DM_2` | 4.86792 fF |
| `C22` | `net56` | `VB3` | 4.37669 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
