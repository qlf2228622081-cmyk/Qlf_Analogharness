---
name: paper-to-code-mapping
description: "Map academic paper concepts to IOT repository code, configs, commands, artifacts, and gaps. Use when Codex is asked where a paper's method appears in code, whether an implementation matches a paper, or what adapter/interface is needed after reading a paper."
---

# Paper To Code Mapping

## Core Role

Use this skill to connect paper concepts to local implementation truth. It answers: "Where is this paper idea in the repo, what is implemented, what has been verified, and what is still only a paper claim?"

## Operating Rules

- Do not assume a paper feature exists in code just because filenames or comments look related.
- Use `rg`, file reads, configs, logs, and existing workstreams before concluding.
- Separate code presence from execution evidence.
- Default to Chinese for internal code maps unless the user requests English. Keep code identifiers, paths, commands, field names, and paper terms in English.
- Map concepts to paths, commands, artifacts, and missing checks.
- If the mapping crosses AnalogGym-Opt and layout closure, use `eda-context-pack` routing and consult `analog-layout-closure` for physical verification evidence.
- Do not edit code while mapping unless a separate implementation task is created.

## Workflow

1. Start from a paper card or explicit paper concept list.
2. Build a concept table: paper term, expected behavior, candidate repo paths.
3. Inspect the smallest relevant source files and configs.
4. Classify each concept:
   - `not found`
   - `implemented but unverified`
   - `verified by existing artifact`
   - `paper differs from local implementation`
5. Record commands that would verify missing mappings.
6. Write the map using `references/code-map-schema.md`.

## Output Location

Default path:

```text
docs/papers/code-mapping/<paper-short-name>-code-map.md
```

## References

- Read `references/code-map-schema.md` before writing a code map.
- Use `experiment-evidence` after mapping when claims need to be turned into paper-ready evidence.
