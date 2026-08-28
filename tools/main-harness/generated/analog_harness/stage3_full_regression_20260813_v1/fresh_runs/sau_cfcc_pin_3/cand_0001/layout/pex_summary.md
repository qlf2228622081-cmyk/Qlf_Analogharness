# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/sau_cfcc_pin_3/cand_0001/layout/sau_cfcc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 99
- Total listed capacitance: 227.913 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 157.497 fF |
| `vdda` | 17 | 76.2143 fF |
| `VB4` | 13 | 61.9221 fF |
| `VB3` | 16 | 31.9042 fF |
| `net043` | 7 | 21.4842 fF |
| `net013` | 14 | 16.089 fF |
| `net050` | 13 | 12.1513 fF |
| `net063` | 11 | 11.1676 fF |
| `DM_2` | 12 | 10.9614 fF |
| `net54` | 11 | 10.4086 fF |
| `net31` | 12 | 9.79172 fF |
| `VOUTN` | 10 | 9.28513 fF |
| `net049` | 7 | 8.4117 fF |
| `net56` | 6 | 7.99203 fF |
| `DM_1` | 7 | 3.6662 fF |
| `vout` | 6 | 2.41469 fF |
| `vinn` | 9 | 2.2339 fF |
| `vinp` | 10 | 2.23005 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 6 | 2.41469 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C96` | `VB4` | `gnda` | 49.3664 fF |
| `C97` | `vdda` | `gnda` | 45.8137 fF |
| `C82` | `net043` | `gnda` | 17.2847 fF |
| `C89` | `VB3` | `gnda` | 13.8193 fF |
| `C24` | `net013` | `vdda` | 10.3361 fF |
| `C77` | `vdda` | `net050` | 7.47774 fF |
| `C33` | `VOUTN` | `vdda` | 5.27858 fF |
| `C94` | `DM_2` | `gnda` | 5.14082 fF |
| `C85` | `net049` | `gnda` | 4.77615 fF |
| `C93` | `net063` | `gnda` | 4.44749 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
