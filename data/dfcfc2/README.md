# DFCFC2 Data

`modeling/samples.jsonl` is the canonical DFCFC2 parasitic-modeling record source.
It contains 95 stable sample IDs (`dfcfc2-0001` through `dfcfc2-0095`), each
pointing to one colocated byte-preserved `pex.spice` and `state.json` pair.

`modeling/splits/all.txt` lists every sample in canonical order. The Step300
cohort is represented only by the 64 IDs in `modeling/splits/step300.txt`; it
does not duplicate any raw payload. `modeling/checksums.sha256` protects every
PEX and state file.

Inspect the corpus with `./tools/data inspect-dfcfc2`. Generate derived CSV
tables under ignored `runs/` storage with, for example,
`./tools/data export-dfcfc2 --format csv --output runs/data-export-smoke`.
