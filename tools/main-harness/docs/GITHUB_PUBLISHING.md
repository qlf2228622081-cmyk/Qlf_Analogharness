# pcs-harness GitHub Publishing Rules

本文是 MAGICAL/pcs-harness 的仓库级发布规范。仅当用户明确要求 commit、
push、发布到 GitHub 或更新 pcs-harness 时启用；普通开发、仿真和文档任务
不得自动触发发布。

## 1. 唯一发布目标

- GitHub repository：`Computing-Intelligent-Decision-Team/pcs-harness`
- Remote branch：`main`
- 允许的 push URL：
  - `git@github.com:Computing-Intelligent-Decision-Team/pcs-harness.git`
  - `https://github.com/Computing-Intelligent-Decision-Team/pcs-harness.git`

remote 名称不是可信依据。当前工作区通常使用 `cidt-progress`，重新 clone 后
也可能使用 `origin`；发布前必须核对完整 push URL。任何指向
`magical-eda/MAGICAL`、其他组织或其他仓库的 remote 均不得使用。找不到唯一
匹配 URL 时立即停止，不得自动新增、修改或删除 remote。

GitHub 远端只保留 `main`。本地允许临时工作分支，但不得推送；确认工作已经
进入 `main` 后才可清理本地临时分支。

## 2. 两阶段确认

收到明确发布请求后：

1. 审计本次任务、工作区、README、测试和 evidence。
2. 只暂存本次任务相关文件。
3. 运行 `tools/release/check_github_publish.sh`。
4. 展示简洁发布清单，至少包含：
   - repository、remote 和 branch；
   - 新增或推进的电路/功能；
   - README 实际更新；
   - 代码、配置、测试和 compact evidence；
   - 明确排除的无关或非项目文件；
   - 测试、证据审计和 `git diff --check`；
   - 拟用 commit message。
5. 等待用户明确确认发布清单。
6. 创建普通 commit 并 push 到 `main`。
7. 远端复核 commit SHA、README 内容、默认分支和分支数量，并返回链接。

没有第二阶段确认不得 commit 或 push。

## 3. README 强制更新

每次发布都必须实际、且有意义地修改根目录 `README.md`，并将它纳入同一个
commit。不得只改日期、空格或格式来满足检查。

- 新增或推进电路时，更新电路总览、candidate、闭合层级、DRC/LVS/PEX/PVT、
  blocker 和证据入口。
- 内部代码或测试变更但电路状态不变时，在“最近更新”中说明真实变更，并明确
  电路状态未变化。
- README 只保留最近 5 次公开项目更新；更早记录移动到
  `docs/RELEASE_HISTORY.md`。

## 4. 文件范围

只发布当前明确任务相关的代码、配置、测试、公开项目文档和必要证据。工作区
中的其他修改保持本地，不得顺手提交。禁止使用：

```bash
git add .
git add -A
git add docs/
git add -f generated/
```

应显式添加经过审计的文件或精确 evidence 路径。

### 永久禁止发布

- 用户标记为非项目或私有的材料及其派生文件；
- repository ignore/exclusion rules 命中的本地材料；
- 凭据、token、密码、SSH 私钥或本地环境秘密。

这条规则不因文件位于 `docs/` 或 `tools/` 而放宽。除非用户针对某个准确路径
明确授权，否则永久排除。

## 5. Compact evidence

默认只发布能够支持声明且体积紧凑的 evidence。L6 通常至少包括：

- `state.json`；
- 完整运行日志的压缩版本；
- Magic DRC 日志；
- Netgen connectivity LVS 日志/报告；
- PEX summary；
- layout summary；
- pre-layout PVT corner evidence；
- post-layout nominal 日志；
- post-layout PVT corner evidence。

默认排除大型初始/place/route/remapped/pinned GDS、重复提取文件、大型瞬态波形
和可重新生成的中间产物。只有用户明确要求具体 GDS、版图或完整波形时，发布
清单才可包含它们。

验证范围必须准确表述。`mos_only_projection + hybrid_passive_overlay` 不得描述
为 native-passive full-GDS LVS 或 signoff；`performance_feasible=null` 必须标为
observation-only。L6 必须以真实 state、DRC 0、connectivity LVS yes、PEX、
post-layout nominal 和 post-layout PVT 3/3 为依据。

## 6. 必须验证

发布前至少执行：

- 与改动相关的 unit test；
- 配置/生成物一致性检查（适用时）；
- 状态与 evidence 完整性审计（涉及电路结果时）；
- `git diff --cached --check`；
- `tools/release/check_github_publish.sh`。

必要检查失败时停止。若失败属于已知环境或无关基线问题，必须在清单中给出
准确错误和影响；只有用户看到具体失败后明确授权“带已知失败发布”，才可例外
继续。不得把 skipped、未运行或终端片段写成通过。

## 7. Git 历史保护

- 禁止 force push 到 `main`；
- 禁止删除 `main`；
- 禁止 amend/rebase 已发布 commit 后覆盖远端；
- 每次发布创建新的普通 commit；
- 远程 `main` 领先或与本地分叉时立即停止；
- 不自动改变 GitHub 默认分支、保护规则、remote 或凭据；
- 任何历史重写或破坏性设置变更都需要单独、明确授权。

## 8. 发布后核验

push 后必须通过远端查询确认：

- `main` 指向刚发布的 commit SHA；
- GitHub 默认分支为 `main`；
- 未创建额外远程任务分支；
- 根 README 包含本次更新；
- 关键 evidence 路径可从该 commit 解析。

最终汇报 commit SHA、仓库/README 链接、主要内容、验证结果、排除项和仍保留
在本地的风险。
