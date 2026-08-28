# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/hoilee_affc_pin_3/cand_0001/layout/hoilee_affc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 156
- Total listed capacitance: 272.485 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 20 | 184.069 fF |
| `vdda` | 20 | 92.5184 fF |
| `VB4` | 18 | 78.4091 fF |
| `VB3` | 19 | 48.0108 fF |
| `net013` | 16 | 19.0288 fF |
| `DM_2` | 19 | 16.4335 fF |
| `net063` | 17 | 15.9824 fF |
| `net050` | 18 | 13.0564 fF |
| `net31` | 14 | 11.4513 fF |
| `VOUTN` | 16 | 9.26937 fF |
| `net54` | 10 | 8.23994 fF |
| `net56` | 14 | 8.13043 fF |
| `net2` | 15 | 7.55056 fF |
| `net043` | 13 | 6.55336 fF |
| `net049` | 17 | 5.36985 fF |
| `net1` | 11 | 4.64197 fF |
| `net3` | 14 | 4.58697 fF |
| `DM_1` | 13 | 4.42529 fF |
| `vinn` | 8 | 2.54543 fF |
| `vinp` | 5 | 2.53759 fF |
| `vout` | 15 | 2.15939 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 15 | 2.15939 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C153` | `VB4` | `gnda` | 61.4521 fF |
| `C155` | `vdda` | `gnda` | 61.0927 fF |
| `C150` | `VB3` | `gnda` | 19.1025 fF |
| `C51` | `vdda` | `net013` | 12.838 fF |
| `C152` | `net063` | `gnda` | 6.45136 fF |
| `C154` | `net31` | `gnda` | 6.03862 fF |
| `C151` | `DM_2` | `gnda` | 6.03059 fF |
| `C42` | `VB3` | `net063` | 4.48383 fF |
| `C86` | `net2` | `vdda` | 4.35608 fF |
| `C11` | `net050` | `vdda` | 4.32184 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
