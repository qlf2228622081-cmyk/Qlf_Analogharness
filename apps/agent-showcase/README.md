# Agent Showcase

`agent-showcase` 是 IOT 仓库里的 Agent 工作流展示页。它的目标不是替代 `main-harness`，而是把 Agent 调度、L0 到 L6 证据、EDA 失败归因和运行产物用网页方式讲清楚。

## 它展示什么

页面重点展示：

- Agent 如何接收一个候选电路或 sizing。
- Agent 如何把候选送入 `tools/main-harness`。
- GRPO、layout、DRC、LVS、raw PEX、post-layout simulation、PVT 这些证据如何串起来。
- L0 到 L6 每一级的状态如何影响 Agent 的下一步。
- 失败时 Agent 如何区分 sizing 问题、layout 问题、EDA 环境问题和寄生导致的性能问题。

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
├── public/demo-layout/      # 前端演示用静态 layout 图片
├── scripts/                 # 录屏/演示启动脚本
└── src/                     # React 前端

tools/main-harness/          # Agent 展示连接的主 harness
config/local.env             # 本机 EDA 环境入口
runs/agent-showcase/         # 展示页运行输出
```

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
