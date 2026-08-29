# Analog Circuit Platform

`analog-circuit-platform` 是融智芯模拟芯片设计服务展示页。它面向客户/访客，用来说明服务能力、设计流程、案例展示和咨询入口。

它是一个前端展示 app，不直接调用 EDA。

## 它展示什么

- 融智芯品牌与模拟芯片设计服务定位。
- 服务页面、案例页面、咨询工作台等前端交互。
- 面向外部访客的“我们能提供什么”。

## 它不做什么

- 不直接调用 GRPO、MAGICAL、Magic、Netgen 或 ngspice。
- 不启动 `tools/main-harness`。
- 不写入 `data/dfcfc2/modeling/`。
- 不保存真实 EDA 运行结果。

如果后续要把服务展示页接到真实 Agent 或 harness，应该通过后端/API 设计一层明确边界，而不是让这个前端页面直接碰 EDA 工具。

如果页面需要展示 Agent 自动设计能力，应链接或跳转到 `apps/agent-showcase/`，不要把 GRPO、L0-L6、DRC/LVS/PEX 和后仿闭环直接塞进这个服务展示 app。

## 技术栈

- React
- Vite
- TypeScript/JavaScript
- MUI、Radix UI、Tailwind 相关样式组件
- Node test runner

## 开发命令

安装依赖：

```bash
cd apps/analog-circuit-platform
pnpm install
```

运行测试：

```bash
pnpm test
```

构建：

```bash
pnpm build
```

启动开发服务器：

```bash
pnpm dev
```

默认开发端口是端口 3102：

```text
http://127.0.0.1:3102/
```

预览构建结果：

```bash
pnpm preview
```

默认 preview 端口是 4174。

## 主要目录

```text
apps/analog-circuit-platform/
├── public/                  # logo、图片和静态资产
├── src/app/                 # 应用入口和路由
├── src/components/          # 页面组件
├── src/data/                # 服务和案例展示数据
├── src/i18n/                # 中英文文案
├── src/pages/               # 页面级组件
└── tests/                   # 前端行为测试
```

## 与 IOT 主线的关系

这个 app 是“服务展示层”。IOT 主线里的 GRPO、DFCFC2、main-harness、L0-L6、raw PEX 和寄生建模数据，由仓库根部的 `README.md`、`docs/`、`tools/` 和 `data/` 管理。

当前建议保持这个边界：

```text
analog-circuit-platform = 融智芯服务展示
agent-showcase = Agent / harness 工作流展示
tools/main-harness = EDA 和 L0-L6 主流程
```

这样前端展示、Agent 展示和真实 EDA 实验不会互相污染。
