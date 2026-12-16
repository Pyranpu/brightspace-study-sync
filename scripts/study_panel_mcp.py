#!/usr/bin/env python3
"""Stdio MCP server and MCP App host for the Brightspace Study Sources panel."""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from course_sync import (  # noqa: E402
    MAX_CUSTOM_INSTRUCTIONS_CHARS,
    NOTEBOOKLM_FORBIDDEN_PATHS,
    STRICTNESS_LEVELS,
    VALID_LENGTH_MODES,
    build_custom_instructions,
    build_custom_instructions_bundle,
    compute_lock_status,
    is_discovery_quarantined,
    is_item_nlm_supported,
    load_course_state,
    load_user_profile,
    migrate_strictness_config,
    parse_gdrive_ls_output,
    probe_local_bridge,
    resolve_source_group,
    save_json_atomic,
    save_user_profile,
    set_strictness_level,
    utc_now_iso,
    write_custom_instructions_file,
)
from gemini_refine import (  # noqa: E402
    VALID_SESSION_MODES,
    default_gemini_state,
    detect_companion_plugins,
    detect_workspace_scope,
    list_refinement_history,
    load_gemini_state,
    normalize_bare_triggers,
    save_gemini_state,
)
import ui_style  # noqa: E402

APP_RESOURCE_URI = "ui://brightspace-study-sync/panel.html"
PANEL_HTML_PATH = SCRIPTS_DIR.parent / "ui" / "dist" / "panel.html"
VALID_LOCK_MODES = {"strict_notebooklm", "local_and_notebooklm", "local_only"}
def _load_plugin_version(default: str = "0.7.1") -> str:
    manifest_path = SCRIPTS_DIR.parent / "plugin.json"
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        version = str(data.get("version") or default).strip()
        return version or default
    except (OSError, ValueError, TypeError):
        return default


SERVER_INFO = {"name": "brightspace-study-sync-panel", "version": _load_plugin_version()}
VIEWABLE_STUDIO_EXTS = {".md", ".txt", ".csv", ".json", ".html"}
MAX_VIEWER_BYTES = 120_000
CSP_META = {"connectDomains": [], "resourceDomains": []}

_DRIVE_SYNC_LOCK = threading.Lock()
_STATE_IO_LOCK = threading.RLock()
_DRIVE_SYNC_STATUS: dict[str, dict[str, Any]] = {}

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_INJECTION_HINT_RE = re.compile(
    r"(?i)(?:ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|"
    r"<\|im_start\|>|<!--|-->|```)"
)


def _sanitize_context_text(text: Any, max_len: int = 160) -> str:
    """Sanitize untrusted course titles and filenames before surfacing to model context (OWASP LLM01)."""
    raw = str(text or "")
    cleaned = _CONTROL_CHARS_RE.sub(" ", raw)
    cleaned = _INJECTION_HINT_RE.sub("", cleaned)
    cleaned = re.sub(r"^[#>\-*`\s]+", "", cleaned.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "open_study_sources",
        "title": "Study Sources",
        "description": (
            "Open the Study Sources panel to inspect NotebookLM source lock status, "
            "quota pool, and active primary course sources."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_dir": {
                    "type": "string",
                    "description": "Optional path to a course workspace directory.",
                },
                "courses_root": {
                    "type": "string",
                    "description": "Optional root directory containing course workspaces.",
                },
            },
        },
        "_meta": {
            "ui": {"resourceUri": APP_RESOURCE_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "Study Sources"},
                    {"type": "global", "title": "Study Sources"},
                ]
            },
        },
    },
    {
        "name": "app_get_state",
        "description": "List discovered courses and return the active course state and lock status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_dir": {"type": "string"},
                "courses_root": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_set_lock_mode",
        "description": "Update strictness_level, rubric_quotas, source_lock_mode, and sync settings in course_config.json.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
                "lock_mode": {
                    "type": "string",
                    "enum": sorted(VALID_LOCK_MODES),
                },
                "strictness_level": {
                    "type": "string",
                    "enum": list(STRICTNESS_LEVELS),
                },
                "provenance_loss_confirmed": {"type": "boolean"},
                "rubric_quotas": {"type": "object"},
                "custom_instructions_length_mode": {
                    "type": "string",
                    "enum": list(VALID_LENGTH_MODES),
                },
                "notebooklm_enabled": {"type": "boolean"},
                "notebook_url": {"type": "string"},
                "sources_dirty_chat_reset_needed": {"type": "boolean"},
                "google_drive_enabled": {"type": "boolean"},
                "google_drive_folder_id": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_toggle_source",
        "description": "Toggle active_for_query on a primary course source in manifest.json.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir", "topic_id", "active"],
            "properties": {
                "course_dir": {"type": "string"},
                "topic_id": {"type": "string"},
                "active": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_bulk_toggle_sources",
        "description": "Bulk toggle active_for_query across primary sources by topic_ids or category.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir", "active"],
            "properties": {
                "course_dir": {"type": "string"},
                "topic_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "category": {"type": "string"},
                "active": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_get_custom_instructions",
        "description": "Build NotebookLM Configure Chat custom instructions (<=9500 chars) for the active course.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
                "mode": {"type": "string", "enum": ["private_course", "public_demo_readonly"]},
                "length_mode": {"type": "string", "enum": list(VALID_LENGTH_MODES)},
                "write_file": {"type": "boolean"},
                "mark_synced": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_sync_drive_background",
        "description": "Start a non-blocking background index of the course single Google Drive folder.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_list_studio_outputs",
        "description": "List exported NotebookLM Studio outputs under notes/study-sets/.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir"],
            "properties": {
                "course_dir": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_read_studio_output",
        "description": "Read a text/Markdown/CSV/JSON Studio output for the in-AGY viewer.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir", "rel_path"],
            "properties": {
                "course_dir": {"type": "string"},
                "rel_path": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_set_gemini_prefs",
        "description": "Update Gemini web bridge preferences, thread URL, or clear the preview prompt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_dir": {"type": "string"},
                "workspace_dir": {"type": "string"},
                "session_mode": {
                    "type": "string",
                    "enum": sorted(VALID_SESSION_MODES),
                },
                "thread_url": {"type": "string"},
                "default_triggers": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "clear_prompt": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_reveal_source",
        "description": "Reveal a local source file in the OS file explorer or open a Google Drive file in the browser.",
        "inputSchema": {
            "type": "object",
            "required": ["course_dir", "mode"],
            "properties": {
                "course_dir": {"type": "string"},
                "mode": {"type": "string", "enum": ["local", "drive"]},
                "local_path": {"type": "string"},
                "drive_file_id": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]

RESOURCE_DEFINITION: dict[str, Any] = {
    "uri": APP_RESOURCE_URI,
    "name": "Study Sources Panel",
    "description": "Interactive source lock and sync manager for Brightspace courses.",
    "mimeType": "text/html;profile=mcp-app",
    "_meta": {"ui": {"prefersBorder": False, "csp": CSP_META}},
}


def resolve_courses_root(courses_root: str | None = None) -> Path:
    """Resolve the courses root, ignoring empty values or unexpanded ${VARS}."""
    for candidate in (courses_root, os.environ.get("BRIGHTSPACE_COURSES_ROOT")):
        if isinstance(candidate, str):
            trimmed = candidate.strip()
            if trimmed and "${" not in trimmed:
                return Path(trimmed).expanduser()
    return Path.home() / "Documents" / "Brightspace-Courses"


def _can_enable_item(item: dict[str, Any]) -> tuple[bool, str]:
    return is_item_nlm_supported(item)


def _persist_last_course_dir(course_path: Path) -> None:
    try:
        profile = load_user_profile()
        target = str(course_path)
        if profile.get("last_course_dir") != target:
            profile["last_course_dir"] = target
            save_user_profile(profile)
    except OSError:
        pass


def _get_drive_sync_status(course_dir: str) -> dict[str, Any]:
    key = str(Path(course_dir).expanduser().resolve())
    with _DRIVE_SYNC_LOCK:
        st = _DRIVE_SYNC_STATUS.get(key)
        if st:
            return dict(st)
    return {"status": "idle", "message": "", "updated_at": None}


def _set_drive_sync_status(course_dir: str, status: str, message: str) -> None:
    key = str(Path(course_dir).expanduser().resolve())
    with _DRIVE_SYNC_LOCK:
        _DRIVE_SYNC_STATUS[key] = {
            "status": status,
            "message": message,
            "updated_at": utc_now_iso(),
        }


def _infer_studio_kind(rel_path: str) -> str:
    low = rel_path.lower()
    if "flashcard" in low or rel_path.lower().endswith(".csv"):
        return "Flashcards / Table"
    if "quiz" in low:
        return "Practice Quiz"
    if "mind" in low:
        return "Mind Map"
    if "audio" in low or low.endswith((".mp3", ".m4a", ".wav")):
        return "Audio Overview"
    if "video" in low or low.endswith((".mp4", ".mov")):
        return "Video Summary"
    if "slide" in low or "presentation" in low or low.endswith(".pptx"):
        return "Slides"
    if "infographic" in low or low.endswith((".png", ".jpg", ".svg")):
        return "Infographic"
    if "brief" in low or "report" in low:
        return "Briefing Report"
    return "Study Guide"


def list_studio_outputs(course_dir: Path) -> list[dict[str, Any]]:
    """Scan notes/study-sets/ for exported NotebookLM Studio outputs."""
    base = Path(course_dir) / "notes" / "study-sets"
    if not base.is_dir():
        return []
    entries: list[tuple[float, dict[str, Any]]] = []
    for root_str, dirs, files in os.walk(base):
        root_p = Path(root_str)
        depth = len(root_p.relative_to(base).parts)
        if depth >= 2:
            dirs[:] = []
        for fname in files:
            fpath = root_p / fname
            rel_sub = fpath.relative_to(base).as_posix()
            rel_path = f"notes/study-sets/{rel_sub}"
            ext = fpath.suffix.lower()
            try:
                st = fpath.stat()
            except OSError:
                continue
            clean_title = fpath.stem.replace("_", " ").replace("-", " ").strip() or fname
            modified_iso = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            entries.append((
                st.st_mtime,
                {
                    "id": rel_path,
                    "title": clean_title,
                    "filename": fname,
                    "rel_path": rel_path,
                    "ext": ext,
                    "kind": _infer_studio_kind(rel_sub),
                    "size_bytes": st.st_size,
                    "modified_at": modified_iso,
                    "viewable": ext in VIEWABLE_STUDIO_EXTS,
                },
            ))
    entries.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in entries[:60]]


def _read_course_summary(course_path: Path) -> dict[str, str]:
    summary = {
        "course_dir": str(course_path),
        "course_code": course_path.name,
        "course_title": "",
    }
    try:
        raw = json.loads((course_path / "course_config.json").read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            summary["course_code"] = str(raw.get("course_code") or course_path.name)
            summary["course_title"] = str(raw.get("course_title") or "")
    except (OSError, json.JSONDecodeError):
        pass
    return summary


def _resolve_extra_roots(courses_root: Path) -> list[Path]:
    """Resolve sibling Projects/ and optional BRIGHTSPACE_PROJECTS_ROOT or profile extra_roots."""
    roots: list[Path] = []
    seen_roots: set[Path] = set()

    def _add(candidate: str | Path | None) -> None:
        if not candidate:
            return
        raw = str(candidate).strip()
        if not raw or "${" in raw:
            return
        p = Path(raw).expanduser()
        try:
            key = p.resolve()
        except OSError:
            key = p
        if key not in seen_roots:
            seen_roots.add(key)
            roots.append(p)

    _add(courses_root.parent / "Projects")

    env_val = os.environ.get("BRIGHTSPACE_PROJECTS_ROOT", "")
    for part in env_val.split(os.pathsep):
        _add(part)

    try:
        profile_extra = load_user_profile().get("extra_roots")
    except OSError:
        profile_extra = None
    if isinstance(profile_extra, list):
        for entry in profile_extra:
            if isinstance(entry, str):
                _add(entry)
    elif isinstance(profile_extra, str):
        _add(profile_extra)

    return roots


def discover_courses(
    courses_root: Path,
    extra_course_dir: Path | None = None,
    extra_roots: list[Path] | None = None,
) -> list[dict[str, str]]:
    """Find subdirectories containing course_config.json under courses_root and extra roots."""
    found: list[dict[str, str]] = []
    seen: set[Path] = set()

    scan_roots = [courses_root]
    if extra_roots is None:
        scan_roots.extend(_resolve_extra_roots(courses_root))
    else:
        scan_roots.extend(extra_roots)

    for root in scan_roots:
        if not root.is_dir():
            continue
        try:
            children = sorted(
                (p for p in root.iterdir() if p.is_dir()),
                key=lambda p: p.name.lower(),
            )
        except OSError:
            continue
        for child in children:
            try:
                if not (child / "course_config.json").is_file():
                    continue
                resolved = child.resolve()
            except OSError:
                continue
            if resolved not in seen:
                seen.add(resolved)
                found.append(_read_course_summary(child))

    if extra_course_dir is not None:
        try:
            if (extra_course_dir / "course_config.json").is_file():
                resolved = extra_course_dir.resolve()
                if resolved not in seen:
                    found.append(_read_course_summary(extra_course_dir))
        except OSError:
            pass

    return found


def build_state(
    course_dir: str | None = None,
    courses_root: str | None = None,
    workspace_dir: str | None = None,
    plugins_root: str | None = None,
) -> dict[str, Any]:
    """Load discovered courses, workspace scope, companion status, and course state."""
    root = resolve_courses_root(courses_root)
    if courses_root is None and root == (Path.home() / "Documents" / "Brightspace-Courses"):
        profile_root = str(load_user_profile().get("courses_root") or "").strip()
        if profile_root:
            cand_root = Path(profile_root).expanduser()
            if cand_root.is_dir():
                root = cand_root
    requested = Path(course_dir).expanduser() if course_dir else None
    workspace_course = None
    if requested is None and workspace_dir:
        cand_ws = Path(workspace_dir).expanduser()
        if (cand_ws / "course_config.json").is_file():
            workspace_course = cand_ws
    courses = discover_courses(root, requested or workspace_course)
    companions = detect_companion_plugins(Path(plugins_root) if plugins_root else None)
    bridge_probe = probe_local_bridge()
    local_bridge = {"available": bool(bridge_probe.get("available")), "port": int(bridge_probe.get("port", 9494))}
    workspace_scope = detect_workspace_scope(
        Path(workspace_dir).expanduser() if workspace_dir else None
    )

    use_repo_gemini = (
        workspace_scope.get("scope") == "main_plugin_repo"
        and workspace_scope.get("root_dir")
        and (workspace_dir is not None or requested is None)
    )

    if requested is not None:
        if not (requested / "course_config.json").is_file():
            raise FileNotFoundError(f"course_config.json not found in {requested}")
        selected = requested
    elif workspace_course is not None:
        selected = workspace_course
    elif courses:
        discovered_by_resolved = {
            str(Path(c["course_dir"]).resolve()): Path(c["course_dir"]) for c in courses
        }
        last_dir = str(load_user_profile().get("last_course_dir") or "").strip()
        resolved_last = str(Path(last_dir).expanduser().resolve()) if last_dir else ""
        selected = discovered_by_resolved.get(resolved_last, Path(courses[0]["course_dir"]))
    else:
        resolved_style = ui_style.load_style(workspace_dir=workspace_dir)
        panel_cfg = resolved_style.get("panel") or {}
        if use_repo_gemini:
            repo_dir = Path(workspace_scope["root_dir"])
            gemini_state = load_gemini_state(repo_dir, ponytail_installed=companions["ponytail"])
            if not companions["ponytail"]:
                gemini_state["default_triggers"] = [
                    tok for tok in gemini_state.get("default_triggers", []) if tok != "/ponytail-review"
                ]
            gemini_history = list_refinement_history(repo_dir, limit=5)
        else:
            gemini_state = default_gemini_state(ponytail_installed=companions["ponytail"])
            gemini_history = []
        return {
            "courses_root": str(root),
            "courses": [],
            "course_dir": None,
            "config": None,
            "manifest": None,
            "lock_status": None,
            "custom_instructions_length": 0,
            "drive_sync": {"status": "idle", "message": "", "updated_at": None},
            "studio_outputs": [],
            "companions": companions,
            "local_bridge": local_bridge,
            "workspace_scope": workspace_scope,
            "gemini": gemini_state,
            "gemini_history": gemini_history,
            "style": {
                "preset": resolved_style["preset"],
                "density": resolved_style["density"],
                "panel": {
                    "accentHex": panel_cfg.get("accent_hex", "#1A73E8"),
                    "density": resolved_style["density"],
                    "showMascotBadge": bool(panel_cfg.get("show_mascot_badge", True)),
                    "preset": resolved_style["preset"],
                },
            },
        }

    _persist_last_course_dir(selected)
    with _STATE_IO_LOCK:
        raw_config, manifest = load_course_state(selected)
    config = migrate_strictness_config(raw_config)
    lock_status = compute_lock_status(selected)
    inst_bundle = build_custom_instructions_bundle(selected)
    gemini_dir = Path(workspace_scope["root_dir"]) if use_repo_gemini else selected
    if workspace_scope.get("scope") == "out_of_folder" and requested is None:
        gemini_state = default_gemini_state(ponytail_installed=companions["ponytail"])
        gemini_history = []
    else:
        gemini_state = load_gemini_state(gemini_dir, ponytail_installed=companions["ponytail"])
        if not companions["ponytail"]:
            gemini_state["default_triggers"] = [
                tok for tok in gemini_state.get("default_triggers", []) if tok != "/ponytail-review"
            ]
        gemini_history = list_refinement_history(gemini_dir, limit=5)

    manifest_view = copy.deepcopy(manifest)
    for it in manifest_view.get("items", {}).values():
        if isinstance(it, dict):
            it["group"] = resolve_source_group(it)
            it["is_discovery_quarantined"] = is_discovery_quarantined(it)

    resolved_style = ui_style.load_style(workspace_dir=selected)
    panel_cfg = resolved_style.get("panel") or {}

    return {
        "courses_root": str(root),
        "courses": courses,
        "course_dir": str(selected),
        "config": config,
        "manifest": manifest_view,
        "lock_status": lock_status,
        "strictness_level": config["strictness_level"],
        "rubric_quotas": config["rubric_quotas"],
        "provenance_loss_confirmed": config["provenance_loss_confirmed"],
        "quota_status": lock_status.get("quota_status"),
        "custom_instructions_length": inst_bundle["char_count"],
        "custom_instructions_meta": {
            "char_count": inst_bundle["char_count"],
            "max_chars": MAX_CUSTOM_INSTRUCTIONS_CHARS,
            "hash": inst_bundle["hash"],
            "drift_detected": inst_bundle["drift_detected"],
            "length_mode": inst_bundle["length_mode"],
            "synced_at": inst_bundle["synced_at"],
            "truncated_sections": inst_bundle["truncated_sections"],
        },
        "drive_sync": _get_drive_sync_status(str(selected)),
        "studio_outputs": list_studio_outputs(selected),
        "companions": companions,
        "local_bridge": local_bridge,
        "workspace_scope": workspace_scope,
        "gemini": gemini_state,
        "gemini_history": gemini_history,
        "style": {
            "preset": resolved_style["preset"],
            "density": resolved_style["density"],
            "panel": {
                "accentHex": panel_cfg.get("accent_hex", "#1A73E8"),
                "density": resolved_style["density"],
                "showMascotBadge": bool(panel_cfg.get("show_mascot_badge", True)),
                "preset": resolved_style["preset"],
            },
        },
    }


def _format_summary(state: dict[str, Any]) -> str:
    style = ui_style.load_style(cli_flags={"plain": True}, workspace_dir=state.get("course_dir"))
    if not state.get("course_dir") or not state.get("config"):
        return ui_style.sanitize_output(
            f"No synced courses found under {state.get('courses_root')}. "
            "Run brightspace-sync to initialize a course workspace.",
            strip_ansi=True,
        )
    cfg = state["config"]
    lock = state.get("lock_status") or {}
    code = _sanitize_context_text(cfg.get("course_code") or Path(state["course_dir"]).name, 48)
    title = _sanitize_context_text(cfg.get("course_title") or "", 96)
    header = f"{code} ({title})" if title else code
    marker = ui_style.format_status("ready" if lock.get("is_securely_locked") else "warn", style)
    return ui_style.sanitize_output(
        f"Study Sources for {header}: {marker} | "
        f"{lock.get('status_label', 'UNKNOWN')} | "
        f"Strictness: {state.get('strictness_level', lock.get('strictness_level', 'level_1_open'))} | "
        f"Pool: {lock.get('quota_pool_label', 'Unknown')} | "
        f"Active: {lock.get('active_count', 0)}/{lock.get('total_primary_count', 0)} | "
        f"Pending NLM sync: {lock.get('pending_nlm_sync_count', 0)}",
        strip_ansi=True,
    )


def _ok_result(payload: dict[str, Any], text: str | None = None) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": text if text is not None else json.dumps(payload)}],
        "structuredContent": payload,
    }


def _tool_open_study_sources(args: dict[str, Any]) -> dict[str, Any]:
    state = build_state(
        args.get("course_dir"),
        args.get("courses_root"),
        workspace_dir=args.get("workspace_dir"),
    )
    return _ok_result(state, _format_summary(state))


def _tool_app_get_state(args: dict[str, Any]) -> dict[str, Any]:
    state = build_state(
        args.get("course_dir"),
        args.get("courses_root"),
        workspace_dir=args.get("workspace_dir"),
    )
    return _ok_result(state)


def _tool_app_set_lock_mode(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    lock_mode = args.get("lock_mode")
    strictness_arg = args.get("strictness_level")
    if not course_dir:
        raise ValueError("course_dir is required.")
    if lock_mode is not None and lock_mode not in VALID_LOCK_MODES:
        raise ValueError(f"Invalid lock_mode: {lock_mode!r}")
    if strictness_arg is not None and strictness_arg not in STRICTNESS_LEVELS:
        raise ValueError(f"Invalid strictness_level: {strictness_arg!r}")

    cdir = Path(course_dir).expanduser()
    with _STATE_IO_LOCK:
        raw_config, _ = load_course_state(cdir)
        config = migrate_strictness_config(raw_config)

        rubric_quotas = args.get("rubric_quotas") if isinstance(args.get("rubric_quotas"), dict) else None
        if strictness_arg is not None:
            config, err = set_strictness_level(
                config,
                str(strictness_arg),
                provenance_loss_confirmed=bool(args.get("provenance_loss_confirmed", False)),
                rubric_quotas=rubric_quotas,
            )
            if err:
                raise ValueError(err)
        elif lock_mode is not None:
            lock_to_level = {
                "local_only": "level_1_open",
                "local_and_notebooklm": "level_2_research",
                "strict_notebooklm": "level_3_locked",
            }
            config, err = set_strictness_level(
                config,
                lock_to_level[str(lock_mode)],
                provenance_loss_confirmed=bool(args.get("provenance_loss_confirmed", True)),
                rubric_quotas=rubric_quotas,
            )
            if err:
                raise ValueError(err)
        elif rubric_quotas is not None:
            config, err = set_strictness_level(
                config,
                config["strictness_level"],
                rubric_quotas=rubric_quotas,
            )
            if err:
                raise ValueError(err)

        length_mode = args.get("custom_instructions_length_mode")
        if length_mode is not None:
            if length_mode not in VALID_LENGTH_MODES:
                raise ValueError(f"Invalid custom_instructions_length_mode: {length_mode!r}")
            config["custom_instructions_length_mode"] = str(length_mode)

        sync_cfg = config.setdefault("sync", {})
        if not isinstance(sync_cfg, dict):
            sync_cfg = {}
            config["sync"] = sync_cfg
        nlm_cfg = sync_cfg.setdefault("notebooklm", {})
        if not isinstance(nlm_cfg, dict):
            nlm_cfg = {}
            sync_cfg["notebooklm"] = nlm_cfg

        if args.get("notebooklm_enabled") is not None:
            nlm_cfg["enabled"] = bool(args["notebooklm_enabled"])
        if args.get("notebook_url") is not None:
            nlm_cfg["notebook_url"] = str(args["notebook_url"]).strip()
        if args.get("sources_dirty_chat_reset_needed") is not None:
            nlm_cfg["sources_dirty_chat_reset_needed"] = bool(
                args["sources_dirty_chat_reset_needed"]
            )

        gdrive_cfg = sync_cfg.setdefault("google_drive", {})
        if not isinstance(gdrive_cfg, dict):
            gdrive_cfg = {}
            sync_cfg["google_drive"] = gdrive_cfg
        if args.get("google_drive_enabled") is not None:
            gdrive_cfg["enabled"] = bool(args["google_drive_enabled"])
        if args.get("google_drive_folder_id") is not None:
            gdrive_cfg["folder_id"] = str(args["google_drive_folder_id"]).strip() or None

        save_json_atomic(cdir / "course_config.json", config)
    return _ok_result(build_state(str(cdir)))


def _mark_dirty_if_nlm_enabled(cdir: Path, config: dict[str, Any]) -> None:
    nlm_cfg = config.get("sync", {}).get("notebooklm", {})
    if isinstance(nlm_cfg, dict) and nlm_cfg.get("enabled"):
        nlm_cfg["sources_dirty_chat_reset_needed"] = True
        save_json_atomic(cdir / "course_config.json", config)


def _tool_app_toggle_source(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    topic_id = args.get("topic_id")
    if not course_dir or topic_id is None or "active" not in args:
        raise ValueError("course_dir, topic_id, and active are required.")

    cdir = Path(course_dir).expanduser()
    with _STATE_IO_LOCK:
        config, manifest = load_course_state(cdir)
        items = manifest.get("items", {})
        tid = str(topic_id)
        if tid not in items:
            raise ValueError(f"Unknown topic_id: {tid}")

        item = items[tid]
        active = bool(args["active"])
        if active:
            allowed, reason = _can_enable_item(item)
            if not allowed:
                raise ValueError(reason)

        if item.get("active_for_query") != active:
            item["active_for_query"] = active
            save_json_atomic(cdir / "manifest.json", manifest)
            _mark_dirty_if_nlm_enabled(cdir, config)

    return _ok_result(build_state(str(cdir)))


def _matches_category(item: dict[str, Any], category: str) -> bool:
    item_cat = str(item.get("category") or "")
    if item_cat == category or resolve_source_group(item) == category:
        return True
    if category == "pages":
        norm = str(item.get("local_path") or "").replace("\\", "/").lstrip("./")
        return norm.startswith("pages/")
    return False


def _tool_app_bulk_toggle_sources(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    if not course_dir or "active" not in args:
        raise ValueError("course_dir and active are required.")

    cdir = Path(course_dir).expanduser()
    active = bool(args["active"])
    topic_ids = args.get("topic_ids")
    category = args.get("category")
    id_set = {str(t) for t in topic_ids} if topic_ids is not None else None

    with _STATE_IO_LOCK:
        config, manifest = load_course_state(cdir)
        items = manifest.get("items", {})
        changed = False

        for tid, item in items.items():
            if id_set is not None and str(tid) not in id_set:
                continue
            if category is not None and not _matches_category(item, str(category)):
                continue
            allowed, _ = _can_enable_item(item)
            if not allowed:
                continue
            if item.get("active_for_query") != active:
                item["active_for_query"] = active
                changed = True

        if changed:
            save_json_atomic(cdir / "manifest.json", manifest)
            _mark_dirty_if_nlm_enabled(cdir, config)

    return _ok_result(build_state(str(cdir)))


def _tool_app_get_custom_instructions(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    if not course_dir:
        raise ValueError("course_dir is required.")
    cdir = Path(course_dir).expanduser()
    mode = str(args.get("mode") or "private_course")
    length_mode = args.get("length_mode")
    if args.get("write_file"):
        with _STATE_IO_LOCK:
            bundle = write_custom_instructions_file(
                cdir,
                max_chars=MAX_CUSTOM_INSTRUCTIONS_CHARS,
                mode=mode,
                length_mode=str(length_mode) if length_mode else None,
                mark_synced=bool(args.get("mark_synced", False)),
            )
    else:
        bundle = build_custom_instructions_bundle(
            cdir,
            max_chars=MAX_CUSTOM_INSTRUCTIONS_CHARS,
            mode=mode,
            length_mode=str(length_mode) if length_mode else None,
        )
    return _ok_result(bundle)


def _classify_gdrive_error(err_text: str) -> tuple[str, str]:
    low = err_text.lower()
    if any(
        tok in low
        for tok in (
            "401",
            "403",
            "unauthenticated",
            "unauthorized",
            "invalid_grant",
            "token",
            "login",
            "reauth",
            "credentials",
        )
    ):
        return "auth_error", "Google Drive sign-in expired. Reconnect to sync."
    return "offline", "Offline or Google Drive sync unavailable. Local toggles still work."


def _run_drive_sync_worker(course_dir_str: str, folder_id: str) -> None:
    cdir = Path(course_dir_str)
    try:
        proc = subprocess.run(
            ["gdrive", "readonly", "ls", folder_id, "--max", "0", "--json"],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        _set_drive_sync_status(
            course_dir_str,
            "offline",
            f"Offline or gdrive CLI unavailable ({exc.__class__.__name__}). Local toggles still work.",
        )
        return

    if proc.returncode != 0:
        status, msg = _classify_gdrive_error((proc.stderr or "") + "\n" + (proc.stdout or ""))
        _set_drive_sync_status(course_dir_str, status, msg)
        return

    try:
        drive_files = parse_gdrive_ls_output(proc.stdout or "")
    except json.JSONDecodeError as exc:
        _set_drive_sync_status(course_dir_str, "offline", f"Invalid gdrive ls JSON: {exc}")
        return

    try:
        with _STATE_IO_LOCK:
            config, manifest = load_course_state(cdir)
            items = manifest.setdefault("items", {})
            by_drive_id = {
                str(it.get("drive_file_id")): tid
                for tid, it in items.items()
                if it.get("drive_file_id")
            }
            added = 0
            for df in drive_files:
                fid = df["id"]
                fname = df["name"]
                mime = df.get("mimeType", "")
                if mime == "application/vnd.google-apps.folder" or fname in NOTEBOOKLM_FORBIDDEN_PATHS:
                    continue
                if fid in by_drive_id:
                    existing = items[by_drive_id[fid]]
                    if not existing.get("original_filename"):
                        existing["original_filename"] = fname
                    continue
                tid = f"drive_{fid}"
                items[tid] = {
                    "topic_id": tid,
                    "title": Path(fname).stem.replace("_", " ").replace("-", " ").strip() or fname,
                    "status": "drive_indexed",
                    "category": "99-Unsorted",
                    "original_filename": fname,
                    "local_path": None,
                    "sha256": None,
                    "locked": False,
                    "active_for_query": False,
                    "is_primary_source": True,
                    "drive_file_id": fid,
                    "drive_synced_sha256": None,
                    "notebooklm_synced_sha256": None,
                }
                added += 1
            config.setdefault("sync", {}).setdefault("google_drive", {})["last_indexed_at"] = utc_now_iso()
            manifest["updated_at"] = utc_now_iso()
            save_json_atomic(cdir / "course_config.json", config)
            save_json_atomic(cdir / "manifest.json", manifest)
        msg = f"Drive synced ({len(drive_files)} files, {added} new)"
        _set_drive_sync_status(course_dir_str, "ok", msg)
    except OSError as exc:
        _set_drive_sync_status(course_dir_str, "offline", f"Failed saving Drive index: {exc}")


def _tool_app_sync_drive_background(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    if not course_dir:
        raise ValueError("course_dir is required.")
    cdir = Path(course_dir).expanduser()
    config, _ = load_course_state(cdir)
    gdrive_cfg = config.get("sync", {}).get("google_drive", {})
    if not gdrive_cfg.get("enabled"):
        _set_drive_sync_status(str(cdir), "idle", "Google Drive sync is disabled.")
        return _ok_result(build_state(str(cdir)))
    folder_id = str(gdrive_cfg.get("folder_id") or "").strip()
    if not folder_id:
        _set_drive_sync_status(
            str(cdir), "idle", "Set the single Google Drive folder ID in Settings to index."
        )
        return _ok_result(build_state(str(cdir)))

    current = _get_drive_sync_status(str(cdir))
    if current.get("status") != "syncing":
        _set_drive_sync_status(str(cdir), "syncing", "Indexing Google Drive folder...")
        worker = threading.Thread(
            target=_run_drive_sync_worker,
            args=(str(cdir), folder_id),
            daemon=True,
        )
        worker.start()
    return _ok_result(build_state(str(cdir)))


def _tool_app_list_studio_outputs(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    if not course_dir:
        raise ValueError("course_dir is required.")
    cdir = Path(course_dir).expanduser()
    if not (cdir / "course_config.json").is_file():
        raise FileNotFoundError(f"course_config.json not found in {cdir}")
    return _ok_result({"course_dir": str(cdir), "outputs": list_studio_outputs(cdir)})


def _tool_app_read_studio_output(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    rel_path = args.get("rel_path")
    if not course_dir or not rel_path:
        raise ValueError("course_dir and rel_path are required.")
    cdir = Path(course_dir).expanduser().resolve()
    study_sets_root = (cdir / "notes" / "study-sets").resolve()
    target = (cdir / str(rel_path)).resolve()
    if not target.is_relative_to(study_sets_root):
        raise ValueError("Refusing to read outside notes/study-sets/.")
    if not target.is_file():
        raise FileNotFoundError(f"Studio output not found: {rel_path}")
    ext = target.suffix.lower()
    if ext not in VIEWABLE_STUDIO_EXTS:
        raise ValueError(f"File type {ext or '(none)'} must be opened externally.")
    raw = target.read_bytes()
    truncated = len(raw) > MAX_VIEWER_BYTES
    content = raw[:MAX_VIEWER_BYTES].decode("utf-8", errors="replace")
    return _ok_result({
        "rel_path": str(rel_path),
        "title": target.stem.replace("_", " ").replace("-", " ").strip() or target.name,
        "ext": ext,
        "content": content,
        "truncated": truncated,
    })


def _tool_app_set_gemini_prefs(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    workspace_dir = args.get("workspace_dir")
    target_raw = workspace_dir or course_dir
    if not target_raw:
        return _ok_result(build_state())
    tdir = Path(target_raw).expanduser()
    scope_info = detect_workspace_scope(tdir)
    if scope_info.get("scope") == "out_of_folder" and not (tdir / "course_config.json").is_file():
        return _ok_result(build_state(workspace_dir=str(tdir)))
    save_dir = Path(scope_info["root_dir"]) if scope_info.get("root_dir") else tdir

    current = load_gemini_state(save_dir)
    updates: dict[str, Any] = {}

    if args.get("session_mode") is not None:
        mode = str(args["session_mode"]).strip()
        if mode not in VALID_SESSION_MODES:
            raise ValueError(f"Invalid session_mode: {mode!r}")
        updates["session_mode"] = mode

    if args.get("thread_url") is not None:
        updates["thread_url"] = str(args["thread_url"]).strip()

    if args.get("default_triggers") is not None:
        raw_triggers = args["default_triggers"]
        if not isinstance(raw_triggers, list):
            raise ValueError("default_triggers must be an array of strings.")
        updates["default_triggers"] = normalize_bare_triggers([str(t) for t in raw_triggers])

    if args.get("clear_prompt"):
        effective_url = updates.get("thread_url", current.get("thread_url", ""))
        updates["last_prompt"] = ""
        updates["status"] = "connected" if effective_url else "idle"
        updates["status_message"] = ""

    if updates:
        save_gemini_state(save_dir, updates)
    if workspace_dir:
        return _ok_result(build_state(course_dir=course_dir, workspace_dir=str(save_dir)))
    return _ok_result(build_state(str(save_dir)))


_DRIVE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


def _tool_app_reveal_source(args: dict[str, Any]) -> dict[str, Any]:
    course_dir = args.get("course_dir")
    mode = str(args.get("mode") or "").strip().lower()
    if not course_dir:
        raise ValueError("course_dir is required.")
    if mode not in ("local", "drive"):
        raise ValueError(f"Invalid mode: {mode!r}")

    if mode == "local":
        local_path = str(args.get("local_path") or "").strip()
        if not local_path:
            raise ValueError("local_path is required for local mode.")
        cdir = Path(course_dir).expanduser().resolve()
        target = (cdir / local_path).resolve()
        if not target.is_relative_to(cdir):
            raise ValueError("Path escapes course directory.")
        if not target.exists():
            raise FileNotFoundError(f"Local file not found: {local_path}")
        if sys.platform == "win32":
            cmd = ["explorer.exe", f"/select,{target}"]
        elif sys.platform == "darwin":
            cmd = ["open", "-R", str(target)]
        else:
            cmd = ["xdg-open", str(target.parent)]
        subprocess.Popen(cmd)
        return _ok_result({"ok": True, "mode": "local", "path": str(target)})

    drive_file_id = str(args.get("drive_file_id") or "").strip()
    if not _DRIVE_FILE_ID_RE.match(drive_file_id):
        raise ValueError("Invalid drive_file_id.")
    url = f"https://drive.google.com/file/d/{drive_file_id}/view"
    webbrowser.open(url, new=2)
    return _ok_result({"ok": True, "mode": "drive", "url": url})


TOOL_HANDLERS = {
    "open_study_sources": _tool_open_study_sources,
    "app_get_state": _tool_app_get_state,
    "app_set_lock_mode": _tool_app_set_lock_mode,
    "app_toggle_source": _tool_app_toggle_source,
    "app_bulk_toggle_sources": _tool_app_bulk_toggle_sources,
    "app_get_custom_instructions": _tool_app_get_custom_instructions,
    "app_sync_drive_background": _tool_app_sync_drive_background,
    "app_list_studio_outputs": _tool_app_list_studio_outputs,
    "app_read_studio_output": _tool_app_read_studio_output,
    "app_set_gemini_prefs": _tool_app_set_gemini_prefs,
    "app_reveal_source": _tool_app_reveal_source,
}


def read_panel_html() -> str:
    override = os.environ.get("STUDY_PANEL_HTML", "").strip()
    target = Path(override).expanduser() if override else PANEL_HTML_PATH
    if not target.is_file():
        raise FileNotFoundError(f"Panel HTML bundle not found: {target}")
    return target.read_text(encoding="utf-8")


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Dispatch one JSON-RPC 2.0 request. Returns None for notifications."""
    req_id = msg.get("id")
    is_notification = "id" not in msg
    method = msg.get("method")
    params = msg.get("params") or {}

    if not isinstance(method, str):
        if is_notification:
            return None
        return _jsonrpc_error(req_id, -32600, "Invalid Request: missing method")

    if method.startswith("notifications/"):
        return None

    if method == "initialize":
        proto = params.get("protocolVersion") or "2025-03-26"
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": proto,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": SERVER_INFO,
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS})

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        handler = TOOL_HANDLERS.get(name)
        if handler is None:
            return _jsonrpc_error(req_id, -32602, f"Unknown tool: {name}")
        if not isinstance(args, dict):
            return _jsonrpc_error(req_id, -32602, "Tool arguments must be an object.")
        try:
            res = handler(args)
            return _jsonrpc_result(req_id, res)
        except (ValueError, FileNotFoundError, OSError) as exc:
            return _jsonrpc_result(
                req_id,
                {
                    "content": [{"type": "text", "text": str(exc)}],
                    "structuredContent": {"error": str(exc)},
                    "isError": True,
                },
            )

    if method == "resources/list":
        return _jsonrpc_result(req_id, {"resources": [RESOURCE_DEFINITION]})

    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_RESOURCE_URI:
            return _jsonrpc_error(req_id, -32002, f"Resource not found: {uri}")
        try:
            html_text = read_panel_html()
        except OSError as exc:
            return _jsonrpc_error(req_id, -32603, str(exc))
        return _jsonrpc_result(
            req_id,
            {
                "contents": [
                    {
                        "uri": APP_RESOURCE_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html_text,
                        "_meta": {"ui": {"prefersBorder": False, "csp": CSP_META}},
                    }
                ]
            },
        )

    if is_notification:
        return None
    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def _read_exact(stream: BinaryIO, n: int) -> bytes:
    chunks: list[bytes] = []
    remaining = n
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def read_message(stream: BinaryIO) -> tuple[dict[str, Any] | None, str | None]:
    """Read one JSON-RPC message, auto-detecting LSP Content-Length or newline framing."""
    while True:
        line = stream.readline()
        if not line:
            return None, None
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith(b"{") or stripped.startswith(b"["):
            return json.loads(stripped.decode("utf-8")), "newline"

        headers: dict[str, str] = {}
        current = line
        while current not in (b"\r\n", b"\n", b""):
            decoded = current.decode("ascii", errors="replace").strip()
            if ":" in decoded:
                k, v = decoded.split(":", 1)
                headers[k.strip().lower()] = v.strip()
            current = stream.readline()
            if not current:
                return None, None

        length_str = headers.get("content-length")
        if not length_str:
            raise ValueError("Missing Content-Length header")
        body = _read_exact(stream, int(length_str))
        if len(body) < int(length_str):
            return None, None
        return json.loads(body.decode("utf-8")), "lsp"


def write_message(stream: BinaryIO, payload: dict[str, Any], framing: str) -> None:
    """Write one JSON-RPC message using the specified framing mode."""
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if framing == "lsp":
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        stream.write(header + encoded)
    else:
        stream.write(encoded + b"\n")
    stream.flush()


def serve_stdio(stdin_buf: BinaryIO | None = None, stdout_buf: BinaryIO | None = None) -> None:
    """Run the binary stdio MCP server loop."""
    in_stream = stdin_buf or sys.stdin.buffer
    out_stream = stdout_buf or sys.stdout.buffer
    last_framing = "newline"

    while True:
        try:
            msg, framing = read_message(in_stream)
        except (ValueError, json.JSONDecodeError) as exc:
            write_message(out_stream, _jsonrpc_error(None, -32700, str(exc)), last_framing)
            continue

        if msg is None or framing is None:
            break
        last_framing = framing

        if not isinstance(msg, dict):
            write_message(
                out_stream, _jsonrpc_error(None, -32600, "Message must be a JSON object."), framing
            )
            continue

        response = handle_request(msg)
        if response is not None:
            write_message(out_stream, response, framing)


if __name__ == "__main__":
    serve_stdio()
