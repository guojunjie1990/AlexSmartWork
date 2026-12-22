---
name: alex-smart-work
description: "solo/batch/swarm 多 Agent 编排：隔离 worktree、boardctl 状态机、任务分类选模、异构只读验收与合流门禁。完整角色契约位于 scripts/，由 Coordinator 按需渲染。"
license: MIT
compatibility: Windows 使用 bin/boardctl.exe；macOS Apple Silicon 使用 bin/boardctl-darwin-arm64；不支持 macOS Intel。外部技能仅在用户显式指派时加载。
metadata:
  author: alex
  version: "3.7"
---

# Alex Smart Work

## 路由

| 档位 | 使用场景 | 机制 |
| --- | --- | --- |
| `solo` | 单点修改、局部修复、快速调查 | 主 Agent；boardctl 可选 |
| `batch` | 边界独立的切片、审阅或流水线 | 独立 worktree；boardctl 推荐 |
| `swarm` | 跨模块协作、中途对齐或多模型复核 | Coordinator + Worker + Verifier；boardctl 必须 |

Coordinator 负责拆片、分配 `owns_paths`/`shared_resources`、选模型、派发、转达决策、组织验收和合流。不得替 Worker 写业务代码或高频轮询。

## 只保留这些安全边界

- Worker 只在指定 worktree 和 `owns_paths` 内写入；歧义必须上报，不得猜测。
- Verifier 独立只读，不改源码、测试或 Worker worktree；模型家族必须与所有实现 Worker 不同。`FAIL` 阻断合并和清理。
- Monitor 默认关闭；启用时只读，不进入/改动 Worker worktree，不写业务代码，不强杀仍在写盘的进程。
- 只加载用户显式指派的外部技能；缺失时停止并报告。
- 不 push。合并冲突、门禁失败、验收失败或复测失败时保留现场并报告。

## 启动与派发

1. 读取项目 `AGENTS.md`（若有）、用户输入和 `git status`；创建 `<project-root>/.agent_work/<task>/`，确认 `.gitignore` 忽略协作目录及数据库。
2. 写入类任务先创建并校验独立 worktree：`.agent_work/<task>/worktree-<worker>`，分支 `playbook/<task>-<worker>`。失败立即停止，不回退根目录。
3. 按需读取：
   - `references/pstack-models.md`：Worker / Verifier 的任务分类和选模规则。
   - `scripts/boardctl-template.md`：跨平台变量与 boardctl 命令。
   - `scripts/worker-contract.md`：Worker 派发契约。
   - `scripts/verifier-contract.md`：Verifier 派发契约。
   - `scripts/monitor-contract.md`：仅启用 Monitor 时读取。
4. 先初始化 board、注册成员，再创建 Worker attempt。派发前分别为 Worker / Verifier 准备任务文件，调用 `scripts/route-model.py`，记录输出的 concrete model ID 和执行 effort。Verifier 传入所有实现端 family；无法异构时停止。
5. 将契约中的 `{{...}}` 全部替换，落盘 `spec-<agent>.md` 后再派发。不得把路由请求值当成执行模型。

## boardctl 状态门禁

- 新消息使用唯一 UUID `req-id`；传输重试复用原 ID。写板成功但 Orca 通知失败时不得重复 post。
- 每轮 Worker 使用当前 `attempt_id`；重派创建新 attempt，旧 attempt 不得用于合流。
- Worker 交活前跑 `wait-check`；若有点名未读消息，先 `read` 处理再发 `done`。
- Verifier 只读检查 diff、测试证据、路径边界和完成标准，写 `PASS:` 或 `FAIL:`。
- 归档 `diff-stat.txt` 与 `diff-full.txt`。仅当 `merge-check --require-verify=true` 返回 `ok: true`、attempt 最新且最新 verify 为 PASS，才按用户授权执行 `git merge --no-ff`。
- 合并后构建/测试通过才清理 worktree 与分支；否则保留现场。

## Orca 通知差异

`boardctl` 统一用 `orca orchestration send`；CLI 优先 `ORCA_CLI_COMMAND`，否则 `orca`。参数模板在 `scripts/boardctl-template.md`。

- 独立 CLI 或非 Orca 宿主：通知参数留空。
- 普通聊天/终端用真实 handle 或 `orca_session_id:<id>`，不使用裸名 `coordinator`。
- Orca Dispatch 使用真实 `dispatch-id`；Worker `done` 还需要真实 `task-id`。缺 ID 时可以写板，但必须报告 `notified_orca=false`。

## Monitor 何时启用

只在长跑多切片、异步派发或跨模块等待时启用。Coordinator 按至少 60 秒间隔调度；连续 3 个无变化周期告警，同一停滞最多 3 次。任务完成且 Verifier 已结论、Coordinator 结束、只剩 Coordinator/Monitor，或达到重报上限时退出。

## 审计

每个 Todo 写 `Step-<NN>-<slug>.md`，记录状态、attempt、实际模型/effort、指派技能、产物、命令与退出码、验证结论。区分实际成功与未运行项，不虚报。
