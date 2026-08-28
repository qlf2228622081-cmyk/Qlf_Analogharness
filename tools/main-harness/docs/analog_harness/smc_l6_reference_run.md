# SMC L6 参考闭环运行记录

本文记录 `tools/analog_harness/` 当前可复现的 SMC 参考闭环。它用于后续扩展 OTA、current mirror、comparator 前固定一条已知成功路径，避免把通用化开发和基础 flow bring-up 混在一起。

## 结论

- 参考设计：`SMCNR_SE_2st_AMP`
- 电路类型：`two_stage_amplifier`
- 参考候选：`generated/analog_harness/smcnr_se_2st_amp/cand_0004`
- 配置入口：`tools/analog_harness/configs/smcnr_se_2st_amp.yaml`
- 闭合等级：`L6_post_layout_pvt`
- reward：`0.41528576303717823`
- `redesign_request`：`None`
- 验证范围：`mos_only_projection`

这条记录证明 MOS-only projection 路径已经能完成 pre-layout simulation、MAGICAL placement/routing、Sky130 GDS remap、pin label/shape 后处理、Magic DRC、Magic extraction、Netgen LVS、PEX summary、post-layout simulation 和 PVT simulation。

它不证明完整 passive-aware signoff。`xr0`/`xc0` 的 passive GDS 文件有生成，但 Magic 当前没有把它们识别成真实物理 passive device。`layout_passive_aware/passive_integrity_report.md` 中记录为 `unsupported`。

## 运行命令

宿主机需要设置 `SKY130A`，并且 Docker 需要可访问。Docker 负责 MAGICAL placement/routing；Magic、Netgen、ngspice 和 Sky130 PDK 仍然来自宿主机。

```bash
env SKY130A=/path/to/sky130A \
python3 -m tools.analog_harness.cli run \
  --config tools/analog_harness/configs/smcnr_se_2st_amp.yaml \
  --max-candidates 1 \
  --layout-budget 1
```

如果 Docker 未开启，layout 阶段可能报 `docker` 不可用。如果当前用户没有 Docker socket 权限，可能报 `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`。这类错误优先按运行环境处理，不应直接归因到 MAGICAL 或 Sky130 remap 逻辑。

## 成功标准

候选状态文件：

```text
generated/analog_harness/smcnr_se_2st_amp/cand_0004/state.json
```

关键字段应满足：

```text
pre_sim: pass
layout_verification: pass
passive_aware_lvs: unsupported
post_sim: pass
pvt_sim: pass
closure_level: L6_post_layout_pvt
reward: 0.41528576303717823
redesign_request: null
```

layout summary 中的关键结果：

```text
MAGICAL_RESULT: pass
GDS_REMAP_RESULT: pass
PIN_LABEL_RESULT: pass
PIN_SHAPE_RESULT: pass
DRC_COUNT: 0
CONNECTIVITY_LVS_MATCH: yes
NETGEN_EXIT_STATUS: 0
PEX_CAPS: 33
PEX_TOTAL_CAP_FF: 630.779 fF
PEX_OUTPUT_NODE: vout
```

PVT packet 中应看到 3 个角全部通过：

```text
pvt_passed_corners: 3
pvt_total_corners: 3
corners: tt_1v8_27C, ss_1v62_125C, ff_1v98_-25C
```

## 证据文件

- `generated/analog_harness/smcnr_se_2st_amp/cand_0004/state.json`
- `generated/analog_harness/smcnr_se_2st_amp/cand_0004/layout/summary.md`
- `generated/analog_harness/smcnr_se_2st_amp/cand_0004/layout/lvs_result_summary.md`
- `generated/analog_harness/smcnr_se_2st_amp/cand_0004/layout/pex_summary.md`
- `generated/analog_harness/smcnr_se_2st_amp/cand_0004/layout_passive_aware/passive_integrity_report.md`

## Passive-Aware 边界

`passive_integrity_report.md` 的当前结论是：

```text
Source passive devices: 2
Generated passive GDS files: 2
Extracted physical passive devices: 0
Extracted intentional passive devices: 0
Passive-related TBD remap layers: 13
Magic unknown layers: 2
```

因此，论文或报告里可以说当前 SMC 参考候选完成 MOS-only projection 的 L6 闭环，并记录了 passive-aware probe 的失败原因；不能说它已经完成真实 passive-aware LVS/PEX signoff。

## 后续扩展用途

这条 SMC 参考运行应作为 M1 基线：

- 后续 OTA/current mirror/comparator 的配置生成、仿真模板拆分、失败归因、repair policy，都应先保持 SMC 这条路径可回归。
- `knowledge_transfer/warm_start_bank.json` 和 `knowledge_transfer/proxy_feedback_dataset.jsonl` 保存的是优化经验，不应把整个 `generated/` 当源码提交。
- 归档记录保留 `circuit_kind=two_stage_amplifier`，并把当前 passive 证据缺口标为 `passive_aware_lvs:unsupported` 和 `passive_aware_not_proven`，供后续电路按类型筛选经验且不丢失验证边界。
- 新电路 bring-up 时应单独建立 `examples/<design>/`、配置或 `auto_config.yaml`、bring-up 文档和结果说明。
