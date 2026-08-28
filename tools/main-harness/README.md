# MAGICAL Sky130 Bridge/Remap Flow

这是一个面向 Sky130 的 MAGICAL bridge/remap 适配版本。目标是让用户在安装外部依赖后，输入一份 Sky130 网表，自动完成 MAGICAL placement/routing、Sky130 GDS 生成、Magic DRC、Magic extraction、`netgen-lvs` connectivity LVS、PEX summary，并输出可用 KLayout 查看的一份最终 GDS。

## Analog Harness 团队入口

本仓库同时包含 Sky130 Analog Harness：它把参数候选生成、前后仿真、
MAGICAL PnR、Magic DRC/抽取、Netgen connectivity LVS、PEX 摘要和 PVT
评价串成可审计流程。团队成员请从
[`docs/analog_harness/REPOSITORY_GUIDE_整理版.md`](docs/analog_harness/REPOSITORY_GUIDE_整理版.md)
开始，当前权威状态见
[`docs/analog_harness/CURRENT_STATUS.md`](docs/analog_harness/CURRENT_STATUS.md)。

截至 2026-08-21 的已验证状态：

- SMC、OTA、电流镜和反相器的新鲜物理回归为 `4/4 PASS`，均达到 L6、
  DRC 0、LVS yes、PEX present 和 post-layout PVT 3/3；
- SMC 在当前探索性 measurement contract 下
  `performance_feasible=true`；
- Fan 和 Leung 的 route-added connectivity 缺陷已经修复，两者均达到
  `L6_post_layout_pvt`、DRC 0、connectivity LVS yes、PEX present、
  post-layout nominal pass 和 PVT 3/3；
- Fan 和 Leung 仍为 `performance_feasible=false`。这不影响物理闭合结论，
  但不得描述为性能指标已经全部达标。
- Stage 3 的 11 个公开 AnalogGym 非 LDO 放大器已完成隔离的新鲜全回归：
  11/11 达到 `L6_post_layout_pvt`、DRC 0、唯一 connectivity LVS、非空 PEX，
  且 pre/post-layout PVT 均为 3/3；`performance_feasible=null`，仅表示物理
  流程闭合，不表示性能或 signoff 达标。
- Native GRPO v2 已完成 correctness、历史 reward 排序和合成相关目标消融，
  但正式 3 电路配对 A/B 尚未完成，状态为 `validation_incomplete`。因此
  `native_grpo_v2` 仅可显式调用，`optimizer.backend=auto` 仍选择可恢复的
  `random_local_search`，不得宣称 GRPO 已获得真实性能搜索收益或默认准入。

### 最近更新

- 2026-08-21：完成 Native GRPO v2 正确性修复、可恢复 block/correlated
  proposal、learning/acceptance reward 分离与审计。10-seed 合成消融的
  deficit-AUC 改善为 12.53%（7/10 seed），低于 15% 准入线且不属于真实
  电路证据；真实预筛因首组 raw provenance 不匹配整体隔离，自动启用保持关闭。
- 2026-08-15：完成 Stage 3 隔离的新鲜 11/11 L6 全回归和闭合审计；修复
  fF/nA 源值到 pF/uA 的单位换算，并以电路局部 waiver/placement override
  闭合 NMCNR、Tan 和 Qu2017。
- 2026-08-06：建立仓库级 GitHub 发布规范和自动安全检查；发布分支统一为
  `main`，并明确 README 强制更新、compact evidence 和发布内容边界检查。
- 2026-08-05：完成 Stage 3 下一阶段物理闭合，新增 Ramos、DFCFC1、
  DFCFC2、Yan 共 4 个 L6，并补齐 17 个电路总览。
- 2026-08-04：完成 Stage 3 的 11/11 布局前 nominal/PVT 覆盖和第一轮
  A/B/C 批物理证据归档。

更早的公开项目更新见
[`docs/RELEASE_HISTORY.md`](docs/RELEASE_HISTORY.md)。

Native GRPO v2 的结论边界、准入状态和剩余正式实验规模见
[`REPORT.md`](generated/analog_harness/grpo_validation_v2/REPORT.md)、
[`summary.json`](generated/analog_harness/grpo_validation_v2/summary.json) 和
[`correctness_audit.md`](generated/analog_harness/grpo_validation_v2/correctness_audit.md)。

基础四电路的新鲜回归如下；这些候选统一位于
`generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/`：

| 电路 | Candidate | Closure | DRC | LVS | PEX | Nominal | PVT | Performance feasible |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| SMCNR_SE_2st_AMP | `regression/final_v3/smcnr_se_2st_amp/cand_0001` | L6 | 0 | yes | 34 caps / 432.739 fF | pass | 3/3 | true |
| ota_core | `regression/final_v3/ota_core/cand_0003` | L6 | 0 | yes | 25 caps / 8.18088 fF | pass | 3/3 | true |
| current_mirror_core | `regression/final_v3/current_mirror_core/cand_0001` | L6 | 0 | yes | 10 caps / 6.55371 fF | pass | 3/3 | true |
| inverter_core | `regression/final_v3/inverter_core/cand_0003` | L6 | 0 | yes | 6 caps / 4.20175 fF | pass | 3/3 | true |

Fan/Leung harness route-connectivity 修复后的最终候选如下：

| 电路 | Candidate | Closure | DRC | LVS | PEX | Nominal | PVT | Performance feasible |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| Fan_SMC_Pin_3 | `fan_smc/cand_0008` | L6 | 0 | yes | 115 caps / 520.847 fF | pass | 3/3 | false |
| Leung_NMCF_Pin_3 | `leung_nmcf/cand_0002` | L6 | 0 | yes | 115 caps / 232.137 fF | pass | 3/3 | false |

这两条路径位于
`generated/analog_harness/stage2_route_connectivity_repair_v1/`。完整证据索引、
根因、复现命令和结果边界见
[`docs/analog_harness/SMCNR_FAN_LEUNG_L6_RELEASE_20260730.md`](docs/analog_harness/SMCNR_FAN_LEUNG_L6_RELEASE_20260730.md)。

### Stage 3 AnalogGym 非 LDO 放大器覆盖

Stage 3 已为 11 个公开 AnalogGym 非 LDO 放大器生成可复现的源网表解析、
端口映射、默认设计变量、候选配置和运行入口。当前完成状态如下；只有具备
完整 `state.json` 的候选才计入闭合层级：

| 批次 | 电路 | 权威 Candidate | 最高层级 | Pre-layout nominal / PVT | 物理状态 |
| --- | --- | --- | --- | --- | --- |
| A | Alfio_RAFFC_Pin_3 | `fresh_runs/alfio_raffc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 130 caps / 99.3231 fF、post PVT 3/3 |
| A | Sau_CFCC_Pin_3 | `fresh_runs/sau_cfcc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 99 caps / 227.913 fF、post PVT 3/3 |
| A | Ramos_PFC_Pin_3 | `fresh_runs/ramos_pfc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 114 caps / 1758.08 fF、post PVT 3/3 |
| A | Leung_DFCFC1_Pin_3 | `fresh_runs/leung_dfcfc1_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 142 caps / 1351.17 fF、post PVT 3/3 |
| A | Leung_DFCFC2_Pin_3 | `fresh_runs/leung_dfcfc2_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 106 caps / 513.117 fF、post PVT 3/3 |
| A | HoiLee_AFFC_Pin_3 | `fresh_runs/hoilee_affc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 156 caps / 272.485 fF、post PVT 3/3 |
| A | Peng_ACBC_Pin_3 | `fresh_runs/peng_acbc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 127 caps / 251.969 fF、post PVT 3/3 |
| B | Leung_NMCNR_Pin_3 | `fresh_runs/leung_nmcnr_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 118 caps / 274.778 fF、post PVT 3/3 |
| B | Tan_CLIA_Pin_3 | `fresh_runs/tan_clia_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 130 caps / 134.281 fF、post PVT 3/3 |
| C | Qu2017_AZC_Pin_3 | `fresh_runs/qu2017_azc_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 124 caps / 162.418 fF、post PVT 3/3 |
| C | Yan_AZ_Pin_3 | `fresh_runs/yan_az_pin_3/cand_0001` | L6 | pass / 3/3 | DRC 0、LVS yes、PEX 114 caps / 135.36 fF、post PVT 3/3 |

Sau 的新 L6 只采用一次受控尺寸调整：
`mosfet_17_7_m_biascm_nmos: 8 -> 4`，并使用该电路范围内的
`useDeviceProximity=false` 放置配置。HoiLee 和 Peng 分别验证了源网表中
`xm15/xm14` 非等宽对称约束的局部 waiver 后达到 L6。全部 Stage 3 候选均为
`performance_feasible=null`，所以 L6 只表示真实物理流程闭合，不是性能可行
结论。Ramos 通过三次有界单因素实验完成收敛：`cand_0011` 证明 Y spacing
不影响实际放置，`cand_0012` 以 0.1 um long-net wire 布通但把 `DM_2` 合并到
`gnda`，`cand_0013` 再将 long-net via 降为 2x2 后达到 L6。DFCFC1/DFCFC2
同样由 0.1 um long-net wire 消除局部长网阻塞；Yan 使用 0.3 um power wire
闭合 `gnda`。LVS 均为 MOS connectivity 匹配，Netgen 仍报告器件 property
差异，不应解释为参数级或原生无源 signoff。

本轮隔离回归统一位于
`generated/analog_harness/stage3_full_regression_20260813_v1/`。结论边界仍为
`mos_only_projection + hybrid_passive_overlay`；Netgen 中的 MOS property
差异仍存在，因此不是参数级 LVS、原生无源 full-GDS LVS 或 signoff。

配置和当前 checkpoint：

- [`stage3_manifest.json`](generated/analog_harness/stage3_amplifier_coverage_v1/preflight/stage3_manifest.json)
- [`final_coverage_report_v2.md`](generated/analog_harness/stage3_amplifier_coverage_v1/final_coverage_report_v2.md)
- [`reproduction_commands_v2.md`](generated/analog_harness/stage3_amplifier_coverage_v1/reproduction_commands_v2.md)
- [`next_phase_physical_closure_report_v1.md`](generated/analog_harness/stage3_amplifier_coverage_v1/next_phase_physical_closure_report_v1.md)
- [`next_phase_reproduction_commands_v1.md`](generated/analog_harness/stage3_amplifier_coverage_v1/next_phase_reproduction_commands_v1.md)
- [`CURRENT_STATUS.md`](docs/analog_harness/CURRENT_STATUS.md)
- [`fresh 11/11 closure matrix`](generated/analog_harness/stage3_full_regression_20260813_v1/audit/closure_matrix.md)
- [`final completion report`](generated/analog_harness/stage3_full_regression_20260813_v1/final_completion_report_20260813_v1.md)

重新生成 11 个 preflight 配置：

```bash
export ANALOG_BENCH_ROOT=/path/to/CODA-Team_AnalogGym_audit
python3 -m tools.analog_harness.stage3_amplifier \
  --analog-bench "$ANALOG_BENCH_ROOT" \
  --output-dir /tmp/stage3_amplifier_preflight
```

当前 README 逐项覆盖 17 个电路：4 个基础回归、2 个 harness 修复电路和
11 个 Stage 3 放大器。Stage 3 隔离的新鲜回归为 11/11 L6，所有电路均为
pre/post-layout nominal pass、pre/post-layout PVT 3/3、DRC 0、唯一
connectivity LVS 和非空 PEX。NMCNR、Tan 与 Qu2017 的原物理阻塞已分别由
局部 symmetry waiver、精确单位/受控尺寸修复和关闭 proximity grouping
闭合。

当前证据范围仅为
`mos_only_projection + hybrid_passive_overlay`，不代表
passive-inclusive full-GDS LVS 或 native passive signoff。

默认主线 flow 是：

```text
MAGICAL internal GDS
-> remap_gds_to_sky130.py
-> top-port pin label / pin shape postprocess
-> Magic DRC
-> Magic extraction
-> connectivity LVS
-> PEX summary
```

## 当前能力

- 支持 MAGICAL clean netlist。
- 支持 xschem raw Sky130 netlist 转换。
- 自动调用 Docker 内的 MAGICAL placement/routing。
- 自动 remap MAGICAL internal GDS 到 Sky130 drawing layers。
- 自动添加 top-port pin label 和 pin shape。
- 自动运行 Magic DRC 和 Magic raw extraction。
- 自动运行 `netgen-lvs` connectivity LVS。
- 自动生成 Magic PEX summary。
- regression 示例重点覆盖 `inverter_core` 和 `ota_core`，额外保留 `current_mirror_core` 作为扩展示例。

## 当前限制

- 默认主线是 bridge/remap flow。
- native Sky130 export 仍是 experimental，不作为默认入口。
- 当前 LVS 是 connectivity LVS，不是 parasitic-aware LVS。
- PEX summary 只统计 Magic raw extraction 中列出的寄生电容，不等于完整后仿。
- Sky130 PDK、Magic、Netgen、KLayout 不随仓库上传，需要用户自行安装。
- 默认不提交完整 `generated/` 运行树。团队发布分支只保留发布清单明确指定的
  最终 candidate、GDS、日志和 generated evidence，不上传旧失败候选、
  大型诊断目录或临时产物。

## 安装依赖

推荐环境记录：

- WSL2 Ubuntu 24.04.4 LTS
- Kernel: `6.6.87.2-microsoft-standard-WSL2`
- Host Python: Python 3.12.3
- pip: 26.0.1
- python3 path: `/usr/bin/python3`

默认 MAGICAL placement/routing 通过 Docker 运行：

- Docker image: `jayl940712/magical:latest`
- Docker 内 Python: 3.7.5

主机外部命令依赖：

- `docker`
- `magic`
- `netgen-lvs`
- 可选：`klayout`

一次已验证环境中的版本：

- docker: `/usr/bin/docker`, Docker version 29.4.1
- magic: Magic version 8.3.637
- netgen-lvs: `/usr/bin/netgen-lvs`, Netgen 1.5.133

更完整的从零环境搭建说明见 `docs/sky130_adapter/environment_setup.md`。

## Python 环境安装

Host 侧 Python 依赖很少，默认只需要 PyYAML：

```bash
python3 -m pip install -r requirements.txt
```

Docker 容器内已有 MAGICAL 所需依赖，例如 `gdspy`、`numpy`、`networkx`、`matplotlib`、`scipy`、`Cython`、`pybind11`、`pyparsing`。这些不是 host requirements。

如果不使用 Docker、选择本地编译 MAGICAL，需要额外准备 `gcc/g++`、`make`、`cmake`、`zlib`、Boost >= 1.6、`flex`、`bison`、Python headers / PythonLibs、`pybind11`、LIMBO、LEMON、Eigen、lp_solve、wnlib、sparsehash、OpenSSL。`anaroute` 和 `device_generation` 已作为普通源码目录随仓库发布；`ConstGen` 和 `IdeaPlaceEx` 仍使用原有 upstream submodule。

## Sky130 PDK 配置

本仓库不上传 Sky130 PDK。通过环境变量指定本机 PDK：

```bash
export SKY130A=/path/to/sky130A
```

关键文件：

- `libs.tech/magic/sky130A.magicrc`
- `libs.tech/netgen/sky130A_setup.tcl`

也可以单次运行：

```bash
SKY130A=/path/to/sky130A python3 tools/sky130_adapter/run_sky130_case_pipeline.py ...
```

## 快速开始：inverter 示例

推荐使用 Python CLI：

```bash
python3 tools/sky130_adapter/run_sky130_case_pipeline.py \
  --netlist examples/inverter_sky130_try/inverter_clean.sp \
  --top-cell inverter_core \
  --vdd VPWR \
  --vss VGND \
  --convert-xschem no \
  --case-name inverter_core \
  --out-dir generated/sky130_cases/inverter_core
```

底层 shell 入口也保留：

```bash
tools/sky130_adapter/run_sky130_case_pipeline.sh \
  --case-name inverter_core \
  --case-dir examples/inverter_sky130_try \
  --top-cell inverter_core \
  --magical-netlist inverter_clean.sp \
  --config inverter.json \
  --vdd VPWR \
  --vss VGND \
  --out-dir generated/sky130_cases/inverter_core \
  --convert-xschem no
```

## 快速开始：OTA 示例

```bash
python3 tools/sky130_adapter/run_sky130_case_pipeline.py \
  --netlist examples/ota_core_sky130_try/ota_core_raw.spice \
  --top-cell ota_core \
  --vdd VDD \
  --vss GND \
  --convert-xschem yes \
  --case-name ota_core \
  --out-dir generated/sky130_cases/ota_core
```

## 快速开始：SMC 两级放大器示例

推荐使用仓库内 wrapper：

```bash
tools/sky130_adapter/run_smcnr_se_2st_amp_sky130_pipeline.sh
```

该示例对应：

- case dir: `examples/smcnr_se_2st_amp_sky130_try`
- out dir: `generated/sky130_cases/smcnr_se_2st_amp`
- output node: `vout`

## 自定义 MAGICAL Clean Netlist

clean netlist 可以直接进入 pipeline：

```bash
python3 tools/sky130_adapter/run_sky130_case_pipeline.py \
  --netlist my.sp \
  --top-cell my_cell \
  --vdd VDD \
  --vss GND \
  --convert-xschem no
```

示例格式：

```spice
subckt my_cell A Y VDD GND
M0 (Y A GND GND) sky130_fd_pr__nfet_01v8 l=150n w=1.26u multi=1 nf=2
M1 (Y A VDD VDD) sky130_fd_pr__pfet_01v8 l=150n w=1.26u multi=1 nf=2
ends my_cell
```

## 自定义 xschem Raw Netlist

xschem/ngspice raw netlist 需要转换：

```bash
python3 tools/sky130_adapter/run_sky130_case_pipeline.py \
  --netlist my_xschem.sp \
  --top-cell my_cell \
  --vdd VDD \
  --vss GND \
  --convert-xschem yes
```

转换脚本会处理 `XM` 实例、被注释的 `.subckt/.ends`、`.GLOBAL GND` 等常见 xschem 输出。若 GND 是 `.GLOBAL`，请通过 `--vss GND` 显式作为 top subckt port 注入。`ad/as/pd/ps/nrd/nrs` 等 xschem/ngspice 参数会从 MAGICAL 输入网表中移除，因为真实 layout 寄生由 Magic raw extraction 和 PEX summary 给出。

## 输出文件说明

默认输出目录是 `generated/sky130_cases/<case_name>/`。关键文件包括：

- `summary.md`：本次运行总览。
- `magic_drc.log`：Magic DRC 输出。
- `<top_cell>_extracted.spice`：Magic raw extracted netlist 原始输出。
- `<top_cell>_extracted.raw.spice`：保留寄生的 raw extracted copy。
- `<top_cell>_source.connectivity.spice`：用于 connectivity LVS 的 source netlist。
- `<top_cell>_extracted.connectivity.spice`：用于 connectivity LVS 的 extracted netlist。
- `netgen_lvs_report.out`：Netgen LVS report。
- `lvs_result_summary.md`：connectivity LVS 结果摘要。
- `pex_summary.md`：寄生电容统计。
- 最终 KLayout 可查看 GDS：case 目录中的 `<top_cell>.sky130.pinned_shapes.gds`。

## LVS/PEX 说明

Magic raw extraction 会保留寄生电容。当前 connectivity LVS 会从比较用 netlist 中删除寄生电容和 property-only mismatch，重点验证源网表和版图抽取网表的连通性是否一致。PEX summary 单独统计 raw extraction 中的寄生电容数量和总电容，用于快速检查，不用于当前 LVS 比较，也不等于完整后仿。

## Regression

```bash
tools/sky130_adapter/run_sky130_case_regression.sh
```

case 列表在 `tools/sky130_adapter/sky130_case_registry.yaml`。

当前建议作为 harness 起点的 baseline case：

| Case | Path | Entry | Purpose |
| --- | --- | --- | --- |
| `inverter_core` | `examples/inverter_sky130_try` | `run_sky130_case_pipeline.py` | 最小闭环样本 |
| `ota_core` | `examples/ota_core_sky130_try` | `run_sky130_case_pipeline.py` | 中等复杂度样本 |
| `current_mirror_core` | `examples/current_mirror_sky130_try` | `run_sky130_case_pipeline.py` | 额外简单模拟样本 |
| `SMCNR_SE_2st_AMP` | `examples/smcnr_se_2st_amp_sky130_try` | `run_smcnr_se_2st_amp_sky130_pipeline.sh` | 复杂模拟样本 |

通用 harness 的交接说明见 `docs/sky130_adapter/harness_handoff.md`。

## AnalogHarness integration note

本仓库已接入 `tools/analog_harness/`。GRPO / sizing 后端使用外部
[AnalogGym-Opt](https://github.com/Computing-Intelligent-Decision-Team/AnalogGym-Opt)，
不将其 vendor 到本仓库。运行前请设置例如：

```bash
export ANALOG_GYM_ROOT=/path/to/AnalogGym-Opt
```

本仓库不提交 bundled PDK、`third_party/` 或完整 `generated/` 运行树。
常规情况下只保留发布清单明确列出的 evidence；2026-07-30 的 L6 发布额外
保留 SMCNR、Fan 和 Leung 三套最终 candidate 的 GDS、raw、log、ext 和仿真
证据，供团队直接复核。可用以下命令做不调用布局和仿真工具的最小 smoke
test：

```bash
python3 -m tools.analog_harness.cli run --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml --max-candidates 1 --layout-budget 0 --skip-layout --skip-sim
```

smoke test 中的 proxy/fallback 证据仅用于验证控制流，不代表 DRC/LVS/PEX
或电路性能 signoff。

## Experimental Native Sky130 Export

当前保留 `MAGICAL_GDS_EXPORT_MAP` native drawing-layer export 试验能力，相关说明见 `docs/sky130_adapter/native_export_experimental.md`。该能力依赖 `flow/python/PnR.py` 和 `anaroute/src/writer/` 的实验修改，不作为默认主线。

## GitHub 上传说明

建议上传源码、轻量示例输入、配置、文档、wrapper 和测试脚本。不要上传
Sky130 PDK、完整 `generated/`、build 产物或来源不明的临时文件。经过验证且
有明确发布清单的最终 candidate、GDS 和日志可以按白名单发布；当前实例见
`docs/analog_harness/SMCNR_FAN_LEUNG_L6_RELEASE_20260730.md`。通用规则详见
`docs/sky130_adapter/github_upload_manifest.md`。
