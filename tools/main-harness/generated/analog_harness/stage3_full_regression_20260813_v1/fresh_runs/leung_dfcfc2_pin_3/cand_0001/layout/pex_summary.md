# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_dfcfc2_pin_3/cand_0001/layout/leung_dfcfc2_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 106
- Total listed capacitance: 513.117 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 18 | 311.051 fF |
| `net31` | 12 | 198.9 fF |
| `vdda` | 17 | 110.799 fF |
| `VB4` | 16 | 75.7542 fF |
| `vinp` | 4 | 55.7667 fF |
| `vinn` | 4 | 55.7449 fF |
| `VB3` | 16 | 50.9144 fF |
| `net063` | 13 | 32.01 fF |
| `DM_2` | 7 | 31.1571 fF |
| `net1` | 11 | 20.8917 fF |
| `net050` | 14 | 16.7569 fF |
| `VOUTN` | 9 | 11.625 fF |
| `net043` | 12 | 10.3487 fF |
| `net54` | 7 | 9.15642 fF |
| `net2` | 12 | 9.04829 fF |
| `net56` | 8 | 9.00356 fF |
| `DM_1` | 10 | 6.09588 fF |
| `vout` | 10 | 5.7062 fF |
| `net049` | 12 | 5.50419 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 10 | 5.7062 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C105` | `net31` | `gnda` | 93.4841 fF |
| `C104` | `vdda` | `gnda` | 81.8011 fF |
| `C96` | `VB4` | `gnda` | 55.2309 fF |
| `C15` | `net31` | `vinn` | 38.6944 fF |
| `C21` | `net31` | `vinp` | 38.6944 fF |
| `C97` | `VB3` | `gnda` | 20.124 fF |
| `C40` | `vdda` | `net1` | 11.9458 fF |
| `C29` | `net31` | `DM_2` | 10.5044 fF |
| `C20` | `net31` | `net063` | 10.5023 fF |
| `C101` | `vinn` | `gnda` | 9.15954 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
