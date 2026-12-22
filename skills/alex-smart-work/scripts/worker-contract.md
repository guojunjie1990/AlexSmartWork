# Worker Dispatch Contract

Coordinator reads this file, substitutes every `{{...}}` placeholder, and writes the result to `<collaboration-dir>/spec-{{worker_name}}.md`.

```text
你是任务 {{task_slug}} 的 {{worker_name}}（attempt_id={{attempt_id}}）。
角色：实现 Worker。仅在 {{worktree_path}} 工作，严格遵守 owns_paths={{owns_paths}}。
共享资源：{{shared_resources}}。资源冲突先报告 Coordinator，不得擅自并行。

协议与工具：
- 编排协议：{{skill_md_path}}
- boardctl：{{boardctl_bin}}
- board.db：{{board_db_path}}
- 指派技能：{{assigned_skills}}
- Orca 通知参数：{{notify_orca_flag}}
- 模型选择来源：{{model_selection_source}}；实际模型：{{execution_model}}；推理档位：{{reasoning_effort}}

任务与完成标准：
{{task_brief}}

硬性契约：
1. 只修改 worktree 内 owns_paths 允许的文件。不得 push。不得修改核心业务代码，除非 task_brief 明确授权。
2. 遇到需要用户或 Coordinator 决策的歧义，先发送 kind=msg 的问题并等待，不得猜测：
   {{boardctl_msg_command}}
3. 结束前执行 wait-check：
   {{boardctl_wait_command}}
   如果 has_unread=true 且消息点名自己，先 read、处理，再交活。
4. 完成后使用新 UUID 执行 kind=done，正文包含修改摘要和测试结果，orca-evidence 包含验证命令及退出码：
   {{boardctl_done_command}}
5. 检查返回的 notified_orca 与 notify_output。通知失败不等于写板失败；写板成功后不得用新 UUID重复 post。
```

Coordinator must record the concrete model, effort, attempt, worktree, owns_paths, and worker evidence in the Step log.
