---
name: alex-smart-work
description: "多 Agent 编排执行底座：按 solo / batch / swarm 三档路由，管理 Git worktree 隔离、角色分工（coordinator / worker / verifier / monitor）与 boardctl 本地状态机（SQLite WAL 幂等、租约防 stale、可选 --notify-orca 唤醒通知、合流门禁）。不强制内嵌 clarify / arena / poteto-mode，由用户按需手动指派 worker 调用。"
license: MIT
compatibility: Windows 平台使用 bin/boardctl.exe；macOS 使用 bin/boardctl-darwin-arm64 或 bin/boardctl-darwin-amd64；外部技能（如 clarify、arena、poteto-mode、poteto-help）仅在用户显式指派时加载。
metadata:
  author: alex
  version: "3.1"
---

# Alex Smart Work

专注于**调度分层、工作区隔离、角色契约、`boardctl` 状态机与合流门禁**。不强制绑定具体方法论技能；是否启用 `clarify`、`arena`、`poteto-mode` 等，完全由用户在任务输入中手动指派。

写给每个 agent 的提示词里，附带：
1. 本 `SKILL.md` 的绝对路径；
2. 对应平台 `boardctl` 的绝对路径（`batch` / `swarm` 档）：
   - Windows: `<skill-dir>\bin\boardctl.exe`
   - macOS (Apple Silicon): `<skill-dir>/bin/boardctl-darwin-arm64`
   - macOS (Intel): `<skill-dir>/bin/boardctl-darwin-amd64`
3. 用户为该 worker 显式指派的外部技能绝对路径（未指派则不附带、不强制加载）。

---

## 一、调度三档与角色契约

| 档位 | 适用场景 | 拓扑 | `boardctl` |
| :--- | :--- | :--- | :--- |
| **solo** | 单点修改、局部 Bug、快速调查 | 主 Agent 单会话（大小核分工） | 可选 |
| **batch** | 边界互不重叠的多切片 / 审阅 / 流水线 | 独立 worktree 串/并行，不互聊 | 推荐（`attempt_id` + `merge-check`） |
| **swarm** | 跨模块联调、需中途对齐字段、多模型复核 | `coordinator` + `worker-*` + `verifier` + 按需 `monitor` | **必须** |

- **Coordinator**：拆片、分配 `owns_paths` 与 `shared_resources`、转发用户与 worker 间的交互、触发 `verifier`、执行合流门禁。禁止替 worker 写业务代码，禁止高频轮询。
- **Worker**：在分配的 worktree 内执行任务，仅加载**用户显式指派**的技能；遇需用户决策的歧义时经 `coordinator` 询问；结束前跑 `wait-check` 并发 `--kind done`。
- **Verifier**：独立于实现 worker（优先异模型），只审不改业务代码；写入型多切片/跨文件重构必跑；发 `--kind verify`（`PASS` / `FAIL`），`FAIL` 一票阻断合并与清理。
- **Monitor**：默认关闭；仅长跑多切片/异步派发启用。连续 3 个检查周期无变化发 `--kind stall`（同一停滞最多重报 3 次），不杀写盘 worker，遇 `[done]` 或仅剩协调者/监控时退出。

---

## 二、固定流程与输入模板

```text
1. 加载与检查（AGENTS.md / .agent_work / .gitignore / pstack-models.md / 指派技能）
2. 路由档位（solo / batch / swarm）与初始化 board.db + attempt_id
3. 派发 Worker（透传用户手动指派的技能清单）
4. Verifier 独立验收（diff + 测试证据 -> PASS/FAIL）
5. 合流门禁校验 -> diff 归档 -> 合并/清理 -> 完成报告
```

任务输入模板（建议 <= 20 行）：

```text
目标：<一句话目标 + 为什么现在做>
类型：<重构 | 新功能 | bug 修复 | 性能优化 | 调查>
档位：<solo | batch | swarm>
证据：<文件:行号 / 命令输出 / 日志>
必须不变：<接口、数据格式、兼容性>
完成标准：<可观测结果 + 验证命令>
授权边界：<本地提交随意 | 推远端前停下 | 可以合并 | 需要评审>
独占资源：owns_paths=<...> | shared_resources=<...>
指派技能（可选）：worker-1=<例如 poteto-mode, clarify> | verifier-1=<none>
未知：<不确定项>
```

---

## 三、步骤 1：启动前检查

1. 读取项目根目录 `AGENTS.md`（若存在）、用户输入与当前 `git status`。
2. 创建协作目录 `<项目根目录>/.agent_work/<task-slug>/`。
3. 确保 `.agent_work/` 已写入项目根目录 `.gitignore`。
4. 同步模型配置：读取 `<skill-dir>/references/pstack-models.md`，与当前 harness 配置（Pi/Claude Code）对齐。
5. 若用户在「指派技能」中点名了某个外部技能，检查对应 `../<name>/SKILL.md` 是否存在；缺少则停止并告知用户。

---

## 四、步骤 2：初始化与 Worker 派发

### 4.1 初始化消息板与租约（`batch` / `swarm` 档）

**Windows (PowerShell)：**
```powershell
$BOARD = "<skill-dir>\bin\boardctl.exe"
$DB    = "<项目根目录>\.agent_work\<task-slug>\board.db"

& $BOARD init --db $DB --task "<task-slug>" --mode swarm
& $BOARD member-add --db $DB --name coordinator --role coordinator
& $BOARD member-add --db $DB --name worker-1 --role worker --owns "src/plugin/"
& $BOARD member-add --db $DB --name verifier-1 --role verifier
# 若需巡检：
# & $BOARD member-add --db $DB --name monitor-1 --role monitor

& $BOARD attempt-new --db $DB --task "<task-slug>" --owner worker-1
```

**macOS / Linux (Bash/Zsh)：**
```bash
BOARD="<skill-dir>/bin/boardctl-darwin-arm64" # Intel 改用 boardctl-darwin-amd64
DB="<项目根目录>/.agent_work/<task-slug>/board.db"

"$BOARD" init --db "$DB" --task "<task-slug>" --mode swarm
"$BOARD" member-add --db "$DB" --name coordinator --role coordinator
"$BOARD" member-add --db "$DB" --name worker-1 --role worker --owns "src/plugin/"
"$BOARD" member-add --db "$DB" --name verifier-1 --role verifier
"$BOARD" attempt-new --db "$DB" --task "<task-slug>" --owner worker-1
```

### 4.2 Worktree 与派发契约

- **只读类任务**：使用 `current` worktree。
- **写入类任务**：先由 Git 创建独立 worktree（`<项目根目录>/.agent_work/<task-slug>/worktree-<worker>`，分支 `playbook/<task-slug>-<worker>`），经 Orca 校验路径与 ID 后派发；失败立即停止，不回退根目录。
- **共享资源检查**：`shared_resources`（测试 DB、端口、夹具）重叠时默认串行或隔离实例。

每个 worker 的 spec 必须包含：
1. `AGENTS.md`（若存在）与**用户手动指派的技能绝对路径**（若为 `none` 则留空）；
2. 任务描述、`owns_paths`、`attempt_id`、`boardctl` 绝对路径与 `board.db` 路径；
3. **状态全归 `boardctl`，通知按环境可选触发**：
   - 需要用户确认/决策时（Orca 内追加 `--notify-orca`；独立跑 `pi` CLI 时去掉该参数）：
     ```bash
     "$BOARD" post --db "$DB" --from <worker-name> --kind msg --task "<task-slug>" --attempt <attempt_id> --mentions coordinator --req-id <uuid> --body "<具体问题>" --notify-orca
     ```
4. 结束前执行：
   ```bash
   "$BOARD" wait-check --db "$DB" --agent <worker-name> --wait-since <last_read_seq>
   ```
   若 `has_unread: true` 且包含针对自己的点名，先读取处理再交活。
5. 完成后宣告完工（Orca 内追加 `--notify-orca`；独立跑 `pi` CLI 时去掉该参数）：
   ```bash
   "$BOARD" post --db "$DB" --from <worker-name> --kind done --task "<task-slug>" --attempt <attempt_id> --req-id <uuid> --body "<结果摘要>" --orca-evidence "<验证命令与结果>" --notify-orca
   ```

---

## 五、步骤 3：Verifier 验收与合流门禁

1. 生成改动记录：
   ```bash
   git diff HEAD...playbook/<task-slug> --stat > ".agent_work/<task-slug>/diff-stat.txt"
   git diff HEAD...playbook/<task-slug> > ".agent_work/<task-slug>/diff-full.txt"
   ```
2. 派发 `verifier-1`（优先异模型）审查 diff、测试证据与完成标准，结果写入：
   ```bash
   "$BOARD" post --db "$DB" --from verifier-1 --kind verify --task "<task-slug>" --attempt <attempt_id> --mentions coordinator --req-id <uuid> --body "PASS: ..." --notify-orca
   ```
3. **合并前硬门禁**：
   ```bash
   "$BOARD" merge-check --db "$DB" --task "<task-slug>" --attempt <attempt_id> --require-verify=true
   ```
   仅当返回 `"ok": true`（最新 `attempt_id` 匹配且 `verify` 为 `PASS`）时，才执行 `git merge --no-ff`；合并后构建/测试通过再清理 `worktree` 与分支。冲突或 `FAIL` 时保留现场并向用户报告。

---

## 六、Todo 执行日志记录规则

每个 Todo 在 `<协作目录>/Step-<NN>-<todo-slug>.md` 创建并更新（未写入确认前不进入下一项）：

```markdown
# [<NN>] Todo: <Todo 标题>

- **Slug**: `<NN>-<todo-slug>`
- **状态 (Status)**: Completed / Failed
- **Attempt / Lease ID**: `<attempt_id 或 solo>`
- **执行模型 (Execution Model)**: <真实模型标识，子代理标注 (subagent)>
- **推理强度 (Reasoning Effort / Intensity)**: <Low / Medium / High / Max / Default>
- **指派技能 (Assigned Skills)**: <用户指派的外部技能或 None>

## 任务描述 (Task Description)
<目标与边界>

## 执行输出 (Execution Output)
<产物路径、修改文件、命令与退出码、验证结论>
```
