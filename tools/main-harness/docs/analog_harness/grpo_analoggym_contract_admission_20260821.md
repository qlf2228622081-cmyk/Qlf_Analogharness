# AnalogGym-aligned GRPO admission audit — 2026-08-21

## Scope

This record formalizes the small-scale Leung DFCFC2 GRPO-to-PCS replay audit
under an explicit AnalogGym-aligned action-space contract.

It does **not** claim that AnalogGym/GRPO outputs are PEX data.  It only
separates:

```text
GRPO policy action legality
  != PCS physical closure
  != raw-PEX graph dataset admission
```

## Contract

Contract file:

```text
tools/analog_harness/action_space_contracts/leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml
```

Key M12 semantics:

| Field | Value |
|---|---|
| AnalogGym action | `M_M12` |
| PCS sizing variable | `mosfet_12_1_m_gmf2_pmos` |
| SPICE instance/parameter | `XM12.m` |
| Initial reference | `4` |
| GRPO search range | integer `100..500`, step `1` |
| Meaning of range | policy action range, not physical-closure guarantee |

Derived PCS replay config:

```text
generated/analog_harness/auto_grpo_configs_v1/leung_dfcfc2_pin_3.analoggym_action_space_v1.yaml
```

The original PCS Stage3 config was not overwritten.

## 8-candidate manifest and L0 preparation

Formal manifest bundle:

```text
generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/
```

L0 result under the explicit contract:

```text
input_candidates: 8
replayable_candidates: 8
l0_invalid_candidates: 0
```

L0 replay preparation:

```text
generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/l0_replay_preparation/
```

Each source state records:

```text
closure_level = L0_ingest_contract_checked
action_space_contract_id = leung_dfcfc2_pin_3.analoggym_action_space_v1
```

## Formal admission audit

Admission summary:

```text
generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/admission_summary.md
generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/admission_summary.json
```

Counts:

```text
records: 8
l0_invalid: 0
pending_replay: 0
replay_failed_or_incomplete: 6
admitted_raw_pex_graph: 2
```

Per-candidate result:

| candidate | M12.M | status | closure | failure category | PEX caps | PEX total fF |
|---|---:|---|---|---|---:|---:|
| `grpo_leung_dfcfc2_0000` | 257 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_magical_place_route_fail` | | |
| `grpo_leung_dfcfc2_0001` | 227 | admitted raw-PEX graph | `L6_post_layout_pvt` | `none_l6_pass` | 131 | 1557.8 |
| `grpo_leung_dfcfc2_0002` | 366 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_magical_place_route_fail` | | |
| `grpo_leung_dfcfc2_0003` | 362 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_magical_place_route_fail` | | |
| `grpo_leung_dfcfc2_0004` | 481 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_magical_place_route_fail` | | |
| `grpo_leung_dfcfc2_0005` | 425 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_connectivity_lvs_fail` | | |
| `grpo_leung_dfcfc2_0006` | 421 | admitted raw-PEX graph | `L6_post_layout_pvt` | `none_l6_pass` | 151 | 5698.66 |
| `grpo_leung_dfcfc2_0007` | 290 | replay failed/incomplete | `L2_pre_layout_pvt` | `layout_magical_place_route_fail` | | |

## Evidence boundary

The 2026-08-21 formal admission audit reuses the already completed 2026-08-19
full physical replay evidence:

```text
generated/analog_harness/grpo_m12_bound_experiment_20260819_v1/full_l6_all8_admission_audit.json
```

The conversion step did not rerun layout/DRC/LVS/PEX.  It remapped the existing
per-candidate physical results into the new explicit contract admission bundle:

```text
generated/analog_harness/grpo_admission_20260821_analoggym_contract_v1/replay_runs/*/summary.json
```

The L6 rows remain MOS-only projection evidence with the existing LVS property
mismatch caveat; they are not full native-passive/foundry signoff.

## Interpretation

The old PCS default `max=50` is not an AnalogGym-aligned L0 contract for this
GRPO export.  Under the explicit AnalogGym-aligned contract, all 8 candidates
are legal to attempt PCS replay.  Physical admission is stricter: only 2/8
become raw-PEX graph-admitted samples.
