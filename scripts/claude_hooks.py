#!/usr/bin/env python3
"""Thin Claude Code lifecycle hook adapter over scripts/policy_core.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from policy_core import (  # noqa: E402, F401
    ASSESSMENT_URL_RE,
    FORBIDDEN_NLM_PATHS,
    INJECTION_RE,
    NOTEBOOKLM_FORBIDDEN_PATHS,
    SSO_HTML_RE,
    check_auth_expiry_response,
    clear_chat_reset_if_dirty as _clear_chat_reset_if_dirty,
    detect_course_dir as _detect_course_dir,
    evaluate_post_tool_use,
    evaluate_pre_tool_use,
    evaluate_session_start,
    evaluate_stop,
    evaluate_user_prompt,
    load_course_strictness as _load_course_strictness,
    norm_path as _norm_path,
    normalize_tool_name as _normalize_tool_name,
)


def _deny(reason: str) -> tuple[int, dict[str, Any]]:
    return 2, {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _allow_with_context(event_name: str, message: str) -> tuple[int, dict[str, Any]]:
    return 0, {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": message,
        }
    }


def handle_session_start(payload: dict[str, Any]) -> tuple[int, str]:
    res = evaluate_session_start(payload)
    return 0, res["context"]


def handle_user_prompt_submit(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    res = evaluate_user_prompt(payload)
    if not res["context"]:
        return 0, {}
    return _allow_with_context("UserPromptSubmit", res["context"])


def handle_pre_tool_use(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    res = evaluate_pre_tool_use(payload)
    if res["action"] == "deny":
        return _deny(res["reason"])
    if res["context"]:
        return _allow_with_context("PreToolUse", res["context"])
    return 0, {}


def handle_post_tool_use(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    res = evaluate_post_tool_use(payload)
    if not res["context"]:
        return 0, {}
    return _allow_with_context("PostToolUse", res["context"])


def handle_stop(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    res = evaluate_stop(payload)
    if not res["context"]:
        return 0, {}
    return 0, {"systemMessage": res["context"]}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = argv if argv is not None else sys.argv[1:]
    if not args:
        print(
            "Usage: claude_hooks.py <session-start|user-prompt-submit|pre-tool-use|post-tool-use|stop>",
            file=sys.stderr,
        )
        return 1
    event = args[0].strip().lower()
    raw_stdin = sys.stdin.read() if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw_stdin) if raw_stdin.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}

    if event == "session-start":
        code, text = handle_session_start(payload)
        if text:
            print(text)
        return code

    dispatch = {
        "user-prompt-submit": handle_user_prompt_submit,
        "pre-tool-use": handle_pre_tool_use,
        "post-tool-use": handle_post_tool_use,
        "stop": handle_stop,
    }
    fn = dispatch.get(event)
    if fn is None:
        print(f"Unknown hook event: {event}", file=sys.stderr)
        return 1

    code, out = fn(payload)
    if out:
        print(json.dumps(out, ensure_ascii=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
