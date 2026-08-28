# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/qu2017_azc_pin_3/cand_0001/layout/qu2017_azc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 124
- Total listed capacitance: 162.418 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 20 | 100.292 fF |
| `vdda` | 20 | 84.5289 fF |
| `VB1` | 14 | 28.5605 fF |
| `VB4` | 11 | 13.5778 fF |
| `net051` | 11 | 10.2407 fF |
| `net019` | 13 | 9.48865 fF |
| `net055` | 12 | 8.8196 fF |
| `net094` | 7 | 7.39348 fF |
| `net049` | 14 | 6.99388 fF |
| `net050` | 12 | 6.86777 fF |
| `net043` | 8 | 6.7157 fF |
| `net063` | 17 | 6.6688 fF |
| `DM_2` | 12 | 6.62625 fF |
| `net057` | 8 | 6.14246 fF |
| `VOUTN` | 12 | 5.85701 fF |
| `net078` | 5 | 4.35658 fF |
| `net082` | 13 | 2.74858 fF |
| `net077` | 9 | 2.73589 fF |
| `vinn` | 9 | 2.2829 fF |
| `vinp` | 11 | 2.2659 fF |
| `vout` | 10 | 1.67224 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 10 | 1.67224 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C123` | `vdda` | `gnda` | 42.9369 fF |
| `C57` | `vdda` | `VB1` | 20.9925 fF |
| `C119` | `VB4` | `gnda` | 9.31418 fF |
| `C104` | `net051` | `gnda` | 8.06021 fF |
| `C113` | `net043` | `gnda` | 5.69934 fF |
| `C19` | `net055` | `vdda` | 5.49309 fF |
| `C105` | `net094` | `gnda` | 5.06091 fF |
| `C118` | `net049` | `gnda` | 4.46625 fF |
| `C85` | `vdda` | `net050` | 4.02879 fF |
| `C122` | `net019` | `gnda` | 3.87381 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
