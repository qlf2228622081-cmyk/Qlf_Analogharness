# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/yan_az_pin_3/cand_0001/layout/yan_az_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 114
- Total listed capacitance: 135.36 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 88.5667 fF |
| `vdda` | 17 | 81.7864 fF |
| `VB1` | 14 | 20.1455 fF |
| `net019` | 14 | 10.8361 fF |
| `VB4` | 16 | 10.2053 fF |
| `VOUTN` | 15 | 8.63836 fF |
| `net050` | 15 | 7.49556 fF |
| `DM_2` | 14 | 6.869 fF |
| `net063` | 15 | 6.70447 fF |
| `net094` | 13 | 5.97486 fF |
| `net057` | 10 | 4.09083 fF |
| `net077` | 12 | 3.51783 fF |
| `net082` | 12 | 3.46394 fF |
| `net078` | 5 | 2.84803 fF |
| `vout` | 11 | 2.52636 fF |
| `vinn` | 12 | 2.40368 fF |
| `vinp` | 10 | 2.32423 fF |
| `net051` | 6 | 2.32273 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 11 | 2.52636 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C113` | `vdda` | `gnda` | 53.2133 fF |
| `C93` | `vdda` | `VB1` | 13.5081 fF |
| `C110` | `VB4` | `gnda` | 6.62024 fF |
| `C87` | `vdda` | `VOUTN` | 5.6094 fF |
| `C112` | `net019` | `gnda` | 4.41856 fF |
| `C40` | `vdda` | `net050` | 3.97737 fF |
| `C98` | `VB1` | `gnda` | 3.73662 fF |
| `C106` | `net094` | `gnda` | 3.50396 fF |
| `C109` | `net063` | `gnda` | 3.04808 fF |
| `C111` | `DM_2` | `gnda` | 2.83773 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
