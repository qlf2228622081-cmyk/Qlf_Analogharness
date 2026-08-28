# Analog Harness Current Status

Last verified: 2026-08-21

This file is the concise session handoff. Candidate states and linked generated
evidence remain authoritative.

## Current State

- GRPO validation v2 reached the resource-stop outcome
  `validation_incomplete`; see
  `generated/analog_harness/grpo_validation_v2/REPORT.md` and `summary.json`.
  Correctness defects in legalized/boundary likelihood and invalid-group
  recovery were fixed, and `native_grpo_v2` now has raw/legalized provenance,
  semantic blocks, per-block sigma, antithetic/correlated proposals, elite
  fallback, full observation/RNG checkpointing, and learning/acceptance reward
  separation. Old v1 simulations remain preserved but are excluded from v2
  policy-validation conclusions.
- The offline reward audit covers 548 historical candidates with 0 parse
  failures; `worst_violation_aware` has 89.77% strict pairwise agreement with
  the acceptance direction. A 10-seed/64-candidate correlated synthetic
  ablation gives full v2 a 12.53% deficit-AUC improvement and 25.49% final-best
  improvement over grouped random local search, with 7/10 seed direction
  support. This is synthetic evidence and is below the 15% admission line.
- A real Leung_DFCFC2/Ramos_PFC/Yan_AZ pre-screen completed 192 candidates and
  768 corner simulations with 0 feasible candidates, but strict first-group raw
  provenance failed because the old baseline clipped raw Gaussian actions while
  v2 preserved them. The whole run is isolated under
  `grpo_validation_v2/invalid_runs/first_group_raw_provenance_mismatch_v1/` and
  does not enter statistics. The baseline is fixed for a clean rerun.
- `native_grpo_v2` remains explicit-only. `optimizer.backend=auto` selects
  resumable `random_local_search` and records that GRPO admission is incomplete.
  Formal validation still requires 1,920 valid candidates / up to 7,680 corner
  simulations (estimated about 8.5 wall-hours at six concurrent branches).
  The analog-harness suite passes 203/203 and the fresh read-only Stage-3 audit
  remains 11/11 pass.

- Stage 5 batch performance push is complete under
  `generated/analog_harness/stage5_11circuit_performance_push_v1/`. Ten
  exact-GraphAMP-contract circuits produced 352 valid candidates and 1,408
  nominal/PVT simulation calls across isolated grouped random-local and
  corrected native-GRPO branches. All reached L2 simulation coverage, but
  0/10 satisfied every hard metric across TT/SS/FF; strict gating therefore
  launched 0 new layouts, and 0/10 reached joint performance+L6 acceptance.
  The verified stop class is `performance_blocked/budget_exhausted`, not proof
  of topology or action-space infeasibility. See `SUMMARY.md`,
  `scoreboard.json`, `blocked_audit.md`, and `parameter_coverage.json`.
- First-round random local search ran 16 candidates per contracted circuit.
  Qu2017, Ramos, and Yan were extended to 64 cumulative local candidates and
  then received 16-candidate native-GRPO branches. Qu's closest final point is
  the corrected native `cand_0007` (gain plus missing settling remain); Ramos
  remains local `cand_0046` (gain deficit 0.01555 and power deficit 3.15813 at
  SS); Yan remains local `cand_0062` (missing settling and SS GBW deficit
  0.82069). DFCFC1/DFCFC2/NMCNR coupling interpretations are explicitly
  inferred and do not claim a topology limit.
- A native proposal-provenance audit found that the first 48-candidate branch
  did not retain raw pre-legalization actions. Those files remain intact but
  are excluded by `verification/native_grpo_provenance_v1_exclusion.json`.
  `optimizer.py` now records requested action, legalized action, and legalized
  sizing; the isolated `native_grpo_provenance_v2` rerun reproduces every v1
  action, sizing, reward, and evaluation while completing the missing evidence.
  Final consistency is pass: no contract/provenance/artifact/checkpoint failure,
  all three checkpoints have four updates and no pending group, and
  `candidates.csv` has exactly 352 valid rows.
- Tan_CLIA remains `contract_unavailable` and `performance_feasible=null` after
  the public-source audit found the exact netlist/default variables but no
  GraphAMP target class, bounded/discrete action space, or complete Sky130
  six-metric/PVT contract. Paper headline values use different process/test
  conditions and were not spliced into the harness. The minimum next input is
  a source-backed same-topology target definition with bounds/discretization.
- Post-Stage5 read-only Stage 3 audit remains 11/11 pass with the existing
  MOS-only projection, connectivity-only LVS, and hybrid-passive boundary;
  no Stage 3 evidence was rewritten. The reward/checkpoint/proposal/PVT/layout/
  joint-gate专项 suite passes 99/99 and the full harness suite passes 188/188.
  Next completion requires an unchanged-contract pre-layout PVT-feasible
  candidate (prefer correlated parameter-block search around verified closest
  points), followed by a fresh same-sizing physical/post-layout promotion.
- A completed equal-budget DFCFC2 search benchmark under
  `generated/analog_harness/grpo_ab_benchmark_v1/leung_dfcfc2_pin_3/`
  compares `native_grpo` against a resumable grouped best-so-far random local
  search baseline. Both use the same exact seed state, 27-variable action
  space, sigma, seeds 152/153/154, strict reward, and nominal plus TT/SS/FF
  flow; the baseline performs no gradient/policy update. All six branches
  completed 16 candidates (96 total, 384 simulation invocations), with no
  infrastructure failure, no pending checkpoint group, and 0/3 feasible seeds
  for either backend. The comparison is valid but inconclusive: native GRPO
  has better mean best-so-far reward AUC (-0.501887 versus -0.506606) and a
  lower mean best-candidate uncapped normalized deficit (2.88245 versus
  15.30387), while baseline has fewer mean best-candidate hard violations
  (3.333 versus 3.667) and the best scalar reward (-0.412967 versus
  -0.426274). Per-seed AUC direction is also inconsistent. An initial invalid
  baseline run exposed external-proposal queue preemption; it is retained
  under `invalid_external_queue_preemption_v1/`, excluded from statistics, and
  was fully rerun after the controller and provenance validation were fixed.
  This budget does not verify that GRPO is faster, so expansion to the other
  nine contracted circuits is not recommended yet.
- The dependency-free `native_grpo` backend now has a bounded `auto-close`
  state machine. Strict reward uses the same highest-fidelity packet as
  acceptance, penalizes missing required metrics, records per-metric and exact
  worst-corner components, and prevents passing margins or physical bonuses
  from hiding any hard violation.
- Native checkpoints now bind design, measurement contract, action dimension,
  sizing-variable order, random state, sigma schedule, pending actions,
  candidate IDs, old log probabilities, and returned rewards. Incomplete
  groups resume before new sampling; duplicate observations cannot update a
  group twice. This remains a lightweight diagonal-Gaussian online GRPO policy,
  not the unpublished full AnalogGym graph policy.
- `auto-close` always runs nominal and pre-layout PVT before layout, promotes
  only a same-contract `performance_feasible=true` L2 point, and reports
  machine-readable termination for joint acceptance, candidate/layout/runtime
  budget, or no improvement. Joint success requires the same candidate to be
  `L6_post_layout_pvt` and performance feasible.
- Ten versioned Stage 3 contracted-circuit configs are ready under
  `generated/analog_harness/auto_grpo_configs_v1/`; each uses an isolated run
  directory and an exact same-contract seed. Tan_CLIA is explicitly unavailable
  because no same-topology performance contract is located, so no automatic
  training was started for Tan.
- The fresh `Leung_DFCFC2_Pin_3` automatic pilot under
  `generated/analog_harness/auto_grpo_v1/leung_dfcfc2_pin_3/` completed four
  real nominal plus TT/SS/FF PVT candidates in 326.519 s. Rewards are
  -0.655023, -0.817052, -0.757601, and -0.524085; the group produced one
  update, sigma moved 0.25 to 0.245, all four remain L2/performance-infeasible,
  layout runs are 0, and termination is `candidate_budget_exhausted`. See
  `generated/analog_harness/auto_grpo_v1/PILOT_REPORT.md`.
- The complete analog-harness unit suite passes 183/183 after the search
  benchmark and automatic
  GRPO changes, including strict reward, half-group resume, duplicate-observe,
  contract/action-order mismatch, L2 layout gate, joint-stop, bounded-stop,
  Tan exclusion, config generation, and a real Controller/Store synthetic
  end-to-end group.
- A fresh read-only Stage 3 closure re-audit after the automatic-GRPO work
  remains 11/11 pass. Every original candidate is still L6 with DRC 0,
  connectivity LVS yes, PEX, and post-layout PVT 3/3; their performance remains
  observation-only and no Stage 3 evidence was rewritten.

- Stage 4 performance acceptance evidence is under
  `generated/analog_harness/stage4_performance_acceptance_v1/`. Fan now has a
  provenance-aligned 120-pF SMC candidate, `cand_0005`, at
  `L6_post_layout_pvt` with `performance_feasible=true` and zero violations.
  Fresh evidence is Magic DRC 0, connectivity LVS yes, PEX 106 caps / 456.766
  fF, and post-layout TT/SS/FF 3/3. Post-layout worst values are 130.1812-dB
  gain, 2.996155-MHz GBW, 78.13641-degree PM, 0.197959-mW power, 31.5 area
  proxy, and 0.876769-us settling.
- Fan promotion required restoring the historically verified `xm14/xm13`
  unequal-geometry symmetry waiver and the existing compatible Anaroute module
  path omitted by the Stage 4 config builder. No sizing, contract, Docker image,
  or acceptance threshold changed.
- Leung's closest original-topology Stage 4 point passes gain/GBW/power/area
  but remains at 55.38853-degree PM and 2.167201-us settling. Public saved
  sizing migration, joint power/compensation/output adjustment, two series
  nulling-resistor topologies, a 25-point C/R cross-scan, a global-bias scan,
  and six static current-redistribution points did not close the PM/settling
  trade-off. Global bias reached 1.33-us settling only at 0.388-mW power;
  low-power redistribution retained 0.203--0.242 mW but no better than 2.26 us
  settling near 59.54-degree PM. Dynamic drive/class-AB or compensation-node
  redesign is now the active Leung objective. See
  `generated/analog_harness/stage4_performance_acceptance_v1/final_blocked_audit.md`.
- Ten Stage 3 circuits have public GraphAMP contracts and fresh nominal/PVT
  baselines plus one bounded fallback candidate each; 0/10 are performance
  feasible. Tan_CLIA has no located same-topology public target contract and
  remains `performance_feasible=null`. Existing 11/11 fresh L6 physical
  evidence remains unchanged.
- Fan/Leung frozen 500-pF legacy contracts remain separate and blocked; the
  new 120/100-pF provenance-aligned results do not replace them.

- The upstream GRPO sizing-candidate audit is complete. The accessible
  AnalogGym-Opt demo contains the `amp_dfcfc2` 27-dimensional config and code
  but no packaged training results, historical actions, Pareto/top-design
  exports, or usable checkpoint.
- A local conda `analoggym` smoke run of the public AnalogGym-Opt GRPO core now
  executes successfully through one 8-design TT rollout plus one policy update
  and exports real 27-dimensional sizing candidates. Evidence:
  `generated/analog_harness/grpo_candidate_export_20260819_v1/`. These records
  are upstream sizing candidates only; they are not graph-training samples until
  they pass the PCS L6/raw-PEX admission gate.
- The first GRPO-to-PCS admission attempt is now machine-audited under
  `generated/analog_harness/grpo_admission_20260819_v1/`. The explicit
  `amp_dfcfc2` -> `leung_dfcfc2_pin_3` sizing mapping produces 8 candidates,
  but all 8 are rejected at `L0_invalid_sizing_for_pcs_config`: GRPO's
  `M_M12` maps to `mosfet_12_1_m_gmf2_pmos=227..481`, while the current PCS
  Stage3 config bounds are `1..50`. No candidate was clipped, no config bound
  was widened, and no PCS replay/raw-PEX/graph merge was run. The 51-graph
  dataset remains the current graph-modeling baseline.
- PCS sizing replay now uses an explicit L0 source-state format. A replayable
  sizing candidate is first written as `closure_level=L0_ingest_contract_checked`
  with `ingest_contract_check` evidence before any layout/PEX work. L0 only
  means the cross-system ingest contract is internally consistent: source type,
  target design, mapping contract, units, action names/count, sizing-variable
  compatibility, and config/source hashes. It is not a Magic/MAGICAL/DRC/LVS/PEX
  result; L1--L6 keep their existing physical-flow meanings.
- Existing local L6 evidence has also been backfilled with standalone L0
  ingest-contract audit records. The audit scans `generated/analog_harness/**/state.json`
  and found 70 `L6_post_layout_pvt` states across 14 designs; all 70 produce
  `L0_ingest_contract_checked` records. Because many of these runs predate the
  formal L0 source-state schema, their `source_contract_class` is
  `historical_l6_state_backfill`. This is provenance normalization, not a rerun
  of layout/DRC/LVS/PEX. Evidence:
  `generated/analog_harness/l0_existing_l6_audit_20260819_v1/`.
- The L0/L6/raw-PEX/graph/GRPO admission chain is now joined into a unified
  sample admission registry:
  `generated/analog_harness/sample_admission_registry_20260820_v1/`.  It has
  89 records: 48 `graph_training_admitted`, 5 `l6_not_in_graph_dataset`, 19
  `incomplete_admission`, 8 default-config `l0_invalid_sizing`, 6 M12-max500
  diagnostic `physical_replay_failed`, and 3 `graph_without_l0_match`.  The
  three graph-only rows are Leung NMCNR, Qu2017 AZC, and Tan CLIA regenerated
  raw-PEX graph records whose local regenerated `state.json` files are only
  `L4_layout_verified_mos_only`; keep them provenance-flagged until audited.
- The default research graph-training baseline now uses the registry as an
  admission filter and keeps only `graph_training_admitted` rows.  This
  excludes the three graph-only provenance warnings above from the default
  training/evaluation matrix without deleting the raw 51-graph dataset.  New
  filtered artifacts:
  `generated/analog_harness/parasitic_modeling/graph_training_baseline_48admitted_20260820_v1/`
  and
  `generated/analog_harness/parasitic_modeling/profile_comparison_48admitted_20260820_v1/`.
  The non-leaky ridge total-cap MAE on this 48-sample smoke baseline is
  88.1332 fF.
- The follow-up M12-bound diagnostic is complete under
  `generated/analog_harness/grpo_m12_bound_experiment_20260819_v1/`. The PCS
  `max=50` came from the Stage3 default generator rule `max(50, init*4)` with
  `init=4`, not from the AnalogGym-Opt GRPO action space; AnalogGym-Opt
  declares `M12.M` as 100--500. With an isolated config that only widens
  `mosfet_12_1_m_gmf2_pmos.max` from 50 to 500, all 8 GRPO candidates
  reached `L4_layout_verified_mos_only` in physical-only replay. Because L4 is
  insufficient for graph-data admission, all 8 were then audited with full
  replay evidence using each candidate's own `cand_*/state.json` rather than
  the CLI stdout best-so-far summary. Result: 2/8 reached
  `L6_post_layout_pvt` (`grpo_leung_dfcfc2_0001` with M12.M=227 and
  `grpo_leung_dfcfc2_0006` with M12.M=421); 5/8 stopped at
  `magical_place_route`; 1/8 stopped at `connectivity_lvs`; 0 failed in
  post-sim/PVT and 0 timed out. This falsifies the hypothesis that
  `M12.M > 50` is a hard PCS MOS-only L6 impossibility, but it also shows that
  widening to 500 is not sufficient for stable 8/8 L6 admission. See
  `generated/analog_harness/grpo_m12_bound_experiment_20260819_v1/full_l6_all8_admission_audit.md`.
- A physical-only retry diagnostic does not support blind retry as a rescue
  policy for the observed MAGICAL failures. Two representative failed GRPO
  candidates were repeated three times each under the same source_state/config:
  `grpo_leung_dfcfc2_0000` (M12.M=257, router-solve class) failed 3/3 at
  `magical_place_route`, and `grpo_leung_dfcfc2_0004` (M12.M=481,
  align-grid/assertion class) also failed 3/3 at `magical_place_route`. See
  `generated/analog_harness/grpo_m12_bound_experiment_20260819_v1/retry_diagnostic_20260819_v1/physical_retry_audit.md`.
- The audit records 32 PEX-complete PCS state artifacts (19 sizing vectors
  after per-circuit deduplication), all classified as
  `pcs_existing_non_grpo`; no `historical_grpo_search` or
  `checkpoint_inference` candidate was found. No 12-candidate export was
  created. See
  `generated/analog_harness/upstream_grpo_candidate_audit_20260809/`.
- The earlier Stage 2 Fan/Leung frozen-contract performance milestone remains
  a historical blocked result. Its search evidence is still valid for the
  legacy track but is superseded by Stage 4 for provenance-aligned reporting.
- Stage 2 route-connectivity repair is complete for Fan_SMC_Pin_3 and
  Leung_NMCF_Pin_3.
- Fan fresh final-code candidate: `stage2_route_connectivity_repair_v1/fan_smc/cand_0008`.
- Leung fresh final-code candidate: `stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002`.
- Both are real `L6_post_layout_pvt`: Magic DRC 0, connectivity Netgen LVS
  `yes`, PEX present, nominal post-layout pass, and post-layout PVT 3/3.
- Both retain `performance_feasible=false`; this is not a physical-closure
  failure and no sizing or GRPO work was done in this stage.
- Final four-reference physical regression is 4/4 L6, DRC 0, LVS yes, PEX,
  and PVT 3/3 under `stage2_route_connectivity_repair_v1/regression/final_v3/`.
- The current parasitic graph-modeling smoke dataset is
  `graph_learning_samples_20260819_51graphs_alfio_effective_v2_v1`.  It
  contains 51/51 raw-SPICE-source-verified graphs, 756 nodes, and 4433
  capacitor edges.  Fan, Leung, and Sau each have four same-family controlled
  rows; Alfio has seven controlled L6 rows across the reproduction and
  effective-v2 sweeps.  Alfio was admitted only after a fresh isolated Stage3
  L6 reproduction probe under the frozen Magic 8.3.637 runtime contract.
- Current graph-training artifacts are
  `graph_training_baseline_51graphs_alfio_effective_v2_20260819_v1`,
  `profile_comparison_51graphs_alfio_effective_v2_20260819_v1`, and
  `family_aware_eval_51graphs_alfio_effective_v2_20260819_v1`.  The default
  `no_total_cap_leakage` ridge total-cap MAE is 84.6809 fF on the
  leave-one-out smoke baseline; combined Alfio controlled-family total-cap
  ridge MAE is about 1.9578 fF.  These are pipeline diagnostics, not final
  model-quality claims.
- Alfio effective-v2 tested six stronger `gmb_nmos_w` / `load2_nmos_w`
  points.  Three reached L6 and entered the graph dataset; three stopped at
  layout verification after pre-layout PVT and are recorded only as
  physical-closure boundary evidence.

## Fan/Leung Performance Repair

- Fixed three measurement-path defects: missing internal bias current in the
  post-layout overlay, settling measured across both pulse edges, and
  phase-margin parsing that had mirrored invalid raw `vp(opout)` values into
  apparently passing positive margins.
- Fresh diagnostic baselines under
  `stage2_fan_leung_performance_repair_v1/{fan_smc,leung_nmcf}/root_cause_baseline/cand_0001`
  retain L6 after the bias-overlay repair but remain performance-infeasible.
- Fan controlled nominal search: 0/16 qualified. Near the power limit, the
  fastest point reached 1.258 MHz versus 4 MHz with 44.17-degree phase margin
  and no valid settling; the stable point settled in 41.63 us versus 1 us.
- Leung controlled search: 0/9 compensation PVT points, 0/9 output-balance
  nominal points, and 0/9 second-stage balance nominal points qualified. The
  best PVT damping point remained at 26.90 degrees, 0.680 MHz, and 12.49 us.
  Raising output strength reached 1.714 MHz
  but only 12.42 degrees/29.25 us and exceeded the power limit.
- Historical nominal AC/DC screens (Fan 0/99 and Leung 0/125) used the former
  mirrored phase parser and are diagnostic only; corrected-phase reruns are
  the promotion evidence.
- Expanded nominal AC/DC screens are complete: Fan 0/99 and Leung 0/125
  qualified. Fan's closest point meets gain/PM/power/area but reaches only
  1.820 MHz versus 4 MHz; Leung's closest all-but-PM point reaches 1.438 MHz
  but only 20.207 degrees versus 60 degrees. These are screening results only,
  so no candidate was promoted to transient/PVT/physical closure.
- Corrected-phase Fan rerun `coupled_v8_corrected_phase` completed 12/12 AC
  points with 0 qualified; apparent historical Fan AC passes had negative raw
  `vp(opout)` and are invalid under the public parser. Two clean Fan pre-layout
  diagnostics also fail settling, so no new layout candidate exists.
- Fan's subsequent high-drive local branch found a closer nominal-only point
  at `fan_smc/v7_rise_tuning/m11_m101/cand_0001`: gain 135.406 dB, GBW
  4.000008 MHz, PM 69.797 degrees, and power 0.199524 mW pass; settling is
  1.034357 us against the 1 us gate. Its falling edge is already 0.343465 us;
  the remaining PMOS-driven rising edge blocks promotion. It is not PVT/layout
  eligible and is not a performance pass. Adjacent compensation/output-drive
  points establish a narrow GBW/PM/settling boundary for the next sizing slice.
- Leung extended-compensation screens are also negative: 12 points through
  100 pF, 12 small-C0/large-C1 points through 400 pF, and 16 bias-mirror-ratio
  points all have zero AC-qualified candidates. The closest speed point is
  1.335 MHz/25.644 degrees; near-60-degree points fall to about 0.44 MHz.
- A Fan-derived high-drive Leung transfer (`C0/C1=7.2/10 pF`) is also
  ineligible: 1.144417 MHz GBW, invalid raw PM, and no transient settling.
  It confirms that the double-compensation network cannot directly reuse the
  Fan near-solution.  Increasing its bias to 8 uA with C1=20 pF restores
  1.233403 MHz GBW at 0.265418 mW, but raw PM remains -12.644 degrees;
  C1=30 pF moves raw PM to -3.850 degrees while GBW falls to 1.150814 MHz.
  These nominal-only boundary points are not promotion candidates.
- The next Fan local checks also remain negative: raising bias to 6.5 uA
  produces 0.216035 mW and 1.851762 us settling, while output PMOS
  W/M=2.1/100 gives 3.989108 MHz, 0.200966 mW, and 1.033806 us.  The
  existing W/M=2.0/101 point remains the closest legal nominal point.
- Continuous local checks did not uncover a hidden Fan pass.  At C0=7.203 pF
  the base high-drive point improves settling to 1.027378 us but loses GBW
  (3.996811 MHz).  Second-stage W=3.1 um/C0=7.211 pF restores 4.000651 MHz
  at 0.198057 mW, but settling remains 1.036420 us.  Output-W and stronger
  second-stage variants either reintroduce ringing or lose a hard metric.
- The closest Fan waveform also matches the upstream AnalogGym settling
  algorithm: it reports 1.034657 us versus the harness's slightly more
  lenient 1.034357 us. Both fail the unchanged 1-us gate.
- A new ultra-fine Fan slice produced the first unchanged-contract nominal
  pass at `fan_smc/v15_m100_gm2_width_boundary_scan/cand_0001`: gmf2 M=100,
  gm2 W=3.099 um, and C0=7.21784 pF give 135.489 dB gain, 4.000503 MHz GBW,
  69.533-degree PM, 0.197253 mW power, and 0.999944 us settling.  The nominal
  state is `performance_feasible=true`, but it is not a final candidate.
- The clean pre-layout PVT rerun at
  `fan_smc/v16_nominal_feasible_pvt_preflight/cand_0001` completed 3/3
  simulation corners and disproved PVT feasibility: SS settling is 3.571510
  us and FF power is 0.219683 mW, so the L2 state is
  `performance_feasible=false`.  A gm2-W=4.5-um branch lowered nominal power
  to 0.180428 mW, but every 4-MHz compensation point from 7.386 to 7.395 pF
  remained above 1.182 us nominal settling.  No Fan candidate is eligible for
  layout promotion yet.
- Leung's 9-uA high-drive small-C0 branch retains 2.654--2.671 MHz GBW and
  0.298218 mW as C1 is increased from 60 to 200 pF, but PM rises only from
  invalid to 4.429 degrees.  The separate C0/C1=10/400-pF stable branch has
  60.829-degree PM at 3 uA but 0.438448 MHz GBW; raising it to 8 uA causes
  0.534176 mW power with only 1.109937 MHz GBW and 56.751-degree PM.
- A follow-up from the stable Leung device ratios reduced C0 and extended C1
  to 800 pF.  C0=1 pF reaches 1.264 MHz but only 19.737-degree PM; increasing
  gmf2 to the legal M=500 limit gives 1.215 MHz/37.017 degrees at 0.275912 mW.
  Output/load balance cannot raise PM above 41.034 degrees near the speed
  gate.  A gm2 L=3-um branch reaches 1.627 MHz/63.099 degrees but consumes
  1.295656 mW; lowering bias to 1 uA still consumes 0.514120 mW and falls to
  0.617 MHz.  Thus these new source-valid slices also provide no nominal
  candidate eligible for transient/PVT promotion.
- Further recovery of that AC-feasible branch ruled out the remaining mirror
  controls. Bias PMOS M=1--7 and bias NMOS W=0.5--10 um leave power near
  1.292 mW. Reducing gmf2 W to 0.5 um retains 1.469 MHz/60.662 degrees but
  still consumes 0.917270 mW. Increasing gm2 M at L/W=3/10 lowers power, but
  the closest M=20 point is 1.203800 MHz/57.151 degrees/0.609069 mW; larger M
  loses both speed and phase before reaching the 0.3-mW gate. No nominal
  Leung candidate exists in this controlled branch.
- A device-level OP diagnostic on the M=20 point identifies the power owner:
  X11/gmf2 and X23/gm3 each carry about 306.75 uA, while the other branches
  carry only a few uA. Increasing gmf2 L can reduce total power to 0.236627
  mW, but then GBW/PM are only 0.804628 MHz/41.916 degrees; changing gm3 L or
  the net050 bias-PMOS geometry does not reduce the output current. Combining
  minimum legal bias (1 uA), gmf2 W=0.5 um, C1=800 pF, and smaller C0 still
  consumes 0.430281 mW; its fastest C0=0.2-pF point is 1.179655 MHz/46.338
  degrees. The frozen contract therefore has no promotion point in the
  source-valid controlled slices, and the remaining remedy is circuit-level
  output/compensation redesign or correction of the mismatched contract;
  both are outside the current no-connectivity-change/frozen-contract scope.
- Active blocker: under the unchanged 500 pF contracts, controlled
  source-valid sizing/compensation slices show a large PM/GBW/settling tradeoff;
  the harness recommends circuit-level compensation/output-stage redesign.
  Public provenance uses 100 pF for NMCF and 120 pF plus 1.5 MHz for SMC,
  whereas the frozen current contracts use 500 pF and Fan 4 MHz. These frozen
  inputs were not changed.
- A 2026-07-31 source audit confirms the generated MOS geometry/multiplicity
  bounds match the cited public action spaces. It identifies Fan's 500 pF /
  4 MHz pair as belonging to public `GraphAMPCFCC`, a different topology,
  rather than `GraphAMPSMC`. Fan's C0 source-valid tail from 55 pF to about
  91.14 pF was sampled at 60/70/80/91.1 pF: all four valid AC runs have about
  89-degree PM but only 87.97--136.39 kHz GBW and below-130-dB gain, yielding
  0/4 qualified. The frozen contract remains unchanged.
- Resumed 2026-08-04 checks close two remaining source-valid controls without
  finding a promotion point. Fan TT/FF OP diagnostics identify the 46--47 uA
  `X11/X23` output branch; three longer-L/proportional-M variants meet FF power
  only by collapsing SS PM to 18--21 degrees and settling to 3.7--5.9 us.
  Leung `gm3 M=1--25` at C1=800 pF retains 0.871--0.915 mW power; reducing M
  lowers PM, and the 8-point slice has 0 AC-qualified points.
- Fan v22--v28 joint recovery adds eighteen complete PVT candidates and two
  nine-point nominal AC screens. It finds another nominal pass at gm2 W=6.0,
  gmf2 M=125, C0=7.2 pF (4.224038 MHz, 65.301 degrees, 0.182625 mW,
  0.982635 us), but SS is 17.318 degrees/15.000216 us and FF is
  0.217446 mW/1.169273 us. Bias=5.5 uA makes FF power pass at 0.199433 mW;
  the closest stability-side point still has only 57.273-degree SS PM,
  3.928869-MHz TT GBW, and 144.214041-us SS settling. `gm3 M=2` is unstable.
  No candidate is PVT-feasible or layout-eligible.
- Fan v29--v33 internal-pole recovery adds 20 complete PVT candidates. The
  closest point, `v30_biaspmos_lowm_comp_pvt/m3_c6p9/cand_0001`, passes
  all-corner gain/PM/power/area plus TT/FF settling; only worst-corner GBW
  (3.940539 versus 4 MHz) and SS settling (1.529027 versus 1 us) fail. SS edge
  decomposition is 1.342829 us rising and 1.529027 us falling. Bias-NMOS
  W/L and moderate effective-width gm3 checks do not close the two remaining
  violations, so no layout candidate exists.

## Stage 3 Non-LDO Amplifier Coverage

- Reproducible Stage 3 preflight inputs cover 11 public AnalogGym amplifier
  circuits in waves A/B/C under `stage3_amplifier_coverage_v1/preflight/`.
  The scope is default sizing and physical coverage only: no LDO, GRPO, or
  sizing search.
- All 11 circuits pass pre-layout nominal simulation and pre-layout PVT 3/3;
  all seven wave-A circuits therefore meet at least `L2_pre_layout_pvt`.
- All seven wave-A circuits have complete `L6_post_layout_pvt` evidence:
  `Alfio_RAFFC_Pin_3/cand_0001` (DRC 0, LVS yes, 130 caps / 99.3231 fF),
  `Sau_CFCC_Pin_3/cand_0006` (0, yes, 99 / 227.913 fF),
  `Ramos_PFC_Pin_3/cand_0013` (0, yes, 114 / 1758.08 fF),
  `Leung_DFCFC1_Pin_3/cand_0004` (0, yes, 142 / 1351.17 fF),
  `Leung_DFCFC2_Pin_3/cand_0005` (0, yes, 106 / 513.117 fF),
  `HoiLee_AFFC_Pin_3/cand_0003` (0, yes, 156 / 272.485 fF), and
  `Peng_ACBC_Pin_3/cand_0003` (0, yes, 127 / 251.969 fF). Each also passes
  post-layout nominal and PVT 3/3.
- Sau closure uses one controlled sizing change
  (`mosfet_17_7_m_biascm_nmos: 8 -> 4`) plus circuit-local
  `useDeviceProximity=false`. HoiLee and Peng close after exact source-specific
  `xm15/xm14` unequal-geometry symmetry waivers.
- Ramos's bounded sequence is preserved: `cand_0011` proves its Y-spacing
  table does not affect placement, `cand_0012` closes routing with 0.1-um
  long-net wires but merges `DM_2` into `gnda`, and `cand_0013` changes only
  long-net vias to 2x2 and reaches L6. DFCFC1 `cand_0004` and DFCFC2
  `cand_0005` each change only long-net wire width to 0.1 um and reach L6.
- Wave B/C physical preflight is complete. NMCNR now reaches L6 at `cand_0004`
  after the audited circuit-local `xm14/xm13` waiver. Tan reaches L6 at
  exact-unit controlled-sizing `cand_0009`. Qu2017 now reaches L6 at exact-unit
  `cand_0015` with the circuit-local proximity override disabled. Yan
  `cand_0003` changes only power-wire width to 0.3 um
  and reaches L6 (DRC 0, connectivity LVS yes, 114 caps / 135.36 fF,
  post PVT 3/3).
- All Stage 3 results use `mos_only_projection + hybrid_passive_overlay`.
  B/C passive counts (NMCNR 1R/2C, Tan 1R/2C, Qu2017 4R/3C, Yan 3R/2C) are
  excluded from MOS-only layout and only eligible for the documented hybrid
  post-layout overlay. This is not native-passive full-GDS LVS or signoff.
- Every Stage 3 candidate has `performance_feasible=null`; performance is
  observation-only. L6 is physical flow closure, not a performance pass.
  Connectivity LVS results still contain Netgen MOS property differences and
  must not be interpreted as parameter-level or native-passive signoff.

- A source-unit audit found that the Stage 3 generator had interpreted the
  numeric portions of Tan's 630n/347f/240f and Qu2017's
  810f/404f/310f values as uA/pF. The generator now converts SI prefixes and
  uses a 0.001-pF capacitor grid. Fresh exact-value Tan cand_0008 and
  Qu2017 cand_0010 both retain L2 with pre-layout PVT 3/3.
- Tan now reaches L6 at b/tan_clia_pin_3/cand_0009. It keeps the exact
  0.347/0.240-pF and 0.630-uA values, waives only the impossible
  xm12/xm14 pair, and reduces three PMOS multiplicity bases to 1 to avoid
  the public default's roughly 2.88-mm linear PCell. Fresh evidence is DRC 0,
  connectivity LVS yes (25 devices / 18 nets), PEX 130 / 134.281 fF,
  post-layout nominal pass, and post-layout PVT 3/3.
- Qu2017 exact-value cand_0010 was the last L2 intermediate point: DRC 0 and
  25/25 devices, but source 21 nets versus extracted 20. Controlled candidates
  show power width is not causal; skipping top nwell-bulk pins removes the
  supply merge but leaves 11 PMOS wells disconnected (31 nets). Its blocker
  was the top-level nwell-bulk connection path. See
  generated/analog_harness/stage3_l2_progress_20260809_v1.md.
- Qu2017 fresh `cand_0015` closes that blocker with only
  `useDeviceProximity=false`. It preserves the exact 0.810/0.404/0.310-pF
  values and normal p-sub/NWELL power paths, and reaches DRC 0, connectivity
  LVS yes (25 devices / 21 nets), PEX 124 / 162.418 fF, post nominal pass,
  and post PVT 3/3. See
  `generated/analog_harness/stage3_qu2017_closure_20260813_v1.md`.
- NMCNR now reaches fresh L6 at `b/leung_nmcnr_pin_3/cand_0004`. The audited
  source/projected geometry proves `xm14` (VB3 diode bias, multi=4) and `xm13`
  (DM_1/net56 branch, multi=16) are not a real matched pair; ConstGen misses
  the separate `multi` factor. The repair waives only `xm14/xm13` for NMCNR.
  Fresh evidence is pre/PVT pass (3/3), DRC 0, connectivity LVS yes (24
  devices / 18 nets), PEX 118 / 274.778 fF, post nominal pass, and post PVT
  3/3. See `generated/analog_harness/stage3_nmcnr_closure_20260813_v1.md`.
- The isolated full regression under
  `stage3_full_regression_20260813_v1/fresh_runs/` now passes 11/11. Every
  design has exactly one fresh `cand_0001`, `L6_post_layout_pvt`, pre/post
  nominal pass, pre/post PVT 3/3, DRC 0, unique connectivity LVS, and nonempty
  PEX. Total harness runtime is 2783.226 s. The follow-up source/unit/config/
  waiver/boundary audit also passes 11/11, with 385/385 state-linked or
  required closure-evidence references present and nonempty.

## Verified Root Cause and Repair

Place-only extraction retained 24 MOS, while the original routed extraction
collapsed to 21 MOS / 13 nets. The issue was route-added connectivity, not
power-net case canonicalization.

Two geometry defects were repaired:

1. Multi-finger diode-connected `GD` PCells used an M1 tie across the
   intermediate source bus, shorting D/G/S. The tie is now an M2 dogleg with
   VIA1 endpoints.
2. A wide horizontal power-pin shape was reused as top-metal stack/router
   access and could bridge unrelated regions. Only laterally wide buses are
   now compacted; long narrow vertical rails remain intact as routing access.

The initial broad compaction regressed current mirror and inverter routing;
the preserved diagnostic run demonstrates the failure, and the final 4/4
regression proves the orientation-sensitive correction.

## Evidence

- [Root cause](../../generated/analog_harness/stage2_route_connectivity_repair_v1/root_cause_report.md)
- [Connectivity audit](../../generated/analog_harness/stage2_route_connectivity_repair_v1/route_connectivity_audit.json)
- [Physical closure](../../generated/analog_harness/stage2_route_connectivity_repair_v1/physical_closure_report.md)
- [Regression](../../generated/analog_harness/stage2_route_connectivity_repair_v1/regression_report.md)
- [Completion audit](../../generated/analog_harness/stage2_route_connectivity_repair_v1/completion_audit.md)
- [Fan/Leung root cause](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/performance_root_cause_report.md)
- [Fan/Leung performance closure status](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/performance_closure_report.md)
- [Fan expanded AC screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/ac_search_v6/measurement_audit/measurement_audit/ac_directed/ac_directed_search.md)
- [Fan corrected-phase AC screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/coupled_v8_corrected_phase/measurement_audit/ac_directed/ac_directed_search.md)
- [Fan public-C0 tail screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/coupled_v9_public_c0_tail/c60/measurement_audit/ac_directed/ac_directed_search.md)
- [Fan closest high-drive preflight](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v7_rise_tuning/m11_m101/cand_0001/state.json)
- [Fan nominal performance pass](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v15_m100_gm2_width_boundary_scan/cand_0001/state.json)
- [Fan nominal-pass PVT counterexample](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v16_nominal_feasible_pvt_preflight/cand_0001/state.json)
- [Leung zero-tuning AC screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/zero_tuning_v10/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung bias-ratio AC screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/bias_ratio_v11/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung expanded AC screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/ac_search_v6/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung stable-branch small-C0 screen](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v13_stable_branch_small_c0_large_c1/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung AC-feasible bias recovery](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v20_stable_m500_ac_feasible_bias_recovery/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung gm2 multiplicity recovery](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v24_gm2_l3_multiplicity_recovery/measurement_audit/ac_directed/ac_directed_search.md)
- [Leung output-current OP diagnostic](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v24_gm2_l3_multiplicity_recovery/leung_power_op_diagnostic.log)
- [Leung low-bias compensation recovery](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v28_low_bias_small_gmf2_compensation_recovery/measurement_audit/ac_directed/ac_directed_search.md)
- [Fan/Leung incomplete completion audit](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/completion_audit.md)
- [Fan/Leung blocked audit](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/blocked_audit_2026-08-04.md)
- [Fan TT/FF output-current diagnostic](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v20_pvt_power_diagnostic/summary.md)
- [Fan output L/M PVT recovery](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v21_gmf2_length_multiplicity_recovery/summary.md)
- [Fan joint PVT recovery v22--v28](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v28_gm3m2_transition_pvt/search_summary.md)
- [Fan internal-pole PVT recovery v29--v33](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/fan_smc/v33_biasn_length_pvt/search_summary.md)
- [Leung gm3 multiplicity recovery](../../generated/analog_harness/stage2_fan_leung_performance_repair_v1/leung_nmcf/v32b_gm3_m_recovery_c1_800/measurement_audit/measurement_audit/ac_directed/ac_directed_search.md)
- [Stage 3 Sau router diagnosis](../../generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3_router_diagnosis.md)
- [Stage 3 Alfio physical closure](../../generated/analog_harness/stage3_amplifier_coverage_v1/a/alfio_raffc_pin_3_closure.md)
- [Stage 3 Ramos L6 state](../../generated/analog_harness/stage3_amplifier_coverage_v1/a/ramos_pfc_pin_3/cand_0013/state.json)
- [Stage 3 initial matrix](../../generated/analog_harness/stage3_amplifier_coverage_v1/initial_status_matrix_v2.md)
- [Stage 3 Sau L6 state](../../generated/analog_harness/stage3_amplifier_coverage_v1/a/sau_cfcc_pin_3/cand_0006/state.json)
- [Stage 3 final coverage report](../../generated/analog_harness/stage3_amplifier_coverage_v1/final_coverage_report_v2.md)
- [Stage 3 reproduction commands](../../generated/analog_harness/stage3_amplifier_coverage_v1/reproduction_commands_v2.md)
- [Stage 3 next-phase physical closure](../../generated/analog_harness/stage3_amplifier_coverage_v1/next_phase_physical_closure_report_v1.md)
- [Stage 3 next-phase reproduction commands](../../generated/analog_harness/stage3_amplifier_coverage_v1/next_phase_reproduction_commands_v1.md)
- [Stage 3 NMCNR L6 closure](../../generated/analog_harness/stage3_nmcnr_closure_20260813_v1.md)
- [Stage 3 Qu2017 L6 closure](../../generated/analog_harness/stage3_qu2017_closure_20260813_v1.md)
- [Stage 3 fresh 11/11 matrix](../../generated/analog_harness/stage3_full_regression_20260813_v1/audit/closure_matrix.md)
- [Stage 3 final completion report](../../generated/analog_harness/stage3_full_regression_20260813_v1/final_completion_report_20260813_v1.md)
- [Stage 3 reproduction commands](../../generated/analog_harness/stage3_full_regression_20260813_v1/audit/reproduce.md)

Detailed source/place/route and geometry-bisection evidence is under
`generated/analog_harness/stage2_route_connectivity_repair_v1/`.

## Patent Minimum-Cause Replay (2026-08-23)

- An isolated two-factor controlled replay used the same Fan and Leung source
  states with four geometry-category subsets: fixed, legacy multifinger-GD M1
  bridge, legacy full-width power-stack landing, and both categories.
- The routed signatures match across both circuits: fixed `24 MOS / 18 nets`,
  GD-only `22 / 14`, power-stack-only `24 / 17`, and both `21 / 13`. All eight
  routed samples have Magic DRC 0; only fixed has connectivity-normalized
  unique circuit/net matching.
- Placement-only extraction retains 24 devices in every subset. GD replay
  changes the same-stage component count from 69 to 65, while power-stack
  replay remains 69 and first becomes abnormal after routing. The two minimum
  causal sets are therefore the two singleton categories, not one unique set.
- Raw evidence is under `patent_min_cause_replay_20260823/` and
  `patent_min_cause_place_replay_20260823/`. Experimental fault switches were
  used only in a detached worktree and were not added to main. This evidence
  is MOS-only connectivity evidence; simulations were deliberately skipped,
  and no property-level or native-passive LVS claim is made.

## Historic SMCNR GDS Fresh Extraction

- A single pure-backend rerun reused the fixed historical
  `SMCNR_SE_2st_AMP.route.gds`, ioPin, gr, MOS-only netlist, and config; no
  placement/routing was run and no historical input was overwritten.
- The fresh 2026-08-07 result reproduces Magic DRC 0, connectivity LVS yes,
  34 capacitor records, and 432.739 fF total capacitance.
- The normalized capacitor multiset (sorted endpoint pair plus exact value) is
  exactly equal to the historical set: 34/34, with SHA-256
  `1da3d28869491e9949e14f57c800f2aa42330140f4123f921436e12a598adf04`.
- Netgen still reports the known MOS property differences. This is MOS-only
  connectivity evidence, not property-level or native-passive signoff.
- [Fresh extraction evidence](../../generated/analog_harness/parasitic_modeling/smcnr_historic_gds_fresh_extraction_20260807/summary.md)
- [Environment and tool hashes](../../generated/analog_harness/parasitic_modeling/smcnr_historic_gds_fresh_extraction_20260807/environment_record.md)
- [Normalized PEX comparison](../../generated/analog_harness/parasitic_modeling/smcnr_historic_gds_fresh_extraction_20260807/pex_normalized_comparison.md)
- A non-destructive v2 transfer package with 41 file-level checksums and
  `TRANSFER_MANIFEST.md` is locally verified; no upload destination has been
  provided, so it has not been uploaded, committed, or pushed.

## Evidence Boundary and Next Objective

The verified scope remains:

`mos_only_projection + hybrid_passive_overlay`

It does not prove passive-inclusive full-GDS LVS or native-passive signoff.
The Stage 3 coverage objective is complete: the isolated fresh regression and
the source/config/unit/waiver/artifact audit both pass 11/11. All 11 fresh
states retain `performance_feasible=null`; all raw Netgen summaries retain
property mismatch, so the result remains connectivity-only physical closure.
Any next milestone must establish a separate contract for native passives,
property-level LVS, or performance optimization rather than widening L6.

Final validation commands on 2026-08-13:

- `python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'`:
  147 passed.
- relevant Sky130 adapter tests: 8 run, 7 passed and 1 expected skip.
- regenerated 11 configs versus checked configs: byte-for-byte `diff -ru`
  clean.

Read-only completion re-audit on 2026-08-14:

- parsed all 74 Stage 3 coverage and fresh-regression `state.json` files with
  zero parse errors; the highest and newest L6 evidence for every design is
  the isolated fresh `cand_0001` result;
- reran `tools.analog_harness.audit_stage3_closure` against the existing fresh
  root in a temporary output directory: 11/11 passed with no missing/empty
  artifact, broad-waiver, source-unit, config-drift, or closure failure;
- reran the complete analog-harness unit suite: 147/147 passed;
- reran the two relevant Sky130 adapter test modules: 13/13 passed.
