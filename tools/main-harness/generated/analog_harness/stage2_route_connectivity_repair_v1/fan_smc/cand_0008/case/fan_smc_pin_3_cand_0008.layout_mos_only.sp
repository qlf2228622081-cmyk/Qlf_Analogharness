.subckt fan_smc_pin_3 gnda vdda vinn vinp vout
xm11 vout net050 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=32 nf=1
xm7 net049 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm10 net043 net050 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=8 nf=1
xm6 net050 VOUTN vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm5 VOUTN VOUTN vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm9 net063 vinp net31 net31 sky130_fd_pr__pfet_01v8 l=1.4u w=2.9u multi=4 nf=1
xm8 DM_2 vinn net31 net31 sky130_fd_pr__pfet_01v8 l=1.4u w=2.9u multi=4 nf=1
xm4 net31 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=64 nf=1
xm3 VB3 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm2 DM_1 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm1 VB4 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm0 net013 net013 vdda vdda sky130_fd_pr__pfet_01v8 l=1.4u w=1u multi=16 nf=1
xm23 vout net049 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm22 net049 net043 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1.4u multi=4 nf=1
xm21 net043 net043 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1.4u multi=4 nf=1
xm19 DM_2 VB4 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=32 nf=1
xm15 VOUTN VB3 DM_2 gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm20 net063 VB4 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=32 nf=1
xm16 net050 VB3 net063 gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm17 net54 VB4 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm14 VB3 VB3 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=4 nf=1
xm12 VB4 VB3 net54 gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm18 net56 VB4 gnda gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
xm13 DM_1 VB3 net56 gnda sky130_fd_pr__nfet_01v8 l=1.4u w=1u multi=16 nf=1
.ends fan_smc_pin_3
