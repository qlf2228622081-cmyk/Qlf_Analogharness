# Copilot Instructions — IOT Project

## 首要规则

首先阅读根目录的 `AGENTS.md`，理解 IOT 开发工作流（agent_workflow + Superpowers 融合流程）。

## 阅读顺序

进入新会话时，按以下顺序读取文件建立上下文：

1. `AGENTS.md` — 工作流规则
2. `plans/README.md` — 计划层说明
3. `plans/000_working_principles.md` — 工作准则
4. `plans/010_project_context.md` — 项目上下文
5. `plans/020_current_roadmap.md` — 当前路线图
6. `plans/030_architecture_decisions.md` — 架构决策
7. `plans/040_active_workstreams.md` — 活跃 workstream 索引
8. `plans/050_next_actions.md` — 下一步行动
9. `plans/handoff_note.md` — 跨 AI 切换接力笔记（如有）

然后读取对应的 `agent_workflow/workstreams/<活跃 workstream>/` 下的 `tasks.md` 和 `execution-log.md`。

## 核心约束

- 不要跳过 `spec`（需求澄清）阶段直接写代码
- 实现类任务优先使用 TDD：先写验证/测试，再写实现
- 每个 task 必须有可验证的完成命令
- 发现 bug 不要顺手改，创建 fix-task 挂到 workstream
- 每完成一个 task，立即更新 `execution-log.md` 和 `tasks.md`
- 验证必须在声明完成之前执行，不能只靠代码阅读判断
- 完成一个 task 或 workstream 后，读取 `.github/skills/retrospective/SKILL.md` 执行回顾与改进提议
- `.github/skills/` 下的 SKILL 文件包含领域专业知识，涉及 EDA/模拟版图/放大器拓扑时优先参考
- 涉及论文阅读、论文写作、实验图、相关工作或 EDA 研究定位时，先读 `.github/skills/ROUTING.md` 选择最窄的 skill；`eda-research` 是研究总入口，具体任务再转给 paper/figure/evidence/writing 子 skill
