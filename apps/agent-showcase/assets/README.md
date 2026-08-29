# Agent Showcase 素材说明

本目录保存 `agent-showcase` 页面使用的 11 步演示素材：

- `1.png` 到 `11.png`：每一步对应的可视化证据。
- `1.txt` 到 `11.txt`：Agent 在该步骤中向用户吐出的思考旁白。
- `baseline_waiting_for_optimization.spice`：真实的 DFCFC2 优化前 baseline 网表。

这些素材共同讲述一个模拟芯片设计 Agent 的闭环流程：

> 读取真实网表 → 准备 GRPO sizing → 搜索并选择 candidate → floorplan → placement → routing → Magic DRC 失败 → 修正后 DRC/LVS/PEX → 定位寄生退化来源 → 重新优化 layout/routing → 后仿恢复并请求人工复核。

这里的图片不是孤立展示，而是用于说明 Agent 如何像工程师一样，在电路参数、版图生成、物理验证和后仿反馈之间反复迭代。

## 核心原则：先读证据，再展示图片

`1.txt` 到 `11.txt` 不是普通图片 caption，也不是静态说明文档。它们是 demo 界面里 Agent 在每一步逐步吐出的“思考旁白”。

每一步的展示顺序应该是：

```text
Agent 先读取真实文件、网表、报告或工具输出
↓
Agent 说明观察、判断和下一步动作
↓
页面再展示对应图片作为可视化证据
```

也就是说，图片不是 Agent 推理的来源，而是该步骤执行结果的展示证据。

## 文件对应关系

| 步骤 | Agent 先读取/依据 | 思考文本 | 对应图片 | 阶段说明 |
|---|---|---|---|---|
| 1 | `baseline_waiting_for_optimization.spice` | `1.txt` | `1.png` | 观察真实 DFCFC2 baseline 网表，识别 `.param`、`.subckt`、端口和器件结构。 |
| 2 | baseline 网表与 action space 配置 | `2.txt` | `2.png` | 准备调用 GRPO，将 MOS 尺寸、电容、偏置电流整理成 sizing 搜索空间。 |
| 3 | GRPO 搜索结果与 candidate pool | `3.txt` | `3.png` | 搜索完成后筛选综合表现最好的 sizing candidate。 |
| 4 | 优化后的 sizing candidate | `4.txt` | `4.png` | 将 candidate 送入 layout flow，开始 floorplan。 |
| 5 | floorplan 输出 | `5.txt` | `5.png` | 进入 placement，确定器件具体位置、朝向和相对关系。 |
| 6 | placement 输出 | `6.txt` | `6.png` | 进入 routing，把连接关系落到金属层、接触孔和过孔结构中。 |
| 7 | Magic DRC 报告 | `7.txt` | `7.png` | Magic 发现 DRC violation，Agent 停止后续流程并读取错误反馈。 |
| 8 | 修正后的 layout、DRC/LVS/PEX 输出 | `8.txt` | `8.png` | 重新 layout/routing 后 DRC 和 LVS 通过，PEX 后仿发现性能下降。 |
| 9 | 前仿、PEX 后仿、DRC/LVS 结果对比 | `9.txt` | `9.png` | Agent 判断退化主要来自后端 layout/routing 寄生，而不是前端 sizing 参数。 |
| 10 | 重新优化后的 layout 与验证报告 | `10.txt` | `10.png` | 在不破坏 DRC/LVS 的前提下重新优化 layout/routing，并生成新的 PEX 网表。 |
| 11 | 新 PEX 网表与 ngspice 后仿结果 | `11.txt` | `11.png` | 后仿性能恢复并达到目标，Agent 请求人工复核后输出最终 GDSII 和指标图。 |

## 真实 baseline 网表

| 文件 | 来源 | 用途 |
|---|---|---|
| `baseline_waiting_for_optimization.spice` | `data/dfcfc2/circuit/Leung_DFCFC2_Pin_3.spice` | 真实的 DFCFC2 优化前 SPICE 网表，用来展示 Agent 接收到的待优化电路输入。 |

## 11 步推荐叙事

这组素材建议按照以下主线展示：

1. Agent 打开真实 baseline 网表，确认电路端口、参数和器件结构。
2. Agent 准备调用 GRPO，把可调参数整理成 action space，并定义 reward。
3. GRPO 搜索完成后，Agent 从候选池中找到最适合进入版图流程的 sizing candidate。
4. Agent 将 candidate 送入版图流程，先生成 floorplan。
5. Agent 根据 floorplan 执行 placement。
6. Agent 继续 routing，让电路连接关系落到 GDSII 几何结构中。
7. Agent 调用 Magic 做 DRC，发现 DRC violation，并把失败结果作为反馈。
8. Agent 修正 layout/routing，重新通过 Magic DRC 和 Netgen LVS，再用 Magic PEX 和 ngspice 发现后仿性能下降。
9. Agent 对比前仿、后仿、DRC、LVS 和 PEX 结果，判断问题来自后端寄生，而不是前端 sizing。
10. Agent 保留当前 candidate，重新优化 layout/routing，并再次完成 DRC、LVS 和 PEX。
11. Agent 使用新的 PEX 网表做 ngspice 后仿，确认性能恢复并达到客户目标，请求人类复核后输出最终 GDSII。

一句话总结：

> 文本是 Agent 的思考过程，图片是 Agent 思考后的证据展示。

## 推荐页面 caption

| 文件 | 推荐中文 caption | 推荐英文 caption |
|---|---|---|
| `1.png` | 读取设计目标 | Read design objectives |
| `2.png` | 分析原始网表 | Inspect baseline netlist |
| `3.png` | 执行 GRPO 参数搜索 | Run GRPO sizing search |
| `4.png` | 选择优化候选解 | Select optimized candidate |
| `5.png` | 生成初始版图规划 | Generate initial floorplan |
| `6.png` | 完成放置与布线 | Place and route layout |
| `7.png` | 执行 DRC / LVS 检查 | Run DRC and LVS checks |
| `8.png` | 提取寄生并后仿 | Extract parasitics and simulate |
| `9.png` | 根据反馈重新布局 | Revise layout from feedback |
| `10.png` | 重新验证优化版图 | Re-verify optimized layout |
| `11.png` | 输出最终 GDSII | Export final GDSII |

## 涉及的工具链

| 工具 | 作用 |
|---|---|
| GRPO / AnalogGym | 搜索 transistor sizing 参数。 |
| ngspice | 执行前仿真、后仿真和性能评估。 |
| MAGICAL | 生成模拟版图结构。 |
| Magic | 执行 DRC、GDS 处理和寄生提取。 |
| Netgen | 执行 LVS 检查。 |
| KLayout | 查看和展示 GDSII 版图。 |

## 使用注意

- `1.png` 到 `11.png` 应保持顺序，不建议随意调换。
- `1.txt` 到 `11.txt` 是 Agent 第一人称思考文本，可用于页面旁白、演示讲稿或答辩备注。
- 如果替换某张图片，需要同步检查对应 `.txt` 是否仍然成立。
- 如果某张图来自示意图而不是真实工具输出，页面文案中不要写成 “真实测量结果”。
- 如果性能柱状图使用手动调整后的数值，应称为“展示用趋势图”；如果要声明为真实性能，应使用 ngspice 输出数据。
