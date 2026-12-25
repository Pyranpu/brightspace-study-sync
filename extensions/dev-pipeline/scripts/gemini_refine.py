#!/usr/bin/env python3
"""Python 3 stdlib Gemini Prompt-Refinement Bridge packager and state manager."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any


def _find_bss_repo_root(start: Path) -> Path | None:
    """Walk upward from start (or BSS_REPO_ROOT) to locate the BSS repo root."""
    env_root = os.environ.get("BSS_REPO_ROOT", "").strip()
    if env_root:
        cand = Path(env_root).expanduser().resolve()
        if (cand / "scripts" / "course_sync.py").is_file():
            return cand
    for parent in (start, *start.parents):
        if (parent / "plugin.json").is_file() and (parent / "scripts" / "course_sync.py").is_file():
            return parent
    return None


SCRIPTS_DIR = Path(__file__).resolve().parent
_BSS_REPO_ROOT = _find_bss_repo_root(SCRIPTS_DIR)
_CORE_SCRIPTS_DIR = (_BSS_REPO_ROOT / "scripts") if _BSS_REPO_ROOT is not None else None
if _CORE_SCRIPTS_DIR is not None and str(_CORE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_CORE_SCRIPTS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
elif sys.path[0] != str(SCRIPTS_DIR):
    sys.path.remove(str(SCRIPTS_DIR))
    sys.path.insert(0, str(SCRIPTS_DIR))

try:
    from course_sync import (  # noqa: E402
        load_course_state,
        save_json_atomic,
        slugify,
        utc_now_iso,
    )
    from workspace_detect import (  # noqa: E402
        detect_companion_plugins,
        detect_workspace_scope,
    )
except ImportError as exc:
    raise ImportError(
        "BSS core scripts (course_sync.py, workspace_detect.py) not found. "
        "Set BSS_REPO_ROOT to your brightspace-study-sync checkout."
    ) from exc

from pipeline_sync import (  # noqa: E402
    WorkspaceBoundaryError,
    check_workspace_boundary,
    load_pipeline_binding,
    load_pipeline_state,
)

DEFAULT_TRIGGERS = ["/plan", "/ponytail-review", "/grill-me", "@match-my-writing-style"]
VALID_STATUSES = {
    "idle",
    "connected",
    "waiting",
    "prompt_ready",
    "sign_in_needed",
    "fallback_local",
}
VALID_SESSION_MODES = {"continue", "new"}
DEFAULT_MAX_CONTEXT_CHARS = 4000
HISTORY_REL_DIR = Path(".brightspace-sync") / "gemini_refinements"
FALLBACK_STATE_REL_PATH = Path(".brightspace-sync") / "gemini_state.json"

_WRAPPED_TRIGGER_RE = re.compile(
    r"""(?P<q>[`"'])(?P<tok>[/@][A-Za-z0-9][A-Za-z0-9._-]*)(?P=q)"""
)
_OUTER_FENCE_RE = re.compile(r"^\s*```[A-Za-z0-9_-]*\r?\n([\s\S]*?)\r?\n```\s*$")


def default_gemini_state(ponytail_installed: bool | None = None) -> dict[str, Any]:
    """Return default Gemini web bridge metadata."""
    has_ponytail = (
        detect_companion_plugins().get("ponytail", False)
        if ponytail_installed is None
        else bool(ponytail_installed)
    )
    triggers = [
        tok
        for tok in DEFAULT_TRIGGERS
        if has_ponytail or tok != "/ponytail-review"
    ]
    return {
        "thread_url": "",
        "session_mode": "continue",
        "status": "idle",
        "status_message": "",
        "last_refined_at": None,
        "last_entry_id": None,
        "last_prompt": "",
        "default_triggers": triggers,
    }


def _normalize_state_dict(
    raw: Any, ponytail_installed: bool | None = None
) -> dict[str, Any]:
    base = default_gemini_state(ponytail_installed=ponytail_installed)
    if not isinstance(raw, dict):
        return base
    mode = str(raw.get("session_mode") or "continue").strip()
    status = str(raw.get("status") or "idle").strip()
    triggers = raw.get("default_triggers")
    base["thread_url"] = str(raw.get("thread_url") or "").strip()
    base["session_mode"] = mode if mode in VALID_SESSION_MODES else "continue"
    base["status"] = status if status in VALID_STATUSES else "idle"
    base["status_message"] = str(raw.get("status_message") or "").strip()
    base["last_refined_at"] = raw.get("last_refined_at") or None
    base["last_entry_id"] = raw.get("last_entry_id") or None
    base["last_prompt"] = str(raw.get("last_prompt") or "")
    if isinstance(triggers, list):
        norm = normalize_bare_triggers([str(t) for t in triggers])
        base["default_triggers"] = norm if norm else list(DEFAULT_TRIGGERS)
    return base


def _course_config_exists(workspace_dir: Path) -> bool:
    return (workspace_dir / "course_config.json").is_file()


def load_gemini_state(
    workspace_dir: Path, ponytail_installed: bool | None = None
) -> dict[str, Any]:
    """Load persisted Gemini web state from course_config.json or .brightspace-sync/."""
    wdir = Path(workspace_dir).expanduser()
    if _course_config_exists(wdir):
        config, _ = load_course_state(wdir)
        sync_cfg = config.get("sync", {}) if isinstance(config, dict) else {}
        return _normalize_state_dict(
            sync_cfg.get("gemini_web") if isinstance(sync_cfg, dict) else None,
            ponytail_installed=ponytail_installed,
        )
    fallback_path = wdir / FALLBACK_STATE_REL_PATH
    if fallback_path.is_file():
        try:
            raw = json.loads(fallback_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = {}
        return _normalize_state_dict(raw, ponytail_installed=ponytail_installed)
    return default_gemini_state(ponytail_installed=ponytail_installed)


def save_gemini_state(workspace_dir: Path, updates: dict[str, Any]) -> dict[str, Any]:
    """Merge updates and persist Gemini web state atomically."""
    wdir = Path(workspace_dir).expanduser()
    current = load_gemini_state(wdir)
    merged = dict(current)
    for key, value in updates.items():
        if key in current:
            merged[key] = value
    normalized = _normalize_state_dict(merged)

    if _course_config_exists(wdir):
        config, _ = load_course_state(wdir)
        sync_cfg = config.setdefault("sync", {})
        if not isinstance(sync_cfg, dict):
            sync_cfg = {}
            config["sync"] = sync_cfg
        sync_cfg["gemini_web"] = normalized
        save_json_atomic(wdir / "course_config.json", config)
    else:
        fallback_path = wdir / FALLBACK_STATE_REL_PATH
        existing_raw: dict[str, Any] = {}
        if fallback_path.is_file():
            try:
                loaded = json.loads(fallback_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing_raw = loaded
            except (OSError, json.JSONDecodeError):
                existing_raw = {}
        out_payload = dict(normalized)
        if isinstance(existing_raw.get("pipeline"), dict):
            out_payload["pipeline"] = existing_raw["pipeline"]
        save_json_atomic(fallback_path, out_payload)
    return normalized


def normalize_bare_triggers(triggers: list[str] | None) -> list[str]:
    """Normalize slash commands and @ mentions as bare tokens without quotes or backticks."""
    if not triggers:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in triggers:
        for piece in str(raw).split(","):
            tok = piece.strip().strip("`\"'")
            if not tok or not (tok.startswith("/") or tok.startswith("@")):
                continue
            if tok not in seen:
                seen.add(tok)
                out.append(tok)
    return out


def trim_context_text(
    text: str, max_chars: int = DEFAULT_MAX_CONTEXT_CHARS
) -> tuple[str, bool, int]:
    """Trim large context text to a character budget while preserving head and tail."""
    raw = str(text or "").strip()
    if max_chars < 200:
        max_chars = 200
    if len(raw) <= max_chars:
        return raw, False, 0

    marker_reserve = 64
    usable = max(80, max_chars - marker_reserve)
    head_budget = int(usable * 0.6)
    tail_budget = usable - head_budget

    head = raw[:head_budget]
    nl_head = head.rfind("\n")
    if nl_head >= int(head_budget * 0.65):
        head = head[:nl_head]

    tail = raw[-tail_budget:] if tail_budget > 0 else ""
    nl_tail = tail.find("\n")
    if nl_tail >= 0 and (len(tail) - nl_tail) >= int(tail_budget * 0.55):
        tail = tail[nl_tail + 1 :]

    omitted = max(0, len(raw) - len(head) - len(tail))
    marker = f"\n... [trimmed {omitted} chars to stay within budget] ...\n"
    combined = f"{head.rstrip()}{marker}{tail.lstrip()}"
    if len(combined) > max_chars:
        hard_tail = max(0, max_chars - len(head) - len(marker))
        combined = f"{head.rstrip()}{marker}{tail[-hard_tail:].lstrip() if hard_tail else ''}"
    return combined, True, omitted


def sanitize_returned_prompt(text: str) -> str:
    """Strip outer code fences and unwrap quotes/backticks around slash commands and @ mentions."""
    cleaned = str(text or "").strip()
    match = _OUTER_FENCE_RE.match(cleaned)
    if match:
        cleaned = match.group(1).strip()
    cleaned = _WRAPPED_TRIGGER_RE.sub(lambda m: m.group("tok"), cleaned)
    return cleaned


def validate_bare_triggers(
    text: str, triggers: list[str] | None = None
) -> dict[str, Any]:
    """Check that slash commands and @ mentions appear bare without backticks or quotes."""
    wrapped = [m.group(0) for m in _WRAPPED_TRIGGER_RE.finditer(text or "")]
    expected = normalize_bare_triggers(triggers)
    missing: list[str] = []
    for tok in expected:
        pattern = re.compile(rf"(?<![A-Za-z0-9_`\"']){re.escape(tok)}(?![A-Za-z0-9_`\"'])")
        if not pattern.search(text or ""):
            missing.append(tok)
    return {
        "valid": len(wrapped) == 0 and len(missing) == 0,
        "wrapped_tokens": wrapped,
        "missing_triggers": missing,
    }


def _describe_workspace(workspace_dir: Path | None) -> str:
    if workspace_dir is None:
        return "Quick Refine (No Folder Context)"
    scope_info = detect_workspace_scope(workspace_dir)
    scope = scope_info.get("scope")
    if scope == "course_folder":
        root_dir = Path(scope_info["root_dir"])
        try:
            cfg = json.loads((root_dir / "course_config.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cfg = {}
        code = str(cfg.get("course_code") or root_dir.name).strip()
        title = str(cfg.get("course_title") or "").strip()
        mode = str(cfg.get("source_lock_mode") or "local_only").strip()
        label = f"{code} ({title})" if title else code
        return f"Course workspace: {label} | Source lock: {mode}"
    if scope == "main_plugin_repo":
        return "Main Plugin Project (brightspace-study-sync)"
    return "Quick Refine (No Folder Context)"


def build_handoff_packet(
    comments: str,
    agy_output: str = "",
    workspace_dir: Path | None = None,
    triggers: list[str] | None = None,
    max_context_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
    context_label: str = "",
) -> dict[str, Any]:
    """Build a compact, structured handoff packet for Gemini web prompt refinement."""
    clean_comments = str(comments or "").strip()
    if not clean_comments:
        raise ValueError("Feedback comments are required to build a Gemini handoff packet.")

    bare_triggers = normalize_bare_triggers(triggers)
    trimmed_output, truncated, omitted_chars = trim_context_text(
        agy_output, max_chars=max_context_chars
    )
    ws_summary = _describe_workspace(workspace_dir)

    lines: list[str] = [
        "Apply the agy-prompt-refiner skill and refine the user's rough feedback into ONE copy-ready Antigravity execution prompt.",
        "",
        "Rules for your reply:",
        "- Return ONLY the final execution prompt with zero preamble, explanation, or outer code fence.",
        "- Tailor the prompt strictly to the user's feedback comments and the provided context.",
        "- Leave every slash command (such as /plan, /ponytail-review, /grill-me) and @ mention (such as @match-my-writing-style) BARE with NO backticks and NO quotation marks so Antigravity links them immediately.",
        "- Do not invent files, symbols, or requirements outside the feedback.",
        "",
        f"Context: {ws_summary}",
    ]
    if workspace_dir is not None:
        binding = load_pipeline_binding(workspace_dir)
        cursor = load_pipeline_state(workspace_dir)
        doc_id = binding.get("dev_pipeline_doc_id") or ""
        sheet_id = binding.get("build_tracker_sheet_id") or ""
        spec_rev = cursor.get("spec_rev") or ""
        if doc_id or sheet_id or spec_rev:
            lines.append(
                f"Pipeline: Spec Rev {spec_rev or 'unset'} | "
                f"Doc {doc_id or 'unset'} | Sheet {sheet_id or 'unset'}"
            )
    if context_label:
        lines.append(f"Source target: {context_label.strip()}")
    if bare_triggers:
        lines.append(
            "Include these bare triggers at the top of the returned prompt: "
            + " ".join(bare_triggers)
        )
    lines.extend(["", "User feedback comments:", clean_comments])
    if trimmed_output:
        lines.extend(["", "Latest Antigravity output / snippet:", trimmed_output])

    packet = "\n".join(lines).strip() + "\n"
    return {
        "packet": packet,
        "triggers": bare_triggers,
        "truncated": truncated,
        "omitted_chars": omitted_chars,
        "context_summary": ws_summary,
    }


def _history_dir(workspace_dir: Path) -> Path:
    return Path(workspace_dir).expanduser() / HISTORY_REL_DIR


def save_refinement_entry(
    workspace_dir: Path,
    *,
    comments: str,
    handoff_packet: str,
    triggers: list[str],
    session_mode: str,
    thread_url: str = "",
    context_label: str = "",
    truncated: bool = False,
    omitted_chars: int = 0,
    claude_fallback: bool = False,
) -> tuple[str, Path, Path]:
    """Persist a handoff bundle and metadata entry under .brightspace-sync/gemini_refinements/."""
    hdir = _history_dir(workspace_dir)
    hdir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = slugify(comments[:40], fallback="refine")[:28]
    entry_id = f"{stamp}_{slug}"
    counter = 1
    while (hdir / f"{entry_id}.json").exists():
        counter += 1
        entry_id = f"{stamp}_{slug}_{counter}"

    handoff_path = hdir / f"{entry_id}.handoff.md"
    history_path = hdir / f"{entry_id}.json"
    handoff_path.write_text(handoff_packet, encoding="utf-8")

    payload = {
        "entry_id": entry_id,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "session_mode": session_mode,
        "thread_url": thread_url,
        "triggers": triggers,
        "context_label": context_label,
        "comments": comments,
        "truncated": truncated,
        "omitted_chars": omitted_chars,
        "claude_fallback": claude_fallback,
        "handoff_file": handoff_path.name,
        "status": "fallback_local" if claude_fallback else "waiting",
        "returned_prompt": "",
        "bare_trigger_check": None,
    }
    save_json_atomic(history_path, payload)
    return entry_id, handoff_path, history_path


def update_refinement_entry(
    workspace_dir: Path,
    entry_id: str,
    *,
    returned_prompt: str,
    thread_url: str = "",
    status: str = "prompt_ready",
    bare_trigger_check: dict[str, Any] | None = None,
) -> Path | None:
    """Update a logged refinement entry with Gemini's returned prompt."""
    hdir = _history_dir(workspace_dir)
    history_path = hdir / f"{entry_id}.json"
    if not history_path.is_file():
        return None
    data = json.loads(history_path.read_text(encoding="utf-8"))
    data["updated_at"] = utc_now_iso()
    data["returned_prompt"] = returned_prompt
    if thread_url:
        data["thread_url"] = thread_url
    data["status"] = status if status in VALID_STATUSES else "prompt_ready"
    data["bare_trigger_check"] = bare_trigger_check
    save_json_atomic(history_path, data)
    return history_path


def list_refinement_history(workspace_dir: Path, limit: int = 10) -> list[dict[str, Any]]:
    """Return newest refinement history summaries under .brightspace-sync/gemini_refinements/."""
    hdir = _history_dir(workspace_dir)
    if not hdir.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    for path in sorted(hdir.glob("*.json"), reverse=True):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(raw, dict):
            continue
        rows.append(
            {
                "entry_id": raw.get("entry_id") or path.stem,
                "created_at": raw.get("created_at"),
                "session_mode": raw.get("session_mode") or "continue",
                "status": raw.get("status") or "idle",
                "comments_preview": str(raw.get("comments") or "")[:120],
                "triggers": raw.get("triggers") or [],
                "has_prompt": bool(raw.get("returned_prompt")),
                "handoff_file": raw.get("handoff_file") or "",
            }
        )
        if len(rows) >= limit:
            break
    return rows


def try_copy_to_clipboard(text: str) -> bool:
    """Best-effort clipboard copy using OS platform commands; returns False if unavailable."""
    if sys.platform.startswith("win"):
        candidates = [["clip"]]
    elif sys.platform == "darwin":
        candidates = [["pbcopy"]]
    else:
        candidates = [["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]]

    for cmd in candidates:
        try:
            proc = subprocess.run(
                cmd,
                input=text,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                timeout=5,
            )
            if proc.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError, UnicodeEncodeError):
            continue
    return False


def _guard_workspace(args: argparse.Namespace) -> Path:
    return check_workspace_boundary(
        Path(args.workspace),
        active_root=Path.cwd(),
        allow_outside=bool(getattr(args, "allow_outside_workspace", False)),
    )


def _read_text_arg(
    text_arg: str | None,
    file_arg: str | None,
    *,
    active_root: Path | None = None,
    allow_outside: bool = False,
) -> str:
    if file_arg:
        target = check_workspace_boundary(
            Path(file_arg),
            active_root=active_root or Path.cwd(),
            allow_outside=allow_outside,
        )
        return target.read_text(encoding="utf-8", errors="replace")
    return text_arg or ""


def cmd_package(args: argparse.Namespace) -> int:
    wdir = _guard_workspace(args)
    state = load_gemini_state(wdir)
    mode_map = {"reuse": "continue", "fresh": "new"}
    raw_mode = mode_map.get(args.mode, args.mode) if args.mode else None
    mode = raw_mode or state.get("session_mode") or "continue"
    if mode not in VALID_SESSION_MODES:
        mode = "continue"
    active_thread = "" if mode == "new" else str(state.get("thread_url") or "")

    agy_output = _read_text_arg(
        args.output_text,
        args.input_file,
        active_root=wdir,
        allow_outside=bool(getattr(args, "allow_outside_workspace", False)),
    )
    triggers = args.triggers if args.triggers is not None else state.get("default_triggers")
    built = build_handoff_packet(
        comments=args.comments,
        agy_output=agy_output,
        workspace_dir=wdir,
        triggers=triggers,
        max_context_chars=args.max_chars,
        context_label=args.context_label or (args.input_file or ""),
    )

    entry_id, handoff_path, history_path = save_refinement_entry(
        wdir,
        comments=args.comments.strip(),
        handoff_packet=built["packet"],
        triggers=built["triggers"],
        session_mode=mode,
        thread_url=active_thread,
        context_label=args.context_label or (args.input_file or ""),
        truncated=built["truncated"],
        omitted_chars=built["omitted_chars"],
        claude_fallback=bool(args.claude_fallback),
    )

    next_status = "fallback_local" if args.claude_fallback else "waiting"
    next_msg = (
        f"Saved local handoff packet ({handoff_path.name})."
        if args.claude_fallback
        else "Waiting for Gemini response..."
    )
    updated_state = save_gemini_state(
        wdir,
        {
            "session_mode": mode,
            "thread_url": active_thread,
            "status": next_status,
            "status_message": next_msg,
            "last_entry_id": entry_id,
            "default_triggers": built["triggers"] or default_gemini_state()["default_triggers"],
        },
    )

    copied = try_copy_to_clipboard(built["packet"]) if args.copy else False
    print(
        json.dumps(
            {
                "entry_id": entry_id,
                "handoff_path": str(handoff_path),
                "history_path": str(history_path),
                "handoff_packet": built["packet"],
                "triggers": built["triggers"],
                "truncated": built["truncated"],
                "omitted_chars": built["omitted_chars"],
                "copied_to_clipboard": copied,
                "claude_fallback": bool(args.claude_fallback),
                "thread_url": updated_state["thread_url"],
                "session_mode": updated_state["session_mode"],
                "status": updated_state["status"],
            },
            indent=2,
        )
    )
    return 0


def cmd_record_response(args: argparse.Namespace) -> int:
    wdir = _guard_workspace(args)
    raw_resp = _read_text_arg(
        args.response_text,
        args.response_file,
        active_root=wdir,
        allow_outside=bool(getattr(args, "allow_outside_workspace", False)),
    )
    if not raw_resp.strip():
        raise ValueError("Response text is empty.")

    sanitized = sanitize_returned_prompt(raw_resp)
    state = load_gemini_state(wdir)
    entry_id = args.entry_id or state.get("last_entry_id")
    expected_triggers: list[str] = []
    if entry_id:
        hpath = _history_dir(wdir) / f"{entry_id}.json"
        if hpath.is_file():
            try:
                expected_triggers = json.loads(hpath.read_text(encoding="utf-8")).get("triggers") or []
            except (OSError, json.JSONDecodeError):
                expected_triggers = []

    check = validate_bare_triggers(sanitized, expected_triggers)
    status = args.status if args.status in VALID_STATUSES else "prompt_ready"
    thread_url = str(args.thread_url or state.get("thread_url") or "").strip()

    if entry_id:
        update_refinement_entry(
            wdir,
            entry_id,
            returned_prompt=sanitized,
            thread_url=thread_url,
            status=status,
            bare_trigger_check=check,
        )

    updated = save_gemini_state(
        wdir,
        {
            "thread_url": thread_url,
            "status": status,
            "status_message": "Prompt ready for review.",
            "last_refined_at": utc_now_iso(),
            "last_entry_id": entry_id,
            "last_prompt": sanitized,
        },
    )
    print(
        json.dumps(
            {
                "entry_id": entry_id,
                "sanitized_prompt": sanitized,
                "bare_trigger_check": check,
                "state": updated,
            },
            indent=2,
        )
    )
    return 0


def cmd_set_status(args: argparse.Namespace) -> int:
    wdir = _guard_workspace(args)
    if args.status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {args.status!r}")
    updates: dict[str, Any] = {
        "status": args.status,
        "status_message": str(args.message or "").strip(),
    }
    if args.thread_url is not None:
        updates["thread_url"] = str(args.thread_url).strip()
    if args.mode is not None:
        mapped_mode = {"reuse": "continue", "fresh": "new"}.get(args.mode, args.mode)
        if mapped_mode not in VALID_SESSION_MODES:
            raise ValueError(f"Invalid mode: {args.mode!r}")
        updates["session_mode"] = mapped_mode
    updated = save_gemini_state(wdir, updates)
    print(json.dumps(updated, indent=2))
    return 0


def cmd_state(args: argparse.Namespace) -> int:
    wdir = _guard_workspace(args)
    state = load_gemini_state(wdir)
    history = list_refinement_history(wdir, limit=args.limit)
    print(json.dumps({"state": state, "history": history}, indent=2))
    return 0


def build_gemini_sync_handoff(
    workspace_dir: Path,
    *,
    note: str = "",
    oversized_files: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Write a timestamped Gemini sync handoff packet and latest_handoff.json."""
    wdir = Path(workspace_dir).expanduser().resolve()
    handoff_dir = wdir / ".sync_staging" / "gemini_handoff"
    handoff_dir.mkdir(parents=True, exist_ok=True)

    oversized = list(oversized_files or [])
    ws_summary = _describe_workspace(wdir)
    lines: list[str] = [
        "# Gemini Sync Handoff",
        "",
        f"Context: {ws_summary}",
        f"Workspace: {wdir}",
    ]
    binding = load_pipeline_binding(wdir)
    cursor = load_pipeline_state(wdir)
    doc_id = binding.get("dev_pipeline_doc_id") or ""
    sheet_id = binding.get("build_tracker_sheet_id") or ""
    spec_rev = cursor.get("spec_rev") or ""
    if doc_id or sheet_id or spec_rev:
        lines.append(
            f"Pipeline: Spec Rev {spec_rev or 'unset'} | "
            f"Doc {doc_id or 'unset'} | Sheet {sheet_id or 'unset'}"
        )
    clean_note = str(note or "").strip()
    if clean_note:
        lines.extend(["", "Note:", clean_note])
    if oversized:
        lines.extend(["", "Oversized files:"])
        for item in oversized:
            rel_path = item.get("rel_path") or item.get("path") or "unknown"
            size_mb = item.get("size_mb")
            suffix = f" ({size_mb} MB)" if size_mb is not None else ""
            lines.append(f"- {rel_path}{suffix}")

    prompt = "\n".join(lines).strip() + "\n"
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    handoff_path = handoff_dir / f"handoff_{ts}.md"
    latest_json_path = handoff_dir / "latest_handoff.json"
    handoff_path.write_text(prompt, encoding="utf-8")
    save_json_atomic(
        latest_json_path,
        {
            "created_at": utc_now_iso(),
            "workspace_dir": str(wdir),
            "handoff_path": str(handoff_path),
            "note": clean_note,
            "oversized_count": len(oversized),
            "oversized_files": oversized,
            "prompt": prompt,
        },
    )
    return {
        "handoff_path": str(handoff_path),
        "latest_json_path": str(latest_json_path),
        "prompt": prompt,
        "oversized_count": len(oversized),
    }


def cmd_gemini_sync(args: argparse.Namespace) -> int:
    wdir = _guard_workspace(args)
    result = build_gemini_sync_handoff(
        wdir,
        note=str(getattr(args, "note", "") or ""),
    )
    copied = try_copy_to_clipboard(result["prompt"]) if getattr(args, "copy", False) else False
    out = dict(result)
    out["copied_to_clipboard"] = copied
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def _add_boundary_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--allow-outside-workspace",
        action="store_true",
        default=False,
        help="Allow targeting a workspace or file outside the current working directory.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Gemini Prompt-Refinement Bridge packager and state helper"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pkg = sub.add_parser("package", help="Build and log a Gemini handoff packet")
    p_pkg.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".", help="Course or project workspace directory")
    p_pkg.add_argument("--comments", required=True, help="User's rough feedback comments")
    p_pkg.add_argument("--output-text", default="", help="Previous AGY output snippet")
    p_pkg.add_argument("--input-file", default="", help="Optional file containing output/diff")
    p_pkg.add_argument("--mode", choices=sorted(set(VALID_SESSION_MODES) | {"reuse", "fresh"}), default=None)
    p_pkg.add_argument("--triggers", action="append", default=None, help="Bare slash/@ triggers")
    p_pkg.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CONTEXT_CHARS)
    p_pkg.add_argument("--context-label", default="", help="Optional label for snippet source")
    p_pkg.add_argument("--claude-fallback", action="store_true", help="Mark local fallback mode")
    p_pkg.add_argument("--copy", action="store_true", help="Best-effort copy packet to clipboard")
    _add_boundary_flag(p_pkg)
    p_pkg.set_defaults(func=cmd_package)

    p_rec = sub.add_parser("record-response", help="Sanitize and save Gemini's returned prompt")
    p_rec.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".", help="Course or project workspace directory")
    p_rec.add_argument("--entry-id", default="", help="History entry ID to update")
    p_rec.add_argument("--response-text", default="", help="Raw response text from Gemini")
    p_rec.add_argument("--response-file", default="", help="Optional file with raw response")
    p_rec.add_argument("--thread-url", default="", help="Active Gemini conversation URL")
    p_rec.add_argument("--status", default="prompt_ready", choices=sorted(VALID_STATUSES))
    _add_boundary_flag(p_rec)
    p_rec.set_defaults(func=cmd_record_response)

    p_st = sub.add_parser("set-status", help="Update Gemini bridge status in workspace state")
    p_st.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".", help="Course or project workspace directory")
    p_st.add_argument("--status", required=True, choices=sorted(VALID_STATUSES))
    p_st.add_argument("--message", default="", help="Short status text")
    p_st.add_argument("--thread-url", default=None, help="Optional Gemini thread URL")
    p_st.add_argument("--mode", default=None, choices=sorted(set(VALID_SESSION_MODES) | {"reuse", "fresh"}))
    _add_boundary_flag(p_st)
    p_st.set_defaults(func=cmd_set_status)

    p_get = sub.add_parser("state", help="Print current Gemini bridge state and history")
    p_get.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".", help="Course or project workspace directory")
    p_get.add_argument("--limit", type=int, default=5)
    _add_boundary_flag(p_get)
    p_get.set_defaults(func=cmd_state)

    p_gsync = sub.add_parser("gemini-sync", help="Write a Gemini sync handoff packet and latest_handoff.json")
    p_gsync.add_argument("--workspace", "--workspace-dir", dest="workspace", default=".", help="Course or project workspace directory")
    p_gsync.add_argument("--note", default="", help="Optional note for the handoff packet")
    p_gsync.add_argument("--copy", action="store_true", help="Best-effort copy handoff prompt to clipboard")
    _add_boundary_flag(p_gsync)
    p_gsync.set_defaults(func=cmd_gemini_sync)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except WorkspaceBoundaryError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
