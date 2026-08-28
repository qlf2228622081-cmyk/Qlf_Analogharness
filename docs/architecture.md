# Architecture

IOT 现在按单仓库组织，核心原则是“可复现实验入口固定，工具链冻结，输出另存”。

```text
apps/
  analog-circuit-platform/   # 融智芯服务展示页
  agent-showcase/            # Agent 工作流展示页

data/
  dfcfc2/
    circuit/                 # DFCFC2 原始电路入口
    grpo/                    # Step300 GRPO checkpoint/policy/export
    l0-l6/                   # L0-L6 admission 证据和 portable replay
    modeling/                # 95 组寄生建模 canonical 数据

tools/
  main-harness/              # L0-L6 主流程
  analoggym-grpo/            # 冻结 GRPO 快照
  magical/                   # 冻结 MAGICAL 快照
  common/                    # 仓库公共工具
  integrations/
    analog-coder-pro/        # 可选集成
  design/
    web-design-skill/        # 可选设计工具
```

数据流：

```text
data/dfcfc2/grpo
-> data/dfcfc2/l0-l6/portable-step300-pool100
-> tools/main-harness/bin/run-dfcfc2
-> runs/dfcfc2-l0-l6/<timestamp>
-> data/dfcfc2/modeling   # 只有经过确认的数据才进入 canonical 建模集
```

`runs/` 是本地运行区，不进 Git；`data/` 是经过筛选后要长期保留的实验事实。
