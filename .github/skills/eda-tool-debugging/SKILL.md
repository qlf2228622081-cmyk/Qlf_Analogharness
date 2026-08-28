---
name: eda-tool-debugging
description: "Debug IOT EDA toolchain failures. Use when Magic DRC, Netgen LVS, PEX extraction, ngspice simulation, KLayout preview/import, GDS generation, verification.json, or analog-layout-proto report artifacts fail or look inconsistent."
---

# EDA Tool Debugging

## Core Role

Use this skill to diagnose EDA toolchain failures before changing code. It complements `analog-layout-closure`: closure defines the flow and gates; this skill defines how to debug failures in that flow.

Canonical evidence order:

```text
verification.json -> first failing check -> referenced report/log -> config/tool paths -> minimal fix task
```

## Operating Rules

- Do not guess fixes from symptoms. Read the artifact that proves the failing tool and failing check.
- Do not claim DRC/LVS/PEX/ngspice success unless the relevant `verification.json` or command output says pass.
- Do not mix unrelated repairs into the current task. If the root cause is outside the task boundary, create a focused fix task.
- Record the first failing check, report/log path, likely root cause, attempted command, and next verification command.
- Prefer the narrowest reproduction: one design/config before rerunning a whole sweep.

## General Diagnosis Flow

1. Open the design report `verification.json`.
2. Find the first tool in `results_by_tool` with `status != "pass"`.
3. Read that tool's `checks` and `artifacts`.
4. Open the referenced report/log file, not just stdout.
5. Confirm the config paths in `output.verification.tool_config`.
6. Form one root-cause hypothesis and test it with the smallest command.
7. If fixing code, use TDD and update the workstream `execution-log.md`.

## DRC Failures

Read:

- `verification.json`
- `drc_rules.txt`
- `drc_details.txt`
- `drc_magic.log`
- the generated config YAML

Classify the failure:

- **Spacing/enclosure rule**: map rule names and bbox coordinates to the layout primitive or route generator.
- **Missing rule output**: inspect `drc_magic.log` and Magic rcfile path.
- **Unexpected topcell**: verify `tool_config.topcell` matches `design.name`.

Minimum evidence to record:

```text
tool=drc
first failing check=<check name>
rules=<rule summary>
details_path=<path>
config=<path>
next verify=<single config or sweep command>
```

## LVS Failures

Read:

- `verification.json`
- `lvs_report.txt`
- `lvs_extract_log`
- `lvs_netgen_log`
- `extracted_lvs.spice`
- configured `reference_netlist`

Classify the failure:

- **Reference missing/stale**: configured reference path is absent or does not match generated design name/ports.
- **Port mismatch**: topcell subckt pins differ between extracted and reference netlists.
- **Device mismatch**: MOS count, model name, W/L/fingers/parallel expansion differ.
- **Tool setup issue**: netgen setup path or PDK path is wrong.

If a layout change affects instance count, update the generated reference netlist in the same task only when that reference is part of the same contract.

## PEX Failures

Read:

- `verification.json`
- `pex_magic.log`
- `extracted_pex.spice` path, if present
- Magic rcfile and PDK root from the config

Classify the failure:

- **Tool not configured**: Magic or `sky130A.magicrc` is missing.
- **Extraction failed**: Magic ran but did not write the PEX netlist.
- **Stale artifact**: output path points to an old netlist from a previous run.

Do not treat `postlayout_proxy.json` as PEX. PEX is the extracted SPICE artifact.

## ngspice Failures

Read:

- `postlayout_ngspice.log`
- resolved testbench or wrapper SPICE
- `postlayout_summary.json`, if present
- OP/TRAN data files, if present

Classify the failure:

- **Netlist parse error**: missing model include, bad subckt name, unsupported syntax.
- **Simulation convergence**: OP did not converge or transient failed.
- **Measurement missing**: ngspice ran, but expected output or measurement was not produced.

For OP checks, confirm whether the project uses table parsing fallback rather than `.meas op`.

## GDS / Preview / KLayout Failures

Read:

- `metrics.json`
- `verification.json`
- preview path
- KLayout import check message

Classify the failure:

- **No GDS**: layout generation or write step failed.
- **Blank/zero bbox**: generated component has no physical polygons or wrong excluded layers.
- **Preview failed**: KLayout/import path problem, not necessarily layout logic.

## Stop Conditions

Stop and ask for a new fix task if:

- The first failing check is outside the current task's scope.
- A fix would change public schema, generated netlist semantics, or existing verified artifacts.
- Three fix hypotheses fail.
- The artifact needed for diagnosis is missing and cannot be regenerated with a narrow command.

