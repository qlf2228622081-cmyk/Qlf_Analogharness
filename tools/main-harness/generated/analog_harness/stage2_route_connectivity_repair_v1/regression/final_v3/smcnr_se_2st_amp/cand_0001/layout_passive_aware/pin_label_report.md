# Sky130 Pin Label Postprocess

## Summary

- Input GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/case/SMCNR_SE_2st_AMP.sky130.gds`
- Output GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/case/SMCNR_SE_2st_AMP.sky130.pinned.gds`
- ioPin file: `generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/case/SMCNR_SE_2st_AMP.ioPin`
- Target cell: `SMCNR_SE_2st_AMP_flat`
- Top-port filtering: disabled
- Added TEXT labels: 10
- Existing geometry and existing TEXT records are preserved.
- This is a non-destructive experimental postprocess, not final native Sky130 export.

## Top-Port Filter

- Top-port filtering was not requested.
- Warning: all ioPin entries are treated as pins, including any internal routed nets present in ioPin.

## Added Labels

| pin | ioPin layer | ioPin box | label center | Sky130 label purpose | GDS layer | texttype |
| --- | ---: | --- | --- | --- | ---: | ---: |
| vdda | 6 | (-72900, 38575) - (113700, 40375) | (20400, 39475) | met5.label | 72 | 5 |
| gnda | 6 | (-72900, -3700) - (113700, -1900) | (20400, -2800) | met5.label | 72 | 5 |
| vin | 1 | (21350, 36950) - (25650, 37050) | (23500, 37000) | li1.label | 67 | 5 |
| vip | 1 | (15150, 36950) - (19450, 37050) | (17300, 37000) | li1.label | 67 | 5 |
| ibias | 1 | (150, 16950) - (183850, 17050) | (92000, 17000) | li1.label | 67 | 5 |
| vout | 2 | (32550, 1550) - (32650, 3450) | (32600, 2500) | met1.label | 68 | 5 |
| outp | 2 | (25550, 14150) - (25650, 20450) | (25600, 17300) | met1.label | 68 | 5 |
| outn | 3 | (15150, 2350) - (15250, 14450) | (15200, 8400) | met2.label | 69 | 5 |
| net53 | 2 | (19350, 19750) - (19450, 21850) | (19400, 20800) | met1.label | 68 | 5 |
| net027 | 2 | (8350, 13950) - (37250, 14050) | (22800, 14000) | met1.label | 68 | 5 |

## Notes

- ioPin layer 1 is mapped to `li1.label` `67/5`.
- ioPin layer 2 is mapped to `met1.label` `68/5`.
- ioPin layer 6 is mapped to `met5.label` `72/5`.
- The older MAGICAL TEXT records on `131/0` and `136/0` are intentionally retained for comparison.
- If Magic still extracts anonymous internal node names, the next check is whether Magic expects pin shapes in addition to labels.
