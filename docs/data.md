# DFCFC2 Data

## canonical 寄生建模数据

位置：

```text
data/dfcfc2/modeling/
```

内容：

- `samples.jsonl`：95 条样本索引，一行一个 JSON。
- `samples/dfcfc2-0001..0095/state.json`：每条样本的 sizing / flow 状态。
- `samples/dfcfc2-0001..0095/pex.spice`：对应原始 PEX。
- `splits/all.txt`：95 个样本 ID。
- `splits/step300.txt`：来自 GRPO Step300 的 64 个样本 ID；这是 split，不是另一份重复数据。
- `checksums.sha256`：每个 `state.json` 和 `pex.spice` 的校验。

检查命令：

```bash
./tools/data inspect-dfcfc2
```

导出建模表：

```bash
./tools/data export-dfcfc2 --format csv --output runs/data-export
```

输出在 `runs/`，不会污染 canonical 数据。

## GRPO 输入与 L0-L6 证据

```text
data/dfcfc2/grpo/
data/dfcfc2/l0-l6/
```

- `data/dfcfc2/grpo/checkpoint-step300.pth`：师兄 Step300 checkpoint。
- `data/dfcfc2/grpo/pool100-export/`：100 个 GRPO sizing candidates。
- `data/dfcfc2/l0-l6/v12-step300-pool100-admission/`：已经跑通过的 admission 证据。
- `data/dfcfc2/l0-l6/portable-step300-pool100/`：后续从仓库内重新发起 L0-L6 的 portable 输入。

启动入口：

```bash
./tools/main-harness/bin/run-dfcfc2 --print-command --limit 1
```
