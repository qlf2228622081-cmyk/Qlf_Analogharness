# Frozen Magic PEX Runtime

New PCS and AnalogHarness Magic work defaults to profile `pcs_pex_8_3_637`.
It requires `local/pcs-magic:8.3.637-v1`, Magic `8.3.637`, local image ID
`sha256:bdb139d7df8672eca411bc7a109917d4435b839f67c80d9a393d5848370d8814`,
and Sky130 magicrc hash
`65ce2bcbe761cf3dce9dee45b888f9de6dbbcfd8bf4e779ba799c555a4f38d89`.

Load the shared environment, then probe it:

```bash
source /home/qlf/IOT/scripts/env/magical_sky130_env.sh
magic --version
```

The standard wrapper mounts the version directory at `/pdk`, maps any host PDK
argument to `/pdk/...`, and exports `PDK_ROOT=/pdk` in the container. It fails
closed if the image, version, PDK mapping, or magicrc hash is wrong.

Historical replay is explicit and must not be used for new PEX datasets:

```bash
MAGICAL_MAGIC_PROFILE=legacy_8_3_483 magic --version
```

Every standard PCS pipeline run writes `magic_pex_runtime_contract.json` in
its output directory before Magic DRC or extraction. Promote a rebuilt image
only after recording its new image ID in the machine-local configuration and
replaying the fixed SMCNR GDS to 34 capacitors, 432.739 fF, normalized hash
`1da3d28869491e9949e14f57c800f2aa42330140f4123f921436e12a598adf04`.
