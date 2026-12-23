# boardctl Command Template

变量（执行前由 Coordinator 渲染）：

```text
SKILL_DIR=<absolute alex-smart-work directory>
BOARD=<SKILL_DIR>/bin/boardctl-darwin-arm64 | <SKILL_DIR>/bin/boardctl.exe
PROJECT_ROOT=<absolute project root>
TASK=<task-slug>
WORKER=<worker-name>
VERIFIER=<verifier-name>
MONITOR=<monitor-name>
ATTEMPT=<attempt_id>
DB=<PROJECT_ROOT>/.agent_work/<TASK>/board.db
REQ_ID=<new UUID for a new logical message>
```

PowerShell 使用 `& $BOARD @args`；Bash/Zsh 使用 `"$BOARD" "$@"`。

## Initialization

```text
boardctl init --db DB --task TASK --mode swarm
boardctl member-add --db DB --name coordinator --role coordinator
boardctl member-add --db DB --name WORKER --role worker --owns <owns_paths>
boardctl member-add --db DB --name VERIFIER --role verifier
boardctl member-add --db DB --name MONITOR --role monitor       # only when enabled
boardctl attempt-new --db DB --task TASK --owner WORKER
```

## Messages

```text
boardctl post --db DB --from WORKER --kind msg --task TASK --attempt ATTEMPT --mentions coordinator --req-id REQ_ID --body <question> NOTIFY
boardctl wait-check --db DB --agent WORKER --wait-since <last_read_seq>
boardctl read --db DB --agent WORKER --since <last_read_seq>
boardctl post --db DB --from WORKER --kind done --task TASK --attempt ATTEMPT --req-id REQ_ID --body <summary> --orca-evidence <command and exit code> NOTIFY
boardctl post --db DB --from VERIFIER --kind verify --task TASK --attempt ATTEMPT --mentions coordinator --req-id REQ_ID --body <PASS or FAIL with evidence> NOTIFY
boardctl status --db DB
boardctl read --db DB --agent MONITOR --since <last_read_seq>
boardctl post --db DB --from MONITOR --kind stall --task TASK --mentions coordinator --req-id REQ_ID --body <stall evidence and recommendation> NOTIFY
```

## Gate & Audit

```text
boardctl merge-check --db DB --task TASK --attempt ATTEMPT --require-verify=true
git diff HEAD...playbook/TASK-WORKER --stat > <collaboration-dir>/diff-stat.txt
git diff HEAD...playbook/TASK-WORKER > <collaboration-dir>/diff-full.txt
```
