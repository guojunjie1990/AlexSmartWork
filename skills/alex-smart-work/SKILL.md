---
name: alex-smart-work
description: "solo/batch/swarm 多 Agent 编排：boardctl 状态机、worktree 隔离、按任务分类动态选型、异构只读验收与合流门禁。Worker/Verifier/Monitor 契约由 Coordinator 按需从 scripts/ 渲染。"
license: MIT
compatibility: Windows 使用 bin/boardctl.exe；macOS Apple Silicon 使用 bin/boardctl-darwin-arm64；不支持 macOS Intel。外部技能仅在用户显式指派时加载。
metadata:
  author: alex
  version: "3.6"
---

# Alex Smart Work

## 路由档位

| 档位 | 适用场景 | 拓扑 | boardctl |
| :--- | :--- | :--- | :--- |
| `solo` | 单点修改、局部修复、快速调查 | 主 Agent 单会话 | 可选 |
| `batch` | 边界不重叠的切片、审阅或流水线 | 独立 worktree，Worker 不互聊 | 推荐 |
| `swarm` | 跨模块联调、中途对齐、多模型复核 | Coordinator + Worker + Verifier + 按需 Monitor | 必须 |

Coordinator 负责拆片、分配 `owns_paths` / `shared_resources`、路由模型、渲染契约、转发决策、触发验收和执行合流门禁。Coordinator 不替 Worker 写业务代码，不高频轮询。

Worker、Verifier、Monitor 的完整派发契约不内嵌在本文件，由 Coordinator 按需读取并渲染：

- `scripts/worker-contract.md`
- `scripts/verifier-contract.md`
- `scripts/monitor-contract.md`

## 安全边界

- Worker 只能写入分配的 worktree 和 `owns_paths`；歧义必须向 Coordinator 提问，不得猜测。
- Verifier 独立只读，不能修改源码、测试文件或 Worker worktree；必须使用与所有实现 Worker 不同的模型家族；`FAIL` 阻断合并与清理。
- Monitor 默认关闭。启用时只读巡检，不进入或修改 Worker worktree，不替 Worker 写代码，不强杀仍在写盘的进程。
- 外部技能只加载用户明确指派的技能；技能缺失时停止并报告。
- 不得 push 远端。冲突、门禁失败、验收失败或复测失败时保留现场并报告。

## 启动检查

1. 读取项目根目录 `AGENTS.md`（若存在）、用户输入和 `git status`。
2. 创建 `<project-root>/.agent_work/<task-slug>/`，确认 `.gitignore` 包含 `.agent_work/` 和 `*.db*`。
3. 读取 `references/pstack-models.md`。将角色任务写入协作目录，再分别调用 `scripts/route-model.py` 为 Worker 和 Verifier 选型；Verifier 传入所有实现端 family 做异构校验。
4. 检查用户指派的外部技能路径。
5. 写入类任务先创建独立 worktree：
   `<project-root>/.agent_work/<task-slug>/worktree-<worker>`，分支 `playbook/<task-slug>-<worker>`。创建或校验失败立即停止，不回退根目录。

## boardctl 命令模板

所有平台变量、初始化、消息、游标、门禁和审计命令统一见 `scripts/boardctl-template.md`。Coordinator 只需填充变量并调用模板，不维护 PowerShell/Bash 两套协议文本：

```text
SKILL_DIR=<absolute skill directory>
BOARD=<SKILL_DIR>/bin/boardctl-darwin-arm64 | <SKILL_DIR>/bin/boardctl.exe
PROJECT_ROOT=<absolute project root>
TASK=<task-slug>
DB=<PROJECT_ROOT>/.agent_work/<TASK>/board.db
```

平台差异只有执行方式：PowerShell 用 `& $BOARD @args`，Bash/Zsh 用 `"$BOARD" "$@"`。参数和状态机完全相同。

`batch` / `swarm` 的最小顺序是：`init` -> `member-add` -> `attempt-new`。每个 Worker 的派发和回报绑定当前 `attempt_id`；重派创建新 attempt，旧 attempt 不能用于合流。

## Coordinator 派发流程

1. 初始化 board、成员和 attempt，保存返回的 `attempt_id`。
2. 为 Worker、Verifier 分别准备完整角色任务文件，调用 `scripts/route-model.py --role <worker|verifier> --task-file <path>`；Verifier 额外传 `--exclude-family`，具体接口以脚本 `--help` 为准。记录脚本 stdout 的 concrete model ID 和执行 effort。
3. 读取对应 `scripts/*-contract.md`，替换全部 `{{...}}` 占位符，落盘 `spec-<agent>.md`，再启动 Agent。将 concrete model ID 传给 Orca 或 Pi；不要把决策服务请求值当作执行模型。
4. Worker 交活后读取 `done` 证据，导出 `diff-stat.txt` 和 `diff-full.txt`，先执行负向/预期门禁确认没有 PASS 时不可合并。
5. 启动 Verifier 只读验收。只有 `merge-check --require-verify=true` 返回 `ok: true`，且 attempt 为最新、Verifier 正文以 `PASS:` 开头时，才允许 `git merge --no-ff`。
6. 合并后构建/测试；通过后清理 worktree 和分支。每个 Todo 写 `Step-<NN>-<slug>.md`，记录状态、attempt、真实模型和 effort、指派技能、产物、命令/退出码及结论。

## Orca 通知边界

`boardctl` 统一调用 `orca orchestration send`，不存在独立的 `worker_done` 子命令。`ORCA_CLI_COMMAND` 优先，未设置时使用 `orca`。完整参数由 `boardctl-template.md` 和三个角色契约渲染。

- 独立 Pi 或非 Orca 宿主：通知参数为空。
- 普通聊天/终端 Agent：使用真实终端 handle 或 `orca_session_id:<chat-id>`，不能使用裸名字 `coordinator`。
- Orca Dispatch：使用 `dispatch:<dispatch-id>`；Worker `done` 还必须有真实 `task-id` 和 `dispatch-id`。
- `done` 缺少 Orca ID 时仍可写板，但必须返回并记录 `notified_orca=false`；通知失败不等于写板失败，不得重复 post。

## Monitor 启用条件

只在长跑多切片、异步派发或跨模块等待时启用，并使用 `scripts/monitor-contract.md`。默认检查间隔至少 60 秒；连续 3 个无变化周期才告警，同一停滞最多 3 次。收到 `done` 且 Verifier 已结论、Coordinator 结束通知、只剩 Coordinator/Monitor，或达到告警上限时立即退出。

## 验收与清理

```text
git diff HEAD...playbook/<task-slug>-<worker> --stat > <collaboration-dir>/diff-stat.txt
git diff HEAD...playbook/<task-slug>-<worker> > <collaboration-dir>/diff-full.txt
<BOARD> merge-check --db <DB> --task <TASK> --attempt <ATTEMPT> --require-verify=true
git merge --no-ff playbook/<task-slug>-<worker>
```

上面的合并命令只在门禁通过且用户授权允许时执行。合并冲突、`FAIL`、stale attempt、缺少验证或复测失败都保留现场，不清理、不宣称完成。
