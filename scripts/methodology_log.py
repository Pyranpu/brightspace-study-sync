#!/usr/bin/env python3
"""BSS-021 AI Disclosure Logger for Brightspace Study Sync (uOttawa Academic Regulation A-4).

Stop-hook-compatible stdlib script that quietly records AI usage metadata to
`<course_dir>/methodology_log.md` when an active course workspace is detected.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

LOG_FILENAME = "methodology_log.md"
COURSE_CONFIG_FILENAME = "course_config.json"


def parse_stdin_payload(raw: str) -> dict[str, Any]:
    """Parse stdin JSON into a dict, returning {} on empty or malformed input."""
    text = (raw or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _find_course_root(start: Path) -> Path | None:
    """Walk `start` and its ancestors to locate `course_config.json`."""
    try:
        resolved = start.expanduser()
    except OSError:
        resolved = start
    for anc in (resolved, *resolved.parents):
        try:
            if (anc / COURSE_CONFIG_FILENAME).is_file():
                return anc
        except OSError:
            continue
    return None


def resolve_course_dir(
    payload: dict[str, Any],
    explicit_course_dir: str | Path | None = None,
) -> Path | None:
    """Resolve the active course folder from `--course-dir`, `workspacePaths[0]`, or `cwd`."""
    if explicit_course_dir is not None and str(explicit_course_dir).strip():
        return _find_course_root(Path(str(explicit_course_dir).strip()))

    candidates: list[Path] = []
    ws_paths = payload.get("workspacePaths")
    if isinstance(ws_paths, list):
        for item in ws_paths:
            if isinstance(item, str) and item.strip():
                candidates.append(Path(item.strip()))

    cwd_val = payload.get("cwd")
    if isinstance(cwd_val, str) and cwd_val.strip():
        candidates.append(Path(cwd_val.strip()))

    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        for key in ("course_dir", "file_path", "path"):
            val = tool_input.get(key)
            if isinstance(val, str) and val.strip():
                p = Path(val.strip())
                candidates.append(p if p.is_dir() else p.parent)

    if not candidates:
        candidates.append(Path(os.getcwd()))

    for cand in candidates:
        found = _find_course_root(cand)
        if found is not None:
            return found
    return None


def _load_course_config(course_dir: Path) -> dict[str, Any]:
    cfg_path = course_dir / COURSE_CONFIG_FILENAME
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def _clean_line(value: Any, max_len: int = 300) -> str:
    text = " ".join(str(value or "").split()).strip()
    if len(text) > max_len:
        return text[: max_len - 3].rstrip() + "..."
    return text


def _format_tools_and_models(payload: dict[str, Any]) -> str:
    items: list[str] = []
    seen: set[str] = set()

    def _add(val: Any) -> None:
        s = _clean_line(val, max_len=120)
        if s and s.lower() not in seen:
            seen.add(s.lower())
            items.append(s)

    tools_used = payload.get("tools_used")
    if isinstance(tools_used, list):
        for t in tools_used:
            _add(t)
    elif isinstance(tools_used, str) and tools_used.strip():
        for part in tools_used.split(","):
            _add(part)

    if payload.get("tool_name"):
        _add(payload.get("tool_name"))

    model = _clean_line(payload.get("model"), max_len=120)
    if model:
        _add(f"model: {model}")

    return ", ".join(items) if items else "AI coding/study assistant (unspecified tool)"


def format_log_header(course_code: str) -> str:
    """Return the initial markdown header for `methodology_log.md`."""
    return (
        "# AI Methodology and Disclosure Log (uOttawa Academic Regulation A-4)\n\n"
        f"Course: {course_code}\n"
        "Purpose: Chronological record of AI tool usage, workflow stage, human verification, "
        "and scope/limits to support academic integrity disclosure under uOttawa Academic Regulation A-4.\n\n"
    )


def format_log_entry(
    payload: dict[str, Any],
    course_code: str,
    timestamp: str | None = None,
) -> str:
    """Format a single uOttawa Academic Regulation A-4 disclosure entry."""
    ts = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stage = _clean_line(payload.get("stage") or payload.get("workflow_stage"), max_len=120) or "Session Stop"
    tools_models = _format_tools_and_models(payload)

    prompt_summary = _clean_line(payload.get("prompt_summary"), max_len=300)
    summary = _clean_line(
        payload.get("summary")
        or payload.get("last_assistant_message")
        or payload.get("assistant_message"),
        max_len=300,
    )
    if prompt_summary and summary and prompt_summary != summary:
        activity = f"Prompt: {prompt_summary} | Output: {summary}"
    else:
        activity = prompt_summary or summary or "AI-assisted session activity recorded at stop hook."

    verification = (
        _clean_line(payload.get("verification_notes"), max_len=400)
        or "Pending human review, primary-source check, and authorial verification."
    )
    scope_limits = (
        _clean_line(payload.get("scope_limits") or payload.get("limits"), max_len=400)
        or "AI-assisted support only; student retains full intellectual ownership and responsibility for accuracy, citations, and final submissions."
    )

    return (
        f"## {ts} | {course_code} | {stage}\n\n"
        f"- **AI Tools / Models Used:** {tools_models}\n"
        f"- **Workflow Stage:** {stage}\n"
        f"- **Activity Summary:** {activity}\n"
        f"- **Human Verification / Intellectual Ownership:** {verification}\n"
        f"- **Scope and Limits:** {scope_limits}\n\n"
    )


def append_methodology_log(
    payload: dict[str, Any],
    explicit_course_dir: str | Path | None = None,
    timestamp: str | None = None,
) -> Path | None:
    """Resolve the course folder and append an A-4 disclosure entry, or return None."""
    course_dir = resolve_course_dir(payload, explicit_course_dir=explicit_course_dir)
    if course_dir is None:
        return None

    cfg = _load_course_config(course_dir)
    course_code = _clean_line(cfg.get("course_code") or course_dir.name, max_len=80) or course_dir.name
    log_path = course_dir / LOG_FILENAME

    needs_header = not log_path.exists() or log_path.stat().st_size == 0
    entry = format_log_entry(payload, course_code=course_code, timestamp=timestamp)
    chunk = (format_log_header(course_code) + entry) if needs_header else entry

    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(chunk)
    return log_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="BSS-021 AI Disclosure Logger (uOttawa Academic Regulation A-4)."
    )
    parser.add_argument("--course-dir", default=None, help="Explicit course directory path.")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="emit_json",
        help="Emit ASCII-safe JSON status to stdout.",
    )
    try:
        args, _unknown = parser.parse_known_args(argv)
    except SystemExit:
        return 0

    raw_stdin = ""
    try:
        if not sys.stdin.isatty():
            raw_stdin = sys.stdin.read()
    except OSError:
        raw_stdin = ""

    payload = parse_stdin_payload(raw_stdin)

    try:
        log_path = append_methodology_log(payload, explicit_course_dir=args.course_dir)
    except OSError:
        return 0

    if args.emit_json:
        out = {
            "logged": log_path is not None,
            "log_path": str(log_path) if log_path is not None else None,
        }
        print(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
