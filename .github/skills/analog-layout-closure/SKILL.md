---
name: analog-layout-closure
description: "Guide IOT analog layout closure workflows. Use when Codex works on analog-layout-proto, xschem or netlist handoff, diff_pair, basic_device, opamp_glayout, GDS generation, KLayout preview, DRC, LVS, PEX, post-layout simulation, postlayout proxy, closure reports, or experiment evidence tables."
---

# Analog Layout Closure

## Core Role

Use this skill to run, inspect, plan, or explain the IOT analog layout closure flow. The canonical chain is:

```text
xschem/netlist -> analog-layout-proto -> GDS -> preview -> metrics.json -> verification.json -> DRC/LVS/PEX -> postlayout summary/proxy -> evidence table
```

## Operating Rules

- Before broad inspection, use `eda-context-pack` routing. Most closure tasks should start from `layout-closure-pack`; end-to-end sizing-to-layout tasks should use `constraint-frontend-pack + layout-closure-pack`.
- Treat `analog-layout-proto` as the method/adapter/evaluation layer, not as a full custom layout engine.
- Use `diff_pair` as the current native physical-verification anchor.
- Use `opamp_glayout` as the current GLayout/OpenFASOC scale-up entry.
- Never claim DRC/LVS/PEX/post-layout success without reading `verification.json`, command output, or the relevant report logs.
- Do not collapse PEX and proxy: PEX is extraction; `postlayout_proxy.json` is a lightweight derived evidence artifact.
- For implementation tasks, combine this skill with `AGENTS.md`, `agent_workflow`, and Superpowers.
- When a run fails, record the first failing check, the relevant log path, and the next fix task instead of mixing unrelated fixes into the current task.

## Standard Commands

Run commands from `analog-layout-proto/` with `python3` in this environment:

```bash
python3 main.py --config config/basic_device_verify.yaml
python3 main.py --config config/diff_pair_verify.yaml
python3 main.py --config config/diff_pair_postlayout.yaml
python3 main.py --config config/opamp_glayout.yaml
```

Use the narrowest command that proves the current claim. Do not run the full chain when a schema or artifact existence check is enough.

## Context Pack Routing

- Use `layout-closure-pack` for GDS generation, config/templates, backends, metrics, DRC, LVS, PEX, postlayout simulation, and reward.
- Use `constraint-frontend-pack + layout-closure-pack` when the task starts from AnalogGym-Opt W/L/M, `vars.spice`, SPICE topology, or constraint extraction and ends in layout closure.
- Use `iot-core-pack` only for high-level project status, workstream planning, or handoff.

## Closure Gates

- **Layout gate**: GDS exists, preview exists, bbox is nonzero, and `metrics.json` records the expected backend/pattern/process.
- **Physical verification gate**: `verification.json.status` is `pass`, and the requested checks are present with `status: pass`.
- **PEX gate**: `verification.json.artifacts.pex_spice` or equivalent extracted netlist artifact exists.
- **Post-layout gate**: `postlayout_summary.json` and `postlayout_proxy.json` exist, expected nodes are present, and proxy completeness is explicitly recorded.
- **Evidence gate**: a conclusion includes the config, command, status, metrics, artifact paths, and any residual limitation.

## Failure Diagnosis Order

1. Read `verification.json` and find the first non-pass check.
2. Read the log or report path referenced in `verification.json.artifacts`.
3. Confirm the configured PDK/tool paths in the YAML.
4. Check whether the failure is schema/config, layout generation, KLayout import, DRC, LVS, PEX, or post-layout simulation.
5. Create or propose a focused fix task with its own verification command.

## References

- Read `references/closure-flow.md` for the standard configs, commands, and expected artifacts.
- Read `references/artifact-contract.md` before writing experiment tables, closure summaries, or pass/fail conclusions.
- Read `../eda-context-pack/SKILL.md` when a task crosses frontend constraints and layout closure.
