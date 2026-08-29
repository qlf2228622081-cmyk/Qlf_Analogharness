# Agent Showcase

`agent-showcase` 是 IOT 仓库里的 Agent 工作流展示页。它的目标不是替代 `main-harness`，而是把 Agent 调度、L0 到 L6 证据、EDA 失败归因和运行产物用网页方式讲清楚。

当前展示采用 11 步素材链：Agent 先读取真实文件、网表、报告或工具输出，再输出该步骤的思考旁白，随后展示对应图片作为可视化证据。

## 它展示什么

页面重点展示：

- Agent 如何从真实 baseline 网表开始观察一个待优化电路。
- Agent 如何把候选送入 `tools/main-harness`。
- GRPO、layout、DRC、LVS、raw PEX、post-layout simulation、PVT 这些证据如何串起来。
- L0 到 L6 每一级的状态如何影响 Agent 的下一步。
- 失败时 Agent 如何区分 sizing 问题、layout 问题、EDA 环境问题和寄生导致的性能问题。
- Agent 如何在最终输出 GDSII 前请求人工复核。

这个 app 可以展示确定性的演示 trace，也可以通过后端接入仓库内的 harness 输出。真实运行和演示运行产物默认放在 `runs/agent-showcase/`。

## 它不做什么

- 不保存 canonical 寄生建模数据。
- 不直接修改 `data/dfcfc2/modeling/`。
- 不绕过 `tools/main-harness` 直接调用 MAGICAL、Magic、Netgen 或 ngspice。
- 不把未达到 L6 的结果伪装成成功案例。

## 目录关系

```text
apps/agent-showcase/
├── backend/                 # WSGI API：启动 run、读取状态、推送事件、返回 artifact
├── assets/                  # 11 步演示素材：1-11.png、1-11.txt、真实 baseline 网表
├── public/demo-layout/      # 前端演示用静态 layout 图片
├── scripts/                 # 录屏/演示启动脚本
└── src/                     # React 前端

tools/main-harness/          # Agent 展示连接的主 harness
config/local.env             # 本机 EDA 环境入口
runs/agent-showcase/         # 展示页运行输出
```

## 11 步 Agent thinking 展示

`assets/1.txt` 到 `assets/11.txt` 是 demo 界面逐步吐出的 Agent thinking text。它们不是图片 caption，而是 Agent 在流程中真正会对用户说明的观察、判断、决策和下一步动作。

页面展示时建议遵守这个顺序：

```text
读取文件 / 工具输出
-> 输出 Agent 思考旁白
-> 展示对应图片
```

换句话说，图片是证据展示，不是推理来源。Agent 的判断应该来自网表、GRPO 搜索结果、Magic DRC 报告、Netgen LVS 报告、Magic PEX 网表和 ngspice 后仿结果。

| Step | Agent 先读取/依据 | Agent 会说明什么 | 文本 | 图片 |
|---|---|---|---|---|
| 1 | `assets/baseline_waiting_for_optimization.spice` | 从真实 DFCFC2 baseline 网表出发，观察 `.param`、`.subckt`、端口和器件结构。 | `assets/1.txt` | `assets/1.png` |
| 2 | baseline 网表与 action space 配置 | 准备调用 GRPO，把 MOS 尺寸、电容、偏置电流整理成 sizing 搜索空间，并定义 reward。 | `assets/2.txt` | `assets/2.png` |
| 3 | GRPO 搜索结果与 candidate pool | 搜索完成后选择综合表现最好的 sizing candidate。 | `assets/3.txt` | `assets/3.png` |
| 4 | 优化后的 sizing candidate | 将 candidate 送入 layout flow，开始 floorplan。 | `assets/4.txt` | `assets/4.png` |
| 5 | floorplan 输出 | 进入 placement，确定器件具体位置、朝向和匹配关系。 | `assets/5.txt` | `assets/5.png` |
| 6 | placement 输出 | 进入 routing，把连接关系落到金属层、接触孔和过孔结构中。 | `assets/6.txt` | `assets/6.png` |
| 7 | Magic DRC 报告 | Magic 发现 DRC violation，Agent 暂停后续流程并读取错误反馈。 | `assets/7.txt` | `assets/7.png` |
| 8 | 修正后的 layout、DRC/LVS/PEX 输出 | 重新 layout/routing 后 DRC 和 LVS 通过，PEX 后仿发现性能下降。 | `assets/8.txt` | `assets/8.png` |
| 9 | 前仿、PEX 后仿、DRC/LVS 结果对比 | 判断退化主要来自后端 layout/routing 寄生，而不是前端 sizing 参数。 | `assets/9.txt` | `assets/9.png` |
| 10 | 重新优化后的 layout 与验证报告 | 在不破坏 DRC/LVS 的前提下重新优化 layout/routing，并生成新的 PEX 网表。 | `assets/10.txt` | `assets/10.png` |
| 11 | 新 PEX 网表与 ngspice 后仿结果 | 后仿性能恢复并达到客户目标，请求人工复核后输出最终 GDSII 和性能指标图。 | `assets/11.txt` | `assets/11.png` |

这条展示链的重点是闭环判断：

```text
观察 → 思考 → 执行 → 反馈 → 再观察 → 再思考 → 再执行
```

例如第 9 步不会简单说“性能下降了”，而是会对比前仿、PEX 后仿、DRC 和 LVS 结果，判断问题来自后端寄生；因此第 10 步选择优化 layout/routing，而不是推翻前端 GRPO sizing。

## 环境

前端需要 Node/pnpm。后端需要 Python，并在接真实 harness 时能访问仓库根部的 `config/local.env`。

真实 EDA 运行依赖仓库根部的环境基线：

- Magic 8.3.637
- Netgen 1.5.133
- ngspice
- Sky130A PDK
- MAGICAL Docker
- PEX Magic Docker image

如果只是看前端静态页面，不需要启动真实 EDA。

## 开发命令

安装依赖：

```bash
cd apps/agent-showcase
pnpm install
```

运行测试：

```bash
pnpm test --run
```

构建：

```bash
pnpm build
```

启动前端开发服务器：

```bash
pnpm dev
```

前端默认运行在端口 3103：

```text
http://127.0.0.1:3103/
```

## 后端和 harness 连接

后端 API 负责把网页操作转成 harness run，并通过事件流把状态送回前端。

关键边界：后端不会直接绕过 main-harness 调 EDA。网页只负责收集输入、
展示事件和拉取 artifact；后端负责启动 `tools/main-harness` 的 workflow，
真实的 MAGICAL、Magic、Netgen、ngspice 调用都由 harness 内部完成。

真实运行时的主调用链是：

```text
前端点击“开始设计闭环”
-> apps/agent-showcase/backend
-> python -m tools.analog_harness.cli workflow-run
-> tools/main-harness/tools/analog_harness/layout.py
-> tools/sky130_adapter/run_sky130_case_pipeline.py
-> tools/sky130_adapter/run_sky130_case_pipeline.sh
```

进入 `run_sky130_case_pipeline.sh` 后，EDA 工具按下面的顺序工作：

```text
MAGICAL Docker
  生成 place/route GDS、ioPin、routing log
Sky130 adapter
  remap GDS，并补 pin label / pin shape
Magic DRC
  读取 Sky130 GDS，执行 drc check / drc count
Magic extraction
  执行 extract all / ext2spice，输出带寄生的 extracted SPICE
Netgen connectivity LVS
  比对 source connectivity netlist 与 extracted connectivity netlist
PEX summary
  从 raw extracted SPICE 中统计寄生电容数量和总电容
ngspice
  执行前仿、后仿和 PVT 性能验证
```

所以页面上的 DRC、LVS、PEX、L5、L6 状态，正确口径不是“前端模拟出来的
灯”，而是 harness 把工具日志、GDS、raw PEX、LVS report 和仿真结果转成
事件流后展示出来。演示 trace 可以复放这条决策链；真实成功仍以
`tools/main-harness` 产出的 evidence 为准。

关键环境变量：

| 变量 | 作用 | 默认/建议 |
|---|---|---|
| `IOT_WORKSPACE` | IOT 仓库根目录 | `/home/qlf/IOT` |
| `PCS_HARNESS_ROOT` | main-harness 路径 | `tools/main-harness` |
| `PCS_WORKFLOW_RUNS_ROOT` | Agent 展示运行输出 | `runs/agent-showcase/live_runs` |
| `PCS_WORKFLOW_BOUNDARY_SELECTION` | 演示选择文件 | `runs/agent-showcase/boundary_scan/selection.json` |
| `PCS_HARNESS_PYTHON` | 后端调用 harness 的 Python | 按本机环境填写 |
| `PCS_WORKFLOW_PORT` | 后端 API 端口 | 端口 8103 |

启动录制/演示脚本：

```bash
./apps/agent-showcase/scripts/start-recording-demo.sh \
  --run-root /home/qlf/IOT/runs/agent-showcase/recording_run \
  --selection /home/qlf/IOT/runs/agent-showcase/boundary_scan/selection.json
```

页面地址：

```text
Frontend: http://127.0.0.1:3103/
API:      http://127.0.0.1:8103/
```

脚本启动服务后不会自动判定电路成功；只有网页侧提交输入并开始 run 后，后端才创建新的运行目录。

## ChipMind trace 演示

如果只是录制“physical/MAGICAL 失败 -> Agent 诊断 -> 回到 sizing -> 成功 L6”的确定性演示，可以使用：

```bash
./apps/agent-showcase/scripts/start-recording-demo.sh --chipmind-trace
```

这个模式用于展示 Agent 决策链，不等价于新的真实 EDA 成功记录。真实成功仍以 `tools/main-harness` 产出的 L6 evidence 为准。

## 与 L0 到 L6 的关系

`agent-showcase` 只展示 L0 到 L6 的状态和解释，不定义等级本身。等级定义以仓库根部 `README.md` 和 `tools/main-harness` 为准。

展示口径：

- L0/L1/L2 失败：偏 sizing、配置或前仿真问题。
- L3/L4 失败：偏 layout、DRC、LVS、PEX 或 EDA runtime 问题。
- L5/L6 失败：偏 post-layout 和寄生影响问题。
- 只有真实 L6 加可解析 raw PEX，才可以作为高质量候选证据。
