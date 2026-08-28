# IOT — 模拟芯片 Agent 与 DFCFC2 实验仓库

这个仓库现在按“一个主仓库、固定工具链、固定数据入口”整理。

当前主线是：

```text
师兄 GRPO / AnalogGym sizing
-> main-harness L0-L6 admission
-> DFCFC2 PEX / state 数据
-> 寄生建模数据集
-> Agent 展示网页
```

## 最常用入口

```bash
./tools/doctor
./tools/data inspect-dfcfc2
./tools/main-harness/bin/run-dfcfc2 --print-command --limit 1
```

真正跑 L0-L6 前，先复制并填写本机环境：

```bash
cp config/env.example config/local.env
```

`config/local.env` 不进 Git，用来放本机的 Sky130、Magic、Docker 等路径。

## 目录地图

| 路径 | 用途 |
|---|---|
| `data/dfcfc2/modeling/` | canonical 寄生建模数据：95 组 `state.json + pex.spice`，含 Step300 64-ID split |
| `data/dfcfc2/grpo/` | 师兄 GRPO Step300 checkpoint、policy、agent、pool100 sizing export |
| `data/dfcfc2/l0-l6/` | DFCFC2 L0-L6 admission 证据与 portable replay 输入 |
| `tools/main-harness/` | 主 harness，原 PCS harness，后续统一称 main-harness |
| `tools/analoggym-grpo/` | 冻结的 AnalogGym/GRPO 仓库快照 |
| `tools/magical/` | 冻结的 MAGICAL/SKY130 工具快照 |
| `tools/common/` | 仓库公共脚本：路径、数据检查、doctor 支撑 |
| `tools/integrations/analog-coder-pro/` | 可选集成：AnalogCoderPro |
| `tools/design/web-design-skill/` | 可选设计/网页 skill 工具 |
| `apps/analog-circuit-platform/` | 融智芯模拟芯片设计服务展示页 |
| `apps/agent-showcase/` | 即将展示 Agent 工作流的网页 |
| `config/` | 锁文件、环境模板、本地环境入口 |
| `docs/` | 当前文档入口 |
| `memory/` | Codex 当前工作流记录 |
| `runs/` | 本地运行输出；被 Git 忽略 |

## 关键约定

- `tools/analoggym-grpo/` 和 `tools/magical/` 是冻结基线，不能在里面随手 `git pull`。
- 新实验输出写进 `runs/`，不要写回 `data/dfcfc2/modeling/`。
- `data/dfcfc2/modeling/current` 指向当前 canonical 版本。
- 删除旧目录前必须先过硬门禁：数据检查、main-harness 测试、网页测试/构建、嵌套 Git 检查、以及可用环境下的 L0-L6 入口验证。

更多说明见：

- `docs/architecture.md`
- `docs/data.md`
- `docs/environment.md`
