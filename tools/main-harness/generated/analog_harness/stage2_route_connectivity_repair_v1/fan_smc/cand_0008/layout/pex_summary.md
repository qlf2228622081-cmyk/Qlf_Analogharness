# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/layout/fan_smc_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 115
- Total listed capacitance: 520.847 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 302.854 fF |
| `vdda` | 17 | 279.823 fF |
| `net013` | 16 | 113.569 fF |
| `VB4` | 13 | 80.5897 fF |
| `VB3` | 16 | 56.5218 fF |
| `net050` | 13 | 37.007 fF |
| `net31` | 13 | 30.4611 fF |
| `VOUTN` | 15 | 28.9305 fF |
| `net049` | 11 | 17.7544 fF |
| `net063` | 12 | 17.1078 fF |
| `DM_2` | 15 | 16.9867 fF |
| `vout` | 13 | 11.9045 fF |
| `net043` | 15 | 11.1884 fF |
| `net56` | 8 | 10.4624 fF |
| `net54` | 8 | 10.2113 fF |
| `DM_1` | 12 | 8.79028 fF |
| `vinn` | 10 | 3.79569 fF |
| `vinp` | 6 | 3.73733 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 13 | 11.9045 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C114` | `vdda` | `gnda` | 140.91 fF |
| `C35` | `net013` | `vdda` | 78.745 fF |
| `C112` | `VB4` | `gnda` | 61.3804 fF |
| `C107` | `VB3` | `gnda` | 22.7896 fF |
| `C41` | `vdda` | `net050` | 22.283 fF |
| `C100` | `net013` | `gnda` | 19.6674 fF |
| `C2` | `VOUTN` | `vdda` | 18.8199 fF |
| `C113` | `net31` | `gnda` | 12.3866 fF |
| `C102` | `net049` | `gnda` | 10.3197 fF |
| `C105` | `net043` | `gnda` | 6.73537 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
