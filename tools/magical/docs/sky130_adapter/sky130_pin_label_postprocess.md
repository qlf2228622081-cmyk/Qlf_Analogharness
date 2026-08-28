# Sky130 Pin Label Postprocess

## Summary

- Input GDS: `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers_metal/Leung_DFCFC2_Pin_3.b1_containment.gds`
- Output GDS: `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers_metal/Leung_DFCFC2_Pin_3.b1_vinn4.gds`
- ioPin file: `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_expand_nf_keep_multi/Leung_DFCFC2_Pin_3.ioPin`
- Target cell: `Leung_DFCFC2_Pin_3_flat`
- Top-port filtering: enabled
- Excluded pins: vinn
- Added TEXT labels: 5
- Existing geometry and existing TEXT records are preserved.
- This is a non-destructive experimental postprocess, not final native Sky130 export.

## Top-Port Filter

- Netlist: `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_expand_nf_keep_multi/Leung_DFCFC2_Pin_3.sp`
- Top cell: `Leung_DFCFC2_Pin_3`
- Top ports: gnda, vdda, vinn, vinp, vout, Ib
- Processed pins: gnda, vdda, vinn, vinp, vout, Ib
- Skipped internal nets: net050, net049, net043, net2, voutn, net063, net31, dm_2, vb3, dm_1, vb4, net54, net56

| skipped net | skipped reason |
| --- | --- |
| net050 | not in top subckt port list |
| net049 | not in top subckt port list |
| net043 | not in top subckt port list |
| net2 | not in top subckt port list |
| voutn | not in top subckt port list |
| net063 | not in top subckt port list |
| net31 | not in top subckt port list |
| dm_2 | not in top subckt port list |
| vb3 | not in top subckt port list |
| dm_1 | not in top subckt port list |
| vb4 | not in top subckt port list |
| net54 | not in top subckt port list |
| net56 | not in top subckt port list |

## Added Labels

| pin | ioPin layer | ioPin box | label center | Sky130 label purpose | GDS layer | texttype |
| --- | ---: | --- | --- | --- | ---: | ---: |
| gnda | 6 | (-700, -4100) - (20700, -2300) | (10000, -3200) | met5.label | 72 | 5 |
| vdda | 6 | (-700, 22775) - (20700, 24575) | (10000, 23675) | met5.label | 72 | 5 |
| vinp | 2 | (11950, 10650) - (11960, 10740) | (11955, 10695) | met1.label | 68 | 5 |
| vout | 2 | (7240, 950) - (9160, 1050) | (8200, 1000) | met1.label | 68 | 5 |
| Ib | 2 | (1350, 12750) - (5960, 12850) | (3655, 12800) | met1.label | 68 | 5 |

## Notes

- ioPin layer 1 is mapped to `li1.label` `67/5`.
- ioPin layer 2 is mapped to `met1.label` `68/5`.
- ioPin layer 3 is mapped to `met2.label` `69/5`.
- ioPin layer 6 is mapped to `met5.label` `72/5`.
- The older MAGICAL TEXT records on `131/0` and `136/0` are intentionally retained for comparison.
- If Magic still extracts anonymous internal node names, the next check is whether Magic expects pin shapes in addition to labels.
