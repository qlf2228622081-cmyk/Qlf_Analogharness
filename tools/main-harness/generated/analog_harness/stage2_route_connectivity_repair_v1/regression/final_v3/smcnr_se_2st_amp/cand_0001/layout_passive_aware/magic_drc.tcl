puts "SKY130_CASE_DRC: reading verification GDS"
gds read generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001/case/SMCNR_SE_2st_AMP.sky130.pinned.gds
if {[catch {load SMCNR_SE_2st_AMP_flat} load_error]} {
    puts stderr "ERROR: failed to load SMCNR_SE_2st_AMP_flat"
    puts stderr $load_error
    quit -noprompt
}
drc check
drc count
quit -noprompt
