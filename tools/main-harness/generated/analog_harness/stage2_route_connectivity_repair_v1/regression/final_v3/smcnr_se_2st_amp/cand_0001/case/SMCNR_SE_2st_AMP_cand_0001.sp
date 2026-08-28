.subckt SMCNR_SE_2st_AMP vdda gnda vin vip ibias vout
xm1 outp outp gnda gnda nch_mac l=10u w=2u multi=1 nf=1
xm3 outn outp gnda gnda nch_mac l=10u w=2u multi=1 nf=1
xm7 ibias ibias vdda vdda pch_mac l=10u w=1u multi=1 nf=1
xm6 net53 ibias vdda vdda pch_mac l=10u w=1u multi=4 nf=1
xm5 vout ibias vdda vdda pch_mac l=10u w=0.6u multi=18 nf=1
xm2 outn vip net53 vdda pch_mac l=4u w=15u multi=1 nf=1
xm0 outp vin net53 vdda pch_mac l=4u w=15u multi=1 nf=1
xm4 vout outn gnda gnda nch_mac l=10u w=1.78u multi=8 nf=1
xr0 net027 vout gnda rppolywo_m lr=4e-6 wr=400e-9 multi=1 m=1 series=17 segspace=250e-9
xc0 outn net027 cfmom_2t nr=24 lr=10e-6 w=70e-9 s=70e-9 stm=2 spm=5 multi=1 ftip=140e-9
.ends SMCNR_SE_2st_AMP
