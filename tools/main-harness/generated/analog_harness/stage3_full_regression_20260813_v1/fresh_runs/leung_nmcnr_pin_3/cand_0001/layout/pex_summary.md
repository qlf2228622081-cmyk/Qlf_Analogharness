# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage3_full_regression_20260813_v1/fresh_runs/leung_nmcnr_pin_3/cand_0001/layout/leung_nmcnr_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 118
- Total listed capacitance: 274.778 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 175.462 fF |
| `vdda` | 17 | 117.562 fF |
| `VB4` | 15 | 61.9095 fF |
| `net013` | 16 | 47.3157 fF |
| `VB3` | 16 | 42.1073 fF |
| `net063` | 15 | 14.6514 fF |
| `DM_2` | 14 | 14.0703 fF |
| `net31` | 13 | 12.2815 fF |
| `vout` | 16 | 9.95174 fF |
| `VOUTN` | 11 | 8.96266 fF |
| `net56` | 12 | 8.41353 fF |
| `net050` | 16 | 7.95483 fF |
| `net54` | 8 | 7.85811 fF |
| `net043` | 10 | 6.76194 fF |
| `DM_1` | 12 | 5.01368 fF |
| `net049` | 10 | 4.52147 fF |
| `vinn` | 11 | 2.40177 fF |
| `vinp` | 7 | 2.3578 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 16 | 9.95174 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C117` | `vdda` | `gnda` | 69.7895 fF |
| `C115` | `VB4` | `gnda` | 49.0282 fF |
| `C46` | `net013` | `vdda` | 31.5291 fF |
| `C111` | `VB3` | `gnda` | 16.3893 fF |
| `C103` | `net013` | `gnda` | 7.7065 fF |
| `C113` | `DM_2` | `gnda` | 5.5135 fF |
| `C116` | `net31` | `gnda` | 5.02536 fF |
| `C114` | `net063` | `gnda` | 5.01275 fF |
| `C110` | `net043` | `gnda` | 4.50834 fF |
| `C31` | `net56` | `VB3` | 4.43592 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
