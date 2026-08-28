---
name: eda-visualization
description: "Render concrete IOT EDA visuals from experiment artifacts. Use for SVG/plot generation, reward-area charts, pass-fail summaries, and visual summaries from summary.json, summary.csv, metrics.json, verification.json, or analog-layout-proto outputs; use paper-figure first when the figure claim or data contract is not yet defined."
---

# EDA Visualization

## Core Role

Use this skill to turn verified IOT experiment artifacts into lightweight visuals for weekly reports, PPTs, and research notes.

Preferred input artifacts:

```text
analog-layout-proto/outputs/reports/**/summary.json
analog-layout-proto/outputs/reports/**/metrics.json
analog-layout-proto/outputs/reports/**/verification.json
```

## Operating Rules

- Do not invent points, pass rates, metrics, or labels. Read local JSON/CSV artifacts.
- If the user has not defined the figure claim, data source, or intended section, use `paper-figure` before rendering.
- Prefer SVG for V1 because base Python may not have matplotlib or pandas.
- Put figure outputs near the report or under an explicit `outputs/figures/` path.
- Include the source artifact path in captions or surrounding text.
- If a result is stale, say which command should regenerate it before plotting.
- For paper/weekly claims, combine this skill with `eda-research`.

## Standard Visuals

Use the smallest visual that supports the communication goal:

- **Sweep scatter**: area vs reward, colored by pass/fail.
- **Pass summary**: row count and pass/fail counts by verification status.
- **Verification matrix**: candidate rows vs DRC/LVS/PEX status.
- **Artifact flow**: config -> GDS -> metrics -> verification -> reward -> summary.

## Figure Generation

For sweep `summary.json`, prefer the bundled script:

```bash
python3 .github/skills/eda-visualization/scripts/render_summary_svg.py \
  --summary analog-layout-proto/outputs/reports/sweep_diff_pair_full/summary.json \
  --out analog-layout-proto/outputs/figures/sweep_diff_pair_full.svg \
  --title "Diff Pair Full Sweep"
```

The script uses only Python standard library and emits a standalone SVG.

## Reading Figures

When explaining a generated figure, state:

- source artifact path;
- row count;
- verification level, if present;
- reward and area ranges;
- pass/fail count;
- any limitation, such as metadata-only `parallel_count`.

## When Not To Plot

Do not generate a chart if:

- the source artifact is missing;
- `summary.json` has zero rows;
- pass/fail status is unknown and cannot be read from the artifact;
- the user asked for a technical debug result, where log excerpts are more useful than a figure.
