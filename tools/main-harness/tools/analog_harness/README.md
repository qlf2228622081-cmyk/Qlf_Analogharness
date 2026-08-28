# Analog Harness

This package connects the local AnalogGym GRPO optimizer to the existing
MAGICAL/Sky130 layout verification flow.

The first supported design is `SMCNR_SE_2st_AMP`. The historical MOS-only
projection run at `cand_0004` remains useful for MAGICAL placement/routing,
Sky130 remap, Magic DRC/extraction, connectivity LVS, and PEX evidence. Its
simulation metrics are superseded because that run predates measurement
contract `smc_two_stage_reference_bias_passives_vcm_v4`. Do not compare its
performance with v4 candidates or admit it to a v4 warm-start bank. The
historical command, acceptance criteria, and evidence boundary are recorded in
[`docs/analog_harness/smc_l6_reference_run.md`](../../docs/analog_harness/smc_l6_reference_run.md).

Passive evidence is tracked separately from that stable closure level. A later
experimental SMC track contains a native full-GDS passive trial at `cand_0031`:

- `best_closure_level=L6_post_layout_pvt`
- `best_passive_aware_scope=full_passive_inclusive_gds_lvs`
- `best_full_passive_inclusive_gds_lvs_proven=true`
- `best_native_passive_device_recognition_status=pass`

This experimental result does not replace the historical physical-verification
baseline or broaden its claim. The top-level config keeps the historical default
`verification.scope=mos_only_projection`; summaries and evidence packets expose
stronger passive scopes explicitly when the corresponding artifacts are
available. Do not infer passive-aware signoff from `L6_post_layout_pvt` alone.

The second supported circuit kind is a five-transistor OTA. It has a separate
port-aware simulation template, voltage-bias handling, automatic config
generation, and a validated MOS-only `L6_post_layout_pvt` reference run. The
reference passes TT/SS/FF simulation, placement/routing, DRC, connectivity LVS,
PEX, and post-layout performance gates.
See
[`docs/analog_harness/ota_m2_reference_run.md`](../../docs/analog_harness/ota_m2_reference_run.md)
for its evidence and scope.

## Feedback Routing

The controller uses one circuit-independent feedback path for SMC, OTA, and
newly initialized designs. Circuit configs describe ports, sizing variables,
measurement conditions, and targets; evidence type selects the repair owner:

| Evidence or failure | Blocking repair owner | Action |
| --- | --- | --- |
| Missing gain, GBW, PM, power, area, or operating-point target | `sizing_optimizer` | repair sizing |
| Sky130 model-bin mismatch | `sizing_optimizer` | propose model-safe sizing |
| ngspice/subcircuit runtime failure | `eda_runtime` | fix simulation environment |
| Placement, routing, or DRC failure | `layout_optimizer` | repair physical layout |
| Connectivity LVS mismatch | `connectivity_adapter` | diagnose net/device mapping |
| Magic extraction failure | `extraction_adapter` | repair extraction setup |
| Extracted MOS geometry/multiplicity mismatch | `layout_adapter` | repair gencell mapping |
| Missing passive extraction evidence | `passive_adapter` | repair passive implementation |
| Exhausted useful sizing envelope | `circuit_designer` | change compensation or topology |

Successful evidence advances through `L1` pre-layout nominal, `L4` physical
verification, `L5` post-layout nominal, and `L6` post-layout PVT. Knowledge is
archived only after the configured performance and closure gates pass; a failed
candidate remains diagnostic evidence and is routed back instead of entering
the reusable candidate bank.

Candidate selection is closure-first. A current measurement contract outranks
stale evidence, then closure level, clean physical verification, performance
feasibility, and finally scalar reward are compared in that order. This prevents
a high-reward pre-layout candidate from replacing an L6 physical baseline. The
same priority is used by the run summary and optimizer seed reuse.

Each summary also writes `feedback_trace.{json,md}` in the design run directory.
The trace links a source candidate's primary feedback request to the next
candidate's sizing changes and measured response. It marks both
`sizing_metric_response` and `physical_closure_recovery` transitions as proven
when their required evidence is present. For example, an SMC performance repair
can increase gain/GBW but exceed router capacity; the resulting
`layout_optimizer` request then replaces the stale sizing request and selects a
layout-safe repair on the next iteration.

For routing-sensitive designs, `optimizer.layout_repair_interpolation` can
bisect between the best physically verified sizing and the latest routing
failure. A failed midpoint narrows the next interval toward the verified point;
the default is `0.0` (reuse the verified point), while SMC enables `0.5`.
Passive-aware probing is only launched after the main layout passes, so a known
placement/routing failure is not rerun by the optional passive path.

Per-design MAGICAL JSON parameters can be supplied through
`layout.magical_config_overrides`. The candidate compiler merges these values
into each generated case config, then restores harness-owned fields such as the
candidate netlist and `resultDir`. SMC uses this to move the analog wire/via
table's 3x3-via transition from HPWL 120 um to 160 um; the same cand_0015 sizing
then closes as cand_0016 with DRC 0, LVS yes, and 3/3 PVT.

Generate an editable OTA config from a MAGICAL/Spectre netlist:

```bash
python3 -m tools.analog_harness.cli init-design \
  --netlist examples/ota_core_sky130_try/ota_core_magical.sp \
  --top-cell ota_core \
  --kind ota
```

Run the checked-in OTA configuration:

```bash
python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/ota_core.yaml \
  --max-candidates 1 \
  --layout-budget 1 \
  --no-frontend-results
```

The third supported circuit kind is `current_mirror`. Its template measures
reference-branch current, forced-output balance error, relative mirror error,
output/bias headroom, power, and area instead of applying OTA gain metrics.
Generate or run it with:

```bash
python3 -m tools.analog_harness.cli init-design \
  --netlist examples/current_mirror_sky130_try/current_mirror_magical.sp \
  --top-cell current_mirror_core \
  --kind current_mirror

python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/current_mirror_core.yaml \
  --max-candidates 1 \
  --layout-budget 1 \
  --no-frontend-results
```

The checked-in baseline reaches MOS-only `L6_post_layout_pvt`. Its power limit
is explicitly a local smoke qualification, not an externally sourced current
mirror requirement. See
[`docs/analog_harness/current_mirror_m3_reference_run.md`](../../docs/analog_harness/current_mirror_m3_reference_run.md).

The fourth supported circuit kind is a CMOS inverter. It uses rail-to-rail DC
and transient measurements for logic-high/low voltage, output swing,
propagation delay, average supply power, and active area. Generate or run it
with:

```bash
python3 -m tools.analog_harness.cli init-design \
  --netlist examples/inverter_sky130_try/inverter_clean.sp \
  --source-config examples/inverter_sky130_try/inverter_trial.json \
  --top-cell inverter_core \
  --kind inverter

python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/inverter_core.yaml \
  --max-candidates 1 \
  --layout-budget 1 \
  --no-frontend-results
```

Its checked-in smoke baseline reaches MOS-only `L6_post_layout_pvt`, including
TT/SS/FF simulation, DRC, connectivity LVS, PEX, and post-layout logic gates.

## Circuit Adapters And Regression

`adapters.py` is the shared circuit-kind registry. Each adapter binds a circuit
kind to its simulation template and, where supported, its netlist port inference
and initial-config builder. The controller, evidence model, feedback router,
archive gates, and closure levels stay circuit-independent. Adding another
circuit kind therefore starts with one adapter and one simulation template,
without adding another controller branch.

Run the fast regression against the checked-in SMC, OTA, current-mirror, and
inverter evidence:

```bash
python3 -m tools.analog_harness.cli regression
```

Run a real full-closure regression by cloning each manifest baseline into a new
candidate:

```bash
export ANALOG_GYM_ROOT=/path/to/AnalogGym-Opt
export SKY130A=/path/to/sky130A
python3 -m tools.analog_harness.cli regression --execute
```

Use `--design ota` (repeatable) to select individual manifest cases. Execute
mode checks Docker availability, Magic, Netgen, ngspice, and Sky130A before it
allocates any candidates. Reports are written to
`generated/analog_harness/regression/summary.{json,md}`. The regression manifest
is `configs/regression.yaml`; it intentionally treats historical SMC as a
physical-path baseline while OTA and current mirror must also pass their current
performance and measurement-contract gates.

Audit an SMC baseline and measure finite-difference sizing sensitivities before
starting a feedback run:

```bash
python3 -m tools.analog_harness.cli sensitivity \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --fraction 0.1
```

The report is written to `measurement_audit/sensitivity_report.{json,md}` in
the configured run directory. It records the bias direction and magnitude,
load, DC output and bias-node headroom, supply-power consistency, MOS operating
points, and objective-aware gain/GBW/area sensitivities. A failed
`operating_point_valid` check means the metrics may be diagnostic but must not
be treated as a valid performance baseline.

Use `op-sweep` to locate a valid common-mode and bias region before sizing:

```bash
python3 -m tools.analog_harness.cli op-sweep \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml
```

Use `reference-audit` to hold sizing fixed while separating common-mode and
external-load effects, and to record whether a target came from the same circuit:

```bash
python3 -m tools.analog_harness.cli reference-audit \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml
```

For SMC, the public AnalogGym snapshot does not include the referenced
TSMC180HV model library. Its original testbench uses VCM=0.9 V and a 10 pF
external load. The 4 MHz target came from AnalogGym-Opt's different 26-MOS
`amp_dfcfc2` Sky130 demo. The local 70 dB threshold has no external SMC
reference, and that DFCFC2 config actually targets 130 dB. Both SMC thresholds
therefore remain exploratory goals, not claimed original SMC specifications.

Use `reachability` before spending layout budget on a repeatedly missed target:

```bash
python3 -m tools.analog_harness.cli reachability \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml
```

The command searches configured coupled sizing slices, enforces gain, phase
margin, power, area, headroom, and output-current-balance constraints, and
reports a sampled-envelope bound. If the best constrained point remains well
below target, `FeedbackRouter` emits a blocking `circuit_designer` request for
compensation or topology redesign instead of repeatedly asking the sizing
optimizer to move variables already at their useful limits.

Promote the exact constrained sizing winner without generating a new random
candidate:

```bash
python3 -m tools.analog_harness.cli promote-candidate \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --candidate cand_0026
```

Run a controlled physical feedback perturbation from an existing candidate:

```bash
python3 -m tools.analog_harness.cli run-candidate \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --base-candidate cand_0026 \
  --set comp_cap_nr=24
```

Post-layout performance evidence uses extracted MOS devices and parasitics plus
calibrated source-passive overlays while native passive extraction remains
unsupported. Internal route labels preserve node identity, and the MOS geometry
gate rejects PEX performance when extracted effective `W`, `L`, or multiplicity
does not match the source candidate.

Screen a small sizing envelope across configured PVT corners before spending a
layout run:

```bash
python3 -m tools.analog_harness.cli pvt-search \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --base-candidate cand_0026
```

Promotion replaces prior skipped physical stages in that candidate state, then
runs layout verification, the configured passive probe, post-layout nominal
simulation, and PVT. The updated state is routed and archived using the same
performance and evidence gates as a normal harness run.

## Developer Setup

Clone the current development repository:

```bash
git clone https://github.com/Computing-Intelligent-Decision-Team/AnalogHarness.git
cd AnalogHarness
python3 -m pip install -r requirements.txt
```

Required external tools:

- Docker, used to run MAGICAL placement/routing.
- MAGICAL Docker image: `jayl940712/magical:latest`
- Docker Hub: <https://hub.docker.com/r/jayl940712/magical>
- MAGICAL upstream Docker instructions: <https://github.com/magical-eda/MAGICAL>
- Magic, `netgen-lvs`, ngspice, and an externally installed Sky130 PDK.

Check the toolchain first:

```bash
docker ps
docker image inspect jayl940712/magical:latest >/dev/null || docker pull jayl940712/magical:latest
magic --version
netgen-lvs -batch quit
ngspice --version
```

The GRPO adapter uses an external AnalogGym-Opt checkout; it is not vendored in
this repository. Set its location before running the harness:

```bash
export ANALOG_GYM_ROOT=/path/to/AnalogGym-Opt
```

Upstream: <https://github.com/Computing-Intelligent-Decision-Team/AnalogGym-Opt>

Install optional GRPO dependencies with:

```bash
python3 -m pip install -r requirements-grpo.txt
```

The repository does not include a bundled Sky130 PDK. Set
`SKY130A=/path/to/sky130A` for real layout, extraction, and simulation runs.

The controller first checks configured front-end sizing results. If a reusable
front-end candidate exists, it evaluates that candidate through the harness
before asking GRPO for a new sizing. If evidence shows a sizing repair is
needed, the next candidate is forced through the GRPO sizing adapter. Good
All evaluated candidates are saved to
`knowledge_transfer/proxy_feedback_dataset.jsonl`; only performance-feasible
candidates without a redesign request enter `warm_start_bank.json`.

Closure levels are evidence-based. `post_sim=proxy_fallback` does not count as
L5; a candidate with passing DRC/LVS/PEX but proxy post-sim remains
`L4_layout_verified_mos_only`. `post_sim=pass` promotes to
`L5_post_layout_nominal`; `pvt_sim=pass` promotes to `L6_post_layout_pvt`.
The summary command recomputes closure/reward from stored evidence so older
state files cannot overstate closure.

When post-layout ngspice reports a Sky130 binned-model mismatch, the controller
records `post_sim:sky130_model_bin_mismatch` as a sizing redesign request. The
GRPO adapter then proposes a `model_safe_sizing_repair` seed from the configured
`optimizer.model_safe_repair_values`. If that repaired sizing breaks layout
LVS, the regular layout-safe sizing repair path takes over on the next round.

For PEX post-layout simulation, Magic-extracted Sky130 MOS dimensions are
normalized for ngspice and projected onto nearest supported Sky130 model bins.
The generated post-layout netlist records `simulation_model_projection`; mixed
metric packets also record which fields came from ngspice and which fields were
filled by the deterministic proxy.

The simulator now writes full AC sweep, OP power, and transient waveform data.
It derives `dcgain`, `GBW` or `GBW_lower_bound`, `phase_margin`, `Power`,
`settlingTime`, `FOML`, and `FOMS` from ngspice outputs where available.
Pre-layout MAGICAL macro devices (`nch_mac`, `pch_mac`, `rppolywo_m`,
`cfmom_2t`) are projected into approximate Sky130 MOS/resistor/capacitor
primitives for ngspice; the evidence records
`prelayout_projection_scope=macro_to_sky130_approximation`.

Post-layout PVT is enabled in the SMC config with three corners:
`tt_1v8_27C`, `ss_1v62_125C`, and `ff_1v98_-25C`. The aggregate `pvt_sim`
packet records per-corner status and worst-case metrics.

Passive-aware LVS/PEX is probed separately as `passive_aware_lvs`. The adapter
records both the formal source-equivalent abstraction and the stronger native
full-GDS passive evidence:

- `xr0` is covered by a formal segmented-chain resistor abstraction and a
  native 31-device `sky130_fd_pr__res_xhigh_po` retarget.
- `xc0` is covered by a formal capacitor abstraction and a full-GDS native MIM
  capacitor replacement trial using `sky130_fd_pr__cap_mim_m3_1`.
- The canonical full-GDS trial inserts `m4_outside_stacks` terminal bridges,
  reruns Magic extraction/DRC, and reports native passive Netgen pass.

The canonical evidence is:

```text
generated/analog_harness/smcnr_se_2st_amp/cand_0031/layout_passive_existing_gds/resistor_remap_variants/native_cap_full_gds_trial/native_cap_full_gds_trial_summary.json
```

Because generated artifacts are intentionally ignored by Git, developers should
rerun the harness or copy archived evidence locally when they need to inspect
that JSON. The durable status narrative is tracked in
`docs/sky130_adapter/passive_aware_lvs_status.md`.

On Windows, the adapter resolves WSL distro selection explicitly and avoids the
default `docker-desktop` distro, so `magic` and IC LVS `netgen-lvs` are checked
and run from the configured `Ubuntu-24.04` environment. The Sky130 case
pipeline uses the external `SKY130A` path for Magic/Netgen/ngspice PDK files.

The Sky130 PDK generator and case pipeline also guard against CRLF line endings
in MAGICAL tech/LEF files. CRLF can break Anaroute's tech parser and surface
later as `parseGds` crashes; the generated trial PDK is now written as LF and
the pipeline fails early if a configured PDK file regresses.

The full-GDS diagnostic with a passive X offset plus local VDD repair keeps the
top-level ports complete and removes the supply-role corruption. A physical
route-label bridge probe injects route labels from MAGICAL `.gr`, derives two
small LI1 bridges from MOS split-net evidence, reruns Magic DRC/extraction, and
then runs formal passive R/C LVS. The integrated probe records
`route_bridge_count=2`, `route_bridge_drc_count=0`,
`route_bridge_mos_connectivity_status=pass`, and
`formal_passive_lvs_netgen_status=pass`. The native passive replacement trial
then proves direct passive device recognition for the SMC passive path.

Passive probes automatically derive a diagnostic
`mos_connectivity_repair_plan.v1` from comparator hints and run a
`formal_passive_mos_repair_lvs_trial` when needed. That repair trial is marked
`signoff_eligible=false`; it is a localization tool. The stronger native
full-GDS claim comes only from the dedicated native passive replacement and
retarget evidence.

The Sky130 adapter also has a route-net label probe
(`add_net_labels_from_gr_to_gds.py`) that injects labels from MAGICAL `.gr`
rectangles. On the current SMC full-GDS case it recovers most internal signal
names. The companion `add_mos_route_bridges_to_gds.py` tool now turns the two
source-pin opens into physical bridge candidates using `.pin`, `.gr`,
placement-log, and MOS split-net evidence. The formal bridge result and native
passive replacement result are recorded as separate evidence scopes so the
harness does not confuse localization diagnostics with native full-GDS proof.

Power-stripe diagnostics are now wired through the layout pipeline. Moving the
stripe, disabling it, splitting the VDD stripe around passive bboxes, and
splitting the top `met5` VDD drawing/port boundaries around the suspicious
`s0/s1` trunks were tested. Disabling the stripe is not accepted by Anaroute;
the split experiments either leave the signal/supply short unchanged or isolate
a mixed internal net that still contains pMOS bulk/source roles. Full
passive-inclusive signoff now requires a real net-aware routing/tap repair,
not a label-only or stripe-only post-process.

The case pipeline also exposes diagnostic local-stripe knobs:
`MAGICAL_LOCAL_VDD_STRIPE_*`, `MAGICAL_ROUTER_LOCAL_VDD_OBSTRUCTION_*`, and
`MAGICAL_POST_ROUTE_LOCAL_VDD_STRIPE_*`. These are evidence tools, not a
closure claim. Pre-route local VDD can separate `gnda/vdda` but currently
corrupts `X7`; post-route injection avoids router interaction but does not
repair pFET well/VDD extraction.

For diagnosis, `prepare_passive_aware_lvs_netlists.py --mos-reference` can
restore the extracted-side MOS network from the already-passing MOS-only
projection and inject the same passive abstractions. That restored trial passes
Netgen, but it is explicitly marked `mos_connectivity_source=mos_reference` and
is not full passive-inclusive GDS signoff.

The full-extraction passive probe writes `passive_integrity_report.md` under
each candidate's `layout_passive_aware` directory. On full-probe
`connectivity_lvs` failure it also runs the existing-pinned/formal diagnostic
fallback, so the abstraction packet, Netgen trials, and MOS-connectivity
comparison are recorded automatically. The current root cause and next
engineering steps are tracked in
`docs/sky130_adapter/passive_aware_lvs_status.md`.

`summarize` also backfills stronger passive evidence from existing
`layout_passive_existing_gds/resistor_remap_variants` artifacts when an older
candidate state still contains an `unsupported` passive packet. The GRPO
feedback flattener exposes both `verification_mask` and
`verification_native_pass_mask`: scoped formal passive evidence sets `E2P` in
`verification_mask`, while `verification_native_pass_mask["E2P"]` remains
`false` unless native full-GDS passive LVS actually passes. For the current
`cand_0031` best evidence, native full-GDS passive LVS is recorded as pass.

The passive evidence packet now includes explicit
`passive_lvs_primitive_abstractions` records. For the current SMC candidate,
`xc0` is mapped to `C_xc0 outn net027 1f` with rule
`collapse_plate_coupling_evidence_to_lvs_capacitor`, and `xr0` is mapped to
`R_xr0 net027 vout 1` with rule
`collapse_segmented_resistor_chain_to_lvs_resistor`.

## Smoke run

```bash
python -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --max-candidates 1 \
  --layout-budget 0 \
  --skip-layout \
  --skip-sim
```

## Full run entrypoint

```bash
python -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --max-candidates 1 \
  --layout-budget 1
```

The full run requires the same Docker, Magic, netgen, bundled or external Sky130A, and ngspice
environment used by `tools/sky130_adapter/run_sky130_case_pipeline.py`.

Use `--force-sizing` to skip front-end reuse and call GRPO first. Use
`--no-frontend-results` to disable front-end result discovery, and
`--no-knowledge-archive` to avoid updating the warm-start archive.

## GRPO warm-start training interface

For an in-harness online GRPO loop that does not require PyTorch, select the
native backend and evaluate candidates in groups of at least two. Keep the
performance search in a fresh run directory and skip layout until a candidate
passes the configured pre-layout PVT contract:

```bash
ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/grpo_pilot_v1/dfcfc2 \
python3 -m tools.analog_harness.cli run \
  --config path/to/dfcfc2.yaml \
  --optimizer-backend native_grpo \
  --max-candidates 8 \
  --batch-size 8 \
  --layout-budget 0 \
  --skip-layout \
  --force-sizing
```

`native_grpo` samples a diagonal-Gaussian group in the normalized sizing
space, computes group-relative advantages from the harness reward, applies a
clipped policy update, and saves a resumable JSON checkpoint below
`RUN_DIR/optimizer/native_grpo_policy.json`. A singleton group is recorded but
never reported as a policy update. This backend is a lightweight online GRPO
policy for the harness; it is not the unpublished full AnalogGym graph policy
and does not imply that a circuit passed its performance contract.

For bounded automatic performance-to-physical closure, use a versioned config
with `automation.enabled: true` and the explicit `auto-close` command:

```bash
python3 -m tools.analog_harness.cli auto-close \
  --config generated/analog_harness/auto_grpo_configs_v1/leung_dfcfc2_pin_3.provenance_aligned_contract.yaml \
  --optimizer-backend native_grpo \
  --candidate-budget 64 \
  --batch-size 8 \
  --layout-budget 4 \
  --no-improvement-group-limit 5
```

The automatic state machine always runs nominal and pre-layout PVT first. It
spends layout budget only when the same-contract pre-layout PVT evaluation is
performance feasible, and stops successfully only on a same-contract
`L6_post_layout_pvt` candidate with `performance_feasible=true`. Candidate,
layout, runtime, and no-improvement budgets produce explicit non-success
termination reasons in `progress.json` and `progress.md`. An interrupted GRPO
group keeps its actions, candidate bindings, returned rewards, and random state
in the atomic checkpoint; `auto-close` resumes its missing samples before
creating a new group.

Generate the ten isolated contracted-circuit configs without overwriting Stage
4 inputs:

```bash
python3 -m tools.analog_harness.build_auto_grpo_configs \
  --source-dir generated/analog_harness/stage4_performance_acceptance_v1/configs \
  --output-dir generated/analog_harness/auto_grpo_configs_v1 \
  --runs-root generated/analog_harness/auto_grpo_v1
```

`Tan_CLIA` remains excluded and receives an `unavailable` record because no
same-topology performance contract is currently available.

## Equal-budget search benchmark

Use `benchmark-search` to compare native GRPO with the explicit non-learning
baseline, `random_local_search`. The baseline evaluates the same initial point,
then samples Gaussian groups around its best observed action. It uses the same
sigma, random-seed set, legalizer, strict reward, nominal simulation, and
pre-layout PVT flow as GRPO, but never applies a gradient or policy update.
Every backend/seed branch has an isolated run directory and atomic checkpoint.

```bash
python3 -m tools.analog_harness.cli benchmark-search \
  --config generated/analog_harness/auto_grpo_configs_v1/leung_dfcfc2_pin_3.provenance_aligned_contract.yaml \
  --backends random_local_search,native_grpo \
  --seeds 152,153,154 \
  --candidate-budget 16 \
  --batch-size 4 \
  --layout-budget 0 \
  --max-workers 6 \
  --output-dir generated/analog_harness/grpo_ab_benchmark_v1/leung_dfcfc2_pin_3
```

Rerunning the exact command resumes incomplete groups and does not repeat
completed candidates. `--max-workers 1` is the default for isolated wall-clock
measurement; parallel workers reduce total test time, so candidate count,
simulation count, and reward AUC remain the primary efficiency measures.
`summary.json` reports one of `native_grpo`, `baseline`, `tie`, or
`inconclusive`; an optimizer update alone is never counted as performance
success.

```bash
python -m tools.analog_harness.cli train-grpo \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --steps 300
```

This command does not run long training. It writes
`knowledge_transfer/grpo_warm_start_training_manifest.json` plus PowerShell and
Bash launch scripts that point AnalogGym at the harness warm-start bank and
proxy feedback dataset.
