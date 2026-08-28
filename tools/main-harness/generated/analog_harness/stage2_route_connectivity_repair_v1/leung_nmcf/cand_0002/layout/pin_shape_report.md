# Sky130 Pin Shape Postprocess

## Summary

- Input GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.sky130.pinned.gds`
- Output GDS: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.sky130.pinned_shapes.gds`
- ioPin file: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3.ioPin`
- Target cell: `leung_nmcf_pin_3_flat`
- Top-port filtering: enabled
- Added pin-purpose BOUNDARY elements: 5
- Existing drawing geometry, old TEXT, and new label TEXT are preserved.
- This is an experimental postprocess, not final native Sky130 export.

## Top-Port Filter

- Netlist: `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002/case/leung_nmcf_pin_3_cand_0002.layout_mos_only.sp`
- Top cell: `leung_nmcf_pin_3`
- Top ports: gnda, vdda, vinn, vinp, vout
- Processed pins: gnda, vdda, vinn, vinp, vout
- Skipped internal nets: net050, net049, net013, net043, VOUTN, net063, net31, DM_2, VB3, DM_1, VB4, net54, net56

| skipped net | skipped reason |
| --- | --- |
| net050 | not in top subckt port list |
| net049 | not in top subckt port list |
| net013 | not in top subckt port list |
| net043 | not in top subckt port list |
| VOUTN | not in top subckt port list |
| net063 | not in top subckt port list |
| net31 | not in top subckt port list |
| DM_2 | not in top subckt port list |
| VB3 | not in top subckt port list |
| DM_1 | not in top subckt port list |
| VB4 | not in top subckt port list |
| net54 | not in top subckt port list |
| net56 | not in top subckt port list |

## Local PDK Datatype Confirmation

| purpose | GDS layer/datatype | source |
| --- | --- | --- |
| li1.label | 67/5 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |
| li1.pin | 67/16 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |
| met1.label | 68/5 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |
| met1.pin | 68/16 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |
| met5.label | 72/5 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |
| met5.pin | 72/16 | KLayout `sky130A.lyp`, `sky130A.map`; Magic `sky130A.tech` |

Checked PDK files:
- `libs.tech/klayout/tech/sky130A.lyp`
- `libs.tech/klayout/tech/sky130A.map`
- `libs.tech/magic/sky130A.tech`
- `libs.tech/magic/sky130A-GDS.tech`

## Added Pin Shapes

| pin | ioPin layer | box | Sky130 pin purpose | GDS layer | datatype | expected drawing layer | expected label layer |
| --- | ---: | --- | --- | ---: | ---: | --- | --- |
| gnda | 6 | (-27700, -4300) - (144100, -2500) | met5.pin | 72 | 16 | met5.drawing 72/20 | met5.label 72/5 |
| vdda | 6 | (-27700, 24575) - (144100, 26375) | met5.pin | 72 | 16 | met5.drawing 72/20 | met5.label 72/5 |
| vinn | 1 | (53950, 4750) - (57250, 4850) | li1.pin | 67 | 16 | li1.drawing 67/20 | li1.label 67/5 |
| vinp | 1 | (59150, 4750) - (62450, 4850) | li1.pin | 67 | 16 | li1.drawing 67/20 | li1.label 67/5 |
| vout | 1 | (36350, 8950) - (40250, 9050) | li1.pin | 67 | 16 | li1.drawing 67/20 | li1.label 67/5 |

## Notes

- Pin shape boxes are copied directly from `inverter_core.ioPin`.
- The output GDS keeps the existing `131/0` and `136/0` TEXT labels and the Sky130 label-purpose TEXT labels from the previous postprocess.
- This experiment tests whether Magic extraction needs both label TEXT and pin-purpose geometry to preserve top-level port names.
