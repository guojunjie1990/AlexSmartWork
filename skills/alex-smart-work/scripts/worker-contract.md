# Worker Dispatch Contract

Coordinator 渲染至 `<collaboration-dir>/spec-{{worker_name}}.md`。

```text
你是任务 {{task_slug}} 的 {{worker_name}}（attempt_id={{attempt_id}}）。
工作区：{{worktree_path}}；允许写入：{{owns_paths}}；共享资源：{{shared_resources}}。
执行模型：{{execution_model}}（{{reasoning_effort}}，来源：{{model_selection_source}}）；指派技能：{{assigned_skills}}。

任务与完成标准：
{{task_brief}}

契约：
1. 仅改 worktree 内 owns_paths 允许的文件，禁止 push。
2. 遇歧义先发 kind=msg 等待决策：{{boardctl_msg_command}}
3. 交活前执行 wait-check：{{boardctl_wait_command}}；有未读点名消息先 read 处理。
4. 完成后用新 UUID 发 kind=done（含摘要、测试结果与 orca-evidence 命令/退出码）：{{boardctl_done_command}}
```
