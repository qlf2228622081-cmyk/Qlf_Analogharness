---
name: amplifier-copilot-knowledge
description: "Reference the Amplifier-Copilot project for amplifier topology database, design knowledge, and tape-out verified results. Use when designing/selecting/optimizing opamp topologies, writing about amplifier design, or planning topology coverage for IOT."
---

# Amplifier-Copilot Knowledge

## Project Location
`PreviousProjects/Amplifier-Copilot/`

## Status
A mature, tape-out verified MATLAB tool for analog IC amplifier design. Currently archived in `PreviousProjects/` — its topology database is a valuable reference for IOT's analog-layout-proto work.

## Topology Database (27 topologies)

Located in `PreviousProjects/Amplifier-Copilot/Database/`. Each topology has a dedicated directory with GUI_data, Netlist_and_Figure, and documentation.

### Verified Topologies (partial list)

| Topology | Type | Key Features |
|----------|------|-------------|
| `Peng_ACBC_Pin_3` | Three-stage | ACBC compensation, tape-out verified |
| `R2R_Miller_PNin_2` | Rail-to-rail | Miller compensation, wide swing |
| `Cascode_Miller_Pin_2` | Cascode | High gain, Miller compensation |
| `Yan_NCM_Pin_3` | Three-stage | NCM compensation |
| `Leung_NMCF_Pin_3` | Three-stage | NMCF, high bandwidth |
| `HoiLee_AFFC_Pin_3` | Three-stage | AFFC, fast settling |
| `CLASSAB_NULL_Pin_3` | Class AB | Low power, nulling |
| `HSOTA_CS_Pin_2/3` | OTA | High-speed transconductance |
| `TwoStFixRatio_SMCNR_Pin_2` | Two-stage | Fixed ratio, SMCNR |

## Database Contents Per Topology

```
Database/<Topology>/
├── GUI_data/           # MATLAB GUI screenshots and figures
├── Netlist_and_Figure/ # SPICE netlists and performance figures
└── (design files)
```

## Key Parameters Coverage

- **Supply voltage**: 1.8V, 3.3V, 5V ranges
- **Process**: Various CMOS nodes (referenced from papers)
- **Performance metrics**: DC gain, GBW, phase margin, slew rate, power, area, noise
- **Compensation types**: Miller, ACBC, AFFC, NCM, NMCF, SMCNR, Nulling, Cascode

## How to Use This Knowledge in IOT

1. **Topology selection**: When designing a new opamp pattern for `analog-layout-proto`, check Amplifier-Copilot's database for reference topologies with known W/L parameters
2. **Benchmarking**: Use its performance figures as comparison baselines
3. **Teaching**: Reference specific topologies in teaching materials
4. **Paper writing**: Cite amplifier topology names from this database in related work

## Integration Notes

- Amplifier-Copilot is a MATLAB GUI tool — do NOT attempt to run it from Python directly
- The topology database is **reference material** — netlists use different PDK conventions than IOT's sky130
- For layout generation in IOT, translate topology inspiration into `analog-layout-proto` patterns
- The IOT teaching chain (RC -> OTA -> Opamp) covers fundamental concepts underlying all topologies in this database
