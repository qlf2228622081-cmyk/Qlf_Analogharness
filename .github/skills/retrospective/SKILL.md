---
name: retrospective
description: Use after finishing a task or workstream — review what was done, diagnose gaps, propose improvements, and let the user choose next steps.
---

# Retrospective — 执行后回顾与改进提议

在完成一个 task 或 workstream 的 `finish` 阶段后自动触发。
不跳过，不省略，不自己替用户做决定。

---

## 流程

### 1. 回顾（Review）

读取以下文件建立上下文：

- `execution-log.md` — 刚完成了什么 task，验证命令及其输出
- `tasks.md` — task 的 target 和 artifact
- `backlog.md`（如有）— 已知的未完成缺口
- `handoff_note.md`（如有）— 跨 AI 接力状态；模板见 `agent_workflow/templates/handoff-note.md`

确认：

- 验证是否通过（`verify` 命令返回码 = 0？）
- 产物是否存到了指定的 `artifact` 路径？
- 日志是否已追加（`execution-log.md`）？

### 2. 诊断（Diagnose）

对比实际结果和 task 的 target：

- 验证通过了吗？如果没有，原因是什么？
- 有没有顺手改了 bug 但没有建 fix-task？（违反 AGENTS.md）
- `handoff_note.md` 是否已更新？是否记录了 `context_pack`、验证命令、下一步和 reactivation prompt？
- 有没有未记录到 backlog 的新缺口？

### 3. 提议（Propose）

向用户输出结构化的回顾与改进建议，格式如下：

```
── 回顾：<workstream/task> ──

✅ 已完成: Txxx (title, verify 结果)
📦 产物: path/to/artifact

📋 改进建议:
  A) <改进 1 的简短描述> (收益: xxx, 成本: ~N min)
  B) <改进 2 的简短描述> (收益: xxx, 成本: ~N min)
  C) 暂不改进，进入下一 workstream / 结束

请选择 A/B/C 或提出你的想法
```

### 4. 响应选择（Act）

| 用户选 | 执行 |
|--------|------|
| **A** 或 **B** | 立即创建一个 fix task 挂到当前 workstream，按 TDD 执行 |
| **改进**（自由文本） | 追问"具体想改哪个方向？"，修改提议后重新输出 A/B/C |
| **C** | 记录"用户否决"到 `execution-log.md`，关闭当前 workstream |

---

## 示例输出

```
── 回顾：frontsim_next_iteration T103b ──

✅ 已完成: T103b (两级 Opamp 教学样板, verify 通过)
📦 产物: schematics/tutorial_opamp.spice (61.0dB, 11.2MHz GBW)

📋 改进建议:
  A) 为教学链生成 Bode 图预览 PNG (收益: 可视化展示, 成本: ~15min)
  B) 将 doctor.py 集成到 agent_workflow bootstrap 脚本 (收益: 新 workstream 自动诊断, 成本: ~10min)
  C) 暂不改进，进入下一 workstream

请选择 A/B/C 或提出你的想法
```

---

## 约束

- 不要自己决定选 A、B 还是 C——必须等用户回复
- 不要跳过回顾步骤直接提议
- 提议最多 3 个选项，超过 3 个时合并或优先级排序
- 如果 backlog 中已有 P0 项，改进建议应优先覆盖 P0
