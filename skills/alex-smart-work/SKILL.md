---
name: alex-smart-work
description: "需要拆分并行子任务、跨模块协作或独立验收时启用：提供 worktree 隔离、boardctl 状态机、角色契约、异构只读验收与合流门禁的私有约定。契约见 scripts/；不替 Worker 编写业务代码。"
license: MIT
compatibility: Windows: bin/boardctl.exe；macOS Apple Silicon: bin/boardctl-darwin-arm64（不支持 Intel）。外部技能仅显式指派时加载。
metadata:
  author: alex
  version: "3.7-slim"
---

# Alex Smart Work

## 路由

| 档位 | 适用场景 | 机制 |
| --- | --- | --- |
| `solo` | 单点修改、局部修复、快速调查 | 主 Agent；`boardctl` 可选 |
| `batch` | 边界独立的切片、审阅或流水线 | 独立 worktree；`boardctl` 推荐 |
| `swarm` | 跨模块协作、中途对齐或多模型复核 | Coordinator + Worker + Verifier；`boardctl` 必须 |

Coordinator 负责拆片、分配 `owns_paths`/`shared_resources`、选模、派发、转发决策、组织验收和合流；不替 Worker 写业务代码，不高频轮询。

## 安全边界

- 写入仅限分配的 worktree 与 `owns_paths`；歧义上报不猜测，禁止 `push`。
- Verifier 独立只读且模型家族异构于所有实现 Worker；`FAIL` 或阻断项保留现场，禁止合流与清理。
- Monitor 默认关闭；启用时只读，不碰 Worker worktree，不强杀写盘进程。
- 仅加载显式指派的外部技能；缺失即停。
- 冲突、门禁/验收/复测失败保留现场并报告。

## 执行流

1. **准备**：读 `AGENTS.md`（若有）、输入与 `git status`；建 `.agent_work/<task>/` 并确认 `.gitignore` 忽略协作目录与 `*.db*`。写入任务先建独立 worktree（`.agent_work/<task>/worktree-<worker>`，`playbook/<task>-<worker>`），失败即停。
2. **选模与契约**：按需读 `scripts/boardctl-template.md` 及 `scripts/{worker,verifier,monitor}-contract.md`。初始化 board/成员/attempt 后，按“选模契约”调 `scripts/route-model.py` 获取 concrete model ID。替换 `{{...}}` 落盘 `spec-<agent>.md`，不把路由请求值当执行模型。
3. **门禁与合流**：绑定最新 `attempt_id`（重派换新 attempt）；消息幂等与 Orca 通知细则见 `boardctl-template.md`，缺 ID 记 `notified_orca=false` 且不重复 `post`。导出 `diff-stat.txt` 与 `diff-full.txt`；仅当 `merge-check --require-verify=true` 返回 `ok: true`、attempt 最新且最新结论为 `PASS`，才按授权 `git merge --no-ff`。
4. **收尾与审计**：合流后构建/测试通过再清理 worktree 与分支。每个 Todo 写 `Step-<NN>-<slug>.md`（状态、attempt、模型/effort、技能、产物、命令与退出码、结论），区分实测与未运行[cite: 9]。

## 选模契约

分类规则与“类别 → 模型”映射内嵌在 `scripts/route-model.py`，主 Agent 不需要读取规则。默认分类器是 Magpie 决策模型 `bailian-decision/decision-model`（`/v1/systemone`）。

- `python3 scripts/route-model.py --role worker|verifier --task-file <task.md>`：Worker 与 Verifier 分别调用，各传完整的角色任务描述。
- Verifier 重复传 `--exclude-family <family>`，覆盖所有实现 Worker 的模型家族；脚本按类别取模型链，模型不在目录或命中排除家族时沿该规则自己的链依次回退。
- 分类规则共 15 个类别（`R01`–`R14` 与 `DEFAULT`），内嵌在 `CLASSIFIER_RULES`；每个类别在 `CATEGORY_MODEL_CHAINS` 中有自己的一条回退链。
- 每条链 1 个首选 + 3 个 fallback（链长 4），链内 4 个模型家族互不相同；模型不在当前模型目录或命中排除家族时，沿该类别自己的链依次取下一个。
- 档位首选：PRO 类别（R03–R06）首选 `deepseek/deepseek-v4-pro`；PLUS 类别（R07–R09）首选 `volc/deepseek-v4-1-flash-1214-261214`；FLASH 类别（R10/R11）是唯一含 `volc/doubao-seed-2-1-lite-260915` 的链。
- `google/gemini-4-argon` 与 `local/qwen4-35b-a3b-ud-iq4_xs` 不在任何链中，不参与自动选模。
- `--classifier-model <id>`：覆盖默认分类器（也支持 `MAGPIE_CLASSIFIER_MODEL`）；决策模型走 `/v1/systemone`，对话模型走 `/chat/completions`。
- `--model <id>`：用户显式指定模型时跳过路由，只做当前模型目录与家族校验。
- 成功时 stdout 只输出一个 concrete model ID，供 Coordinator 写入 Spec 与审计日志。
- 脚本非零退出（决策服务不可用、类别无法识别、模型不在当前目录、无法满足家族排除）即停止该角色派发并报告，不得猜测、不得用固定模型表或类别名回退。
- 可选环境变量：`MAGPIE_API_BASE`、`MAGPIE_CLASSIFIER_MODEL`、`MAGPIE_API_KEY`。
