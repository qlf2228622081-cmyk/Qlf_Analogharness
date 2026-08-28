# MAGICAL Sky130 Analog Harness

本文件是团队拉取、理解、复现和继续开发本仓库的入口。权威的当前状态
仍由 [`CURRENT_STATUS.md`](CURRENT_STATUS.md) 维护；本文件只提供发布版导航，
不替换既有 evidence。

## 项目目标

Analog Harness 将模拟电路候选生成与 MAGICAL/Sky130 物理验证连接起来，
形成从候选、前仿真、PVT、placement/routing、Magic DRC/抽取、Netgen
connectivity LVS、PEX 到后仿真的可审计闭环。

长期目标是逐步替换 mockPDK 兼容接口，使用真实 Sky130 layer、techfile、
LEF 和 GDS 语义，并进入可复现的 Magic DRC 与 Netgen LVS 验证。

## 当前完成状态

Last verified: 2026-08-05。

| 电路 | Closure | DRC | LVS | PEX | PVT | Performance feasible |
| --- | --- | ---: | --- | --- | --- | --- |
| SMCNR_SE_2st_AMP | L6 | 0 | yes | 34 / 432.739 fF | 3/3 | true |
| ota_core | L6 | 0 | yes | 25 / 8.18088 fF | 3/3 | true |
| current_mirror_core | L6 | 0 | yes | 10 / 6.55371 fF | 3/3 | true |
| inverter_core | L6 | 0 | yes | 6 / 4.20175 fF | 3/3 | true |
| Fan_SMC_Pin_3 | L6 | 0 | yes | 115 / 520.847 fF | 3/3 | false |
| Leung_NMCF_Pin_3 | L6 | 0 | yes | 115 / 232.137 fF | 3/3 | false |
| Alfio_RAFFC_Pin_3 | L6 | 0 | yes | 130 / 99.3231 fF | 3/3 | null |
| Sau_CFCC_Pin_3 | L6 | 0 | yes | 99 / 227.913 fF | 3/3 | null |
| Ramos_PFC_Pin_3 | L6 | 0 | yes | 114 / 1758.08 fF | 3/3 | null |
| Leung_DFCFC1_Pin_3 | L6 | 0 | yes | 142 / 1351.17 fF | 3/3 | null |
| Leung_DFCFC2_Pin_3 | L6 | 0 | yes | 106 / 513.117 fF | 3/3 | null |
| HoiLee_AFFC_Pin_3 | L6 | 0 | yes | 156 / 272.485 fF | 3/3 | null |
| Peng_ACBC_Pin_3 | L6 | 0 | yes | 127 / 251.969 fF | 3/3 | null |
| Leung_NMCNR_Pin_3 | L2 | - | - | - | pre 3/3 | null |
| Tan_CLIA_Pin_3 | L2 | - | - | - | pre 3/3 | null |
| Qu2017_AZC_Pin_3 | L2 | 0 log | no | 126 / 128.985 fF before LVS failure | pre 3/3 | null |
| Yan_AZ_Pin_3 | L6 | 0 | yes | 114 / 135.36 fF | 3/3 | null |

四个参考电路的新鲜物理回归为 `4/4 PASS`。SMC 最新回归候选达到
L6、DRC 0、LVS yes、PEX present、PVT 3/3，并在当前探索性 measurement
contract 下 `performance_feasible=true`。

Fan 和 Leung 的 route-added connectivity 几何缺陷已修复，两者均达到
L6、DRC 0、connectivity LVS yes、PEX present 和 post-layout PVT 3/3；
性能仍为 `false`。Stage 3 为 11/11 pre-layout nominal/PVT 通过，
A 批 7/7 L6，加上 Yan 后累计 8/11 L6。NMCNR、Tan 仍阻塞于
需审计的非等宽 symmetry pair，Qu2017 阻塞于 21-to-20-net
connectivity LVS 拓扑合并。

## 证据边界

当前验证范围严格为：

```text
mos_only_projection + hybrid passive overlay
```

这些结果不证明 passive-inclusive full-GDS LVS、native passive signoff，
也不证明 Fan/Leung 已达到 L4+ 或性能可行。L6 本身也不自动代表任何未在
measurement contract 中定义的原始芯片规格 signoff。

## 获取仓库

```bash
git clone --recurse-submodules \
  git@github.com:Computing-Intelligent-Decision-Team/pcs-harness.git
cd pcs-harness
```

`anaroute/` 和 `device_generation/` 已作为普通源码目录纳入同一个仓库，
无需额外 clone 或权限。它们的 upstream URL 和导入基准见
[`../../THIRD_PARTY_PROVENANCE.md`](../../THIRD_PARTY_PROVENANCE.md)。

原项目的 `ConstGen` 和 `IdeaPlaceEx` 仍是 upstream submodule。如果初次
clone 未递归初始化，并且需要本地编译完整 MAGICAL，可执行：

```bash
git submodule sync --recursive
git submodule update --init --recursive
```

一个父仓库 commit 会同时固定 Harness、Anaroute guards/route failure
diagnostics 和 device pin/guard-ring geometry，避免跨仓库版本错配。

## 环境与依赖

必需组件：

- Python 3 与 `PyYAML`；
- Docker；
- Magic；
- Netgen/`netgen-lvs`；
- ngspice；
- Sky130A PDK；
- 本地编译完整 MAGICAL 时初始化 `ConstGen`、`IdeaPlaceEx` submodules。

仓库不包含 Sky130 PDK 或 Docker image。配置示例：

```bash
python3 -m pip install -r requirements.txt
export SKY130A=/path/to/sky130A
export ANALOG_GYM_ROOT=/path/to/AnalogGym-Opt
export ANALOG_BENCH_ROOT=/path/to/AnalogGym-benchmark-checkout
```

`ANALOG_GYM_ROOT` 仅在使用外部 GRPO/sizing 后端时需要。外部 AnalogGym
仓库不属于本发布，不能由本仓库脚本修改。Fan/Leung 复现还要求
`ANALOG_BENCH_ROOT/AnalogGym/Amplifier/spice_netlist/` 下存在相应公开
benchmark netlist。

## 快速开始

不调用布局和仿真工具的控制流 smoke test：

```bash
python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --max-candidates 1 \
  --layout-budget 0 \
  --skip-layout \
  --skip-sim
```

检查已发布的四电路基线：

```bash
python3 -m tools.analog_harness.cli regression
```

在依赖齐全后执行新的隔离物理回归：

```bash
python3 -m tools.analog_harness.cli regression \
  --execute \
  --fresh-root generated/analog_harness/regression_reproduction
```

## 测试

```bash
python3 -m unittest discover -s tools/analog_harness/tests -p 'test_*.py'

docker run --rm -v "$PWD:/MAGICAL" -w /MAGICAL \
  -e PYTHONPATH=/MAGICAL/flow/python \
  jayl940712/magical:latest python3 -m unittest -v \
  flow.python.tests.test_pin_shape_validation

docker run --rm -v "$PWD:/MAGICAL" -w /MAGICAL \
  -e PYTHONPATH=/MAGICAL/anaroute:/usr/local/lib/python3.7/site-packages \
  jayl940712/magical:latest python3.7 -m unittest -v \
  /MAGICAL/anaroute/tests/test_api_guards.py \
  /MAGICAL/anaroute/tests/test_route_failure_diagnostics.py

python3 -m unittest discover -s tools/sky130_adapter -p 'test_*.py'
git diff --check
git diff --check -- anaroute device_generation
```

完整 Sky130 adapter discovery 目前包含 6 个与本 milestone 无关的既有失败：
两个 stale import contract，以及 ioPin layer 3–5 purpose-map 相关断言。不得
为了发布而擅自修改这些无关测试。

## Power canonicalization 复现

先从仓库内 `anaroute` 源码构建 Python 3.7 module：

```bash
docker run --rm -v "$PWD:/MAGICAL" -w /MAGICAL/anaroute \
  jayl940712/magical:latest \
  python3.7 setup.py build_ext \
    --build-lib /MAGICAL/generated/anaroute_release_module \
    --build-temp /MAGICAL/generated/anaroute_build
```

然后执行隔离 promotion：

```bash
export STAGE_ROOT=generated/analog_harness/stage2_power_net_canonicalization_v1
export SKY130A=/path/to/sky130A
export ANALOG_GYM_ROOT=/path/to/AnalogGym-Opt
export ANALOG_BENCH_ROOT=/path/to/AnalogGym-benchmark-checkout
export MAGICAL_ANAROUTE_PYTHONPATH=/MAGICAL/generated/anaroute_release_module

ANALOG_HARNESS_RUNS_DIR="$STAGE_ROOT/fan_smc_reproduction" \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/fan_smc_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/fan_smc_pin_3_cand_0006.source_state.json \
  --no-knowledge-archive

ANALOG_HARNESS_RUNS_DIR="$STAGE_ROOT/leung_nmcf_reproduction" \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm23:xm17,xm22:xm18,xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/leung_nmcf_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/leung_nmcf_pin_3_cand_0001.source_state.json \
  --no-knowledge-archive
```

Router identity audit：

```bash
python3 -m tools.analog_harness.audit_router_gr \
  --gr "$STAGE_ROOT/fan_smc/cand_0002/case/fan_smc_pin_3.gr" \
  --vdd vdda \
  --vss gnda \
  --output "$STAGE_ROOT/fan_smc/cand_0002/case/router_net_identity_audit.reproduced.json"
```

复现命令只写入新的 reproduction 路径，不覆盖已发布 evidence。

## Evidence 索引

权威状态：

- [`CURRENT_STATUS.md`](CURRENT_STATUS.md)
- [`2026.7.26周报-SMC更新版.md`](2026.7.26周报-SMC更新版.md)

精选 generated evidence：

- `generated/analog_harness/stage2_power_net_canonicalization_v1/completion_audit.md`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/root_cause_report.md`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/canonicalization_contract.md`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/net_identity_audit.json`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/physical_closure_report.md`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/regression_report.md`
- `generated/analog_harness/stage2_power_net_canonicalization_v1/regression/summary.csv`

发布版机器可读总览：

- [`evidence_release_v1/summary.json`](evidence_release_v1/summary.json)
- [`evidence_release_v1/summary.csv`](evidence_release_v1/summary.csv)

## 已知限制与下一阶段

当前最高优先级 blocker 属于 `connectivity_adapter`：路由新增几何导致 Fan
与 Leung 出现共同的三器件丢失/网络合并。下一阶段应：

1. 在 device terminal/net 层面对比 place-only 与 routed connectivity；
2. 定位共同的 route/power-stack over-connectivity 形状；
3. 判断根因属于 power-stack access layer、route export/remap 或其他几何；
4. 应用最小修复并保持 DRC 0；
5. 仅在 LVS yes 后运行 post-layout nominal/PVT。

修复过程中不得改变 sizing 来掩盖 connectivity 问题，也不得放宽
source canonicalization contract。
