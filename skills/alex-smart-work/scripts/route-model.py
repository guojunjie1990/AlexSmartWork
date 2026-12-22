#!/usr/bin/env python3
"""Route one Worker or Verifier task through the configured Magpie decision route."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:3425/v1"
DEFAULT_ROUTE_MODEL = "group/auto"
ROLES = {"worker", "verifier"}
DEFAULT_RULES_FILE = Path(__file__).resolve().parent.parent / "references" / "pstack-models.md"


def load_classifier_rules(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    start_marker = "<!-- classifier-rules:start -->"
    end_marker = "<!-- classifier-rules:end -->"
    if start_marker not in text or end_marker not in text:
        raise RuntimeError(f"classifier rule markers are missing from {path}")
    rules = text.split(start_marker, 1)[1].split(end_marker, 1)[0].strip()
    if not rules:
        raise RuntimeError(f"classifier rules are empty in {path}")
    return rules


def request_json(url: str, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    api_key = os.environ.get("MAGPIE_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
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


def get_available_models(base_url: str, timeout: float) -> set[str]:
    request = urllib.request.Request(
        f"{base_url.rstrip('/')}/models", headers={"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read())
    except Exception as exc:
        raise RuntimeError(f"cannot read current model directory: {exc}") from exc
    models = data.get("data") if isinstance(data, dict) else None
    if not isinstance(models, list):
        raise RuntimeError("model directory response has no data array")
    return {item["id"] for item in models if isinstance(item, dict) and isinstance(item.get("id"), str)}


def model_family(model_id: str) -> str:
    name = model_id.rsplit("/", 1)[-1].lower()
    checks = (
        ("claude", "claude"),
        ("gemini", "gemini"),
        ("gpt", "gpt"),
        ("grok", "grok"),
        ("deepseek", "deepseek"),
        ("kimi", "kimi"),
        ("qwen", "qwen"),
        ("glm", "glm"),
        ("minimax", "minimax"),
        ("doubao", "doubao"),
        ("coze", "coze"),
    )
    for marker, family in checks:
        if marker in name:
            return family
    return name.split("-", 1)[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    task_group = parser.add_mutually_exclusive_group(required=True)
    task_group.add_argument("--task", help="complete role-specific task description")
    task_group.add_argument("--task-file", type=Path, help="UTF-8 file containing the complete role-specific task description")
    parser.add_argument(
        "--exclude-family", action="append", default=[],
        help="model family forbidden for this route; repeat for multiple families",
    )
    parser.add_argument("--base-url", default=os.environ.get("MAGPIE_API_BASE", DEFAULT_BASE_URL))
    parser.add_argument("--route-model", default=os.environ.get("MAGPIE_ROUTE_MODEL", DEFAULT_ROUTE_MODEL))
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument("--rules-file", type=Path, default=DEFAULT_RULES_FILE)
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        parser.error("--base-url must be an http(s) URL")
    try:
        task_description = args.task if args.task is not None else args.task_file.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"route-model: cannot read task file: {exc}", file=sys.stderr)
        return 2
    if not task_description.strip():
        parser.error("task description must not be empty")

    role_instructions = {
        "worker": "Route a coding implementation Worker. It writes only within owns_paths and its isolated worktree, implements the stated task, runs the listed checks, and reports results.",
        "verifier": "Route an independent read-only Verifier. It inspects the supplied diff and evidence, must not edit files, and must use a model family different from every implementation Worker.",
    }
    exclusions = sorted({family.strip().lower() for family in args.exclude_family if family.strip()})
    exclusion_text = ", ".join(exclusions) if exclusions else "none"
    try:
        classifier_rules = load_classifier_rules(args.rules_file)
    except (OSError, RuntimeError) as exc:
        print(f"route-model: {exc}", file=sys.stderr)
        return 2
    prompt = (
        f"{classifier_rules}\n\n"
        f"Role: {args.role}. {role_instructions[args.role]}\n"
        f"Forbidden model families: {exclusion_text}.\n"
        "Classify this task and let the configured decision router select the model. "
        "Do not invent a model ID or output a model name in the message body.\n\n"
        f"Task description:\n{task_description.strip()}"
    )
    payload = {
        "model": args.route_model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 32,
        "reasoning_effort": "low",
    }
    try:
        result = request_json(f"{base_url}/chat/completions", payload, args.timeout)
        model_id = result.get("model")
        if not isinstance(model_id, str) or not model_id.strip():
            raise RuntimeError("routing response has no concrete top-level model ID")
        model_id = model_id.strip()
        available = get_available_models(base_url, args.timeout)
        if model_id not in available:
            raise RuntimeError(f"routed model is not in the current model directory: {model_id}")
        family = model_family(model_id)
        if family in exclusions:
            raise RuntimeError(
                f"decision router returned forbidden family {family} ({model_id}); "
                "do not dispatch; request another route or report the conflict"
            )
        # stdout is intentionally just the concrete model ID for command substitution.
        print(model_id)
        return 0
    except RuntimeError as exc:
        print(f"route-model: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
