# Sky130 Pin Label Postprocess

## Summary

- Input GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/case/fan_smc_pin_3.sky130.gds`
- Output GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/case/fan_smc_pin_3.sky130.pinned.gds`
- ioPin file: `generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008/case/fan_smc_pin_3.ioPin`
- Target cell: `fan_smc_pin_3_flat`
- Top-port filtering: disabled
- Added TEXT labels: 18
- Existing geometry and existing TEXT records are preserved.
- This is a non-destructive experimental postprocess, not final native Sky130 export.

## Top-Port Filter

- Top-port filtering was not requested.
- Warning: all ioPin entries are treated as pins, including any internal routed nets present in ioPin.

## Added Labels

| pin | ioPin layer | ioPin box | label center | Sky130 label purpose | GDS layer | texttype |
| --- | ---: | --- | --- | --- | ---: | ---: |
| gnda | 6 | (-1100, -4300) - (105100, -2500) | (52000, -3400) | met5.label | 72 | 5 |
| vdda | 6 | (-1100, 34175) - (105100, 35975) | (52000, 35075) | met5.label | 72 | 5 |
| vinn | 1 | (28350, 9550) - (34850, 9650) | (31600, 9600) | li1.label | 67 | 5 |
| vinp | 1 | (69150, 9550) - (75650, 9650) | (72400, 9600) | li1.label | 67 | 5 |
| vout | 2 | (44150, 15750) - (44250, 19050) | (44200, 17400) | met1.label | 68 | 5 |
| net050 | 2 | (41550, 12550) - (41650, 17450) | (41600, 15000) | met1.label | 68 | 5 |
| net049 | 2 | (2550, 15750) - (2650, 17650) | (2600, 16700) | met1.label | 68 | 5 |
| net013 | 1 | (750, 1350) - (103250, 1450) | (52000, 1400) | li1.label | 67 | 5 |
| net043 | 2 | (23750, 20950) - (30050, 21050) | (26900, 21000) | met1.label | 68 | 5 |
| VOUTN | 1 | (25350, 14150) - (51050, 14250) | (38200, 14200) | li1.label | 67 | 5 |
| net063 | 2 | (70950, 6150) - (71050, 23250) | (71000, 14700) | met1.label | 68 | 5 |
| net31 | 2 | (35150, -250) - (35250, 5050) | (35200, 2400) | met1.label | 68 | 5 |
| DM_2 | 2 | (32950, 6150) - (33050, 23250) | (33000, 14700) | met1.label | 68 | 5 |
| VB3 | 2 | (24950, 9350) - (25050, 20850) | (25000, 15100) | met1.label | 68 | 5 |
| DM_1 | 2 | (24150, 6150) - (24250, 20850) | (24200, 13500) | met1.label | 68 | 5 |
| VB4 | 2 | (48550, 3950) - (48650, 26650) | (48600, 15300) | met1.label | 68 | 5 |
| net54 | 1 | (27150, 27950) - (52850, 28050) | (40000, 28000) | li1.label | 67 | 5 |
| net56 | 1 | (550, 25550) - (26250, 25650) | (13400, 25600) | li1.label | 67 | 5 |

## Notes

- ioPin layer 1 is mapped to `li1.label` `67/5`.
- ioPin layer 2 is mapped to `met1.label` `68/5`.
- ioPin layer 6 is mapped to `met5.label` `72/5`.
- The older MAGICAL TEXT records on `131/0` and `136/0` are intentionally retained for comparison.
- If Magic still extracts anonymous internal node names, the next check is whether Magic expects pin shapes in addition to labels.
