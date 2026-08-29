# IOT — 模拟芯片 Agent 与 DFCFC2 实验仓库

这个仓库是一个整理后的单仓库工作区，用来复现和继续推进一条主线：

```text
师兄 Step300 GRPO sizing
-> main-harness L0 到 L6 admission
-> DFCFC2 post-layout / raw PEX 证据
-> 寄生建模数据集
-> Agent 工作流与 Web 展示
```

核心思想很简单：GRPO 给出 sizing 候选，`main-harness` 把候选送入真实/半真实的 EDA 流程验证，只有证据足够干净的结果才进入长期数据。仓库里的工具链和数据入口已经固定下来，新的实验输出默认只写到 `runs/`，不污染黄金数据。

## 现在这个仓库解决什么问题

我们要做的不是一个普通网页 demo，也不是单纯收集 SPICE 文件。这个仓库承担三件事：

1. 复现师兄 GRPO 在 DFCFC2 电路上的 Step300 sizing 结果。
2. 把这些 sizing 接入 `main-harness`，按 L0 到 L6 逐级验证它们是否真的能形成可用的物理证据。
3. 保存 DFCFC2 的 `state.json + pex.spice` 数据，为后续寄生建模和 Agent 展示提供可追溯事实。

两个网页也放在同一个仓库里：

- `apps/analog-circuit-platform/`：融智芯模拟芯片设计服务展示页。
- `apps/agent-showcase/`：后续展示 Agent 如何工作、如何调用 harness、如何解释结果的页面。

## Agent 如何运作

这里的 Agent 不应该“凭空画版图”或者跳过验证直接宣布成功。它的角色更像一个实验调度员、证据管理员和失败归因器。

典型循环是：

```text
1. 从 GRPO checkpoint / exported pool 中取一个 sizing candidate
2. 生成 main-harness 可消费的 config/state
3. 执行 L0 -> L6 的逐级检查
4. 读取仿真、layout、DRC、LVS、PEX、PVT 证据
5. 判断 candidate 该晋级、回退、重试、换 sizing，还是归档
6. 只有满足数据准入条件的结果才进入寄生建模数据
```

Agent 的判断边界：

- sizing 不合法时，不应该浪费 EDA 资源。
- pre-layout 性能不达标时，优先回到 GRPO/search/sizing。
- layout 或物理验证失败时，优先归因到 MAGICAL、Magic、Netgen、PDK 或 harness 配置。
- post-layout 性能被寄生破坏时，把 PEX 和性能变化作为反馈，而不是把它当成普通 sizing fail。
- 没有 L6 和可解析 raw PEX 的候选，不应该被当成寄生建模正样本。

## EDA 工具调用链

`main-harness` 是总调度入口，EDA 工具之间的关系大致是：

```text
tools/main-harness/bin/run-dfcfc2
-> tools.analog_harness.grpo_to_pcs_admission_runner
-> candidate config/state
-> MAGICAL placement/routing
-> Sky130 GDS remap / pin labeling / layout post-process
-> Magic DRC
-> Magic extraction / raw PEX
-> Netgen connectivity LVS
-> ngspice pre-layout / post-layout / PVT simulation
-> admission summary / evidence packet
```

更准确地说，Agent/Web 不直接执行 `magic`、`netgen-lvs` 或 Docker 里的
MAGICAL。Agent 只决定“下一步应该验证什么”，真实执行由 `main-harness`
统一编排，并把日志、GDS、SPICE、PEX summary 和 L0-L6 事件再交还给 Agent。

各工具的责任：

| 工具 | 作用 |
|---|---|
| `tools/main-harness/` | 主流程调度、candidate 编译、L0-L6 admission、证据汇总 |
| `tools/analoggym-grpo/` | 冻结的 AnalogGym/GRPO 来源，用于解释和复现 Step300 sizing |
| `tools/magical/` | 冻结的 MAGICAL/Sky130 相关工具快照 |
| MAGICAL Docker | MAGICAL Docker 负责 placement/routing，生成 `.place.gds`、`.route.gds`、`.ioPin` 和 routing 日志 |
| Sky130 adapter | 把 MAGICAL internal GDS remap 到 Sky130 layer，并补 top-port pin label / pin shape |
| Magic | Magic 负责 DRC、layout extraction 和 raw PEX；DRC 用 `drc check/drc count`，抽取用 `extract all/ext2spice` |
| Netgen | Netgen 负责 connectivity LVS，比对 source connectivity netlist 与 extracted connectivity netlist |
| ngspice | pre-layout、post-layout、PVT 性能仿真 |
| `tools/runtime/bin/magic` | 本仓库的 Magic wrapper，避免误用系统里的其他 Magic 版本 |

注意：LVS 当前强调 connectivity，不等同于完整 property-level signoff。PEX summary / raw PEX 是寄生建模的重要输入，但它也不是最终芯片 signoff。

底层一次 layout/physical verification 的真实调用顺序通常是：

```text
1. Docker 中运行 MAGICAL.py，生成 placement/routing GDS
2. remap_gds_to_sky130.py 把 route GDS 映射到 Sky130 drawing layers
3. add_sky130_pin_labels_from_iopin.py 添加顶层 pin label
4. add_sky130_pin_shapes_from_iopin.py 添加顶层 pin shape
5. magic -dnull -noconsole -rcfile sky130A.magicrc 执行 DRC Tcl
6. magic -dnull -noconsole -rcfile sky130A.magicrc 执行 extraction Tcl
7. prepare_lvs_netlists.py 生成 source/extracted connectivity netlist
8. netgen-lvs -batch lvs 执行 connectivity LVS
9. summarize_magic_pex.py 从 raw extracted SPICE 统计寄生电容
```

因此，DRC/LVS/PEX 不是网页上的“状态灯”，而是来自 Magic、Netgen 和
raw extracted SPICE 的文件证据。Agent 读取这些证据后，才决定 candidate
进入 L5/L6、回到 sizing、回到 layout/routing，还是停止并标记环境问题。

## 环境与版本基线

当前项目基线以已跑通过的 DFCFC2 记录为准：

| 项 | 当前基线 |
|---|---|
| GRPO commit | `9f2cbba1463efeb5d6160311630e5d56b297f9bf` |
| MAGICAL commit | `77fa037ac58b7194b5c5646fc4e511e9eec16ff9` |
| Magic | Magic 8.3.637 |
| Netgen | Netgen 1.5.133 |
| PEX Magic image | `local/pcs-magic:8.3.637-v1` |
| PEX Magic image id | `sha256:09c1c5f465142e1d0de0c3488bc650bd334c29feb9ab828093121a549ad2b8b8` |
| MAGICAL Docker | `jayl940712/magical:latest` |
| PDK | Sky130A，本机路径写入 `config/local.env` |

本机环境文件不进 Git：

```bash
cp config/env.example config/local.env
```

需要填写或确认的关键项：

```bash
export SKY130A=/path/to/sky130A
export PATH=/home/qlf/IOT/tools/runtime/bin:$PATH
export MAGIC_BIN=/home/qlf/IOT/tools/runtime/bin/magic
export NETGEN_BIN=netgen
export NGSPICE_BIN=ngspice
export MAGICAL_DOCKER_IMAGE=jayl940712/magical:latest
export MAGICAL_PEX_MAGIC_DOCKER_IMAGE=local/pcs-magic:8.3.637-v1
export MAGICAL_PEX_MAGIC_EXPECTED_IMAGE_ID=sha256:09c1c5f465142e1d0de0c3488bc650bd334c29feb9ab828093121a549ad2b8b8
export MAGICAL_PEX_MAGIC_VERSION=8.3.637
```

更多环境细节见 `docs/environment.md`。

## L0 到 L6 怎么评级划分

L0 到 L6 是 candidate 从“只是一个 sizing”到“有可复用物理证据”的晋级链。等级越高，证据越接近真实可用。

| 等级 | 含义 | 通过后说明 |
|---|---|---|
| L0 | candidate sizing/config 合法，能编译成 harness 输入 | 可以进入仿真，不代表性能好 |
| L1 | pre-layout nominal simulation 通过 | 单点典型条件下性能可用 |
| L2 | pre-layout PVT simulation 通过 | 布局前跨角落更稳 |
| L3 | layout 生成成功 | 有版图产物，但还没证明物理正确 |
| L4 | scoped physical verification 通过 | DRC/LVS/PEX 等物理证据达到当前声明范围 |
| L5 | post-layout nominal simulation 通过 | 加入寄生后典型条件仍可用 |
| L6 | post-layout PVT simulation 通过 | 加入寄生后跨角落仍可用，可作为高质量候选证据 |

对 DFCFC2 寄生建模来说，最重要的是：candidate 至少要有可解析的 raw PEX；如果要作为强证据，优先使用 L6 且 raw PEX parseable 的样本。

## 不达标时 Agent 怎么处理

失败不是垃圾，它是路由信号。Agent 不应该把所有 fail 都混成“这个点不好”，而应该判断失败属于哪一层。

| 失败位置 | 常见含义 | Agent 应该做什么 |
|---|---|---|
| L0 fail | sizing 越界、参数非法、config 无法编译 | 回到 legalizer / GRPO action space，不启动 EDA |
| L1 fail | nominal 性能不达标 | 反馈给 sizing/search，换候选 |
| L2 fail | PVT 角落不稳 | 记录具体 corner 和 hard metric，要求更稳健 sizing |
| L3 fail | MAGICAL placement/routing 或 layout 生成失败 | 归因到 layout 策略、MAGICAL runtime、几何/约束问题 |
| L4 DRC fail | 版图规则错误 | 归因到 physical/layout adapter，不进入 post-layout 性能结论 |
| L4 LVS fail | 连接关系不一致 | 检查 pin、netlist normalization、GDS remap、Netgen setup |
| L4 PEX fail | raw PEX 缺失或不可解析 | 不进入寄生建模数据；修 extraction / Magic / PDK |
| L5 fail | 寄生导致 nominal post-layout 性能失败 | 把 PEX 影响反馈给 sizing 或 layout 策略 |
| L6 fail | PVT 下 post-layout 不稳 | 保留为诊断样本，不能升级为强通过证据 |
| 环境 fail | Magic/Netgen/ngspice/Docker/PDK 不匹配 | 停止候选判断，先修环境，不把锅甩给电路 |

一句话：Agent 的动作不是“失败就重跑”，而是“失败先归因，再决定是换 sizing、修环境、修 layout 策略，还是归档诊断证据”。

## 最常用入口

基础检查：

```bash
./tools/doctor
./tools/data inspect-dfcfc2
```

查看 DFCFC2 L0-L6 将执行什么：

```bash
./tools/main-harness/bin/run-dfcfc2 --print-command --limit 1
```

只准备 run plan，不执行候选：

```bash
./tools/main-harness/bin/run-dfcfc2 --dry-run --limit 1
```

真实执行一个 candidate：

```bash
./tools/main-harness/bin/run-dfcfc2 --limit 1
```

继续执行或恢复：

```bash
./tools/main-harness/bin/run-dfcfc2 --resume
```

完整 pool100：

```bash
./tools/main-harness/bin/run-dfcfc2
```

输出默认进入：

```text
runs/dfcfc2-l0-l6/<timestamp>/
```

## 数据位置

| 路径 | 用途 |
|---|---|
| `data/dfcfc2/circuit/` | DFCFC2 原始电路入口 |
| `data/dfcfc2/grpo/` | Step300 checkpoint、policy、agent、pool100 sizing export |
| `data/dfcfc2/l0-l6/portable-step300-pool100/` | 从当前单仓库重新发起 L0-L6 的 portable 输入 |
| `data/dfcfc2/l0-l6/v12-step300-pool100-admission/` | 已保留的 DFCFC2 admission 证据 |
| `data/dfcfc2/modeling/` | canonical 寄生建模数据：95 组 `state.json + pex.spice` |
| `runs/dfcfc2-l0-l6/` | 新 L0-L6 实验输出；被 Git 忽略 |

`data/dfcfc2/modeling/` 是长期保留的数据区，不要把新实验直接写进去。新实验先进入 `runs/`，确认数据质量后再单独做数据晋级。

## 仓库结构

| 路径 | 用途 |
|---|---|
| `apps/analog-circuit-platform/` | 融智芯模拟芯片设计服务展示页 |
| `apps/agent-showcase/` | Agent 工作流展示页 |
| `config/` | 锁文件、环境模板、本机环境入口 |
| `data/dfcfc2/` | DFCFC2 电路、GRPO 输入、L0-L6 证据、寄生建模数据 |
| `docs/` | 当前文档入口 |
| `memory/` | Codex 工作流记录 |
| `tools/main-harness/` | 主 harness，原 PCS harness，后续统一称 main-harness |
| `tools/analoggym-grpo/` | 冻结的 AnalogGym/GRPO 仓库快照 |
| `tools/magical/` | 冻结的 MAGICAL/SKY130 工具快照 |
| `tools/runtime/` | Magic wrapper 等本仓库运行时辅助工具 |
| `tools/common/` | 路径解析、数据检查、doctor 支撑 |
| `tools/integrations/analog-coder-pro/` | 可选集成：AnalogCoderPro |
| `tools/design/web-design-skill/` | 可选网页/设计工具 |
| `runs/` | 本地运行输出；被 Git 忽略 |

## 维护约定

- `tools/analoggym-grpo/` 和 `tools/magical/` 是冻结基线，不能在里面随手 `git pull`。
- 要升级冻结工具链，必须单独开上游更新任务，并重新跑数据检查、doctor、main-harness 测试和 DFCFC2 L0-L6 门禁。
- `config/local.env` 只放本机路径、Docker image 信息和私有环境变量，不提交。
- 新实验输出写到 `runs/`，不要直接写回 `data/dfcfc2/modeling/`。
- `data/dfcfc2/modeling/current` 指向当前 canonical 建模数据版本。
- 如果环境不一致，先修环境；不要把环境错误当成电路或算法失败。

## 进一步阅读

- `docs/architecture.md`：仓库结构和数据/工具/网页之间的关系。
- `docs/data.md`：DFCFC2 数据放在哪里，哪些是建模数据，哪些是 L0-L6 证据。
- `docs/environment.md`：环境配置、doctor、main-harness L0-L6 启动方式。
- `tools/main-harness/README.md`：main-harness 内部的 Sky130/MAGICAL flow 说明。
