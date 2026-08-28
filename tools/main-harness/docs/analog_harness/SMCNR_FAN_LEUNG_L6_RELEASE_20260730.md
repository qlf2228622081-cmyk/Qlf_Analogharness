# SMCNR、Fan 和 Leung L6 发布说明

Last verified: 2026-07-30

本发布记录 Stage 2 route-connectivity repair 的最终代码和三套可复核候选。
候选 `state.json`、布局报告、仿真日志和 generated evidence 是结论的事实
来源。

## 发布结果

| 电路 | Candidate | Closure | DRC | Connectivity LVS | PEX | Post-layout nominal | PVT | Performance feasible |
| --- | --- | --- | ---: | --- | --- | --- | --- | --- |
| SMCNR_SE_2st_AMP | `generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/smcnr_se_2st_amp/cand_0001` | `L6_post_layout_pvt` | 0 | yes | 34 caps / 432.739 fF | pass | 3/3 | true |
| Fan_SMC_Pin_3 | `generated/analog_harness/stage2_route_connectivity_repair_v1/fan_smc/cand_0008` | `L6_post_layout_pvt` | 0 | yes | 115 caps / 520.847 fF | pass | 3/3 | false |
| Leung_NMCF_Pin_3 | `generated/analog_harness/stage2_route_connectivity_repair_v1/leung_nmcf/cand_0002` | `L6_post_layout_pvt` | 0 | yes | 115 caps / 232.137 fF | pass | 3/3 | false |

Fan 和 Leung 的 `performance_feasible=false` 表示 measurement contract
中的性能指标尚未全部达标，不是物理闭合失败。SMCNR 的
`performance_feasible=true` 只适用于当前探索性 measurement contract。
L6 不应被解释为所有原始芯片性能规格均已 signoff。

三套候选的 `layout/lvs_result_summary.md` 会保留 raw strict property
comparison 的 `FAIL` 文本；这是 MOS 参数/属性差异。物理闭合门采用未放宽
网络结构的 connectivity comparison，三套候选的
`CONNECTIVITY_LVS_MATCH=yes`、Netgen exit status 0，并且器件数和网络数
唯一匹配。详细解释见 `physical_closure_report.md`。

## 修复内容

原始 Fan 和 Leung routed extraction 从 source 的 24 MOS / 18 nets 坍缩到
21 MOS / 13 nets，而 place-only extraction 保留了 24 MOS。最终确认有两处
route-added geometry 缺陷：

1. 多指 diode-connected `GD` PCell 的 M1 直连跨过中间 source bus，错误地
   将 D/G/S 短接。现在使用局部 M2 dogleg，并在两端放置 VIA1。
2. 横向很宽的 power-pin shape 被直接用作 top-metal stack/router landing，
   可能跨接无关区域。现在只压缩横向宽总线；窄而高的纵向 rail 保持完整，
   继续作为 routing access。

源端 terminal、MOS 数量、Netgen 严格性和 net-equivalence 规则均未更改。

## Evidence 索引

- `generated/analog_harness/stage2_route_connectivity_repair_v1/root_cause_report.md`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/route_connectivity_audit.json`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/physical_closure_report.md`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/regression_report.md`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/completion_audit.md`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/reproduction_commands.md`
- `generated/analog_harness/stage2_route_connectivity_repair_v1/regression/final_v3/summary.json`

每个 candidate 目录均包含：

- `state.json` 和 `evidence.jsonl`；
- source/config、place/route/Sky130/pinned GDS 和网表；
- Magic DRC、Magic extraction、Netgen LVS、PEX 报告及日志；
- post-layout nominal 仿真输入与日志；
- post-layout PVT `corner_evidence.json` 和三个 corner 的输入/日志。

## 复现

从团队仓库分支检出后，准备 Sky130A、Magic、Netgen、ngspice、MAGICAL
Anaroute module 以及公开 AnalogGym benchmark：

```bash
export SKY130A=/path/to/sky130A
export ANALOG_BENCH_ROOT=/path/to/AnalogGym-benchmark-checkout
export MAGICAL_ANAROUTE_PYTHONPATH=/path/to/built/anaroute/module
```

Fan：

```bash
ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/reproduction/fan_smc \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/fan_smc_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/fan_smc_pin_3_cand_0006.source_state.json \
  --no-knowledge-archive
```

Leung：

```bash
ANALOG_HARNESS_RUNS_DIR=generated/analog_harness/reproduction/leung_nmcf \
ANALOG_HARNESS_SYMMETRY_WAIVERS=xm23:xm17,xm22:xm18,xm14:xm13 \
python3 -m tools.analog_harness.cli promote-source-candidate \
  --config tools/analog_harness/configs/leung_nmcf_pin_3_publication.yaml \
  --source-state tools/analog_harness/reproduction_inputs/leung_nmcf_pin_3_cand_0001.source_state.json \
  --no-knowledge-archive
```

SMCNR：

```bash
SKY130A="$SKY130A" python3 -m tools.analog_harness.cli regression \
  --manifest tools/analog_harness/configs/regression.yaml \
  --execute \
  --fresh-root generated/analog_harness/reproduction/smcnr \
  --design smc \
  --archive
```

所有复现均写入新目录，不覆盖本发布的权威 candidate evidence。

## Evidence boundary

当前验证范围严格为：

```text
mos_only_projection + hybrid passive overlay
```

本发布不证明 passive-inclusive full-GDS LVS，也不证明 native-passive
signoff。Sky130 layer remap 不能单独等同于 DRC/LVS signoff。

## 本发布未包含

- Stage 3 和 LDO 结果；
- Fan/Leung 的旧失败候选；
- geometry-bisection、minimal-repro 等大型中间诊断目录；
- 本地临时文件、缓存、PDK、Docker image 和外部 AnalogGym 仓库。

这些省略项不影响三套最终候选的 state、GDS、网表、DRC、LVS、PEX、
nominal 和 PVT 证据复核。
