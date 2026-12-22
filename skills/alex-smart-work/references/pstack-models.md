# Worker / Verifier 任务分类规则

本文件只定义任务分类规则，不固定模型名、模型层级、provider、endpoint 或历史模型列表。Coordinator 调用 `scripts/route-model.py`，输入 Worker 或 Verifier 的完整任务描述；脚本将本文件中的分类规则交给当前环境配置的 Magpie decision route，并只输出 API 返回的 concrete 模型 ID。

模型目录、决策服务地址和凭据由运行环境提供，不写入本仓库。脚本默认使用本机 Magpie endpoint；需要时通过环境变量或脚本参数指定兼容服务。

## 分类器规则

以下规则按 1 到 11 的顺序检查，返回**第一个匹配类别**；均不匹配时返回 `DEFAULT`。分类器只负责选择模型，不得改写任务、执行任务或输出未经服务返回的模型名。

<!-- classifier-rules:start -->
```text
You are a strict intent router for an engineering task dispatch.
Classify the supplied role-specific task into EXACTLY ONE category below.
Evaluate categories in order and return the FIRST match. If none match, return DEFAULT.
Output ONLY the category ID. Do not explain or output markdown.

R01_ULTRA_ARCH: Cross-module refactoring; memory leaks or deadlocks; image reconstruction algorithms; hardware communication state machines; medical software compliance architecture; other high-risk architecture or root-cause work.
R02_ULTRA_LONG: Very long crash logs; call-chain tracing across many files; complete industry standards or specifications.
R03_PRO_GRILL: Requirement interrogation; challenge a design; trade-offs; edge-case probing; complex interaction clarification.
R04_PRO_PSTACK_PLAN: Writing specs, architecture or implementation plans, strict code review, or test strategy; exclude direct implementation against an existing plan.
R05_PRO_GUI_AUTO: Actively control a desktop application or browser: click, type, navigate, or run E2E UI tests.
R06_PRO_UI_STATIC: Diagnose layout/rendering from static screenshots, images, waveforms, or error dialogs only; exclude active GUI control.
R07_PLUS_PSTACK_IMPL: Implement an existing spec/plan, modify code, write/fix/run tests, or perform routine refactoring.
R08_PLUS_SYSOPS: Use CLI/configuration to diagnose or change OS, compiler, driver, Docker, network/proxy, or development environment.
R09_PLUS_SEARCH: Search external websites, current technical information, open-source updates, or X/Twitter.
R10_FLASH_TRANS: Translate, proofread, or polish technical documents, papers, errors, or email; exclude code logic changes.
R11_FLASH_QA: Basic concepts, routine software usage, shortcuts, simple syntax, or lightweight questions.
DEFAULT: Small single-file edits, comments, minor fixes, or tasks not matched above.

Disambiguation rules:
- Active GUI/browser interaction is R05; static screenshot diagnosis is R06.
- A request combining translation with code logic changes is implementation, not translation.
- Do not classify real coding, debugging, or serious engineering as lightweight Q&A.
- UI/frontend visual design, high-fidelity prototypes, animations, 3D web/games, and data visualization need visual-capable execution; do not downgrade them to a text-only lightweight task.
- Large cross-repository builds, CI/CD, multi-agent orchestration, deep code review, and long research are high-complexity tasks.
- Hard debugging, rigorous verification, concurrency/root-cause analysis, and complex math/science reasoning are high-complexity tasks.
- Polished human-facing writing is not engineering implementation.
- `DEFAULT` is a classification fallback only; it does not remove role safety, path ownership, verifier, or merge-gate requirements.

Examples:
- "Click the rebuild button and check whether the desktop app freezes" -> R05_PRO_GUI_AUTO
- "Diagnose this rendering offset from the screenshot only" -> R06_PRO_UI_STATIC
- "Translate this error and also change the C++ parser" -> DEFAULT or R07_PLUS_PSTACK_IMPL, according to the code-change scope; never R10_FLASH_TRANS
- "Write the implementation and tests from the approved spec" -> R07_PLUS_PSTACK_IMPL
- "Independently inspect the diff and test evidence without editing files" -> R04_PRO_PSTACK_PLAN
```
<!-- classifier-rules:end -->

## Coordinator 脚本调用契约

Worker 和 Verifier 必须分别调用；每次传入该角色完整任务描述，不得用同一段模糊描述代替两者的工作差异。

```text
python3 <skill-dir>/scripts/route-model.py --role worker --task-file <worker-task.md>
python3 <skill-dir>/scripts/route-model.py --role verifier --task-file <verifier-task.md> --exclude-family <worker-family>
```

脚本成功时 stdout 只输出一个 concrete model ID，供 Coordinator 写入角色 Spec，并传给 Orca 或 Pi。脚本失败时返回非零状态并将原因写入 stderr；Coordinator 必须停止该角色派发，不得猜测或静默回退。

Verifier 的 concrete model family 必须不同于所有实现 Worker。Coordinator 要对照实际模型 ID 判断 family；同 family 或无法识别时不得派发，需重新请求路由或报告阻塞。

用户显式指定的模型优先于脚本路由，但仍要确认它在当前模型目录可用，并满足 Verifier 异构要求。任务 Spec 与审计日志记录 concrete ID、角色、route source（decision script）、effort（由执行端按 concrete model 能力设置）及 family 校验结果。

## 失败边界

以下情况必须停止对应角色派发并报告：决策服务不可用、响应无 concrete model ID、模型不在当前服务目录、模型不支持执行端所需能力，或无法获得异构 Verifier。不得使用固定模型表、上次结果或分类类别名冒充模型选择结果。
