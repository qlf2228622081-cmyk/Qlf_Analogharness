# OTA M2 最小闭环运行记录

本文记录 Analog Harness 第二阶段的第一条 OTA 闭环。参考设计是五管 `ota_core`，目标是验证同一套 controller、candidate compiler、simulation、layout verification 和 knowledge archive 能脱离 SMC 固定节点名运行。

## 结论

- 电路类型：`ota`
- 参考设计：`ota_core`
- 正式配置：`tools/analog_harness/configs/ota_core.yaml`
- 本地参考候选：`generated/analog_harness/ota_core/cand_0005`
- 闭合等级：`L6_post_layout_pvt`
- reward：`0.6`
- `redesign_request`：`None`
- 验证范围：`mos_only_projection`

本候选完成真实 pre-layout ngspice、MAGICAL placement/routing、Sky130 GDS remap、pin label/shape、Magic DRC/extraction、Netgen connectivity LVS、PEX summary 和 post-layout ngspice。仿真 packet 的状态都是 `pass`，未使用 proxy fallback。

## 自动初始化

OTA config 可以从 MAGICAL/Spectre 子电路自动生成：

```bash
python3 -m tools.analog_harness.cli init-design \
  --netlist examples/ota_core_sky130_try/ota_core_magical.sp \
  --top-cell ota_core \
  --kind ota
```

默认输出：

```text
generated/analog_harness/ota_core/auto_config.yaml
```

当前解析器从 `ota_core` 自动识别：

- 端口：`VDD`、`GND`、`VINP`、`VINM`、`IB`、`VOUT`
- 差分对：`M6/M2`
- PMOS 有源负载：`M7/M8`
- 尾管：`M1`
- `IB` 仅连接 MOS gate，因此选择 voltage-bias testbench
- 5 个 MOS，13 个 sizing/testbench variables

生成的 YAML 是可编辑起点；仓库内已经保留一份审查后的正式配置 `tools/analog_harness/configs/ota_core.yaml`。

## 完整运行

```bash
env SKY130A=/path/to/sky130A \
python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/ota_core.yaml \
  --max-candidates 1 \
  --layout-budget 1 \
  --no-frontend-results
```

Docker 负责 MAGICAL placement/routing。Magic、Netgen、ngspice 和 Sky130 PDK 仍由宿主机提供。

## 验收结果

候选状态：

```text
pre_sim: pass
layout_verification: pass
post_sim: pass
pvt_sim: pass
closure_level: L6_post_layout_pvt
reward: 0.6
redesign_request: null
```

物理验证：

```text
MAGICAL_RESULT: pass
GDS_REMAP_RESULT: pass
PIN_LABEL_RESULT: pass
PIN_SHAPE_RESULT: pass
DRC_COUNT: 0
CONNECTIVITY_LVS_MATCH: yes
NETGEN_EXIT_STATUS: 0
LVS source/extracted devices: 5 / 5
LVS source/extracted nets: 8 / 8
PEX_CAPS: 25
PEX_TOTAL_CAP_FF: 8.23638 fF
PEX_OUTPUT_NODE: VOUT
```

性能指标：

| Metric | Pre-layout | Post-layout |
| --- | ---: | ---: |
| dcgain | 17.89552 dB | 17.89553 dB |
| GBW | 9.56370 MHz | 9.55550 MHz |
| phase margin | 97.1883 deg | 97.1038 deg |
| Power | 0.0138617 mW | 0.0138617 mW |
| settlingTime | 288.2 ns | 288.2 ns |

三角 PVT 均通过。聚合最差值为 `17.29063 dB` 增益、`5.19021 MHz`
GBW、`96.1042 deg` phase margin 和 `0.0361429 mW` 功耗；输出及偏置节点
headroom 也满足当前配置门限。

`Active_Area=0.567` 当前仍是 sizing proxy；其余表中性能字段来自 ngspice 输出。

## 证据文件

- `generated/analog_harness/ota_core/cand_0005/state.json`
- `generated/analog_harness/ota_core/cand_0005/layout/summary.md`
- `generated/analog_harness/ota_core/cand_0005/layout/lvs_result_summary.md`
- `generated/analog_harness/ota_core/cand_0005/layout/pex_summary.md`
- `generated/analog_harness/ota_core/cand_0005/sim/pre_layout/ACDC.log`
- `generated/analog_harness/ota_core/cand_0005/sim/post_layout/ACDC.log`
- `generated/analog_harness/ota_core/cand_0005/sim/post_layout_pvt/corner_evidence.json`

## 当前边界

- 本记录证明的是该 `ota_core` 候选在当前环境中 DRC count 为 0，不能外推为 MAGICAL 的通用 Sky130 适配已经 DRC-clean。
- LVS 是 `mos_only_projection` connectivity LVS；本 OTA 没有显式 R/C，但该结果仍不是任意 passive-aware signoff 声明。
- PVT 已覆盖 TT/SS/FF；它仍是当前配置的三角验证，不代表完整 foundry signoff corner 集。
- `init-design` 当前只开放 `--kind ota`，端口和角色识别采用明确别名与连接关系；无法可靠推断时会报错，不会静默猜测。

## M2 完成标准

第二阶段最小目标已经满足：OTA auto-config、独立 OTA simulation template、pre-sim、layout、Magic DRC、Netgen LVS、PEX、post-sim 和 PVT 已接入同一 harness。下一阶段可以在保持 SMC/OTA L6 回归的前提下接入新电路类型，而不是继续往 OTA 主线上叠加电路特例。
