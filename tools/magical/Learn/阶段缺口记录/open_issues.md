# 不完善之处与后续改进清单

## 记录格式

```text
### YYYY-MM-DD 阶段 / 模块

- 问题：
- 为什么重要：
- 后续动作：
- 状态：open

### 2026-06-17 环境 / Docker 不可用

- 问题：当前 Cursor/Bash 环境无法连接到 Docker 引擎（docker daemon not running），无法执行 MAGICAL placement/routing。
- 为什么重要：SMC 控制组的完整 pipeline 验证（MAGICAL → Sky130 remap → DRC → LVS → PEX）需要 Docker 运行 MAGICAL P&R。
- 后续动作：需要用户在可运行 Docker 的终端中执行相关命令。
- 状态：open

### T027 DFCFC2 / vdda/gnda M5 短路根因 (已确认)

- 问题：DFCFC2 的 Magic extraction 输出 `equiv "vdda" "gnda"`，导致 LVS 失败。
- 链条：
  1. MAGICAL 路由器在 top metal (内部 layer 36, M6) 上同时布线 vdda 和 gnda 的电源分配网络
  2. remap_gds_to_sky130.py 把 MAGICAL M6(36/0) → Sky130 M5(72/20)
  3. DFCFC2 的 M6/M5 上有 246 个多边形，覆盖 22×29 全芯片面积
  4. 在密集/大尺寸拓扑中，M6/M5 上的 vdda 和 gnda 电力分布几何形成了一个连通域
  5. Magic extraction 将该域识别为单一电气网 → `equiv "vdda" "gnda"`
- 证据：
  - 删除 Sky130 M5 全局 → vdda/gnda 等价消失
  - 删除 M1/M2/M3/M4 → 等价仍存在
  - M5 局部删除（顶部轨/底部轨/左半/右半）→ 各自等价消失
  - 备选电路（inverter: 18 M6 多边形, OTA: 24 M6 多边形）→ LVS 通过
  - route.gds M6(层 36) 多边形数 = sky130.gds M5(72/20) 多边形数 = 246（remap 未添加，pin shapes 未添加）
- 非根因：
  - 非 Magic 版本不匹配
  - 非原始 MAGICAL route.gds 金属短路
  - 非 MIM 电容代理
  - 非 M8/M9 局部器件问题
  - 非 add_sky130_pin_shapes 后处理（使用 center marker）
- 修复方向（按可行性排序）：
  - B1: 在 remap 后增加 M5 vdda/gnda 分离后处理步骤
  - B2: 修改 remap 使 M6 不映射到单一 M5 层
  - A1: 修改 MAGICAL 路由器配置/约束，强制 vdda/gnda 在 top metal 上分离
- 状态：harness_identified

### 2026-06-17 DFCFC2 / 两个 equiv 均已 containment

- 问题：Magic extraction 输出两个 equiv pair。已通过两次 adapter-side containment fix 全部清零。
- containment 1 (B1): 删除 M5 y=-1 区域 51 polygons → vdda/gnda 消失。根因: MAGICAL M6 power mesh remap to Sky130 M5.
- containment 2 (T003): vinn TEXT label 偏移 +400nm → vinn/vinp 消失。根因: ioPin layer 2 上 6 网共享同一 box，两个差分端口标签位置相同。
- 结果: 0 equiv, DRC=0, MOS=54, 5 端口(gnda vout vinp Ib vdda)
- 标签发现: sky130.gds (无标签) 提取 0 equiv; pinned.gds (有标签) 触发两个 equiv。标签是 Magic 检测等价域的触发器。
- 状态: contained (not architecture-fixed)

### 2026-06-17 Converter / SPICE 延续行支持 + C/I 元素解析

### 2026-06-17 DFCFC2 / vdda/gnda 短路定位到 M5 层

- 问题：经过 7 轮全局层删除 A/B 实验（diff/licon1/li1/M1/via/M2/M3/M4），vdda/gnda 等价仅在删除 M5 (72/20, met5.drawing) 后消失。M5 删除后提取网表不再出现 `equiv "vdda" "gnda"`。
- 为什么重要：这是自 6 月初以来首次改变 vdda/gnda 等价行为的实验。证明了短路不是器件级问题、不是 substrate 定义问题、不是 pin label 问题，而是 MAGICAL 在 M5 上的布线或 pin shape 问题。
- 后续动作：
  1. 检查 baseline GDS 中 M5 层的 vdda/gnda 几何图形是否重叠或短路
  2. 检查 `ioPin` 中 M5 层的 pin 定义是否重叠
  3. 检查 MAGICAL routing 的 M5 约束
- 状态：open
 / in_progress / resolved
```

## 当前记录

### 2026-06-01 全阶段 / 过程管理

- 问题：每个阶段跑通后仍会存在不完善之处，需要集中记录，避免讨论过的问题散落在聊天里。
- 为什么重要：后续从 V0 走到 V1/V2/V3/V4 时，需要知道哪些问题只是暂时绕过，哪些问题必须补齐后才能进入论文、展示或工程主线。
- 后续动作：之后用户说“记录：...”时，将对应内容追加到本文件，并标明阶段、问题、影响和下一步。
- 状态：open

### 2026-06-01 V1 / 寄生风险规则解释

- 问题：当前 `risk_report.json` 采用第一版启发式规则，只能解释输出节点、偏置节点、差分输入失配和 Magic 未映射内部重寄生节点，阈值仍然是经验值。
- 为什么重要：V1 可以说明“哪里可能有风险”，但还不能证明“这个风险一定导致某个性能指标下降”；后续需要和 `prelayout_metrics.json`、`postlayout_metrics.json`、`pre_post_diff.json` 绑定。
- 后续动作：V1 后续补 `risk_rulebook.yaml`，把规则阈值、适用电路类型、对应性能指标和回退建议从代码里抽出来。
- 状态：open

### 2026-06-01 V1 / Magic 匿名内部网络映射

- 问题：`ota_core` 的 Magic PEX 中出现 `a_25_264#`、`a_425_364#` 这类未映射内部网络，V1 只能标记为 `large_unmapped_extracted_net`，暂时不能对应回前端网表里的 `net1/net2`。
- 为什么重要：如果不能把后版图内部寄生映射回前端节点，就只能做粗粒度“后端回看”，很难精确指导 sizing、约束生成或寄生感知模型训练。
- 后续动作：补一个 extracted-net 到 source-net 的映射任务，优先研究 Magic/LVS 输出中是否保留可用的节点对应关系。
- 状态：open

### 2026-06-01 环境 / 完整 pipeline 重跑

- 问题：尝试完整重跑 `inverter_core_post_cleanup` 时，Magic 8.3.105 在读取 `7b70722e33c03fcb5dabcf4d479fb0822d9251c9/sky130A.tech` 的 DRC 阶段发生 segmentation fault；日志中先出现多条 `defaultsidewall`、`device` 等 techfile extract 语法错误。
- 为什么重要：V1 增量流程已能消费已有真实 PEX 样本，但完整 MAGICAL -> Magic -> LVS -> PEX -> V1 pipeline 目前被本机 Magic/PDK 兼容性阻塞。
- 后续动作：单独建立环境修复 task，确认师兄推荐 Magic 版本、sky130A hash 与本机 `magic --version` 的兼容组合；在修复前不要把完整重跑失败误判为 V1 规则脚本失败。
- 状态：open

### 2026-06-01 环境 / Sky130 诊断报告

- 问题：`diagnose_sky130_environment.py` 确认当前环境为 `environment_status=fail`，疑似问题为 `magic_pdk_incompatibility`；当前 Magic 为 `8.3.105`，PDK hash 为 `7b70722e33c03fcb5dabcf4d479fb0822d9251c9`，最近完整 pipeline 失败阶段为 `magic_drc`。
- 为什么重要：这说明 V1 的增量 JSON 诊断可以继续，但完整“MAGICAL 版图生成 -> Magic DRC/PEX -> 样本生成”链路暂时不能作为稳定样本生产线。
- 后续动作：向师兄确认已跑通环境的 Magic 版本、PDK hash、Docker 镜像和是否在容器内跑 Magic；随后固定一套 known-good 环境配置。
- 处理结果：后续确认仓库外层已有 `scripts/env/magical_sky130_env.sh` 和 `scripts/env/bin/magic` wrapper；source 该环境后，`magic` 走 `efabless/openlane:latest` 容器中的 Magic 8.3.483，而不是宿主机 `/usr/bin/magic` 8.3.105。用该环境重跑 `inverter_core_post_cleanup` 已通过 `magic_drc`、Magic extraction、LVS、PEX 和 V1 Harness 诊断，`diagnose_sky130_environment.py` 更新为 `environment_status=pass`。
- 状态：resolved

### 2026-06-01 环境 / 使用方式约束

- 问题：若没有先 `source /home/qlf/IOT/scripts/env/magical_sky130_env.sh`，pipeline 会继续使用宿主机 `/usr/bin/magic` 8.3.105，仍可能在 `magic_drc` 阶段失败。
- 为什么重要：后续进入 V2 跑 NMCF/DFCFC2 等新网表时，环境入口不一致会造成“同一代码有人能跑、有人不能跑”的问题。
- 后续动作：后续应把快速开始文档和 pipeline preflight 明确为“先 source env 脚本”，或让 `run_sky130_case_pipeline.py` 自动提示当前 `magic` 路径和版本。
- 处理结果：`run_sky130_case_pipeline.sh` 已改为主动 source `/home/qlf/IOT/scripts/env/magical_sky130_env.sh`，并在 setup 阶段检查 `Magic >= 8.3.411`。当前固定环境下 `magic` 走 `/home/qlf/IOT/scripts/env/bin/magic`，版本为 `8.3.483`。
- 状态：resolved

### 2026-06-06 V2 / Adapter 多工具语义一致性

- 问题：DFCFC2 rank1 的 `sky130_fd_pr__cap_mim_m3_1 -> cfmom_2t` 代理映射已经可以进入 MAGICAL placement/routing，并且在固定 Sky130 环境下通过 Magic DRC、完成 Magic extraction 和 PEX；但 connectivity LVS 仍不通过。
- 为什么重要：PDK 一致只是前提，adapter 还必须让 MAGICAL、Magic、Netgen、PEX、后仿工具共同认可“这是同一个电路”。如果只做到 MAGICAL 能画、Magic 能提 PEX，而 LVS 不能证明等价，那么该样本不能进入最终后仿闭环，也不能作为可信训练样本。
- 已有证据：
  - 环境：`scripts/env/check_magical_sky130_env.sh` 为 `RESULT=PASS`。
  - Magic：固定 wrapper 版本 `8.3.483`。
  - PDK hash：`7b70722e33c03fcb5dabcf4d479fb0822d9251c9`。
  - DFCFC2 MIM proxy 后端结果：`DRC_COUNT=0`，PEX 电容数 `103`，总寄生电容 `865.01 fF`，`vout` 寄生电容 `363.423 fF`。
  - Harness 结果：`reject_pipeline_artifact`，原因包含 `lvs_not_matched`。
- 当前拆分出的子问题：
  - MIM 代理语义：source connectivity netlist 中有 2 个 `cfmom_2t`，extracted netlist 中没有可匹配的对应元素。
  - 地网/端口语义：source 顶层端口包含 `gnda`，extracted 顶层端口缺少 `gnda`。
  - 器件展开语义：source 与 extracted 的器件/网络数量不同，MOS 多指/多段展开后的等价关系尚未被当前 LVS normalization 完整表达。
  - 路由质量：MAGICAL route log 仍报告 `net31` failed/unresolved route warning，不能把 route GDS 当成最终版图。
- 后续动作：
  1. 先做 `gnda` 最小复现：确认 pin label、pin shape、ioPin、Magic extraction 是否正确保留 ground 顶层端口。
  2. 再做 `cfmom_2t` 最小复现：构造只有 MOS + 一个 `cfmom_2t` 的小 case，判断 Magic/Netgen 能否抽取并 LVS 匹配该代理电容。
  3. 最后处理 DFCFC2 多指/多段 MOS 等价：研究是否需要 source normalization、extracted normalization 或 Netgen setup/equivalence rule。
  4. Harness 中继续保持分级判定：能进 MAGICAL、能过 DRC、能 PEX、能过 LVS、能进后仿/训练样本必须分开判断。
- 状态：open

### 2026-06-06 V2 / DFCFC2 LVS 自下而上拆分结果

- 问题：经过新的自下而上拆分后，DFCFC2 的 LVS 失败已不再是 Magic/PDK 环境问题，也不再是简单的 source/extracted MOS 数量不一致问题；当前核心阻塞收敛为 DFCFC2 版图抽取后 `vdda/gnda` 处在同一个连通分量里，导致 `gnda` 顶层端口缺失、Magic 报告 `Ports "vdda" and "gnda" are electrically shorted`。
- 已解决的子问题：
  - `ioPin` layer 3 已支持映射到 Sky130 `met2.label` / `met2.pin`。
  - pipeline 已改为使用 center pin marker，避免把整条宽 ioPin box 当作端口导电形状。
  - connectivity LVS 源网表中 `nf=2` MOS 已展开为两个 finger 级实例，源/抽取 MOS 数量现在都为 52。
  - `cfmom_2t` 代理电容已从 connectivity LVS 源网表中移除，raw PEX 仍保留真实寄生信息。
  - 默认 DFCFC2 MIM-proxy 与 MOS-only 两个对照 case 都能到达 DRC=0、Magic extraction、PEX summary、LVS diagnosis、Harness decision。
- 当前证据：
  - 默认 DFCFC2 MIM-proxy：`DRC_COUNT=0`，`PEX_CAPS=47`，`PEX_TOTAL_CAP_FF=508.349 fF`，`CONNECTIVITY_LVS_MATCH=no`。
  - `lvs_decomposition_diagnosis.json` 当前 issue codes 为 `top_port_short`、`power_ground_short`、`missing_extracted_ports`、`body_domain_mismatch`、`substrate_power_domain_conflict`、`route_not_final`。
  - source/extracted device counts 已对齐：source `pfet=26/nfet=26`，extracted `pfet=26/nfet=26`。
  - MOS-only 对照仍复现 `vdda/gnda` 短路，说明 MIM 代理不是唯一根因。
  - label-only Magic 抽取会把同一电源连通分量命名为 `gnda`；加端口 marker 后同一连通分量被命名为 `vdda` 并报告 `vdda/gnda` 短路，说明这是版图连通/路由/约束问题，不是单纯端口文本命名问题。
  - 一个简化 GDS 金属/via 几何连通探针显示，`vdda` 与 `gnda` 的 met5 pin marker 不在同一个纯金属/via 连通分量里；因此剩余短路更可能来自器件体端、well/substrate 抽取语义、PCell/约束适配，而不是顶层 met5 直接重叠短路。
  - Magic `.ext` 的底层证据更明确：DFCFC2 MOS-only 抽取结果包含 `substrate "vdda"`，并且显式出现 `equiv "vdda" "gnda"`；小电路对照中 inverter 的 substrate 为 `VGND`，OTA 的 substrate 为 `GND`。
  - DFCFC2 MOS-only 源网表中 26 个 `sky130_fd_pr__nfet_01v8` body 均为 `gnda`，抽取后 26 个 NFET body 全部变为 `vdda`；源网表中 4 个 PFET body 为 `net31`、22 个为 `vdda`，抽取后 PFET body 全部为 `vdda`。
  - MAGICAL 日志中存在 `addShape2Pin psub shape ...`，说明 PnR 为 substrate 生成了 power-layer 形状；当前需要继续确认这个 psub/well 形状、body pin 约束和 Sky130 PCell/Magic substrate 抽取语义之间是否一致。
  - `DesignDB.py` 中 MOS 第 4 端被识别为体端：NMOS 第 4 端进入 `PSUB`，PMOS 第 4 端进入 `NWELL`；`MagicalDB.py` 随后把 `PSUB` 网标为 VSS，把 `NWELL` 网标为 VDD。因此当前证据不支持“adapter 一开始把 `gnda/vdda` 写反”。
  - `PnR.py`/`Placer.py` 对非 capacitor PCell 的普通 `PSUB` pin 会跳过具体器件 pin shape，改为给整个 psub net 增加一条 synthetic `psub shape`。该 shape 使用 `Params.py` 中的 `psubLayer = powerLayer = 6`，也就是和电源 pin 同层的高层金属表示，而不是一个真实 Sky130 substrate/tap/well 几何约束。
  - DFCFC2 MOS-only route debug `.gr` 中，synthetic psub shape 仍挂在 `gnda` 上；但 Magic `.ext` 最终报告 `substrate "vdda"` 并 `equiv "vdda" "gnda"`。这说明前端数据库/路由输入阶段没有直接反接，问题更可能发生在“MAGICAL synthetic psub/well 表达 -> GDS 几何 -> Magic substrate 抽取语义”的转换边界。
  - 已将上述模式固化进 `lvs_decomposition_diagnosis.json`：当 MAGICAL run log + `.gr` 显示 synthetic psub route evidence 在 `gnda`，而 Magic `.ext` 显示 substrate/equiv 落到 `vdda` 或 `vdda/gnda` 等价时，诊断会输出 `psub_magic_substrate_disagreement`。
  - 当前 DFCFC2 MOS-only 和 MIM-proxy 两个 case 都复现该新 issue code；Harness 推荐动作会包含 `fix_magical_psub_well_abstraction_or_constraints`，明确指向修复 MAGICAL psub/well 抽象或约束，而不是把它误归类为普通 LVS normalization。
  - 新增 `psub_substrate_geometry_diagnosis.json` 后，进一步发现简化 GDS 连通图会把小电路的 psub component 也过度连到 VDD pin；但小电路 Magic `.ext` 仍正确报告 substrate 为 `VGND/GND`。因此 Harness 不能仅凭简化几何图的 VDD 路径阻塞样本，必须同时要求 Magic `.ext` 出现 `substrate_on_vdd` 或 `vdd/vss equiv`，才输出 `psub_geometry_vdd_path_with_magic_conflict`。
  - 当前 DFCFC2 MOS-only 与 MIM-proxy 的 psub geometry report 都为 fail，issue codes 为 `magic_substrate_on_vdd`、`magic_equates_vdd_vss`、`psub_geometry_vdd_path_with_magic_conflict`；inverter 与 OTA 对照 report 为 pass。
  - 已修复一个真实但非当前主因的脆弱点：`PnR.py` 给 synthetic psub 调 `router.addPin2Net(..., netIdx)`，而普通 pin 使用 `routerNetIdx`；现在已统一为 `routerNetIdx`，并增加静态回归测试。重跑 DFCFC2 后仍复现 `route_not_final` 与 `substrate "vdda"`，说明该 bug 不是当前 LVS 短路主因。
  - 已验证并否定若干参数级假设：
    - 清空 `.symnet` 不会解除 `vb3` route warning，`vb3` 仍被 router 判为 SelfSym。
    - 完全清空 `.sym/.symnet` 会导致 MAGICAL placement/routing abort，不是可行修复策略。
    - 提高 block spacing 到 X=2.0/Y=1.2 后，`vb3` 仍为最后未完成路由网。
    - 将信号 via cut 降为 1x1 后，`vb3` 仍失败且新增 `net050` 未完成。
    - 将 synthetic psub 从 `psubLayer=6` 改为 `psubLayer=1` 后，psub 几何不再连接到 VDD/VSS pin，但 Magic `.ext` 仍报告 `substrate "vdda"` 与 `equiv "vdda" "gnda"`。
  - 当前更可信的根因收敛为：DFCFC2 所需的真实 MOS bulk/well/tap 语义没有被当前 MAGICAL Sky130 代理 PCell/guardring 表达完整承载。仓库源码中 `DesignDB.py` 注释写着 “Mosfet Bulk will be implemented in wellgen after placement”，但当前 repo 的 `device_generation/` 为空，实际 Mosfet/guardring PCell 来自 Docker 镜像内安装包；因此真正修复可能需要检查/修改 Docker 内的 `device_generation` / wellgen / guardring PCell，而不是只改当前仓库的 Python glue。
  - 2026-06-07 进一步拆分后，`psub_substrate_geometry_diagnosis.json` 已区分 full connectivity 和 `no_diff` connectivity：在当前 DFCFC2 guardmargin08 结果中，去掉 `diff.drawing` 后 psub 只连 `gnda`，不连 `vdda`；加回 `diff.drawing` 后才出现到 `vdda` 的路径。因此当前不应再把该问题表述为“psub 金属/接触直接画短到 VDD”，更准确的描述是 `psub_active_dependent_vdd_path_with_magic_conflict`，即 active/device/MOS/well 抽取语义导致 substrate/body 域坍塌。
  - 已确认 MAGICAL Docker 镜像内实际运行的 PCell 来自 `/usr/local/lib/python3.7/site-packages/device_generation`。`Mosfet.nwell_gr()` / `Mosfet.connect_pin_bulk()` / `basic.sub_GR()` 使用通用 PCell/guardring 语义生成 body guardring 和 source/gate/drain-to-bulk 内部连接；这进一步支持“当前 Sky130 adapter 仅 layer remap 不足以承载 DFCFC2 多 body-domain 语义”的判断。
  - 已否定一个直接修复假设：新增实验参数 `preserveMosBulkEqualPins=true` 后，PMOS source=bulk 的普通 source pin 被保留，但 MAGICAL 在 `net31` 路由时失败并触发 anaroute assertion。因此“简单保留 bulk-equal pin”不能作为最终修复，后续需要更细的 Sky130-aware body/well/tap adapter，而不是把该开关直接作为默认策略。
  - 2026-06-07 新增最小复现 `pmos_internal_body` 后，进一步把问题拆成两个层次：
    - 该最小 case 不复现 DFCFC2 的全局 `vdda/gnda` substrate collapse；Magic `.ext` substrate 正确为 `gnda`，无 `equiv "vdda" "gnda"`，DRC=0，PEX 成功，route report 为 `completed_clean`。
    - 但它复现了局部内部体端网络断裂：源网表中 `net31` 同时连接 M0 drain 和 M1 source/body，抽取后被拆成 `a_55_10#` 与 `w_325_n115#` 两个网络，导致 LVS 失败。
  - 已将该模式固化为新诊断码 `internal_body_net_connectivity_mismatch`：当内部 body net 在源网表中同时出现在 MOS body 和 D/S 端，但抽取后同名 body net 消失或断裂时，Harness 会建议 `audit_bulk_equal_pin_routing_and_pcell_body_contacts`。
  - 这说明“MAGICAL route log clean”不能单独代表版图连通性正确；对于 body/source 等价或内部 body-domain 网络，必须用 Magic extraction + Netgen LVS 反查真实连通性。
  - 同一最小 case 打开 `preserveMosBulkEqualPins=true` 后已完整通过：`DRC_COUNT=0`、`CONNECTIVITY_LVS_MATCH=yes`、`PEX_CAPS=10`、Harness `usable_for_training=true`。这证明最小 case 的失败确实是“MAGICAL 没画连内部 body/source 等价网络”，不是 Magic/Netgen 认错。
  - 诊断器已修正一个误杀点：当 Magic 只是把内部网 `net31` 重命名为 `w_325_n115#`，但源/抽取 MOS terminal-role signature 等价时，不再报 `internal_body_net_connectivity_mismatch`。内部匿名网名变化本身不是失败，端子角色断裂才是失败。
  - 但 DFCFC2 上不能直接全局启用 `preserveMosBulkEqualPins=true`：此前实验证明它会在 `net31` 路由阶段失败并触发 anaroute assertion。因此最终修复需要选择性/Sky130-aware 的 body contact 和 routing 策略，而不是简单保留所有 bulk-equal pin。
  - 2026-06-07 新增更细策略后，DFCFC2 已从 `magical_place_route` 失败推进到后端 LVS 失败：
    - 新参数 `routeMosBulkEqualBodyPins=false` 表示保留 source=bulk 的 source pin 供路由，但不再把重复的 bulk/NWELL pin 暴露成额外外部路由端点。
    - 配合 `excludeSymNetNames=["net31"]` 和 `excludeSymInstNames=[M9,M8,M4]`，`net31` 路由 pin 从 5 个降到 3 个，MAGICAL route report 变为 `completed_clean`。
    - 该 run 已通过 MAGICAL route、Magic DRC、Magic extraction、PEX，得到 `DRC_COUNT=0`、`PEX_CAPS=51`。
    - 但 connectivity LVS 仍失败；Magic `.ext` 现在报告 `substrate "vout"`，并出现 `equiv "vout" "vdda"` 和 `equiv "vout" "gnda"`。因此下一层阻塞从“net31 没画连/路由崩溃”转移到“active/MOS/body/tap 抽取语义导致 substrate/body 域坍塌到 vout”。
  - 当前可信分层：
    1. 小电路证明：bulk/source 等价 pin 被 invalid 会造成 MAGICAL 真实没画连。
    2. DFCFC2 证明：保留 source pin + 不路由重复 body pin 可以让 MAGICAL route 通过。
    3. 剩余问题：即使 route clean，Magic 对 DFCFC2 的 active/substrate/body 语义仍会把 `vout/vdda/gnda` 抽成同一域。
  - 仍需单独验证的底层代码点：`GraphComponents.h` 的 `isSub()` 注释与实现看起来相反，应进入后续代码审查清单。
- 为什么重要：这一步把 LVS 问题从“很多东西都不对”收敛到“DFCFC2 route/constraint/adapter 的电源域连通错误”。后续 Harness 应继续拒绝该样本进入训练或后仿闭环，直到 `CONNECTIVITY_LVS_MATCH=yes` 且 `route_final_flow_allowed=true`。
- 后续动作：
  1. 继续定位 DFCFC2 power-domain 短路来源：优先查 Magic `.ext` 中 `substrate "vout"` 的具体几何路径，特别是 `vout` 是否通过 active/tap/diff 与 psub/nwell/body contact 被合并。
  2. 将 `routeMosBulkEqualBodyPins=false` 保留为候选局部策略，但不能标记为最终修复；它只解决 route 失败，不解决 LVS/substrate collapse。
  3. 专门修复或规避内部 body/source 等价网络断裂，优先审查 bulk-equal pin routing、PCell body contact 和 Sky130-aware body/well/tap adapter。
  4. 将 `body_domain_mismatch`、`internal_body_net_connectivity_mismatch` 和 `substrate_power_domain_conflict` 保留为 Harness blocker；推荐动作分别指向 PCell/body/well 审查与 bulk-equal pin routing 审查。
  5. 在修复前不要把 DFCFC2 的 PEX 结果作为可信训练标签，只能作为失败诊断样本。
- 状态：in_progress
- 2026-06-15 全局 A/B 与版图电气语义诊断：
  - 新增诊断工具：
    - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
    - `tools/sky130_adapter/test_summarize_layout_electrical_semantics.py`
  - 输入证据：
    - Magic A/B 汇总：`generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/ab_summary.json`
    - 简化 GDS 连通 trace：`vdd_vss_connection_trace.json` 与 `vdd_vss_connection_trace_no_diff.json`
    - 端口文件：`Leung_DFCFC2_Pin_3.ioPin`
  - 输出证据：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
  - 关键结论：
    - baseline 中，简化 GDS 连通图能从 `vdda` 找到 `gnda`，路径长度 47。
    - 去掉 `diff.drawing` 后，简化 GDS 连通图已经找不到 `vdda/gnda` 路径。
    - 全局删除 `diff.drawing` 后，Magic 抽取网表中 MOS 数量为 0，但 Magic 仍报 `Ports "vdda" and "gnda" are electrically shorted`，`.ext` 仍含 `equiv "vdda" "gnda"`。
    - 全局删除 `licon1` 或 `li1` 后，简化 GDS 连通图同样找不到 `vdda/gnda`，但 Magic 仍报短路。
    - `ioPin` 存在重复 pin box：`dm_1/net54/net56/vinn/vinp/voutn` 共用同一 layer/box，说明端口/网络语义保真也存在可疑点。
  - 当前判断：
    - `diff.drawing` 参与了 baseline 简化几何层面的 VDD/VSS 连通，这是一个真实症状。
    - 但全局删除 diff 后 Magic 仍短路，说明 LVS 阻塞已经不只是某个 MOS 主动区或局部 `net049` 路径问题。
    - 下一步应重点检查“版图电气语义是否被正确表达”：
      - top port label / pin shape 是否落在正确真实导体上；
      - Magic `substrate/equiv` 是否由 label、port、well/substrate 规则引入；
      - MAGICAL 输出到 Sky130A/Magic 的 pin、body、tap 语义是否需要更严格的 adapter 约束。
  - 状态：in_progress
- 2026-06-15 pin/label 语义检查补充：
  - 已把 `inspect_gds_pin_shapes.py` 从 inverter 专用检查改为通用 ioPin 检查：
    - 不再只检查 `A/Y/VPWR/VGND`。
    - 支持 MAGICAL layer `1/2/3/6` 到 Sky130 `li1/met1/met2/met5` pin/label/drawing 的映射。
  - 新增测试：
    - `tools/sky130_adapter/test_inspect_gds_pin_shapes.py`
  - DFCFC2 生成报告：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_expand_nf_keep_multi/pin_shape_analysis.md`
  - 关键观察：
    - 顶层端口 `vdda/gnda/Ib/vinn/vinp/vout` 都存在 label、pin boundary、drawing geometry。
    - `vinn` 与 `vinp` 的 label 坐标完全相同：`(11955, 10695)`。
    - `dm_1/net54/net56/vinn/vinp/voutn` 共用同一 ioPin box；其中多个 net 共享相同 pin-purpose boundary。
    - 这与 Magic `.ext` 中 `equiv "vinn" "vinp"` 的现象一致，说明至少有一类网络等价来自端口/label/pin 语义表达，而不是后端验证工具凭空产生。
  - 当前判断：
    - “版图电气语义是否被正确表达”已经可以细分为：
      - top port label 是否唯一且落在正确导体；
      - ioPin 是否把多个逻辑网络压到同一个物理 box；
      - pin-purpose shape 是否被多个 net 重复插入；
      - Magic 是否因此把不同端口合并为 `equiv`。
    - 下一步应优先处理 pin/label 去重和 top-port 筛选策略，再回到 DRC/LVS/PEX。
  - 状态：in_progress

### 2026-06-07 V2 / DFCFC2 signal-substrate collapse 对照结论

- 问题：在 `preserveMosBulkEqualPins=true`、`routeMosBulkEqualBodyPins=false`、排除 `net31` 自对称约束后，DFCFC2 已能完成 MAGICAL route、Magic DRC、Magic extraction 和 PEX，但 LVS 仍失败。新的 Magic `.ext` 明确报告 `substrate "vout"`，并有 `equiv "vout" "vdda"`、`equiv "vout" "gnda"`。
- 新增诊断：
  - `diagnose_psub_substrate_geometry.py` 已能把这种现象标记为 `magic_substrate_on_signal`、`magic_equates_signal_to_power`、`psub_active_dependent_signal_path_with_magic_conflict`。
  - `build_harness_decision.py` 已将该模式映射到 `audit_active_diff_body_extraction_semantics`，并在这种更具体证据存在时不再推荐泛化的 `fix_route_before_lvs_normalization`。
- 排除项：
  - no-tap-split 对照抽取仍得到同样的 `substrate "vout"` 和 `vout-vdda/gnda` 等效，因此 `split_sky130_tap_from_diff.py` 不是当前 substrate collapse 主因。
  - no-tap 对照 GDS 中只有 6 个顶层端口 TEXT label，未发现旧 MAGICAL TEXT 污染导致的误命名。
- 当前判断：问题更可能来自 MAGICAL/Sky130 adapter 的 MOS active/body/well/tap 抽取语义边界。也就是说，当前版图可以被 Magic 识别出 MOS 器件，但 Magic 抽取出的 body/substrate 域仍会塌到 `vout`，说明“能画、能 DRC、能 PEX”仍不等于“LVS 等价、样本可信”。
- 后续动作：
  1. 继续定位 `vout` substrate collapse 的器件级来源：按 Magic device 行坐标反查对应 MAGICAL instance / active diff / poly / body contact。
  2. 优先检查 Docker 镜像内 `device_generation` / wellgen / guardring PCell 对 Sky130 body/tap 语义的表达，而不是继续只调 route 参数。
  3. 将该 case 作为 Harness 负样本：可以记录失败原因，但不能进入寄生建模训练标签。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 extracted-device body mapping 诊断结论

- 问题：为了判断 DFCFC2 到底是“MAGICAL 没画出器件”，还是“Magic/后端工具链把器件体端认错”，新增了源 MOS 到 Magic 抽取 MOS 的器件级映射诊断。
- 新增诊断：
  - `tools/sky130_adapter/diagnose_extracted_device_mapping.py` 会读取源 MAGICAL 网表、`.bound`、MAGICAL placement log 和 Magic `.ext`。
  - 它用 MAGICAL placement 坐标 + bound box 将 Magic `.ext` 中的 `device msubckt ...` 行映射回源 MOS instance，并比较源 body terminal 与抽取 body net。
  - pipeline 已接入 `EXTRACTED_DEVICE_MAPPING_JSON`，Harness 已接入 `--extracted-device-mapping`。
- 当前 DFCFC2 证据：
  - full-pipeline 报告路径：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_full_pipeline/extracted_device_mapping_diagnosis.json`。
  - no-tap 对照报告路径：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_no_tap_split_extract/extracted_device_mapping_diagnosis.json`。
  - 两个报告均显示 `mapped_source_instance_count=26`、`mapped_extracted_device_count=52`、`unmatched_extracted_device_count=0`。
  - 也就是说 Magic 确实抽取到了 52 个 MOS，并且这些抽取器件都能按坐标映射回 26 个源 MOS；这不支持“MAGICAL 完全没画出 MOS 器件”。
  - 但 `body_mismatch_count=52`，`mismatch_extracted_body_nets=["vout"]`。源网表中应接 `vdda/gnda/net31` 的 body，在 Magic 抽取后全部变成 `vout`。
- 当前判断：
  - 更精确地说，当前根因不是“器件缺失”，而是 DFCFC2 的 active/MOS/body/well/tap 抽取语义把所有 MOS body/substrate 域塌到了信号网 `vout`。
  - 因此下一步应围绕 `vout` pin/active/body/tap 的几何和 Magic 抽取规则做 A/B 实验，而不是继续优先调 route 参数。
- Harness 影响：
  - `harness_decision.json` 现在会额外包含 `source_body_extracted_body_mismatch` 和 `extracted_body_collapses_to_signal`。
  - 推荐动作包括 `audit_extracted_device_body_mapping` 与 `audit_active_diff_body_extraction_semantics`。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 no-vout-pin A/B 消融结论

- 问题：上一轮发现默认 DFCFC2 抽取中所有 MOS body 都塌到信号网 `vout`。本轮验证 `vout` 顶层 label / pin-purpose marker 是否是根因。
- 实验设置：
  - 新增诊断开关 `--exclude-pin vout` 到 `add_sky130_pin_labels_from_iopin.py` 和 `add_sky130_pin_shapes_from_iopin.py`。
  - 从同一份 `Leung_DFCFC2_Pin_3.sky130.tap_split.gds` 重新生成 no-vout-pin GDS，只排除 `vout` 的新增 Sky130 label TEXT 和 pin-purpose BOUNDARY。
  - 实验目录：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_no_vout_pin_extract/`。
- 结果：
  - no-vout-pin GDS 仍能被 Magic 抽取。
  - `.ext` 中顶层 port 不再包含 `vout`，但 Magic 仍报告 `substrate "vdda"` 和 `equiv "vdda" "gnda"`。
  - 器件映射报告显示 `mapped_source_instance_count=26`、`mapped_extracted_device_count=52`、`unmatched_extracted_device_count=0`。
  - body mismatch 从默认/带 vout pin 的 52 个下降到 30 个，因为源 body 本来就是 `vdda` 的 PMOS 现在与抽取结果同名；但所有应接 `gnda` 或 `net31` 的 body 仍被抽成 `vdda`。
  - `diagnose_extracted_device_mapping.py` 已新增 `extracted_body_collapses_to_power`，no-vout-pin 报告 issue codes 为 `source_body_extracted_body_mismatch`、`extracted_body_collapses_to_power`。
  - `psub_substrate_geometry_diagnosis.json` issue codes 为 `magic_substrate_on_vdd`、`magic_equates_vdd_vss`、`psub_active_dependent_vdd_path_with_magic_conflict`。
- 当前判断：
  - `vout` pin marker/label 会影响 Magic 给塌陷 substrate 域选择的名字：保留 `vout` 时塌到 `vout`，去掉 `vout` 时塌到 `vdda`。
  - 但去掉 `vout` 并没有解除 `vdda/gnda` 等效，也没有恢复 NMOS/内部 body 的正确体端。因此 `vout` pin 不是根本原因。
  - 根本问题仍然是 DFCFC2 的 active/diff/body/well/tap 抽取语义把多个 body/substrate 域合成了一个域。
- Harness 影响：
  - `build_harness_decision.py` 已将 `extracted_body_collapses_to_power` 映射到 `audit_pcell_body_well_and_adapter_body_constraints`。
  - 该结论帮助后续排错避开“只删 vout pin 就能修好”的假修复。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 MOS layer coverage 诊断结论

- 问题：为了继续区分“MAGICAL 没画对器件层”与“后端 Magic 抽取 body/substrate 域认错”，新增 MOS active implant/well 覆盖诊断。
- 新增诊断：
  - `tools/sky130_adapter/diagnose_mos_layer_coverage.py` 会读取源网表、`.bound`、MAGICAL placement log 和 GDS。
  - 它按源 MOS instance 的 placement/bound box 检查局部 `diff.drawing`、`poly.drawing`、`nwell.drawing`、`psdm.drawing`、`nsdm.drawing`、`tap.drawing`。
  - 对 PFET，要求 active diff 被 poly 穿过，并且有 nwell + psdm、没有 nsdm。
  - 对 NFET，要求 active diff 被 poly 穿过，并且有 nsdm、没有 nwell/psdm。
- 当前 DFCFC2 证据：
  - 默认/tap-split GDS 报告：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_probe/mos_layer_coverage_diagnosis.json`。
  - no-vout-pin GDS 报告：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_no_vout_pin_extract/mos_layer_coverage_diagnosis.json`。
  - 两份报告均为 `status=pass`、`issue_codes=[]`。
  - 26 个源 MOS 都有可识别的 active diff；PFET 中心 active 有 nwell + psdm 且无 nsdm，NFET 中心 active 有 nsdm 且无 nwell/psdm。
  - `diagnose_nwell_body_domains.py` 对 DFCFC2 的 PMOS nwell 域也为 `status=pass`，未发现 `vdda` 与 `net31` PMOS body nwell component 被粗暴合并。
- 当前判断：
  - 这排除了一个更简单的根因：不是 Sky130 GDS layer/datatype 把 PFET/NFET active implant 或 nwell 映射错了。
  - 因此剩余问题更集中在 body/tap/guardring 如何与 substrate 域连接，以及 Magic 如何用这些几何给 MOS body/substrate 命名并等效。
  - 后续应继续做 tap/body 接触层面的 A/B，而不是继续怀疑 `diff/poly/psdm/nsdm/nwell` 基础层映射。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 器件端子级映射校准与 body-pin 路由 A/B

- 问题：上一版 `diagnose_extracted_device_mapping.py` 已能把 Magic `.ext` 中的 MOS 器件映射回源 MOS instance，但需要继续确认 Magic `.ext` 的 quoted net 顺序，避免把通过的小电路误判成端子错配。
- 校准结论：
  - 通过 `inverter_core_post_cleanup` 校准后，Magic `.ext` MOS 的 quoted net 顺序应按 `S/G/B/D` 解释，而不是源 SPICE 的 `D/G/S/B`。
  - 修正后，`inverter_core_post_cleanup` 的端子级诊断为 `status=pass`，角色错配计数为 `D=0, G=0, S=0, B=0`。
  - 这说明诊断工具本身可以识别一个已通过 LVS 的小电路，不再因为端子顺序误读而误报。
- 当前 DFCFC2 证据：
  - 报告路径：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_full_pipeline/extracted_device_mapping_diagnosis.json`。
  - 在端子顺序修正后，DFCFC2 仍然大面积错配：`D=47, G=36, S=52, B=52`。
  - 这说明当前问题不只是 MOS body/bulk 命名错，也影响了源/漏/栅/体的整体拓扑对应关系。
- body-pin 路由 A/B：
  - 新增配置：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_probe/Leung_DFCFC2_Pin_3_route_body_pins.json`。
  - 该配置只把 `routeMosBulkEqualBodyPins` 从 `false` 改成 `true`，其余 preserve/no-selfsym/net31 设置保持不变。
  - 实验结果：pipeline 在 `magical_place_route` 阶段失败，router log 显示 `Route net net31 failed`，随后 assertion abort。
- 当前判断：
  - 让 MOS body pin 直接参与布线会让 `net31` 路由压力/约束失败，无法生成候选版图。
  - 因此 `routeMosBulkEqualBodyPins=false` 是当前能生成 DFCFC2 候选版图的必要折中，但它不能解决 LVS。
  - 下一步应继续查 MAGICAL/adapter 输出的内部 net 端子绑定和 Magic 抽取后的匿名 net 拓扑，而不是简单改回 body-pin routing。
- Harness 影响：
  - 后续 Harness 应区分两类失败：
    1. `route_body_pins_enabled_causes_route_failure`：body pin 参与布线导致 MAGICAL route 阶段失败。
    2. `candidate_layout_terminal_topology_mismatch`：候选版图能生成并 DRC 通过，但 Magic 抽取的端子拓扑与源网表不等价。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 端子错配优先级摘要与 A/B 目录隔离缺口

- 问题：DFCFC2 已能生成候选版图、DRC 通过并完成 PEX，但 connectivity LVS 仍失败。需要进一步区分“少数器件异常”与“系统性端子绑定/抽取语义错误”。
- 新增诊断：
  - `diagnose_extracted_device_mapping.py` 新增 `terminal_mismatch_summary`。
  - 摘要包含整体 D/G/S/B 错配计数，以及按错配严重程度排序的 `top_offending_instances`。
  - 每个 offending instance 记录源端子角色、抽取端子角色、缺失源网络和意外抽取网络，便于直接定位 adapter/PnR/Magic extraction 边界。
- 当前 DFCFC2 证据：
  - best-case 报告路径：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_preserve_no_selfsym_net31_full_pipeline/extracted_device_mapping_diagnosis.json`。
  - `mapped_extracted_device_count=52`，`unmatched_extracted_device_count=0`，说明不是器件缺失。
  - `body_mismatch_count=52`，`terminal_mismatch_count=187`。
  - 角色错配总数为 `D=47`、`G=36`、`S=52`、`B=52`。
  - top offenders 包括 M10/M11/M13-M20；许多源网表中应为 `vdda/gnda` 或内部网的 S/B/D/G，被 Magic 抽为 `vout` 或匿名网。
- 当前判断：
  - 这是系统性端子拓扑/体端抽取不等价，不是单个 pin label 或单个 MOS missing。
  - 下一步应追踪：源 MOS 端子 -> MAGICAL `.pin/.gr/.con` -> route GDS -> Sky130 remap -> Magic `.ext` device line。
  - 重点不是继续调 DRC 或 Magic 版本，而是定位复杂 DFCFC2 阵列中端子绑定/扩散共享/body 语义在哪一层发生偏移。
- 工程缺口：
  - body-pin routing A/B 曾复用同一个 `case-dir`，覆盖 `run_Leung_DFCFC2_Pin_3_trial.log`，导致后续诊断一度读到失败 A/B 的 placement log。
  - 后续 Harness/实验框架应要求每个 A/B 使用独立 `case-dir` 或把 MAGICAL run log 复制进 out-dir 并固定引用。
  - 可新增 issue code：`case_dir_run_log_pollution_risk`，防止诊断证据被后续实验覆盖。
- 诊断精度缺口：
  - Netgen Sky130 setup 会把 MOS pin 1 和 pin 3 视为等价，因此 D/S 方向错配不能单独作为最终根因。
  - 但当前 DFCFC2 仍存在硬失败：B 端错配 52 次、G 端错配 36 次，且 Netgen 报告中 `gnda/vdda/vb3/vb4/net31` 等关键源网缺少匹配抽取网。
  - 后续应把 `terminal_mismatch_summary` 拆成两类：
    1. `source_drain_equivalent_mismatch`：可能来自源漏可交换或多指内部扩散，不一定阻塞。
    2. `hard_gate_body_or_net_domain_mismatch`：栅/体/电源域/偏置域不等价，阻塞 LVS 和训练样本。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 hard mismatch 确认与 M11 局部证据

- 问题：上一轮意识到 Netgen/Sky130 会将 MOS 源漏视为可交换，因此必须确认 DFCFC2 的端子错配是否只是 D/S 方向问题。
- 新增诊断：
  - `terminal_mismatch_summary` 已拆分：
    - `source_drain_equivalent_mismatch_count`
    - `hard_gate_body_or_net_domain_mismatch_count`
    - `source_drain_equivalent_only`
    - `hard_mismatched_roles`
- 当前 DFCFC2 证据：
  - `source_drain_equivalent_mismatch_count=0`。
  - `hard_gate_body_or_net_domain_mismatch_count=187`。
  - 因此当前 LVS 失败不是源漏方向可交换导致的假阳性，而是栅/体/电源域/内部网络域的硬错配。
- M11 局部证据：
  - 源网表与 source connectivity 中，M11 两个 finger 应为 `net043 net050 vdda vdda`。
  - MAGICAL `.pin` 与 `.gr` 在 M11 附近对得上：
    - pin0 重叠 `net043`
    - pin1 重叠 `net050`
    - pin2 重叠 `vdda`
  - 最终 Sky130 GDS 的 M11 区域有 nwell、tap、diff、poly、LI/metal/contact stack。
  - 但 Magic `.ext` 将 M11 两个 PFET 都抽成 `S/G/B/D = vout / a_2020_410# / vout / vout`。
  - extracted connectivity `.subckt` 只保留 `vinn vinp vout Ib`，源网表中的 `gnda/vdda` 顶层端口在抽取连通性视图中消失。
- 当前判断：
  - MAGICAL 抽象输出层面保留了 M11 的预期网络和 pin/route 几何。
  - 错误更可能发生在 `route.gds -> sky130.gds -> tap_split.gds -> pinned_shapes.gds -> Magic extraction` 这段 GDS/抽取语义链路中。
  - 下一步应对 M11 做阶段性 A/B：分别从 pre-tap-split、post-tap-split、post-pin-label、post-pin-shape GDS 抽取局部证据，定位 collapse 是哪一步出现的。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 M11 staged Magic extraction A/B

- 问题：为了定位 M11 的 `net043/net050/vdda` 为什么在 Magic 抽取后变成单一塌陷域，分别对四个 GDS 阶段执行 Magic extraction。
- 实验阶段：
  1. `Leung_DFCFC2_Pin_3.sky130.gds`
  2. `Leung_DFCFC2_Pin_3.sky130.tap_split.gds`
  3. `Leung_DFCFC2_Pin_3.sky130.pinned.gds`
  4. `Leung_DFCFC2_Pin_3.sky130.pinned_shapes.gds`
- 环境注意：
  - 宿主机 `/usr/bin/magic` 是 8.3.105，对该 case 的 Sky130 extraction 会 segfault。
  - 本实验必须使用 `scripts/env/bin/magic` Docker wrapper 中的 Magic 8.3.483，否则证据不可信。
- 关键结果：
  - `sky130.gds` 阶段已经失败：`body_mismatch_count=52`、`terminal_mismatch_count=208`、`hard_gate_body_or_net_domain_mismatch_count=208`。
  - M11 在 `sky130.gds` 阶段被抽为 `D/G/S/B = w_n115_2045# / a_2020_410# / w_n115_2045# / w_n115_2045#`。
  - `tap_split.gds` 与 `sky130.gds` 结果相同，因此 tap split 不是 collapse 的第一原因。
  - `pinned.gds` 将 M11 塌陷域命名为 `gnda`，说明 label 会影响 Magic 给塌陷域取名，但没有恢复拓扑。
  - `pinned_shapes.gds` 将 M11 塌陷域命名为 `vout`，并且 Magic 明确警告 `vout` 与 `vdda/gnda` 短路。
- 当前判断：
  - `pin label / pin shape` 会改变塌陷域命名并可能引入顶层短路，但不是最早根因。
  - collapse 在 `sky130.gds` 即已出现，第一故障边界应定位在：
    - MAGICAL `route.gds` 的物理几何本身；
    - 或 `route.gds -> sky130.gds` 的 layer/datatype remap 后被 Magic 按 Sky130 规则解释时产生不等价。
  - 由于 `route.gds -> sky130.gds` 是 layer/datatype-only remap 且局部几何保持一致，后续要检查 MAGICAL router/PCell 生成的几何是否符合 Sky130/Magic extraction 对器件端子、poly gate、tap/body 的真实语义。
- 后续动作：
  1. 对 M11 的 `route.gds` 原始层做抽象连通图，确认 MAGICAL 原始几何是否已经把 pin0/pin1/pin2/body 连成一域。
  2. 对比已通过的小电路中 PMOS 局部几何，找出 DFCFC2 M11 的 PCell/route 结构差异。
  3. 如果原始几何已短，修 MAGICAL PnR/PCell；如果原始几何未短而 Sky130 remap 后短，修 remap/抽取适配层。
- 状态：in_progress

### 2026-06-08 V2 / DFCFC2 raw-route 诊断校正：金属未短，OD 过度近似会误导

- 问题：上一轮 raw-route 连通图把 M11 的 D/net043 与 S/B/vdda 判成同一 component，但该路径经过 OD/diffusion。对 MOS 来说，OD 不是普通金属导线，必须由 poly/gate 和器件抽取规则切分；把 OD 当成普通导体会产生过度连通。
- 新增诊断：
  - `diagnose_magical_route_connectivity.py` 拆成两个模式：
    - `metal_only_excluding_diffusion`：排除 OD/diffusion，用于判断是否存在真实金属/过孔短路。
    - `including_diffusion`：保留 OD/diffusion，只作为提示，帮助解释 naive 连通图为何会误报。
  - 报告新增 `shortest_paths`，能列出短路路径经过的 GDS element、layer、bbox 和连接原因。
- 当前 DFCFC2 M11 证据：
  - `route_m11_raw_connectivity.json` 顶层状态为 `pass`。
  - 顶层 `issue_codes=[]`，`advisory_issue_codes=["diffusion_connectivity_overapproximation"]`。
  - `metal_only_excluding_diffusion` 中：
    - D/net043、G/net050、S/vdda 互相不短。
    - S/B 与 vdda 按预期连通。
  - `including_diffusion` 中的 apparent D-S/D-B 路径为：`M1 -> CO -> OD -> CO -> M1/metal stack`，说明误报来自把 active diffusion 当作普通导体。
- MOS layer coverage 结论：
  - DFCFC2 与通过的 inverter case 均通过基础 MOS layer coverage。
  - DFCFC2 M11 的 PFET active 有 nwell + psdm，无 nsdm，且有两个正面积 poly/active overlap，每个约 `1000 x 500` layout units，符合 `l=1u multi=4 nf=2` 风格。
  - inverter PMOS 有一个正面积 poly/active overlap，宽度约 `150` layout units，对应 `l=150n` smoke case。
- 当前判断：
  - 需要修正上一轮判断：不是 raw MAGICAL 金属路由已经短路。
  - 更可能的问题是 MAGICAL 生成的多指/共享 diffusion MOS 结构，与 Sky130/Magic/Netgen 期望的可抽取 MOS/PCell 语义不等价。
  - 这仍然属于“MAGICAL 画出来的候选版图和后端工具链认知不一致”，但第一优先级应从“找金属短路”转到“查多指 MOS / shared diffusion / terminal access / body tap 语义”。
- 后续完善方向：
  1. 找一个 Sky130 官方 PCell 或已知 LVS 通过的多指 MOS 参考，比较 active/poly/contact/tap/body 结构。
  2. 检查 adapter 是否应该把 `multi/nf` 展开成更接近 Magic/Netgen 可识别的源网表结构，避免一个源 MOS 与多个 extracted device 的端子语义不一致。
  3. 检查 MAGICAL PCell/GDS generation 是否需要 Sky130-aware device cell 语义，而不能只做 layer/datatype remap。
  4. Harness 中保留 `diffusion_connectivity_overapproximation`，防止以后把 OD 当普通导体误判为 raw-route short。
- 状态：in_progress

### 2026-06-12 V2 / DFCFC2 A/B 证据隔离与器件参数诊断

- 问题：之前多个 DFCFC2 A/B 实验复用同一个 `case-dir`，导致 `run_Leung_DFCFC2_Pin_3_trial.log` 会被后续实验覆盖；如果诊断报告后来重新生成，就可能把一个 out-dir 的 Magic `.ext` 和另一个 A/B 的 placement log 混在一起，出现 `mapped_extracted_device_count` 异常下降等假证据。
- 已处理：
  - `run_sky130_case_pipeline.sh` 现在会在 MAGICAL 成功后复制 `run_${TOP_CELL}_trial.log` 到当前 `out-dir`，路径为 `run_${TOP_CELL}_trial.log`。
  - 后续 route analysis、LVS decomposition、psub geometry、extracted-device mapping、nwell/body-domain diagnosis 都改为读取该 snapshot。
  - 新增静态测试确保 pipeline 保留并使用 `MAGICAL_RUN_LOG_SNAPSHOT`。
- 新增诊断：
  - `diagnose_extracted_device_mapping.py` 现在会在每个 mapped source instance 中记录源 MOS 参数 `source_parameters`，以及 Magic `.ext` 中映射器件的 `extracted_parameter_values`。
- 当前 DFCFC2 证据：
  - 新隔离 run：`generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_snapshot_log_full_pipeline/`。
  - 结果仍为 `MAGICAL_RESULT=pass`、`DRC_COUNT=0`、`PEX_CAPS=51`、`CONNECTIVITY_LVS_MATCH=no`。
  - extracted-device mapping 稳定为 `mapped_extracted_device_count=52`、`unmatched_extracted_device_count=0`、`body_mismatch_count=52`、`terminal_mismatch_count=187`。
  - 以 M11 为例：源网表参数为 `l=1u`、`w=1u`、`multi=4`、`nf=2`；Magic `.ext` 中映射器件的抽取参数为 `l=200`、`w=100`。
- 当前判断：
  - 这不是直接证明“尺寸一定错”，因为 MAGICAL/Magic 的内部单位和 finger 展开方式需要单独校准。
  - 但它把下一步根因方向进一步收敛到“MAGICAL 多指/共享扩散 MOS 结构是否与 Sky130/Magic 可抽取 PCell 语义等价”，而不是继续追查环境、端口 label 或 raw 金属短路。
- 后续动作：
  1. 找一个已知 LVS 通过的 Sky130 多指 MOS/PCell 参考，比较 Magic `.ext` 中 `l/w`、terminal nets、finger 数和 body/tap 结构。
  2. 做一个小型多指 MOS probe：从 `nf=1/multi=1` 逐步增大到 `nf=2/multi>1`，观察哪一步开始出现端子/体端塌陷。
  3. 若小 probe 复现，则优先修 Sky130-aware device/body/tap adapter；若小 probe 不复现，则继续查 DFCFC2 阵列级共享 diffusion/约束组合。
- 状态：in_progress

### 2026-06-13 V2 / 多指 MOS 最小复现分界

- 问题：为了回答 DFCFC2 到底是“大电路阵列特殊问题”，还是 MAGICAL/Sky130 flow 对多指 MOS 本身不等价，新增了最小 inverter-like probes。
- 关键对照：
  - `inv_l015_w1_w2_nf1_multi1_original_order`：NMOS-first，`l=150n`，NMOS `w=1u nf=1`，PMOS `w=2u nf=1`，通过 connectivity LVS。
  - `inv_l015_w1_w2_nf2_multi1_original_order`：只把 `nf` 从 1 改成 2，DRC/PEX 能跑，但 connectivity LVS 失败。
  - `inv_l015_w1_w2_nf2_multi4_original_order`：在 `nf=2` 上把 `multi` 改成 4，失败模式和 `multi=1` 基本相同。
- 当前证据：
  - `nf=1,multi=1` baseline：`DRC_COUNT=0`，`CONNECTIVITY_LVS_MATCH=yes`，`PEX_CAPS=6`。
  - `nf=2,multi=1`：`DRC_COUNT=0`，route `completed_clean`，但 `CONNECTIVITY_LVS_MATCH=no`；Magic extracted subckt 只保留 `A VPWR VGND`，输出 `Y` 消失。
  - `nf=2,multi=1` extracted-device mapping：`mapped_extracted_device_count=4`，`terminal_mismatch_count=5`，NMOS drain 被抽到 `VGND`，PMOS 一个 finger 出现 body/drain 域落到 `VGND`。
  - `nf=2,multi=4` source/extracted connectivity 和 `nf=2,multi=1` 相同，说明当前 flow 的 connectivity normalization / GDS generation / Magic extraction 没有把 `multi=4` 表达成 4 倍阵列。
  - 额外发现：PMOS-first 的同尺寸二管 inverter-like netlist会失败，而 NMOS-first 会通过；这说明 MAGICAL placement/IO pin assignment 对 source instance order 敏感，不能把“route clean”直接等价为“Magic extraction topology clean”。
- 当前判断：
  - DFCFC2 的问题不需要等到大阵列才出现；最小 `nf=2` MOS 已经能复现“route clean + DRC clean + LVS fail”的核心模式。
  - 更准确的底层问题是：当前 MAGICAL 生成的多指/shared-diffusion MOS 几何和 Sky130/Magic extraction 期望的可 LVS 语义不等价。
  - `multi` 目前还没有被可靠地纳入 connectivity/版图语义，这会影响 AnalogGym 中 `multi=4/16/32` 这类参数的真实性。
- 后续动作：
  1. 优先修 `nf=2` 最小 probe，而不是直接在 DFCFC2 大网表上继续调参。
  2. 检查 MAGICAL PCell 对 `nf` 的 source/drain 端子分配、共享 diffusion 方向、pin box 和 output pin assignment。
  3. 检查 source normalization 是否应按 `nf * multi` 展开，或者 MAGICAL GDS 生成是否应实际复制 `multi`。
  4. 增加 Harness blocker：`multifinger_mos_extraction_mismatch`，当最小 `nf=2` probe 未通过时，不允许 DFCFC2 进入可信样本。
- 状态：in_progress

### 2026-06-13 V2 / DFCFC2 force-nf1 后的 substrate 短路定位

- 问题：为了绕开 `nf=2` 多指 PCell 抽取不等价，尝试了两种 MOS folding 策略：
  - `collapse-nf-multi`：把 `nf/multi` 折叠到单指超宽器件。
  - `force-nf1`：保留原 `w/multi` 元数据，只把 MAGICAL 输入的 `nf` 强制为 1。
- 关键结果：
  - `collapse-nf-multi` 在 MAGICAL placement/routing 阶段失败，`net31` route failed；说明简单把宽度折成超宽单指器件会制造布线拥塞，不是可用修复。
  - `force-nf1` 能走到 DRC/PEX/LVS，且源/抽取 MOS 数量对齐为 `26/26`，比原先 `52` 个 extracted finger 的 mismatch 更接近目标。
  - 但 `force-nf1` 仍然 connectivity LVS 失败：Magic extracted subckt 缺少 `gnda`，`.ext` 中出现 `substrate "vdda"` 和 `equiv "vdda" "gnda"`。
- 新增几何 trace 证据：
  - `vdd_vss_connection_trace_no_tap.json`：排除 `tap.drawing` 后，`vdda -> gnda` 仍然连通，路径长度为 39。
  - `vdd_vss_connection_trace_no_diff_no_tap.json`：同时排除 `diff.drawing` 和 `tap.drawing` 后断开。
  - `vdd_vss_connection_trace_no_licon.json`：排除 `licon1.drawing` 后断开。
  - `vdd_vss_connection_trace_no_met5_drawing.json`：排除 `met5.drawing` 后断开。
- 具体桥接实例：
  - 带实例注释的 `vdd_vss_connection_trace_no_tap_annotated.json` 显示，最短路径从上方 `vdda` met5 rail 下穿到 PMOS `M10` 区域，再经过局部 LI/M1 与 diffusion，到达 NMOS `M22` 区域，最后接到底部 `gnda` met5 rail。
  - `M10` 源网表：`net2 net050 vdda vdda`，抽取 body 为 `vdda`，本身符合 PMOS 电源域。
  - `M22` 源网表：`net2 vb4 gnda gnda`，期望 body/source 在 `gnda`，但 Magic 抽取 terminal/body 为 `vdda`。
- 当前判断：
  - `force-nf1` 证明“器件数量 mismatch”可以缓解，但没有解决 body/substrate 语义。
  - 当前最小坏路径不是单纯 tap 短，也不是普通金属短；它依赖 `diff.drawing + licon/contact + met5` 这条器件级路径。
  - 因此 DFCFC2 现在的受阻点应表述为：MAGICAL/Sky130 adapter 生成的器件局部 diffusion/terminal/body 语义与 Magic extraction 期望不一致，导致 NMOS body/source 域被抽到 `vdda`，从而让 `gnda` 顶层端口消失并与 `vdda` 等价。
- 后续动作：
  1. 对 `M22` 做局部 stage extraction A/B，确认错误在 `sky130.gds`、`tap_split.gds`、`pinned.gds`、还是 `pinned_shapes.gds` 首次出现。
  2. 比较 `M22` 与通过的 `nf=1` inverter NMOS 局部几何：source/drain 方向、poly 切割、diff/tap/psub、pin box 位置。
  3. 若 `sky130.gds` 阶段已错，优先查 MAGICAL MOS PCell / remap / source-drain terminal ordering；若 pin-shape 后才错，修 pin shape/label postprocess。
  4. Harness 中保留带实例注释的 VDD/VSS trace，后续自动报告“哪几个 source instance 参与电源地短路路径”。
- 状态：in_progress

### 2026-06-13 V2 / M22 stage extraction A/B：第一坏边界前移到 sky130.gds

- 问题：上一轮定位到 `force-nf1` 的 VDD/VSS 短路路径经过 PMOS `M10` 和 NMOS `M22`，但还不确定是哪个 GDS 后处理阶段首次把 `M22` 的 `gnda` body/source 域弄错。
- 实验：
  - 对同一个 `default_vars_mos_only_force_nf1` case 分别抽取四个阶段：
    1. `Leung_DFCFC2_Pin_3.sky130.gds`
    2. `Leung_DFCFC2_Pin_3.sky130.tap_split.gds`
    3. `Leung_DFCFC2_Pin_3.sky130.pinned.gds`
    4. `Leung_DFCFC2_Pin_3.sky130.pinned_shapes.gds`
  - 每个阶段独立运行 Magic extraction，并用 `diagnose_extracted_device_mapping.py` 重新映射 source instance 与 extracted device。
- 关键结果：
  - `sky130.gds`：`body_mismatch_count=26`，`terminal_mismatch_count=104`。
  - `tap_split.gds`：`body_mismatch_count=26`，`terminal_mismatch_count=104`，与 `sky130.gds` 完全同型，说明 tap split 不是第一坏点。
  - `pinned.gds`：`body_mismatch_count=20`，`terminal_mismatch_count=79`，出现 `equiv "gnda" "vdda"`。
  - `pinned_shapes.gds`：`body_mismatch_count=16`，`terminal_mismatch_count=73`，出现 `substrate "vdda"` 和 `equiv "vdda" "gnda"`，并触发 Magic 端口短路警告。
- M10/M22 对照：
  - `sky130/tap_split` 阶段：
    - `M10` 源网表期望 `B=vdda`，抽取 `S/B=w_n115_1325#`。
    - `M22` 源网表期望 `S/B=gnda`，抽取 `S/B=w_n115_1325#`。
    - 这说明 PMOS 电源域和 NMOS substrate 域已经被同一个匿名域承载。
  - `pinned` 阶段：
    - 同一匿名域被 label 命名为 `gnda`，于是 `M22` 看起来正确，但 `M10` 被拉到 `gnda`。
    - Magic 同时报告 `equiv "gnda" "vdda"`。
  - `pinned_shapes` 阶段：
    - 同一 merged domain 被最终端口 pin shape 命名为 `vdda`，于是 `M10` 看起来正确，但 `M22` 被拉到 `vdda`。
    - 顶层 `.subckt` 缺少 `gnda`，最终 LVS 失败。
- 当前判断：
  - `pin label / pin shape` 主要改变 merged domain 的命名和是否暴露为顶层端口短路；它们不是最早根因。
  - 第一坏边界已经前移到 `sky130.gds`：在 layer/datatype remap 后、tap split 和 pin 后处理前，Magic 已经把 `M10` 与 `M22` 的 body/source 域抽到同一个匿名 substrate/domain。
  - 下一步应比较 `route.gds` 与 `sky130.gds` 的局部几何语义，重点检查 MAGICAL MOS device generation/remap 是否把 PMOS nwell/body 域和 NMOS psub/source 域表达成了 Magic 会合并的几何。
- 产物：
  - `generated/analoggym_adapter_audits/amp_dfcfc2/m22_stage_extract_ab/force_nf1/stage_extract_summary.json`
- 状态：in_progress

### 2026-06-13 V2 / route.gds -> sky130.gds 局部层语义诊断

- 问题：既然 stage extraction 已确认 `sky130.gds` 是第一坏边界，就需要判断：
  - 是 `route.gds` 原始几何已经错误；
  - 还是 `route.gds -> sky130.gds` 的 layer/datatype remap 几何不变但语义不足，导致 Magic 误抽。
- 新增诊断：
  - `diagnose_route_sky130_layer_mapping.py`
  - 对 source instance 的 layout box 做局部 GDS 统计，比较：
    - 原始 MAGICAL route layer/datatype，如 `OD/PO/NW/PP/NP/M*`
    - remap 后 Sky130 layer/datatype，如 `diff/tap/poly/nwell/psdm/nsdm/met*`
  - 诊断产物：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/m22_stage_extract_ab/force_nf1/route_sky130_layer_mapping_diagnosis.json`
    - `generated/analoggym_adapter_audits/amp_dfcfc2/m22_stage_extract_ab/force_nf1/route_tap_split_layer_mapping_diagnosis.json`
- M10/M22 局部证据：
  - M10（PFET，期望 `B=vdda`）局部：
    - route 层：`NW=2`、`OD=9`、`PO=2`、`PP=1`、`NP=8`
    - sky130 层：`nwell=2`、`diff=9`、`poly=2`、`psdm=1`、`nsdm=8`
    - tap split 后：`diff=1`、`tap=8`、`nwell=2`、`psdm=1`、`nsdm=8`
  - M22（NFET，期望 `S/B=gnda`）局部：
    - route 层：`OD=1`、`PO=2`、`NP=1`
    - sky130 层：`diff=1`、`poly=2`、`nsdm=1`
- 当前判断：
  - `route.gds -> sky130.gds` 的几何映射基本是一一对应；没有发现“某个图形消失/新增”这类简单 remap bug。
  - 但语义是有损的：
    - MAGICAL `OD` 同时承载 MOS active、guard ring、body/tap 类扩散。
    - Sky130/Magic extraction 需要区分 `diff.drawing` 与 `tap.drawing`，还需要正确的 well/body/substrate 域。
    - 即使 tap split 将 M10 周边 8 个 standalone OD 改成 `tap.drawing`，stage extraction 仍不恢复，因为更深层的 PCell/body-domain 语义已经让 M10/M22 落进同一抽取域。
  - 因此下一步不应继续只调 pin label/pin shape；应查 MAGICAL Docker 内 `device_generation.Mosfet` / guard ring / wellgen 对 body bulk 的生成规则，以及 adapter 是否需要 Sky130-aware PCell/body/tap 结构，而不是单纯 layer remap。
- Harness 更新：
  - 新诊断 issue：
    - `od_maps_to_diff_before_tap_semantics`
    - `abstract_pcell_layers_enter_sky130_extraction`
  - Harness recommended actions 新增：
    - `audit_route_to_sky130_layer_semantics`
    - `audit_active_diff_body_extraction_semantics`
- 状态：in_progress

### 2026-06-13 V2 / current-flow 约束 A/B：不是 force-nf1 衬底短接的根因

- 问题：
  - `run_Leung_DFCFC2_Pin_3_trial.log` 中 `computeAndAddPowerCurrentFlow` 会把 PMOS source/drain 与 NMOS drain/source 标成 power signal path。
  - 其中一条路径正好包含前面追踪到的 `M10 -> M22`，因此需要确认 current-flow placement 约束是否导致了 `vdda/gnda` 抽取短接。
- 新增诊断开关：
  - `Params.usePowerCurrentFlow`，默认 `True`，保持原始行为不变。
  - `Placer.computeAndAddPowerCurrentFlow()` 在 `usePowerCurrentFlow=False` 时跳过 current-flow signal path 注入。
- 实验：
  - 基于 `default_vars_mos_only_force_nf1` 复制出受控 case：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_force_nf1_no_current_flow`
  - 只在配置中增加：
    - `"usePowerCurrentFlow": false`
  - 重新运行完整 pipeline，产物目录：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_force_nf1_no_current_flow_full_pipeline`
- 关键结果：
  - run log 明确显示：
    - `computeAndAddPowerCurrentFlow skipped by usePowerCurrentFlow=False`
  - MAGICAL placement/routing、GDS remap、pin label/shape、Magic DRC、Magic extraction、PEX summary 均能继续执行。
  - DRC 仍为 `0`。
  - LVS 仍失败，且失败形态与原始 `force_nf1` 同型：
    - `CONNECTIVITY_LVS_MATCH=no`
    - `missing_extracted_ports=["gnda"]`
    - Magic `.ext` 仍包含 `substrate "vdda"` 和 `equiv "vdda" "gnda"`。
    - `body_mismatch_count=16`
    - `terminal_mismatch_count=73`
    - Harness 仍给出 `substrate_power_domain_conflict`、`psub_magic_substrate_disagreement`、`abstract_pcell_layers_enter_sky130_extraction` 等阻塞原因。
- 当前判断：
  - current-flow signal path 约束不是 `force-nf1` DFCFC2 衬底/体端域短接的根因。
  - `vdda/gnda` 被 Magic 等价的问题在关闭 current-flow 后仍稳定复现，说明主要矛盾仍应回到 MAGICAL MOS PCell/body/well/guardring 语义，或 Sky130-aware adapter 对 body/tap/substrate 的表达不足。
  - 该开关仍有价值：后续若遇到 placement 约束导致的拓扑异常，可作为 Harness 中的 A/B 诊断旋钮，而不作为默认修复。
- 状态：in_progress

### 2026-06-13 V2 / NMOS SUB_GR A/B：局部 sub guard ring 不是 force-nf1 LVS 根因

- 问题：
  - Docker 内 `device_generation.Mosfet` 默认 `NWELL_GR=True`、`SUB_GR=False`。
  - PMOS PCell 会返回 `D/G/S/B` pin，NMOS PCell 默认只返回 `D/G/S`，NMOS body 依赖全局 substrate / top-level psub 推断。
  - 因此需要验证：DFCFC2 的 `gnda` 丢失与 NMOS body 被抽到 `vdda`，是否只是因为 NMOS 器件内部没有 sub guard ring / bulk pin 几何。
- 新增诊断开关：
  - `Params.useDeviceSubGuardRing`，默认 `False`，保持原始 MAGICAL 行为。
  - `Device_generator` 在生成 Nch PCell 前把该参数传给 Docker 内 `device_generation.Mosfet.SUB_GR`。
  - `DesignDB` 记录 NMOS `S/B` 同网关系到 `bulkCon`，但不删除 NMOS source pin，避免把正常 source routing 断开。
- 实验：
  - 基于 `default_vars_mos_only_force_nf1` 复制出受控 case：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_force_nf1_sub_gr`
  - 只在配置中增加：
    - `"useDeviceSubGuardRing": true`
  - 重新运行完整 pipeline，产物目录：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_force_nf1_sub_gr_full_pipeline`
- 关键结果：
  - MAGICAL placement/routing、GDS remap、pin label/shape、Magic DRC、Magic extraction、PEX summary 均能继续执行。
  - DRC 仍为 `0`。
  - PEX 可生成，`PEX_CAPS=110`，总寄生电容约 `35.2343 fF`。
  - LVS 仍失败：
    - `CONNECTIVITY_LVS_MATCH=no`
    - `missing_extracted_ports=["gnda"]`
    - Magic `.ext` 仍包含 `substrate "vdda"` 和 `equiv "vdda" "gnda"`。
    - `body_mismatch_count=16`
    - `terminal_mismatch_count=73`
  - `lvs_decomposition_diagnosis.json` 显示所有 13 个 NFET body 仍从 source 的 `gnda` 抽成 `vdda`。
- 当前判断：
  - 单纯打开 Docker Mosfet PCell 的 `SUB_GR`，并不能修复 DFCFC2 的 substrate/body domain。
  - 这说明问题不只是“NMOS 内部缺少一圈 sub guard ring”这么简单；更可能是 MAGICAL 抽象层、Sky130 layer/tap/body 语义、以及 Magic substrate 推断之间仍存在不一致。
  - 下一步应继续回到更小的多指 MOS 复现：nf=1 inverter 可过，nf=2/multi MOS 出现 LVS 错误，并且 raw MAGICAL route 已有 G/S 异常短接迹象。优先定位多指 MOS pin box、bulkCon、diffusion sharing、contact/route seed 的第一坏边界。
- 状态：in_progress

### 2026-06-15 V2 / nf=2 inverter current-flow A/B：多指 MOS 输出节点塌陷不是 current-flow 根因

- 问题：
  - DFCFC2 的真实失败仍较复杂，因此继续用最小 `nf=2` inverter probe 自下而上排查。
  - 该 probe 中 `nf=1` 能完整通过 LVS/PEX；一旦变为 `nf=2`，Magic extraction/LVS 会把输出 `Y` 与 `VGND` 等价，导致 LVS 失败。
  - 需要验证 `usePowerCurrentFlow` 是否也会影响这个最小多指 MOS 失败。
- 实验：
  - 复制并运行受控 case：
    - `generated/sky130_multifinger_probes/inv_l015_w1_w2_nf2_multi1_no_current_flow`
  - 只关闭：
    - `"usePowerCurrentFlow": false`
  - 完整 pipeline 产物目录：
    - `generated/sky130_multifinger_probes/inv_l015_w1_w2_nf2_multi1_no_current_flow_full_pipeline`
- 关键结果：
  - 初次运行暴露出一个实现回归：当 `useDeviceSubGuardRing=False` 时，不能把 NMOS `bulkCon` 继续传给 Docker PCell，否则 Docker `connect_pin_bulk()` 会访问不存在的 bulk shape。
  - 已修复为：只有打开 device-level sub guard ring 时才向 NMOS PCell 传递 bulkCon；默认行为不生成 NMOS bulk pin route。
  - 修复后 pipeline 能跑到 DRC/LVS/PEX 诊断阶段。
  - DRC 仍为 `0`。
  - PEX 仍可生成，`PEX_CAPS=3`。
  - LVS 仍失败：
    - `CONNECTIVITY_LVS_MATCH=no`
    - `missing_extracted_ports=["Y"]`
    - Magic short warning / `.ext` 均显示 `VGND` 与 `Y` 等价。
    - source/extracted MOS 数量均为 4，说明不是少器件问题。
    - extracted-device mapping 显示 `MN0/MP0` 的源网表 `D=Y` 在抽取结果中丢失或被替换为 `VGND`。
- 当前判断：
  - `usePowerCurrentFlow=False` 不能修复 `nf=2` inverter 的输出节点塌陷。
  - 该失败模式比 DFCFC2 更小、更干净：MOS 数量一致，但多指 MOS 的端子网络语义在 Magic extraction/LVS 中变成错误拓扑。
  - 当前主线应继续聚焦 `device_generation.Mosfet` 的 multi-finger PCell 几何、MAGICAL pin/terminal box、以及 Sky130/Magic 对 shared diffusion 的抽取语义。
- 状态：in_progress

### 2026-06-15 V2 / Harness 记录多指 MOS 端子拓扑抽取不一致

- 问题：
  - 之前 Harness 对 `nf=2` inverter 只会泛化记录 `lvs_not_matched`、`top_port_short`、`missing_extracted_ports` 等。
  - 这些信息虽然正确，但不能把失败原因导向“多指 MOS PCell / terminal semantics”这个更具体的排查分支。
- 新增规则：
  - 当同时满足以下条件时，Harness 追加 blocker：
    - LVS 失败；
    - source/extracted MOS 数量可以对齐；
    - source instance 存在 `nf > 1` 或 `multi > 1`；
    - extracted-device mapping 出现 `source_extracted_terminal_topology_mismatch`；
    - 源端子网络丢失，或 D 端角色发生硬性 mismatch。
  - 新 blocker：
    - `multifinger_mos_extraction_mismatch`
  - 新 recommended action：
    - `audit_multifinger_pcell_terminal_semantics`
- 真实样本验证：
  - 对 `inv_l015_w1_w2_nf2_multi1_no_current_flow_full_pipeline` 重建 `harness_decision.json`。
  - Harness 输出包含：
    - `multifinger_mos_extraction_mismatch`
    - `audit_multifinger_pcell_terminal_semantics`
- 当前判断：
  - Harness 已能把最小多指 MOS LVS 失败归类为一个可复用、可追踪的 pipeline artifact blocker。
  - 这不是最终修复，但它让后续 DFCFC2/V2 失败不会只停留在“LVS 不过”的粗粒度描述。
- 状态：in_progress

### 2026-06-15 V2 / nf=2 等价并联 nf=1 A/B：根因进一步压缩到多指 PCell

- 问题：
  - `nf=2` inverter 失败可能来自两类原因：
    1. 电路等价拓扑本身难以被当前 flow 支持；
    2. 单个 `nf=2` MOS PCell 的多指端子/扩散/抽取语义存在问题。
  - 为区分二者，构造一个电气等价但不调用 `nf=2` PCell 的对照样本。
- 实验：
  - 新增 case：
    - `generated/sky130_multifinger_probes/inv_l015_w1_w2_nf1_parallel2_multi1`
  - 源网表写法：
    - 两个并联 `nf=1` NMOS：`MN0/MN1`。
    - 两个并联 `nf=1` PMOS：`MP0/MP1`。
    - 端口仍为 `A/Y/VPWR/VGND`，电气关系等价于原来的 `nf=2` inverter。
  - 完整 pipeline 产物目录：
    - `generated/sky130_multifinger_probes/inv_l015_w1_w2_nf1_parallel2_multi1_full_pipeline`
- 关键结果：
  - MAGICAL placement/routing 完成。
  - DRC 通过：`DRC_COUNT=0`。
  - LVS 通过：`CONNECTIVITY_LVS_MATCH=yes`。
  - PEX 生成：`PEX_CAPS=6`，总寄生电容约 `6.58755 fF`。
  - `lvs_decomposition_diagnosis.json` 为 `status=pass`，端口 `A/Y/VPWR/VGND` 全部保留，无 Magic short warning。
  - `extracted_device_mapping_diagnosis.json` 为 `status=pass`，4 个源 MOS 映射到 4 个抽取 MOS，`terminal_mismatch_count=0`。
  - `sample_record.json` 标记 `usable_for_graph_learning=true`。
- Harness 修正：
  - 该样本初次重建 Harness 时被 `route_sky130_layer_mapping_diagnosis` 的通用语义提示误拒。
  - 已修正 Harness：当 LVS 已通过且 sample 已可用时，route-layer mapping 的通用 issue 不再作为 blocker。
  - 修正后该样本 Harness 为：
    - `decision=review_with_warnings`
    - `usable_for_training=true`
    - `blocking_reasons=[]`
- 当前判断：
  - 同样的 inverter 等价电路，如果用多个 `nf=1` 器件实现，可以完整通过 DRC/LVS/PEX。
  - 因此 `nf=2` 失败不是“并联器件拓扑不可支持”，而是集中在单个多指 MOS PCell 的端子/扩散/抽取语义。
  - 下一步应检查 Docker `device_generation.Mosfet` 的 `nf>1` 几何与 Magic extraction 对 shared diffusion 的解释，或在 adapter 层考虑将 `nf>1` 源网表安全展开为多个 `nf=1` primitive 作为候选规避策略。
- 状态：in_progress

### 2026-06-15 V2 / DFCFC2 nf 展开策略实验：多指问题之外还有 body/well/tap 语义问题

- 问题：
  - 最小 `nf=2` inverter 已证明单个多指 MOS PCell 会导致端子拓扑抽取错误。
  - 但 DFCFC2 还包含大量 `multi` / array 式器件，不能直接假设只要把 `nf>1` 处理掉就能通过 LVS。
- 实验 A：`expand-nf-multi`
  - 将每个 MOS 展开成 `nf * multi` 个 `nf=1, multi=1` primitive。
  - DFCFC2 默认 sizing 展开后约 496 个 MOS primitive。
  - MAGICAL placement/routing 阶段过大，出现 Eigen assertion / core dump，不能作为当前 DFCFC2 的实用路径。
- 实验 B：`expand-nf-keep-multi`
  - 仅展开 `nf`，保留 `multi` 参数；DFCFC2 变成 52 个 MOS primitive。
  - pipeline 能进入并完成 MAGICAL routing，且后端诊断可生成。
  - 关键结果：
    - `DRC_COUNT=0`
    - `PEX_CAPS=100`
    - `PEX_TOTAL_CAP_FF=51.8618 fF`
    - `CONNECTIVITY_LVS_MATCH=no`
    - MAGICAL route report 为 `completed_clean`
    - source/extracted MOS 数量均为 52
    - Magic 抽取中仍出现 `vdda/gnda`、`vinn/vinp` 等价
    - 26 个 NMOS body 在抽取结果中全部落到 `vdda`
    - `psub_substrate_geometry_diagnosis` 显示去掉 diff 连通后 psub 只连 `gnda`，但 Magic substrate 仍在 `vdda`，说明主动区/抽取语义是关键矛盾点。
- Harness 修正：
  - `nf>1` 的多指 PCell 问题与 `nf=1, multi>1` 的阵列/并联语义问题已分开。
  - `expand-nf-keep-multi` 不再被误标为 `multifinger_mos_extraction_mismatch`。
  - 旧的 `missing_layout_box` 诊断来自实例名解析旧产物，重跑 route-layer mapping 后已消失。
  - 当 route 已 `completed_clean` 且存在 substrate/body 冲突时，Harness 不再推荐泛化的 `fix_route_before_lvs_normalization`，而集中推荐 body/well/tap 和 route-to-sky130 layer semantics 审计。
- 当前判断：
  - DFCFC2 不只是 `nf>1` PCell 的问题。
  - 去掉 `nf>1` 后，剩余主阻塞是 Sky130A 语义下的 body/well/tap/active-diff 抽取关系：MAGICAL 生成的版图可以 DRC/PEX，但 Magic/Netgen 看到的 body domain 与源网表不一致。
  - 下一步应以 `expand-nf-keep-multi` 这个 52-device、route-clean、DRC-clean 的样本为主排错对象，继续查 psub/tap/diff/nwell 语义，而不是回到普通 routing。
- 2026-06-15 路径级证据补充：
  - `psub_substrate_geometry_diagnosis.json` 已新增 psub 到电源 pin 的 element-level 最短路径。
  - 对 `expand-nf-keep-multi` 重跑后：
    - `psub_to_vdd_path_length=45`
    - `psub_to_vdd_path_no_diff_length=0`
    - `psub_to_vss_path_length=3`
    - `psub_to_vss_path_no_diff_length=3`
  - 这说明 `gnda` 是直接连上的；`vdda` 不是普通金属直连，而是依赖 `diff.drawing` / active 语义才被拉入同一连通分量。
  - 该路径经过的关键层序列包含：
    - `met5 -> via4 -> met4 -> via3 -> met3 -> via2 -> met2 -> via -> met1 -> mcon -> li1 -> licon1 -> diff`
    - 随后经 `li1` 长距离横向连接，再通过另一个 `licon1/diff` 区域回到上层金属。
  - 路径注释显示重叠最多的源实例包括：
    - `M24_nf1_1`：17 次，NFET，源 body 应为 `gnda`，抽取 body 为 `a_620_650#`
    - `M7_nf1_0`：16 次，PFET，body 为 `vdda`
    - `M25_nf1_0/M25_nf1_1`：NFET，源 body 应为 `gnda`，抽取 body 为 `vdda`
  - 当前判断进一步细化为：DFCFC2 的 psub 到 VDD 的异常不是“层号 remap 失败”或“顶层 pin 短接”，而是 active/diff/LI/body 语义把 NFET body 区和 PFET/VDD 区经器件区域连成了 Magic 会合并的 substrate/domain。
  - 下一步应围绕路径实例 `M24/M25/M7` 做局部抽取 A/B：单独检查这些实例附近的 `diff/tap/licon/li1` 几何是否符合 Sky130 body/tap 语义，以及 MAGICAL 的 `multi` / guardring / body contact 表达是否让 Magic 把本不应等价的区域等价。
- 2026-06-15 版图电气语义摘要补充：
  - 新增 `layout_semantic_path_summary.json`，把 psub 几何路径翻译成源网表实例级语义。
  - 对 `expand-nf-keep-multi` 的真实报告：
    - `status=fail`
    - `issue_codes=semantic_path_crosses_body_domains, body_mismatch_instance_on_semantic_path, terminal_mismatch_instance_on_semantic_path`
    - `psub_to_vdd_path` 共 45 步，其中 `diff.drawing=2`、`licon1.drawing=4`，active/contact 相关步数为 6。
  - 路径重叠最多的源实例：
    - `M24_nf1_1`：17 次，NFET，源 body 应为 `gnda`，抽取 body 为 `a_620_650#`，端子 mismatch 4。
    - `M7_nf1_0`：16 次，PFET，源 body 为 `vdda`，抽取 body 为 `vdda`，但仍位于同一条异常路径上。
    - `M25_nf1_0/M25_nf1_1`：各 3 次，NFET，源 body 应为 `gnda`，抽取 body 为 `vdda`。
  - 第一语义桥接候选：
    - `M24_nf1_1 <-> M7_nf1_0`，二者 expected body domains 分别为 `gnda/vdda`，共享源网表信号 `net049`。
    - `M7_nf1_0 <-> M25_nf1_0/M25_nf1_1`，同样跨 `gnda/vdda` body 域并共享 `net049`。
  - 当前判断：
    - DFCFC2 的 LVS 失败已经可以被描述为“版图几何路径跨越了本应不同的 body/domain 语义区域”，而不只是普通短路。
    - 后续修复应优先检查 MAGICAL 生成的 MOS/tap/body/contact 几何是否把 `net049` 的源漏连接和 NFET substrate/body 表达混在一起。
    - Harness 后续可把 `layout_semantic_path_summary.json` 纳入 blocker/action，但当前先只生成诊断产物，避免过早改变决策策略。
- 2026-06-15 MOS 层覆盖与 tap/body 诊断补充：
  - 已对 `expand-nf-keep-multi` 生成：
    - `mos_layer_coverage_diagnosis.json`
    - `tap_body_connections.json`
  - `mos_layer_coverage_diagnosis.json` 结论为 `status=pass`：
    - `M24/M25` 等 NFET active 有 `nsdm`，无 `nwell/psdm`，粗粒度 implant/well 覆盖正常。
    - `M7` 等 PFET active 有 `nwell/psdm`，无 `nsdm`，粗粒度 implant/well 覆盖正常。
    - 因此当前主问题不像是简单的 Sky130 layer remap 或 implant/well 缺失。
  - `tap_body_connections.json` 强判定为 `status=pass`，但新增 observation：
    - `observation_codes=active_dependent_tap_overreach`
    - 26 个 PFET 的 tap component 在 full connectivity 下触达多个非 body pin purpose nets。
    - 去掉 `diff.drawing` 后，这些 PFET tap component 的 pin purpose nets 恢复为仅 `vdda`。
  - 对 `M7_nf1_0/M7_nf1_1`：
    - full connectivity 下 tap pin-purpose nets 包含 `gnda/vinn/vinp/vout/voutn/dm_1/net54/net56/vdda`。
    - no-diff connectivity 下只保留 `vdda`。
  - 当前判断：
    - 粗粒度 MOS 层覆盖和 no-diff tap/body 强证据正常。
    - 异常依赖 `diff.drawing` 参与之后的 active/tap/body 语义，而不是一个单纯的顶层金属短路。
    - 下一步应做局部 A/B：在 `M24/M25/M7/net049` 附近构造/裁剪最小版图或屏蔽特定 active/diff 接触，观察 Magic 抽取是否仍把 body/source/domain 合并。
- 2026-06-15 局部 A/B extraction 准备：
  - 新增区域层 mask 工具：`tools/sky130_adapter/mask_gds_layers_in_region.py`。
  - 目标：在保持 GDS 合法的前提下，只把焦点区域内指定层改到 Magic 不识别的临时层 `255/255`，用于后续 Magic extraction 对照。
  - 已生成局部实验目录：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/local_ab_m24_m25_m7/`
  - 焦点实例：
    - `M24_nf1_1`
    - `M24_nf1_0`
    - `M25_nf1_0`
    - `M25_nf1_1`
    - `M7_nf1_0`
    - `M7_nf1_1`
  - 焦点区域：
    - `(600, 1400) - (16200, 9000)`
  - 已生成 A/B GDS：
    - `Leung_DFCFC2_Pin_3.mask_diff.gds`：局部 mask `diff.drawing 65/20`，影响 19 个 boundary。
    - `Leung_DFCFC2_Pin_3.mask_licon1.gds`：局部 mask `licon1.drawing 66/44`，影响 317 个 boundary。
    - `Leung_DFCFC2_Pin_3.mask_li1.gds`：局部 mask `li1.drawing 67/20`，影响 200 个 boundary。
  - manifest：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/local_ab_m24_m25_m7/manifest.json`
  - 下一步：
    - 对 baseline 和三个 mask GDS 分别跑 Magic extraction。
    - 比较 `magic_substrate_nets`、`magic_equiv_pairs`、`extracted_device_mapping`。
    - 如果 `mask_diff` 消除 `vdda/gnda` 合并，则 active diffusion 语义是主因。
    - 如果 `mask_licon1` 消除合并，则 active contact 语义是主因。
    - 如果 `mask_li1` 消除合并，则 local interconnect 语义/走线是主因。
- 2026-06-15 局部 A/B extraction 结果：
  - 第一版 rewrite mask 使用 `255/255`，Magic 会报 `Unknown layer/datatype`，因此只作为弱证据保留。
  - 已改进为 delete mode：直接删除焦点区域内目标 boundary，不引入 unknown layer。
  - 干净 delete 版本均完成 Magic extraction，无 unknown layer 导入错误：
    - `delete_diff`
    - `delete_licon1`
    - `delete_li1`
  - 对照结论：
    - baseline：Magic 报 `vdda/gnda` short，`.ext` 中 substrate 为 `vdda`，存在 `equiv "vdda" "gnda"`。
    - `delete_diff`：焦点 MOS 基本不再被抽取，但 Magic 仍报 `vdda/gnda` short；简化几何中仍存在 active-dependent VDD/VSS 路径。
    - `delete_licon1`：Magic 仍报 `vdda/gnda` short；简化几何中仍存在 active-dependent VDD/VSS 路径。
    - `delete_li1`：简化几何中 VDD/VSS 已经不连，psub 也不再连到 vdda；但 Magic 仍报 `vdda/gnda` short，`.ext` 仍显示 substrate 为 `vdda` 且 `equiv "vdda" "gnda"`。
  - 生成产物：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/local_ab_m24_m25_m7/extract_runs_v2/ab_summary.json`
    - `generated/analoggym_adapter_audits/amp_dfcfc2/local_ab_m24_m25_m7/extract_runs_v2/ab_conclusion.json`
  - 当前判断：
    - `M24/M25/M7/net049` 是一条重要症状路径，但不是唯一根因。
    - 局部删除 `li1` 已经消除了我们简化几何图中的 VDD/VSS 和 psub->vdda 路径，Magic 却仍然短接，说明还存在：
      - 其他未覆盖的全局路径；或
      - Magic/Sky130 device/substrate/well 抽取规则导致的合并，不被当前矩形重叠图捕获。
    - 下一步应从“单一路径局部删除”升级为：
      - 全局/多路径删除实验，例如删除全部或所有候选区域的 LI1/diff/contact；
      - 或构造最小 PFET/NFET/shared-net/body-tap 版图，验证 Magic 的 substrate 赋值是否符合预期。
- 状态：in_progress
- 2026-06-15 16:58 CST 版图电气语义 pin 坐标 A/B 结果：
  - 新增可复用坐标覆盖模块：
    - `tools/sky130_adapter/pin_coordinate_overrides.py`
  - `add_sky130_pin_labels_from_iopin.py` 和 `add_sky130_pin_shapes_from_iopin.py` 已支持从原始 MAGICAL route GDS 的 TEXT 坐标覆盖指定 pin 的 label/pin-shape 中心。
  - 对 DFCFC2 做了只覆盖 `vinn/vinp` 的 A/B：
    - 产物目录：`generated/analoggym_adapter_audits/amp_dfcfc2/pin_coord_override_probe/`
    - baseline Magic `.ext` 同时出现 `equiv "vinn" "vinp"` 和 `equiv "vdda" "gnda"`。
    - 覆盖 `vinn/vinp` 后，`vinn/vinp` 不再被 Magic 合并；提取网表重新包含 `vinp` 端口。
    - 但 `equiv "vdda" "gnda"` 仍然存在，因此 DFCFC2 LVS 主卡点尚未解决。
  - 当前结论：
    - `vinn/vinp` 是明确的 adapter pin 坐标污染问题：`ioPin` 中多个端口/内部网共享同一 box，而原始 route GDS TEXT 中 `vinn/vinp` 坐标是分开的。
    - 这个问题已经有工程修复方向：对高风险 top pins 使用 route TEXT 作为 pin label/shape 坐标来源，并进入 Harness 诊断。
    - `vdda/gnda` 是独立的电源/地、body/substrate、diff/device 语义问题，不能被信号 pin 坐标修复掩盖。
  - Harness 更新：
    - `build_harness_decision.py` 支持 `--layout-electrical-semantics`。
    - `run_sky130_case_pipeline.sh` 会在存在 `layout_electrical_semantics_summary.json` 时把该证据传给 Harness。
    - 典型 action 映射：
      - `iopin_duplicate_pin_boxes` -> `audit_pin_label_coordinate_source`
      - `magic_short_without_simplified_gds_path` -> `audit_magic_equiv_vs_gds_connectivity_semantics`
      - `baseline_simplified_short_depends_on_diff` -> `audit_active_diff_body_extraction_semantics`
  - 下一步：
    - 不再优先纠缠 `vinn/vinp`；它已经被隔离为可修 adapter 问题。
    - 主线继续查 `vdda/gnda`：电源/地 pin shape、substrate/body 端、Magic `.ext` 中 substrate/equiv 的生成机制，以及 nf>1 多指 MOS 在 MAGICAL 原始 route 中的端子语义。
- 2026-06-15 18:23 CST raw MAGICAL route 多指 MOS 端子诊断修正：
  - 修复/增强了 raw route 诊断工具：
    - `tools/sky130_adapter/diagnose_magical_route_connectivity.py`
    - 能正确识别拆分实例名，例如 `M7_nf1_0` / `M7_nf1_1`，不会再截断成 `0` / `1`。
    - 能标注元素来源：`place_gds` 表示器件/placement 阶段已有，`route_only` 表示 route 阶段新增。
    - 当某个 terminal 没有 `.gr` route entry 时，fallback seed 优先使用 `place_gds` 中的 pin access 几何，避免把刚好跨过 pin box 的 `route_only` 金属误当成 pin 本身。
  - 对比产物：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_ab/force_nf1_M7.json`
    - `generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_ab/expand_M7_nf1_0.json`
    - `generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_ab/expand_M7_nf1_1.json`
    - `generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_ab/expand_M24_nf1_0.json`
    - 总结：`generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_ab/summary.md`
  - 关键结果：
    - `force_nf1/M7`：pass。
    - `expand_nf_keep_multi/M7_nf1_0`：pass。
    - `expand_nf_keep_multi/M7_nf1_1`：pass。修正 seed 逻辑后，原先的 D/S 短接判断消失。
    - `expand_nf_keep_multi/M24_nf1_0`：pass。
  - 被纠正的误判：
    - 旧诊断把 `M7_nf1_1` 的 S pin fallback 到所有重叠元素，包含一条 `route_only` M2 `[1350, 5950, 5050, 6050]`。
    - 这条 M2 实际与 `.gr` 的 `net049` pin 74 重叠，并非 S pin 本身。
    - 修正后，S pin seed 只使用 `place_gds` pin access 几何；`M7_nf1_1` 只保留合理的 S/B 同网连接。
  - 当前判断：
    - 不能再把 `M7_nf1_1` 局部 D/S 短接作为 root cause。
    - 这是一次有价值的诊断工具修正：避免 Harness 把 route-only 旁路误判成器件 terminal 短路。
    - 主线应回到更强证据：全局/局部 Magic 仍出现 `vdda/gnda` equivalence、`vinn/vinp` 坐标污染已隔离、以及 raw route 诊断需要覆盖真实 `vdda/gnda` 等价路径而不是这个局部误判。
- 2026-06-15 raw route MOS-aware 电气语义补充：
  - 继续修正了 `tools/sky130_adapter/diagnose_magical_route_connectivity.py`：
    - `metal_only_excluding_diffusion` 模式现在不仅排除 OD 连通边，也会排除 OD seed 元素。
    - 原因：MOS 的 OD 几何可能是一整块矩形，但源漏在电气语义上被 poly gate 分隔；不能把同一块 OD 几何当成普通导线判断 D/S 短接。
  - 新增测试覆盖：
    - `test_terminal_report_ignores_diffusion_only_seed_overlap_in_metal_only_mode`
  - 对 `default_vars_mos_only_expand_nf_keep_multi` 的 52 个 split MOS 实例重新扫描：
    - 产物目录：`generated/analoggym_adapter_audits/amp_dfcfc2/raw_route_terminal_scan/`
    - `summary.json` 结果：
      - `instance_count=52`
      - `fail_count=0`
      - `fail_instances=[]`
      - `advisory_count=52`
  - 被修正的第二类误判：
    - `M5_nf1_0/M5_nf1_1` 和 `M0_nf1_0/M0_nf1_1` 是 diode-connected PMOS，源网表中 D/G 同网，S/B 同 `vdda`。
    - 旧 metal-only 报告仍把 D/S 共同 seed 到同一块 OD 后判为短接。
    - 修正后这类问题变成 `diffusion_connectivity_overapproximation` advisory，不再作为 raw route terminal fail。
  - 当前判断：
    - 修正后的 raw MAGICAL route MOS 端子扫描没有发现意外的 MOS-local terminal short。
    - DFCFC2 主线问题更可能在 Sky130/Magic electrical semantics 层：well/body/tap/pin label、Magic `.ext` 的 `equiv` 生成、以及 Netgen LVS 如何解释这些语义。
    - 这正是后续 Harness 要覆盖的“版图电气语义是否被正确表达”层，而不只是几何连通层。
- 2026-06-15 layout electrical semantics 汇总增强：
  - 增强 `tools/sky130_adapter/summarize_layout_electrical_semantics.py`，让它把以下证据统一进一份结构化语义报告：
    - Magic A/B extraction summary；
    - 简化 GDS VDD/VSS trace；
    - corrected raw MAGICAL route terminal scan；
    - `vinn/vinp` route-text pin coordinate override A/B。
  - 重新生成：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
  - 新增/强化 issue codes：
    - `raw_route_terminal_scan_clean_but_magic_vdd_vss_equiv`
    - `pin_coord_override_resolves_signal_equiv_only`
  - 当前语义报告的关键组合证据：
    - baseline 简化 GDS trace 中 VDD/VSS 连通依赖 `diff`；
    - 有些变体简化 trace 找不到 VDD/VSS path，但 Magic 仍报告 short；
    - 全局删除 `diff` 后 extracted MOS 数量为 0，但 Magic 仍合并 VDD/VSS；
    - corrected raw route terminal scan：`instance_count=52`，`fail_count=0`；
    - `vinn/vinp` pin coordinate override 能消除 `vinn/vinp` equivalence，但 `vdda/gnda` equivalence 仍存在。
  - 当前判断：
    - `vinn/vinp` 是独立的 pin coordinate semantic bug，已有修复方向。
    - `vdda/gnda` 不是单个 raw-route MOS terminal short 能解释的问题；下一步应专门检查 Sky130/Magic 对顶层电源地 pin、tap/body、substrate/well 的抽取语义，以及 `.ext` 中 `equiv "vdda" "gnda"` 的生成路径。
    - Harness 应把这个组合判断作为“原因归因证据”，避免把所有 LVS failure 都归到 routing short。
- 2026-06-15 最小电源地语义实验：
  - 新增最小 Magic-native 实验目录：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/minimal_power_semantics/`
  - 实验目的：
    - 不经过 MAGICAL/AnalogGym 大图，只用同一套 Sky130A/Magic 环境直接画最小 `vdda/gnda` pin、psub tap、nwell tap，判断 Magic 是否会天然把电源地合并。
  - 已跑 4 个变体：
    - `baseline_m1_pins`：两个分离 met1 pin，`vdda/gnda` 不等价。
    - `gnda_psub_tap`：加入 p-substrate contact，本身不导致 `vdda/gnda` 等价。
    - `gnda_psub_vdda_nwell_taps`：加入 p-substrate tap 与 nwell tap，本身不导致 `vdda/gnda` 等价。
    - `gnda_psub_vdda_nwell_taps_with_li_mcon`：加入更接近 Sky130 实际连接栈的 `locali + mcon + met1`，Magic `.ext` 中 substrate 落在 `gnda`，`vdda` 保持独立，只有寄生电容 `C0 vdda gnda`，无 `equiv "vdda" "gnda"`。
  - 新增结构化汇总工具：
    - `tools/sky130_adapter/summarize_minimal_power_semantics.py`
    - `tools/sky130_adapter/test_summarize_minimal_power_semantics.py`
  - 生成汇总：
    - `generated/analoggym_adapter_audits/amp_dfcfc2/minimal_power_semantics/summary.json`
    - `status=pass`
    - `issue_codes=["minimal_power_ground_semantics_clean"]`
  - 当前判断：
    - Sky130A/Magic 对最小合法 `psub->gnda`、`nwell->vdda` tap 结构不会天然误判成电源地短路。
    - DFCFC2 的 `equiv "vdda" "gnda"` 更可能来自 DFCFC2/MAGICAL 生成版图中的组合语义：top pin label/pin shape、shared active/diff、tap/body/well domain、或者 adapter 生成的某类不规范 geometry。
    - 下一步应把最小实验从“合法 tap baseline”扩展到“模拟 DFCFC2 的异常组合”：例如共享/重叠 pin shape、跨 body domain 的 active/diff + li1 路径、或把电源地 label 放到可疑层/可疑几何上，逐步逼近 Magic `.ext equiv` 的触发条件。
  - 补充 expected-fail 控制实验：
    - 新增 `label_collision_same_m1`：故意把 `vdda` 和 `gnda` 两个 label/port 放在同一块 `met1` 几何上。
    - Magic log 明确提示：
      - `Exactly one label may be present under the cursor box.`
      - `Warning: Ports "gnda" and "vdda" are electrically shorted.`
    - `.ext` 中出现：
      - `equiv "gnda" "vdda"`
    - 该 case 作为 `xfail` 纳入 `minimal_power_semantics/summary.json`，summary 仍为 `status=pass`，表示“合法 baseline 干净，故意碰撞 case 能复现等价机制”。
  - 更新后的判断：
    - pin/label/port 与同一电气几何重叠，是 Magic 生成 `equiv` 的可复现最小机制。
    - 下一步应回查 DFCFC2 里 `vdda/gnda` 的 pin label、pin purpose shape、underlying drawing geometry 是否存在类似同几何碰撞，或者是否通过 adapter 增加的 pin shape 把两者桥接。
  - 2026-06-16 DFCFC2 power pin 几何审计补充：
    - 新增诊断工具：
      - `tools/sky130_adapter/diagnose_power_pin_geometry.py`
      - `tools/sky130_adapter/test_diagnose_power_pin_geometry.py`
    - 该工具专门检查一对电源/地 pin 的：
      - `ioPin` box 是否重叠；
      - Sky130 label TEXT 坐标是否共用；
      - pin-purpose boundary 是否重叠；
      - 同 routing layer 的 drawing geometry 是否重叠。
    - 已对三个 DFCFC2 代表性候选 GDS 运行：
      - `default_vars_mos_only_expand_nf_keep_multi`
      - `default_vars_mos_only_preserve_no_selfsym_net31_probe`
      - `default_vars_mim_proxy`
    - 三个报告均为 `status=pass`、`issue_codes=["power_pin_geometry_clean"]`。
    - 代表性报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/power_pin_geometry_audit/default_expand_nf_keep_multi_power_pin_geometry.json`
    - 已把该证据接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
    - 新增 issue code：
      - `power_pin_geometry_clean_but_magic_vdd_vss_equiv`
    - 当前判断：
      - DFCFC2 的 `vdda/gnda` 不像 `vinn/vinp` 一样由顶层 pin box/label/同层导体直接重叠触发。
      - Magic 仍报告 `vdda/gnda` equivalence，因此下一层根因更可能在 body/well/substrate extraction semantics，或由 active/tap/well 组合语义导致的衬底域坍塌。
      - Harness 后续应避免把该问题泛化为“电源 pin 画重了”，而应进入 body/tap/substrate 语义排查分支。
    - 验证：
      - `python3 tools/sky130_adapter/test_diagnose_power_pin_geometry.py` -> OK，2 tests。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，5 tests。
      - `python3 -m py_compile tools/sky130_adapter/summarize_layout_electrical_semantics.py tools/sky130_adapter/diagnose_power_pin_geometry.py` -> OK。
  - 2026-06-16 局部 active bridge A/B 补充：
    - 背景：
      - `psub_substrate_geometry_diagnosis.json` 的简化路径显示，`psub` 从 `gnda` 出发后会经由 `M24/M25/M7` 附近的 `diff/licon1/li1` 路径碰到 `vdda/vout` 相关区域。
      - 为判断这是不是唯一触发点，做了局部删层 A/B。
    - 新增局部变体目录：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/local_active_bridge_ab/`
    - 删除区域：
      - `region = 3000 3300 10000 3900`
    - 删除层：
      - `delete_bridge_li1`：局部删除 `li1.drawing`，`masked_count=17`
      - `delete_bridge_licon1`：局部删除 `licon1.drawing`，`masked_count=20`
      - `delete_bridge_diff`：局部删除 `diff.drawing`，`masked_count=3`
    - 重要修正：
      - 第一次 local A/B manifest 把 cell 写成 `Leung_DFCFC2_Pin_3`，Magic 实际读到的顶层是 `Leung_DFCFC2_Pin_3_flat`，导致空 cell 假阴性。
      - 已修正 manifest 的 `cell=Leung_DFCFC2_Pin_3_flat` 并重新运行。
    - 结果：
      - `baseline`、`delete_bridge_li1`、`delete_bridge_licon1`、`delete_bridge_diff` 均仍有 `ext_has_vdd_vss_equiv=true`。
      - 汇总文件：
        - `generated/analoggym_adapter_audits/amp_dfcfc2/local_active_bridge_ab/extract_runs/ab_summary.json`
      - `issue_codes=["vdda_gnda_short_persists_in_all_cases", "vdda_gnda_short_persists_in_clean_cases"]`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `tools/sky130_adapter/build_harness_decision.py`
    - 新增总诊断 issue code：
      - `local_active_bridge_mask_does_not_resolve_vdd_vss_equiv`
    - 新增 Harness 推荐动作：
      - `audit_global_magic_equiv_and_substrate_semantics`
    - 当前判断：
      - 可疑 psub-to-vdd trace 上的那一小段 `LI/LICON/DIFF` 不是唯一根因；删除它不能解除 Magic 的 `vdda/gnda` 等价。
      - 结合“顶层电源 pin 几何干净”和“全局删除 diff 后 Magic 仍短”，下一步更应查 Magic `.ext equiv` 的全局触发机制：label/port 命名、非局部金属或抽取 setup 语义、以及 substrate/well 域如何被命名和合并。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，6 tests。
      - `python3 tools/sky130_adapter/test_build_harness_decision.py` -> OK，22 tests。
  - 2026-06-16 Magic `.ext` 命名 probe 补充：
    - 新增工具：
      - `tools/sky130_adapter/summarize_magic_ext_naming_probes.py`
      - `tools/sky130_adapter/test_summarize_magic_ext_naming_probes.py`
    - 对比对象：
      - `no_pin_extract_probe`
      - `label_only_extract_probe`
      - `default_vars_mos_only_expand_nf_keep_multi_full_pipeline`
    - 结果：
      - `no_pin`：无 port、无 `vdda/gnda equiv`，substrate 名为匿名 `w_n115_n75#`。
      - `label_only`：无 port，但出现 `equiv "gnda" "vdda"`，substrate 被命名为 `gnda`。
      - `pinned`：有 port，并出现 `equiv "vdda" "gnda"`。
    - 生成：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/ext_naming_probe_summary.json`
    - 新增 issue code：
      - `label_only_reveals_anonymous_vdd_vss_equiv`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `tools/sky130_adapter/build_harness_decision.py`
    - 当前判断：
      - pin-purpose geometry 不是暴露 `vdda/gnda` 等价的必要条件；仅 label 就能把匿名坍塌域命名出来。
      - 因此 label 更像是“揭示已有匿名电气域坍塌”，而不是单独制造短路。
      - 下一步应审计 no-pin 状态下匿名 substrate/electrical domain 的几何组成，尤其是匿名域为什么同时承载后续 `gnda/vdda` label。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_magic_ext_naming_probes.py` -> OK，1 test。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，7 tests。
      - `python3 tools/sky130_adapter/test_build_harness_decision.py` -> OK，22 tests。
  - 2026-06-16 Magic `.ext` substrate domain membership 补充：
    - 背景：
      - 上一步已经证明 label-only 能把 no-pin 状态下的匿名坍塌域命名为 `gnda/vdda` 等价。
      - 本次继续向下检查：no-pin 的匿名 substrate/domain 本身是否只是 body 域，还是已经碰到了 MOS 非 body 端子。
    - 新增工具：
      - `tools/sky130_adapter/summarize_magic_ext_domain_membership.py`
      - `tools/sky130_adapter/test_summarize_magic_ext_domain_membership.py`
    - 生成报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/no_pin_domain_membership_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/label_only_domain_membership_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/pinned_domain_membership_summary.json`
    - no-pin 关键结果：
      - `domain_net="w_n115_n75#"`
      - `device_count=52`
      - `devices_touching_domain=52`
      - `terminal_role_counts={"S":52, "G":10, "B":30, "D":30}`
      - `issue_codes=["substrate_domain_touches_non_body_terminals", "substrate_domain_touches_gate_terminals"]`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `tools/sky130_adapter/build_harness_decision.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_expand_nf_keep_multi_full_pipeline/harness_decision.json`
    - 当前判断：
      - no-pin 的匿名 substrate 域并不是纯 body 域；它已经大量出现在 MOS 的 source/drain，并且出现在 gate。
      - 因此当前主因不能再只归为“端口标签写错”或“顶层 pin 几何碰撞”；更像是器件/active/body/well/substrate 语义在 Magic 抽取前后已经坍塌。
      - 下一步应把这些 `.ext` 设备坐标反向映射到源 MOS 实例和 GDS 层/PCell 生成逻辑，定位哪些器件或哪类布局生成规则把 substrate 域带到了非 body 端子。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_magic_ext_domain_membership.py` -> OK，1 test。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，8 tests。
      - `python3 tools/sky130_adapter/test_build_harness_decision.py` -> OK，22 tests。
  - 2026-06-16 Magic `.ext` domain offender 源实例反查补充：
    - 背景：
      - 上一步已经证明 no-pin 匿名 substrate/domain `w_n115_n75#` 已经碰到 MOS 的 source/drain/gate/body。
      - 本次继续把这些 `.ext` 设备按 line number 反查回 `diagnose_extracted_device_mapping.py` 的源 MOS 映射结果，定位具体源实例。
    - 新增工具：
      - `tools/sky130_adapter/summarize_magic_ext_domain_offenders.py`
      - `tools/sky130_adapter/test_summarize_magic_ext_domain_offenders.py`
    - 生成报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/no_pin_extracted_device_mapping.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/no_pin_domain_offenders_summary.json`
    - 关键结果：
      - `touching_device_count=52`
      - `mapped_touching_device_count=33`
      - `unmapped_touching_device_count=19`
      - top offenders：
        - `M8_nf1_0`：`source_terminals=["dm_2","vinn","net31","net31"]`，`terminal_role_counts={"S":4,"G":2,"B":3,"D":3}`
        - `M9_nf1_0`：`source_terminals=["net063","vinp","net31","net31"]`，`terminal_role_counts={"S":4,"G":2,"B":3,"D":3}`
      - 新增 issue codes：
        - `domain_offenders_mapped_to_source_instances`
        - `domain_gate_touch_mapped_to_source_instances`
        - `domain_touch_has_unmapped_extracted_devices`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `tools/sky130_adapter/build_harness_decision.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/default_vars_mos_only_expand_nf_keep_multi_full_pipeline/harness_decision.json`
    - 当前判断：
      - 可疑域不再只是匿名全局坍塌，而是已经能定位到源 MOS 实例，尤其是 `M8/M9` 输入对附近。
      - `M8/M9` 的源/体为 `net31`，gate 分别为 `vinn/vinp`，但 Magic no-pin 抽取中匿名 substrate/domain 同时碰到其 gate/source/drain/body，说明下一步应重点检查这类 PCell/扩散/多指展开/端子语义。
      - 仍有 19 个 domain-touching `.ext` 器件未映射回源实例，说明当前坐标/box 反查还不完备；后续修复前应继续提高映射覆盖率，避免漏掉真正首因。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_magic_ext_domain_offenders.py` -> OK，1 test。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，9 tests。
  - 2026-06-16 MAGICAL signal path 与源网表端子反查补充：
    - 背景：
      - 上一步已把 no-pin 匿名 substrate/domain 的主要 offenders 定位到 `M8/M9` 输入对附近。
      - 本次继续检查 MAGICAL 日志中的 `signal path` 是否把这些源实例的不同端子/net 放进同一条路径，作为定位 PCell/端子语义的辅助证据。
    - 新增工具：
      - `tools/sky130_adapter/summarize_magical_signal_path_pins.py`
      - `tools/sky130_adapter/test_summarize_magical_signal_path_pins.py`
    - 生成报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/m8_m9_signal_path_pin_summary.json`
    - 关键结果：
      - `signal_path_count=68`
      - `mixed_signal_path_count=68`
      - `unresolved_pin_ref_count=0`
      - 聚焦实例：`M8_nf1_0`、`M8_nf1_1`、`M9_nf1_0`、`M9_nf1_1`
      - `M8/M9` 相关路径示例：
        - `M4 S=vdda -> M4 D=net31 -> M8 S=net31 -> M8 D=dm_2 -> M20 D=dm_2 -> M20 S=gnda`
        - `M4 S=vdda -> M4 D=net31 -> M9 S=net31 -> M9 D=net063 -> M21 D=net063 -> M21 S=gnda`
      - observation codes：
        - `magical_signal_path_mixes_source_nets`
        - `magical_signal_path_focuses_domain_offenders`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
    - 当前判断：
      - MAGICAL `signal path` 很可能表达的是模拟电流路径/约束意图，不等价于最终电气短接，因此本次只作为 `observations` 记录，不加入 Harness blocking reasons。
      - 但它进一步说明 `M8/M9` 位于 `vdda/net31/dm_2或net063/gnda` 的跨网络路径中，和 `.ext` domain offender 结果方向一致。
      - 下一步应检查这些路径如何进入 PCell/布局生成/端子 pin box/扩散与 body/well 语义，避免把“约束路径”误画成“电气连通域”。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_magical_signal_path_pins.py` -> OK，2 tests。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，10 tests。
  - 2026-06-16 M8/M9 局部 PCell/端子语义继续下钻：
    - 背景：
      - 上一步 signal path 只说明 M8/M9 位于跨网络模拟路径中，不能直接当作短路证明。
      - 本次继续检查 M8/M9 的实际 Sky130 GDS 几何：active/poly/nwell/implant、多指扩散 bridge、nwell body domain、tap/body connectivity。
    - 复用/生成报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/m8_m9_mos_layer_coverage_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/m8_m9_nwell_body_domains_summary.json`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/m8_m9_tap_body_connections_summary.json`
    - 关键结果：
      - `diagnose_mos_layer_coverage.py`：`status=pass`
        - M8/M9 active 区域为 PFET 所需的 `nwell=True`、`psdm=True`、`nsdm=False`。
        - 未发现 `multifinger_diffusion_terminal_bridge`。
      - `diagnose_nwell_body_domains.py`：`status=pass`
        - M8/M9 各自落在 body net 为 `net31` 的 nwell component 中。
        - 未发现 PMOS nwell component 合并多个 body domain。
      - `diagnose_tap_body_connections.py`：顶层 `status=pass`，但出现 observation：
        - `active_dependent_tap_overreach`
        - M8/M9 的 full connectivity 下 tap component 会触达 `dm_1/gnda/net54/net56/vdda/vinn/vinp/vout/voutn` 等多个 pin-purpose nets。
        - 去掉 `diff.drawing` 后，M8/M9 tap/body 只剩 `net31`，无额外 pin-purpose nets。
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
      - 新增 observation：
        - `tap_body_active_dependent_overreach`
    - 当前判断：
      - 低级 layer/remap 错误可能性下降：M8/M9 的 PFET active/nwell/implant 基本正常。
      - 简单 nwell body domain 合并可能性下降：M8/M9 没有被检测到和其他 PMOS body net 合并在同一个 nwell component。
      - 新的更强方向是：active/diff 参与后，tap/body component 过度触达多个 pin-purpose nets；这与 Magic `.ext` 中匿名 domain 触到 S/D/G/B 的现象一致。
      - 下一步应检查 `diff.drawing` 为什么会成为 tap/body 到多个 pin-purpose net 的桥，尤其是 pin-purpose shape 是否过宽、diff/tap 分离是否不足，或简化 GDS connectivity 是否仍比 Magic 抽取更粗。
    - 验证：
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，11 tests。
  - 2026-06-16 M8/M9 tap-overreach 路径级追踪：
    - 背景：
      - 上一步证明 M8/M9 的 tap/body component 在 full connectivity 下会触达多个 pin-purpose nets，且 no-diff 后恢复为 `net31`。
      - 本次继续做路径级追踪，明确 full connectivity 中从 M8/M9 tap 到 `vdda/gnda/vinn/vinp` 的路径到底经过哪些层。
    - 新增工具：
      - `tools/sky130_adapter/trace_tap_overreach_paths.py`
      - `tools/sky130_adapter/test_trace_tap_overreach_paths.py`
    - 生成报告：
      - `generated/analoggym_adapter_audits/amp_dfcfc2/m8_m9_tap_overreach_paths.json`
    - 关键结果：
      - `status=warn`
      - `issue_codes=["tap_overreach_paths_diff_dependent"]`
      - `diff_dependent_path_count=16`
      - 4 个聚焦实例：`M8_nf1_0`、`M8_nf1_1`、`M9_nf1_0`、`M9_nf1_1`
      - 4 个目标 pin：`vdda`、`gnda`、`vinn`、`vinp`
      - 所有 16 条路径在 full graph 中 connected，在 no-diff graph 中断开。
      - 典型路径片段：
        - `tap.drawing -> licon1.drawing -> li1.drawing -> licon1.drawing -> diff.drawing -> licon1.drawing -> li1.drawing -> ... -> pin`
    - 已接入：
      - `tools/sky130_adapter/summarize_layout_electrical_semantics.py`
      - `generated/analoggym_adapter_audits/amp_dfcfc2/global_ab_layers/extract_runs/layout_electrical_semantics_summary.json`
      - 新增 observation：
        - `tap_overreach_paths_diff_dependent`
    - 当前判断：
      - 路径级证据证明 M8/M9 tap 到额外 pin nets 的 overreach 完全依赖 `diff.drawing`。
      - 但这不能单独证明真实电气短路，因为简化 GDS tracer 会把 diffusion 当几何导体，可能过度连接 MOS source/drain 区域。
      - 不能简单忽略该证据的原因是 Magic `.ext` 也在 no-pin extraction 中报告匿名 domain 触到 M8/M9 相关区域的 S/D/G/B。
      - 下一步应做 Magic 对照层面的最小 A/B：局部 mask M8/M9 相关 diff 或相关 pin-purpose route，观察 `.ext` 中 `w_n115_n75#` 是否仍触到 gate/source/drain/body，从而区分“简化 tracer 过粗”与“Magic 抽取也真实坍塌”。
  - 2026-06-16 M8/M9 Magic-level focused A/B：
    - 已完成局部 Magic 抽取 A/B，而不是只看简化 GDS tracer。
    - 关键 variants：
      - `delete_m8_m9_diff`
      - `delete_m8_m9_tap`
      - `delete_m8_m9_contacts_metal`
      - `delete_m8_m9_diff_tap_poly`
    - 重要校正：
      - 第一次 manifest 使用 `cell=Leung_DFCFC2_Pin_3`，但 GDS 顶层为 `Leung_DFCFC2_Pin_3_flat`，导致 Magic 读空 cell 并出现假 `pass`。
      - 修正 cell 后重新运行，所有 variant 仍保留 `vdda/gnda` 等价。
    - 关键结果：
      - baseline domain-touching device count 为 `52`。
      - `delete_m8_m9_diff` 降为 `41`。
      - `delete_m8_m9_contacts_metal` 降为 `46`。
      - `delete_m8_m9_tap` 仍为 `52`。
      - 局部删除可移除 `M8_nf1_0`、`M8_nf1_1`、`M9_nf1_0`、`M9_nf1_1` 等 offender，但无法解除整体 `vdda/gnda` short。
    - 已接入 Harness：
      - issue code：`focused_device_region_mask_reduces_domain_offenders_but_short_persists`
      - recommended action：`audit_repeated_body_tap_diff_generation_pattern`
    - 当前判断：
      - `M8/M9` 是真实贡献者，但不是唯一根因。
      - 问题更像一类重复出现的 body/tap/diff 生成或抽取语义模式；后续应检查剩余 offender 的共同结构。
    - SMC 控制组建议：
      - 本地 AnalogGym 中 `Fan_SMC_Pin_3` 为 24 MOS + 1 电容 + 1 电流源，端口包括 `gnda/vdda/vinn/vinp/vout`。
      - 它比 DFCFC2 简单，但仍保留 `M8/M9/net31` 类结构，适合作为下一条中等复杂度控制 case。
    - 验证：
      - `python3 tools/sky130_adapter/test_trace_tap_overreach_paths.py` -> OK，2 tests。
      - `python3 tools/sky130_adapter/test_summarize_layout_electrical_semantics.py` -> OK，12 tests。

### 2026-06-18 V2 / DFCFC2 B1+T003 containment + T004 LVS Normalization

- 问题：DFCFC2 的 vdda/gnda (B1) 和 vinn/vinp (T003) 两个 equiv 已通过 adapter-side containment 清除，但 LVS 仍不通过 — 诊断从"是否有短路"推进到"拓扑为什么不匹配"。
- B1 containment (vdda/gnda 电源域桥接)：
  - 方法：对 sky130.tap_split.gds 应用 mask_gds_layers_in_region.py — 删除 M5(72/20) 在 y=-2000..1000 区域的 51 polygons
  - 结果：vdda/gnda equiv 消失 ✅
  - Issue code: `magical_m6_to_sky130_m5_power_domain_bridge`
  - 状态: `contained_but_architecture_fix_pending`（adapter-side M5 删除，不是架构修复）
  - 架构修复方向：MAGICAL router 不应在同一个 top-metal 层同时布线 vdda 和 gnda，或 remap 应将 M6 拆到不同 Sky130 层
- T003 containment (vinn/vinp 差分输入等价)：
  - 方法：排除 vinn 自动标签，以 +400nm X 偏移手动添加 vinn TEXT
  - 结果：vinn/vinp equiv 消失 ✅
  - Issue code: `differential_input_vinn_vinp_label_overlap`
  - 状态: `contained_by_label_offset`（label 偏移，不是架构修复）
  - 架构修复方向：MAGICAL router 应为每个 top-level 端口提供独立的 ioPin 访问盒
- T004 B1+coord_override 合并方案：
  - 新增方法：B1 M5 删除 + route.gds 坐标覆盖 vinn/vinp label
  - 结果：首次实现 DFCFC2 的 **6-port 提取**（gnda vdda vinn vinp vout Ib），0 equiv，0 DRC，52 MOS
  - 关键限制：route.gds 中 TEXT 坐标 (8400,15600)/(11600,15600) 在 remap 后的 Sky130 GDS 中不对应实际 M1 金属 → vinn/vinp 在提取中面积=0，实际金属使用匿名 net 名
  - 路径：`global_ab_layers_metal/Leung_DFCFC2_Pin_3.b1_coord_override.pinned_shapes.gds`
  - 提取：`extract_runs/b1_coord_override_shapes/`
- T004 LVS Normalization 诊断：
  - 使用 b1_vinn_containment 提取（5 端口，vinp 正确连接），对齐 cell 名和端口后运行 Netgen
  - 结果：**Netlists do not match.** Source 19 nets → 13p+13n, Extracted 30 nets → 15p+15n after merge
  - 根因分为 4 层：
    1. **RC1 衬底/阱拓扑**：提取 nfet bulk→`a_n215_n215#`(psub)，源用 `gnda`/`net31`；pfet bulk 模型也不同
    2. **RC2 网表碎片化**：Magic 提取生成 30 个匿名网段 vs 源 19 个逻辑网；M5 电源网格大幅碎片化
    3. **RC3 并行合并失败**：源 26 对全合并→26 器件；提取仅 22 对合并→30 器件，8 个孤立
    4. **RC4 规模效应**：inverter (2 器件) LVS✅，DFCFC2 (52 器件) 的复杂度暴露工具链瓶颈
  - 对比：inverter LVS 通过（cell 名不同但拓扑匹配）；DFCFC2 同样的 `sky130A_setup.tcl` 无法处理
  - 产物：
    - LVS 诊断 JSON：`global_ab_layers_metal/lvs_normalization_diagnosis.json`
    - Harness 决策：`global_ab_layers_metal/harness_decision_containment.json`
    - LVS 网表和对齐：`extract_runs/b1_vinn_containment/lvs_t004/`
- 后续动作 (T005 建议)：
  1. 衬底 tap 审计：验证 psub↔gnda 和 nwell↔vdda 连接是否存在于 DFCFC2 布局
  2. Magic 提取调优：实验 ext2spice 选项减少大电路网表碎片化
  3. 源网表衬底建模：修改 source_to_connectivity 显式建模 psub/nwell 网
  4. 自定义 Netgen setup：为 DFCFC2 写专用的 equate 规则
  5. 替代 LVS 交叉验证：尝试图同构方法或手动拓扑验证
- 状态：containment_done_lvs_diagnosed

### 2026-06-18 SMC / vout-power dual-mode short 诊断结论

- 问题：SMC (Fan_SMC_Pin_3) MAGICAL P&R 完成后，Magic 提取显示 `equiv "vout" "vdda"` + `equiv "vout" "gnda"`，提取 subckt 仅剩 3 端口 (vinn vinp vout)。
- A/B 实验：
  - 全局删除 M5 (72/20, 1520 polygons): gnda-vout equiv 消失 ✅，vdda-vout 仍存在
  - 全局删除 M4/M3/M2: equiv pattern 变化但未消失
  - **删除所有金属层 (M1-M5 + vias, ~13000 polygons): vdda-vout equiv 仍然存在**
- 结论：SMC 短路有两层：
  1. **gnda-vout**: 通过 M5 电源网格（B1-class adapter-side containment，可修复）
  2. **vdda-vout**: 通过 device body/well/substrate（与 DFCFC2 body domain collapse 同类，需 MAGICAL PCell/wellgen 修复）
- 与 DFCFC2 的关键差异：
  - DFCFC2: vdda/gnda 直接短路；vinn/vinp label 重叠；6 端口 (含 Ib)
  - SMC: vout 作为中间节点短路两个电源轨；vinn/vinp 天然分离（li1 层不同 box）；5 端口
- 这验证了 SMC 作为控制组的价值：不同电路规模产生不同的短路拓扑，但 body/well/substrate collapse 是一致的深层问题
- 产物：
  - `fan_smc_pin_3/magical_case/sky130_pipeline/extract/` (baseline)
  - `fan_smc_pin_3/magical_case/sky130_pipeline/extract_delete_m5/` (M5 deleted)
  - `fan_smc_pin_3/magical_case/sky130_pipeline/extract_del_metals/` (all metals deleted)
- 状态：diagnosed_dual_mode

### 2026-06-18 SMC-09 / C0 removal diagnostic-only 结果

- 问题：为了判断 SMC 的 `cfmom_2t` 电容 C0 是否是 `vout` 被卷入 substrate/equiv 的必要条件，执行 no-C0 诊断实验。
- 约束：
  - 该实验为 `diagnostic_only`，不是源网表修复。
  - 不能把删除 C0 说成最终架构修复。
- 产物：
  - no-C0 netlist：`fan_smc_pin_3/magical_case/smc09_no_c0/fan_smc_pin_3_no_c0.sp`
  - MAGICAL log：`fan_smc_pin_3/magical_case/smc09_no_c0/run_magical.log`
  - route GDS：`fan_smc_pin_3/magical_case/smc09_no_c0/fan_smc_pin_3.route.gds`
  - extraction：`fan_smc_pin_3/magical_case/smc09_no_c0/sky130_pipeline/extract/fan_smc_pin_3_flat.ext`
- 结果：
  - MAGICAL P&R 完成并写出 `route.gds`。
  - no-C0 Magic extraction 显示 `substrate "vdda"` 和 `equiv "vdda" "gnda"`。
  - no-C0 extracted SPICE 仍有 24 个 MOS。
  - 与 baseline-with-C0 的 `substrate "vout"`、`equiv "vout" "vdda"`、`equiv "vout" "gnda"` 相比，短路形态发生变化。
- 当前判断：
  - C0 不是 SMC 中电气域等价出现的必要条件，因为去掉 C0 后仍有 `vdda/gnda` 等价。
  - 但当前证据还不能证明 no-C0 的 `vdda/gnda` 是纯 M5/B1-class 短路；必须继续做 no-C0 M5/all-metals A/B。
- 下一步：
  - 在 `smc09_no_c0` 隔离分支中删除 M5 后重抽取。
  - 删除所有 metals/vias 后重抽取。
  - 根据 `equiv "vdda" "gnda"` 消失或保留，判断 no-C0 短路是 metal-mediated 还是 body/well/substrate-mediated。

### 2026-06-18 SMC-10 / no-C0 M5/all-metals A/B 结果

- 问题：SMC-09 去掉 C0 后仍有 `equiv "vdda" "gnda"`，需要判断它是 M5 金属短路还是仍有 body/well/substrate 路径。
- 产物：
  - no-C0 baseline extraction：`fan_smc_pin_3/magical_case/smc09_no_c0/sky130_pipeline/extract/fan_smc_pin_3_flat.ext`
  - no-C0 delete-M5 extraction：`fan_smc_pin_3/magical_case/smc09_no_c0/sky130_pipeline/extract_smc09_M5/fan_smc_pin_3_flat.ext`
  - no-C0 delete-all-metals extraction：`fan_smc_pin_3/magical_case/smc09_no_c0/sky130_pipeline/extract_smc09_all_metals/fan_smc_pin_3_flat.ext`
- 结果：
  - no-C0 baseline：`substrate "vdda"`，`equiv "vdda" "gnda"`，24 MOS。
  - no-C0 delete M5：无 `equiv`，substrate 为匿名网，24 MOS。
  - no-C0 delete all metals：无 `equiv`，substrate 为匿名网，24 MOS。
- 当前判断：
  - 在 no-C0 诊断分支中，剩余 `vdda/gnda` 等价是 M5-mediated / B1-class。
  - 这不代表原始带 C0 的 SMC 已修复。
  - 这不代表删除 C0 是可接受的源网表修复。
- 下一步：
  - 允许在 no-C0 布局上做 targeted B1 M5 containment，并继续 DRC/PEX/LVS。
  - 该结果必须标记为 `no-C0 diagnostic control candidate`，不能宣称原始 AnalogGym SMC 成功。

### 2026-06-18 SMC-11 / no-C0 B1 containment DRC/PEX/LVS 结果

- 问题：no-C0 分支 M5/all-metals A/B 确认 `vdda/gnda` 是 M5-mediated 后，做 targeted B1 containment 并跑完整后端。
- 产物：
  - B1 GDS：`smc09_no_c0/sky130_pipeline/fan_smc_pin_3_no_c0.b1.pinned_shapes.gds`（118 M5 polygons 删除）
  - Extraction：`smc09_no_c0/sky130_pipeline/extract_b1/fan_smc_pin_3_flat.ext`
  - Formal evidence：`extract_b1/summary/`（sample_record.json, harness_decision.json, parasitic_summary.json）
  - LVS：`extract_b1/lvs/`（Netgen output）
- 结果：
  - DRC=0 ✅，0 equiv ✅，5/5 ports ✅，24 devices ✅，351 PEX caps / 51.6 fF
  - LVS：24=24 devices matched ✅，18 vs 39 nets MISMATCH ❌
  - Harness：`reject_pipeline_artifact`（5 blocking reasons）
- 当前判断：
  - no-C0+B1 诊断候选已达成 equiv 清零 + 全端口 + 正确器件数。
  - LVS 失败原因从 equiv 转移到 RC2 网表碎片化（18 vs 39 nets, ~2.2x ratio）。
- 状态：diagnostic_candidate_lvs_rc2

### 2026-06-18 SMC-12 / 跨电路 RC2 量化对比

- 问题：SMC 和 DFCFC2 都在 equiv 清零后 LVS 失败，需要量化 RC2 网表碎片化的跨电路一致性。
- 产物：
  - SMC no-C0+B1 device mapping：`smc09_no_c0/sky130_pipeline/smc_no_c0_b1_device_mapping.json`
  - 23/24 mapped, 23 body mismatches, 88 terminal mismatches (~3.7/device)
  - LVS without parallel merge：same 18 vs 39 nets（topology mismatch confirmed real）
- 跨电路 RC2 对比：

| | DFCFC2 | SMC |
|---|--------|-----|
| Source nets | 19 | 18 |
| Extracted nets | 27 | 39 |
| Ratio (ext/src) | 1.4x | 2.2x |
| Terminal mismatches | 187 | 88 |
| Per-device mismatches | ~3.6 | ~3.7 |
| Devices | 52 | 24 |

- 当前判断：
  - 两个电路每器件 terminal mismatch 几乎相同（~3.6-3.7），说明 Magic 提取的网表碎片化程度与器件数成正比。
  - SMC 的 extracted/src ratio 更高（2.2x vs 1.4x），暗示 SMC 的相对碎片化更严重。
  - RC2 是跨电路的通用 blocking issue，不是单电路特定问题。
  - `ext2spice short` + substrate normalization 已是最激进的规范化策略，进一步的 LVS 改善需要：
    (a) Magic `ext2spice` 参数调优（hierarchical、global net declarations）
    (b) 自定义 Netgen setup（per-net equivalence rules based on device topology）
    (c) 或接受当前 LVS 级别为 MAGICAL-generated layout 的 inherent net fragmentation
- 状态：rc2_quantified_cross_circuit
