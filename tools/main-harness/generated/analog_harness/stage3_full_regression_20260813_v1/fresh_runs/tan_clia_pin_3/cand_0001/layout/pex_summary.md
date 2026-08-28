# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/tan_clia_pin_3/cand_0001/layout/tan_clia_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 130
- Total listed capacitance: 134.281 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 88.4308 fF |
| `vdda` | 17 | 64.6923 fF |
| `VB4` | 15 | 24.221 fF |
| `VB3` | 17 | 16.3326 fF |
| `net1` | 15 | 13.8952 fF |
| `DM_1` | 16 | 12.0777 fF |
| `net050` | 16 | 7.13005 fF |
| `net5` | 16 | 6.61345 fF |
| `net8` | 15 | 6.28837 fF |
| `DM_2` | 15 | 6.28055 fF |
| `net31` | 14 | 5.29376 fF |
| `net3` | 14 | 5.29025 fF |
| `vout` | 15 | 3.27131 fF |
| `VOUTN` | 15 | 3.02763 fF |
| `net6` | 6 | 2.47082 fF |
| `net7` | 12 | 2.26529 fF |
| `vinn` | 13 | 0.49244 fF |
| `vinp` | 12 | 0.48766 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 15 | 3.27131 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C129` | `vdda` | `gnda` | 39.6033 fF |
| `C127` | `VB4` | `gnda` | 19.3268 fF |
| `C8` | `vdda` | `net1` | 9.21096 fF |
| `C85` | `vdda` | `DM_1` | 7.22756 fF |
| `C123` | `VB3` | `gnda` | 6.89894 fF |
| `C122` | `net3` | `gnda` | 3.5078 fF |
| `C116` | `net5` | `gnda` | 3.05557 fF |
| `C41` | `net050` | `vdda` | 2.9243 fF |
| `C113` | `net1` | `gnda` | 2.40537 fF |
| `C124` | `DM_2` | `gnda` | 2.20845 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
