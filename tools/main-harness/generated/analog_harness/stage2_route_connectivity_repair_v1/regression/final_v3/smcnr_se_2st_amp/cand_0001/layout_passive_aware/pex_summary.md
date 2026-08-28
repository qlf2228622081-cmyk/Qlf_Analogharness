# Magic PEX Summary

- Raw extracted netlist: `/home/to/eda/tools/src/MAGICAL/generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/layout_passive_aware/SMCNR_SE_2st_AMP_extracted.raw.spice`
- Parasitic capacitor count: 34
- Total listed capacitance: 432.739 fF

## Per-Node Capacitance

| Node | Capacitor count | Sum connected capacitance |
| --- | --- | --- |
| `gnda` | 8 | 202.934 fF |
| `vdda` | 8 | 194.549 fF |
| `outn` | 7 | 183.123 fF |
| `vout` | 8 | 172.429 fF |
| `ibias` | 8 | 92.1581 fF |
| `outp` | 7 | 9.73664 fF |
| `net53` | 8 | 5.48574 fF |
| `vip` | 7 | 2.53064 fF |
| `vin` | 7 | 2.5301 fF |

## Output Node Estimate

| Node | Connected capacitor count | Sum connected capacitance |
| --- | ---: | ---: |
| `vout` | 8 | 172.429 fF |

## Largest 10 Capacitors

| Cap | Node 1 | Node 2 | Value |
| --- | --- | --- | --- |
| `C18` | `vout` | `outn` | 137.14 fF |
| `C33` | `vdda` | `gnda` | 114.49 fF |
| `C9` | `ibias` | `vdda` | 68.4154 fF |
| `C30` | `outn` | `gnda` | 43.0951 fF |
| `C26` | `vout` | `gnda` | 21.7724 fF |
| `C32` | `ibias` | `gnda` | 15.5865 fF |
| `C21` | `vout` | `vdda` | 7.50491 fF |
| `C27` | `outp` | `gnda` | 6.7746 fF |
| `C24` | `vout` | `ibias` | 5.87092 fF |
| `C8` | `vdda` | `net53` | 1.66403 fF |

## Note

This is a PEX summary only. The connectivity LVS netlists intentionally remove
these capacitors, while the raw extracted netlist keeps them for later analysis.
