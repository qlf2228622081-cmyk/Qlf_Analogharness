# Sky130 Pin Label Postprocess

## Summary

- Input GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.sky130.gds`
- Output GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.sky130.pinned.gds`
- ioPin file: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.ioPin`
- Target cell: `leung_nmcf_pin_3_flat`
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
| gnda | 6 | (-27700, -4300) - (144100, -2500) | (58200, -3400) | met5.label | 72 | 5 |
| vdda | 6 | (-27700, 24575) - (144100, 26375) | (58200, 25475) | met5.label | 72 | 5 |
| vinn | 1 | (53950, 4750) - (57250, 4850) | (55600, 4800) | li1.label | 67 | 5 |
| vinp | 1 | (59150, 4750) - (62450, 4850) | (60800, 4800) | li1.label | 67 | 5 |
| vout | 1 | (36350, 8950) - (40250, 9050) | (38300, 9000) | li1.label | 67 | 5 |
| net050 | 2 | (39750, 7750) - (39850, 14050) | (39800, 10900) | met1.label | 68 | 5 |
| net049 | 2 | (34550, -250) - (34650, 10650) | (34600, 5200) | met1.label | 68 | 5 |
| net013 | 2 | (37950, 1350) - (38050, 4650) | (38000, 3000) | met1.label | 68 | 5 |
| net043 | 2 | (35750, 6150) - (35850, 13050) | (35800, 9600) | met1.label | 68 | 5 |
| VOUTN | 1 | (59950, 14550) - (76850, 14650) | (68400, 14600) | li1.label | 67 | 5 |
| net063 | 2 | (61550, 2950) - (61650, 18250) | (61600, 10600) | met1.label | 68 | 5 |
| net31 | 2 | (57550, -250) - (57650, 1650) | (57600, 700) | met1.label | 68 | 5 |
| DM_2 | 2 | (54750, 2950) - (54850, 18250) | (54800, 10600) | met1.label | 68 | 5 |
| VB3 | 2 | (36750, 2950) - (36850, 13850) | (36800, 8400) | met1.label | 68 | 5 |
| DM_1 | 1 | (39750, 12150) - (56650, 12250) | (48200, 12200) | li1.label | 67 | 5 |
| VB4 | 2 | (50350, 7150) - (50450, 18850) | (50400, 13000) | met1.label | 68 | 5 |
| net54 | 1 | (52950, 20750) - (72250, 20850) | (62600, 20800) | li1.label | 67 | 5 |
| net56 | 1 | (38550, 13550) - (57850, 13650) | (48200, 13600) | li1.label | 67 | 5 |

## Notes

- ioPin layer 1 is mapped to `li1.label` `67/5`.
- ioPin layer 2 is mapped to `met1.label` `68/5`.
- ioPin layer 6 is mapped to `met5.label` `72/5`.
- The older MAGICAL TEXT records on `131/0` and `136/0` are intentionally retained for comparison.
- If Magic still extracts anonymous internal node names, the next check is whether Magic expects pin shapes in addition to labels.
