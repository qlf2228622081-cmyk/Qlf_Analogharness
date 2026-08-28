# Environment

## 基础检查

```bash
./tools/doctor
```

它会检查：

- `tools/main-harness`
- `tools/analoggym-grpo`
- `tools/magical`
- DFCFC2 Step300 checkpoint SHA256
- `data/dfcfc2/modeling` 的 95 条 canonical 样本

## 本机环境文件

复制模板：

```bash
cp config/env.example config/local.env
```

填写：

```bash
export SKY130A=/path/to/sky130A
export PATH=/home/qlf/IOT/tools/runtime/bin:$PATH
export MAGIC_BIN=/home/qlf/IOT/tools/runtime/bin/magic
export NETGEN_BIN=netgen
export NGSPICE_BIN=ngspice
export MAGICAL_DOCKER_IMAGE=...
export MAGICAL_PEX_MAGIC_DOCKER_IMAGE=...
export MAGICAL_PEX_MAGIC_EXPECTED_IMAGE_ID=...
export MAGICAL_PEX_MAGIC_VERSION=8.3.637
```

`config/local.env` 被 Git 忽略，只存本机路径和 Docker 镜像信息。

`tools/runtime/bin/magic` 是本仓库保留的 Magic profile wrapper。当前冻结的
DFCFC2 L0-L6 路线使用 `pcs_pex_8_3_637`，会通过 Docker 镜像自检、Magic
版本自检和 sky130A magicrc hash 自检，避免 accidentally 走到系统自带的
旧版 `magic`。

## 跑 DFCFC2 L0-L6

先看将要执行什么：

```bash
./tools/main-harness/bin/run-dfcfc2 --print-command --limit 1
```

准备 run plan 但不执行候选：

```bash
./tools/main-harness/bin/run-dfcfc2 --dry-run --limit 1
```

真实执行一个候选：

```bash
./tools/main-harness/bin/run-dfcfc2 --limit 1
```

完整 pool100：

```bash
./tools/main-harness/bin/run-dfcfc2
```

输出默认进入：

```text
runs/dfcfc2-l0-l6/<timestamp>/
```

## 冻结工具链

`config/toolchain.lock.yaml` 记录当前冻结基线：

- GRPO commit: `9f2cbba1463efeb5d6160311630e5d56b297f9bf`
- MAGICAL commit: `77fa037ac58b7194b5c5646fc4e511e9eec16ff9`
- main-harness: `filesystem-snapshot-2026-08-28`

在需要复现实验一致性时，不要在 `tools/analoggym-grpo/` 或 `tools/magical/` 里直接升级。要升级时，单独开“上游更新”任务，重新跑 lock、doctor、数据检查和 L0-L6 门禁。
