# Current Mirror M3 最小闭环运行记录

## 结论

- 电路：`examples/current_mirror_sky130_try/current_mirror_magical.sp`
- 配置：`tools/analog_harness/configs/current_mirror_core.yaml`
- 参考候选：`generated/analog_harness/current_mirror_core/cand_0004`
- 测量合同：`current_mirror_dc_balance_v1`
- 闭合等级：`L6_post_layout_pvt`
- 验证范围：`mos_only_projection`

该候选完成 pre-layout ngspice、MAGICAL placement/routing、Magic DRC/提取、
Netgen connectivity LVS、PEX、post-layout ngspice 和 TT/SS/FF PVT。未使用
proxy fallback。

## 测量与反馈

电流镜不使用 OTA 的增益、GBW 和 phase margin。当前模板在固定输出合规
电压下测量参考支路估算电流、输出平衡误差、相对镜像误差、节点 headroom
和功耗。参考支路电流采用匹配 PMOS 支路条件下总电源电流的一半，适合作为
当前 4-MOS 自偏置核心的闭环 smoke metric，不等同于通用电流镜精密表征。

`cand_0002` 的 FF 功耗超过初始门限后，反馈被路由到 `sizing_optimizer`；
`cand_0003` 自动提高偏置电压并等比例缩小两支 PMOS，FF 功耗随尺寸变化而
下降，证明了“指标不足 -> 尺寸变化 -> 指标变化”的路径。最终 smoke 功耗
门限为 0.35 mW，并明确标记为本地接入门限，不是外部设计规格。

## 参考结果

| 项目 | 结果 |
| --- | ---: |
| DRC | 0 |
| Connectivity LVS | pass |
| PEX total capacitance | 6.79648 fF |
| TT mirror error | 5.4316% |
| Worst PVT mirror error | 6.9430% |
| Worst PVT balance error | 2.1123 uA |
| Minimum reference current | 10.6598 uA |
| Maximum power | 0.30927 mW |

## 归档

`cand_0004` 已进入
`generated/analog_harness/current_mirror_core/knowledge_transfer/warm_start_bank.json`。
失败候选保留诊断和反馈证据，但不会进入可复用 warm-start bank。

## 边界

- 当前结果是三角 PVT smoke closure，不是完整 signoff corner 集。
- LVS 范围是 MOS-only connectivity；本电路没有显式无源器件。
- 尚未加入输出电阻扫描、全 compliance sweep、Monte Carlo mismatch 或噪声。
  这些属于后续精化，不阻塞 harness 第三类电路主路径。
