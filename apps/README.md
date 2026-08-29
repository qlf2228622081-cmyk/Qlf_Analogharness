# Apps

`apps/` 下面只保留两个面向展示的网页，它们承担的角色不同：

| App | 作用 | 是否直接调用 EDA |
|---|---|---|
| `analog-circuit-platform/` | 融智芯模拟芯片设计服务展示页，面向客户/访客解释服务能力 | 不直接调用 EDA |
| `agent-showcase/` | Agent 工作流展示页，面向内部演示 Agent 如何读取证据、调用 harness、解释 L0-L6 结果，并用 11 步素材链展示从 baseline 网表到最终 GDSII 的闭环 | 通过后端连接 `tools/main-harness` |

这两个网页都不是新的实验数据入口。实验和物理闭环仍然由仓库根部的 `tools/main-harness`、`data/dfcfc2` 和 `runs/` 管理。

## 两个网页的边界

`analog-circuit-platform` 是“服务展示厅”。它展示融智芯的模拟芯片设计服务、案例、咨询入口和前端交互，不负责发起 GRPO、MAGICAL、Magic、Netgen 或 ngspice 运行。

`agent-showcase` 是“Agent 展示厅”。它展示 Agent 如何把输入候选送进 `tools/main-harness`，如何读取 DRC/LVS/PEX/PVT 证据，以及失败时如何解释下一步。当前演示素材位于 `agent-showcase/assets/`，采用 11 个 `txt + png` 步骤：先输出 Agent 思考旁白，再展示对应图片证据。真实或演示运行输出默认写入 `runs/agent-showcase/`。

## 常用命令

融智芯服务展示页：

```bash
cd apps/analog-circuit-platform
pnpm install
pnpm test
pnpm build
pnpm dev
```

默认开发端口是端口 3102。

Agent 展示页：

```bash
cd apps/agent-showcase
pnpm install
pnpm test --run
pnpm build
pnpm dev
```

默认开发端口是端口 3103。它的后端 API 演示端口是端口 8103，具体说明见 `agent-showcase/README.md`。

## 维护约定

- 不要把 EDA 输出写进 `apps/`。
- 不要在网页代码里硬编码新的实验数据路径；展示数据应来自 `runs/`、后端 API 或明确的 public demo asset。
- 如果要接真实 harness，入口应保持在 `tools/main-harness`，环境应通过仓库根部的 `config/local.env` 管理。
- 两个 app 的 README 只讲各自怎么运行和边界；全局实验主线见仓库根部 `README.md`。
