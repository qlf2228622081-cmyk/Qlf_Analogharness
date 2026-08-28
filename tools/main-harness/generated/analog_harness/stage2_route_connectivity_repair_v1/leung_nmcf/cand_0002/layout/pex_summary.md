# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/layout/leung_nmcf_pin_3_extracted.raw.spice`
- Parasitic capacitor count: 115
- Total listed capacitance: 232.137 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 17 | 155.514 fF |
| `vdda` | 17 | 81.7548 fF |
| `VB4` | 13 | 63.2266 fF |
| `VB3` | 16 | 42.1649 fF |
| `net013` | 16 | 23.9033 fF |
| `DM_2` | 15 | 15.6401 fF |
| `net063` | 16 | 15.538 fF |
| `net31` | 10 | 10.0149 fF |
| `net050` | 15 | 9.91791 fF |
| `net56` | 12 | 8.32676 fF |
| `VOUTN` | 13 | 8.21297 fF |
| `net54` | 7 | 8.13802 fF |
| `net043` | 13 | 6.90999 fF |
| `DM_1` | 13 | 4.96602 fF |
| `net049` | 8 | 4.76372 fF |
| `vout` | 11 | 2.08856 fF |
| `vinn` | 10 | 1.60248 fF |
| `vinp` | 8 | 1.59157 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 11 | 2.08856 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C114` | `vdda` | `gnda` | 52.0028 fF |
| `C112` | `VB4` | `gnda` | 49.8082 fF |
| `C109` | `VB3` | `gnda` | 16.6802 fF |
| `C56` | `net013` | `vdda` | 15.7762 fF |
| `C110` | `net063` | `gnda` | 6.02199 fF |
| `C111` | `DM_2` | `gnda` | 5.53996 fF |
| `C107` | `net043` | `gnda` | 4.91298 fF |
| `C100` | `net013` | `gnda` | 4.54802 fF |
| `C16` | `net063` | `VB3` | 4.47543 fF |
| `C10` | `net56` | `VB3` | 4.4305 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
