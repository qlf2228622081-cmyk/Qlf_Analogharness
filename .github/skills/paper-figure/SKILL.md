---
name: paper-figure
description: "Plan IOT paper or weekly-report figures before rendering: figure claim, data contract, visual encoding, evidence checklist, caption, and style reference. Use eda-visualization for actual SVG/plot generation from artifacts."
---

# Paper Figure

## Core Role

Use this skill to plan figures for IOT papers before drawing them. It defines the figure's claim, data source, visual encoding, style constraints, caption, and evidence requirements. Real plotting, SVG rendering, and chart generation remain owned by `eda-visualization`.

## Operating Rules

- Do not fabricate data, plots, figure assets, or visual comparisons.
- Default to Chinese for internal figure plans. Keep metric names, labels, artifact paths, and plotting libraries in English.
- A figure must have a claim, source artifact, data contract, and intended paper section.
- Use `experiment-evidence` before plotting experimental results.
- Use `eda-visualization` for actual chart rendering or figure asset generation.
- Do not copy external figure scripts, palettes, assets, or style files into IOT without a separate license review.
- When reading a paper, original figures/tables may be extracted into a local reading pack for analysis and style learning. Label them as source-paper assets, preserve page/figure/table provenance, and do not present them as IOT-generated results.
- If a figure is only a conceptual architecture diagram, label it as method illustration rather than experimental evidence.
- External figure repositories may be used as style references only. Convert them into local figure style cards and data contracts instead of copying scripts or assets.

## Workflow

1. Identify the paper section and figure purpose.
2. Choose figure type: pipeline diagram, comparison table, bar chart, curve, Pareto/frontier, scatter, layout snapshot, or evidence flow.
3. Choose whether the figure is `plot-from-data`, `plot-from-image-reference`, or `conceptual-diagram`.
4. Record source artifacts and required fields using `references/figure-plan-schema.md`.
5. Define visual encoding, caption claim, and failure checks.
6. Hand off implementation to `eda-visualization` when a real figure is needed.

For source-paper figure/table analysis, record: source page, extracted image path or rendered page crop, paper claim（论文声称）, data/metric meaning, visual encoding, reusable style cue, and evidence boundary.

## Output Location

Default paths:

```text
docs/papers/figures/<topic>-figure-plan.md
agent_workflow/workstreams/<workstream>/figure-plan.md
```

## References

- Read `../ROUTING.md` if the figure is part of a larger paper-writing or experiment-evidence workflow.
- Read `references/figure-plan-schema.md` before writing a figure plan.
- Use `eda-visualization` for rendering scripts and generated images.
