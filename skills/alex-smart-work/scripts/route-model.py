#!/usr/bin/env python3
"""Route one Worker or Verifier task to a concrete model ID.

The classification rules and the category -> model mapping live in this
script. Callers pass a task description and receive only the selected model ID.
The classifier is a Magpie decision model reached at /v1/systemone, with a
chat-completions fallback for chat models.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:3425/v1"
DEFAULT_CLASSIFIER_MODEL = "bailian-decision/decision-model"
ROLES = {"worker", "verifier"}
FAMILIES = ("claude", "gemini", "gpt", "grok", "deepseek", "kimi", "qwen", "glm", "minimax", "doubao", "coze")

# 当前 Pi 暴露的 group/* 及其成员模型（据 Magpie 路由组定义）。
# 用于判断某个 group 实际包含哪些模型家族，保证 --exclude-family 生效。
GROUP_MEMBERS = {
    "group/china-ultra": (
        "volc/kimi-k3-1-pro",
        "aliyun/kimi-k3.1-pro",
        "aliyun/qwen4-max",
        "volc/doubao-seed-evolving",
    ),
    "group/china-pro": (
        "volc/deepseek-v4-pro-ga",
        "volc/coze-2-2-turbo-261215",
        "aliyun/deepseek-v4-pro-0813",
        "deepseek/deepseek-v4-pro",
    ),
    "group/china-plus": (
        "volc/deepseek-v4-1-flash-1214-261214",
        "aliyun/deepseek-v4.1-flash-1214",
        "aliyun/MiniMax/MiniMax-M4",
        "deepseek/deepseek-flash",
    ),
    "group/china-flash": (
        "aliyun/qwen4-35b-a3b",
        "volc/doubao-seed-2-1-lite-260915",
    ),
    "group/claude-fable": ("favor/claude-fable-5-2",),
    "group/claude-opus": ("favor/claude-opus-5-6",),
    "group/gpt-astra": ("favor/gpt-6.3-astra",),
    "group/gpt-sol": ("favor/gpt-6.2-sol",),
    "group/gpt-terra": ("favor/gpt-6.1-terra",),
    "group/gemini-carbon": ("favor/gemini-4-carbon",),
    "group/gemini-neon": ("favor/gemini-4-neon",),
    "group/gemini-hydrogen": ("google/gemini-4-hydrogen",),
}

CLASSIFIER_RULES = """你是一个严格的意图路由器，用于工程任务派发。
把给定的角色任务归入下面且仅归入一个类别。
按顺序检查各类别，返回第一个匹配的类别。都不匹配时返回 DEFAULT。
只输出类别 ID。不要解释，不要输出 markdown。

R01_ULTRA_ARCH: 跨模块重构；内存泄漏或死锁；图像重建算法；硬件通信状态机；医疗软件合规架构；其他高风险架构或根因分析工作。
R02_ULTRA_LONG: 很长的崩溃日志；跨多个文件的调用链追踪；完整行业标准或规范。
R03_PRO_GRILL: 需求追问；质疑设计；权衡取舍；边界情况探测；复杂交互澄清。
R04_PRO_PSTACK_PLAN: 编写规格说明、架构或实现计划、严格代码审查或测试策略；不包含按已有计划直接实现。
R05_PRO_GUI_AUTO: 主动控制桌面应用或浏览器：点击、输入、导航或运行端到端 UI 测试。
R06_PRO_UI_STATIC: 仅依据静态截图、图像、波形或错误对话框诊断布局或渲染；不包含主动 GUI 控制。
R07_PLUS_PSTACK_IMPL: 实现已有规格或计划、修改代码、编写或修复或运行测试，或常规重构。
R08_PLUS_SYSOPS: 用命令行或配置诊断或修改操作系统、编译器、驱动、Docker、网络或代理或开发环境。
R09_PLUS_SEARCH: 搜索外部网站、当前技术信息、开源更新或 X/Twitter。
R10_FLASH_TRANS: 翻译、校对或润色技术文档、论文、错误信息或邮件；不包含代码逻辑改动。
R11_FLASH_QA: 基础概念、常规软件使用、快捷键、简单语法或轻量问题。
R12_VISUAL_FRONTEND: 前端视觉设计、高保真原型、交互动画、3D 网页或游戏、数据可视化等需要视觉能力的界面实现。
R13_MULTIMODAL_DOC: 图像、音频、视频、录屏、扫描件或 PDF、Office 文档的多模态理解、转录、OCR、核对与摘要。
R14_WRITING: 面向人的写作与润色：报告、论文、说明书、演讲稿、对外邮件或科普文章；不包含技术规格与实现计划。
DEFAULT: 小型单文件编辑、注释、小修复或以上都不匹配的任务。

歧义处理规则：
- 主动 GUI 或浏览器交互归 R05；静态截图诊断归 R06。
- 同时包含翻译和代码逻辑改动的请求属于实现，不属于 R10。
- 不要把真正的编码、调试或严肃工程工作归为 R11。
- UI 或前端视觉设计、高保真原型、动画、3D 网页或游戏和数据可视化归 R12，不要降级为 R11 或 R07。
- 图像、音频、视频、PDF、Office 文档的多模态理解归 R13；只凭单张截图诊断界面渲染问题归 R06。
- 面向人的写作与润色归 R14；技术规格与实现计划归 R04。
- 大型跨仓库构建、CI/CD、多 Agent 编排、深度代码审查和长时研究属于高复杂度任务（R01 / R02 / R04）。
- 困难调试、严格验证、并发或根因分析和复杂数学或科学推理属于高复杂度任务（R01）。
- DEFAULT 只是分类兜底；它不会取消角色安全、路径所有权、Verifier 或合流门禁要求。

示例：
- “点击重建按钮并检查桌面应用是否卡死” -> R05_PRO_GUI_AUTO
- “仅根据截图诊断这个渲染偏移” -> R06_PRO_UI_STATIC
- “翻译这个错误，同时修改 C++ 解析器” -> R07_PLUS_PSTACK_IMPL，绝不是 R10_FLASH_TRANS
- “按已批准的规格实现功能和测试” -> R07_PLUS_PSTACK_IMPL
- “独立检查 diff 和测试证据，不编辑文件” -> R04_PRO_PSTACK_PLAN
- “设计一个带动画的高保真落地页原型” -> R12_VISUAL_FRONTEND
- “把这段手术录屏和会议音频转写并结合 PDF 摘要” -> R13_MULTIMODAL_DOC
- “写一篇对外发布的科普文章” -> R14_WRITING
"""

# 每条规则一条链：1 个首选 + 最多 3 个 fallback，全部使用当前 Pi 的 group/* 模型。
# 链内各组所含的底层模型家族互不重叠，保证 --exclude-family 一定能选到异构模型。
CATEGORY_MODEL_CHAINS = {
    "R01_ULTRA_ARCH": ("group/gpt-astra", "group/claude-fable", "group/gemini-carbon", "group/china-ultra"),
    "R02_ULTRA_LONG": ("group/china-ultra", "group/gemini-carbon", "group/claude-opus", "group/gpt-astra"),
    "R03_PRO_GRILL": ("group/china-pro", "group/gemini-neon", "group/gpt-sol", "group/china-ultra"),
    "R04_PRO_PSTACK_PLAN": ("group/china-pro", "group/gpt-sol", "group/claude-opus", "group/gemini-neon"),
    "R05_PRO_GUI_AUTO": ("group/china-pro", "group/gpt-sol", "group/gemini-hydrogen", "group/china-ultra"),
    "R06_PRO_UI_STATIC": ("group/china-pro", "group/gemini-neon" "group/claude-opus", "group/china-ultra"),
    "R07_PLUS_PSTACK_IMPL": ("group/china-plus", "group/gemini-hydrogen", "group/gpt-terra"),
    "R08_PLUS_SYSOPS": ("group/china-plus", "group/gemini-hydrogen", "group/gpt-terra"),
    "R09_PLUS_SEARCH": ("group/china-plus", "group/gemini-hydrogen", "group/gpt-terra"),
    "R10_FLASH_TRANS": ("group/china-flash", "group/gemini-hydrogen", "group/gpt-terra"),
    "R11_FLASH_QA": ("group/china-flash", "group/gemini-hydrogen", "group/gpt-terra"),
    "R12_VISUAL_FRONTEND": ("group/gpt-astra", "group/claude-fable", "group/gemini-neon", "group/china-ultra"),
    "R13_MULTIMODAL_DOC": ("group/gemini-hydrogen", "group/china-plus"),
    "R14_WRITING": ("group/claude-opus", "group/gemini-neon", "group/china-ultra"),
    "DEFAULT": ("group/china-plus", "group/gemini-hydrogen", "group/gpt-terra"),
}


def request_json(url: str, payload: dict | None, timeout: float) -> dict:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    api_key = os.environ.get("MAGPIE_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace").strip()
        raise RuntimeError(f"routing API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"routing API unavailable: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"routing API returned invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("routing API returned a non-object JSON response")
    return data


def completion(base_url: str, model: str, prompt: str, max_tokens: int, timeout: float) -> dict:
    return request_json(
        f"{base_url}/chat/completions",
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "reasoning_effort": "low",
        },
        timeout,
    )


def get_available_models(base_url: str, timeout: float) -> set[str]:
    data = request_json(f"{base_url}/models", None, timeout)
    models = data.get("data")
    if not isinstance(models, list):
        raise RuntimeError("model directory response has no data array")
    return {item["id"] for item in models if isinstance(item, dict) and isinstance(item.get("id"), str)}


def model_families(model_id: str) -> frozenset[str]:
    members = GROUP_MEMBERS.get(model_id)
    if members is None and model_id.startswith("group/"):
        slug = model_id.split("/", 1)[1].lower()
        for marker in FAMILIES:
            if marker in slug:
                return frozenset({marker})
        raise RuntimeError(f"cannot determine model family for group {model_id}; refusing to dispatch")
    families: set[str] = set()
    for member in members or (model_id,):
        name = member.rsplit("/", 1)[-1].lower()
        matched = next((marker for marker in FAMILIES if marker in name), None)
        if matched is None:
            raise RuntimeError(f"cannot determine model family for {member}; refusing to dispatch")
        families.add(matched)
    return frozenset(families)


def _category_criteria() -> dict[str, str]:
    criteria: dict[str, str] = {}
    for line in CLASSIFIER_RULES.splitlines():
        match = re.match(r"^(R\d{2}_[A-Z_]+|DEFAULT):\s*(.+)$", line)
        if match:
            criteria[match.group(1)] = match.group(2)
    return criteria


def classify(base_url: str, classifier_model: str, prompt: str, task_description: str, role: str, timeout: float) -> str:
    questions = {
        "category": {
            "type": "choice",
            "instructions": CLASSIFIER_RULES,
            "criteria": _category_criteria(),
        }
    }
    payload = {
        "model": classifier_model,
        "state": {"role": role, "task": task_description, "prompt": prompt},
        "questions": questions,
    }
    try:
        result = request_json(f"{base_url}/systemone", payload, timeout)
        answers = result.get("answers")
        if isinstance(answers, dict):
            answer = answers.get("category")
            if isinstance(answer, dict):
                choice = answer.get("choice")
                if isinstance(choice, str) and choice in CATEGORY_MODEL_CHAINS:
                    return choice
                if isinstance(choice, str):
                    raise RuntimeError(f"classifier returned unknown category: {choice}")
    except RuntimeError as exc:
        if "HTTP 400" not in str(exc):
            raise

    # Chat-model classifier fallback: ask for a category ID as plain text.
    result = completion(base_url, classifier_model, prompt, 512, timeout)
    choices = result.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("classifier response has no choices")
    message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    text = (message.get("content") or "") + "\n" + (message.get("reasoning_content") or "")
    match = re.search(r"(?<![A-Za-z0-9_])(R\d{2}_[A-Z_]+|DEFAULT)(?![A-Za-z0-9_])", text)
    if not match:
        raise RuntimeError("classifier response has no recognized category ID")
    category = match.group(1)
    if category not in CATEGORY_MODEL_CHAINS:
        raise RuntimeError(f"classifier returned unknown category: {category}")
    return category


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    task_group = parser.add_mutually_exclusive_group(required=True)
    task_group.add_argument("--task", help="complete role-specific task description")
    task_group.add_argument("--task-file", type=Path, help="UTF-8 file containing the complete role-specific task description")
    parser.add_argument(
        "--model",
        help="optional explicit concrete model ID to validate against the directory and forbidden families",
    )
    parser.add_argument(
        "--exclude-family", action="append", default=[],
        help="model family forbidden for this route; repeat for multiple families",
    )
    parser.add_argument("--base-url", default=os.environ.get("MAGPIE_API_BASE", DEFAULT_BASE_URL))
    parser.add_argument("--classifier-model", default=os.environ.get("MAGPIE_CLASSIFIER_MODEL", DEFAULT_CLASSIFIER_MODEL))
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        parser.error("--base-url must be an http(s) URL")
    exclusions = sorted({family.strip().lower() for family in args.exclude_family if family.strip()})
    exclusion_set = set(exclusions)

    try:
        if args.model:
            model_id = args.model.strip()
        else:
            task_description = args.task if args.task is not None else args.task_file.read_text(encoding="utf-8")
            if not task_description.strip():
                parser.error("task description must not be empty")
            role_instructions = {
                "worker": "为一个编码实现 Worker 选路：它只在 owns_paths 和独立 worktree 内写入，实现所述任务，运行列出的检查并报告结果。",
                "verifier": "为一个独立只读 Verifier 选路：它检查提供的 diff 和证据，不得编辑文件，并必须使用与所有实现 Worker 不同的模型家族。",
            }
            prompt = (
                f"{CLASSIFIER_RULES}\n\n"
                f"角色：{args.role}。{role_instructions[args.role]}\n"
                f"任务描述：\n{task_description.strip()}"
            )
            category = classify(base_url, args.classifier_model, prompt, task_description.strip(), args.role, args.timeout)
            candidates = CATEGORY_MODEL_CHAINS[category]
            available = get_available_models(base_url, args.timeout)
            for candidate in candidates:
                if candidate not in available:
                    continue
                if model_families(candidate) & exclusion_set:
                    continue
                print(candidate)
                return 0
            raise RuntimeError("no available model outside the forbidden families")

        available = get_available_models(base_url, args.timeout)
        if model_id not in available:
            raise RuntimeError(f"routed model is not in the current model directory: {model_id}")
        families = model_families(model_id)
        forbidden = sorted(families & exclusion_set)
        if forbidden:
            raise RuntimeError(
                f"model returned forbidden family {', '.join(forbidden)} ({model_id}); "
                "do not dispatch; request another route or report the conflict"
            )
        print(model_id)
        return 0
    except (OSError, RuntimeError) as exc:
        print(f"route-model: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
