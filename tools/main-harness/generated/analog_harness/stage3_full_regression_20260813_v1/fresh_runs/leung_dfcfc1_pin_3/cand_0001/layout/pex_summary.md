# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_dfcfc1_pin_3/cand_0001/layout/leung_dfcfc1_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 142
- Total listed capacitance: 1351.17 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 18 | 789.794 fF |
| `vdda` | 18 | 588.292 fF |
| `net050` | 13 | 334.198 fF |
| `net049` | 16 | 253.798 fF |
| `net31` | 16 | 188.441 fF |
| `vout` | 12 | 173.143 fF |
| `VB4` | 17 | 58.6889 fF |
| `vinp` | 15 | 55.3944 fF |
| `vinn` | 12 | 55.0295 fF |
| `net043` | 17 | 47.7913 fF |
| `VB3` | 17 | 41.0018 fF |
| `net063` | 17 | 32.7007 fF |
| `DM_2` | 15 | 32.4285 fF |
| `net013` | 18 | 20.548 fF |
| `VOUTN` | 14 | 8.79611 fF |
| `net54` | 11 | 8.72812 fF |
| `net56` | 12 | 8.59722 fF |
| `DM_1` | 13 | 3.76274 fF |
| `net1` | 13 | 1.20903 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 12 | 173.143 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C141` | `vdda` | `gnda` | 272.18 fF |
| `C79` | `vdda` | `net050` | 239.65 fF |
| `C127` | `net049` | `gnda` | 220.13 fF |
| `C140` | `net31` | `gnda` | 82.8544 fF |
| `C138` | `vout` | `gnda` | 77.289 fF |
| `C129` | `VB4` | `gnda` | 45.195 fF |
| `C139` | `net050` | `gnda` | 40.3783 fF |
| `C10` | `vinn` | `net31` | 38.6972 fF |
| `C26` | `net31` | `vinp` | 38.6972 fF |
| `C78` | `vdda` | `vout` | 33.4221 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
