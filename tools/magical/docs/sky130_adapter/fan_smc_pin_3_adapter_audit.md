# amp_dfcfc2 AnalogGym-to-MAGICAL Adapter Audit

## Summary

- Case: `fan_smc_pin_3`
- Top cell: `fan_smc_pin_3`
- Readiness: `candidate`
- Instances: 24
- Devices: `{"pfet": 12, "nfet": 12}`
- Unsupported models: `{}`
- Unresolved params: 0

## Ports

- `gnda`: ground
- `vdda`: power
- `vinn`: differential_input_minus
- `vinp`: differential_input_plus
- `vout`: output

## Blockers

- `large_case_for_first_adapter` (risk): The case is much larger than inverter_core/ota_core and should first pass a conversion-only smoke test.

## Model Counts

- `sky130_fd_pr__pfet_01v8`: 12 (supported)
- `sky130_fd_pr__nfet_01v8`: 12 (supported)

## Recommended Next Tasks

- Create an AnalogGym-to-MAGICAL conversion smoke test for the MOS-only subset.
- Evaluate W/L/M/nf expressions from AMP_DFCFC2_vars.spice and emit numeric MAGICAL parameters.
- Only after conversion smoke passes, add amp_dfcfc2 as an experimental registry case.

## Interpretation

`amp_dfcfc2` is a useful V2 target, but it is not ready to enter the existing MAGICAL Sky130 pipeline directly. The MOS devices use supported Sky130 1.8 V model names, and the AnalogGym vars file is enough to resolve the observed symbolic W/L/M expressions. The main adapter blocker is the MIM capacitor model `sky130_fd_pr__cap_mim_m3_1`, which is not in the current MAGICAL Sky130 support set. The next safe step is therefore a conversion-only smoke test before adding the case to the main registry.
